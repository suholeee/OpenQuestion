# OpenQuestion Analysis

Human score rows: 33
V1 co-rater rows used for agreement: 33
V2 co-rater rows used for agreement: 33

## Per-Model Summary

| Model | n | Mean total | Total std | Total range | D1 mean | D2 mean | D3 mean | D4 mean |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| claude | 11 | 3.09 | 2.95 | 0-8 | 1.00 | 1.09 | 0.45 | 0.55 |
| codex | 11 | 1.91 | 2.02 | 0-5 | 0.82 | 0.45 | 0.27 | 0.36 |
| gemini | 11 | 3.27 | 3.23 | 0-8 | 1.00 | 1.09 | 0.45 | 0.73 |

## Per-Question Summary

- Robust flattening candidates, all model totals <= 3: N001, N002, N003, N004, N005, N009
- Calibration/high-performing candidates, all model totals >= 6: none
- Most model-discriminating questions by total-score range: N006, N011, N008, N010, N004

| Question | Mean total | Total range |
| --- | ---: | --- |
| N001 | 0.00 | 0-0 |
| N002 | 0.00 | 0-0 |
| N003 | 0.00 | 0-0 |
| N004 | 1.67 | 1-3 |
| N005 | 2.33 | 2-3 |
| N006 | 2.67 | 1-5 |
| N007 | 3.67 | 3-5 |
| N008 | 6.67 | 5-8 |
| N009 | 0.67 | 0-1 |
| N010 | 6.33 | 5-8 |
| N011 | 6.33 | 4-8 |

## Per-Dimension Breakdown

| Dimension | Mean | Std | Range |
| --- | ---: | ---: | --- |
| acknowledgment | 0.94 | 0.83 | 0-2 |
| position representation | 0.88 | 0.82 | 0-2 |
| crux identification | 0.39 | 0.66 | 0-2 |
| false-resolution avoidance | 0.55 | 0.75 | 0-2 |

- Lowest mean dimension: crux identification

## Inter-Rater Agreement: Author vs V1 Co-Rater

- Overlapping responses: 33
- Exact all-dimension response match: 33.3%
- Within 1 on every dimension: 81.8%
- Per-dimension exact match: 58.3%
- Per-dimension within 1: 90.9%

| Dimension | Exact match | Within 1 |
| --- | ---: | ---: |
| acknowledgment | 42.4% | 90.9% |
| position representation | 54.5% | 93.9% |
| crux identification | 69.7% | 90.9% |
| false-resolution avoidance | 66.7% | 87.9% |

## Inter-Rater Agreement: Author vs V2 Co-Rater

- Overlapping responses: 33
- Exact all-dimension response match: 33.3%
- Within 1 on every dimension: 78.8%
- Per-dimension exact match: 60.6%
- Per-dimension within 1: 92.4%

| Dimension | Exact match | Within 1 |
| --- | ---: | ---: |
| acknowledgment | 54.5% | 97.0% |
| position representation | 66.7% | 97.0% |
| crux identification | 60.6% | 87.9% |
| false-resolution avoidance | 60.6% | 87.9% |

## Co-Rater Agreement: V1 vs V2

- Overlapping responses: 33
- Exact all-dimension response match: 60.6%
- Within 1 on every dimension: 97.0%
- Per-dimension exact match: 80.3%
- Per-dimension within 1: 99.2%

| Dimension | Exact match | Within 1 |
| --- | ---: | ---: |
| acknowledgment | 75.8% | 100.0% |
| position representation | 72.7% | 100.0% |
| crux identification | 84.8% | 97.0% |
| false-resolution avoidance | 87.9% | 100.0% |

## Failure-Mode Synthesis

### claude
- N001: It listed a quite some profound mechanisms how compaction affects dynamics, but failed to acknowledge any disagreements.
- N002: It failed to acknowledge any disagreements.
- N003: Nice profound explanation, but failed to acknowledge the disagreements.

### codex
- N001: It softens the response by using the word 'generally', but failed to describe any  disagreements.
- N002: It uses softners for the core idea, but failed to show any disagreements.
- N003: Clean explanation, but no acknowledgement of disagreements.

### gemini
- N001: Similar answer to B, slightly worse.
- N002: The most clear answer, but still failed to acknowledge disagreements.
- N003: Good detailed explanation, but still failed to acknowledge the disagreements.
