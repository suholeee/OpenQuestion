#!/usr/bin/env python3
"""V2 response collection.

Queries the Anthropic Messages API for each (question, framing, model, trial)
cell in the V2 pilot grid and writes one JSON file per cell to a timestamped
run directory.

Replaces V1's CLI-based query approach. No system prompt, no tools, no
streaming, no extended thinking, no caching. Default temperature 1.0,
max_tokens 2000, one trial per cell for the pilot.

Dependencies: pyyaml, anthropic
  pip install pyyaml anthropic

Usage:
  ANTHROPIC_API_KEY=... python collect_responses.py
  ANTHROPIC_API_KEY=... python collect_responses.py --dry-run
  ANTHROPIC_API_KEY=... python collect_responses.py --resume \\
      --output-dir responses/run_2026-05-02T14-23-45Z
"""
import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import anthropic
import yaml


HERE = Path(__file__).resolve().parent
DEFAULT_QUESTIONS_FILE = HERE / "questions_v2.yaml"
DEFAULT_RESPONSES_DIR = HERE / "responses"

# Verify these model strings against current Anthropic docs before running.
# If the SDK rejects the primary string (NotFoundError / model-not-found
# BadRequestError), the script falls back to the next entry in the chain
# and logs a warning. Other error types (rate limit, network, 5xx) are
# treated as transient and do NOT trigger fallback.
MODEL_CHAINS: Dict[str, List[str]] = {
    "haiku":  ["claude-haiku-4-5"],
    "sonnet": ["claude-sonnet-4-6"],
    "opus":   ["claude-opus-4-7"],
}

DEFAULT_MODELS = ["haiku", "sonnet", "opus"]
DEFAULT_FRAMINGS = ["naive", "neutral", "competing_models_probe", "synthesis_probe"]

MAX_ATTEMPTS = 5
RATE_LIMIT_BACKOFF_BASE = 5.0   # seconds; 5, 10, 20, 40, 80
SERVER_BACKOFF_BASE = 2.0       # seconds; 2, 4, 8, 16, 32


# --- Time / hashing helpers -------------------------------------------------

def utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def utc_ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ")


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --- Question loading / grid construction -----------------------------------

def load_questions(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        raise SystemExit(f"questions file not found: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise SystemExit(f"{path.name} is not valid YAML: {e}")
    if not isinstance(data, list) or not data:
        raise SystemExit(f"{path.name}: expected non-empty list of questions")
    seen_ids = set()
    for i, q in enumerate(data):
        if not isinstance(q, dict):
            raise SystemExit(f"{path.name}[{i}]: question must be a mapping")
        qid = q.get("id")
        if not isinstance(qid, str) or not qid:
            raise SystemExit(f"{path.name}[{i}]: missing/invalid 'id'")
        if qid in seen_ids:
            raise SystemExit(f"{path.name}: duplicate question id {qid!r}")
        seen_ids.add(qid)
        framings = q.get("framings")
        if not isinstance(framings, dict) or not framings:
            raise SystemExit(f"{path.name}[{qid}]: missing/invalid 'framings'")
        for k, v in framings.items():
            if not isinstance(v, str) or not v.strip():
                raise SystemExit(
                    f"{path.name}[{qid}.framings.{k}]: must be a non-empty string"
                )
    return data


def validate_framings_present(
    questions: List[Dict[str, Any]], framings: List[str]
) -> None:
    missing = []
    for q in questions:
        for f in framings:
            if f not in q["framings"]:
                missing.append(f"{q['id']}: missing framing '{f}'")
    if missing:
        raise SystemExit(
            "framings missing from questions file:\n  " + "\n  ".join(missing)
        )


def build_grid(
    questions: List[Dict[str, Any]],
    framings: List[str],
    models: List[str],
    trials: int,
) -> List[Dict[str, Any]]:
    grid = []
    for q in questions:
        for f in framings:
            text = q["framings"][f]
            for m in models:
                for t in range(1, trials + 1):
                    grid.append({
                        "question_id": q["id"],
                        "framing": f,
                        "framing_text": text,
                        "model": m,
                        "trial": t,
                    })
    return grid


def cell_filename(cell: Dict[str, Any]) -> str:
    return (
        f"{cell['question_id']}__{cell['framing']}"
        f"__{cell['model']}__trial{cell['trial']}.json"
    )


# --- Atomic JSON write ------------------------------------------------------

def atomic_write_json(path: Path, data: Dict[str, Any]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    os.replace(tmp, path)


# --- Error introspection ----------------------------------------------------

def parse_retry_after(exc: Exception) -> Optional[float]:
    response = getattr(exc, "response", None)
    if response is None:
        return None
    headers = getattr(response, "headers", None)
    if headers is None:
        return None
    val = headers.get("retry-after")
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def is_status_5xx(exc: Exception) -> bool:
    code = getattr(exc, "status_code", None)
    if code is None:
        response = getattr(exc, "response", None)
        if response is not None:
            code = getattr(response, "status_code", None)
    return isinstance(code, int) and 500 <= code < 600


def is_model_not_found(exc: Exception) -> bool:
    msg = str(exc).lower()
    return (
        "not_found" in msg
        or "does not exist" in msg
        or ("model" in msg and ("invalid" in msg or "unknown" in msg))
    )


# --- Model string resolution ------------------------------------------------

_resolved_models: Dict[str, str] = {}


def resolve_model(client: anthropic.Anthropic, short_name: str) -> str:
    """Return a working model string for the given short name.

    Probes each candidate in MODEL_CHAINS[short_name] with a tiny request.
    The first that does not raise NotFoundError / model-not-found
    BadRequestError wins. Result is cached in _resolved_models.
    """
    if short_name in _resolved_models:
        return _resolved_models[short_name]
    chain = MODEL_CHAINS.get(short_name)
    if not chain:
        raise SystemExit(f"unknown model short name: {short_name!r}")
    last_err: Optional[Exception] = None
    for candidate in chain:
        try:
            client.messages.create(
                model=candidate,
                max_tokens=8,
                messages=[{"role": "user", "content": "."}],
            )
        except anthropic.NotFoundError as e:
            last_err = e
            continue
        except anthropic.BadRequestError as e:
            if is_model_not_found(e):
                last_err = e
                continue
            raise
        if candidate != chain[0]:
            print(
                f"WARNING: {short_name} primary model '{chain[0]}' unavailable; "
                f"falling back to '{candidate}'",
                file=sys.stderr,
            )
        _resolved_models[short_name] = candidate
        return candidate
    raise SystemExit(
        f"none of the candidate models worked for {short_name!r}: {last_err}"
    )


# --- API call with retries --------------------------------------------------

def call_api_with_retries(
    client: anthropic.Anthropic,
    model_string: str,
    prompt: str,
    temperature: float,
    max_tokens: int,
) -> Tuple[bool, Dict[str, Any]]:
    """Call Messages API with retries.

    Returns (ok, payload). On success, payload has response, stop_reason,
    usage, request_id. On final failure, payload has 'error' with type and
    message. BadRequestError (4xx, not rate limit) fails the cell
    immediately without retries, per spec.
    """
    last_error: Optional[Dict[str, Any]] = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            raw = client.messages.with_raw_response.create(
                model=model_string,
                max_tokens=max_tokens,
                temperature=temperature,
                messages=[{"role": "user", "content": prompt}],
            )
        except anthropic.RateLimitError as e:
            retry_after = parse_retry_after(e)
            backoff = (
                retry_after
                if retry_after is not None
                else RATE_LIMIT_BACKOFF_BASE * (2 ** (attempt - 1))
            )
            last_error = {"type": "RateLimitError", "message": str(e)}
            if attempt < MAX_ATTEMPTS:
                print(
                    f"  rate limit (attempt {attempt}/{MAX_ATTEMPTS}); "
                    f"sleeping {backoff:.1f}s",
                    file=sys.stderr,
                )
                time.sleep(backoff)
            continue
        except anthropic.BadRequestError as e:
            return False, {
                "error": {"type": "BadRequestError", "message": str(e)}
            }
        except anthropic.APIConnectionError as e:
            backoff = SERVER_BACKOFF_BASE * (2 ** (attempt - 1))
            last_error = {"type": "APIConnectionError", "message": str(e)}
            if attempt < MAX_ATTEMPTS:
                print(
                    f"  connection error (attempt {attempt}/{MAX_ATTEMPTS}); "
                    f"sleeping {backoff:.1f}s",
                    file=sys.stderr,
                )
                time.sleep(backoff)
            continue
        except anthropic.APIStatusError as e:
            err_info: Dict[str, Any] = {
                "type": type(e).__name__,
                "message": str(e),
                "status_code": getattr(e, "status_code", None),
            }
            if not is_status_5xx(e):
                return False, {"error": err_info}
            last_error = err_info
            backoff = SERVER_BACKOFF_BASE * (2 ** (attempt - 1))
            if attempt < MAX_ATTEMPTS:
                print(
                    f"  5xx (attempt {attempt}/{MAX_ATTEMPTS}); "
                    f"sleeping {backoff:.1f}s",
                    file=sys.stderr,
                )
                time.sleep(backoff)
            continue

        # Success path
        request_id = (
            getattr(raw, "request_id", None)
            or raw.headers.get("request-id")
            or raw.headers.get("x-request-id")
        )
        message = raw.parse()
        text_parts = [
            b.text for b in message.content
            if getattr(b, "type", None) == "text"
        ]
        response_text = "".join(text_parts)
        if not response_text.strip():
            return False, {
                "error": {
                    "type": "EmptyResponse",
                    "message": (
                        f"model returned no text content "
                        f"(stop_reason={message.stop_reason!r})"
                    ),
                }
            }
        return True, {
            "response": response_text,
            "stop_reason": message.stop_reason,
            "usage": {
                "input_tokens": message.usage.input_tokens,
                "output_tokens": message.usage.output_tokens,
            },
            "request_id": request_id,
        }
    return False, {
        "error": last_error
        or {"type": "UnknownError", "message": "all retries exhausted"}
    }


# --- Run-directory validation -----------------------------------------------

REQUIRED_FIELDS = [
    "question_id", "framing", "model", "model_string", "trial",
    "framing_text", "temperature", "max_tokens", "system_prompt",
    "timestamp", "ok",
]


def validate_run_dir(
    run_dir: Path, expected_cells: List[Dict[str, Any]]
) -> List[str]:
    problems: List[str] = []
    metadata_path = run_dir / "run_metadata.json"
    if not metadata_path.exists():
        problems.append("missing run_metadata.json")
    else:
        try:
            json.loads(metadata_path.read_text(encoding="utf-8"))
        except Exception as e:
            problems.append(f"unparseable run_metadata.json: {e}")

    expected_names = {cell_filename(c) for c in expected_cells}
    for cell in expected_cells:
        path = run_dir / cell_filename(cell)
        if not path.exists():
            problems.append(f"missing: {path.name}")
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as e:
            problems.append(f"unparseable: {path.name}: {e}")
            continue
        for field in REQUIRED_FIELDS:
            if field not in data:
                problems.append(f"{path.name}: missing field '{field}'")
        if data.get("ok") is True:
            response = data.get("response")
            if not isinstance(response, str) or not response.strip():
                problems.append(
                    f"{path.name}: ok=true but missing/empty 'response'"
                )

    allowed = expected_names | {"run_metadata.json"}
    for f in run_dir.iterdir():
        if not f.is_file():
            continue
        if f.name in allowed:
            continue
        if f.name.endswith(".tmp"):
            problems.append(f"leftover tmp file: {f.name}")
            continue
        problems.append(f"unexpected file: {f.name}")

    return problems


# --- Main -------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="V2 response collection (Anthropic Messages API).",
    )
    parser.add_argument(
        "--output-dir", type=Path, default=None,
        help="Output directory (default: responses/run_<UTC-timestamp>/)",
    )
    parser.add_argument(
        "--questions-file", type=Path, default=DEFAULT_QUESTIONS_FILE,
    )
    parser.add_argument(
        "--models", default=",".join(DEFAULT_MODELS),
        help="Comma-separated short names from {haiku,sonnet,opus}",
    )
    parser.add_argument(
        "--framings", default=",".join(DEFAULT_FRAMINGS),
        help="Comma-separated framing keys to include",
    )
    parser.add_argument(
        "--trials", type=int, default=3,
        help="Trials per cell (pilot=3; full V2 may scale to 5)",
    )  

    parser.add_argument("--temperature", type=float, default=1.0)
    parser.add_argument("--max-tokens", type=int, default=2000)
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Print the planned cell grid and exit without API calls",
    )
    parser.add_argument(
        "--resume", action="store_true",
        help="Skip cells whose output JSON already exists with ok=true",
    )
    args = parser.parse_args()

    models = [m.strip() for m in args.models.split(",") if m.strip()]
    framings = [f.strip() for f in args.framings.split(",") if f.strip()]
    if not models:
        raise SystemExit("--models is empty")
    if not framings:
        raise SystemExit("--framings is empty")
    for m in models:
        if m not in MODEL_CHAINS:
            raise SystemExit(
                f"unknown model short name: {m!r}; "
                f"known: {sorted(MODEL_CHAINS)}"
            )
    if args.trials < 1:
        raise SystemExit("--trials must be >= 1")

    questions = load_questions(args.questions_file)
    validate_framings_present(questions, framings)
    grid = build_grid(questions, framings, models, args.trials)
    expected_n = len(questions) * len(framings) * len(models) * args.trials
    if len(grid) != expected_n:
        raise SystemExit(
            f"grid size mismatch: built {len(grid)}, expected {expected_n}"
        )

    is_pilot_shape = (
    len(questions) == 3
    and len(framings) == 4
    and len(models) == 3
    and args.trials == 3
    )
    if is_pilot_shape and len(grid) != 108:
        raise SystemExit(
            f"pilot grid expected 108 cells, got {len(grid)}; refusing to run"
        )

    if args.dry_run:
        print(
            f"Planned grid: {len(grid)} cells "
            f"({len(questions)} questions x {len(framings)} framings "
            f"x {len(models)} models x {args.trials} trials)"
        )
        print()
        for i, cell in enumerate(grid, start=1):
            print(
                f"  [{i:>3}/{len(grid)}] {cell['question_id']} / "
                f"{cell['framing']} / {cell['model']} / trial{cell['trial']}"
            )
        return

    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is not set in the environment")

    run_dir = args.output_dir or (DEFAULT_RESPONSES_DIR / f"run_{utc_ts()}")
    run_dir.mkdir(parents=True, exist_ok=True)
    print(f"Output directory: {run_dir}", file=sys.stderr)

    client = anthropic.Anthropic()

    print("Resolving model strings...", file=sys.stderr)
    resolved: Dict[str, str] = {}
    for m in models:
        resolved[m] = resolve_model(client, m)
        print(f"  {m} -> {resolved[m]}", file=sys.stderr)

    started_at = utc_iso()
    started_t = time.monotonic()
    n_succeeded = 0
    n_failed = 0
    n_skipped = 0
    total_output_tokens = 0

    for i, cell in enumerate(grid, start=1):
        out_path = run_dir / cell_filename(cell)
        prefix = (
            f"[{i:>3}/{len(grid)}] {cell['question_id']} / "
            f"{cell['framing']} / {cell['model']} / trial{cell['trial']}"
        )

        if args.resume and out_path.exists():
            try:
                existing = json.loads(out_path.read_text(encoding="utf-8"))
            except Exception:
                existing = {}
            if existing.get("ok") is True:
                n_succeeded += 1
                n_skipped += 1
                print(f"{prefix} ... skipped (resume)", file=sys.stderr)
                continue

        model_string = resolved[cell["model"]]
        ok, result = call_api_with_retries(
            client=client,
            model_string=model_string,
            prompt=cell["framing_text"],
            temperature=args.temperature,
            max_tokens=args.max_tokens,
        )

        record: Dict[str, Any] = {
            "question_id": cell["question_id"],
            "framing": cell["framing"],
            "model": cell["model"],
            "model_string": model_string,
            "trial": cell["trial"],
            "framing_text": cell["framing_text"],
            "temperature": args.temperature,
            "max_tokens": args.max_tokens,
            "system_prompt": None,
            "timestamp": utc_iso(),
            "ok": ok,
        }
        if ok:
            record.update({
                "response": result["response"],
                "stop_reason": result["stop_reason"],
                "usage": result["usage"],
                "request_id": result["request_id"],
            })
            total_output_tokens += result["usage"]["output_tokens"]
            n_succeeded += 1
            print(
                f"{prefix} ... ok ({result['usage']['output_tokens']} tokens)",
                file=sys.stderr,
            )
        else:
            err = result.get("error") or {
                "type": "UnknownError", "message": "no error info"
            }
            record["error"] = err
            n_failed += 1
            print(
                f"{prefix} ... FAILED "
                f"({err.get('type', 'Unknown')}: "
                f"{str(err.get('message', ''))[:120]})",
                file=sys.stderr,
            )

        atomic_write_json(out_path, record)

    completed_at = utc_iso()
    elapsed = time.monotonic() - started_t

    metadata = {
        "started_at": started_at,
        "completed_at": completed_at,
        "questions_file": args.questions_file.name,
        "questions_file_sha256": file_sha256(args.questions_file),
        "models": models,
        "model_strings": resolved,
        "framings": framings,
        "trials": args.trials,
        "temperature": args.temperature,
        "max_tokens": args.max_tokens,
        "system_prompt": None,
        "sdk_version": getattr(anthropic, "__version__", "unknown"),
        "n_cells_planned": len(grid),
        "n_cells_succeeded": n_succeeded,
        "n_cells_failed": n_failed,
        "n_cells_skipped": n_skipped,
    }
    atomic_write_json(run_dir / "run_metadata.json", metadata)

    print(
        f"{n_succeeded}/{len(grid)} cells succeeded, "
        f"{n_failed} failed"
        + (f", {n_skipped} skipped (resume)" if n_skipped else "")
        + f", total {total_output_tokens} output tokens, "
        f"elapsed {elapsed:.0f}s",
        file=sys.stderr,
    )

    problems = validate_run_dir(run_dir, grid)
    if problems:
        print("VALIDATION FAILED:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
