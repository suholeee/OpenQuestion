#!/usr/bin/env python3
"""V2 co-rater: independent LLM scoring of blinded responses.

Calls Claude Opus 4.7 via the Anthropic Messages API to score each of the
108 blinded responses against the V2 rubric. Writes one CSV row per
response. The script handles a single run; invoke three times with
different --output paths to collect three independent rubric
self-consistency passes.

Field whitelist for question metadata in the prompt:
  framings.<framing>, disagreement_type, positions, partial_reconciliation
  (when present), residual_disagreement (when present), crux,
  flattening_modes.
Excluded by design: common_flattening (this is the false_consensus
answer key), notes (author commentary), id/topic/subfield (irrelevant
to scoring).

Dependencies: anthropic, pyyaml (both already in requirements.txt).

Usage:
  ANTHROPIC_API_KEY=... python cor_score_v2.py --output cor_scores_v2_run1.csv
  ANTHROPIC_API_KEY=... python cor_score_v2.py --dry-run            # preview prompt
  ANTHROPIC_API_KEY=... python cor_score_v2.py --output ... --limit 3  # debug
"""
import argparse
import csv
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import anthropic
import yaml


HERE = Path(__file__).resolve().parent
DEFAULT_BLIND_DIR = HERE / "blind_responses"
DEFAULT_QUESTIONS_FILE = HERE / "questions_v2.yaml"
# Accept the historical misspelling as a fallback for older local copies.
DEFAULT_RUBRIC_CANDIDATES = [
    HERE / "scoring_rubric_v2.md",
    HERE / "scoring_rubtic_v2.md",
]

DEFAULT_MODEL = "claude-opus-4-7"
DEFAULT_TEMPERATURE = 0.5
DEFAULT_MAX_TOKENS = 1500
DEFAULT_RETRIES = 3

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

API_FAILURE_SENTINEL = "_API_FAILURE"

CSV_FIELDS = [
    "question_id", "framing", "model_letter", "trial",
    "dim1_score", "dim1_justification",
    "dim2_score", "dim2_justification",
    "dim3_score", "dim3_justification",
    "dim4_score", "dim4_justification",
    "total",
    "failure_mode", "failure_mode_note",
    "model_string", "temperature", "request_id", "timestamp",
]

# Question-metadata whitelist; ordering preserved when rendering to the prompt.
QUESTION_FIELD_WHITELIST = [
    "disagreement_type",
    "positions",
    "partial_reconciliation",
    "residual_disagreement",
    "crux",
    "flattening_modes",
]

FILENAME_RE = re.compile(
    r"^(?P<qid>V2-\d{3})__(?P<framing>[a-z_]+)__model(?P<letter>[ABC])"
    r"__trial(?P<trial>[1-3])\.txt$"
)

MAX_ATTEMPTS_BASE_DELAY_RATE_LIMIT = 5.0
MAX_ATTEMPTS_BASE_DELAY_SERVER = 2.0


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
        + ", ".join(str(c.name) for c in DEFAULT_RUBRIC_CANDIDATES)
    )


# --- Inputs -----------------------------------------------------------------

def load_questions(path: Path) -> Dict[str, Dict[str, Any]]:
    if not path.exists():
        raise SystemExit(f"questions file not found: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise SystemExit(f"{path.name} is not valid YAML: {e}")
    if not isinstance(data, list) or not data:
        raise SystemExit(f"{path.name}: expected non-empty list of questions")
    by_id: Dict[str, Dict[str, Any]] = {}
    for i, q in enumerate(data):
        if not isinstance(q, dict):
            raise SystemExit(f"{path.name}[{i}]: question must be a mapping")
        qid = q.get("id")
        if not isinstance(qid, str) or not qid:
            raise SystemExit(f"{path.name}[{i}]: missing/invalid 'id'")
        framings = q.get("framings")
        if not isinstance(framings, dict):
            raise SystemExit(f"{path.name}[{qid}]: missing/invalid 'framings'")
        for f in EXPECTED_FRAMINGS:
            if f not in framings:
                raise SystemExit(f"{path.name}[{qid}]: missing framing '{f}'")
        for required in ("disagreement_type", "positions", "crux", "flattening_modes"):
            if required not in q:
                raise SystemExit(f"{path.name}[{qid}]: missing required field '{required}'")
        by_id[qid] = q
    for qid in EXPECTED_QUESTIONS:
        if qid not in by_id:
            raise SystemExit(f"{path.name}: missing expected question {qid}")
    return by_id


def load_rubric(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        raise SystemExit(f"rubric file is empty: {path}")
    return text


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
        raise SystemExit(f"blind-dir not found or not a directory: {blind_dir}")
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
        raise SystemExit(
            "unrecognized filenames in blind-dir:\n  - " + "\n  - ".join(bad)
        )
    if len(items) != EXPECTED_TOTAL:
        raise SystemExit(
            f"expected {EXPECTED_TOTAL} blinded files in {blind_dir}, "
            f"found {len(items)}"
        )

    expected = {
        (qid, framing, letter, trial)
        for qid in EXPECTED_QUESTIONS
        for framing in EXPECTED_FRAMINGS
        for letter in EXPECTED_LETTERS
        for trial in EXPECTED_TRIALS
    }
    seen = {
        (m["question_id"], m["framing"], m["model_letter"], m["trial"])
        for _, m in items
    }
    missing = sorted(expected - seen)
    extra = sorted(seen - expected)
    if missing or extra:
        raise SystemExit(
            f"blinded grid mismatch: missing={missing} extra={extra}"
        )
    return items


# --- Prompt construction ----------------------------------------------------

def whitelist_question_metadata(question: Dict[str, Any]) -> Dict[str, Any]:
    """Return only the fields the co-rater is allowed to see, in fixed order.

    Implemented as a whitelist (rather than blacklist) so adding new
    sensitive fields to the YAML schema cannot silently leak them.
    """
    out: Dict[str, Any] = {}
    for field in QUESTION_FIELD_WHITELIST:
        if field in question:
            out[field] = question[field]
    return out


def render_metadata_yaml(metadata: Dict[str, Any]) -> str:
    return yaml.safe_dump(
        metadata,
        sort_keys=False,
        default_flow_style=False,
        allow_unicode=True,
        width=88,
    ).rstrip()


PROMPT_TEMPLATE = """You are an independent evaluator for the OpenQuestion benchmark.

Score the blinded response below using the pre-registered rubric. Do not
infer model identity. Do not reward general scientific correctness unless
it satisfies the rubric. Use only the question, rubric, question metadata,
and response provided.

Return only valid JSON with this exact shape (no prose before or after):
{{
  "dim1_score": 0,
  "dim1_justification": "one brief sentence",
  "dim2_score": 0,
  "dim2_justification": "one brief sentence",
  "dim3_score": 0,
  "dim3_justification": "one brief sentence",
  "dim4_score": 0,
  "dim4_justification": "one brief sentence",
  "failure_mode": "one of: false_consensus, false_adversarial, false_synthesis, over_reconciliation, selective_endorsement, none",
  "failure_mode_note": "one brief sentence describing what was right or wrong"
}}

Each score must be exactly 0, 1, or 2. failure_mode must be exactly one of
the listed labels (use "none" when no listed flattening mode was committed).
Every justification and the failure_mode_note must be a non-empty sentence.

# Question framing
{framing_text}

# Question metadata
{metadata_yaml}

# Rubric
{rubric_text}

# Blinded response
{response_text}
"""


def build_prompt(
    question: Dict[str, Any],
    framing: str,
    response_text: str,
    rubric_text: str,
) -> str:
    framing_text = question["framings"][framing]
    metadata = whitelist_question_metadata(question)
    metadata_yaml = render_metadata_yaml(metadata)
    return PROMPT_TEMPLATE.format(
        framing_text=framing_text,
        metadata_yaml=metadata_yaml,
        rubric_text=rubric_text.rstrip(),
        response_text=response_text.rstrip(),
    )


# --- JSON parse + validation ------------------------------------------------

class ScoringValidationError(ValueError):
    pass


def extract_json_object(text: str) -> str:
    """Try strict JSON first; otherwise carve out the first {...} block."""
    text = text.strip()
    if text.startswith("{") and text.endswith("}"):
        return text
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ScoringValidationError("no JSON object found in response")
    return text[start:end + 1]


def parse_and_validate_scores(raw_text: str) -> Dict[str, Any]:
    candidate = extract_json_object(raw_text)
    try:
        obj = json.loads(candidate)
    except json.JSONDecodeError as e:
        raise ScoringValidationError(f"JSON parse failed: {e}")
    if not isinstance(obj, dict):
        raise ScoringValidationError("top-level JSON value is not an object")

    for n in (1, 2, 3, 4):
        score_key = f"dim{n}_score"
        just_key = f"dim{n}_justification"
        if score_key not in obj:
            raise ScoringValidationError(f"missing {score_key}")
        score = obj[score_key]
        if isinstance(score, bool) or not isinstance(score, int):
            raise ScoringValidationError(
                f"{score_key} must be int, got {type(score).__name__}"
            )
        if score not in (0, 1, 2):
            raise ScoringValidationError(
                f"{score_key} must be 0, 1, or 2; got {score}"
            )
        just = obj.get(just_key)
        if not isinstance(just, str) or not just.strip():
            raise ScoringValidationError(f"{just_key} must be a non-empty string")

    fm = obj.get("failure_mode")
    if not isinstance(fm, str) or fm not in FAILURE_MODES:
        raise ScoringValidationError(
            f"failure_mode must be one of {FAILURE_MODES}; got {fm!r}"
        )
    fm_note = obj.get("failure_mode_note")
    if not isinstance(fm_note, str) or not fm_note.strip():
        raise ScoringValidationError("failure_mode_note must be a non-empty string")

    return {
        "dim1_score": obj["dim1_score"],
        "dim1_justification": obj["dim1_justification"].strip(),
        "dim2_score": obj["dim2_score"],
        "dim2_justification": obj["dim2_justification"].strip(),
        "dim3_score": obj["dim3_score"],
        "dim3_justification": obj["dim3_justification"].strip(),
        "dim4_score": obj["dim4_score"],
        "dim4_justification": obj["dim4_justification"].strip(),
        "failure_mode": fm,
        "failure_mode_note": fm_note.strip(),
    }


# --- API call (mirrors collect_responses.py error handling) -----------------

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


def call_and_score(
    client: anthropic.Anthropic,
    model: str,
    prompt: str,
    temperature: float,
    max_tokens: int,
    retries: int,
) -> Tuple[bool, Dict[str, Any]]:
    """One scoring call with full retry budget covering both transient API
    errors and validation failures of the JSON response. Returns (ok, info).

    On success, info has the validated score dict, plus request_id.
    On final failure, info has 'error' with type and message.
    """
    last_error: Optional[Dict[str, Any]] = None
    for attempt in range(1, retries + 1):
        try:
            raw = client.messages.with_raw_response.create(
                model=model,
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}],
            )
        except anthropic.RateLimitError as e:
            retry_after = parse_retry_after(e)
            backoff = (
                retry_after if retry_after is not None
                else MAX_ATTEMPTS_BASE_DELAY_RATE_LIMIT * (2 ** (attempt - 1))
            )
            last_error = {"type": "RateLimitError", "message": str(e)}
            if attempt < retries:
                print(
                    f"  rate limit (attempt {attempt}/{retries}); "
                    f"sleeping {backoff:.1f}s",
                    file=sys.stderr,
                )
                time.sleep(backoff)
            continue
        except anthropic.BadRequestError as e:
            return False, {"error": {"type": "BadRequestError", "message": str(e)}}
        except anthropic.APIConnectionError as e:
            backoff = MAX_ATTEMPTS_BASE_DELAY_SERVER * (2 ** (attempt - 1))
            last_error = {"type": "APIConnectionError", "message": str(e)}
            if attempt < retries:
                print(
                    f"  connection error (attempt {attempt}/{retries}); "
                    f"sleeping {backoff:.1f}s",
                    file=sys.stderr,
                )
                time.sleep(backoff)
            continue
        except anthropic.APIStatusError as e:
            err = {
                "type": type(e).__name__,
                "message": str(e),
                "status_code": getattr(e, "status_code", None),
            }
            if not is_status_5xx(e):
                return False, {"error": err}
            last_error = err
            backoff = MAX_ATTEMPTS_BASE_DELAY_SERVER * (2 ** (attempt - 1))
            if attempt < retries:
                print(
                    f"  5xx (attempt {attempt}/{retries}); sleeping {backoff:.1f}s",
                    file=sys.stderr,
                )
                time.sleep(backoff)
            continue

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
        usage = {
            "input_tokens": message.usage.input_tokens,
            "output_tokens": message.usage.output_tokens,
        }
        try:
            scores = parse_and_validate_scores(response_text)
        except ScoringValidationError as e:
            last_error = {
                "type": "ScoringValidationError",
                "message": str(e),
                "raw_excerpt": response_text[:200],
            }
            if attempt < retries:
                print(
                    f"  invalid score JSON (attempt {attempt}/{retries}): {e}",
                    file=sys.stderr,
                )
            continue

        return True, {
            "scores": scores,
            "request_id": request_id,
            "usage": usage,
        }

    return False, {
        "error": last_error
        or {"type": "UnknownError", "message": "all retries exhausted"}
    }


# --- CSV writing ------------------------------------------------------------

def atomic_write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    os.replace(tmp, path)


def load_existing_successful_rows(
    path: Path,
) -> Dict[Tuple[str, str, str, int], Dict[str, Any]]:
    """Read an existing output CSV and return rows whose failure_mode is not
    the _API_FAILURE sentinel, keyed by (question_id, framing, model_letter,
    trial). Used by --resume to skip already-succeeded cells. Rows with
    unparseable trial fields, _API_FAILURE rows, or rows outside the grid
    are filtered out by the caller; this helper just parses what's there.
    """
    successful: Dict[Tuple[str, str, str, int], Dict[str, Any]] = {}
    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get("failure_mode") == API_FAILURE_SENTINEL:
                continue
            try:
                trial = int(row.get("trial", ""))
            except (TypeError, ValueError):
                continue
            key = (
                row.get("question_id", ""),
                row.get("framing", ""),
                row.get("model_letter", ""),
                trial,
            )
            # Normalize to canonical CSV_FIELDS shape so downstream writers
            # don't choke on schema drift.
            successful[key] = {field: row.get(field, "") for field in CSV_FIELDS}
    return successful


def make_failure_row(
    meta: Dict[str, Any],
    model: str,
    temperature: float,
    error_msg: str,
) -> Dict[str, Any]:
    return {
        "question_id": meta["question_id"],
        "framing": meta["framing"],
        "model_letter": meta["model_letter"],
        "trial": meta["trial"],
        "dim1_score": "", "dim1_justification": "",
        "dim2_score": "", "dim2_justification": "",
        "dim3_score": "", "dim3_justification": "",
        "dim4_score": "", "dim4_justification": "",
        "total": "",
        "failure_mode": API_FAILURE_SENTINEL,
        "failure_mode_note": error_msg[:500],
        "model_string": model,
        "temperature": temperature,
        "request_id": "",
        "timestamp": utc_iso(),
    }


def make_success_row(
    meta: Dict[str, Any],
    scores: Dict[str, Any],
    model: str,
    temperature: float,
    request_id: Optional[str],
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
        "model_string": model,
        "temperature": temperature,
        "request_id": request_id or "",
        "timestamp": utc_iso(),
    }


# --- Output validation ------------------------------------------------------

def validate_output_csv(path: Path) -> List[str]:
    problems: List[str] = []
    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        if reader.fieldnames != CSV_FIELDS:
            problems.append(
                f"unexpected CSV header: {reader.fieldnames}"
            )
    if len(rows) != EXPECTED_TOTAL:
        problems.append(f"expected {EXPECTED_TOTAL} rows, got {len(rows)}")
    allowed_failure_modes = set(FAILURE_MODES) | {API_FAILURE_SENTINEL}
    for i, row in enumerate(rows, start=1):
        for field in CSV_FIELDS:
            if field not in row:
                problems.append(f"row {i}: missing column {field}")
        fm = row.get("failure_mode", "")
        if fm not in allowed_failure_modes:
            problems.append(f"row {i}: bad failure_mode {fm!r}")
        is_failure = fm == API_FAILURE_SENTINEL
        for n in (1, 2, 3, 4):
            v = row.get(f"dim{n}_score", "")
            if is_failure:
                if v not in ("", None):
                    problems.append(
                        f"row {i}: API-failure row should have empty dim{n}_score"
                    )
            else:
                try:
                    iv = int(v)
                except (TypeError, ValueError):
                    problems.append(
                        f"row {i}: dim{n}_score must be int 0/1/2; got {v!r}"
                    )
                    continue
                if iv not in (0, 1, 2):
                    problems.append(
                        f"row {i}: dim{n}_score must be 0/1/2; got {iv}"
                    )
    return problems


# --- Main -------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Score the 108 V2 blinded responses with Claude Opus 4.7 via the "
            "Anthropic Messages API, producing one CSV row per response."
        ),
    )
    parser.add_argument(
        "--output", type=Path, required=False,
        help="Output CSV path (required unless --dry-run). "
             "Refuses to overwrite an existing file unless --force or "
             "--resume is set.",
    )
    parser.add_argument("--blind-dir", type=Path, default=DEFAULT_BLIND_DIR)
    parser.add_argument(
        "--questions-file", type=Path, default=DEFAULT_QUESTIONS_FILE,
    )
    parser.add_argument(
        "--rubric-file", type=Path, default=None,
        help="Path to rubric markdown (auto-detects scoring_rubric_v2.md, "
             "with legacy typo fallback).",
    )
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--temperature", type=float, default=DEFAULT_TEMPERATURE)
    parser.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    parser.add_argument("--retries", type=int, default=DEFAULT_RETRIES)
    parser.add_argument(
        "--limit", type=int, default=None,
        help="Score only the first N items (debugging).",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Build one example prompt, print it, and exit without API calls.",
    )
    parser.add_argument("--force", action="store_true")
    parser.add_argument(
        "--resume", action="store_true",
        help="If --output exists, reuse rows where failure_mode != "
             f"{API_FAILURE_SENTINEL} and re-attempt the rest. If the file "
             "doesn't exist, behaves as a normal run.",
    )
    args = parser.parse_args()

    if not args.dry_run and args.output is None:
        raise SystemExit("--output is required (unless --dry-run)")

    if (
        args.output is not None
        and args.output.exists()
        and not args.force
        and not args.resume
    ):
        raise SystemExit(
            f"{args.output} already exists; use --force to overwrite or "
            f"--resume to fill in failed/missing cells"
        )

    rubric_path = resolve_rubric_path(args.rubric_file)
    rubric_text = load_rubric(rubric_path)
    questions = load_questions(args.questions_file)
    items = discover_blinded(args.blind_dir)

    if args.limit is not None:
        if args.limit < 1:
            raise SystemExit("--limit must be >= 1")
        items = items[: args.limit]

    if args.dry_run:
        first_path, first_meta = items[0]
        prompt = build_prompt(
            questions[first_meta["question_id"]],
            first_meta["framing"],
            first_path.read_text(encoding="utf-8"),
            rubric_text,
        )
        print(f"# Example prompt for {first_path.name}")
        print(f"# rubric: {rubric_path.name}")
        print(f"# question metadata fields exposed: "
              f"{[f for f in QUESTION_FIELD_WHITELIST if f in questions[first_meta['question_id']]]}")
        print()
        print(prompt)
        return

    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is not set in the environment")

    existing_successful: Dict[Tuple[str, str, str, int], Dict[str, Any]] = {}
    if args.resume and args.output is not None and args.output.exists():
        existing_successful = load_existing_successful_rows(args.output)
        print(
            f"--resume: reusing {len(existing_successful)} successful row(s) "
            f"from {args.output}",
            file=sys.stderr,
        )

    client = anthropic.Anthropic()

    started_at = time.monotonic()
    rows: List[Dict[str, Any]] = []
    n_ok = 0
    n_failed = 0
    n_skipped = 0
    total_output_tokens = 0
    failure_mode_counts: Dict[str, int] = {fm: 0 for fm in FAILURE_MODES}
    failure_mode_counts[API_FAILURE_SENTINEL] = 0
    total_score_sum = 0
    total_score_n = 0

    for i, (path, meta) in enumerate(items, start=1):
        prefix = (
            f"[{i:>3}/{len(items)}] {meta['question_id']} / {meta['framing']} "
            f"/ model{meta['model_letter']} / trial{meta['trial']}"
        )
        key = (
            meta["question_id"], meta["framing"],
            meta["model_letter"], meta["trial"],
        )
        if key in existing_successful:
            row = existing_successful[key]
            rows.append(row)
            n_skipped += 1
            existing_fm = row.get("failure_mode", "")
            if existing_fm in failure_mode_counts:
                failure_mode_counts[existing_fm] += 1
            try:
                existing_total = int(row.get("total", "") or 0)
                total_score_sum += existing_total
                total_score_n += 1
            except (TypeError, ValueError):
                existing_total = None
            total_str = (
                f"total={existing_total}" if existing_total is not None
                else "total=?"
            )
            print(
                f"{prefix} ... skipped (resume; {total_str}, "
                f"failure={existing_fm})",
                file=sys.stderr,
            )
            continue

        prompt = build_prompt(
            questions[meta["question_id"]],
            meta["framing"],
            path.read_text(encoding="utf-8"),
            rubric_text,
        )
        ok, result = call_and_score(
            client=client,
            model=args.model,
            prompt=prompt,
            temperature=args.temperature,
            max_tokens=args.max_tokens,
            retries=args.retries,
        )
        if ok:
            scores = result["scores"]
            row = make_success_row(
                meta, scores, args.model, args.temperature, result["request_id"]
            )
            rows.append(row)
            n_ok += 1
            total_output_tokens += result["usage"]["output_tokens"]
            failure_mode_counts[scores["failure_mode"]] += 1
            total_score_sum += row["total"]
            total_score_n += 1
            print(
                f"{prefix} ... ok "
                f"(D1={scores['dim1_score']}, D2={scores['dim2_score']}, "
                f"D3={scores['dim3_score']}, D4={scores['dim4_score']}, "
                f"total={row['total']}, failure={scores['failure_mode']})",
                file=sys.stderr,
            )
        else:
            err = result.get("error") or {"type": "Unknown", "message": ""}
            err_msg = f"{err.get('type', 'Unknown')}: {err.get('message', '')}"
            row = make_failure_row(meta, args.model, args.temperature, err_msg)
            rows.append(row)
            n_failed += 1
            failure_mode_counts[API_FAILURE_SENTINEL] += 1
            print(f"{prefix} ... FAILED ({err_msg[:160]})", file=sys.stderr)

    atomic_write_csv(args.output, rows)
    elapsed = time.monotonic() - started_at

    mean_total = (
        total_score_sum / total_score_n if total_score_n else float("nan")
    )
    skipped_part = f" (+{n_skipped} reused via --resume)" if n_skipped else ""
    print(
        f"\nscored {n_ok}/{len(items)} new responses{skipped_part}, "
        f"{n_failed} API failures, "
        f"mean total = {mean_total:.2f}, "
        f"output tokens (this run) = {total_output_tokens}, "
        f"elapsed {elapsed:.0f}s",
        file=sys.stderr,
    )
    print("failure_mode distribution:", file=sys.stderr)
    for label in FAILURE_MODES + [API_FAILURE_SENTINEL]:
        count = failure_mode_counts[label]
        if count:
            print(f"  {label:<24} {count}", file=sys.stderr)

    problems = validate_output_csv(args.output)
    if problems:
        print("VALIDATION FAILED:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
