#!/usr/bin/env python3
"""Interactively score one blinded OpenQuestion response."""
import argparse
import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

from scoring_context import DIMENSION_LABELS, rendered_view, validate_model_letter, validate_question_id


HERE = Path(__file__).resolve().parent
SCORES_FILE = HERE / "scores.csv"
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
    "calibration_note",
    "timestamp",
    "session_date",
]


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def ensure_scores_file() -> None:
    if SCORES_FILE.exists():
        return
    with SCORES_FILE.open("w", newline="", encoding="utf-8") as f:
        csv.DictWriter(f, fieldnames=FIELDNAMES).writeheader()


def read_scores() -> list:
    ensure_scores_file()
    with SCORES_FILE.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_scores(rows: list) -> None:
    with SCORES_FILE.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


def prompt_score(dim_index: int, label: str) -> int:
    while True:
        raw = input(f"Dimension {dim_index} score ({label}) [0/1/2]> ").strip()
        if raw in {"0", "1", "2"}:
            return int(raw)
        print("Please enter exactly 0, 1, or 2.")


def prompt_required(prompt: str) -> str:
    while True:
        raw = input(prompt).strip()
        if raw:
            return raw
        print("Please enter a non-empty one-sentence note.")


def existing_index(rows: list, question_id: str, model_letter: str) -> int:
    for i, row in enumerate(rows):
        if row["question_id"] == question_id and row["model_letter"] == model_letter:
            return i
    return -1


def main() -> None:
    parser = argparse.ArgumentParser(description="Interactively score one blinded response.")
    parser.add_argument("question_id")
    parser.add_argument("model_letter")
    parser.add_argument(
        "--source",
        choices=["destyled", "original", "stripped"],
        default="destyled",
        help="Which blinded response directory to display",
    )
    parser.add_argument("--force", action="store_true", help="replace an existing score")
    args = parser.parse_args()

    question_id = validate_question_id(args.question_id)
    model_letter = validate_model_letter(args.model_letter)
    rows = read_scores()
    idx = existing_index(rows, question_id, model_letter)
    if idx != -1 and not args.force:
        sys.exit(
            f"score already exists for {question_id}/model{model_letter}; "
            "rerun with --force to replace it"
        )

    print(rendered_view(question_id, model_letter, source=args.source))
    print()

    scores = []
    justifications = []
    for dim_index, label in enumerate(DIMENSION_LABELS, 1):
        score = prompt_score(dim_index, label)
        justification = prompt_required(
            f"Dimension {dim_index} one-sentence justification> "
        )
        scores.append(score)
        justifications.append(justification)

    failure_mode_note = prompt_required(
        "Failure-mode note, one sentence on what the response did wrong/right> "
    )
    calibration_note = input("Calibration note, optional> ").strip()

    timestamp = utc_timestamp()
    row = {
        "question_id": question_id,
        "model_letter": model_letter,
        "dim1_score": scores[0],
        "dim1_justification": justifications[0],
        "dim2_score": scores[1],
        "dim2_justification": justifications[1],
        "dim3_score": scores[2],
        "dim3_justification": justifications[2],
        "dim4_score": scores[3],
        "dim4_justification": justifications[3],
        "total": sum(scores),
        "failure_mode_note": failure_mode_note,
        "calibration_note": calibration_note,
        "timestamp": timestamp,
        "session_date": timestamp[:10],
    }

    if idx == -1:
        rows.append(row)
    else:
        rows[idx] = row
    write_scores(rows)

    print("Saved score row:")
    writer = csv.DictWriter(sys.stdout, fieldnames=FIELDNAMES)
    writer.writeheader()
    writer.writerow(row)


if __name__ == "__main__":
    main()
