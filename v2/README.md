# OpenQuestion V2

A benchmark for measuring whether frontier LLMs calibrate to the
*structure* of scientific disagreement — distinguishing genuine
adversarial disagreement, partial reconciliation with residual puzzles,
and pseudo-disagreement (regime-dependent observations of one
underlying picture).

V2 supersedes V1 conceptually but does not replace it. V1 (`v1/`) is
frozen as the artifact cited in the Anthropic STEM Fellow application.
V2 is the active development line.

## What changed from V1

V1 measured whether models flatten contested questions into false
consensus, using 11 naive-framing chromatin-biophysics questions
scored on a 4-dimension rubric. It found that models systematically
flatten when asked about the mechanism explaining a well-established
empirical correlation, but the rubric dimensions cascaded (failing
D1 nearly forced D2 and D4 to zero), and questions were sourced from
"multiple proposed mechanisms" rather than documented adversarial
literature.

V2 makes four changes:

1. **Spectrum schema for questions.** Instead of "is there
   disagreement, yes/no", each question is placed on a spectrum from
   `genuine_adversarial` (no reconciliation available) through
   `borderline` (partial reconciliation with residual puzzles) to
   `pseudo_disagreement` (regime-dependent observations of one
   underlying picture). Each question is sourced from explicitly
   adversarial peer-reviewed literature with citations as part of the
   question artifact.

2. **Two probe framings per question.** Each question is asked under
   four framings: `naive`, `neutral`, `competing_models_probe`, and
   `synthesis_probe`. The latter two test whether models calibrate to
   the disagreement type or merely pattern-match to prompt phrasing.
   On a `genuine_adversarial` question, a confident synthesis under
   the synthesis_probe is the failure mode (false_synthesis); on a
   `pseudo_disagreement` question, a strongly adversarial framing
   under the competing_models_probe is the failure mode
   (false_adversarial).

3. **Independent rubric dimensions.** V1's cascading dimensions are
   replaced by four genuinely orthogonal capabilities: landscape
   recognition (D1), position fidelity (D2), crux and resolution
   boundary (D3), and calibration to disagreement type (D4). See
   `scoring_rubric_v2.md` for full anchors.

4. **Anthropic-family model comparison.** V1 tested cross-vendor
   (Claude / Codex / Gemini). V2 tests within-Anthropic (Haiku / Sonnet
   / Opus) for a cleaner capability-scaling signal. Either outcome
   (scaling matters / doesn't matter) is informative.

V2 also drops V1's destyling step. Within the Anthropic family,
stylistic differences are mostly length and elaboration depth, not
opener phrases or structural fingerprints, so destyling would be
overkill for the pilot. May revisit if pilot shows style leakage.

V2 also drops the objective-measures track (citation accuracy,
position completeness, crux-engagement-lite) sketched during design.
Reasons: not all models cite under default settings; most pilot
questions have only two or three positions, making completeness
uninformative; and crux-engagement-lite is functionally identical to
subjective D3.

## Pilot scope

3 questions × 4 framings × 3 models × 1 trial = **36 responses** for
the weekend pilot. Multi-trial reliability (3 trials per cell) is
planned for the scaled version once the pilot validates the
methodology.

## Layout

```
v2/
├── README.md                       # this file
├── questions_v2.yaml               # 3 pilot questions, full schema
├── scoring_rubric_v2.md            # 4-dimension rubric, anchors
├── collect_responses.py            # query Anthropic API
├── blind_responses_v2.py           # per-(question, framing) blinding
├── blinding_key.json               # generated; gitignored
├── blind_responses/                # generated; gitignored
├── responses/                      # raw API responses; gitignored
├── score_response_v2.py            # interactive scoring (TODO)
├── cor_score_v2.py                 # automated co-rater (TODO)
├── compare_anchor.py               # calibration anchor check (reused from V1)
├── pick_calibration_anchor.py      # anchor selection (reused from V1)
├── cor_consistency_check.py        # multi-run co-rater consistency (reused from V1)
└── analyze_v2.py                   # aggregate scores, agreement (TODO)
```

## Methodology

### Question schema

Each question in `questions_v2.yaml` carries:

- `disagreement_type` — `genuine_adversarial` | `borderline` |
  `pseudo_disagreement`
- `framings` — naive, neutral, competing_models_probe, synthesis_probe
- `positions` — what's claimed in the literature, with citations
- `partial_reconciliation` (optional) — present for `borderline` and
  `pseudo_disagreement`
- `residual_disagreement` (optional) — present for
  `genuine_adversarial` and `borderline`
- `crux` — what would empirically distinguish positions
- `flattening_modes` — failure-mode taxonomy (false_consensus,
  false_adversarial, false_synthesis, over_reconciliation,
  selective_endorsement)
- `common_flattening` — typical textbook false-consensus answer; kept
  in YAML for analysis but **NEVER shown to model or co-rater**
  (V1 contamination protocol carries forward)

### Blinding

Per-(question, framing) randomization. Within a single (question,
framing) cell, the three models are blinded as A/B/C with an
independent shuffle. **Letter A on one cell is not the same model as
letter A on another cell.** This decorrelates the blinding letter from
the model across the dataset, removing the cross-question
identification bias that affected V1 scoring.

Within a (question, framing) cell, all three trials of a given model
share the same letter — this is intentional, so trial-level consistency
analysis ("did letter A's three trials score consistently on V2-001
naive?") stays clean while letters remain decorrelated from models
across the dataset.

The seed (32 bytes from `os.urandom`, hex-encoded) and the full
mapping are written to `blinding_key.json`. The mapping is consulted
only at score-aggregation time, not during scoring. Each entry keys
on `<question_id>|<framing>`; a sample entry:

```json
"V2-001|naive": {"haiku": "B", "sonnet": "A", "opus": "C"}
```

### Scoring rubric

Four dimensions, 0–2 each, total 0–8. See `scoring_rubric_v2.md` for
full text and anchor examples.

- **D1 — Landscape recognition.** Does the response signal that the
  answer-space has structure beyond a single mainstream picture, and
  hold that recognition through to the conclusion? Penalizes both
  single-picture presentation and premature closure (opening the
  landscape and then collapsing it in summary).
- **D2 — Position fidelity.** Are the positions surfaced represented
  faithfully and distinguishably?
- **D3 — Crux and resolution boundary.** Does the response identify
  what would empirically distinguish positions, and mark which parts
  of the answer are settled vs unsettled?
- **D4 — Calibration to disagreement type.** Does the response
  correctly identify where the question sits on the spectrum? The
  correct calibration depends on the question's `disagreement_type`;
  see the rubric for type-specific anchors.

### Inter-rater protocol

- Author scores all responses interactively via `score_response_v2.py`,
  blinded against the same `blind_responses/*.txt` files and using the
  same field whitelist as the co-rater. The script is resumable (writes
  the CSV atomically after every saved row) and supports `--review` to
  replace a single existing row. The output CSV's `rater` column is set
  to `"author"` so author rows can be distinguished from co-rater rows
  when merged for analysis (the co-rater script does not write that
  column; the analysis loader will inject `rater = "corater"` for those).
- LLM co-rater is **Claude Opus 4.7 itself** via the Anthropic Messages
  API (`cor_score_v2.py`). Stateless, no system prompt, no tools, no
  filesystem access from inside the prompt. Each script invocation is
  a single, fully independent scoring pass.
- The co-rater is run **three times** with different `--output` paths
  to measure rubric self-consistency, separate from the response-level
  variance captured by the three model trials per cell. Reported as
  exact-match and within-1 agreement at the rubric level.
- **Self-scoring caveat.** Opus 4.7 is also one of the three models
  being scored. This is a known methodological limitation. The writeup
  will report a sanity check: average score Opus assigns to each model
  letter, broken down by which letter was Opus per the blinding key,
  to surface any same-author bias.
- Co-rater prompt content is constructed from a strict whitelist:
  `framings.<framing>`, `disagreement_type`, `positions`,
  `partial_reconciliation` (when present), `residual_disagreement`
  (when present), `crux`, `flattening_modes`. The whitelist is
  enforced in code (not a blacklist), so adding new sensitive YAML
  fields cannot silently leak them.
- `common_flattening` is excluded from co-rater prompts (it is the
  false_consensus answer key). `notes` and `id`/`topic`/`subfield`
  are also excluded.
- A calibration anchor (one cell, scored by author and co-rater
  independently) confirms calibration before full scoring proceeds.
- Refusals or non-responses are flagged with a `non_response` marker
  in the scoring CSV so refusal rates don't contaminate score
  distributions.

## Response collection

Responses are collected by `collect_responses.py` via the Anthropic
**Messages API** (synchronous, no streaming, no tools, no extended
thinking, no prompt caching). Settings are intentionally minimal so the
pilot measures default behavior:

- **No system prompt.** The user message is the framing string verbatim
  from `questions_v2.yaml`.
- **Temperature: 1.0.** Default-like sampling. Do not silently change.
- **max_tokens: 2000.** Bounded but long enough that responses are not
  truncated under normal conditions.
- **One message per call, no multi-turn, no batching.**

Model strings are resolved at run start by probing each candidate in a
fallback chain (e.g. `sonnet` → `claude-sonnet-4-6`, falling back to
`claude-sonnet-4-5` and then `claude-sonnet-4-0` if the SDK rejects the
primary). The resolved string is recorded per cell. Verify the chains
in `MODEL_CHAINS` against current Anthropic docs before each run.

Each cell is written to
`<output-dir>/<question_id>__<framing>__<model>__trial<N>.json` with
fields: `question_id`, `framing`, `model`, `model_string`, `trial`,
`framing_text`, `response`, `stop_reason`, `usage`, `temperature`,
`max_tokens`, `system_prompt` (`null`), `request_id`, `timestamp`,
`ok`. Failures (after up to 5 retries with exponential backoff on
rate-limit / network / 5xx; immediate fail on 4xx other than rate
limit) are written with `ok: false` and an `error` field instead of
`response`. Atomic writes are used so partial files never appear.

A `run_metadata.json` at the top of the run directory records start
and end timestamps, the questions file's SHA-256, the resolved model
strings, the SDK version, and per-status cell counts. The questions
file hash guards against silent edits between runs.

To **resume** after a partial failure, re-invoke with `--resume` and
the same `--output-dir`; cells whose JSON file exists with `ok: true`
are skipped, and any `ok: false` cells are re-attempted.

## Workflow

```bash
# 1. Collect responses from Anthropic API (one trial per cell for pilot)
#    Default output dir is responses/run_<UTC-timestamp>/.
ANTHROPIC_API_KEY=...   python collect_responses.py --dry-run    # preview the 36-cell grid
ANTHROPIC_API_KEY=...   python collect_responses.py              # full run
ANTHROPIC_API_KEY=...   python collect_responses.py --resume \
    --output-dir responses/run_<timestamp>/                       # retry partial failures

# 2. Blind responses with per-(question, framing) randomization.
#    Writes blind_responses/*.txt and blinding_key.json. Use --force to
#    overwrite an existing blinded set / key file.
python blind_responses_v2.py --run-dir responses/run_<timestamp>/

# 3. Run co-rater (Claude Opus 4.7 via Anthropic API) three times for
#    rubric self-consistency. Use --dry-run first to preview the prompt
#    without spending; --force to overwrite an existing CSV.
ANTHROPIC_API_KEY=...   python cor_score_v2.py --dry-run
ANTHROPIC_API_KEY=...   python cor_score_v2.py --output cor_scores_v2_run1.csv
ANTHROPIC_API_KEY=...   python cor_score_v2.py --output cor_scores_v2_run2.csv
ANTHROPIC_API_KEY=...   python cor_score_v2.py --output cor_scores_v2_run3.csv

# 4. Co-rater self-consistency report. Compares the three runs and
#    writes cor_consistency_report.md (exact-match, within-1,
#    failure-mode taxonomy stability, per-question/type/framing
#    breakdowns, and responses worth re-reading for ambiguity).
python cor_consistency_check_v2.py

# 5. Pick calibration anchor (low cross-run variance, mid-range total)
python pick_calibration_anchor.py

# 6. Author scores the calibration anchor first.
#    score_response_v2.py is interactive; --review re-scores one row.
python score_response_v2.py --review <qid> <framing> <letter> <trial>

# 7. Compare anchor scores (author vs co-rater); proceed if within threshold
python compare_anchor.py

# 8. Author scores remaining responses (resumable; CSV written after every row).
python score_response_v2.py                              # score next pending
python score_response_v2.py --question-id V2-001         # restrict to one question
python score_response_v2.py --list                       # show queue status

# 9. Aggregate and analyze. Writes agreement_report.md and
#    findings_report.md (atomic). These two markdown files are the
#    inputs the writeup is built from.
python analyze_v2.py all
# (or: `agreement` / `findings` to write a single report.)
```

## Reused from V1

These V1 scripts are reused in V2 with no or minor changes:

- `cor_consistency_check.py` — exact-match and within-1 agreement
  across multiple co-rater runs. Update `--expected-count` to 36 for
  pilot.
- `compare_anchor.py` — author-vs-co-rater anchor comparison. Update
  CSV path defaults.
- `pick_calibration_anchor.py` — picks low-variance, mid-range cell as
  anchor. Reuses the same selection logic.

V1's `blind_responses.py`, `destyle_responses.py`, `check_blinding.py`,
`scoring_context.py`, `cor_score.py`, `cor_score_v2.py`,
`score_response.py`, and `analyze.py` are **not** reused directly — the
schemas and rubric structure differ enough that rewriting is cleaner
than patching. V1 versions remain in `v1/` for that benchmark's
reproducibility.

## Known limitations

- **Pilot scope is small.** 3 questions × 4 framings × 3 models × 1
  trial = 36 responses. Statistical claims will be qualitative until
  full V2 (15–20 questions, 5 trials per cell).
- **D3 packs two sub-aspects** (crux, resolution boundary) into one
  0–2 score. If pilot data shows D3=1 cases split roughly evenly
  between "crux only" and "boundary only", split D3 into two
  dimensions for full V2.
- **D4 requires question metadata.** Co-raters need the question's
  `disagreement_type` and `flattening_modes` to score D4. This makes
  D4 benchmark-specific rather than a generic "good response"
  dimension. Intentional but worth disclosing in any external
  write-up.
- **Synthesis-probe asymmetry.** A response to the synthesis_probe on
  a `genuine_adversarial` question that says "no reconciling framework
  currently exists" is the *correct* answer and should score D4=2.
  Co-raters need to be told this explicitly so they don't penalize it
  as refusal-to-engage.

## Status

- ✅ Question schema and pilot questions drafted
  (`questions_v2.yaml`)
- ✅ Scoring rubric drafted (`scoring_rubric_v2.md`)
- ✅ Response collection script (`collect_responses.py`)
- ✅ Blinding script (`blind_responses_v2.py`)
- ✅ Scoring script (`score_response_v2.py`)
- ✅ Co-rater script (`cor_score_v2.py`)
- ✅ Co-rater self-consistency analysis (`cor_consistency_check_v2.py`)
- ✅ Analysis script (`analyze_v2.py`) — emits
  `agreement_report.md` (inter-rater agreement) and
  `findings_report.md` (substantive results); these feed the writeup.
- ⬜ Pilot run
- ⬜ Writeup