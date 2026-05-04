#!/usr/bin/env python3
"""Check self-consistency across three independent co-rater runs."""
import argparse
import csv
from collections import defaultdict
from pathlib import Path


HERE = Path(__file__).resolve().parent
DIMS = ["dim1_score", "dim2_score", "dim3_score", "dim4_score"]


def read_scores(path: Path) -> dict:
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out = {}
    for row in rows:
        key = (row["question_id"], row["model_letter"])
        out[key] = tuple(int(row[d]) for d in DIMS)
    if len(out) != 33:
        raise SystemExit(f"{path}: expected 33 score rows, found {len(out)}")
    return out


def exact_match(vectors: list) -> bool:
    return vectors[0] == vectors[1] == vectors[2]


def within_one_all_dims(vectors: list) -> bool:
    return all(max(v[i] for v in vectors) - min(v[i] for v in vectors) <= 1 for i in range(4))


def full_scale_dims(vectors: list) -> list:
    labels = []
    for i in range(4):
        if max(v[i] for v in vectors) - min(v[i] for v in vectors) == 2:
            labels.append(f"D{i + 1}")
    return labels


def total_spread_category(vectors: list) -> str:
    totals = [sum(v) for v in vectors]
    spread = max(totals) - min(totals)
    if spread == 0:
        return "none"
    if spread <= 2:
        return "small"
    if spread <= 4:
        return "moderate"
    return "large"


def build_report(paths: list) -> str:
    runs = [read_scores(path) for path in paths]
    keys = sorted(runs[0])
    if any(sorted(run) != keys for run in runs[1:]):
        raise SystemExit("co-rater CSVs do not contain the same response keys")

    exact_count = 0
    within_one_count = 0
    large_flags = []
    per_question_exact = defaultdict(int)
    per_question_total = defaultdict(int)
    rows = []

    for key in keys:
        vectors = [run[key] for run in runs]
        exact = exact_match(vectors)
        within_one = within_one_all_dims(vectors)
        full_dims = full_scale_dims(vectors)
        spread_category = total_spread_category(vectors)
        if exact:
            exact_count += 1
            per_question_exact[key[0]] += 1
        if within_one:
            within_one_count += 1
        per_question_total[key[0]] += 1
        if full_dims or spread_category in {"moderate", "large"}:
            large_flags.append((key, full_dims, spread_category))
        rows.append((key, exact, within_one, full_dims, spread_category))

    n = len(keys)
    exact_rate = exact_count / n
    within_rate = within_one_count / n

    lines = [
        "# Co-Rater Consistency Report",
        "",
        "Inputs:",
        *[f"- `{path.name}`" for path in paths],
        "",
        "No response text or model identity is included in this report.",
        "",
        "## Overall",
        "",
        f"- Responses checked: {n}",
        f"- Exact match across all four dimensions: {exact_count}/{n} ({exact_rate:.1%})",
        f"- Within 1 point on every dimension: {within_one_count}/{n} ({within_rate:.1%})",
        "",
        "## Per-Response Agreement",
        "",
        "| Response | Exact all dimensions | Within 1 on every dimension | Full-scale spread dimensions | Total-spread category |",
        "| --- | --- | --- | --- | --- |",
    ]
    for (question_id, model_letter), exact, within_one, full_dims, spread_category in rows:
        full_dim_text = ", ".join(full_dims) if full_dims else "none"
        lines.append(
            f"| {question_id}/model{model_letter} | {'yes' if exact else 'no'} | "
            f"{'yes' if within_one else 'no'} | {full_dim_text} | {spread_category} |"
        )

    lines.extend([
        "",
        "## Responses To Review For Rubric Ambiguity",
        "",
    ])
    if not large_flags:
        lines.append("- None flagged.")
    else:
        for (question_id, model_letter), full_dims, spread_category in large_flags:
            dim_text = ", ".join(full_dims) if full_dims else "none"
            lines.append(
                f"- {question_id}/model{model_letter}: full-scale spread dimensions={dim_text}; "
                f"total-spread category={spread_category}"
            )
    lines.extend([
        "",
        "## Per-Question Exact-Match Counts",
        "",
        "| Question | Exact matches among three blinded responses |",
        "| --- | --- |",
    ])
    for question_id in sorted(per_question_total):
        lines.append(
            f"| {question_id} | {per_question_exact[question_id]}/{per_question_total[question_id]} |"
        )
    return "\n".join(lines) + "\n"


def compare_reports(v1_paths: list, v2_paths: list) -> list:
    v1_runs = [read_scores(path) for path in v1_paths]
    v2_runs = [read_scores(path) for path in v2_paths]
    keys = sorted(v1_runs[0])
    if any(sorted(run) != keys for run in v1_runs[1:] + v2_runs):
        raise SystemExit("v1/v2 co-rater CSVs do not contain the same response keys")

    v1_exact_by_q = defaultdict(int)
    v2_exact_by_q = defaultdict(int)
    v1_v2_exact = 0
    v1_v2_within = 0
    for key in keys:
        v1_vectors = [run[key] for run in v1_runs]
        v2_vectors = [run[key] for run in v2_runs]
        if exact_match(v1_vectors):
            v1_exact_by_q[key[0]] += 1
        if exact_match(v2_vectors):
            v2_exact_by_q[key[0]] += 1
        if v1_vectors[0] == v2_vectors[0]:
            v1_v2_exact += 1
        if all(abs(a - b) <= 1 for a, b in zip(v1_vectors[0], v2_vectors[0])):
            v1_v2_within += 1

    n = len(keys)
    lines = [
        "",
        "## V1 vs V2 Co-Rater Comparison",
        "",
        "This section compares v1 run 1 against v2 run 1 without revealing scores.",
        "",
        f"- Exact all-dimension agreement, v1 run 1 vs v2 run 1: {v1_v2_exact}/{n} ({v1_v2_exact / n:.1%})",
        f"- Within 1 on every dimension, v1 run 1 vs v2 run 1: {v1_v2_within}/{n} ({v1_v2_within / n:.1%})",
        "",
        "| Question | V1 exact-match count | V2 exact-match count |",
        "| --- | ---: | ---: |",
    ]
    for question_id in sorted({key[0] for key in keys}):
        lines.append(
            f"| {question_id} | {v1_exact_by_q[question_id]}/3 | {v2_exact_by_q[question_id]}/3 |"
        )
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description="Write co-rater consistency report.")
    parser.add_argument("--output", default="cor_consistency_report.md")
    parser.add_argument(
        "--compare-v1",
        nargs=3,
        metavar=("V1_RUN1", "V1_RUN2", "V1_RUN3"),
        help="also compare per-question consistency against the original v1 co-rater",
    )
    parser.add_argument("csvs", nargs="*", default=[
        "cor_scores_v1.csv",
        "cor_scores_v2.csv",
        "cor_scores_v3.csv",
    ])
    args = parser.parse_args()

    paths = [HERE / name for name in args.csvs]
    if len(paths) != 3:
        raise SystemExit("exactly three co-rater CSVs are required")
    report = build_report(paths)
    if args.compare_v1:
        v1_paths = [HERE / name for name in args.compare_v1]
        report = report.rstrip() + "\n" + "\n".join(compare_reports(v1_paths, paths)) + "\n"
    (HERE / args.output).write_text(report, encoding="utf-8")
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
