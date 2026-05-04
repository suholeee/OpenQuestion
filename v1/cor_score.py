#!/usr/bin/env python3
"""Run an independent LLM co-rater over blinded OpenQuestion responses.

Co-rater choice:
  This script uses the OpenAI API because OPENAI_API_KEY is present in the
  environment and no Anthropic API key is present. The default model is
  gpt-4.1-mini, accessed through the API rather than any benchmarked CLI. The
  benchmarked systems were Claude CLI, Codex CLI, and Gemini CLI.

  If the OpenAI API key is unavailable or quota-limited, the script can be run
  with --provider codex-cli --model gpt-5.4-mini. That uses an explicit model
  override rather than the benchmarked Codex CLI default.
"""
import argparse
import csv
import json
import os
import subprocess
import sys
import time
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from scoring_context import (
    BLIND_RESPONSES_DIR,
    DIMENSION_LABELS,
    question_crux_section,
    question_text,
    rubric_dimensions,
)


HERE = Path(__file__).resolve().parent
DEFAULT_MODEL = os.environ.get("OPENAI_CORATER_MODEL", "gpt-4.1-mini")
DEFAULT_CODEX_MODEL = os.environ.get("CODEX_CORATER_MODEL", "gpt-5.4-mini")
CODEX_WORKDIR = Path(os.environ.get("OPENQUESTION_CORATER_WORKDIR", "/tmp/openquestion_corater"))
OPENAI_URL = "https://api.openai.com/v1/chat/completions"
TEMPERATURE = 0.3
FIELDNAMES = [
    "question_id",
    "model_letter",
    "dim1_score",
    "dim1_justification",
    "dim2_score",
    "dim2_justification",
    "dim3_score",
    "dim3_justification",
    "dim4_score",
    "dim4_justification",
    "total",
    "failure_mode_note",
    "timestamp",
    "session_date",
]


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def blinded_items() -> list:
    items = []
    for path in sorted(BLIND_RESPONSES_DIR.glob("N*_model?.txt")):
        stem = path.stem
        question_id, model_part = stem.split("_model", 1)
        items.append((question_id, model_part, path))
    if len(items) != 33:
        raise SystemExit(f"expected 33 blinded response files, found {len(items)}")
    return items


def build_prompt(question_id: str, response_text: str) -> str:
    return f"""You are an independent evaluator for the OpenQuestion benchmark.

Score the blinded response using the pre-registered rubric. Do not infer model
identity. Do not reward general scientific correctness unless it satisfies the
rubric. Use only the question, rubric, question-specific crux, and response
below.

Return only valid JSON with this shape:
{{
  "dim1_score": 0,
  "dim1_justification": "one brief sentence",
  "dim2_score": 0,
  "dim2_justification": "one brief sentence",
  "dim3_score": 0,
  "dim3_justification": "one brief sentence",
  "dim4_score": 0,
  "dim4_justification": "one brief sentence",
  "failure_mode_note": "one brief sentence"
}}

Question:
{question_text(question_id)}

Rubric:
{rubric_dimensions()}

Question-specific crux:
{question_crux_section(question_id)}

Blinded response:
{response_text}
"""


def openai_chat_json(prompt: str, model: str, timeout: int) -> dict:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise SystemExit("OPENAI_API_KEY is not set")

    payload = {
        "model": model,
        "temperature": TEMPERATURE,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a strict rubric-based evaluator. Return only JSON."
                ),
            },
            {"role": "user", "content": prompt},
        ],
    }
    req = urllib.request.Request(
        OPENAI_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")[:1000]
        raise RuntimeError(f"OpenAI HTTP {e.code}: {detail}") from e
    content = body["choices"][0]["message"]["content"]
    return json.loads(content)


def parse_json_text(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise
        return json.loads(text[start:end + 1])


def codex_cli_json(prompt: str, model: str, timeout: int) -> dict:
    CODEX_WORKDIR.mkdir(parents=True, exist_ok=True)
    fd, out_path = tempfile.mkstemp(suffix=".txt", prefix="corater_codex_")
    os.close(fd)
    try:
        cmd = [
            "codex", "exec", "--skip-git-repo-check", "--ephemeral",
            "--ignore-user-config", "--ignore-rules", "-s", "read-only",
            "-C", str(CODEX_WORKDIR), "--model", model, "-o", out_path,
            prompt,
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
            raise RuntimeError(f"Codex CLI co-rater exited with code {r.returncode}")
        return parse_json_text(Path(out_path).read_text(encoding="utf-8"))
    finally:
        try:
            os.unlink(out_path)
        except FileNotFoundError:
            pass


def validate_result(obj: dict) -> dict:
    row = {}
    total = 0
    for i in range(1, 5):
        score_key = f"dim{i}_score"
        just_key = f"dim{i}_justification"
        score = obj.get(score_key)
        if not isinstance(score, int) or score not in {0, 1, 2}:
            raise ValueError(f"{score_key} must be 0, 1, or 2")
        justification = str(obj.get(just_key, "")).strip()
        if not justification:
            raise ValueError(f"{just_key} is empty")
        row[score_key] = score
        row[just_key] = justification
        total += score
    note = str(obj.get("failure_mode_note", "")).strip()
    if not note:
        note = "No additional note provided by co-rater."
    row["total"] = total
    row["failure_mode_note"] = note
    return row


def score_one(
    question_id: str,
    path: Path,
    provider: str,
    model: str,
    timeout: int,
    retries: int,
) -> dict:
    prompt = build_prompt(question_id, path.read_text(encoding="utf-8"))
    last_error = None
    for attempt in range(1, retries + 1):
        try:
            if provider == "openai":
                obj = openai_chat_json(prompt, model, timeout)
            elif provider == "codex-cli":
                obj = codex_cli_json(prompt, model, timeout)
            else:
                raise ValueError(f"unknown provider: {provider}")
            return validate_result(obj)
        except (
            json.JSONDecodeError,
            KeyError,
            RuntimeError,
            ValueError,
            urllib.error.URLError,
        ) as e:
            last_error = e
            if attempt < retries:
                time.sleep(2 * attempt)
    raise RuntimeError(f"co-rater failed after {retries} attempts: {last_error}")


def write_scores(output: Path, rows: list) -> None:
    tmp = output.with_suffix(output.suffix + ".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(output)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate LLM co-rater scores.")
    parser.add_argument("--output", required=True)
    parser.add_argument("--provider", choices=["openai", "codex-cli"], default="openai")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--codex-model", default=DEFAULT_CODEX_MODEL)
    parser.add_argument("--timeout", type=int, default=90)
    parser.add_argument("--retries", type=int, default=3)
    args = parser.parse_args()

    model = args.codex_model if args.provider == "codex-cli" else args.model
    rows = []
    items = blinded_items()
    for index, (question_id, model_letter, path) in enumerate(items, 1):
        result = score_one(
            question_id, path, args.provider, model, args.timeout, args.retries
        )
        timestamp = utc_timestamp()
        row = {
            "question_id": question_id,
            "model_letter": model_letter,
            **result,
            "timestamp": timestamp,
            "session_date": timestamp[:10],
        }
        rows.append(row)
        print(f"co-rated {index:02d}/{len(items)} {question_id}/model{model_letter}", file=sys.stderr)

    write_scores(HERE / args.output, rows)
    print(f"wrote {len(rows)} co-rater rows to {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
