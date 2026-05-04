#!/usr/bin/env python3
"""Create blinded response text files for manual scoring."""
import argparse
import json
import os
import random
import shutil
from datetime import datetime, timezone
from pathlib import Path


HERE = Path(__file__).resolve().parent
DEFAULT_RUN_DIR = HERE / "responses" / "run_2026-04-26T02-27-58Z"
DEFAULT_OUT_DIR = HERE / "blind_responses"
DEFAULT_KEY_FILE = HERE / "blinding_key.json"
MODELS = ["claude", "codex", "gemini"]
LETTERS = ["A", "B", "C"]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def make_mapping() -> dict:
    letters = LETTERS[:]
    rng = random.Random()
    rng.seed(os.urandom(32))
    rng.shuffle(letters)
    return dict(zip(MODELS, letters))


def load_entries(run_dir: Path) -> list:
    paths = sorted(run_dir.glob("*.json"))
    if len(paths) != 33:
        raise SystemExit(f"expected 33 per-entry JSON files, found {len(paths)}")

    entries = []
    seen = set()
    for path in paths:
        entry = json.loads(path.read_text(encoding="utf-8"))
        question_id = entry.get("question_id")
        model = entry.get("model")
        key = (question_id, model)
        if model not in MODELS:
            raise SystemExit(f"{path.name}: unexpected model {model!r}")
        if key in seen:
            raise SystemExit(f"{path.name}: duplicate entry for {question_id}/{model}")
        seen.add(key)
        if not entry.get("ok"):
            raise SystemExit(f"{path.name}: entry is not ok")
        if "response" not in entry or not isinstance(entry["response"], str):
            raise SystemExit(f"{path.name}: missing string response field")
        if entry["response"] == "":
            raise SystemExit(f"{path.name}: empty response")
        entries.append((path, entry))

    expected = {(f"N{i:03d}", model) for i in range(1, 12) for model in MODELS}
    missing = sorted(expected - seen)
    extra = sorted(seen - expected)
    if missing or extra:
        raise SystemExit(f"entry set mismatch: missing={missing} extra={extra}")
    return entries


def prepare_output(out_dir: Path, key_file: Path, force: bool) -> None:
    if key_file.exists() and not force:
        raise SystemExit(f"{key_file} already exists; use --force to overwrite")
    if out_dir.exists():
        if not force:
            raise SystemExit(f"{out_dir} already exists; use --force to overwrite")
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)


def write_blinded(entries: list, out_dir: Path, key_file: Path, mapping: dict, run_dir: Path) -> None:
    for _, entry in entries:
        question_id = entry["question_id"]
        letter = mapping[entry["model"]]
        out_path = out_dir / f"{question_id}_model{letter}.txt"
        out_path.write_text(entry["response"], encoding="utf-8")

    key = {
        "generated_at": utc_now(),
        "source_run_dir": str(run_dir),
        "output_dir": str(out_dir),
        "method": (
            "Model labels were assigned to A/B/C by random.Random seeded with "
            "32 bytes from os.urandom, then shuffled once."
        ),
        "mapping": mapping,
    }
    key_file.write_text(json.dumps(key, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create blind_responses/*.txt and blinding_key.json."
    )
    parser.add_argument("--run-dir", default=str(DEFAULT_RUN_DIR))
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    parser.add_argument("--key-file", default=str(DEFAULT_KEY_FILE))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    run_dir = Path(args.run_dir).resolve()
    out_dir = Path(args.out_dir).resolve()
    key_file = Path(args.key_file).resolve()

    entries = load_entries(run_dir)
    prepare_output(out_dir, key_file, args.force)
    write_blinded(entries, out_dir, key_file, make_mapping(), run_dir)
    print(f"wrote {len(entries)} blinded responses to {out_dir}")
    print(f"wrote blinding key to {key_file}")


if __name__ == "__main__":
    main()
