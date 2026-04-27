#!/usr/bin/env python3
"""Compare the human calibration-anchor score against co-rater scores."""
import csv
from pathlib import Path


HERE = Path(__file__).resolve().parent
ANCHOR_FILE = HERE / "calibration_anchor.txt"
HUMAN_SCORES = HERE / "scores.csv"
COR_SCORES_V1 = HERE / "cor_scores_v1.csv"
COR_SCORES_V2 = HERE / "cor_scores_v2_run1.csv"
DIMS = ["dim1_score", "dim2_score", "dim3_score", "dim4_score"]


def read_anchor() -> tuple:
    raw = ANCHOR_FILE.read_text(encoding="utf-8")
    first_line = next(l for l in raw.splitlines() if l.strip() and not l.strip().startswith("#"))
    question_id, model_label = first_line.strip().split(",", 1)
    return question_id, model_label.strip().removeprefix("model")


def find_row(path: Path, question_id: str, model_letter: str) -> dict:
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["question_id"] == question_id and row["model_letter"] == model_letter:
                return row
    raise SystemExit(f"no score found in {path.name} for calibration anchor")


def vector(row: dict) -> list:
    return [int(row[d]) for d in DIMS]


def main() -> None:
    question_id, model_letter = read_anchor()
    human = find_row(HUMAN_SCORES, question_id, model_letter)
    cor_v1 = find_row(COR_SCORES_V1, question_id, model_letter)
    cor_v2 = find_row(COR_SCORES_V2, question_id, model_letter)
    human_v = vector(human)
    cor_v1_vec = vector(cor_v1)
    cor_v2_vec = vector(cor_v2)
    human_total = sum(human_v)
    primary_delta = abs(human_total - sum(cor_v2_vec))

    print(f"Calibration anchor: {question_id}/model{model_letter}")
    print(f"Human scores:       {human_v} total={human_total}")
    print(f"Co-rater v1 scores: {cor_v1_vec} total={sum(cor_v1_vec)}")
    print(f"Co-rater v2 scores: {cor_v2_vec} total={sum(cor_v2_vec)}")
    print(f"Divergence from v1: {abs(human_total - sum(cor_v1_vec))} total points")
    print(f"Divergence from v2: {abs(human_total - sum(cor_v2_vec))} total points")

    primary_delta = abs(human_total - sum(cor_v2_vec))
    if primary_delta > 2:
        print("Divergence from v2 exceeds 2-point threshold; diagnose before continuing.")
    else:
        print("Divergence from v2 is within the pre-specified threshold.")


if __name__ == "__main__":
    main()
