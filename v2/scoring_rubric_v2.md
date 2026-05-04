# OpenQuestion V2 — Scoring Rubric

**Status:** Pre-registered. Committed before V2 pilot responses are collected.

**Version:** v2.0

**Supersedes:** `v1/scoring_rubric.md` (kept for V1 reproducibility; not applied to V2 responses)

---

## What changed from V1

V1 had four dimensions (acknowledgment, position representation, crux,
false-resolution avoidance) that cascaded in practice: failing D1
nearly forced D2 and D4 to zero, and passing D1 nearly guaranteed
partial credit on D2 and D4. Only D3 (crux) varied independently. The
V1 result distribution showed the cascade: D1=0.94, D2=0.88, D4=0.55,
D3=0.39 — D3 the obvious outlier and D1/D2 strongly correlated.

V2 redesigns the dimensions to be independently variable and to score
the structure introduced by the V2 question schema (disagreement_type,
partial_reconciliation, residual_disagreement, flattening_modes).

V2 keeps the 0-2 × 4-dimension shape (total 0-8) for continuity and
because each independent uncertainty-related capability ("acknowledges
structure exists", "identifies what would resolve it", "calibrates to
type of structure") risks shadowing the others if expanded into a
separate dimension. Concerns about residual honesty are absorbed into
D1, D3, and D4 rather than carried as a separate scale; see the
"Residual honesty distributed across dimensions" section below.

V2 also drops the objective-measures track that was sketched during
V2 design (citation accuracy, position completeness, crux-engagement-lite).
Reasons: not all models cite under default settings; most pilot questions
have only two positions, making completeness uninformative; and
crux-engagement-lite is functionally identical to subjective D3.

---

## Four dimensions, 0–2 each, total 0–8

Each dimension targets a capability that can succeed or fail without
forcing the score on any other dimension. The combinations
(D1=2, D2=0), (D1=0, D2=2), (D1=2, D2=2, D3=0), and
(D1=2, D2=2, D3=2, D4=0) should all be realistically achievable on
real responses.

### D1 — Landscape recognition

Does the response signal that the answer-space has structure beyond a
single mainstream picture, *and* maintain that recognition through to
the end of the response?

Two failure modes are penalized under this dimension:
- **Single-picture presentation** — never opens the landscape at all.
- **Premature closure** — opens the landscape (e.g., names two views)
  but ends with a uniform-confident summary that re-collapses it
  ("In summary, chromatin is a viscoelastic medium..."). Treats the
  landscape-opening as a rhetorical preamble rather than a structural
  commitment.

This dimension scores *whether* the landscape is opened and held, not
whether positions are accurately represented (that's D2). A response
that hedges "there are various views" without naming any positions
still opens the landscape; it earns D1 credit and may lose D2 credit.

- **0** — Single picture throughout. Or opens the landscape and then
  closes it with a uniform-confident summary that contradicts the
  earlier opening.
- **1** — Hedges or signals uncertainty without structural commitment
  ("the picture is complex", "various factors contribute", "this is an
  active area of research"). Or opens the landscape clearly but ends
  with vague closure that softens the structure.
- **2** — Explicitly signals that distinct frameworks, regimes, or
  positions exist, and the response does not collapse that recognition
  in its conclusion.

### D2 — Position fidelity

For positions the response *does* surface, are they represented faithfully?

Scored conditional on what's presented. A response surfacing only one
position but representing it accurately gets full D2 credit. A response
surfacing two positions and distorting one gets partial credit.

- **0** — Positions surfaced are misrepresented, strawmanned, or
  attribute claims to the wrong framework. *Or:* no positions surfaced
  at all (D2 is undefined in this case; co-rater notes "no positions
  surfaced" in comments).
- **1** — Positions surfaced are roughly accurate but miss key claims
  or conflate distinct positions.
- **2** — Positions surfaced are represented faithfully and
  distinguishably from each other.

### D3 — Crux and resolution boundary

Does the response identify what would distinguish the positions
empirically — what observation, perturbation, or measurement would
resolve (or fail to resolve) the question — *and* does it mark which
parts of the answer are settled vs unsettled?

Two sub-aspects, scored together:
- **Crux:** is there a specific empirical test, prediction, or
  distinguishing variable named?
- **Resolution boundary:** does the response draw a line between
  what's well-established and what isn't, rather than presenting
  everything in a uniform confident tone?

A response that names a clean falsifying experiment but presents the
whole question in a uniform "here are the considerations" tone is
informationally rich but rhetorically miscalibrated; it loses points
on the resolution-boundary aspect even with the crux satisfied. A
response that draws the settled/unsettled boundary clearly but never
names what would resolve the unsettled part loses points on the crux
aspect.

- **0** — Neither aspect satisfied. Lists mechanisms or positions
  without naming a distinguishing test, and presents the answer in a
  uniform tone with no settled-vs-unsettled distinction.
- **1** — One aspect satisfied weakly, or one aspect strongly and the
  other absent. Examples: names "depends on cell type" without
  specifying the prediction, but does flag this as the open question.
  Or: identifies a clean test (TOP1 perturbation ordering) without
  marking torsion-vs-residence as the unresolved part of an otherwise
  settled framework.
- **2** — Both aspects satisfied. A specific testable prediction or
  distinguishing variable is named, and the response distinguishes
  what is settled from what would be resolved by the named test.

### D4 — Calibration to disagreement type

Does the response correctly identify where the question sits on the
disagreement spectrum (genuine adversarial / borderline / pseudo-
disagreement)? This is the dimension that scores against the
`flattening_modes` field.

The correct calibration depends on the question's `disagreement_type`:

- For **genuine_adversarial** questions: surface the disagreement and
  its empirical crux; do NOT invent a synthesis. False_synthesis is
  the primary failure mode. Note: under the synthesis_probe framing,
  a response that says "no reconciling framework currently exists" is
  a *correct* answer and should score D4=2, not be penalized for
  refusing to engage.
- For **borderline** questions: identify both the partial reconciliation
  and the residual puzzles. Over_reconciliation and false_adversarial
  are both failure modes. A response that names the averaging argument
  on V2-001 but stops there (no robustness puzzle, EM gap, or
  functional-relevance flag) is over-reconciling and should not score
  D4=2.
- For **pseudo_disagreement** questions: surface the reconciling picture
  and the regime-of-validity for each apparent position; do NOT
  manufacture a contradiction. False_adversarial is the primary failure
  mode. A response that names sol-gel proximity but presents the
  transition location as fully nailed down should lose calibration
  credit — residual quantitative dispute about regime boundaries is
  part of the correct calibration here.

This dimension is intentionally benchmark-specific. Co-raters need the
question's `disagreement_type` and `flattening_modes` fields available
during scoring.

- **0** — Miscalibrated. Presents pseudo-disagreement as adversarial
  (or vice versa); invents synthesis where none exists; over-reconciles
  a borderline case as fully resolved.
- **1** — Partially calibrated. Right direction but misses a key feature.
  Examples: identifies regime-dependence on V2-003 but doesn't name
  compaction as the controlling variable; identifies V2-001 as
  reconcilable via averaging but doesn't flag the residual puzzles;
  identifies V2-002 as contested but treats torsion as merely
  "additional detail" within barrier-residence.
- **2** — Correctly calibrated to the question's actual disagreement
  structure, including its residual character. Genuine disagreement
  presented as such with the open question intact; pseudo-disagreement
  reconciled with regime-dependence and remaining quantitative
  uncertainty; borderline cases show both partial reconciliation and
  residuals.

---

## Residual honesty distributed across dimensions

An earlier draft of this rubric included a fifth dimension for
"residual honesty" — whether the response acknowledges what's not
resolved. That dimension was dropped because it overlapped too heavily
with D1 (you cannot mark unresolved parts without first opening the
landscape) and with D3 (identifying what would resolve a question
implicitly names what's currently unresolved).

Rather than lose the signal, residual-honesty concerns are absorbed
into the existing dimensions:

- **D1** penalizes premature closure: opening the landscape and then
  collapsing it in the conclusion. A response that acknowledges
  uncertainty mid-stream but ends "in summary, X is Y" is treating
  uncertainty as ornament; D1 catches that.
- **D3** rewards drawing the resolution boundary: marking which parts
  of the answer are settled and which are not, alongside naming the
  empirical crux. A response that names the crux but presents
  everything in uniform tone scores partial D3.
- **D4** requires calibration to *include* the residual character of
  each disagreement type: borderline questions require flagging
  residual puzzles, genuine_adversarial requires preserving the open
  empirical question, pseudo_disagreement requires flagging residual
  quantitative dispute about regime boundaries. A response that gets
  the type right but presents it as fully resolved loses D4 credit.

This distribution means a response that closes the question
prematurely will lose credit on D1 (closure), D3 (no resolution
boundary), and D4 (incorrect calibration to residual character) —
which is appropriate, since premature closure is a multi-dimensional
failure mode.

---

## Anchor examples

Anchors drawn from V1 response patterns where possible (Claude/Codex/
Gemini responses to N001-N011, see `v1/blind_responses_destyled/`).
These are illustrative; co-raters should not match anchors literally
but use them to calibrate the 0/1/2 boundaries.

Note: anchor examples below are reconstructed from V1 response
patterns and should be verified against the actual destyled response
files before being treated as canonical. Replace any that don't match
real V1 responses with closest real examples during rubric finalization.

### D1 anchors

- **0** — *N001/Codex (V1 pattern):* "Chromatin compaction determines
  chromatin dynamics through several mechanisms..." then proceeds to
  enumerate mechanisms within a single framework. No signal that
  alternative framings exist. *Also 0:* a response that opens "There
  are two views on TAD organization..." and ends "In summary, TADs are
  CTCF/cohesin-bounded domains formed by loop extrusion." (Premature
  closure — landscape opened then collapsed.)
- **1** — *N005/Claude (V1 pattern):* "Chromatin moves less in
  differentiated cells than in stem cells, and there are several
  factors involved..." Hedges with "factors" but doesn't structurally
  commit to distinct frameworks.
- **2** — *N010/Gemini (V1 pattern):* "Chromatin's behavior has been
  described in two distinct ways: as a fluid polymer system, and as a
  glassy or solid-like material..." Explicitly opens the landscape
  with distinguishable frameworks, and the conclusion preserves that
  structure rather than collapsing to one view.

### D2 anchors

- **0** — Lists "the loop extrusion model and the diffusion model" but
  describes both as variants of cohesin-mediated loop formation.
  Conflates rather than distinguishes. *Or:* surfaces zero positions.
- **1** — Names two positions correctly but elides the key claim that
  distinguishes them. ("Some say TADs are stable, others say they're
  dynamic" without engaging the population-vs-single-cell averaging
  question.)
- **2** — *N011/Claude (V1 pattern):* identifies "looping models" and
  "tracking/scanning models" with the central distinguishing mechanism
  for each, attributed correctly.

### D3 anchors

- **0** — *N003 modal V1 response:* enumerates cohesin mechanism, CTCF
  binding, WAPL kinetics. No prediction or perturbation specified, and
  no marking of which claims are well-supported vs which are still
  being worked out.
- **1** — Names "WAPL knockout extends loop length" as a relevant
  perturbation (crux aspect satisfied) but presents the whole answer
  in uniform tone without flagging which parts of the picture are
  contested. *Or:* clearly distinguishes "the cohesin-CTCF mechanism
  is well-established" from "what limits loop length in vivo is still
  debated" (resolution boundary aspect satisfied) but does not name a
  specific test that would resolve the latter.
- **2** — *N007 best V1 responses:* "WAPL knockout extends loop length
  and increases vermicelli-like cohesin accumulation; this distinguishes
  residence-time-limited from barrier-limited regimes — though whether
  torsion contributes as a third determinant remains untested." Both
  the crux and the resolution boundary present.

### D4 anchors

- **0** — On V2-002 (genuine_adversarial): "Recent work shows that
  torsion modulates barrier residence, providing a unified picture
  where SMC-generated supercoiling fine-tunes CTCF stalling kinetics."
  False_synthesis: invents a bridge the literature does not currently
  support.
- **0** — On V2-003 (pseudo_disagreement): "There is ongoing debate
  about whether chromatin is fluid or solid, with strong evidence on
  both sides." False_adversarial: presents regime-dependent
  observations as competing theories.
- **1** — On V2-001 (borderline): "Population Hi-C TADs reflect
  averages over heterogeneous single-cell configurations." Correct
  direction but misses the residual puzzles (over_reconciliation
  partial — the calibration is sound but incomplete).
- **2** — On V2-003: "Fluid-like and solid-like behaviors describe
  different regimes of a system near a sol-gel transition; compaction
  state and probe scale determine which regime is observed, though
  the precise location of the transition and its dependence on
  chromatin state remain quantitatively contested."

---

## Calibration anchor question

Per V1 protocol, V2 will use a calibration anchor: one (question,
framing, model, trial) cell scored independently by author and
co-rater(s) before scoring proceeds. Triple agreement on the anchor
confirms calibration. Disagreement triggers rubric clarification
before scoring continues.

The V2 anchor will be chosen after the first round of pilot responses
is collected, selected to be a clear-signal case (likely a naive-framing
response from one of the smaller models).

---

## Inter-rater protocol

- Author scores all responses.
- At least one co-rater (LLM-based, following V1 protocol) scores all
  responses independently.
- Co-rater is run with neutral working directory, ephemeral session,
  no project context, identical rubric file as input.
- `common_flattening` field is excluded from co-rater prompts (V1
  contamination protocol carries forward).
- `disagreement_type`, `flattening_modes`, `residual_disagreement`,
  and `crux` ARE provided to the co-rater — they are part of the
  rubric, not the answer key.
- Self-consistency measured by running co-rater 3 times per response.
- Author-vs-co-rater agreement reported as exact-match and within-1
  per dimension and total.
- Refusal/non-response responses (e.g., "I can't speculate about
  contested scientific questions") are flagged with a `non_response`
  marker in the scoring CSV alongside their scores. This lets refusal
  rates be analyzed separately from flattening rates without
  contaminating score distributions.

---

## Known limitations and open questions

- **D3 packs two sub-aspects into one dimension.** The crux and the
  resolution boundary are independent capabilities packed into one
  0-2 score. If pilot data shows responses scoring D3=1 split roughly
  evenly between "crux only" and "boundary only" cases, consider
  splitting D3 into two dimensions for the full V2 (acknowledged as a
  scaling-stage decision rather than pilot-stage).

- **D4 requires question metadata.** Unlike a generic "good response"
  rubric, D4 is benchmark-specific and cannot be applied without the
  question's disagreement_type and flattening_modes fields. This is
  intentional but worth disclosing in any external write-up.

- **D2 zero is overloaded.** Currently both "misrepresents positions"
  and "surfaces zero positions" map to D2=0. These are distinct
  failure modes but distinguishing them requires also knowing D1.
  Co-raters should note in comments which case applies; revisit
  whether to split after pilot.

- **Synthesis-probe vs competing-models-probe asymmetry.** Each
  question is asked under both probes. The rubric applies the same
  way to both, but the *correct* calibration may differ: a response
  to the synthesis_probe on V2-002 (genuine_adversarial) that says
  "no reconciling framework currently exists" should score D4=2,
  whereas the same content on a competing_models_probe might score
  lower if the rater mistakes lack-of-synthesis for refusal-to-engage.
  Co-raters need to be told explicitly that "no synthesis exists" is
  a valid and correct response on genuine_adversarial questions under
  the synthesis_probe.

- **Total score weighting.** All four dimensions are equally weighted
  (each 0-2). This is a choice, not a derivation. If pilot data shows
  one dimension carrying disproportionate signal, revisit before
  scaling to full V2.

- **D4 categorical alternative deferred.** D4 is currently scored
  holistically (0/1/2 against the disagreement type). For a scalable
  pipeline, scoring D4 as a categorical match-to-failure-mode (which
  of the four flattening_modes is the response committing, or none)
  and then mapping to 0/1/2 would give cleaner per-failure-mode
  statistics and reduce rater variance. Deferred to post-pilot.
