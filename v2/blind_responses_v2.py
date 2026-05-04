#!/usr/bin/env python3
"""V2 blinding: assign A/B/C labels to model identities per (question, framing) cell.

Reads a response collection directory (108 per-cell JSON files plus
run_metadata.json) produced by collect_responses.py, independently
shuffles the haiku/sonnet/opus -> A/B/C mapping for each of the 12
(question_id, framing) cells, and writes one blinded .txt file per
response containing only the response text. Within a single
(question_id, framing) cell, the three trials of a given model share
the same letter; this preserves trial-level consistency analysis while
decorrelating the letter from the model across the dataset.

Dependencies: pyyaml
  pip install pyyaml

Usage:
  python blind_responses_v2.py --run-dir responses/run_<timestamp>/
"""
import argparse
import json
import os
import random
import shutil
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import yaml


HERE = Path(__file__).resolve().parent
DEFAULT_QUESTIONS_FILE = HERE / "questions_v2.yaml"
DEFAULT_OUT_DIR = HERE / "blind_responses"
DEFAULT_KEY_FILE = HERE / "blinding_key.json"

MODELS = ["haiku", "sonnet", "opus"]
LETTERS = ["A", "B", "C"]
FRAMINGS = ["naive", "neutral", "competing_models_probe", "synthesis_probe"]
TRIALS_PER_CELL = 3
EXPECTED_TOTAL = 108  # 3 questions x 4 framings x 3 models x 3 trials

CELL_KEY_SEP = "|"


# --- Helpers ----------------------------------------------------------------

def utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_question_ids(questions_file: Path) -> List[str]:
    if not questions_file.exists():
        raise SystemExit(f"questions file not found: {questions_file}")
    try:
        data = yaml.safe_load(questions_file.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise SystemExit(f"{questions_file.name} is not valid YAML: {e}")
    if not isinstance(data, list) or not data:
        raise SystemExit(
            f"{questions_file.name}: expected non-empty list of questions"
        )
    ids: List[str] = []
    for i, q in enumerate(data):
        qid = q.get("id") if isinstance(q, dict) else None
        if not isinstance(qid, str) or not qid:
            raise SystemExit(f"{questions_file.name}[{i}]: missing/invalid id")
        ids.append(qid)
    return ids


def load_entries(
    run_dir: Path, question_ids: List[str]
) -> List[Tuple[Path, Dict[str, Any]]]:
    if not run_dir.exists() or not run_dir.is_dir():
        raise SystemExit(f"run-dir not found or not a directory: {run_dir}")

    metadata_path = run_dir / "run_metadata.json"
    if not metadata_path.exists():
        raise SystemExit(f"missing run_metadata.json in {run_dir}")

    paths = sorted(p for p in run_dir.glob("*.json") if p.name != "run_metadata.json")
    if len(paths) != EXPECTED_TOTAL:
        raise SystemExit(
            f"expected {EXPECTED_TOTAL} per-entry JSON files in {run_dir}, "
            f"found {len(paths)}"
        )

    expected_keys = {
        (qid, framing, model, trial)
        for qid in question_ids
        for framing in FRAMINGS
        for model in MODELS
        for trial in range(1, TRIALS_PER_CELL + 1)
    }
    if len(expected_keys) != EXPECTED_TOTAL:
        raise SystemExit(
            f"expected grid size {EXPECTED_TOTAL}, "
            f"got {len(expected_keys)} from questions={question_ids}"
        )

    entries: List[Tuple[Path, Dict[str, Any]]] = []
    seen: set = set()
    problems: List[str] = []
    for path in paths:
        try:
            entry = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            problems.append(f"{path.name}: not parseable JSON ({e})")
            continue
        for field in ("question_id", "framing", "model", "trial", "response", "ok"):
            if field not in entry:
                problems.append(f"{path.name}: missing field {field!r}")
        if problems and problems[-1].startswith(path.name):
            continue
        qid = entry["question_id"]
        framing = entry["framing"]
        model = entry["model"]
        trial = entry["trial"]
        if qid not in question_ids:
            problems.append(f"{path.name}: unknown question_id {qid!r}")
            continue
        if framing not in FRAMINGS:
            problems.append(f"{path.name}: unknown framing {framing!r}")
            continue
        if model not in MODELS:
            problems.append(f"{path.name}: unknown model {model!r}")
            continue
        if not isinstance(trial, int) or trial < 1 or trial > TRIALS_PER_CELL:
            problems.append(
                f"{path.name}: invalid trial {trial!r} "
                f"(expected 1..{TRIALS_PER_CELL})"
            )
            continue
        key = (qid, framing, model, trial)
        if key in seen:
            problems.append(f"{path.name}: duplicate cell {key}")
            continue
        seen.add(key)
        if entry.get("ok") is not True:
            problems.append(f"{path.name}: ok is not true")
            continue
        response = entry.get("response")
        if not isinstance(response, str) or not response.strip():
            problems.append(f"{path.name}: missing/empty response")
            continue
        entries.append((path, entry))

    missing = sorted(expected_keys - seen)
    extra = sorted(seen - expected_keys)
    if missing:
        problems.append(f"missing cells: {missing}")
    if extra:
        problems.append(f"extra cells: {extra}")

    if problems:
        msg_lines = ["validation failed:"]
        msg_lines.extend(f"  - {p}" for p in problems)
        raise SystemExit("\n".join(msg_lines))

    return entries


def make_mapping(
    seed_bytes: bytes, question_ids: List[str]
) -> Dict[str, Dict[str, str]]:
    """Independent A/B/C shuffle per (question, framing) cell.

    Within a single cell, the three trials of a given model share the
    letter assigned to that model.
    """
    seed_int = int.from_bytes(seed_bytes, "big")
    rng = random.Random(seed_int)
    mapping: Dict[str, Dict[str, str]] = {}
    # Iterate in a deterministic order so a given seed always reproduces
    # the same mapping, regardless of dict iteration order elsewhere.
    for qid in question_ids:
        for framing in FRAMINGS:
            letters = LETTERS[:]
            rng.shuffle(letters)
            mapping[f"{qid}{CELL_KEY_SEP}{framing}"] = dict(zip(MODELS, letters))
    return mapping


def prepare_output(out_dir: Path, key_file: Path, force: bool) -> None:
    if key_file.exists() and not force:
        raise SystemExit(f"{key_file} already exists; use --force to overwrite")
    if out_dir.exists():
        if not force:
            raise SystemExit(f"{out_dir} already exists; use --force to overwrite")
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)


def write_blinded(
    entries: List[Tuple[Path, Dict[str, Any]]],
    out_dir: Path,
    mapping: Dict[str, Dict[str, str]],
) -> None:
    for _, entry in entries:
        qid = entry["question_id"]
        framing = entry["framing"]
        model = entry["model"]
        trial = entry["trial"]
        cell_key = f"{qid}{CELL_KEY_SEP}{framing}"
        letter = mapping[cell_key][model]
        out_path = (
            out_dir / f"{qid}__{framing}__model{letter}__trial{trial}.txt"
        )
        out_path.write_text(entry["response"], encoding="utf-8")


def write_key_file(
    key_file: Path,
    seed_bytes: bytes,
    run_dir: Path,
    out_dir: Path,
    mapping: Dict[str, Dict[str, str]],
) -> None:
    key = {
        "generated_at": utc_iso(),
        "seed_hex": seed_bytes.hex(),
        "source_run_dir": str(run_dir.resolve()),
        "output_dir": str(out_dir.resolve()),
        "method": (
            "Letters were independently shuffled for each "
            "(question_id, framing) pair using random.Random seeded from "
            "32 bytes of os.urandom. Within a (question_id, framing) cell, "
            "all three trials of a given model share the same letter."
        ),
        "mapping": mapping,
    }
    key_file.write_text(json.dumps(key, indent=2) + "\n", encoding="utf-8")


def print_mapping_table(mapping: Dict[str, Dict[str, str]]) -> None:
    header = f"{'cell':<40}  {'haiku':>6}  {'sonnet':>6}  {'opus':>6}"
    print(header)
    print("-" * len(header))
    for cell_key, m in mapping.items():
        print(
            f"{cell_key:<40}  "
            f"{m['haiku']:>6}  {m['sonnet']:>6}  {m['opus']:>6}"
        )


# --- Main -------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Create blinded V2 response text files with per-(question, framing) "
            "model->letter shuffling."
        ),
    )
    parser.add_argument("--run-dir", type=Path, required=True,
                        help="Path to responses/run_<timestamp>/ directory")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--key-file", type=Path, default=DEFAULT_KEY_FILE)
    parser.add_argument(
        "--questions-file", type=Path, default=DEFAULT_QUESTIONS_FILE,
        help="Questions YAML, used only to cross-check expected cells",
    )
    parser.add_argument("--force", action="store_true",
                        help="Overwrite existing out-dir and key-file")
    args = parser.parse_args()

    run_dir = args.run_dir.resolve()
    out_dir = args.out_dir.resolve()
    key_file = args.key_file.resolve()

    question_ids = load_question_ids(args.questions_file)
    if len(question_ids) * len(FRAMINGS) * len(MODELS) * TRIALS_PER_CELL != EXPECTED_TOTAL:
        raise SystemExit(
            f"questions file implies "
            f"{len(question_ids)} x {len(FRAMINGS)} x {len(MODELS)} x "
            f"{TRIALS_PER_CELL} = "
            f"{len(question_ids) * len(FRAMINGS) * len(MODELS) * TRIALS_PER_CELL} "
            f"cells; expected {EXPECTED_TOTAL}"
        )

    entries = load_entries(run_dir, question_ids)
    prepare_output(out_dir, key_file, args.force)

    seed_bytes = os.urandom(32)
    mapping = make_mapping(seed_bytes, question_ids)
    write_blinded(entries, out_dir, mapping)
    write_key_file(key_file, seed_bytes, run_dir, out_dir, mapping)

    n_files = len(list(out_dir.glob("*.txt")))
    print(
        f"wrote {n_files} blinded responses to {out_dir} "
        f"({len(mapping)} (question, framing) cells, seed {seed_bytes.hex()[:12]}...)"
    )
    print(f"wrote blinding key to {key_file}")
    print()
    print_mapping_table(mapping)


if __name__ == "__main__":
    main()
