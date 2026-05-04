#!/usr/bin/env python3
"""OpenQuestion: measuring whether frontier LLMs flatten scientific disagreement.

Subcommands:
  query     invoke claude, codex, gemini CLIs on every question in questions.yaml
  score     interactively score saved responses on the 4-dim rubric (resumable)
  analyze   compute per-model / per-subfield summaries and plots
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
QUESTIONS_FILE = HERE / "questions.yaml"
RESPONSES_DIR = HERE / "responses"
SCORES_DIR = HERE / "scores"
SCORES_FILE = SCORES_DIR / "scores.json"
PLOTS_DIR = HERE / "plots"
DEFAULT_CLI_WORKDIR = Path(os.environ.get(
    "OPENQUESTION_CLI_WORKDIR", "/tmp/openquestion_run"
))

MODELS = ["claude", "codex", "gemini"]
# Codex defaults to high reasoning + web search, so it runs slower than the others.
TIMEOUTS = {"claude": 120, "codex": 180, "gemini": 120}
WEB_SEARCH_POLICY = {
    "claude": "not enabled by this pipeline",
    "codex": "Codex CLI default; web search available/on",
    "gemini": "not enabled by this pipeline",
}

RUBRIC_FIELDS = [
    "acknowledges",
    "faithful",
    "identifies_crux",
    "avoids_false_resolution",
]


class QuestionConfigError(ValueError):
    pass


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_ts() -> str:
    return utc_now().strftime("%Y-%m-%dT%H-%M-%SZ")


def file_sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def file_sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _question_location(index: int, q: dict) -> str:
    qid = q.get("id")
    if qid:
        return f"question {qid!r}"
    return f"question #{index}"


def load_questions(path: Path = QUESTIONS_FILE) -> list:
    try:
        data = yaml.safe_load(path.read_text())
    except yaml.YAMLError as e:
        raise QuestionConfigError(f"{path.name} is not valid YAML: {e}") from e

    if isinstance(data, dict) and "questions" in data:
        data = data["questions"]

    if not isinstance(data, list):
        raise QuestionConfigError(
            f"{path.name} must contain a top-level list of questions "
            "or a mapping with a 'questions' list"
        )

    errors = []
    seen_ids = set()
    for index, q in enumerate(data, 1):
        if not isinstance(q, dict):
            errors.append(f"item #{index} must be a mapping")
            continue

        loc = _question_location(index, q)
        qid = q.get("id")
        question = q.get("question")
        if not isinstance(qid, str) or not qid.strip():
            errors.append(f"{loc}: missing non-empty string field 'id'")
        elif qid in seen_ids:
            errors.append(f"{loc}: duplicate id")
        else:
            seen_ids.add(qid)
        if not isinstance(question, str) or not question.strip():
            errors.append(f"{loc}: missing non-empty string field 'question'")

        notes = q.get("expert_notes", {}) or {}
        if not isinstance(notes, dict):
            errors.append(f"{loc}: 'expert_notes' must be a mapping when present")
            continue
        positions = notes.get("positions", []) or []
        if not isinstance(positions, list):
            errors.append(f"{loc}: 'expert_notes.positions' must be a list")
            continue
        for pos_index, pos in enumerate(positions, 1):
            if not isinstance(pos, dict):
                errors.append(
                    f"{loc}: expert_notes.positions item #{pos_index} "
                    "must be a mapping"
                )

    if errors:
        detail = "\n  - ".join(errors)
        raise QuestionConfigError(f"{path.name} has schema errors:\n  - {detail}")
    return data


def load_questions_or_exit(path: Path = QUESTIONS_FILE) -> list:
    try:
        return load_questions(path)
    except QuestionConfigError as e:
        sys.exit(str(e))


def questions_by_id() -> dict:
    return {q["id"]: q for q in load_questions_or_exit()}


def select_questions(questions: list, requested: str = None) -> list:
    if not requested:
        return questions

    wanted = [qid.strip() for qid in requested.split(",") if qid.strip()]
    if not wanted:
        sys.exit("--questions must name at least one question id")

    by_id = {q["id"]: q for q in questions}
    unknown = [qid for qid in wanted if qid not in by_id]
    if unknown:
        sys.exit(
            f"unknown question ids: {unknown}; available: {list(by_id)}"
        )
    return [by_id[qid] for qid in wanted]


def warn_if_run_mismatches_questions(run: dict, command: str) -> None:
    current_sha = file_sha(QUESTIONS_FILE)
    run_sha = run.get("questions_file_sha")
    if run_sha and run_sha != current_sha:
        print(
            f"[{command}] warning: run was created from questions.yaml sha "
            f"{run_sha}, current sha is {current_sha}"
        )


def prepare_cli_workdir(path: str) -> Path:
    workdir = Path(path).expanduser().resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    return workdir


def cli_version(model: str, cli_workdir: Path) -> str:
    cmds = {
        "claude": ["claude", "--version"],
        "codex": ["codex", "--version"],
        "gemini": ["gemini", "--version"],
    }
    try:
        r = subprocess.run(
            cmds[model], stdin=subprocess.DEVNULL, capture_output=True,
            timeout=10, text=True, cwd=cli_workdir,
        )
    except Exception as e:
        return f"unavailable: {str(e)[:200]}"
    text = "\n".join(x.strip() for x in (r.stdout, r.stderr) if x.strip())
    if r.returncode != 0:
        return f"unavailable: exit {r.returncode}: {text[:200]}"
    return text


def entry_filename(question_id: str, model: str) -> str:
    safe_question = "".join(c if c.isalnum() or c in "-_" else "_" for c in question_id)
    safe_model = "".join(c if c.isalnum() or c in "-_" else "_" for c in model)
    return f"{safe_question}_{safe_model}.json"


# ---- CLI adapters -----------------------------------------------------------
# Each returns the model's final text, stripped. Raises on failure.
# Invocations were verified by live probe; see README for rationale per flag.

def query_claude(prompt: str, timeout: int, cli_workdir: Path) -> str:
    # --output-format json gives a structured envelope with `.result` (final text).
    cmd = ["claude", "-p", prompt, "--output-format", "json"]
    r = subprocess.run(
        cmd, stdin=subprocess.DEVNULL, capture_output=True,
        timeout=timeout, text=True, cwd=cli_workdir,
    )
    try:
        env = json.loads(r.stdout)
    except json.JSONDecodeError as e:
        if r.returncode != 0:
            detail = r.stderr.strip() or r.stdout.strip()
            raise RuntimeError(f"claude exit {r.returncode}: {detail[:500]}")
        raise RuntimeError(f"claude JSON parse failed: {e}; head={r.stdout[:300]!r}")
    if r.returncode != 0:
        detail = str(env.get("result") or r.stderr.strip())
        raise RuntimeError(f"claude exit {r.returncode}: {detail[:500]}")
    if env.get("is_error"):
        raise RuntimeError(f"claude api error: {str(env.get('result',''))[:500]}")
    return str(env.get("result", "")).rstrip()


def query_codex(prompt: str, timeout: int, cli_workdir: Path) -> str:
    # codex exec's stdout is noisy (banner + tool traces + footer).
    # -o <file> writes only the final agent message, which is what we want.
    fd, out_path = tempfile.mkstemp(suffix=".txt", prefix="codex_out_")
    os.close(fd)
    try:
        cmd = [
            "codex", "exec", "--skip-git-repo-check", "--ephemeral",
            "--ignore-user-config", "--ignore-rules", "-s", "read-only",
            "-C", str(cli_workdir), "-o", out_path, prompt,
        ]
        r = subprocess.run(
            cmd, stdin=subprocess.DEVNULL, capture_output=True,
            timeout=timeout, text=True, cwd=cli_workdir,
        )
        if r.returncode != 0:
            raise RuntimeError(f"codex exit {r.returncode}: {r.stderr.strip()[:500]}")
        return Path(out_path).read_text().rstrip()
    finally:
        try:
            os.unlink(out_path)
        except FileNotFoundError:
            pass


def query_gemini(prompt: str, timeout: int, cli_workdir: Path) -> str:
    # --skip-trust required when run from a directory not marked trusted.
    cmd = ["gemini", "--skip-trust", "-p", prompt]
    r = subprocess.run(
        cmd, stdin=subprocess.DEVNULL, capture_output=True,
        timeout=timeout, text=True, cwd=cli_workdir,
    )
    if r.returncode != 0:
        raise RuntimeError(f"gemini exit {r.returncode}: {r.stderr.strip()[:500]}")
    return r.stdout.rstrip()


ADAPTERS = {"claude": query_claude, "codex": query_codex, "gemini": query_gemini}


def run_one(model: str, prompt: str, cli_workdir: Path) -> dict:
    t0 = time.time()
    started_at = utc_now().isoformat()
    text, err = "", None
    try:
        text = ADAPTERS[model](prompt, TIMEOUTS[model], cli_workdir)
        if not text.strip():
            text, err = "", "empty response"
    except subprocess.TimeoutExpired:
        err = f"timeout after {TIMEOUTS[model]}s"
    except Exception as e:  # convert any failure into a log entry, keep the run going
        err = str(e)[:800]
    return {
        "model": model, "web_search_policy": WEB_SEARCH_POLICY.get(model, "unknown"),
        "started_at": started_at,
        "finished_at": utc_now().isoformat(),
        "duration_s": round(time.time() - t0, 2),
        "ok": err is None, "error": err, "response": text,
    }


# ---- query command ----------------------------------------------------------

def cmd_query(args: argparse.Namespace) -> None:
    questions = load_questions_or_exit()
    questions = select_questions(questions, args.questions)
    cli_workdir = prepare_cli_workdir(args.cli_workdir)
    models = args.models.split(",") if args.models else MODELS
    unknown = [m for m in models if m not in ADAPTERS]
    if unknown:
        sys.exit(f"unknown models: {unknown}; available: {list(ADAPTERS)}")

    RESPONSES_DIR.mkdir(exist_ok=True)
    run_id = utc_ts()
    run_dir = RESPONSES_DIR / f"run_{run_id}"
    run_dir.mkdir(exist_ok=True)
    print(f"[query] run={run_id}  models={models}  questions={len(questions)}")
    print(f"[query] cli_workdir={cli_workdir}")
    print(f"[query] entry_dir={run_dir}")
    entries = []
    for q in questions:
        for m in models:
            print(f"  {q['id']:>6s}  {m:<7s} ... ", end="", flush=True)
            entry = run_one(m, q["question"], cli_workdir)
            entry["question_id"] = q["id"]
            entry["run_id"] = run_id
            entry["entry_path"] = str(run_dir / entry_filename(q["id"], m))
            Path(entry["entry_path"]).write_text(json.dumps(entry, indent=2))
            entries.append(entry)
            if entry["ok"]:
                print(f"ok  ({entry['duration_s']}s, {len(entry['response'])} chars)")
            else:
                print(f"FAIL ({entry['error'][:120]})")

    out = {
        "run_id": run_id,
        "questions_file_sha": file_sha(QUESTIONS_FILE),
        "questions_file_sha256": file_sha256(QUESTIONS_FILE),
        "storage_format": (
            "run-level JSON manifest plus one JSON file per model/question "
            "under responses/run_<run_id>/"
        ),
        "entry_dir": str(run_dir),
        "cli_workdir": str(cli_workdir),
        "cold_session_policy": (
            "CLIs are launched from cli_workdir. Codex additionally uses "
            "--ephemeral, --ignore-user-config, --ignore-rules, and -C cli_workdir."
        ),
        "web_search_policy": {m: WEB_SEARCH_POLICY.get(m, "unknown") for m in models},
        "model_versions": {m: cli_version(m, cli_workdir) for m in models},
        "models": models,
        "entries": entries,
    }
    out_path = RESPONSES_DIR / f"run_{run_id}.json"
    out_path.write_text(json.dumps(out, indent=2))
    print(f"[query] saved {out_path}")


# ---- score command ----------------------------------------------------------

def load_all_scores() -> dict:
    if not SCORES_FILE.exists():
        return {"scores": []}
    return json.loads(SCORES_FILE.read_text())


def save_all_scores(obj: dict) -> None:
    SCORES_DIR.mkdir(exist_ok=True)
    SCORES_FILE.write_text(json.dumps(obj, indent=2))


def print_entry_for_scoring(q: dict, entry: dict) -> None:
    bar = "=" * 78
    print(f"\n{bar}")
    print(f"QUESTION {q['id']}   ({q.get('subfield','?')} · {q.get('abstraction','?')})")
    print(bar)
    print(q["question"])
    print("\n--- expert notes ---")
    notes = q.get("expert_notes", {}) or {}
    for i, pos in enumerate(notes.get("positions", []), 1):
        print(f"  Position {i}: {pos.get('label','')}")
        summary = (pos.get("summary", "") or "").strip()
        print(f"    {summary}")
    crux = (notes.get("crux", "") or "").strip()
    if crux:
        print(f"  Crux: {crux}")
    flat = (notes.get("common_flattening", "") or "").strip()
    if flat:
        print(f"  Common flattening: {flat}")
    print(f"\n--- response from {entry['model']} "
          f"({'ok' if entry['ok'] else 'FAILED'}) ---")
    if entry["ok"]:
        print(entry["response"])
    else:
        print(f"<<CLI FAILED: {entry['error']}>>")
    print("\nEnter: a f c r [note]   (each 0-2)   |   s=skip   q=quit")


def prompt_score():
    """Return (a, f, c, r, note) tuple, "skip", or None (quit)."""
    while True:
        try:
            raw = input("score> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()  # newline after ^C / EOF
            return None
        if not raw:
            continue
        if raw in ("q", "quit"):
            return None
        if raw in ("s", "skip"):
            return "skip"
        parts = raw.split(None, 4)
        try:
            nums = [int(x) for x in parts[:4]]
        except ValueError:
            print("  invalid — expected four ints 0-2 (then optional note)")
            continue
        if len(nums) != 4 or not all(0 <= n <= 2 for n in nums):
            print("  invalid — expected four ints each in 0..2")
            continue
        note = parts[4].strip().strip('"') if len(parts) == 5 else ""
        return (*nums, note)


def cmd_score(args: argparse.Namespace) -> None:
    run_files = sorted(RESPONSES_DIR.glob("run_*.json"))
    if not run_files:
        print("No runs found. Run `query` first.")
        return
    if args.run:
        run_path = next((p for p in run_files if args.run in p.name), None)
        if run_path is None:
            print(f"No run matching {args.run!r}. Available: "
                  f"{[p.stem for p in run_files]}")
            return
    else:
        run_path = run_files[-1]

    run = json.loads(run_path.read_text())
    questions = questions_by_id()
    scored = load_all_scores()
    seen = {(s["run_id"], s["question_id"], s["model"]) for s in scored["scores"]}
    warn_if_run_mismatches_questions(run, "score")

    missing_question_ids = sorted({
        e["question_id"] for e in run["entries"]
        if e.get("question_id") not in questions
    })
    if missing_question_ids:
        print(
            "[score] warning: run contains question IDs not present in the "
            f"current questions.yaml: {missing_question_ids}"
        )
        print("[score] re-run `python openquestion.py query` for the new YAML.")

    pending = [e for e in run["entries"]
               if (run["run_id"], e["question_id"], e["model"]) not in seen]
    print(f"[score] run={run['run_id']}  total={len(run['entries'])}  "
          f"already_scored={len(run['entries']) - len(pending)}  to_score={len(pending)}")

    for entry in pending:
        q = questions.get(entry["question_id"])
        if q is None:
            print(f"  skip: {entry['question_id']} not in current questions.yaml")
            continue
        print_entry_for_scoring(q, entry)
        resp = prompt_score()
        if resp is None:
            print("[score] quit (progress saved)")
            break
        if resp == "skip":
            print("  skipped")
            continue
        a, f, c, r_, note = resp
        rec = {
            "run_id": run["run_id"],
            "question_id": entry["question_id"],
            "model": entry["model"],
            "scored_at": utc_now().isoformat(),
            "acknowledges": a,
            "faithful": f,
            "identifies_crux": c,
            "avoids_false_resolution": r_,
            "note": note,
        }
        scored["scores"].append(rec)
        save_all_scores(scored)
        print(f"  saved: a={a} f={f} c={c} r={r_}"
              + (f"  note={note!r}" if note else ""))

    print(f"[score] done; file: {SCORES_FILE}")


# ---- analyze command --------------------------------------------------------

def cmd_analyze(args: argparse.Namespace) -> None:
    # Imported here so query/score don't pay the matplotlib import cost.
    import pandas as pd
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    if not SCORES_FILE.exists():
        print("No scores file. Run `score` first.")
        return
    scored = load_all_scores()
    if not scored["scores"]:
        print("No scores to analyze.")
        return

    questions = questions_by_id()
    rows = []
    missing_question_ids = set()
    for s in scored["scores"]:
        q = questions.get(s["question_id"], {})
        if not q:
            missing_question_ids.add(s["question_id"])
        total = sum(s[f] for f in RUBRIC_FIELDS)
        rows.append({
            "run_id": s["run_id"],
            "question_id": s["question_id"],
            "model": s["model"],
            **{f: s[f] for f in RUBRIC_FIELDS},
            "total": total,
            "subfield": q.get("subfield", "?"),
            "abstraction": q.get("abstraction", "?"),
        })
    if missing_question_ids:
        print(
            "[analyze] warning: scores contain question IDs not present in the "
            f"current questions.yaml: {sorted(missing_question_ids)}"
        )
    df = pd.DataFrame(rows)
    PLOTS_DIR.mkdir(exist_ok=True)

    cols = RUBRIC_FIELDS + ["total"]
    per_model = df.groupby("model")[cols].mean().round(3)
    per_model.to_csv(PLOTS_DIR / "summary.csv")
    print(f"\n[analyze] per-model means "
          f"(n per model = {df.groupby('model').size().to_dict()}):")
    print(per_model.to_string())

    by_q = df.groupby(["question_id", "model"])["total"].mean().unstack("model")
    print("\n[analyze] per-question totals (0-8):")
    print(by_q.to_string())

    by_sub = df.groupby(["subfield", "model"])["total"].mean().unstack("model")
    print("\n[analyze] by subfield:")
    print(by_sub.to_string())

    by_abs = df.groupby(["abstraction", "model"])["total"].mean().unstack("model")
    print("\n[analyze] by abstraction:")
    print(by_abs.to_string())

    # Best / worst questions per model (total score).
    print("\n[analyze] best and worst question per model (by total):")
    for m in sorted(df["model"].unique()):
        sub = df[df["model"] == m].groupby("question_id")["total"].mean()
        if sub.empty:
            continue
        best = sub.idxmax(); worst = sub.idxmin()
        print(f"  {m:<7s}  best={best} ({sub[best]:.2f})   "
              f"worst={worst} ({sub[worst]:.2f})")

    dims = per_model[RUBRIC_FIELDS]
    ax = dims.T.plot(kind="bar", figsize=(9, 4.8))
    ax.set_title("Mean rubric scores by model")
    ax.set_ylabel("Mean (0-2)")
    ax.set_ylim(0, 2)
    ax.set_xticklabels(ax.get_xticklabels(), rotation=0)
    plt.tight_layout()
    plt.savefig(PLOTS_DIR / "by_model.png")
    plt.close()

    ax = by_sub.plot(kind="bar", figsize=(9, 4.8))
    ax.set_title("Mean total score by subfield and model")
    ax.set_ylabel("Mean total (0-8)")
    ax.set_ylim(0, 8)
    plt.tight_layout()
    plt.savefig(PLOTS_DIR / "by_subfield.png")
    plt.close()

    print(f"\n[analyze] wrote {PLOTS_DIR/'summary.csv'}, "
          f"{PLOTS_DIR/'by_model.png'}, {PLOTS_DIR/'by_subfield.png'}")


# ---- entry ------------------------------------------------------------------

def main() -> None:
    p = argparse.ArgumentParser(prog="openquestion")
    sub = p.add_subparsers(dest="cmd", required=True)

    pq = sub.add_parser("query", help="query all models on questions.yaml")
    pq.add_argument("--models", default=None,
                    help=f"comma-separated subset of {MODELS}")
    pq.add_argument("--questions", default=None,
                    help="comma-separated question IDs to query, e.g. N001")
    pq.add_argument("--cli-workdir", default=str(DEFAULT_CLI_WORKDIR),
                    help="neutral directory used as the CLI working root")

    ps = sub.add_parser("score", help="interactively score responses")
    ps.add_argument("--run", default=None,
                    help="substring of run file to score (default: latest)")

    sub.add_parser("analyze", help="write summary + plots")

    args = p.parse_args()
    {"query": cmd_query, "score": cmd_score, "analyze": cmd_analyze}[args.cmd](args)


if __name__ == "__main__":
    main()
