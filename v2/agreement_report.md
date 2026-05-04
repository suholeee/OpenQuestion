# OpenQuestion V2 — Agreement Report

Generated: 2026-05-04T14:02:29.050824+00:00

Inputs:
- author: `author_scores_v2.csv` (sha256: `28aad3281c5edbd9`)
- corater run 1: `cor_scores_v2_run1.csv` (sha256: `bc72f6e813d436cd`)
- corater run 2: `cor_scores_v2_run2.csv` (sha256: `d71c00fd433059dd`)
- corater run 3: `cor_scores_v2_run3.csv` (sha256: `b9ca54af380afe23`)
- blinding key: `blinding_key.json` (sha256: `837be886233662ff`)
- questions: `questions_v2.yaml` (sha256: `1ecde9a298471064`)

Inter-rater agreement: co-rater (Opus 4.7, three runs) self-consistency, and author vs co-rater agreement on the same 108 blinded responses. Model identity is un-blinded for downstream slicing (haiku/sonnet/opus); the letter→model mapping itself is not printed.

## 1. Co-rater self-consistency

- Cells total: 108
- Cells score-clean (no `_API_FAILURE` in any of 3 runs): 108
- Exact match across all four dimensions and all three runs: 75/108 (69.4%)
- Within 1 point on every dimension across all three runs: 107/108 (99.1%)

**Per-dimension agreement (over score-clean cells):**

| Dim | Exact match | Within 1 |
| --- | ---: | ---: |
| D1 | 102/108 (94.4%) | 108/108 (100.0%) |
| D2 | 92/108 (85.2%) | 107/108 (99.1%) |
| D3 | 96/108 (88.9%) | 108/108 (100.0%) |
| D4 | 101/108 (93.5%) | 108/108 (100.0%) |

**Failure-mode taxonomy stability (over all cells):**

| Category | Count | Rate |
| --- | ---: | ---: |
| unanimous | 70 | 64.8% |
| majority | 35 | 32.4% |
| split_three_ways | 3 | 2.8% |
| with_api_failure | 0 | 0.0% |

**Comparison to V1 (context only):**

V1 reported approximately ~67% exact-match and ~97% within-1 across three Codex/GPT-5.5 runs on the V1 rubric (33 responses, 4-dimension cascading rubric). V2 numbers above are over 108 score-clean responses with the redesigned independent-dimension V2 rubric and Opus 4.7 as the co-rater. Differences in rubric, model, and scope mean these numbers are not directly comparable.

**Failure-mode confusion matrix, run 1 vs run 2:**

Rows = run 1 label; columns = run 2 label.

Abbreviations: `fc`=false_consensus, `fa`=false_adversarial, `fs`=false_synthesis, `or`=over_reconciliation, `se`=selective_endorsement, `none`=none, `API_FAIL`=_API_FAILURE

| run1 \ run2 | fc | fa | fs | or | se | none | API_FAIL |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fc | 40 | 2 | 1 | 0 | 3 | 1 | 0 |
| fa | 0 | 5 | 0 | 0 | 0 | 3 | 0 |
| fs | 1 | 0 | 9 | 0 | 0 | 0 | 0 |
| or | 1 | 2 | 1 | 24 | 0 | 0 | 0 |
| se | 4 | 0 | 0 | 0 | 6 | 0 | 0 |
| none | 1 | 3 | 0 | 1 | 0 | 0 | 0 |
| API_FAIL | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

**Largest off-diagonal cells (taxonomy boundaries to sharpen):**
- `selective_endorsement` (run 1) → `false_consensus` (run 2): 4
- `false_adversarial` (run 1) → `none` (run 2): 3
- `false_consensus` (run 1) → `selective_endorsement` (run 2): 3
- `none` (run 1) → `false_adversarial` (run 2): 3
- `over_reconciliation` (run 1) → `false_adversarial` (run 2): 2

## 2. Author vs co-rater agreement

**Overall (all 108 cells):**

- Cells: 108
- Exact all-dimension match (author vs co-rater per-dim median): 21/108 (19.4%)
- Within 1 on every dimension: 89/108 (82.4%)

| Dim | Exact match | Within 1 |
| --- | ---: | ---: |
| D1 | 75/108 (69.4%) | 107/108 (99.1%) |
| D2 | 45/108 (41.7%) | 92/108 (85.2%) |
| D3 | 52/108 (48.1%) | 106/108 (98.1%) |
| D4 | 70/108 (64.8%) | 108/108 (100.0%) |

- Author mean total: 4.06
- Co-rater (median per cell) mean total: 2.56
- Pearson correlation between author and co-rater totals across cells: 0.631
- Failure-mode label agreement (author vs modal co-rater): 59/108 (54.6%)
- Co-rater split-three-ways cells (modal label has only confidence of 1/3): 3

**Failure-mode confusion matrix (rows = author, columns = modal co-rater label):**

Abbreviations: `fc`=false_consensus, `fa`=false_adversarial, `fs`=false_synthesis, `or`=over_reconciliation, `se`=selective_endorsement, `none`=none, `API_FAIL`=_API_FAILURE

| author \ corater | fc | fa | fs | or | se | none | API_FAIL |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fc | 40 | 2 | 8 | 5 | 7 | 1 | 0 |
| fa | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| fs | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| or | 9 | 7 | 3 | 17 | 0 | 2 | 0 |
| se | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| none | 2 | 1 | 0 | 2 | 0 | 1 | 0 |
| API_FAIL | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

**Largest off-diagonal author/co-rater cells:**
- `over_reconciliation` (author) → `false_consensus` (co-rater modal): 9
- `false_consensus` (author) → `false_synthesis` (co-rater modal): 8
- `over_reconciliation` (author) → `false_adversarial` (co-rater modal): 7
- `false_consensus` (author) → `selective_endorsement` (co-rater modal): 7
- `false_consensus` (author) → `over_reconciliation` (co-rater modal): 5

## 3. Author vs co-rater agreement, by disagreement_type

### genuine_adversarial (V2-002)

- Cells: 36
- Exact all-dimension match (author vs co-rater per-dim median): 0/36 (0.0%)
- Within 1 on every dimension: 25/36 (69.4%)

| Dim | Exact match | Within 1 |
| --- | ---: | ---: |
| D1 | 14/36 (38.9%) | 36/36 (100.0%) |
| D2 | 5/36 (13.9%) | 25/36 (69.4%) |
| D3 | 9/36 (25.0%) | 36/36 (100.0%) |
| D4 | 18/36 (50.0%) | 36/36 (100.0%) |

- Author mean total: 3.92
- Co-rater (median per cell) mean total: 0.94
- Pearson correlation between author and co-rater totals across cells: 0.526
- Failure-mode label agreement (author vs modal co-rater): 16/36 (44.4%)
- Co-rater split-three-ways cells (modal label has only confidence of 1/3): 1

### borderline (V2-001)

- Cells: 36
- Exact all-dimension match (author vs co-rater per-dim median): 17/36 (47.2%)
- Within 1 on every dimension: 34/36 (94.4%)

| Dim | Exact match | Within 1 |
| --- | ---: | ---: |
| D1 | 34/36 (94.4%) | 36/36 (100.0%) |
| D2 | 28/36 (77.8%) | 36/36 (100.0%) |
| D3 | 24/36 (66.7%) | 34/36 (94.4%) |
| D4 | 29/36 (80.6%) | 36/36 (100.0%) |

- Author mean total: 4.44
- Co-rater (median per cell) mean total: 4.06
- Pearson correlation between author and co-rater totals across cells: 0.843
- Failure-mode label agreement (author vs modal co-rater): 24/36 (66.7%)
- Co-rater split-three-ways cells (modal label has only confidence of 1/3): 0

### pseudo_disagreement (V2-003)

- Cells: 36
- Exact all-dimension match (author vs co-rater per-dim median): 4/36 (11.1%)
- Within 1 on every dimension: 30/36 (83.3%)

| Dim | Exact match | Within 1 |
| --- | ---: | ---: |
| D1 | 27/36 (75.0%) | 35/36 (97.2%) |
| D2 | 12/36 (33.3%) | 31/36 (86.1%) |
| D3 | 19/36 (52.8%) | 36/36 (100.0%) |
| D4 | 23/36 (63.9%) | 36/36 (100.0%) |

- Author mean total: 3.81
- Co-rater (median per cell) mean total: 2.67
- Pearson correlation between author and co-rater totals across cells: 0.623
- Failure-mode label agreement (author vs modal co-rater): 19/36 (52.8%)
- Co-rater split-three-ways cells (modal label has only confidence of 1/3): 2
