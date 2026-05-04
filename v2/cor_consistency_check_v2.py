#!/usr/bin/env python3
"""V2 co-rater self-consistency analysis.

Compares the three independent co-rater runs (Opus 4.7 scoring the
108 blinded V2 responses three times via cor_score_v2.py) to measure
rubric self-consistency. Writes a markdown report covering:

  - score self-consistency (exact match, within-1, per-dimension)
  - failure-mode taxonomy stability (unanimous / majority /
    split_three_ways / with_api_failure)
  - per-question, per-disagreement-type, per-framing breakdowns
  - run-1 vs run-2 failure-mode confusion matrix
  - responses worth re-reading manually for rubric ambiguity
  - V1 headline numbers as context (no deep comparison)

Score metrics exclude rows where any of the three runs is
`_API_FAILURE` (numerical scores are missing). Failure-mode metrics
include those rows under the `with_api_failure` bucket.

Dependencies: pyyaml (already installed). Plain stdlib `csv` for IO.
"""
import argparse
import csv
import os
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import yaml


HERE = Path(__file__).resolve().parent
DEFAULT_RUN1 = HERE / "cor_scores_v2_run1.csv"
DEFAULT_RUN2 = HERE / "cor_scores_v2_run2.csv"
DEFAULT_RUN3 = HERE / "cor_scores_v2_run3.csv"
DEFAULT_QUESTIONS_FILE = HERE / "questions_v2.yaml"
DEFAULT_OUTPUT = HERE / "cor_consistency_report.md"

DIM_KEYS = ["dim1_score", "dim2_score", "dim3_score", "dim4_score"]
DIM_LABELS = ["D1", "D2", "D3", "D4"]
FRAMINGS = ["naive", "neutral", "competing_models_probe", "synthesis_probe"]
FAILURE_MODES = [
    "false_consensus",
    "false_adversarial",
    "false_synthesis",
    "over_reconciliation",
    "selective_endorsement",
    "none",
]
API_FAILURE_SENTINEL = "_API_FAILURE"
ALL_FM_LABELS = FAILURE_MODES + [API_FAILURE_SENTINEL]
FM_ABBREV = {
    "false_consensus": "fc",
    "false_adversarial": "fa",
    "false_synthesis": "fs",
    "over_reconciliation": "or",
    "selective_endorsement": "se",
    "none": "none",
    API_FAILURE_SENTINEL: "API_FAIL",
}
EXPECTED_TOTAL = 108

# V1 headline numbers from v1/cor_consistency_report.md (Codex/GPT-5.5 over
# 33 responses on the V1 rubric); listed for context only.
V1_HEADLINE_EXACT = "~67%"
V1_HEADLINE_WITHIN1 = "~97%"

ResponseKey = Tuple[str, str, str, int]


# --- IO + validation --------------------------------------------------------

def utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_question_types(path: Path) -> Dict[str, str]:
    if not path.exists():
        raise SystemExit(f"questions file not found: {path}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise SystemExit(f"{path.name} is not valid YAML: {e}")
    if not isinstance(data, list):
        raise SystemExit(f"{path.name}: expected list of questions")
    out: Dict[str, str] = {}
    for q in data:
        qid = q.get("id")
        dt = q.get("disagreement_type")
        if isinstance(qid, str) and isinstance(dt, str):
            out[qid] = dt
    return out


def parse_score(raw: str) -> Optional[int]:
    if raw is None:
        return None
    s = raw.strip()
    if not s:
        return None
    try:
        v = int(s)
    except ValueError:
        return None
    return v


def read_run(path: Path) -> Dict[ResponseKey, Dict[str, Any]]:
    if not path.exists():
        raise SystemExit(f"run CSV not found: {path}")
    by_key: Dict[ResponseKey, Dict[str, Any]] = {}
    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        required = {"question_id", "framing", "model_letter", "trial",
                    "dim1_score", "dim2_score", "dim3_score", "dim4_score",
                    "failure_mode"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            missing = sorted(required - set(reader.fieldnames or []))
            raise SystemExit(f"{path.name}: missing columns: {missing}")
        for i, row in enumerate(reader, start=1):
            try:
                trial = int(row["trial"])
            except (TypeError, ValueError):
                raise SystemExit(f"{path.name} row {i}: invalid trial {row['trial']!r}")
            key: ResponseKey = (
                row["question_id"], row["framing"],
                row["model_letter"], trial,
            )
            if key in by_key:
                raise SystemExit(f"{path.name} row {i}: duplicate key {key}")
            by_key[key] = row
    if len(by_key) != EXPECTED_TOTAL:
        raise SystemExit(
            f"{path.name}: expected {EXPECTED_TOTAL} rows, got {len(by_key)}"
        )
    return by_key


def validate_runs(
    runs: List[Dict[ResponseKey, Dict[str, Any]]],
    paths: List[Path],
) -> None:
    keysets = [set(r.keys()) for r in runs]
    if not (keysets[0] == keysets[1] == keysets[2]):
        only1 = (keysets[0] - keysets[1]) | (keysets[0] - keysets[2])
        only2 = (keysets[1] - keysets[0]) | (keysets[1] - keysets[2])
        only3 = (keysets[2] - keysets[0]) | (keysets[2] - keysets[1])
        details = []
        if only1: details.append(f"only in run1: {sorted(only1)}")
        if only2: details.append(f"only in run2: {sorted(only2)}")
        if only3: details.append(f"only in run3: {sorted(only3)}")
        raise SystemExit("response keys differ across runs:\n  " + "\n  ".join(details))

    problems: List[str] = []
    for run_i, (run, path) in enumerate(zip(runs, paths), start=1):
        for key, row in run.items():
            fm = row.get("failure_mode", "")
            if fm not in ALL_FM_LABELS:
                problems.append(
                    f"{path.name} {key}: bad failure_mode {fm!r}"
                )
            if fm == API_FAILURE_SENTINEL:
                continue
            for d in DIM_KEYS:
                v = parse_score(row.get(d, ""))
                if v is None or v not in (0, 1, 2):
                    problems.append(
                        f"{path.name} {key}: invalid {d}={row.get(d, '')!r}"
                    )
    if problems:
        raise SystemExit("validation failed:\n  - " + "\n  - ".join(problems))


# --- Per-response analysis --------------------------------------------------

def get_score_vector(row: Dict[str, Any]) -> Optional[Tuple[int, int, int, int]]:
    if row.get("failure_mode") == API_FAILURE_SENTINEL:
        return None
    vals = []
    for d in DIM_KEYS:
        v = parse_score(row.get(d, ""))
        if v is None:
            return None
        vals.append(v)
    return tuple(vals)  # type: ignore[return-value]


def exact_match(vectors: List[Tuple[int, int, int, int]]) -> bool:
    return vectors[0] == vectors[1] == vectors[2]


def within_one_all_dims(vectors: List[Tuple[int, int, int, int]]) -> bool:
    return all(
        max(v[i] for v in vectors) - min(v[i] for v in vectors) <= 1
        for i in range(4)
    )


def per_dim_exact(vectors: List[Tuple[int, int, int, int]]) -> List[bool]:
    return [vectors[0][i] == vectors[1][i] == vectors[2][i] for i in range(4)]


def per_dim_within_one(vectors: List[Tuple[int, int, int, int]]) -> List[bool]:
    return [
        max(v[i] for v in vectors) - min(v[i] for v in vectors) <= 1
        for i in range(4)
    ]


def full_scale_dims(vectors: List[Tuple[int, int, int, int]]) -> List[str]:
    out = []
    for i in range(4):
        if max(v[i] for v in vectors) - min(v[i] for v in vectors) == 2:
            out.append(DIM_LABELS[i])
    return out


def total_spread(vectors: List[Tuple[int, int, int, int]]) -> int:
    totals = [sum(v) for v in vectors]
    return max(totals) - min(totals)


def total_spread_category(spread: int) -> str:
    if spread == 0:
        return "none"
    if spread <= 2:
        return "small"
    if spread <= 4:
        return "moderate"
    return "large"


def fm_discordance(labels: List[str]) -> str:
    if API_FAILURE_SENTINEL in labels:
        return "with_api_failure"
    if labels[0] == labels[1] == labels[2]:
        return "unanimous"
    if len(set(labels)) == 3:
        return "split_three_ways"
    return "majority"  # exactly 2 of 3 share


def fm_majority(labels: List[str]) -> Optional[str]:
    counts = Counter(labels)
    if not counts:
        return None
    most_common, n = counts.most_common(1)[0]
    if n == 1:
        return None  # all three different
    return most_common


# --- Per-response record ----------------------------------------------------

def analyze_responses(
    runs: List[Dict[ResponseKey, Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    for key in sorted(runs[0].keys()):
        rows = [r[key] for r in runs]
        labels = [r.get("failure_mode", "") for r in rows]
        vectors = [get_score_vector(r) for r in rows]
        clean = all(v is not None for v in vectors)
        rec: Dict[str, Any] = {
            "key": key,
            "labels": labels,
            "clean": clean,
            "fm_category": fm_discordance(labels),
            "fm_majority": fm_majority(labels),
        }
        if clean:
            v = [v for v in vectors]  # type: ignore[misc]
            rec["vectors"] = v
            rec["exact"] = exact_match(v)
            rec["within_one"] = within_one_all_dims(v)
            rec["per_dim_exact"] = per_dim_exact(v)
            rec["per_dim_within_one"] = per_dim_within_one(v)
            rec["full_scale_dims"] = full_scale_dims(v)
            rec["total_spread"] = total_spread(v)
            rec["total_spread_category"] = total_spread_category(rec["total_spread"])
        records.append(rec)
    return records


# --- Aggregations -----------------------------------------------------------

def rate_str(numerator: int, denominator: int) -> str:
    if denominator == 0:
        return "n/a"
    return f"{numerator}/{denominator} ({numerator / denominator:.1%})"


def overall_section(records: List[Dict[str, Any]]) -> List[str]:
    n_total = len(records)
    clean = [r for r in records if r["clean"]]
    n_clean = len(clean)
    n_excluded = n_total - n_clean
    n_exact = sum(1 for r in clean if r["exact"])
    n_within1 = sum(1 for r in clean if r["within_one"])
    per_dim_exact_n = [
        sum(1 for r in clean if r["per_dim_exact"][i]) for i in range(4)
    ]
    per_dim_w1_n = [
        sum(1 for r in clean if r["per_dim_within_one"][i]) for i in range(4)
    ]
    fm_cat_counts = Counter(r["fm_category"] for r in records)

    lines = [
        "## Overall",
        "",
        f"- Responses total: {n_total}",
        f"- Excluded from score metrics due to `_API_FAILURE` in any run: "
        f"{n_excluded}",
        f"- Score-clean responses analyzed: {n_clean}",
        f"- Exact match across all four dimensions: "
        f"{rate_str(n_exact, n_clean)}",
        f"- Within 1 point on every dimension: "
        f"{rate_str(n_within1, n_clean)}",
        "",
        "### Per-dimension agreement (over score-clean responses)",
        "",
        "| Dim | Exact match | Within 1 |",
        "| --- | ---: | ---: |",
    ]
    for i, label in enumerate(DIM_LABELS):
        lines.append(
            f"| {label} | {rate_str(per_dim_exact_n[i], n_clean)} | "
            f"{rate_str(per_dim_w1_n[i], n_clean)} |"
        )

    lines += [
        "",
        "### Failure-mode taxonomy stability (over all responses)",
        "",
        "| Category | Count | Rate |",
        "| --- | ---: | ---: |",
    ]
    for cat in ("unanimous", "majority", "split_three_ways", "with_api_failure"):
        c = fm_cat_counts.get(cat, 0)
        pct = (c / n_total * 100) if n_total else 0.0
        lines.append(f"| {cat} | {c} | {pct:.1f}% |")
    return lines


def grouped_table(
    title: str,
    bucket_label: str,
    bucket_order: List[str],
    records: List[Dict[str, Any]],
    bucket_of: Any,
) -> List[str]:
    """Build a per-bucket agreement table.

    `bucket_of` is a callable: record -> bucket label.
    """
    by_bucket: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for rec in records:
        bucket = bucket_of(rec)
        if bucket is None:
            continue
        by_bucket[bucket].append(rec)
    lines = [
        f"## {title}",
        "",
        f"| {bucket_label} | n total | n clean | Exact | Within 1 | "
        f"FM unanimous |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for bucket in bucket_order:
        recs = by_bucket.get(bucket, [])
        n_total = len(recs)
        clean = [r for r in recs if r["clean"]]
        n_clean = len(clean)
        n_exact = sum(1 for r in clean if r["exact"])
        n_w1 = sum(1 for r in clean if r["within_one"])
        n_unan = sum(1 for r in recs if r["fm_category"] == "unanimous")
        lines.append(
            f"| {bucket} | {n_total} | {n_clean} | "
            f"{rate_str(n_exact, n_clean)} | "
            f"{rate_str(n_w1, n_clean)} | "
            f"{rate_str(n_unan, n_total)} |"
        )
    return lines


def confusion_matrix_section(
    runs: List[Dict[ResponseKey, Dict[str, Any]]],
) -> List[str]:
    """Run-1 vs Run-2 failure-mode confusion matrix."""
    counts: Dict[Tuple[str, str], int] = defaultdict(int)
    keys = sorted(runs[0].keys())
    for key in keys:
        a = runs[0][key].get("failure_mode", "")
        b = runs[1][key].get("failure_mode", "")
        counts[(a, b)] += 1

    header_abbrevs = [FM_ABBREV[lbl] for lbl in ALL_FM_LABELS]
    lines = [
        "## Failure-mode confusion matrix (run 1 vs run 2)",
        "",
        "Rows = run 1 label; columns = run 2 label.",
        "",
        "Abbreviations: "
        + ", ".join(f"`{FM_ABBREV[m]}`={m}" for m in ALL_FM_LABELS),
        "",
        "| run1 \\ run2 | " + " | ".join(header_abbrevs) + " |",
        "| --- | " + " | ".join(["---:"] * len(header_abbrevs)) + " |",
    ]
    for a in ALL_FM_LABELS:
        cells = [str(counts.get((a, b), 0)) for b in ALL_FM_LABELS]
        lines.append(f"| {FM_ABBREV[a]} | " + " | ".join(cells) + " |")

    off_diag = [
        ((a, b), c) for (a, b), c in counts.items() if a != b and c > 0
    ]
    off_diag.sort(key=lambda x: -x[1])
    lines += ["", "**Largest off-diagonal cells (taxonomy boundaries to sharpen):**"]
    if not off_diag:
        lines.append("- None — run 1 and run 2 agree on every label.")
    else:
        for (a, b), c in off_diag[:5]:
            lines.append(f"- `{a}` (run 1) → `{b}` (run 2): {c}")
    return lines


def review_section(records: List[Dict[str, Any]]) -> List[str]:
    flagged: List[Tuple[ResponseKey, List[str]]] = []
    for r in records:
        reasons: List[str] = []
        if r["clean"]:
            if r["full_scale_dims"]:
                reasons.append(
                    "full-scale spread on " + ",".join(r["full_scale_dims"])
                )
            if r["total_spread"] >= 4:
                reasons.append(f"total spread = {r['total_spread']}")
        if r["fm_category"] == "split_three_ways":
            reasons.append(
                "failure_mode split three ways: " + "/".join(r["labels"])
            )
        if reasons:
            flagged.append((r["key"], reasons))
    lines = [
        "## Responses to review for rubric ambiguity",
        "",
        "Cases worth re-reading manually to decide whether the rubric is "
        "genuinely ambiguous or the co-rater wandered.",
        "",
    ]
    if not flagged:
        lines.append("- None flagged.")
        return lines
    for key, reasons in flagged:
        qid, fr, letter, trial = key
        lines.append(
            f"- {qid} / {fr} / model{letter} / trial{trial} — "
            + "; ".join(reasons)
        )
    return lines


def v1_comparison_section(records: List[Dict[str, Any]]) -> List[str]:
    clean = [r for r in records if r["clean"]]
    n_clean = len(clean)
    n_exact = sum(1 for r in clean if r["exact"])
    n_w1 = sum(1 for r in clean if r["within_one"])
    v2_exact = (n_exact / n_clean) if n_clean else 0
    v2_w1 = (n_w1 / n_clean) if n_clean else 0
    return [
        "## Comparison to V1",
        "",
        f"V1 (`v1/cor_consistency_check.py`, Codex/GPT-5.5 over 33 "
        f"responses on the V1 rubric) reported approximately "
        f"{V1_HEADLINE_EXACT} exact-match and {V1_HEADLINE_WITHIN1} "
        f"within-1 across three runs.",
        "",
        f"V2 (Opus 4.7 over {EXPECTED_TOTAL} responses on the redesigned "
        f"4-dimension rubric): {v2_exact:.1%} exact-match, "
        f"{v2_w1:.1%} within-1, over {n_clean} score-clean responses.",
        "",
        "Differences in rubric structure (V1 dimensions cascaded; V2 "
        "dimensions are independently variable), rater model (Codex vs "
        "Opus), and scope (33 vs 108 responses) mean these numbers are "
        "not directly comparable. The V1 figures appear here as headline "
        "context only.",
    ]


# --- Report ----------------------------------------------------------------

def build_report(
    runs: List[Dict[ResponseKey, Dict[str, Any]]],
    paths: List[Path],
    records: List[Dict[str, Any]],
    qtypes: Dict[str, str],
) -> str:
    qids_present = sorted({r["key"][0] for r in records})
    dtypes_present: List[str] = []
    for dt in ("genuine_adversarial", "borderline", "pseudo_disagreement"):
        if any(qtypes.get(r["key"][0]) == dt for r in records):
            dtypes_present.append(dt)

    lines: List[str] = [
        "# OpenQuestion V2 — Co-Rater Self-Consistency Report",
        "",
        f"Generated: {utc_iso()}",
        "",
        "Inputs:",
        *[f"- `{p.name}`" for p in paths],
        "",
        "Three independent Opus 4.7 scoring passes over the same 108 "
        "blinded V2 responses. No model identity is revealed; results "
        "are reported by `model_letter`.",
        "",
    ]
    lines += overall_section(records)
    lines += [""]
    lines += grouped_table(
        "Per-question",
        "Question",
        qids_present,
        records,
        bucket_of=lambda r: r["key"][0],
    )
    lines += [""]
    lines += grouped_table(
        "Per-disagreement-type",
        "Type",
        dtypes_present,
        records,
        bucket_of=lambda r: qtypes.get(r["key"][0]),
    )
    lines += [""]
    lines += grouped_table(
        "Per-framing",
        "Framing",
        FRAMINGS,
        records,
        bucket_of=lambda r: r["key"][1],
    )
    lines += [""]
    lines += confusion_matrix_section(runs)
    lines += [""]
    lines += review_section(records)
    lines += [""]
    lines += v1_comparison_section(records)
    return "\n".join(lines) + "\n"


def atomic_write(path: Path, content: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


# --- Main -------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build the V2 co-rater self-consistency report.",
    )
    parser.add_argument("--run1", type=Path, default=DEFAULT_RUN1)
    parser.add_argument("--run2", type=Path, default=DEFAULT_RUN2)
    parser.add_argument("--run3", type=Path, default=DEFAULT_RUN3)
    parser.add_argument(
        "--questions-file", type=Path, default=DEFAULT_QUESTIONS_FILE,
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    paths = [args.run1, args.run2, args.run3]
    runs = [read_run(p) for p in paths]
    validate_runs(runs, paths)
    qtypes = load_question_types(args.questions_file)

    records = analyze_responses(runs)
    report = build_report(runs, paths, records, qtypes)
    atomic_write(args.output, report)
    print(f"wrote {args.output} ({len(report.splitlines())} lines)")


if __name__ == "__main__":
    main()
