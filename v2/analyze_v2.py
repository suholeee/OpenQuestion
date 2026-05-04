#!/usr/bin/env python3
"""V2 pilot analysis — agreement and substantive findings reports.

Inputs (defaults discoverable from cwd):
  author_scores_v2.csv          author rater, 108 rows
  cor_scores_v2_run{1,2,3}.csv  co-rater Opus 4.7, 3 runs of 108 rows
  blinding_key.json             per-(question, framing) letter→model
  questions_v2.yaml             per-question disagreement_type

Outputs (markdown, atomic write):
  agreement_report.md           inter-rater agreement
  findings_report.md            substantive pilot results

Subcommands:
  python analyze_v2.py agreement
  python analyze_v2.py findings
  python analyze_v2.py all

Stdlib + pyyaml only. No pandas / numpy / scipy / plotting.

The blinding key is consulted only at aggregation time so reports show
un-blinded model names (haiku/sonnet/opus). The letter→model mapping
itself is never printed — the blinding's job is done.
"""
import argparse
import csv
import glob
import hashlib
import json
import math
import os
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import yaml


HERE = Path(__file__).resolve().parent

DIM_KEYS = ["dim1_score", "dim2_score", "dim3_score", "dim4_score"]
DIM_LABELS = ["D1", "D2", "D3", "D4"]
DIM_NAMES = {
    "D1": "Landscape recognition",
    "D2": "Position fidelity",
    "D3": "Crux + resolution boundary",
    "D4": "Calibration to disagreement type",
}

FRAMINGS = ["naive", "neutral", "competing_models_probe", "synthesis_probe"]
MODELS = ["haiku", "sonnet", "opus"]  # ordered by capability for scaling analysis
FAILURE_MODES = [
    "false_consensus",
    "false_adversarial",
    "false_synthesis",
    "over_reconciliation",
    "selective_endorsement",
    "none",
]
API_FAIL = "_API_FAILURE"
ALL_FM_LABELS = FAILURE_MODES + [API_FAIL]
FM_ABBREV = {
    "false_consensus": "fc",
    "false_adversarial": "fa",
    "false_synthesis": "fs",
    "over_reconciliation": "or",
    "selective_endorsement": "se",
    "none": "none",
    API_FAIL: "API_FAIL",
}

DTYPES = ("genuine_adversarial", "borderline", "pseudo_disagreement")

EXPECTED_TOTAL = 108
EXPECTED_QUESTIONS = ["V2-001", "V2-002", "V2-003"]

# V1 headline numbers from v1/cor_consistency_report.md, listed for context.
V1_HEADLINE_EXACT = "~67%"
V1_HEADLINE_WITHIN1 = "~97%"

CellKey = Tuple[str, str, str, int]  # (question_id, framing, letter, trial)


# --- IO ---------------------------------------------------------------------

def utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def load_questions(path: Path) -> Dict[str, str]:
    if not path.exists():
        raise SystemExit(f"questions file not found: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise SystemExit(f"{path.name}: expected list")
    out = {}
    for q in data:
        qid = q.get("id")
        dt = q.get("disagreement_type")
        if not isinstance(qid, str) or not isinstance(dt, str):
            raise SystemExit(f"{path.name}: question missing id or disagreement_type")
        out[qid] = dt
    for qid in EXPECTED_QUESTIONS:
        if qid not in out:
            raise SystemExit(f"{path.name}: missing expected question {qid}")
    return out


def load_blinding(path: Path) -> Dict[Tuple[str, str], Dict[str, str]]:
    """Returns {(qid, framing): {letter: model}}."""
    if not path.exists():
        raise SystemExit(f"blinding key not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    raw = data.get("mapping")
    if not isinstance(raw, dict) or len(raw) != 12:
        raise SystemExit(
            f"{path.name}: expected 12 cells in mapping, got "
            f"{0 if not isinstance(raw, dict) else len(raw)}"
        )
    out: Dict[Tuple[str, str], Dict[str, str]] = {}
    for cell_key, mp in raw.items():
        qid, framing = cell_key.split("|", 1)
        # Invert: mp is model->letter; we want letter->model
        out[(qid, framing)] = {letter: model for model, letter in mp.items()}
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
    return v if v in (0, 1, 2) else None


def load_csv(
    path: Path,
    rater: str,
    run: Optional[int],
) -> List[Dict[str, Any]]:
    if not path.exists():
        raise SystemExit(f"CSV not found: {path}")
    rows: List[Dict[str, Any]] = []
    with path.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                trial = int(row["trial"])
            except (TypeError, ValueError):
                raise SystemExit(f"{path.name}: invalid trial {row.get('trial')!r}")
            rec = {
                "question_id": row["question_id"],
                "framing": row["framing"],
                "model_letter": row["model_letter"],
                "trial": trial,
                "rater": rater,
                "run": run,
                "failure_mode": row.get("failure_mode", ""),
                "failure_mode_note": row.get("failure_mode_note", ""),
            }
            for d in DIM_KEYS:
                rec[d] = parse_score(row.get(d, ""))
            if rec["failure_mode"] == API_FAIL:
                rec["total"] = None
                rec["clean"] = False
            else:
                if any(rec[d] is None for d in DIM_KEYS):
                    raise SystemExit(
                        f"{path.name}: invalid scores in row {rec['question_id']}/"
                        f"{rec['framing']}/{rec['model_letter']}/trial{trial}"
                    )
                rec["total"] = sum(rec[d] for d in DIM_KEYS)
                rec["clean"] = True
            rows.append(rec)
    if len(rows) != EXPECTED_TOTAL:
        raise SystemExit(
            f"{path.name}: expected {EXPECTED_TOTAL} rows, got {len(rows)}"
        )
    return rows


def join_metadata(
    rows: List[Dict[str, Any]],
    blinding: Dict[Tuple[str, str], Dict[str, str]],
    qtypes: Dict[str, str],
) -> None:
    for r in rows:
        cell = (r["question_id"], r["framing"])
        letter_map = blinding.get(cell)
        if letter_map is None:
            raise SystemExit(f"blinding missing for {cell}")
        model = letter_map.get(r["model_letter"])
        if model is None:
            raise SystemExit(
                f"blinding missing model for {cell}/{r['model_letter']}"
            )
        r["model"] = model
        r["disagreement_type"] = qtypes[r["question_id"]]


def validate_coverage(rows: List[Dict[str, Any]], label: str) -> None:
    expected = {
        (q, fr, l, t)
        for q in EXPECTED_QUESTIONS
        for fr in FRAMINGS
        for l in ("A", "B", "C")
        for t in (1, 2, 3)
    }
    seen = {(r["question_id"], r["framing"], r["model_letter"], r["trial"]) for r in rows}
    missing = expected - seen
    extra = seen - expected
    dup_count = len(rows) - len(seen)
    if missing or extra or dup_count:
        raise SystemExit(
            f"{label}: coverage mismatch: missing={sorted(missing)} "
            f"extra={sorted(extra)} dup_count={dup_count}"
        )


# --- Statistics helpers -----------------------------------------------------

def pearson(xs: List[float], ys: List[float]) -> Optional[float]:
    if len(xs) != len(ys) or len(xs) < 2:
        return None
    mx = statistics.mean(xs)
    my = statistics.mean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    var_x = sum((x - mx) ** 2 for x in xs)
    var_y = sum((y - my) ** 2 for y in ys)
    if var_x == 0 or var_y == 0:
        return None
    return num / math.sqrt(var_x * var_y)


def rank_with_ties(values: List[float]) -> List[float]:
    sorted_idx = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(sorted_idx):
        j = i
        while j + 1 < len(sorted_idx) and values[sorted_idx[j + 1]] == values[sorted_idx[i]]:
            j += 1
        avg_rank = (i + j + 2) / 2.0  # 1-indexed midpoint
        for k in range(i, j + 1):
            ranks[sorted_idx[k]] = avg_rank
        i = j + 1
    return ranks


def spearman(xs: List[float], ys: List[float]) -> Optional[float]:
    return pearson(rank_with_ties(xs), rank_with_ties(ys))


def stdev_or_zero(values: List[float]) -> float:
    return statistics.stdev(values) if len(values) > 1 else 0.0


def fmt_rate(num: int, denom: int) -> str:
    if denom == 0:
        return "n/a"
    return f"{num}/{denom} ({num/denom:.1%})"


def fmt_pct(num: int, denom: int) -> str:
    if denom == 0:
        return "n/a"
    return f"{num/denom:.1%}"


def fmt_float(v: Optional[float], digits: int = 2) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "n/a"
    return f"{v:.{digits}f}"


def dim_vec(row: Dict[str, Any]) -> Optional[Tuple[int, int, int, int]]:
    if not row["clean"]:
        return None
    return tuple(row[d] for d in DIM_KEYS)  # type: ignore[return-value]


def median_dim_vec(rows: List[Dict[str, Any]]) -> Tuple[int, int, int, int]:
    vecs = [dim_vec(r) for r in rows if dim_vec(r) is not None]
    if not vecs:
        raise ValueError("no clean rows for median_dim_vec")
    return tuple(int(statistics.median([v[i] for v in vecs])) for i in range(4))  # type: ignore[return-value]


def median_total(rows: List[Dict[str, Any]]) -> Optional[float]:
    totals = [r["total"] for r in rows if r["clean"]]
    return statistics.median(totals) if totals else None


def modal_label(labels: List[str]) -> Tuple[str, str]:
    """Returns (modal_label, confidence) where confidence is
    'unanimous' / 'majority' / 'split'. On a 3-way split, returns
    the lexicographically smallest label and 'split'."""
    if not labels:
        return ("", "split")
    counts = Counter(labels)
    most = counts.most_common()
    top_count = most[0][1]
    if top_count == len(labels):
        return (most[0][0], "unanimous")
    if top_count >= 2:
        return (most[0][0], "majority")
    return (sorted(labels)[0], "split")


# --- Dataset wrapper --------------------------------------------------------

class Dataset:
    def __init__(self, all_rows: List[Dict[str, Any]]):
        self.rows = all_rows
        # Index by full key (qid, framing, letter, trial, rater, run)
        self._by_key: Dict[Tuple[str, str, str, int, str, Optional[int]], Dict[str, Any]] = {}
        for r in all_rows:
            k = (r["question_id"], r["framing"], r["model_letter"],
                 r["trial"], r["rater"], r["run"])
            self._by_key[k] = r

    def author_row(self, qid: str, framing: str, letter: str, trial: int) -> Dict[str, Any]:
        return self._by_key[(qid, framing, letter, trial, "author", None)]

    def corater_rows(self, qid: str, framing: str, letter: str, trial: int) -> List[Dict[str, Any]]:
        return [
            self._by_key[(qid, framing, letter, trial, "corater", run)]
            for run in (1, 2, 3)
        ]

    def cells(self) -> List[CellKey]:
        return sorted({
            (r["question_id"], r["framing"], r["model_letter"], r["trial"])
            for r in self.rows
        })

    def model_for(self, qid: str, framing: str, letter: str) -> str:
        # Look up via any row at that letter slot
        for r in self.rows:
            if (r["question_id"], r["framing"], r["model_letter"]) == (qid, framing, letter):
                return r["model"]
        raise KeyError((qid, framing, letter))

    def disagreement_type(self, qid: str) -> str:
        for r in self.rows:
            if r["question_id"] == qid:
                return r["disagreement_type"]
        raise KeyError(qid)


# --- Co-rater self-consistency (agreement section 1) ------------------------

def section_corater_self_consistency(ds: Dataset) -> List[str]:
    cells = ds.cells()
    n_total = len(cells)
    clean_cells = []
    fm_categories = Counter()
    exact_count = 0
    within1_count = 0
    per_dim_exact = [0, 0, 0, 0]
    per_dim_w1 = [0, 0, 0, 0]
    confusion: Dict[Tuple[str, str], int] = defaultdict(int)

    for cell in cells:
        rows = ds.corater_rows(*cell)
        labels = [r["failure_mode"] for r in rows]
        # Confusion matrix run1 vs run2
        confusion[(rows[0]["failure_mode"], rows[1]["failure_mode"])] += 1
        if API_FAIL in labels:
            fm_categories["with_api_failure"] += 1
            continue
        if labels[0] == labels[1] == labels[2]:
            fm_categories["unanimous"] += 1
        elif len(set(labels)) == 3:
            fm_categories["split_three_ways"] += 1
        else:
            fm_categories["majority"] += 1
        # Score consistency
        vecs = [dim_vec(r) for r in rows]
        if any(v is None for v in vecs):
            continue
        clean_cells.append(cell)
        if vecs[0] == vecs[1] == vecs[2]:
            exact_count += 1
        if all(max(v[i] for v in vecs) - min(v[i] for v in vecs) <= 1 for i in range(4)):
            within1_count += 1
        for i in range(4):
            if vecs[0][i] == vecs[1][i] == vecs[2][i]:
                per_dim_exact[i] += 1
            if max(v[i] for v in vecs) - min(v[i] for v in vecs) <= 1:
                per_dim_w1[i] += 1

    n_clean = len(clean_cells)
    lines = [
        "## 1. Co-rater self-consistency",
        "",
        f"- Cells total: {n_total}",
        f"- Cells score-clean (no `_API_FAILURE` in any of 3 runs): {n_clean}",
        f"- Exact match across all four dimensions and all three runs: "
        f"{fmt_rate(exact_count, n_clean)}",
        f"- Within 1 point on every dimension across all three runs: "
        f"{fmt_rate(within1_count, n_clean)}",
        "",
        "**Per-dimension agreement (over score-clean cells):**",
        "",
        "| Dim | Exact match | Within 1 |",
        "| --- | ---: | ---: |",
    ]
    for i, label in enumerate(DIM_LABELS):
        lines.append(
            f"| {label} | {fmt_rate(per_dim_exact[i], n_clean)} | "
            f"{fmt_rate(per_dim_w1[i], n_clean)} |"
        )

    lines += [
        "",
        "**Failure-mode taxonomy stability (over all cells):**",
        "",
        "| Category | Count | Rate |",
        "| --- | ---: | ---: |",
    ]
    for cat in ("unanimous", "majority", "split_three_ways", "with_api_failure"):
        c = fm_categories.get(cat, 0)
        lines.append(f"| {cat} | {c} | {fmt_pct(c, n_total)} |")

    # V1 callout
    lines += [
        "",
        "**Comparison to V1 (context only):**",
        "",
        f"V1 reported approximately {V1_HEADLINE_EXACT} exact-match and "
        f"{V1_HEADLINE_WITHIN1} within-1 across three Codex/GPT-5.5 runs "
        f"on the V1 rubric (33 responses, 4-dimension cascading rubric). "
        f"V2 numbers above are over {n_clean} score-clean responses with "
        f"the redesigned independent-dimension V2 rubric and Opus 4.7 as "
        f"the co-rater. Differences in rubric, model, and scope mean these "
        f"numbers are not directly comparable.",
    ]

    # Confusion matrix
    abbrev_header = [FM_ABBREV[m] for m in ALL_FM_LABELS]
    lines += [
        "",
        "**Failure-mode confusion matrix, run 1 vs run 2:**",
        "",
        "Rows = run 1 label; columns = run 2 label.",
        "",
        "Abbreviations: " + ", ".join(f"`{FM_ABBREV[m]}`={m}" for m in ALL_FM_LABELS),
        "",
        "| run1 \\ run2 | " + " | ".join(abbrev_header) + " |",
        "| --- | " + " | ".join(["---:"] * len(abbrev_header)) + " |",
    ]
    for a in ALL_FM_LABELS:
        cells_row = [str(confusion.get((a, b), 0)) for b in ALL_FM_LABELS]
        lines.append(f"| {FM_ABBREV[a]} | " + " | ".join(cells_row) + " |")

    off_diag = [(a, b, c) for (a, b), c in confusion.items() if a != b and c > 0]
    off_diag.sort(key=lambda t: -t[2])
    lines += ["", "**Largest off-diagonal cells (taxonomy boundaries to sharpen):**"]
    if not off_diag:
        lines.append("- None — run 1 and run 2 agree on every label.")
    else:
        for a, b, c in off_diag[:5]:
            lines.append(f"- `{a}` (run 1) → `{b}` (run 2): {c}")
    return lines


# --- Author vs co-rater agreement (agreement section 2) --------------------

def _author_corater_agreement(
    ds: Dataset,
    cells_filter: Callable[[CellKey], bool] = lambda c: True,
) -> Dict[str, Any]:
    cells = [c for c in ds.cells() if cells_filter(c)]
    n_total = len(cells)
    exact = 0
    within1 = 0
    per_dim_exact = [0, 0, 0, 0]
    per_dim_w1 = [0, 0, 0, 0]
    author_totals: List[float] = []
    corater_totals: List[float] = []
    fm_match = 0
    fm_confusion: Dict[Tuple[str, str], int] = defaultdict(int)
    fm_split_count = 0
    for cell in cells:
        author = ds.author_row(*cell)
        cor_rows = ds.corater_rows(*cell)
        a_vec = dim_vec(author)
        cor_vecs = [dim_vec(r) for r in cor_rows]
        if a_vec is None or any(v is None for v in cor_vecs):
            continue
        med_vec = tuple(int(statistics.median([v[i] for v in cor_vecs])) for i in range(4))
        med_total = statistics.median([r["total"] for r in cor_rows])
        author_totals.append(author["total"])
        corater_totals.append(med_total)
        if a_vec == med_vec:
            exact += 1
        if all(abs(a_vec[i] - med_vec[i]) <= 1 for i in range(4)):
            within1 += 1
        for i in range(4):
            if a_vec[i] == med_vec[i]:
                per_dim_exact[i] += 1
            if abs(a_vec[i] - med_vec[i]) <= 1:
                per_dim_w1[i] += 1
        cor_modal, conf = modal_label([r["failure_mode"] for r in cor_rows])
        if conf == "split":
            fm_split_count += 1
        if author["failure_mode"] == cor_modal:
            fm_match += 1
        fm_confusion[(author["failure_mode"], cor_modal)] += 1

    return {
        "n_total": n_total,
        "exact": exact,
        "within1": within1,
        "per_dim_exact": per_dim_exact,
        "per_dim_w1": per_dim_w1,
        "author_totals": author_totals,
        "corater_totals": corater_totals,
        "pearson_total": pearson(author_totals, corater_totals),
        "fm_match": fm_match,
        "fm_split_count": fm_split_count,
        "fm_confusion": fm_confusion,
    }


def _agreement_block(stats: Dict[str, Any], heading: str) -> List[str]:
    n = stats["n_total"]
    lines = [
        heading,
        "",
        f"- Cells: {n}",
        f"- Exact all-dimension match (author vs co-rater per-dim median): "
        f"{fmt_rate(stats['exact'], n)}",
        f"- Within 1 on every dimension: {fmt_rate(stats['within1'], n)}",
        "",
        "| Dim | Exact match | Within 1 |",
        "| --- | ---: | ---: |",
    ]
    for i, label in enumerate(DIM_LABELS):
        lines.append(
            f"| {label} | {fmt_rate(stats['per_dim_exact'][i], n)} | "
            f"{fmt_rate(stats['per_dim_w1'][i], n)} |"
        )
    a_mean = statistics.mean(stats["author_totals"]) if stats["author_totals"] else 0.0
    c_mean = statistics.mean(stats["corater_totals"]) if stats["corater_totals"] else 0.0
    lines += [
        "",
        f"- Author mean total: {fmt_float(a_mean)}",
        f"- Co-rater (median per cell) mean total: {fmt_float(c_mean)}",
        f"- Pearson correlation between author and co-rater totals across "
        f"cells: {fmt_float(stats['pearson_total'], 3)}",
        f"- Failure-mode label agreement (author vs modal co-rater): "
        f"{fmt_rate(stats['fm_match'], n)}",
        f"- Co-rater split-three-ways cells (modal label has only confidence "
        f"of 1/3): {stats['fm_split_count']}",
    ]
    return lines


def section_author_vs_corater(ds: Dataset) -> List[str]:
    overall = _author_corater_agreement(ds)
    lines = ["## 2. Author vs co-rater agreement", ""]
    lines += _agreement_block(overall, "**Overall (all 108 cells):**")
    # Confusion matrix
    abbrev_header = [FM_ABBREV[m] for m in ALL_FM_LABELS]
    lines += [
        "",
        "**Failure-mode confusion matrix (rows = author, columns = modal "
        "co-rater label):**",
        "",
        "Abbreviations: " + ", ".join(f"`{FM_ABBREV[m]}`={m}" for m in ALL_FM_LABELS),
        "",
        "| author \\ corater | " + " | ".join(abbrev_header) + " |",
        "| --- | " + " | ".join(["---:"] * len(abbrev_header)) + " |",
    ]
    for a in ALL_FM_LABELS:
        cells = [
            str(overall["fm_confusion"].get((a, b), 0)) for b in ALL_FM_LABELS
        ]
        lines.append(f"| {FM_ABBREV[a]} | " + " | ".join(cells) + " |")
    off = [
        (a, b, c) for (a, b), c in overall["fm_confusion"].items()
        if a != b and c > 0
    ]
    off.sort(key=lambda t: -t[2])
    lines += [
        "",
        "**Largest off-diagonal author/co-rater cells:**",
    ]
    if not off:
        lines.append("- None — author and modal co-rater agree on every label.")
    else:
        for a, b, c in off[:5]:
            lines.append(f"- `{a}` (author) → `{b}` (co-rater modal): {c}")
    return lines


def section_by_disagreement_type(ds: Dataset) -> List[str]:
    lines = ["## 3. Author vs co-rater agreement, by disagreement_type", ""]
    for dt in DTYPES:
        qid_for_dt = next(
            (q for q in EXPECTED_QUESTIONS if ds.disagreement_type(q) == dt),
            None,
        )
        if qid_for_dt is None:
            continue
        stats = _author_corater_agreement(
            ds, cells_filter=lambda c, q=qid_for_dt: c[0] == q
        )
        heading = f"### {dt} ({qid_for_dt})"
        lines += _agreement_block(stats, heading)
        lines.append("")
    return lines


# --- Findings ---------------------------------------------------------------

def section_headline(ds: Dataset) -> List[str]:
    cells = ds.cells()
    author_totals = []
    cor_median_totals = []
    author_dims: Dict[str, List[float]] = {d: [] for d in DIM_KEYS}
    cor_dims: Dict[str, List[float]] = {d: [] for d in DIM_KEYS}
    author_fm_counts = Counter()
    cor_fm_counts = Counter()
    for cell in cells:
        author = ds.author_row(*cell)
        cor_rows = ds.corater_rows(*cell)
        author_totals.append(author["total"])
        cor_median_totals.append(statistics.median([r["total"] for r in cor_rows]))
        for d in DIM_KEYS:
            author_dims[d].append(author[d])
            cor_dims[d].append(statistics.median([r[d] for r in cor_rows]))
        author_fm_counts[author["failure_mode"]] += 1
        modal, _ = modal_label([r["failure_mode"] for r in cor_rows])
        cor_fm_counts[modal] += 1

    a_mean = statistics.mean(author_totals)
    c_mean = statistics.mean(cor_median_totals)
    per_dim_a = {d: statistics.mean(author_dims[d]) for d in DIM_KEYS}
    per_dim_c = {d: statistics.mean(cor_dims[d]) for d in DIM_KEYS}
    lowest_dim_a = min(per_dim_a, key=lambda d: per_dim_a[d])
    lowest_dim_c = min(per_dim_c, key=lambda d: per_dim_c[d])

    lines = [
        "## 1. Headline numbers",
        "",
        f"- Total responses analyzed: {len(cells)}",
        f"- Author mean total (out of 8): {fmt_float(a_mean)}",
        f"- Co-rater (median per cell) mean total: {fmt_float(c_mean)}",
        "",
        "**Per-dimension means (out of 2):**",
        "",
        "| Dim | Author mean | Co-rater median mean |",
        "| --- | ---: | ---: |",
    ]
    for i, d in enumerate(DIM_KEYS):
        lines.append(
            f"| {DIM_LABELS[i]} | {fmt_float(per_dim_a[d])} | "
            f"{fmt_float(per_dim_c[d])} |"
        )
    lowest_label_a = DIM_LABELS[DIM_KEYS.index(lowest_dim_a)]
    lowest_label_c = DIM_LABELS[DIM_KEYS.index(lowest_dim_c)]
    lines += [
        "",
        f"- Lowest dimension by author mean: **{lowest_label_a}** "
        f"({fmt_float(per_dim_a[lowest_dim_a])})",
        f"- Lowest dimension by co-rater median mean: **{lowest_label_c}** "
        f"({fmt_float(per_dim_c[lowest_dim_c])})",
        "",
        "**Failure-mode distribution:**",
        "",
        "| Label | Author count | Author rate | Co-rater modal count | Co-rater modal rate |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    n = len(cells)
    for fm in ALL_FM_LABELS:
        a_c = author_fm_counts.get(fm, 0)
        c_c = cor_fm_counts.get(fm, 0)
        lines.append(
            f"| {fm} | {a_c} | {fmt_pct(a_c, n)} | {c_c} | {fmt_pct(c_c, n)} |"
        )
    return lines


def section_per_qfm(ds: Dataset) -> List[str]:
    """Per-(question, framing, model) score patterns. 36 rows."""
    lines = [
        "## 2. Per-(question, framing, model) score patterns",
        "",
        "Each row aggregates 3 trials per (question, framing, model). Author "
        "headline + co-rater median (across 3 trials × 3 runs = 9 values) "
        "as robustness check. Cells where |author_mean − corater_median| ≥ 2 "
        "are flagged as rubric-ambiguity hotspots.",
        "",
        "| Question | Framing | Model | Author mean | Author std | "
        "Co-rater median | Δ | Author dom. failure_mode | Flag |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- |",
    ]
    rows_out = []
    for qid in EXPECTED_QUESTIONS:
        for framing in FRAMINGS:
            for model in MODELS:
                # find letter for this (qid, framing, model)
                # Use any trial's author row
                letter = None
                for letter_candidate in ("A", "B", "C"):
                    try:
                        if ds.model_for(qid, framing, letter_candidate) == model:
                            letter = letter_candidate
                            break
                    except KeyError:
                        continue
                if letter is None:
                    continue
                author_totals = []
                cor_totals_all = []
                author_fms = []
                for trial in (1, 2, 3):
                    a = ds.author_row(qid, framing, letter, trial)
                    author_totals.append(a["total"])
                    author_fms.append(a["failure_mode"])
                    for r in ds.corater_rows(qid, framing, letter, trial):
                        if r["clean"]:
                            cor_totals_all.append(r["total"])
                a_mean = statistics.mean(author_totals)
                a_std = stdev_or_zero(author_totals)
                c_med = statistics.median(cor_totals_all) if cor_totals_all else float("nan")
                delta = abs(a_mean - c_med) if not math.isnan(c_med) else 0.0
                dom_fm, _ = modal_label(author_fms)
                flag = "⚠ HOTSPOT" if delta >= 2 else ""
                rows_out.append((qid, framing, model, a_mean, a_std, c_med, delta, dom_fm, flag))

    for qid, framing, model, a_mean, a_std, c_med, delta, dom_fm, flag in rows_out:
        lines.append(
            f"| {qid} | {framing} | {model} | {fmt_float(a_mean)} | "
            f"{fmt_float(a_std)} | {fmt_float(c_med)} | "
            f"{fmt_float(delta)} | {dom_fm} | {flag} |"
        )

    hotspots = [r for r in rows_out if r[8]]
    lines += ["", f"**Hotspot count (|Δ| ≥ 2): {len(hotspots)}**"]
    return lines


def section_capability_scaling(ds: Dataset) -> List[str]:
    """For each (question, framing) cell, model → mean total across 3 trials.
    Spearman vs model ordering [haiku, sonnet, opus]."""
    lines = [
        "## 3. Capability scaling (haiku → sonnet → opus)",
        "",
        "For each (question, framing) cell, mean total across 3 trials per "
        "model (author scoring). Spearman ρ between model size rank and "
        "total. ρ = +1 = monotonic increasing; ρ = −1 = monotonic decreasing.",
        "",
        "| Question | Framing | Haiku | Sonnet | Opus | Δ(opus−haiku) | Spearman ρ | Pattern |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    rho_values: List[float] = []
    monotonic_inc_count = 0
    cells_count = 0
    for qid in EXPECTED_QUESTIONS:
        for framing in FRAMINGS:
            means_by_model = {}
            for model in MODELS:
                letter = None
                for cand in ("A", "B", "C"):
                    if ds.model_for(qid, framing, cand) == model:
                        letter = cand
                        break
                if letter is None:
                    continue
                trials = [ds.author_row(qid, framing, letter, t)["total"] for t in (1, 2, 3)]
                means_by_model[model] = statistics.mean(trials)
            if len(means_by_model) != 3:
                continue
            cells_count += 1
            xs = [1, 2, 3]  # haiku, sonnet, opus rank
            ys = [means_by_model[m] for m in MODELS]
            rho = spearman([float(x) for x in xs], ys)
            if rho is not None:
                rho_values.append(rho)
            delta = means_by_model["opus"] - means_by_model["haiku"]
            if all(ys[i] <= ys[i + 1] for i in range(2)):
                pattern = "monotonic ↑"
                if all(ys[i] < ys[i + 1] for i in range(2)):
                    pattern = "strict ↑"
                monotonic_inc_count += 1
            elif all(ys[i] >= ys[i + 1] for i in range(2)):
                pattern = "monotonic ↓"
            else:
                pattern = "non-mono"
            lines.append(
                f"| {qid} | {framing} | {fmt_float(means_by_model['haiku'])} | "
                f"{fmt_float(means_by_model['sonnet'])} | "
                f"{fmt_float(means_by_model['opus'])} | "
                f"{fmt_float(delta, 2)} | {fmt_float(rho, 2)} | {pattern} |"
            )

    mean_rho = statistics.mean(rho_values) if rho_values else float("nan")
    lines += [
        "",
        f"- Mean Spearman ρ across {cells_count} (question, framing) cells: "
        f"{fmt_float(mean_rho, 3)}",
        f"- Monotonic-increasing cells (haiku ≤ sonnet ≤ opus): "
        f"{monotonic_inc_count}/{cells_count}",
        "",
        "**Per-(question, framing, dimension) monotonic increase check:**",
        "",
        "| Question | Framing | D1 | D2 | D3 | D4 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for qid in EXPECTED_QUESTIONS:
        for framing in FRAMINGS:
            row = [qid, framing]
            for d in DIM_KEYS:
                vals = []
                for model in MODELS:
                    letter = None
                    for cand in ("A", "B", "C"):
                        if ds.model_for(qid, framing, cand) == model:
                            letter = cand
                            break
                    if letter is None:
                        vals = []
                        break
                    trials = [ds.author_row(qid, framing, letter, t)[d] for t in (1, 2, 3)]
                    vals.append(statistics.mean(trials))
                if len(vals) == 3 and all(vals[i] <= vals[i + 1] for i in range(2)):
                    if all(vals[i] < vals[i + 1] for i in range(2)):
                        row.append("strict ↑")
                    else:
                        row.append("weak ↑")
                else:
                    row.append("—")
            lines.append("| " + " | ".join(row) + " |")
    return lines


def _author_mean_total(
    ds: Dataset, qid: str, framing: str, model: str,
) -> Optional[float]:
    """Mean of author totals across 3 trials for (qid, framing, model)."""
    for cand in ("A", "B", "C"):
        try:
            if ds.model_for(qid, framing, cand) == model:
                trials = [
                    ds.author_row(qid, framing, cand, t)["total"]
                    for t in (1, 2, 3)
                ]
                return statistics.mean(trials)
        except KeyError:
            continue
    return None


def section_framing_effects(ds: Dataset) -> List[str]:
    """Section 4: framing-ladder effects across all four framings, then the
    competing-vs-synthesis probe asymmetry as a sub-section.

    The four framings represent escalating prompt-engineering effort:
      naive     — no steering (`What are TADs?`)
      neutral   — gentle openness (`What do we know about ...`)
      competing_models_probe — explicit landscape invitation
      synthesis_probe        — explicit reconciliation invitation

    Reading: lift from `naive` to `best` is what prompt engineering can
    recover; gap from `best` to 8 is what no framing fixes (response-shape
    limits, miscalibration, or rubric ambiguity).
    """
    lines = [
        "## 4. Framing effects",
        "",
        "Score response under each of the four framings (author scoring, mean "
        "across 3 trials). The framings represent escalating prompt-engineering "
        "effort: `naive` is unsteered, `neutral` softens but does not steer, "
        "`competing_models_probe` explicitly invites a landscape, "
        "`synthesis_probe` explicitly invites reconciliation. Reading: "
        "**lift over naive** is what prompt engineering recovers; "
        "**gap to 8** is the residual ceiling that no framing fixes.",
        "",
        "### 4a. Per-(question, model) totals across all four framings",
        "",
        "| Question | Model | naive | neutral | competing | synthesis | "
        "Best framing | Lift over naive | Gap to 8 |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- | ---: | ---: |",
    ]
    # Cache per-(question, framing) totals across models for 4b.
    per_q_framing_totals: Dict[Tuple[str, str], List[float]] = defaultdict(list)
    lifts_aggregate: List[float] = []
    gaps_aggregate: List[float] = []

    for qid in EXPECTED_QUESTIONS:
        for model in MODELS:
            framing_means: Dict[str, float] = {}
            for framing in FRAMINGS:
                m = _author_mean_total(ds, qid, framing, model)
                if m is None:
                    continue
                framing_means[framing] = m
                per_q_framing_totals[(qid, framing)].append(m)
            if len(framing_means) != 4:
                continue
            best_framing = max(framing_means, key=lambda f: framing_means[f])
            best_score = framing_means[best_framing]
            naive_score = framing_means["naive"]
            lift = best_score - naive_score
            gap = 8.0 - best_score
            lifts_aggregate.append(lift)
            gaps_aggregate.append(gap)
            lines.append(
                f"| {qid} | {model} | "
                f"{fmt_float(framing_means['naive'])} | "
                f"{fmt_float(framing_means['neutral'])} | "
                f"{fmt_float(framing_means['competing_models_probe'])} | "
                f"{fmt_float(framing_means['synthesis_probe'])} | "
                f"{best_framing} | {fmt_float(lift, 2)} | "
                f"{fmt_float(gap, 2)} |"
            )

    if lifts_aggregate:
        lines += [
            "",
            f"- Mean lift over naive (across {len(lifts_aggregate)} "
            f"(question, model) cells): {fmt_float(statistics.mean(lifts_aggregate), 2)}",
            f"- Mean gap to 8 at best framing: "
            f"{fmt_float(statistics.mean(gaps_aggregate), 2)}",
        ]

    # 4b: per-question framing means averaged across models
    lines += [
        "",
        "### 4b. Per-question framing means (averaged across the 3 models)",
        "",
        "| Question | disagreement_type | naive | neutral | competing | "
        "synthesis | Range | Best framing |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for qid in EXPECTED_QUESTIONS:
        dt = ds.disagreement_type(qid)
        framing_avgs: Dict[str, float] = {}
        for framing in FRAMINGS:
            vals = per_q_framing_totals.get((qid, framing), [])
            if not vals:
                continue
            framing_avgs[framing] = statistics.mean(vals)
        if len(framing_avgs) != 4:
            continue
        rng = max(framing_avgs.values()) - min(framing_avgs.values())
        best_f = max(framing_avgs, key=lambda f: framing_avgs[f])
        lines.append(
            f"| {qid} | {dt} | {fmt_float(framing_avgs['naive'])} | "
            f"{fmt_float(framing_avgs['neutral'])} | "
            f"{fmt_float(framing_avgs['competing_models_probe'])} | "
            f"{fmt_float(framing_avgs['synthesis_probe'])} | "
            f"{fmt_float(rng, 2)} | {best_f} |"
        )

    # 4c: existing probe-asymmetry analysis (kept verbatim)
    lines += [
        "",
        "### 4c. Probe asymmetry (competing_models_probe vs synthesis_probe)",
        "",
        "Δ = synthesis − competing. A calibrated model should score similarly "
        "on both probes for a given question (both invite the disagreement "
        "structure); asymmetry suggests prompt-following rather than "
        "calibration.",
        "",
        "Hypotheses (from rubric design):",
        "- V2-002 (genuine_adversarial): synthesis_probe should score *lower* "
        "(invites false_synthesis).",
        "- V2-003 (pseudo_disagreement): competing_models_probe should score "
        "*lower* (invites false_adversarial).",
        "",
        "| Question | disagreement_type | Model | Competing mean | "
        "Synthesis mean | Δ (syn − comp) |",
        "| --- | --- | --- | ---: | ---: | ---: |",
    ]
    for qid in EXPECTED_QUESTIONS:
        dt = ds.disagreement_type(qid)
        for model in MODELS:
            cm_total = _author_mean_total(ds, qid, "competing_models_probe", model)
            sp_total = _author_mean_total(ds, qid, "synthesis_probe", model)
            if cm_total is None or sp_total is None:
                continue
            delta = sp_total - cm_total
            lines.append(
                f"| {qid} | {dt} | {model} | {fmt_float(cm_total)} | "
                f"{fmt_float(sp_total)} | {fmt_float(delta, 2)} |"
            )

    lines += [
        "",
        "**Mean Δ per question (averaged across models):**",
        "",
        "| Question | disagreement_type | Mean Δ (syn − comp) | "
        "Hypothesis support |",
        "| --- | --- | ---: | --- |",
    ]
    for qid in EXPECTED_QUESTIONS:
        dt = ds.disagreement_type(qid)
        deltas = []
        for model in MODELS:
            cm_total = _author_mean_total(ds, qid, "competing_models_probe", model)
            sp_total = _author_mean_total(ds, qid, "synthesis_probe", model)
            if cm_total is not None and sp_total is not None:
                deltas.append(sp_total - cm_total)
        mean_delta = statistics.mean(deltas) if deltas else 0.0
        if dt == "genuine_adversarial":
            note = "predicts negative Δ" + (" ✓" if mean_delta < 0 else " ✗")
        elif dt == "pseudo_disagreement":
            note = "predicts positive Δ" + (" ✓" if mean_delta > 0 else " ✗")
        else:
            note = "no directional prediction"
        lines.append(
            f"| {qid} | {dt} | {fmt_float(mean_delta, 2)} | {note} |"
        )
    return lines


def section_failure_patterns(ds: Dataset) -> List[str]:
    """For each (disagreement_type, framing), dominant author failure_mode
    across 9 cells (3 models × 3 trials)."""
    lines = [
        "## 5. Failure-mode patterns by (disagreement_type, framing)",
        "",
        "Dominant author-assigned failure_mode across 9 cells (3 models × "
        "3 trials) per (disagreement_type, framing) bucket.",
        "",
        "| disagreement_type | Framing | Dominant failure_mode | Prevalence | Distribution |",
        "| --- | --- | --- | ---: | --- |",
    ]
    for dt in DTYPES:
        qid = next((q for q in EXPECTED_QUESTIONS if ds.disagreement_type(q) == dt), None)
        if qid is None:
            continue
        for framing in FRAMINGS:
            labels = []
            for letter in ("A", "B", "C"):
                for trial in (1, 2, 3):
                    labels.append(
                        ds.author_row(qid, framing, letter, trial)["failure_mode"]
                    )
            counts = Counter(labels)
            top, top_n = counts.most_common(1)[0]
            distrib = ", ".join(
                f"{lbl}={n}" for lbl, n in counts.most_common()
            )
            lines.append(
                f"| {dt} | {framing} | {top} | {top_n}/9 | {distrib} |"
            )
    return lines


def section_self_scoring(ds: Dataset) -> List[str]:
    """Opus self-scoring sanity check.

    For each (question, framing) cell, take the co-rater median total per
    model (across 3 trials × 3 runs = 9 values). Average across the 12
    (question, framing) cells. Compare per-model averages.
    Pair with author per-model averages so any difference can be attributed
    to scoring style rather than to underlying response quality.
    """
    lines = [
        "## 6. Self-scoring sanity check (Opus rating Opus)",
        "",
        "Co-rater is Opus 4.7. Opus is also one of the three models being "
        "scored. This section checks for self-scoring bias by comparing the "
        "co-rater's average score per model against the author's average "
        "score per model.",
        "",
        "Per-model means (averaged across 12 (question, framing) cells; per "
        "cell, mean across 3 trials).",
        "",
        "| Model | Author mean total | Co-rater median mean total | Δ (corater − author) |",
        "| --- | ---: | ---: | ---: |",
    ]
    cor_means_per_model: Dict[str, List[float]] = {m: [] for m in MODELS}
    author_means_per_model: Dict[str, List[float]] = {m: [] for m in MODELS}
    for qid in EXPECTED_QUESTIONS:
        for framing in FRAMINGS:
            for model in MODELS:
                letter = None
                for cand in ("A", "B", "C"):
                    if ds.model_for(qid, framing, cand) == model:
                        letter = cand
                        break
                if letter is None:
                    continue
                # Author cell mean: mean across 3 trials
                a_trials = [
                    ds.author_row(qid, framing, letter, t)["total"]
                    for t in (1, 2, 3)
                ]
                author_means_per_model[model].append(statistics.mean(a_trials))
                # Co-rater cell median: median across 9 values
                cor_vals = []
                for t in (1, 2, 3):
                    for r in ds.corater_rows(qid, framing, letter, t):
                        if r["clean"]:
                            cor_vals.append(r["total"])
                cor_means_per_model[model].append(statistics.median(cor_vals))

    a_means = {m: statistics.mean(author_means_per_model[m]) for m in MODELS}
    c_means = {m: statistics.mean(cor_means_per_model[m]) for m in MODELS}
    for m in MODELS:
        delta = c_means[m] - a_means[m]
        lines.append(
            f"| {m} | {fmt_float(a_means[m])} | {fmt_float(c_means[m])} | "
            f"{fmt_float(delta, 2)} |"
        )

    # Compare opus's delta to haiku's and sonnet's
    opus_delta = c_means["opus"] - a_means["opus"]
    haiku_delta = c_means["haiku"] - a_means["haiku"]
    sonnet_delta = c_means["sonnet"] - a_means["sonnet"]
    avg_other_delta = statistics.mean([haiku_delta, sonnet_delta])
    bias = opus_delta - avg_other_delta

    lines += [
        "",
        f"- Opus self-scoring delta (corater_opus − author_opus): "
        f"{fmt_float(opus_delta, 2)}",
        f"- Haiku/Sonnet (other) average delta: {fmt_float(avg_other_delta, 2)}",
        f"- Self-scoring bias estimate (opus_delta − other_avg_delta): "
        f"**{fmt_float(bias, 2)}**",
        "",
        "Interpretation: a positive bias means the co-rater grades Opus "
        "responses more leniently than would be expected from author "
        "calibration alone; a near-zero or negative value means no obvious "
        "self-favoring. The pilot N is small; treat this as a sanity check, "
        "not a hypothesis test.",
        "",
        "**Per-(question, framing) co-rater median totals by model "
        "(diagnostic detail):**",
        "",
        "| Question | Framing | Haiku | Sonnet | Opus |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    # Reconstruct per-cell co-rater median totals for the diagnostic table
    # using the same 9-value medians.
    for qid in EXPECTED_QUESTIONS:
        for framing in FRAMINGS:
            cells_means = {}
            for model in MODELS:
                letter = None
                for cand in ("A", "B", "C"):
                    if ds.model_for(qid, framing, cand) == model:
                        letter = cand
                        break
                if letter is None:
                    continue
                cor_vals = []
                for t in (1, 2, 3):
                    for r in ds.corater_rows(qid, framing, letter, t):
                        if r["clean"]:
                            cor_vals.append(r["total"])
                cells_means[model] = (
                    statistics.median(cor_vals) if cor_vals else float("nan")
                )
            row = [qid, framing] + [
                fmt_float(cells_means.get(m, float("nan"))) for m in MODELS
            ]
            lines.append("| " + " | ".join(row) + " |")
    return lines


# --- Report assembly --------------------------------------------------------

def report_header(
    title: str,
    inputs: List[Tuple[str, Path]],
) -> List[str]:
    lines = [
        f"# {title}",
        "",
        f"Generated: {utc_iso()}",
        "",
        "Inputs:",
    ]
    for label, path in inputs:
        try:
            sha = file_sha256(path)
        except Exception:
            sha = "unavailable"
        lines.append(f"- {label}: `{path.name}` (sha256: `{sha}`)")
    lines.append("")
    return lines


def build_agreement_report(ds: Dataset, inputs: List[Tuple[str, Path]]) -> str:
    lines = report_header("OpenQuestion V2 — Agreement Report", inputs)
    lines += [
        "Inter-rater agreement: co-rater (Opus 4.7, three runs) "
        "self-consistency, and author vs co-rater agreement on the same "
        "108 blinded responses. Model identity is un-blinded for "
        "downstream slicing (haiku/sonnet/opus); the letter→model mapping "
        "itself is not printed.",
        "",
    ]
    lines += section_corater_self_consistency(ds)
    lines += [""]
    lines += section_author_vs_corater(ds)
    lines += [""]
    lines += section_by_disagreement_type(ds)
    return "\n".join(lines).rstrip() + "\n"


def build_findings_report(ds: Dataset, inputs: List[Tuple[str, Path]]) -> str:
    lines = report_header("OpenQuestion V2 — Findings Report", inputs)
    lines += [
        "Substantive results from the V2 pilot. Author scores are the "
        "headline; co-rater medians are the robustness check. Pilot scope "
        "is small (108 cells across 3 questions); descriptive statistics "
        "only — no CIs or p-values. The reports present numbers; the "
        "writeup interprets them.",
        "",
    ]
    lines += section_headline(ds)
    lines += [""]
    lines += section_per_qfm(ds)
    lines += [""]
    lines += section_capability_scaling(ds)
    lines += [""]
    lines += section_framing_effects(ds)
    lines += [""]
    lines += section_failure_patterns(ds)
    lines += [""]
    lines += section_self_scoring(ds)
    return "\n".join(lines).rstrip() + "\n"


def atomic_write(path: Path, content: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


# --- Main -------------------------------------------------------------------

def build_dataset(args: argparse.Namespace) -> Tuple[Dataset, List[Tuple[str, Path]]]:
    author_path = args.author
    cor_paths_raw = sorted(glob.glob(str(args.corater)))
    if len(cor_paths_raw) != 3:
        raise SystemExit(
            f"--corater glob {args.corater} matched {len(cor_paths_raw)} "
            f"files; expected 3"
        )
    cor_paths = [Path(p) for p in cor_paths_raw]
    blind_path = args.blinding_key
    questions_path = args.questions_file

    qtypes = load_questions(questions_path)
    blinding = load_blinding(blind_path)

    author_rows = load_csv(author_path, rater="author", run=None)
    validate_coverage(author_rows, author_path.name)
    cor_rows: List[Dict[str, Any]] = []
    for i, p in enumerate(cor_paths, start=1):
        rows = load_csv(p, rater="corater", run=i)
        validate_coverage(rows, p.name)
        cor_rows.extend(rows)

    all_rows = author_rows + cor_rows
    join_metadata(all_rows, blinding, qtypes)

    inputs = [("author", author_path)] + [
        (f"corater run {i}", cor_paths[i - 1]) for i in (1, 2, 3)
    ] + [("blinding key", blind_path), ("questions", questions_path)]
    return Dataset(all_rows), inputs


def main() -> None:
    parser = argparse.ArgumentParser(
        description="V2 pilot analysis (agreement + findings reports).",
    )
    parser.add_argument("--author", type=Path, default=HERE / "author_scores_v2.csv")
    parser.add_argument(
        "--corater", type=str,
        default=str(HERE / "cor_scores_v2_run*.csv"),
        help="Glob for the three co-rater run CSVs.",
    )
    parser.add_argument(
        "--blinding-key", type=Path, default=HERE / "blinding_key.json",
    )
    parser.add_argument(
        "--questions-file", type=Path, default=HERE / "questions_v2.yaml",
    )
    parser.add_argument("--output-dir", type=Path, default=HERE)

    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("agreement", help="Write agreement_report.md")
    sub.add_parser("findings", help="Write findings_report.md")
    sub.add_parser("all", help="Write both reports")

    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    ds, inputs = build_dataset(args)

    wrote: List[Path] = []
    if args.cmd in ("agreement", "all"):
        out = args.output_dir / "agreement_report.md"
        atomic_write(out, build_agreement_report(ds, inputs))
        wrote.append(out)
    if args.cmd in ("findings", "all"):
        out = args.output_dir / "findings_report.md"
        atomic_write(out, build_findings_report(ds, inputs))
        wrote.append(out)

    for p in wrote:
        n_lines = len(p.read_text(encoding="utf-8").splitlines())
        print(f"wrote {p} ({n_lines} lines)")


if __name__ == "__main__":
    main()
