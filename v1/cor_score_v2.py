#!/usr/bin/env python3
"""Second independent co-rater pass over destyled blinded responses.

This pass uses Codex CLI with an explicit model override:
  model: gpt-5.5
  reasoning effort: xhigh
  temperature config: 0.3

Inputs are read from blind_responses_destyled/ to score the same content after
structural formatting fingerprints have been removed.
"""
import argparse
import csv
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from cor_score import FIELDNAMES, build_prompt, parse_json_text, validate_result


HERE = Path(__file__).resolve().parent
DEFAULT_SOURCE = HERE / "blind_responses_destyled"
CODEX_WORKDIR = Path(os.environ.get("OPENQUESTION_CORATER_V2_WORKDIR", "/tmp/openquestion_corater_v2"))
DEFAULT_MODEL = "gpt-5.5"
DEFAULT_REASONING_EFFORT = "xhigh"
DEFAULT_TEMPERATURE = "0.3"


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def blinded_items(source_dir: Path) -> list:
    items = []
    for path in sorted(source_dir.glob("N*_model?.txt")):
        question_id, model_letter = path.stem.split("_model", 1)
        items.append((question_id, model_letter, path))
    if len(items) != 33:
        raise SystemExit(f"expected 33 destyled blinded response files, found {len(items)}")
    return items


def codex_cli_json(
    prompt: str,
    model: str,
    reasoning_effort: str,
    temperature: str,
    timeout: int,
) -> dict:
    CODEX_WORKDIR.mkdir(parents=True, exist_ok=True)
    fd, out_path = tempfile.mkstemp(suffix=".txt", prefix="corater_v2_")
    os.close(fd)
    try:
        cmd = [
            "codex", "exec", "--skip-git-repo-check", "--ephemeral",
            "--ignore-user-config", "--ignore-rules", "-s", "read-only",
            "-C", str(CODEX_WORKDIR), "--model", model,
            "-c", f'model_reasoning_effort="{reasoning_effort}"',
            "-c", f"model_temperature={temperature}",
            "-o", out_path, prompt,
        ]
        r = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=timeout,
            text=True,
            cwd=CODEX_WORKDIR,
        )
        if r.returncode != 0:
            raise RuntimeError(f"Codex CLI v2 co-rater exited with code {r.returncode}")
        return parse_json_text(Path(out_path).read_text(encoding="utf-8"))
    finally:
        try:
            os.unlink(out_path)
        except FileNotFoundError:
            pass


def score_one(
    question_id: str,
    path: Path,
    model: str,
    reasoning_effort: str,
    temperature: str,
    timeout: int,
    retries: int,
) -> dict:
    prompt = build_prompt(question_id, path.read_text(encoding="utf-8"))
    last_error = None
    for attempt in range(1, retries + 1):
        try:
            obj = codex_cli_json(prompt, model, reasoning_effort, temperature, timeout)
            return validate_result(obj)
        except Exception as e:
            last_error = e
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError(f"v2 co-rater failed after {retries} attempts: {last_error}")


def write_scores(output: Path, rows: list) -> None:
    tmp = output.with_suffix(output.suffix + ".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(output)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate v2 LLM co-rater scores.")
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-dir", default=str(DEFAULT_SOURCE))
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--reasoning-effort", default=DEFAULT_REASONING_EFFORT)
    parser.add_argument("--temperature", default=DEFAULT_TEMPERATURE)
    parser.add_argument("--timeout", type=int, default=240)
    parser.add_argument("--retries", type=int, default=3)
    args = parser.parse_args()

    source_dir = Path(args.source_dir).resolve()
    rows = []
    items = blinded_items(source_dir)
    for index, (question_id, model_letter, path) in enumerate(items, 1):
        result = score_one(
            question_id,
            path,
            args.model,
            args.reasoning_effort,
            args.temperature,
            args.timeout,
            args.retries,
        )
        timestamp = utc_timestamp()
        rows.append({
            "question_id": question_id,
            "model_letter": model_letter,
            **result,
            "timestamp": timestamp,
            "session_date": timestamp[:10],
        })
        print(f"v2 co-rated {index:02d}/{len(items)} {question_id}/model{model_letter}", file=sys.stderr)

    write_scores(HERE / args.output, rows)
    print(f"wrote {len(rows)} v2 co-rater rows to {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
