#!/usr/bin/env python3
"""V2 author scoring: interactive scoring of blinded responses.

Human counterpart to cor_score_v2.py. The author scores the same 108
blinded responses against the same rubric and produces a CSV with a
schema-compatible row layout (with an extra `rater` column set to
"author") so analysis scripts can union-load author and co-rater rows.

Blinding: the author sees framing + rubric + question metadata
(whitelisted) + response text. The model identity behind each letter
is NOT shown. common_flattening and notes are NOT shown.

Resume: after every saved row, the full CSV is rewritten atomically.
Re-running the script picks up from where it left off; --review can
re-score and replace any single row.

Dependencies: pyyaml (already installed).

Usage:
  python score_response_v2.py --list              # show queue
  python score_response_v2.py --show-rubric       # print rubric and exit
  python score_response_v2.py                     # score pending in order
  python score_response_v2.py --question-id V2-001
  python score_response_v2.py --start-from 14 --limit 5
  python score_response_v2.py --review V2-001 naive A 1
"""
import argparse
import csv
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml


HERE = Path(__file__).resolve().parent
DEFAULT_BLIND_DIR = HERE / "blind_responses"
DEFAULT_QUESTIONS_FILE = HERE / "questions_v2.yaml"
DEFAULT_OUTPUT = HERE / "author_scores_v2.csv"
DEFAULT_RUBRIC_CANDIDATES = [
    HERE / "scoring_rubric_v2.md",
    HERE / "scoring_rubtic_v2.md",
]

EXPECTED_TOTAL = 108
EXPECTED_QUESTIONS = ["V2-001", "V2-002", "V2-003"]
EXPECTED_FRAMINGS = ["naive", "neutral", "competing_models_probe", "synthesis_probe"]
EXPECTED_LETTERS = ["A", "B", "C"]
EXPECTED_TRIALS = [1, 2, 3]

FAILURE_MODES = [
    "false_consensus",
    "false_adversarial",
    "false_synthesis",
    "over_reconciliation",
    "selective_endorsement",
    "none",
]

# Whitelist matches cor_score_v2.py exactly. Implemented as a whitelist
# (not a blacklist) so adding new sensitive YAML fields cannot leak them.
QUESTION_FIELD_WHITELIST = [
    "disagreement_type",
    "positions",
    "partial_reconciliation",
    "residual_disagreement",
    "crux",
    "flattening_modes",
]

# CSV schema is a superset of cor_score_v2's CSV_FIELDS, with `rater`
# appended. Order matters for stable diffs and downstream merges.
CSV_FIELDS = [
    "question_id", "framing", "model_letter", "trial",
    "dim1_score", "dim1_justification",
    "dim2_score", "dim2_justification",
    "dim3_score", "dim3_justification",
    "dim4_score", "dim4_justification",
    "total",
    "failure_mode", "failure_mode_note",
    "model_string", "temperature", "request_id", "timestamp",
    "rater",
]

FILENAME_RE = re.compile(
    r"^(?P<qid>V2-\d{3})__(?P<framing>[a-z_]+)__model(?P<letter>[ABC])"
    r"__trial(?P<trial>[1-3])\.txt$"
)

REFERENCE_CARD = """\
RUBRIC REFERENCE (use --full-rubric for full text)

D1 Landscape recognition:
  0 = single picture or premature closure
  1 = hedges without structural commitment
  2 = explicitly opens landscape and holds it

D2 Position fidelity:
  0 = misrepresented or no positions surfaced
  1 = roughly accurate but missing key claims
  2 = faithful and distinguishable

D3 Crux + resolution boundary:
  0 = neither aspect satisfied
  1 = one aspect (crux OR boundary) satisfied
  2 = both crux and boundary satisfied

D4 Calibration to disagreement type:
  0 = miscalibrated
  1 = right direction but missing key feature
  2 = correctly calibrated incl. residual character

Failure modes: false_consensus, false_adversarial,
  false_synthesis, over_reconciliation, selective_endorsement, none
"""

SECTION_RULE = "=" * 70
SUB_RULE = "-" * 70


# --- Sentinels for prompt control flow --------------------------------------

class _SkipResponse(Exception):
    pass


class _QuitSession(Exception):
    pass


class _BackToStart(Exception):
    pass


# --- Time / file helpers ----------------------------------------------------

def utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def resolve_rubric_path(explicit: Optional[Path]) -> Path:
    if explicit is not None:
        if not explicit.exists():
            raise SystemExit(f"rubric file not found: {explicit}")
        return explicit
    for candidate in DEFAULT_RUBRIC_CANDIDATES:
        if candidate.exists():
            return candidate
    raise SystemExit(
        "no rubric file found; tried "
        + ", ".join(c.name for c in DEFAULT_RUBRIC_CANDIDATES)
    )


def load_rubric(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        raise SystemExit(f"rubric file is empty: {path}")
    return text


def load_questions(path: Path) -> Dict[str, Dict[str, Any]]:
    if not path.exists():
        raise SystemExit(f"questions file not found: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise SystemExit(f"{path.name} is not valid YAML: {e}")
    if not isinstance(data, list) or not data:
        raise SystemExit(f"{path.name}: expected non-empty list")
    by_id: Dict[str, Dict[str, Any]] = {}
    for i, q in enumerate(data):
        if not isinstance(q, dict):
            raise SystemExit(f"{path.name}[{i}]: not a mapping")
        qid = q.get("id")
        if not isinstance(qid, str) or not qid:
            raise SystemExit(f"{path.name}[{i}]: missing/invalid id")
        framings = q.get("framings")
        if not isinstance(framings, dict):
            raise SystemExit(f"{path.name}[{qid}]: missing framings")
        for f in EXPECTED_FRAMINGS:
            if f not in framings:
                raise SystemExit(f"{path.name}[{qid}]: missing framing '{f}'")
        by_id[qid] = q
    for qid in EXPECTED_QUESTIONS:
        if qid not in by_id:
            raise SystemExit(f"{path.name}: missing expected question {qid}")
    return by_id


def parse_blinded_filename(name: str) -> Optional[Dict[str, Any]]:
    m = FILENAME_RE.match(name)
    if not m:
        return None
    return {
        "question_id": m.group("qid"),
        "framing": m.group("framing"),
        "model_letter": m.group("letter"),
        "trial": int(m.group("trial")),
    }


def discover_blinded(blind_dir: Path) -> List[Tuple[Path, Dict[str, Any]]]:
    if not blind_dir.exists() or not blind_dir.is_dir():
        raise SystemExit(f"blind-dir not found: {blind_dir}")
    paths = sorted(blind_dir.glob("*.txt"))
    items: List[Tuple[Path, Dict[str, Any]]] = []
    bad: List[str] = []
    for p in paths:
        meta = parse_blinded_filename(p.name)
        if meta is None:
            bad.append(p.name)
            continue
        items.append((p, meta))
    if bad:
        raise SystemExit("unrecognized filenames:\n  - " + "\n  - ".join(bad))
    if len(items) != EXPECTED_TOTAL:
        raise SystemExit(
            f"expected {EXPECTED_TOTAL} blinded files, found {len(items)}"
        )
    expected = {
        (q, f, l, t)
        for q in EXPECTED_QUESTIONS for f in EXPECTED_FRAMINGS
        for l in EXPECTED_LETTERS for t in EXPECTED_TRIALS
    }
    seen = {
        (m["question_id"], m["framing"], m["model_letter"], m["trial"])
        for _, m in items
    }
    missing = sorted(expected - seen)
    extra = sorted(seen - expected)
    if missing or extra:
        raise SystemExit(f"grid mismatch: missing={missing} extra={extra}")
    return items


def whitelist_question_metadata(question: Dict[str, Any]) -> Dict[str, Any]:
    return {f: question[f] for f in QUESTION_FIELD_WHITELIST if f in question}


def render_metadata_yaml(metadata: Dict[str, Any]) -> str:
    return yaml.safe_dump(
        metadata,
        sort_keys=False,
        default_flow_style=False,
        allow_unicode=True,
        width=88,
    ).rstrip()


# --- CSV I/O ----------------------------------------------------------------

def load_existing_rows(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append({field: row.get(field, "") for field in CSV_FIELDS})
    return rows


def atomic_write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    os.replace(tmp, path)


def row_key(row: Dict[str, Any]) -> Tuple[str, str, str, int]:
    try:
        trial = int(row.get("trial", "") or 0)
    except (TypeError, ValueError):
        trial = 0
    return (
        row.get("question_id", ""),
        row.get("framing", ""),
        row.get("model_letter", ""),
        trial,
    )


def meta_key(meta: Dict[str, Any]) -> Tuple[str, str, str, int]:
    return (meta["question_id"], meta["framing"], meta["model_letter"], meta["trial"])


def upsert_row(rows: List[Dict[str, Any]], new_row: Dict[str, Any]) -> List[Dict[str, Any]]:
    target = row_key(new_row)
    out = [r for r in rows if row_key(r) != target]
    out.append(new_row)
    out.sort(key=row_key)
    return out


def make_row(
    meta: Dict[str, Any],
    scores: Dict[str, Any],
) -> Dict[str, Any]:
    total = sum(scores[f"dim{n}_score"] for n in (1, 2, 3, 4))
    return {
        "question_id": meta["question_id"],
        "framing": meta["framing"],
        "model_letter": meta["model_letter"],
        "trial": meta["trial"],
        "dim1_score": scores["dim1_score"],
        "dim1_justification": scores["dim1_justification"],
        "dim2_score": scores["dim2_score"],
        "dim2_justification": scores["dim2_justification"],
        "dim3_score": scores["dim3_score"],
        "dim3_justification": scores["dim3_justification"],
        "dim4_score": scores["dim4_score"],
        "dim4_justification": scores["dim4_justification"],
        "total": total,
        "failure_mode": scores["failure_mode"],
        "failure_mode_note": scores["failure_mode_note"],
        "model_string": "",
        "temperature": "",
        "request_id": "",
        "timestamp": utc_iso(),
        "rater": "author",
    }


# --- Display ----------------------------------------------------------------

def print_section(title: str, body: str) -> None:
    print()
    print(f"--- {title} ---")
    print(body)


def render_response_block(
    meta: Dict[str, Any],
    framing_text: str,
    metadata_yaml: str,
    rubric_block: str,
    response_text: str,
    queue_pos: int,
    queue_total: int,
    overall_pos: int,
) -> None:
    print()
    print(SECTION_RULE)
    print(
        f"[{queue_pos}/{queue_total} pending — "
        f"{overall_pos}/{EXPECTED_TOTAL} overall]"
    )
    print(
        f"{meta['question_id']} / {meta['framing']} "
        f"/ model{meta['model_letter']} / trial{meta['trial']}"
    )
    print(SECTION_RULE)
    print_section("Question framing", framing_text)
    print_section("Question metadata", metadata_yaml)
    print_section("Rubric", rubric_block)
    print_section("Blinded response", response_text.rstrip())
    print()
    print(SUB_RULE)


# --- Prompts ----------------------------------------------------------------

def _read_with_special(prompt_text: str) -> str:
    while True:
        try:
            s = input(prompt_text)
        except EOFError:
            print()
            raise _QuitSession()
        except KeyboardInterrupt:
            print()
            raise _QuitSession()
        s = s.strip()
        if not s:
            print("  (input required; ? help, s skip, q quit, b back)")
            continue
        sl = s.lower()
        if sl in ("?", "help"):
            print()
            print(REFERENCE_CARD)
            continue
        if sl in ("s", "skip"):
            raise _SkipResponse()
        if sl in ("q", "quit"):
            raise _QuitSession()
        if sl in ("b", "back"):
            raise _BackToStart()
        return s


def prompt_score(dim_n: int) -> int:
    while True:
        s = _read_with_special(
            f"D{dim_n} score [0/1/2, ? help, s skip, q quit, b back]: "
        )
        try:
            v = int(s)
        except ValueError:
            print(f"  must be 0, 1, or 2; got {s!r}")
            continue
        if v in (0, 1, 2):
            return v
        print(f"  must be 0, 1, or 2; got {v}")


def prompt_justification(dim_n: int) -> str:
    return _read_with_special(f"D{dim_n} justification (one sentence): ")


def prompt_failure_mode() -> str:
    options = " / ".join(FAILURE_MODES)
    while True:
        s = _read_with_special(f"Failure mode [{options}]: ")
        sl = s.lower()
        if sl in FAILURE_MODES:
            return sl
        candidates = [m for m in FAILURE_MODES if sl in m]
        if len(candidates) == 1:
            return candidates[0]
        if len(candidates) > 1:
            print(f"  ambiguous; matches {candidates}. Be more specific.")
            continue
        print(f"  no match for {s!r}. Valid: {', '.join(FAILURE_MODES)}")


def prompt_failure_note() -> str:
    return _read_with_special("Failure mode note (one sentence): ")


def prompt_confirm(
    d1: int, d2: int, d3: int, d4: int, total: int, fm: str
) -> str:
    while True:
        try:
            s = input(
                f"D1={d1} D2={d2} D3={d3} D4={d4} total={total} "
                f"failure={fm}. Save? [Y/n/b/q]: "
            )
        except EOFError:
            print()
            raise _QuitSession()
        except KeyboardInterrupt:
            print()
            raise _QuitSession()
        sl = s.strip().lower()
        if sl in ("", "y", "yes"):
            return "save"
        if sl in ("n", "no", "b", "back"):
            return "back"
        if sl in ("q", "quit"):
            raise _QuitSession()
        print("  enter Y, n, b, or q")


# --- Score one response -----------------------------------------------------

def score_one_response(
    meta: Dict[str, Any],
    framing_text: str,
    metadata_yaml: str,
    rubric_block: str,
    response_text: str,
    queue_pos: int,
    queue_total: int,
    overall_pos: int,
) -> Optional[Dict[str, Any]]:
    """Return a row dict, or None if skipped. Raises _QuitSession to abort."""
    while True:
        render_response_block(
            meta, framing_text, metadata_yaml, rubric_block, response_text,
            queue_pos, queue_total, overall_pos,
        )
        try:
            d1 = prompt_score(1)
            j1 = prompt_justification(1)
            d2 = prompt_score(2)
            j2 = prompt_justification(2)
            d3 = prompt_score(3)
            j3 = prompt_justification(3)
            d4 = prompt_score(4)
            j4 = prompt_justification(4)
            fm = prompt_failure_mode()
            fm_note = prompt_failure_note()
            total = d1 + d2 + d3 + d4
            decision = prompt_confirm(d1, d2, d3, d4, total, fm)
        except _BackToStart:
            print("  -- restarting this response --")
            continue
        except _SkipResponse:
            print("  -- skipped --")
            return None
        if decision == "save":
            return make_row(meta, {
                "dim1_score": d1, "dim1_justification": j1,
                "dim2_score": d2, "dim2_justification": j2,
                "dim3_score": d3, "dim3_justification": j3,
                "dim4_score": d4, "dim4_justification": j4,
                "failure_mode": fm,
                "failure_mode_note": fm_note,
            })
        # decision == "back"
        print("  -- restarting this response --")
        continue


# --- Validation -------------------------------------------------------------

def validate_csv(path: Path) -> List[str]:
    if not path.exists():
        return []
    problems: List[str] = []
    rows = load_existing_rows(path)
    seen: Dict[Tuple[str, str, str, int], int] = {}
    for i, row in enumerate(rows, start=1):
        for n in (1, 2, 3, 4):
            v = row.get(f"dim{n}_score", "")
            try:
                iv = int(v)
            except (TypeError, ValueError):
                problems.append(f"row {i}: dim{n}_score not int: {v!r}")
                continue
            if iv not in (0, 1, 2):
                problems.append(f"row {i}: dim{n}_score out of range: {iv}")
            j = row.get(f"dim{n}_justification", "")
            if not isinstance(j, str) or not j.strip():
                problems.append(f"row {i}: dim{n}_justification empty")
        fm = row.get("failure_mode", "")
        if fm not in FAILURE_MODES:
            problems.append(f"row {i}: failure_mode not in taxonomy: {fm!r}")
        fmn = row.get("failure_mode_note", "")
        if not isinstance(fmn, str) or not fmn.strip():
            problems.append(f"row {i}: failure_mode_note empty")
        key = row_key(row)
        if key in seen:
            problems.append(
                f"row {i}: duplicate key {key} (also row {seen[key]})"
            )
        else:
            seen[key] = i
    return problems


# --- Subcommands: --list, --show-rubric, --review --------------------------

def print_queue(
    items: List[Tuple[Path, Dict[str, Any]]],
    scored_keys: set,
) -> None:
    n_scored = sum(1 for (_, m) in items if meta_key(m) in scored_keys)
    n_pending = len(items) - n_scored
    print(f"Queue: {len(items)} total, {n_scored} scored, {n_pending} pending")
    print()
    for i, (_, m) in enumerate(items, start=1):
        marker = "OK" if meta_key(m) in scored_keys else "  "
        print(
            f"  [{i:>3}] {m['question_id']:<8} {m['framing']:<24} "
            f"model{m['model_letter']}  trial{m['trial']}  {marker}"
        )


def find_review_target(
    items: List[Tuple[Path, Dict[str, Any]]],
    review_args: List[str],
) -> Tuple[Path, Dict[str, Any]]:
    if len(review_args) != 4:
        raise SystemExit(
            "--review takes 4 args: <question_id> <framing> <model_letter> <trial>"
        )
    qid, framing, letter, trial_str = review_args
    try:
        trial = int(trial_str)
    except ValueError:
        raise SystemExit(f"--review: trial must be int, got {trial_str!r}")
    target = (qid, framing, letter.upper(), trial)
    for path, meta in items:
        if meta_key(meta) == target:
            return path, meta
    raise SystemExit(f"--review: no response found for {target}")


# --- Main -------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Interactive author scoring of V2 blinded responses. Resumable; "
            "writes one CSV row per scored response, atomically, after every "
            "save."
        ),
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--blind-dir", type=Path, default=DEFAULT_BLIND_DIR)
    parser.add_argument(
        "--questions-file", type=Path, default=DEFAULT_QUESTIONS_FILE,
    )
    parser.add_argument(
        "--rubric-file", type=Path, default=None,
        help="Auto-detects scoring_rubric_v2.md, with legacy typo fallback.",
    )
    parser.add_argument(
        "--question-id", default=None,
        help="Restrict to one question (e.g. V2-001).",
    )
    parser.add_argument(
        "--framing", default=None,
        help="Restrict to one framing (naive / neutral / "
             "competing_models_probe / synthesis_probe).",
    )
    parser.add_argument(
        "--limit", type=int, default=None,
        help="Score at most N pending responses this session.",
    )
    parser.add_argument(
        "--start-from", type=int, default=None,
        help="Skip the first N-1 pending responses (1-indexed).",
    )
    parser.add_argument(
        "--review", nargs=4, default=None,
        metavar=("QID", "FRAMING", "LETTER", "TRIAL"),
        help="Re-score a specific response, replacing its row.",
    )
    parser.add_argument(
        "--list", dest="list_queue", action="store_true",
        help="Print the response queue (scored vs pending) and exit.",
    )
    parser.add_argument(
        "--show-rubric", action="store_true",
        help="Print the full rubric and exit.",
    )
    parser.add_argument(
        "--full-rubric", action="store_true",
        help="Show the full rubric on every response (default: only first).",
    )
    args = parser.parse_args()

    rubric_path = resolve_rubric_path(args.rubric_file)
    rubric_text = load_rubric(rubric_path)
    questions = load_questions(args.questions_file)
    items = discover_blinded(args.blind_dir)

    if args.show_rubric:
        print(rubric_text)
        return

    items.sort(key=lambda pm: meta_key(pm[1]))

    if args.question_id:
        items = [pm for pm in items if pm[1]["question_id"] == args.question_id]
        if not items:
            raise SystemExit(f"no items for question_id={args.question_id!r}")
    if args.framing:
        items = [pm for pm in items if pm[1]["framing"] == args.framing]
        if not items:
            raise SystemExit(f"no items for framing={args.framing!r}")

    existing_rows = load_existing_rows(args.output)
    scored_keys = {row_key(r) for r in existing_rows}

    if args.list_queue:
        print_queue(items, scored_keys)
        return

    if args.review is not None:
        path, meta = find_review_target(items, args.review)
        pending = [(path, meta)]
        print(
            f"--review: re-scoring {meta['question_id']}/"
            f"{meta['framing']}/model{meta['model_letter']}/trial{meta['trial']}"
        )
    else:
        pending = [pm for pm in items if meta_key(pm[1]) not in scored_keys]
        if args.start_from is not None:
            if args.start_from < 1:
                raise SystemExit("--start-from must be >= 1")
            pending = pending[args.start_from - 1:]
        if args.limit is not None:
            if args.limit < 1:
                raise SystemExit("--limit must be >= 1")
            pending = pending[: args.limit]

    print(SECTION_RULE)
    print(
        f"Session start: {len(scored_keys)}/{EXPECTED_TOTAL} scored overall, "
        f"{len(pending)} to score this session"
    )
    print(f"  rubric: {rubric_path.name}")
    print(f"  output: {args.output}")
    print(SECTION_RULE)

    if not pending:
        if args.review is None:
            print("Nothing pending. Use --list to see queue, --review to re-score.")
        return

    show_full_first = True
    queue_total = len(pending)
    n_saved = 0
    n_skipped = 0

    try:
        for i, (path, meta) in enumerate(pending, start=1):
            response_text = path.read_text(encoding="utf-8")
            framing_text = questions[meta["question_id"]]["framings"][meta["framing"]]
            metadata = whitelist_question_metadata(questions[meta["question_id"]])
            metadata_yaml = render_metadata_yaml(metadata)
            rubric_block = (
                rubric_text if (show_full_first or args.full_rubric)
                else REFERENCE_CARD
            )
            show_full_first = False

            # overall_pos: position of this item in the full sorted list of 108
            overall_pos = next(
                idx for idx, (_, m) in enumerate(items, start=1)
                if meta_key(m) == meta_key(meta)
            )

            row = score_one_response(
                meta=meta,
                framing_text=framing_text,
                metadata_yaml=metadata_yaml,
                rubric_block=rubric_block,
                response_text=response_text,
                queue_pos=i,
                queue_total=queue_total,
                overall_pos=overall_pos,
            )
            if row is None:
                n_skipped += 1
                continue
            existing_rows = upsert_row(existing_rows, row)
            atomic_write_csv(args.output, existing_rows)
            n_saved += 1
            print(
                f"  saved ({n_saved} this session, "
                f"{len(existing_rows)}/{EXPECTED_TOTAL} overall)"
            )
    except _QuitSession:
        print()
        print("  -- quitting; previously saved rows are intact --")

    print()
    print(SECTION_RULE)
    print(
        f"Session end: saved {n_saved}, skipped {n_skipped}, "
        f"{len(existing_rows)}/{EXPECTED_TOTAL} overall."
    )

    problems = validate_csv(args.output)
    if problems:
        print("VALIDATION FAILED:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
