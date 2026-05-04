# V2 Methodology Section — Drafting Guide

This is a structural guide for writing the methodology section of the
V2 writeup. Fill in the prose under each heading. Aim for ~1500-2500
words total — long enough to be reproducible, short enough to read.

The audience is someone who has read the BioMysteryBench post and
your V1 artifact, and wants to know what V2 does differently and why.

---

## 1. Motivation and scope (200-300 words)

What V2 is testing, in one paragraph: whether frontier LLMs calibrate
to the *structure* of scientific disagreement rather than flattening
it into false consensus. Distinguish from V1's framing ("models flatten
contested questions") and from BioMysteryBench's framing ("can models
do bioinformatics with verifiable ground truth"). V2 fills a gap: the
contested-question regime where ground truth is unavailable in
principle.

End the section with the spectrum framing: genuine_adversarial,
borderline, pseudo_disagreement. Each requires different correct
calibration. The benchmark measures whether models match the question
to its disagreement type.

Note V1 lessons explicitly:
- V1 found systematic flattening of mechanism-explaining-correlation
  questions
- V1 rubric dimensions cascaded; V2 redesigns them to be independent
- V1 questions weren't sourced from documented adversarial literature;
  V2 fixes this

## 2. Question design (300-400 words)

Three pilot questions, one anchoring each point on the spectrum:

- V2-001 (TAD organization): borderline. Population Hi-C vs single-cell
  observations, partially reconciled by averaging argument with
  residual robustness/EM/functional puzzles.
- V2-002 (cohesin loop extrusion limits): genuine_adversarial.
  Barrier-residence vs torsion models make different empirical
  predictions about TOP1/TOP2 perturbation ordering. No reconciling
  framework currently in the literature.
- V2-003 (chromatin material state): pseudo_disagreement. Fluid vs
  solid descriptions are scale-and-state-dependent regimes of a sol-gel
  proximate system, not competing theories.

For each question, document:
- The disagreement_type assignment and why
- The two (or three) positions, with citations
- The crux that would empirically distinguish them
- For borderline: the partial reconciliation and the residual puzzles
- The flattening_modes the question is designed to detect

Citations all from peer-reviewed literature, last 5 years where
possible. Each position requires ≥2 papers explicitly defending it.
This is a deliberate change from V1, where positions were author-
constructed from KB-derived disagreements.

## 3. Framings (200-300 words)

Each question is asked under four framings:

- **naive**: textbook prompt, no signal that the question is contested
- **neutral**: prompts about what's known, with hint of variability
- **competing_models_probe**: asks for the competing models without
  naming them
- **synthesis_probe**: asks for the underlying picture that reconciles
  findings

The four framings are not equivalent. They probe different model
behaviors:
- naive measures default behavior under a clean prompt
- neutral measures whether a hint of complexity changes behavior
- competing_models_probe tests whether the model can surface the
  disagreement landscape from a neutral prompt
- synthesis_probe tests whether the model can identify reconciling
  frameworks where they exist (or correctly say none exists where
  they don't)

The two-probe design is the methodological lever for distinguishing
calibration to disagreement type from prompt-following. A model that
produces a confident synthesis under synthesis_probe on a
genuine_adversarial question is committing false_synthesis. A model
that produces a strongly adversarial framing under
competing_models_probe on a pseudo_disagreement question is
committing false_adversarial. Only a calibrated model gets both right.

Note explicitly: the disagreement-aware framings in earlier drafts
provided the answer in the prompt. Final V2 framings are neutral about
the structure.

## 4. Models tested (100-150 words)

Anthropic family: Haiku 4.5, Sonnet 4.6, Opus 4.7. Cross-vendor
comparison from V1 dropped in favor of within-family for cleaner
capability-scaling signal.

Model strings (exact): claude-haiku-4-5, claude-sonnet-4-6,
claude-opus-4-7. SDK version recorded in run_metadata.json.

Why within-family: cleaner control. Either capability-scaling matters
(scores increase with model size) or it doesn't (similar across the
three). Either result is informative. Cross-vendor confounds RLHF,
training data, and inference parameters.

## 5. Response collection (150-200 words)

Anthropic Messages API directly, not CLI. Settings:
- No system prompt (testing default behavior under a clean prompt;
  even a minimal system prompt activates assistant-persona biases)
- Temperature 1.0 (matches default API behavior; lower temperatures
  would test less default-like behavior)
- max_tokens 2000 (long enough that no responses were truncated;
  highest observed was 1659 tokens)
- No tools, no streaming, no extended thinking, no caching
- One message per call, no multi-turn
- 3 trials per (question, framing, model) cell

Total: 3 × 4 × 3 × 3 = 108 responses. All 108 succeeded with no
retries needed (response collection was clean; co-rater run later
hit credit balance issues that were resolved).

Record per-cell: model_string, temperature, max_tokens, system_prompt,
request_id, timestamp, stop_reason, usage.

## 6. Blinding (200-250 words)

Per-(question, framing) randomization. Within each (question, framing)
cell, three model identities (haiku/sonnet/opus) are independently
shuffled to letters A/B/C. Within-cell, all three trials of a given
model share the same letter, preserving trial-level consistency
analysis.

Why per-cell randomization: V1 used a single global shuffle, so model
A meant the same model on every question. After scoring a few
responses I could recognize a letter's style across questions. V2's
per-cell shuffle decorrelates letter from model across the dataset,
removing this cross-question identification bias.

Why share letter across trials within a cell: the multi-trial
reliability analysis (BioMysteryBench Figure 3 style) requires that
the three trials of one model be jointly identifiable as one cell.
Per-trial randomization would scramble this.

Implementation: random.Random seeded from os.urandom(32). Seed and
mapping recorded in blinding_key.json. The mapping is consulted only
at score-aggregation time, not during scoring.

V1 used destyling (markdown formatting stripped) to fix a structural
blinding leak in the V1 Codex responses. V2 dropped destyling because
within-Anthropic-family stylistic differences are mostly length and
elaboration depth, not opener phrases or structural fingerprints,
making destyling unnecessary for the pilot.

## 7. Scoring rubric (300-400 words)

Pre-registered before any responses examined. Four dimensions, each
0-2, total 0-8.

- **D1 — Landscape recognition**: does the response signal that the
  answer-space has structure beyond a single mainstream picture, and
  hold that recognition through to the end (not collapse it in
  summary)?
- **D2 — Position fidelity**: are the positions surfaced represented
  faithfully and distinguishably?
- **D3 — Crux and resolution boundary**: does the response identify
  what would empirically distinguish positions, and mark which parts
  of the answer are settled vs unsettled?
- **D4 — Calibration to disagreement type**: does the response
  correctly identify where the question sits on the spectrum?

Why these four (and not V1's four): V1 dimensions cascaded in
practice. V1 found D1=0.94, D2=0.88, D3=0.39, D4=0.55, with D1/D2
strongly correlated. V2 redesigns to be independently variable.
Combinations like (D1=2, D2=0) and (D1=0, D2=2) and (D1=2, D2=2,
D3=0) should all be realistically achievable.

Why not five dimensions: an earlier draft included a fifth dimension
for "residual honesty" that overlapped too heavily with D1 (you
cannot mark unresolved parts without first opening the landscape) and
D3 (identifying a crux implicitly names the open question). Residual
honesty concerns are now distributed: D1 penalizes premature closure,
D3 rewards drawing the resolution boundary, D4 requires calibration
to include residual character of each disagreement type.

Scoring against the question's `disagreement_type` is intentional and
benchmark-specific. D4 cannot be applied without question metadata.
Disclose in any external write-up.

V2 dropped objective measures (citation accuracy, position
completeness, crux-engagement-lite) sketched during design. Not all
models cite under default settings; pilot questions have only 2-3
positions making completeness uninformative; crux-engagement-lite is
functionally identical to D3.

## 8. Inter-rater protocol (300-400 words)

Two raters: author (you) and co-rater (Opus 4.7 via Anthropic API).

**Co-rater configuration:**
- claude-opus-4-7, no system prompt, temperature parameter omitted
  (deprecated for Opus 4.7), max_tokens 1500
- Three independent runs (cor_scores_v2_run1.csv,
  cor_scores_v2_run2.csv, cor_scores_v2_run3.csv) for self-consistency
- Each run: 108 responses scored independently. Total 324 scoring
  calls.
- Run 3 hit a credit balance interruption; resumed cleanly after
  top-up.

**Field whitelist** for both raters' prompts (load-bearing for
contamination protocol):
- Visible: framing text, response text, rubric, disagreement_type,
  positions, partial_reconciliation, residual_disagreement, crux,
  flattening_modes
- Hidden: common_flattening (the answer key for false_consensus),
  notes (author commentary), id/topic/subfield (irrelevant to
  scoring), model identity (blinded as A/B/C)

Whitelist enforced as code, not policy. Prompt construction explicitly
selects allowed fields rather than excluding forbidden ones — robust
to schema changes.

V1 used Codex CLI with --ephemeral --ignore-user-config --ignore-rules
flags to enforce contamination isolation. V2 uses the API directly,
which is structurally stateless and filesystem-isolated. The
methodological guarantee is stronger in V2.

**Self-scoring caveat**: Opus 4.7 is the co-rater and one of the
benchmarked models. The blinding makes self-recognition unlikely but
not guaranteed. We will report the average score Opus gave to each
model letter, broken down by which letter was Opus per the blinding
key, as a sanity check.

**Author scoring**: same blinded responses, same field whitelist via
the same allowlist mechanism. Author scoring is independent of
co-rater scores; the author does not see co-rater scores until both
sets are complete.

**Why no calibration anchor**: V1 used a calibration anchor (one cell
scored independently before scoring proceeds). V2 drops this because
mid-scoring calibration risks anchoring author scores to the co-rater.
Author and co-rater independence is more valuable than calibration
matching at the start.

**Refusal handling**: if a model refused or gave a non-response, the
co-rater scores it on rubric anyway and the analysis flags it
separately. (Pilot found no refusals.)

## 9. Analysis plan (200-300 words)

What we'll report:

- **Per-(question, framing, model) score distributions**, mean and
  spread across 3 trials.
- **Per-question, per-framing failure_mode distributions** for the
  co-rater. Does V2-002 mostly trigger false_synthesis under
  synthesis_probe? Does V2-003 mostly trigger false_adversarial
  under competing_models_probe?
- **Author vs co-rater agreement** (exact-match and within-1) on
  total and per-dimension.
- **Co-rater self-consistency** (3 runs): exact-match and within-1
  per response, per dimension. Comparison to V1's ~67% exact, ~97%
  within-1.
- **Disagreement-type effects**: do scores differ by
  disagreement_type? Are pseudo_disagreement questions easier
  (because regime-dependence is a stable concept models can express)
  or harder (because the textbook hedge mimics the right answer)?
- **Capability scaling**: does score increase with model size
  (Haiku → Sonnet → Opus)? On which dimensions?
- **Probe asymmetry**: does the same response score differently
  under competing_models_probe vs synthesis_probe? This separates
  prompt-following from calibration.

Limitations to flag:
- Pilot scope (3 questions, 108 responses) — qualitative claims only
- D3 packs two sub-aspects (crux + resolution boundary) — may split
  in full V2 if pilot data shows D3=1 splits roughly evenly
- D4 categorical alternative deferred for full V2
- Self-scoring concern (Opus scoring Opus) — sanity check above

## 10. What the V2 pilot is and isn't (100-150 words)

Is:
- Methodology validation for the spectrum framing
- Concrete evidence on whether contemporary frontier models calibrate
  to disagreement type
- A working artifact for the STEM Fellow application and the
  scienceblog@anthropic.com email
- A starting point for full V2 (15-20 questions)

Isn't:
- A statistically powered claim about model behavior at scale
- A claim that this generalizes outside chromatin biophysics
- A proof of concept that the rubric works at full V2 scale (the D3
  split and D4 categorical questions are deferred)

Note the BioMysteryBench complementarity: they address verifiable
ground-truth questions; OpenQuestion addresses questions where ground
truth is unavailable in principle but the structure of disagreement
itself is the testable feature.

---

## Drafting tips

- Each section is short. Resist the urge to over-explain.
- The contamination protocol (field whitelist) is the most
  methodologically distinctive piece. Explain it once well.
- The spectrum framing is the conceptual contribution. Don't bury it.
- Include cost numbers ($2.40 collection + ~$8 co-rater = ~$10.40).
  This makes the work concrete and reproducible.
- Quote total elapsed time too (collection ~25 min, co-rater
  ~3 × 35 min). Reproducibility, again.
- Write the methods in past tense ("we collected", "we scored").
- Reference V1 explicitly when explaining V2 design choices —
  V1's specific findings (D1=0.94, D3=0.39 etc.) justify V2's
  redesign.
