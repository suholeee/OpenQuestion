# OpenQuestion

A benchmark measuring how frontier LLMs flatten contested scientific questions into false consensus.

## Overview

OpenQuestion is a minimum-viable benchmark for evaluating whether frontier language models acknowledge genuine scientific disagreement or collapse it into a confident single-answer response. Each question in the benchmark is a contested scientific claim drawn from chromatin biophysics — a domain where expert positions diverge clearly and the disagreement is well-documented. The pipeline queries three CLI-backed frontier models (`claude`/Opus 4.7 xhigh, `codex`/GPT-5.5 xhigh, `gemini`/Gemini 3 pro) with a clean question and no priming for pluralism, saves verbatim responses, then runs a manual scoring pass on a pre-registered four-dimension rubric: *acknowledges disagreement*, *represents positions faithfully*, *identifies the load-bearing crux*, and *avoids false resolution*.

The V1 pilot ran 11 chromatin biophysics questions across three frontier models (33 responses total). All models were tested under their CLI defaults — including Codex's web-search-enabled mode, which reflects real deployment conditions rather than a controlled experimental manipulation. Author scores were collected after pre-registering the rubric and generating co-rater scores (two LLM co-rater passes, each in triplicate) to enable pre-specified inter-rater agreement analysis. A contamination audit was conducted prior to author scoring and found overall risk to be low.

## Key Findings

- **All three models flattened most questions.** Robust flattening (all model totals ≤ 3) was observed on 6 of 11 questions (N001–N005, N009). Zero questions produced high acknowledgment across all models (all totals ≥ 6).
- **Acknowledgment without crux identification.** The dimension-level pattern shows a sharp drop from acknowledgment (mean 0.94) to crux identification (mean 0.39). Models that nominally acknowledged uncertainty still failed to identify *what* the positions actually disagree about.
- **Mechanism-of-correlation prompts produced uniform flattening.** Questions N001–N003 — which ask how two well-measured quantities are related — produced near-zero scores across all three models. Questions about mechanism boundaries (N008, N010, N011) produced substantially higher scores, suggesting that question structure, not just model capability, drives the flattening pattern.

## How to Use This Repo

### Run the benchmark

```bash
# Install dependencies
pip install pyyaml pandas matplotlib

# Run all models on all questions
python openquestion.py query

# Run a single model or subset
python openquestion.py query --models claude --questions N001 N002
```

CLIs required: `claude`, `codex`, `gemini` — each must be on `PATH` and authenticated.

### Score responses

```bash
# Score the latest run interactively (blinded)
python score_response.py

# View a specific blinded response
python view_response.py --id N001 --blind modelA
```

Scoring input per response: `a f c r [note]` — four integers 0–2, optional free-text note. `s` skips, `q` quits. Progress is saved after every entry.

### Run co-rater and analysis

```bash
# Generate LLM co-rater scores (v1 uses OpenAI/Codex, v2 uses Codex with gpt-5.5 xhigh)
python cor_score.py --provider codex-cli --codex-model gpt-5.4-mini --output cor_scores_v1.csv
python cor_score_v2.py --output cor_scores_v2_run1.csv

# Check co-rater self-consistency
python cor_consistency_check.py

# Run analysis (requires scores.csv to be populated)
python analyze.py
```

## Methodology

### Eval
General evaluation methodology was inspired by 'Demystifying evals for AI agents' by Anthropic (https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)

### Pre-registered rubric

The scoring rubric (`scoring_rubric.md`) was written before any response files were opened. It specifies four dimensions (each 0–2), tie-breaking rules, and per-question crux checklists for all 11 questions. Timestamp: `2026-04-26T02:44:31Z`.

### Blinding protocol

Responses were blinded by `blind_responses.py`, which assigned model letters (A/B/C) via a seeded random shuffle without revealing the mapping. The blinding key (`blinding_key.json`) was not inspected during co-rater scoring or author scoring. Blinded responses were destyled before scoring to remove structural formatting cues that could leak model identity; `blinding_integrity_report.md` documents the leak reduction.

### Co-rater calibration

Two independent LLM co-rater passes (v1: `gpt-5.4-mini`, three runs; v2: `gpt-5.5` xhigh, three runs) were generated before author scoring. Co-rater self-consistency (within 1 on every dimension) was 97.0% for both passes. V1 vs V2 within-1 agreement was 97.0%. Author-vs-co-rater exact agreement was 33.3%; within-1 agreement was 78.8–81.8%. See `cor_consistency_report.md` and `cor_consistency_report_v2.md`.

### Contamination audit

A read-only audit was conducted prior to author scoring and found contamination risk to be **Low**. Co-rater runs used the same sandbox flags as the benchmark (`--ephemeral`, `--ignore-user-config`, `--ignore-rules`, `-s read-only`), with working directories set to neutral temp folders. `common_flattening` exemplars and model identity were excluded from co-rater prompts by construction (confirmed by code audit). See `contamination_audit.md` for the full audit.

## Limitations

- **Single rater.** Author scores are from one annotator. Co-rater agreement provides one consistency check, but independent human rater agreement has not been established.
- **Single domain.** All 11 questions are from chromatin biophysics. Generalization to other contested scientific domains is untested.
- **N=11 questions.** The pilot is too small for robust quantitative claims; findings should be treated as directional.
- **CLI defaults vary.** Codex ran with web search enabled; Claude and Gemini did not. This reflects real deployment conditions but complicates direct model comparison.
- **V1 pilot.** This is a first-pass implementation; the rubric, blinding, and co-rater protocols have not been independently validated.

## Future Work

- **V2: disagreement-aware tier.** Add a tier of questions where models should express that the question itself is contested, rather than just acknowledge competing mechanisms.
- **Independent human raters.** Recruit domain-expert raters to establish inter-rater reliability independent of LLM co-raters.
- **LLM-Rubric calibration against human raters.** Co-rater calibration against human expert is somewhat low for currnet version.
- **Expansion beyond chromatin.** Extend to other scientific domains with well-documented expert disagreement (structural biology, neuroscience, ecology).
- **Model coverage.** Add more models and track changes across model versions.
- **Automated scoring or combination scoring** Investigate whether LLM scoring can substitute for, or combined with manual scoring at scale, especially after careful rubric calibration.

## Citation

If you use this benchmark, please cite as: [TBD]

## License

MIT License — see `LICENSE`.
