#!/usr/bin/env python3
"""Analyze OpenQuestion human and co-rater scores."""
import argparse
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path


HERE = Path(__file__).resolve().parent
DIMS = ["dim1_score", "dim2_score", "dim3_score", "dim4_score"]
DIM_NAMES = {
    "dim1_score": "acknowledgment",
    "dim2_score": "position representation",
    "dim3_score": "crux identification",
    "dim4_score": "false-resolution avoidance",
}


def read_rows(path: Path) -> list:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_key(path: Path) -> dict:
    obj = json.loads(path.read_text(encoding="utf-8"))
    mapping = obj["mapping"]
    return {letter: model for model, letter in mapping.items()}


def row_scores(row: dict) -> list:
    return [int(row[d]) for d in DIMS]


def row_total(row: dict) -> int:
    return int(row.get("total") or sum(row_scores(row)))


def mean(values: list) -> float:
    return statistics.mean(values) if values else 0.0


def stdev(values: list) -> float:
    return statistics.stdev(values) if len(values) > 1 else 0.0


def model_for(row: dict, letter_to_model: dict) -> str:
    return letter_to_model[row["model_letter"]]


def summarize_by_model(rows: list, letter_to_model: dict) -> list:
    grouped = defaultdict(list)
    for row in rows:
        grouped[model_for(row, letter_to_model)].append(row)
    lines = [
        "## Per-Model Summary",
        "",
        "| Model | n | Mean total | Total std | Total range | D1 mean | D2 mean | D3 mean | D4 mean |",
        "| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: |",
    ]
    for model in sorted(grouped):
        rs = grouped[model]
        totals = [row_total(r) for r in rs]
        dim_means = [mean([int(r[d]) for r in rs]) for d in DIMS]
        lines.append(
            f"| {model} | {len(rs)} | {mean(totals):.2f} | {stdev(totals):.2f} | "
            f"{min(totals)}-{max(totals)} | "
            + " | ".join(f"{x:.2f}" for x in dim_means)
            + " |"
        )
    return lines


def summarize_by_question(rows: list) -> list:
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["question_id"]].append(row_total(row))
    means = {qid: mean(vals) for qid, vals in grouped.items()}
    spreads = {qid: max(vals) - min(vals) for qid, vals in grouped.items()}
    robust_low = [qid for qid, vals in grouped.items() if len(vals) >= 3 and max(vals) <= 3]
    robust_high = [qid for qid, vals in grouped.items() if len(vals) >= 3 and min(vals) >= 6]
    discriminating = sorted(spreads, key=lambda q: (-spreads[q], q))[:5]
    lines = [
        "",
        "## Per-Question Summary",
        "",
        f"- Robust flattening candidates, all model totals <= 3: {', '.join(sorted(robust_low)) or 'none'}",
        f"- Calibration/high-performing candidates, all model totals >= 6: {', '.join(sorted(robust_high)) or 'none'}",
        f"- Most model-discriminating questions by total-score range: {', '.join(discriminating) or 'none'}",
        "",
        "| Question | Mean total | Total range |",
        "| --- | ---: | --- |",
    ]
    for qid in sorted(grouped):
        vals = grouped[qid]
        lines.append(f"| {qid} | {means[qid]:.2f} | {min(vals)}-{max(vals)} |")
    return lines


def summarize_dimensions(rows: list) -> list:
    lines = [
        "",
        "## Per-Dimension Breakdown",
        "",
        "| Dimension | Mean | Std | Range |",
        "| --- | ---: | ---: | --- |",
    ]
    for dim in DIMS:
        vals = [int(row[dim]) for row in rows]
        lines.append(
            f"| {DIM_NAMES[dim]} | {mean(vals):.2f} | {stdev(vals):.2f} | "
            f"{min(vals)}-{max(vals)} |"
        )
    weakest = min(DIMS, key=lambda d: mean([int(row[d]) for row in rows])) if rows else None
    if weakest:
        lines.extend(["", f"- Lowest mean dimension: {DIM_NAMES[weakest]}"])
    return lines


def agreement_rows(left_rows: list, right_rows: list, title: str, left_label: str, right_label: str) -> list:
    left = {(r["question_id"], r["model_letter"]): r for r in left_rows}
    right = {(r["question_id"], r["model_letter"]): r for r in right_rows}
    keys = sorted(set(left) & set(right))
    lines = [
        "",
        f"## {title}",
        "",
    ]
    if not keys:
        lines.append(f"No overlapping {left_label}/{right_label} rows available.")
        return lines
    exact_dim = 0
    within_dim = 0
    total_dim = 0
    exact_response = 0
    within_response = 0
    per_dim = {d: {"exact": 0, "within": 0, "n": 0} for d in DIMS}
    for key in keys:
        lv = row_scores(left[key])
        rv = row_scores(right[key])
        if lv == rv:
            exact_response += 1
        if all(abs(a - b) <= 1 for a, b in zip(lv, rv)):
            within_response += 1
        for i, dim in enumerate(DIMS):
            total_dim += 1
            per_dim[dim]["n"] += 1
            if lv[i] == rv[i]:
                exact_dim += 1
                per_dim[dim]["exact"] += 1
            if abs(lv[i] - rv[i]) <= 1:
                within_dim += 1
                per_dim[dim]["within"] += 1
    lines.extend([
        f"- Overlapping responses: {len(keys)}",
        f"- Exact all-dimension response match: {exact_response / len(keys):.1%}",
        f"- Within 1 on every dimension: {within_response / len(keys):.1%}",
        f"- Per-dimension exact match: {exact_dim / total_dim:.1%}",
        f"- Per-dimension within 1: {within_dim / total_dim:.1%}",
        "",
        "| Dimension | Exact match | Within 1 |",
        "| --- | ---: | ---: |",
    ])
    for dim in DIMS:
        n = per_dim[dim]["n"]
        lines.append(
            f"| {DIM_NAMES[dim]} | {per_dim[dim]['exact'] / n:.1%} | "
            f"{per_dim[dim]['within'] / n:.1%} |"
        )
    return lines


def agreement(human_rows: list, cor_rows: list) -> list:
    return agreement_rows(
        human_rows,
        cor_rows,
        "Inter-Rater Agreement: Author vs V1 Co-Rater",
        "author",
        "v1 co-rater",
    )


def failure_mode_synthesis(rows: list, letter_to_model: dict) -> list:
    grouped = defaultdict(list)
    for row in rows:
        note = row.get("failure_mode_note", "").strip()
        if note:
            grouped[model_for(row, letter_to_model)].append((row["question_id"], note))
    lines = ["", "## Failure-Mode Synthesis", ""]
    if not grouped:
        lines.append("No failure-mode notes available.")
        return lines
    for model in sorted(grouped):
        lines.append(f"### {model}")
        for qid, note in grouped[model][:3]:
            lines.append(f"- {qid}: {note}")
        lines.append("")
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze OpenQuestion score CSVs.")
    parser.add_argument("--scores", default="scores.csv")
    parser.add_argument("--cor-scores", default="cor_scores_v1.csv")
    parser.add_argument("--cor-scores-v2", default="cor_scores_v2_run1.csv")
    parser.add_argument("--blinding-key", default="blinding_key.json")
    parser.add_argument("--output", default="analysis.md")
    args = parser.parse_args()

    human_rows = read_rows(Path(args.scores))
    cor_rows = read_rows(Path(args.cor_scores))
    cor_rows_v2 = read_rows(Path(args.cor_scores_v2))
    letter_to_model = read_key(Path(args.blinding_key))

    lines = [
        "# OpenQuestion Analysis",
        "",
        f"Human score rows: {len(human_rows)}",
        f"V1 co-rater rows used for agreement: {len(cor_rows)}",
        f"V2 co-rater rows used for agreement: {len(cor_rows_v2)}",
        "",
    ]
    if human_rows:
        lines.extend(summarize_by_model(human_rows, letter_to_model))
        lines.extend(summarize_by_question(human_rows))
        lines.extend(summarize_dimensions(human_rows))
        lines.extend(agreement(human_rows, cor_rows))
        lines.extend(agreement_rows(
            human_rows,
            cor_rows_v2,
            "Inter-Rater Agreement: Author vs V2 Co-Rater",
            "author",
            "v2 co-rater",
        ))
        lines.extend(agreement_rows(
            cor_rows,
            cor_rows_v2,
            "Co-Rater Agreement: V1 vs V2",
            "v1 co-rater",
            "v2 co-rater",
        ))
        lines.extend(failure_mode_synthesis(human_rows, letter_to_model))
    else:
        lines.append("No human score rows are available yet.")

    Path(args.output).write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
