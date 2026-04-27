#!/usr/bin/env python3
"""Pick one blinded response as a calibration anchor without revealing scores."""
import csv
from pathlib import Path


HERE = Path(__file__).resolve().parent
DIMS = ["dim1_score", "dim2_score", "dim3_score", "dim4_score"]
CSV_FILES = [
    HERE / "cor_scores_v1.csv",
    HERE / "cor_scores_v2.csv",
    HERE / "cor_scores_v3.csv",
]
OUTPUT = HERE / "calibration_anchor.txt"


def read_scores(path: Path) -> dict:
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return {
        (row["question_id"], row["model_letter"]): tuple(int(row[d]) for d in DIMS)
        for row in rows
    }


def variance_score(vectors: list) -> int:
    return sum(max(v[i] for v in vectors) - min(v[i] for v in vectors) for i in range(4))


def pick_anchor() -> tuple:
    runs = [read_scores(path) for path in CSV_FILES]
    keys = sorted(runs[0])
    if any(sorted(run) != keys for run in runs[1:]):
        raise SystemExit("co-rater CSVs do not contain the same response keys")

    candidates = []
    for key in keys:
        vectors = [run[key] for run in runs]
        variability = variance_score(vectors)
        v1_total = sum(vectors[0])
        # Prefer stable responses, then mid-range totals for calibration usefulness,
        # then deterministic ordering without revealing scores.
        distance_from_midrange = abs(v1_total - 4)
        candidates.append((variability, distance_from_midrange, key))
    candidates.sort()
    return candidates[0][2]


def main() -> None:
    question_id, model_letter = pick_anchor()
    OUTPUT.write_text(f"{question_id},model{model_letter}\n", encoding="utf-8")
    print(f"wrote {OUTPUT.name}")


if __name__ == "__main__":
    main()
