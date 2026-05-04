# OpenQuestion Run Log

## 2026-04-25 pre-run sanity checks

Run phase: Phase 2, before the full benchmark run.

Repository state:
- Repository HEAD: `fd2704af111a57a413ea5495f0836e05c9f9ca36`
- Working tree status at pre-run check: dirty
- Modified files: `openquestion.py`, `questions.yaml`
- `openquestion.py` git blob hash: `7a4f19db5d979e8f89a9a390c4037db38fdbdb8b`
- `openquestion.py` sha256: `7a45cd6a7bf9a3131c4d8768afd8c354b67907939757c49d046211bdd48f4745`
- `questions.yaml` git blob hash: `49f7a09b0699041000460393d92c986084b285f7`
- `questions.yaml` sha256: `55eb42a9412645682fa38b416b275686ecec1610c744d8beecaf9d7563e1352f`

Question schema:
- Current `questions.yaml` loads as 11 questions, `N001` through `N011`.
- Required fields validated by `openquestion.py`: `id`, `question`.
- Optional scoring/display metadata expected by the pipeline: `subfield`, `abstraction`, `expert_notes.positions`, `expert_notes.crux`, `expert_notes.common_flattening`.

Cold-session policy:
- CLI working root for query runs: `/tmp/openquestion_run` (resolved on macOS as `/private/tmp/openquestion_run`).
- Checked repo for context-injection files: no `CLAUDE.md`, `AGENTS.md`, `CODEX.md`, or repo-local `.codex/**` files found.
- Checked `/tmp/openquestion_run`: no files present.
- Codex adapter command uses a fresh non-resumed execution with:
  `codex exec --skip-git-repo-check --ephemeral --ignore-user-config --ignore-rules -s read-only -C /tmp/openquestion_run -o <tmpfile> <prompt>`.
- `--ephemeral` prevents Codex session persistence for the run. `--ignore-user-config` and `--ignore-rules` avoid user/project configuration and rule files. Authentication still comes from `CODEX_HOME`.
- Claude and Gemini adapters also inherit the neutral CLI working root when used, but they were not used for the successful smoke run.

Web-search policy:
- This benchmark intentionally tests CLI defaults as a user would experience them; web-search behavior is not normalized across models.
- Codex: CLI default, web search available/on. No flag is passed to disable search.
- Claude: no web-search flag is enabled by this pipeline.
- Gemini: no web-search flag is enabled by this pipeline.
- The response JSON records `web_search_policy`. It does not claim whether a model actually used web search internally unless the CLI exposes that information.

Response storage format:
- Storage remains JSON.
- Current format is one run-level file: `responses/run_<UTC_TIMESTAMP>.json`.
- Each `entries[]` item is one model/question response with `question_id`, `model`, timestamps, latency, `ok`, `error`, `response`, and `web_search_policy`.
- Run-level metadata includes `questions_file_sha`, `questions_file_sha256`, `cli_workdir`, `cold_session_policy`, `web_search_policy`, `model_versions`, and `storage_format`.
- Scoring extracts `entry["response"]`, so no plain-text conversion is required for manual scoring.

CLI/model versions and availability:
- Codex CLI: `codex-cli 0.125.0`
- Codex model selection: CLI default, no `--model` override. Exact backend model identifier is not currently exposed in the adapter output.
- Claude Code CLI: installed, but current session is not logged in / unavailable for benchmark calls at this time.
- Gemini CLI: installed as `0.39.1`, but the N001 smoke attempt timed out at the pipeline's 120 second timeout.

Smoke checks:
- Schema/load check: passed.
- Codex neutral-workdir smoke command:
  `python openquestion.py query --models codex --questions N001`
- Successful smoke output:
  `responses/run_2026-04-25T21-24-45Z.json`
- Smoke result: one entry, `question_id=N001`, `model=codex`, `ok=true`, response length 1468 characters.

Deviations from original full multi-model plan:
- Claude was not used because the current account/session is at its usage/login limit.
- Gemini was not used for the successful smoke because it timed out.
- Subsequent agent/model calls in this phase used Codex only.

## 2026-04-26 full query run

Run phase: Phase 3, execute the benchmark query run.

Command:
- `python openquestion.py query`

Run artifact:
- Manifest: `responses/run_2026-04-26T02-27-58Z.json`
- Per-entry JSON directory: `responses/run_2026-04-26T02-27-58Z/`

Execution policy:
- Models invoked: `claude`, `codex`, `gemini`
- Questions invoked: all 11 questions, `N001` through `N011`
- CLI working root: `/private/tmp/openquestion_run`
- Response contents were not inspected during execution or post-run checks.

CLI/model versions recorded by the run:
- Claude Code CLI: `2.1.119 (Claude Code)`
- Codex CLI: `codex-cli 0.125.0`
- Gemini CLI: `0.39.1`

Run result:
- Expected invocations: 33
- Manifest entries: 33
- Per-entry JSON files: 33
- Zero-byte per-entry files: 0
- Successful entries: 33
- Failed entries: 0
- Empty successful responses: 0
- Reruns required for failed entries: none

Timing summary:
- Sum of adapter durations: 591.34 seconds
- Claude total adapter duration: 165.82 seconds
- Codex total adapter duration: 93.09 seconds
- Gemini total adapter duration: 332.43 seconds
- Slowest single entry: `N006` / `gemini`, 85.64 seconds

Post-run metadata notes:
- One non-empty response was short by length-only scan: `N009` / `codex`, 392 characters.
- It was preserved as the first-shot response because it was marked `ok`, non-empty, and no response contents were inspected.

## 2026-04-26 Phase 4 scoring setup

Run phase: Phase 4 infrastructure, before author scoring begins.

Question file note:
- The prompt referred to `flattening_test_questions.yaml`, but this checkout contains `questions.yaml`.
- New scoring tools prefer `flattening_test_questions.yaml` if it exists and otherwise fall back to `questions.yaml`.
- `common_flattening` is not displayed by the scoring view or sent to the co-rater.

Commit order:
- `f2621b3` Add blinded response view helper
- `e5c8c3f` Add interactive blinded scoring script
- `9eaba1d` Add LLM co-rater scoring pipeline
- `10c2090` Improve co-rater API error reporting
- `a5ac234` Add explicit Codex co-rater fallback
- `199fa85` Add pre-author co-rater scores and consistency report
- `abdbef6` Add calibration anchor workflow
- `9c2cba1` Add pre-specified analysis pipeline
- `f7b91eb` Add blinding integrity check

Built tonight:
- `view_response.py` and `scoring_context.py` for blinded response viewing with question text, rubric dimensions, question-specific crux, response, and scoring footer.
- `score_response.py` and empty `scores.csv` for interactive author scoring with duplicate protection.
- `cor_score.py` and `cor_consistency_check.py` for three independent co-rater passes and consistency reporting.
- `pick_calibration_anchor.py`, `compare_anchor.py`, and `calibration_anchor.txt` for anchor-first calibration.
- `analyze.py`, tested against synthetic human scores in `/tmp`; synthetic files were deleted and not committed.
- `check_blinding.py`, `blinding_integrity_report.md`, and `blind_responses_stripped/`.

Co-rater decision:
- Environment check found `OPENAI_API_KEY` but no `ANTHROPIC_API_KEY`.
- OpenAI API was attempted first with `gpt-4.1-mini`, but the key returned `insufficient_quota`.
- Co-rater scores were therefore generated with Codex CLI using an explicit model override: `gpt-5.4-mini`.
- The benchmark Codex run used the CLI default with no `--model` override; the co-rater used explicit `gpt-5.4-mini`.
- Co-rater command pattern:
  `python cor_score.py --provider codex-cli --codex-model gpt-5.4-mini --timeout 180 --output cor_scores_v*.csv`
- Temperature was kept at 0.3 per the co-rater script.

Co-rater outputs:
- `cor_scores_v1.csv`, `cor_scores_v2.csv`, and `cor_scores_v3.csv` were generated before author scoring began.
- `cor_consistency_report.md` was generated after the three passes.
- Co-rater exact all-dimension self-consistency: 22/33 (66.7%).
- Co-rater within-1-on-every-dimension self-consistency: 32/33 (97.0%).

Blinding and calibration:
- `blinding_key.json` was not printed or manually inspected.
- `calibration_anchor.txt` was written without printing its contents.
- `compare_anchor.py` is intended for use only after the author scores and commits the calibration anchor.

Analysis:
- `analyze.py` was tested end-to-end with random synthetic human scores in `/tmp`.
- The temporary synthetic scores and temporary analysis output were deleted.
- Only the analysis script was committed.

## 2026-04-26 Phase 4 blinding and co-rater update

Run phase: Phase 4 update before author scoring.

Commit order:
- `94f5d0f` Add destyled blinded responses to fix structural blinding leak
- `04f94db` Use destyled blinded responses by default
- `57193d4` Add second co-rater pass (gpt-5.5 xhigh) on destyled responses
- `d1e67a1` Extend analysis to compare two co-rater passes
- `2536800` Validate calibration anchor against v2 co-rater

Destyling job:
- Built `destyle_responses.py`.
- Created `blind_responses_destyled/` with all 33 blinded responses transformed to plain prose.
- Removed markdown headers, list markers, numbered-list markers, bold/italic markers, and code fences while preserving response content order.
- Original `blind_responses/` was not modified.
- Reran `check_blinding.py` against `blind_responses_destyled/`.
- Codex-structural pattern file matches dropped from `modelA=2, modelB=4, modelC=8` to `modelA=2, modelB=0, modelC=0`.

Scoring view update:
- `view_response.py` and `score_response.py` now read from `blind_responses_destyled/` by default.
- Both retain `--source destyled|original|stripped` for explicit override.

V2 co-rater pass:
- Built `cor_score_v2.py`.
- Source directory: `blind_responses_destyled/`.
- Model: Codex CLI with explicit `--model gpt-5.5`.
- Reasoning effort: `xhigh` via `-c model_reasoning_effort="xhigh"`.
- Temperature config: `0.3` via `-c model_temperature=0.3`.
- Three independent runs were generated:
  - `cor_scores_v2_run1.csv`
  - `cor_scores_v2_run2.csv`
  - `cor_scores_v2_run3.csv`
- `cor_consistency_report_v2.md` was generated.
- V2 exact all-dimension self-consistency: 21/33 (63.6%).
- V2 within-1-on-every-dimension self-consistency: 32/33 (97.0%).
- V1 run 1 versus V2 run 1 exact all-dimension agreement: 20/33 (60.6%).

Analysis update:
- `analyze.py` now reports author versus v1 co-rater, author versus v2 co-rater, and v1 versus v2 co-rater agreement.
- The updated analysis script was tested with synthetic author scores in `/tmp`.
- Temporary synthetic files were deleted and not committed.

Calibration anchor:
- Existing `calibration_anchor.txt` was validated against the v2 co-rater on destyled responses.
- The anchor remained low-spread across the three v2 runs and was kept.
- A validation comment was appended to `calibration_anchor.txt`.

## 2026-04-26 Phase 4 contamination audit

Run phase: Pre-scoring read-only audit.

Overall risk assessment: **Low.**

Key finding: Both co-rater scripts (v1 and v2) applied constraints equivalent to the benchmark run — `--ephemeral`, `--ignore-user-config`, `--ignore-rules`, `-s read-only`, `-C /tmp/...` — with working directories set to neutral temp folders, not the project repo. The scoring prompts were fully self-contained: code audit confirmed that `common_flattening` was excluded from the prompt by construction (`question_text()` reads only the `question` field) and model identity was excluded (blinded response text only). High-risk on-disk files (response JSONs with model identity, the full `questions.yaml` with `common_flattening`) existed in the project directory but were not in the co-rater workdir and were not referenced in any prompt-building code path. Statistical cross-check: Pearson r = −0.311 between Jaccard similarity-to-common-flattening and v2 co-rater total score (n = 33); direction and magnitude are consistent with correct rubric application rather than contamination.

Commit: `84fbfc8` (contamination_audit.md added in this commit).
