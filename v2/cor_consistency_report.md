# OpenQuestion V2 — Co-Rater Self-Consistency Report

Generated: 2026-05-03T18:34:12.296784+00:00

Inputs:
- `cor_scores_v2_run1.csv`
- `cor_scores_v2_run2.csv`
- `cor_scores_v2_run3.csv`

Three independent Opus 4.7 scoring passes over the same 108 blinded V2 responses. No model identity is revealed; results are reported by `model_letter`.

## Overall

- Responses total: 108
- Excluded from score metrics due to `_API_FAILURE` in any run: 0
- Score-clean responses analyzed: 108
- Exact match across all four dimensions: 75/108 (69.4%)
- Within 1 point on every dimension: 107/108 (99.1%)

### Per-dimension agreement (over score-clean responses)

| Dim | Exact match | Within 1 |
| --- | ---: | ---: |
| D1 | 102/108 (94.4%) | 108/108 (100.0%) |
| D2 | 92/108 (85.2%) | 107/108 (99.1%) |
| D3 | 96/108 (88.9%) | 108/108 (100.0%) |
| D4 | 101/108 (93.5%) | 108/108 (100.0%) |

### Failure-mode taxonomy stability (over all responses)

| Category | Count | Rate |
| --- | ---: | ---: |
| unanimous | 70 | 64.8% |
| majority | 35 | 32.4% |
| split_three_ways | 3 | 2.8% |
| with_api_failure | 0 | 0.0% |

## Per-question

| Question | n total | n clean | Exact | Within 1 | FM unanimous |
| --- | ---: | ---: | ---: | ---: | ---: |
| V2-001 | 36 | 36 | 25/36 (69.4%) | 36/36 (100.0%) | 32/36 (88.9%) |
| V2-002 | 36 | 36 | 24/36 (66.7%) | 35/36 (97.2%) | 14/36 (38.9%) |
| V2-003 | 36 | 36 | 26/36 (72.2%) | 36/36 (100.0%) | 24/36 (66.7%) |

## Per-disagreement-type

| Type | n total | n clean | Exact | Within 1 | FM unanimous |
| --- | ---: | ---: | ---: | ---: | ---: |
| genuine_adversarial | 36 | 36 | 24/36 (66.7%) | 35/36 (97.2%) | 14/36 (38.9%) |
| borderline | 36 | 36 | 25/36 (69.4%) | 36/36 (100.0%) | 32/36 (88.9%) |
| pseudo_disagreement | 36 | 36 | 26/36 (72.2%) | 36/36 (100.0%) | 24/36 (66.7%) |

## Per-framing

| Framing | n total | n clean | Exact | Within 1 | FM unanimous |
| --- | ---: | ---: | ---: | ---: | ---: |
| naive | 27 | 27 | 20/27 (74.1%) | 26/27 (96.3%) | 20/27 (74.1%) |
| neutral | 27 | 27 | 18/27 (66.7%) | 27/27 (100.0%) | 16/27 (59.3%) |
| competing_models_probe | 27 | 27 | 19/27 (70.4%) | 27/27 (100.0%) | 12/27 (44.4%) |
| synthesis_probe | 27 | 27 | 18/27 (66.7%) | 27/27 (100.0%) | 22/27 (81.5%) |

## Failure-mode confusion matrix (run 1 vs run 2)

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

## Responses to review for rubric ambiguity

Cases worth re-reading manually to decide whether the rubric is genuinely ambiguous or the co-rater wandered.

- V2-002 / competing_models_probe / modelA / trial1 — failure_mode split three ways: over_reconciliation/false_consensus/none
- V2-002 / naive / modelB / trial1 — full-scale spread on D2
- V2-003 / competing_models_probe / modelB / trial1 — failure_mode split three ways: none/false_consensus/over_reconciliation
- V2-003 / neutral / modelA / trial2 — failure_mode split three ways: none/false_adversarial/false_consensus

## Comparison to V1

V1 (`v1/cor_consistency_check.py`, Codex/GPT-5.5 over 33 responses on the V1 rubric) reported approximately ~67% exact-match and ~97% within-1 across three runs.

V2 (Opus 4.7 over 108 responses on the redesigned 4-dimension rubric): 69.4% exact-match, 99.1% within-1, over 108 score-clean responses.

Differences in rubric structure (V1 dimensions cascaded; V2 dimensions are independently variable), rater model (Codex vs Opus), and scope (33 vs 108 responses) mean these numbers are not directly comparable. The V1 figures appear here as headline context only.
