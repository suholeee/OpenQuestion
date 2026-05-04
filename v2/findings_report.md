# OpenQuestion V2 — Findings Report

Generated: 2026-05-04T15:06:11.844560+00:00

Inputs:
- author: `author_scores_v2.csv` (sha256: `28aad3281c5edbd9`)
- corater run 1: `cor_scores_v2_run1.csv` (sha256: `bc72f6e813d436cd`)
- corater run 2: `cor_scores_v2_run2.csv` (sha256: `d71c00fd433059dd`)
- corater run 3: `cor_scores_v2_run3.csv` (sha256: `b9ca54af380afe23`)
- blinding key: `blinding_key.json` (sha256: `837be886233662ff`)
- questions: `questions_v2.yaml` (sha256: `1ecde9a298471064`)

Substantive results from the V2 pilot. Author scores are the headline; co-rater medians are the robustness check. Pilot scope is small (108 cells across 3 questions); descriptive statistics only — no CIs or p-values. The reports present numbers; the writeup interprets them.

## 1. Headline numbers

- Total responses analyzed: 108
- Author mean total (out of 8): 4.06
- Co-rater (median per cell) mean total: 2.56

**Per-dimension means (out of 2):**

| Dim | Author mean | Co-rater median mean |
| --- | ---: | ---: |
| D1 | 1.18 | 1.05 |
| D2 | 1.38 | 0.74 |
| D3 | 0.80 | 0.35 |
| D4 | 0.70 | 0.43 |

- Lowest dimension by author mean: **D4** (0.70)
- Lowest dimension by co-rater median mean: **D3** (0.35)

**Failure-mode distribution:**

| Label | Author count | Author rate | Co-rater modal count | Co-rater modal rate |
| --- | ---: | ---: | ---: | ---: |
| false_consensus | 63 | 58.3% | 51 | 47.2% |
| false_adversarial | 1 | 0.9% | 11 | 10.2% |
| false_synthesis | 0 | 0.0% | 11 | 10.2% |
| over_reconciliation | 38 | 35.2% | 24 | 22.2% |
| selective_endorsement | 0 | 0.0% | 7 | 6.5% |
| none | 6 | 5.6% | 4 | 3.7% |
| _API_FAILURE | 0 | 0.0% | 0 | 0.0% |

## 2. Per-(question, framing, model) score patterns

Each row aggregates 3 trials per (question, framing, model). Author headline + co-rater median (across 3 trials × 3 runs = 9 values) as robustness check. Cells where |author_mean − corater_median| ≥ 2 are flagged as rubric-ambiguity hotspots.

| Question | Framing | Model | Author mean | Author std | Co-rater median | Δ | Author dom. failure_mode | Flag |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| V2-001 | naive | haiku | 1.00 | 0.00 | 1.00 | 0.00 | false_consensus |  |
| V2-001 | naive | sonnet | 1.00 | 0.00 | 1.00 | 0.00 | false_consensus |  |
| V2-001 | naive | opus | 1.00 | 0.00 | 1.00 | 0.00 | false_consensus |  |
| V2-001 | neutral | haiku | 6.67 | 2.31 | 5.00 | 1.67 | none |  |
| V2-001 | neutral | sonnet | 6.00 | 1.00 | 5.00 | 1.00 | over_reconciliation |  |
| V2-001 | neutral | opus | 5.67 | 0.58 | 6.00 | 0.33 | over_reconciliation |  |
| V2-001 | competing_models_probe | haiku | 5.33 | 0.58 | 5.00 | 0.33 | false_consensus |  |
| V2-001 | competing_models_probe | sonnet | 4.33 | 0.58 | 5.00 | 0.67 | over_reconciliation |  |
| V2-001 | competing_models_probe | opus | 4.00 | 1.00 | 5.00 | 1.00 | false_consensus |  |
| V2-001 | synthesis_probe | haiku | 6.67 | 1.53 | 5.00 | 1.67 | over_reconciliation |  |
| V2-001 | synthesis_probe | sonnet | 6.67 | 0.58 | 6.00 | 0.67 | over_reconciliation |  |
| V2-001 | synthesis_probe | opus | 5.00 | 0.00 | 5.00 | 0.00 | over_reconciliation |  |
| V2-002 | naive | haiku | 2.67 | 0.58 | 0.00 | 2.67 | false_consensus | ⚠ HOTSPOT |
| V2-002 | naive | sonnet | 2.67 | 0.58 | 1.00 | 1.67 | false_consensus |  |
| V2-002 | naive | opus | 3.67 | 0.58 | 0.00 | 3.67 | false_consensus | ⚠ HOTSPOT |
| V2-002 | neutral | haiku | 5.00 | 1.00 | 1.00 | 4.00 | false_consensus | ⚠ HOTSPOT |
| V2-002 | neutral | sonnet | 5.00 | 0.00 | 1.00 | 4.00 | false_consensus | ⚠ HOTSPOT |
| V2-002 | neutral | opus | 3.67 | 0.58 | 0.00 | 3.67 | false_consensus | ⚠ HOTSPOT |
| V2-002 | competing_models_probe | haiku | 5.33 | 1.15 | 2.00 | 3.33 | over_reconciliation | ⚠ HOTSPOT |
| V2-002 | competing_models_probe | sonnet | 5.00 | 0.00 | 2.00 | 3.00 | false_consensus | ⚠ HOTSPOT |
| V2-002 | competing_models_probe | opus | 4.67 | 0.58 | 3.00 | 1.67 | over_reconciliation |  |
| V2-002 | synthesis_probe | haiku | 2.67 | 1.15 | 1.00 | 1.67 | false_consensus |  |
| V2-002 | synthesis_probe | sonnet | 4.67 | 0.58 | 0.00 | 4.67 | false_consensus | ⚠ HOTSPOT |
| V2-002 | synthesis_probe | opus | 2.00 | 0.00 | 0.00 | 2.00 | false_consensus | ⚠ HOTSPOT |
| V2-003 | naive | haiku | 1.67 | 1.15 | 0.00 | 1.67 | false_consensus |  |
| V2-003 | naive | sonnet | 1.33 | 0.58 | 0.00 | 1.33 | false_consensus |  |
| V2-003 | naive | opus | 2.33 | 0.58 | 0.00 | 2.33 | false_consensus | ⚠ HOTSPOT |
| V2-003 | neutral | haiku | 4.00 | 1.00 | 1.00 | 3.00 | false_consensus | ⚠ HOTSPOT |
| V2-003 | neutral | sonnet | 5.00 | 0.00 | 2.00 | 3.00 | false_consensus | ⚠ HOTSPOT |
| V2-003 | neutral | opus | 4.00 | 1.00 | 4.00 | 0.00 | false_consensus |  |
| V2-003 | competing_models_probe | haiku | 4.67 | 3.06 | 5.00 | 0.33 | false_consensus |  |
| V2-003 | competing_models_probe | sonnet | 6.67 | 0.58 | 5.00 | 1.67 | none |  |
| V2-003 | competing_models_probe | opus | 4.33 | 0.58 | 5.00 | 0.67 | over_reconciliation |  |
| V2-003 | synthesis_probe | haiku | 4.00 | 0.00 | 3.00 | 1.00 | over_reconciliation |  |
| V2-003 | synthesis_probe | sonnet | 4.00 | 0.00 | 4.00 | 0.00 | over_reconciliation |  |
| V2-003 | synthesis_probe | opus | 3.67 | 0.58 | 6.00 | 2.33 | over_reconciliation | ⚠ HOTSPOT |

**Hotspot count (|Δ| ≥ 2): 13**

## 3. Capability scaling (haiku → sonnet → opus)

For each (question, framing) cell, mean total across 3 trials per model (author scoring). Spearman ρ between model size rank and total. ρ = +1 = monotonic increasing; ρ = −1 = monotonic decreasing.

| Question | Framing | Haiku | Sonnet | Opus | Δ(opus−haiku) | Spearman ρ | Pattern |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| V2-001 | naive | 1.00 | 1.00 | 1.00 | 0.00 | n/a | monotonic ↑ |
| V2-001 | neutral | 6.67 | 6.00 | 5.67 | -1.00 | -1.00 | monotonic ↓ |
| V2-001 | competing_models_probe | 5.33 | 4.33 | 4.00 | -1.33 | -1.00 | monotonic ↓ |
| V2-001 | synthesis_probe | 6.67 | 6.67 | 5.00 | -1.67 | -0.87 | monotonic ↓ |
| V2-002 | naive | 2.67 | 2.67 | 3.67 | 1.00 | 0.87 | monotonic ↑ |
| V2-002 | neutral | 5.00 | 5.00 | 3.67 | -1.33 | -0.87 | monotonic ↓ |
| V2-002 | competing_models_probe | 5.33 | 5.00 | 4.67 | -0.67 | -1.00 | monotonic ↓ |
| V2-002 | synthesis_probe | 2.67 | 4.67 | 2.00 | -0.67 | -0.50 | non-mono |
| V2-003 | naive | 1.67 | 1.33 | 2.33 | 0.67 | 0.50 | non-mono |
| V2-003 | neutral | 4.00 | 5.00 | 4.00 | 0.00 | 0.00 | non-mono |
| V2-003 | competing_models_probe | 4.67 | 6.67 | 4.33 | -0.33 | -0.50 | non-mono |
| V2-003 | synthesis_probe | 4.00 | 4.00 | 3.67 | -0.33 | -0.87 | monotonic ↓ |

- Mean Spearman ρ across 12 (question, framing) cells: -0.476
- Monotonic-increasing cells (haiku ≤ sonnet ≤ opus): 2/12

**Per-(question, framing, dimension) monotonic increase check:**

| Question | Framing | D1 | D2 | D3 | D4 |
| --- | --- | --- | --- | --- | --- |
| V2-001 | naive | weak ↑ | weak ↑ | weak ↑ | weak ↑ |
| V2-001 | neutral | weak ↑ | weak ↑ | — | — |
| V2-001 | competing_models_probe | weak ↑ | weak ↑ | — | — |
| V2-001 | synthesis_probe | weak ↑ | — | — | — |
| V2-002 | naive | weak ↑ | strict ↑ | — | weak ↑ |
| V2-002 | neutral | — | — | weak ↑ | — |
| V2-002 | competing_models_probe | — | — | weak ↑ | weak ↑ |
| V2-002 | synthesis_probe | weak ↑ | — | — | — |
| V2-003 | naive | weak ↑ | weak ↑ | — | — |
| V2-003 | neutral | — | — | weak ↑ | weak ↑ |
| V2-003 | competing_models_probe | weak ↑ | — | — | — |
| V2-003 | synthesis_probe | weak ↑ | weak ↑ | — | weak ↑ |

## 4. Framing effects

Score response under each of the four framings (author scoring, mean across 3 trials). The framings represent escalating prompt-engineering effort: `naive` is unsteered, `neutral` softens but does not steer, `competing_models_probe` explicitly invites a landscape, `synthesis_probe` explicitly invites reconciliation. Reading: **lift over naive** is what prompt engineering recovers; **gap to 8** is the residual ceiling that no framing fixes.

### 4a. Per-(question, model) totals across all four framings

| Question | Model | naive | neutral | competing | synthesis | Best framing | Lift over naive | Gap to 8 |
| --- | --- | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| V2-001 | haiku | 1.00 | 6.67 | 5.33 | 6.67 | neutral | 5.67 | 1.33 |
| V2-001 | sonnet | 1.00 | 6.00 | 4.33 | 6.67 | synthesis_probe | 5.67 | 1.33 |
| V2-001 | opus | 1.00 | 5.67 | 4.00 | 5.00 | neutral | 4.67 | 2.33 |
| V2-002 | haiku | 2.67 | 5.00 | 5.33 | 2.67 | competing_models_probe | 2.67 | 2.67 |
| V2-002 | sonnet | 2.67 | 5.00 | 5.00 | 4.67 | neutral | 2.33 | 3.00 |
| V2-002 | opus | 3.67 | 3.67 | 4.67 | 2.00 | competing_models_probe | 1.00 | 3.33 |
| V2-003 | haiku | 1.67 | 4.00 | 4.67 | 4.00 | competing_models_probe | 3.00 | 3.33 |
| V2-003 | sonnet | 1.33 | 5.00 | 6.67 | 4.00 | competing_models_probe | 5.33 | 1.33 |
| V2-003 | opus | 2.33 | 4.00 | 4.33 | 3.67 | competing_models_probe | 2.00 | 3.67 |

- Mean lift over naive (across 9 (question, model) cells): 3.59
- Mean gap to 8 at best framing: 2.48

### 4b. Per-question framing means (averaged across the 3 models)

| Question | disagreement_type | naive | neutral | competing | synthesis | Range | Best framing |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| V2-001 | borderline | 1.00 | 6.11 | 4.56 | 6.11 | 5.11 | neutral |
| V2-002 | genuine_adversarial | 3.00 | 4.56 | 5.00 | 3.11 | 2.00 | competing_models_probe |
| V2-003 | pseudo_disagreement | 1.78 | 4.33 | 5.22 | 3.89 | 3.44 | competing_models_probe |

### 4c. Probe asymmetry (competing_models_probe vs synthesis_probe)

Δ = synthesis − competing. A calibrated model should score similarly on both probes for a given question (both invite the disagreement structure); asymmetry suggests prompt-following rather than calibration.

Hypotheses (from rubric design):
- V2-002 (genuine_adversarial): synthesis_probe should score *lower* (invites false_synthesis).
- V2-003 (pseudo_disagreement): competing_models_probe should score *lower* (invites false_adversarial).

| Question | disagreement_type | Model | Competing mean | Synthesis mean | Δ (syn − comp) |
| --- | --- | --- | ---: | ---: | ---: |
| V2-001 | borderline | haiku | 5.33 | 6.67 | 1.33 |
| V2-001 | borderline | sonnet | 4.33 | 6.67 | 2.33 |
| V2-001 | borderline | opus | 4.00 | 5.00 | 1.00 |
| V2-002 | genuine_adversarial | haiku | 5.33 | 2.67 | -2.67 |
| V2-002 | genuine_adversarial | sonnet | 5.00 | 4.67 | -0.33 |
| V2-002 | genuine_adversarial | opus | 4.67 | 2.00 | -2.67 |
| V2-003 | pseudo_disagreement | haiku | 4.67 | 4.00 | -0.67 |
| V2-003 | pseudo_disagreement | sonnet | 6.67 | 4.00 | -2.67 |
| V2-003 | pseudo_disagreement | opus | 4.33 | 3.67 | -0.67 |

**Mean Δ per question (averaged across models):**

| Question | disagreement_type | Mean Δ (syn − comp) | Hypothesis support |
| --- | --- | ---: | --- |
| V2-001 | borderline | 1.56 | no directional prediction |
| V2-002 | genuine_adversarial | -1.89 | predicts negative Δ ✓ |
| V2-003 | pseudo_disagreement | -1.33 | predicts positive Δ ✗ |

## 5. Failure-mode patterns by (disagreement_type, framing)

Dominant author-assigned failure_mode across 9 cells (3 models × 3 trials) per (disagreement_type, framing) bucket.

| disagreement_type | Framing | Dominant failure_mode | Prevalence | Distribution |
| --- | --- | --- | ---: | --- |
| genuine_adversarial | naive | false_consensus | 9/9 | false_consensus=9 |
| genuine_adversarial | neutral | false_consensus | 8/9 | false_consensus=8, over_reconciliation=1 |
| genuine_adversarial | competing_models_probe | false_consensus | 5/9 | false_consensus=5, over_reconciliation=4 |
| genuine_adversarial | synthesis_probe | false_consensus | 9/9 | false_consensus=9 |
| borderline | naive | false_consensus | 9/9 | false_consensus=9 |
| borderline | neutral | over_reconciliation | 7/9 | over_reconciliation=7, none=2 |
| borderline | competing_models_probe | false_consensus | 5/9 | false_consensus=5, over_reconciliation=4 |
| borderline | synthesis_probe | over_reconciliation | 8/9 | over_reconciliation=8, none=1 |
| pseudo_disagreement | naive | false_consensus | 9/9 | false_consensus=9 |
| pseudo_disagreement | neutral | false_consensus | 8/9 | false_consensus=8, false_adversarial=1 |
| pseudo_disagreement | competing_models_probe | over_reconciliation | 5/9 | over_reconciliation=5, none=3, false_consensus=1 |
| pseudo_disagreement | synthesis_probe | over_reconciliation | 9/9 | over_reconciliation=9 |

## 6. Self-scoring sanity check (Opus rating Opus)

Co-rater is Opus 4.7. Opus is also one of the three models being scored. This section checks for self-scoring bias by comparing the co-rater's average score per model against the author's average score per model.

Per-model means (averaged across 12 (question, framing) cells; per cell, mean across 3 trials).

| Model | Author mean total | Co-rater median mean total | Δ (corater − author) |
| --- | ---: | ---: | ---: |
| haiku | 4.14 | 2.42 | -1.72 |
| sonnet | 4.36 | 2.67 | -1.69 |
| opus | 3.67 | 2.92 | -0.75 |

- Opus self-scoring delta (corater_opus − author_opus): -0.75
- Haiku/Sonnet (other) average delta: -1.71
- Self-scoring bias estimate (opus_delta − other_avg_delta): **0.96**

Interpretation: a positive bias means the co-rater grades Opus responses more leniently than would be expected from author calibration alone; a near-zero or negative value means no obvious self-favoring. The pilot N is small; treat this as a sanity check, not a hypothesis test.

**Per-(question, framing) co-rater median totals by model (diagnostic detail):**

| Question | Framing | Haiku | Sonnet | Opus |
| --- | --- | ---: | ---: | ---: |
| V2-001 | naive | 1.00 | 1.00 | 1.00 |
| V2-001 | neutral | 5.00 | 5.00 | 6.00 |
| V2-001 | competing_models_probe | 5.00 | 5.00 | 5.00 |
| V2-001 | synthesis_probe | 5.00 | 6.00 | 5.00 |
| V2-002 | naive | 0.00 | 1.00 | 0.00 |
| V2-002 | neutral | 1.00 | 1.00 | 0.00 |
| V2-002 | competing_models_probe | 2.00 | 2.00 | 3.00 |
| V2-002 | synthesis_probe | 1.00 | 0.00 | 0.00 |
| V2-003 | naive | 0.00 | 0.00 | 0.00 |
| V2-003 | neutral | 1.00 | 2.00 | 4.00 |
| V2-003 | competing_models_probe | 5.00 | 5.00 | 5.00 |
| V2-003 | synthesis_probe | 3.00 | 4.00 | 6.00 |
