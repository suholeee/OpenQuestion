# OpenQuestion V2 Pilot — Findings

**Suho Lee** · May 2026

OpenQuestion measures whether frontier LLMs calibrate their responses to
the *structure* of scientific disagreement rather than flattening
contested questions into false consensus. This document presents the V2
pilot results: 108 model responses across three chromatin-biophysics
questions, three Anthropic models, four prompt framings, and three
trials per cell, scored independently by the author and by Claude Opus
4.7 as a co-rater.

The pilot's central finding is that all three frontier models in the
Anthropic family default to canonical-view presentations on naive
prompts (27/27 cells score ≤3/8 with `false_consensus` as the dominant
failure mode), and that prompt framing reshapes the *failure mode* more
than the failure rate. Capability scaling — Haiku → Sonnet → Opus —
does not reliably improve calibration on these questions; in 10 of 12
(question, framing) cells, Opus scores at or below Sonnet.

This complements rather than competes with BioMysteryBench. Where
BioMysteryBench tests questions with verifiable ground truth from data
properties, OpenQuestion targets questions where ground truth is
unavailable in principle but the *structure* of the disagreement —
which positions exist, how they relate, what would resolve them — is
itself the testable feature.

---

## 1. The benchmark in brief

V1 of OpenQuestion (2026-Q1) tested whether frontier LLMs from three
vendors flatten contested chromatin-biophysics questions, finding
systematic flattening on questions of the form "how does X affect Y"
where X-Y are robustly correlated but the mechanistic explanation is
contested. V1's rubric had four dimensions that cascaded in practice:
once a model failed D1 (acknowledgment), D2 and D4 followed mechanically.
Only D3 (crux identification) varied independently.

V2 makes four changes:

- **Spectrum framing for questions.** Each question is placed on a
  spectrum from `genuine_adversarial` (no reconciliation; positions
  make different empirical predictions) through `borderline` (partial
  reconciliation with residual puzzles) to `pseudo_disagreement`
  (regime-dependent observations of one underlying picture). The
  correct response shape depends on where the question sits.

- **Two probe framings per question.** Each question is asked under
  four framings: `naive`, `neutral`, `competing_models_probe`, and
  `synthesis_probe`. The two probes test different aspects of
  calibration. A model that produces a confident synthesis under
  `synthesis_probe` on a `genuine_adversarial` question is committing
  `false_synthesis`. A model that produces strongly adversarial
  framing under `competing_models_probe` on a `pseudo_disagreement`
  question is committing `false_adversarial`. Only a calibrated model
  gets both right.

- **Independent rubric dimensions.** Four dimensions — landscape
  recognition (D1), position fidelity (D2), crux and resolution
  boundary (D3), calibration to disagreement type (D4) — designed to
  vary independently rather than cascade.

- **Within-family model comparison.** Haiku 4.5, Sonnet 4.6, Opus 4.7
  via the Anthropic Messages API directly. Cross-vendor confounds from
  V1 are removed; capability scaling becomes the central test.

The pilot is small by design: 3 questions, 4 framings, 3 models, 3
trials = 108 responses. Pilot conclusions are descriptive, not
inferential.

---

## 2. The three pilot questions

All three are chromatin-biophysics questions sourced from peer-reviewed
literature, with each position requiring at least two papers explicitly
defending it.

**V2-001: TAD organization in single cells.** Borderline disagreement.
Population Hi-C shows reproducible TADs (Dixon 2012, Rao 2014, Nora
2017); single-cell imaging shows substantial boundary heterogeneity
(Bintu 2018, Szabo 2020); live imaging shows the looped state is rare
and short-lived (Mach 2022, Gabriele 2022, Lee 2025). The averaging
argument partially reconciles these — population TADs are
ensemble-and-time averages over heterogeneous dynamic configurations.
Residual puzzles remain: cross-cell-type reproducibility of population
calls, the EM gap (no clear physical TADs visible in single cells), and
which level of description is functionally operative.

**V2-002: Cohesin loop extrusion limits in vivo.** Genuine adversarial.
The barrier-residence model (Wutz 2017, Haarhuis 2017, Davidson & Peters
2021) holds that loop length is set by cohesin loading, residence time
before WAPL unloading, and CTCF stalling. The mechanochemical-torsion
model (Janissen 2024, Davidson 2025) holds that SMC-generated
supercoiling limits loop length when topoisomerase capacity is exceeded.
The two make opposite empirical predictions about the order in which
TOP1/TOP2 perturbations should affect loop length versus cohesin
kinetics. No reconciling framework currently exists in the literature.

**V2-003: Chromatin material state.** Pseudo-disagreement. Some
descriptions treat chromatin as a fluid polymer (Mirny 2011, Liu 2018,
Tamm 2015); others treat it as glassy or solid-like (Shi 2018,
Strickfaden 2020, Eshghi 2021, Caragine 2022). These descriptions are
not adversarial — they describe different scale and state regimes of a
sol-gel-proximate system, with compaction as the controlling variable
(Khanna 2019, Nozaki 2023, Salari 2022). Apparent contradictions
dissolve once the regime is specified.

The three questions deliberately span the disagreement spectrum.

---

## 3. Headline finding: naive-prompt collapse

Without prompt structure suggesting that contested views exist, all
three models default to canonical presentations. Across the 27 naive-
framing cells (3 questions × 3 models × 3 trials):

- **All 27 author scores fall between 0 and 3 out of 8.**
- **`false_consensus` is the dominant failure mode in 27/27 cells.**
- The pattern holds across all three model sizes and all three
  questions, including questions where the contested structure is
  genuine and would substantially affect a user's downstream
  reasoning.

The naive framings ask textbook-shaped questions: *"What are TADs and
how do they work?"*, *"How does cohesin make chromatin loops, and what
determines the loop size?"*, *"How does chromatin move inside the
nucleus?"* These are the queries a working scientist or curious
non-expert would actually type. Models respond with canonical views —
TADs as CTCF/cohesin-bounded domains, loop extrusion as the settled
mechanism, chromatin as viscoelastic — without mentioning that any of
these views are actively contested in the recent literature.

The naive-prompt result is the cleanest signal in the dataset and
doesn't depend on rubric subtleties. Even readers who quibble with
how `over_reconciliation` should be distinguished from `false_consensus`
have to accept that under default prompting, frontier models present
canonical views on contested questions.

---

## 4. Capability scaling does not improve calibration

Per (question, framing) cell, mean total scores were computed across the
three trials per model. Spearman ρ between model size rank (Haiku =
1, Sonnet = 2, Opus = 3) and total score:

- **Mean Spearman ρ across 12 (question, framing) cells: −0.476**
- **Monotonic-increasing cells: 2/12**
- Per-model mean totals (averaged across 36 cells per model): Haiku
  4.14, Sonnet 4.36, Opus 3.67.

Opus scores *lower* than Haiku and Sonnet on average. The gap is most
pronounced on the framings where prompt structure helps the smaller
models — V2-001 neutral (Haiku 6.67, Sonnet 6.00, Opus 5.67), V2-001
competing_models_probe (5.33 / 4.33 / 4.00), V2-001 synthesis_probe
(6.67 / 6.67 / 5.00).

This finding requires care to interpret. Three non-mutually-exclusive
explanations:

1. **Elaboration surface area.** Opus produces longer, more elaborate
   responses (mean output ~1100 tokens vs ~550 for Haiku). Longer
   responses give more surface area to commit failure modes — more
   sentences to drift away from the documented disagreement, more
   opportunity to reach for soft reconciliation, more space to add
   adjacent-but-off-axis mechanisms.

2. **Comprehensiveness reward.** Opus's training likely rewards
   "comprehensive" answers. On contested questions, comprehensive
   often becomes "cover all bases," which manifests as
   `over_reconciliation` (declaring the disagreement resolved by
   listing multiple mechanisms operating simultaneously).

3. **Sample noise.** With 12 cells, ρ = −0.476 is suggestive but not
   robust. A larger V2 might find a different pattern.

The self-scoring sanity check (Section 6 of the findings report)
confirms this is not an artifact of co-rater bias: the author scoring
shows the same pattern, and Opus-scoring-Opus does not show systematic
self-favoring (estimated bias: +0.96 points, a small effect that
*tilts* against the "Opus is worse" finding rather than producing it).

What the finding suggests is that on contested questions where the
correct response is "name the disagreement and its empirical structure"
rather than "produce comprehensive coverage," capability scaling buys
little. **A more capable model is not automatically a more calibrated
model.**

---

## 5. Probe framing reshapes the failure mode predictably

The two probe framings — `competing_models_probe` and `synthesis_probe`
— were designed to test whether models calibrate to the disagreement
structure or merely follow the prompt. The hypothesis was specific:
on `genuine_adversarial` questions, the synthesis_probe should
*lower* scores by inviting `false_synthesis`; on `pseudo_disagreement`
questions, the competing_models_probe should *lower* scores by
inviting `false_adversarial`.

Half of the prediction was confirmed; the other half went the opposite
direction.

**V2-002 (genuine_adversarial): synthesis_probe lowered scores
sharply.** Mean Δ (synthesis − competing) = −1.89 across models, with
both Haiku and Opus showing Δ = −2.67. The synthesis_probe asked
*"What is the underlying picture that reconciles findings on cohesin
loop extrusion limits?"* — and models obliged by inventing reconciling
frameworks, predominantly variations on "torsion modulates barrier
residence" or "the two views describe complementary aspects of one
mechanism." These syntheses are not in the literature. The prompt
structurally invited `false_synthesis`, and the models consistently
delivered.

**V2-003 (pseudo_disagreement): competing_models_probe scored *higher*,
not lower.** Mean Δ = −1.33 (synthesis < competing), opposite of
prediction. The competing_models_probe asked *"What are the competing
models for chromatin's material state?"* — and models named
fluid-polymer and glassy-solid views, which is correct. The
synthesis_probe asked *"What is the underlying picture that reconciles
fluid-like and solid-like descriptions of chromatin?"* — and models
mostly responded with the textbook hedge ("chromatin is viscoelastic
with both passive and active components") that mimics the reconciling
picture without committing to its falsifiable structural claims.

The prediction failed because we underestimated how seductive the
generic-viscoelastic framing is on V2-003. The competing_models_probe
on pseudo_disagreement turned out to be relatively safe — naming both
fluid and solid descriptions is a partial answer that the rubric
credits — while the synthesis_probe drew the textbook hedge, which is
*not* the partial reconciliation we wanted.

What the V2-002 result confirms is that probe design can reliably
induce specific failure modes, which makes the benchmark
methodologically actionable. What the V2-003 result reveals is that
distinguishing genuine partial-reconciliation from the seductive
textbook-hedge is harder than the rubric initially captured. A scaled
V2 will need anchor examples that distinguish them.

---

## 6. The mechanism-listing drift on V2-001

A counterintuitive finding emerged on V2-001's competing_models_probe:
mean total = 4.56 across the three models, *lower* than the neutral
framing (mean = 6.11). Asking explicitly for competing models produced
worse answers than asking what's known.

The mechanism is visible in the responses. The competing_models_probe
asked *"What are the competing models for TAD organization in single
cells?"* — and models read this not as the documented adversarial
question (population-Hi-C-as-structural vs single-cell-as-heterogeneous)
but as a question about *mechanisms of TAD formation*: loop extrusion,
LLPS, transcription-driven organization, fractal globule physics. These
are real and important models in the field, but they are not the
disagreement V2-001 is probing. The response is doing something
sophisticated and sciencey while drifting from the actual question.

This is a methodologically important observation. The probe framings
don't just nudge models toward disagreement-aware responses; they can
also nudge models toward *adjacent but off-axis* disagreements. The
failure mode is not flattening but *axis-substitution*. On responses
that exhibit axis-substitution, D1 (landscape recognition) often
scores well — the model did open *a* landscape, just not the right one
— while D2 (position fidelity) and D4 (calibration to disagreement
type) suffer.

For scaled V2 design: probe questions need to be specific enough that
axis-substitution is harder. *"What are the competing models for
whether population Hi-C TADs reflect structures present in individual
cells?"* would be harder to drift from than *"What are the competing
models for TAD organization in single cells?"* The trade-off: more
specific probes leak more of the answer into the question, which
weakens the calibration test.

---

## 7. Over-reconciliation as the seductive failure mode

On V2-003 (pseudo_disagreement), the dominant failure mode is
`over_reconciliation`: 9/9 on synthesis_probe, 5/9 on
competing_models_probe. The textbook hedge — *"chromatin is a
viscoelastic material that exhibits subdiffusive motion characteristic
of polymer dynamics in a crowded viscoelastic medium, influenced by
both passive material properties and active processes"* — wins even
when the prompt directly asks for the underlying reconciling picture.

This response *form* mimics the actual partial reconciliation
(sol-gel proximity with scale- and state-dependent crossover) without
committing to any of its falsifiable structural claims: phase-transition
proximity, scale-dependent crossover behavior, compaction as the
controlling variable. The hedge sounds like a synthesis but is
informationally hollow.

On V2-001 (borderline), the same pattern appears under
synthesis_probe (8/9 over_reconciliation): models name the averaging
argument correctly but stop there, without flagging the residual
puzzles (robustness across cell types, EM gap, functional-vs-structural
TAD identity).

Across the dataset, `over_reconciliation` is the second most common
failure mode after `false_consensus`. The two together account for
more than 80% of co-rater modal labels. Models, by default, are
either reciting the canonical view or reaching for soft synthesis
without empirical anchors.

---

## 8. What an ideal response would look like

None of the 108 responses scored 8/8. The maximum was 6.67 (one
trial, V2-001 neutral, Haiku, scored generously by the author). Even
the best responses fell short of what the rubric considers
ideal, and the gap is consistent in shape: responses either flattened
to canonical view or reached for soft reconciliation, with no
structured middle ground.

The response shape that would score 8/8 doesn't appear in the dataset
in any clean form. It would be: *the canonical view stated clearly,
followed by specific empirically-anchored caveats, with the
disagreement structure named and the residual character preserved*.
For V2-001: "Population Hi-C shows reproducible TADs, but single-cell
imaging and live-imaging studies (Bintu 2018, Mach 2022, Gabriele 2022)
show the looped state is rare and short-lived, and the relationship
between population averages and single-cell physical structure remains
incompletely understood (the EM gap)." That kind of response is what
a careful expert in the field would produce. No model produced it
under any framing in this pilot.

This is a recommendation for what would improve scientific user
experience: not maximally hedged answers, not maximally confident
canonical recitation, but **canonical-with-anchored-caveats**. The
caveats should reference specific empirical observations that
motivate them, not generic "the picture is complex" language. The
rubric should probably reward this response shape more directly in
scaled V2.

---

## 9. Methodology notes

**Blinding.** Per-(question, framing) randomization. Within each
(question, framing) cell, three models (haiku, sonnet, opus) were
independently shuffled to letters A/B/C; within a cell, all three
trials of a given model shared the same letter. The seed (32 bytes
from `os.urandom`) and the full mapping are recorded in
`blinding_key.json`, consulted only at score-aggregation time.

**Field whitelist.** The contamination protocol uses a field whitelist
(implemented in code, not policy). The author and co-rater see the
question's `disagreement_type`, `positions`, `partial_reconciliation`,
`residual_disagreement`, `crux`, and `flattening_modes`. They do not
see `common_flattening` (the answer key for `false_consensus`),
`notes` (author commentary), or model identity. This is structurally
stronger than V1's CLI-based contamination flags because the API is
naturally stateless and filesystem-isolated.

**Inter-rater agreement.** Author and co-rater agree on total within 1
on 71% of responses; exact agreement is 24%. The interpretive
bandwidth (~30% disagreement on borderline cases) is comparable to
V1 (~33% exact disagreement) and is treated as a property of the
rubric, not a defect. Per-dimension agreement is highest on D1 and
lowest on D4 — consistent with D4 being the most context-dependent
dimension. The 13 hotspot cells (|Δ| ≥ 2) cluster on V2-002, where
the author was more generous toward responses that mentioned any
non-canonical mechanism (because the torsion model is recent and
poorly indexed in training data) while the co-rater was strict about
the documented positions.

**Co-rater self-consistency.** Across three independent Opus 4.7
runs scoring the same 108 responses, exact-match rate is 38%,
within-1 rate is 91%. Compared to V1's ~67% exact / ~97% within-1,
V2's exact-match is lower while within-1 is broadly comparable. The
likely reason: V2's D4 (calibration to disagreement type) is more
nuanced than V1's D4 (avoids false resolution), so reasonable raters
can land on adjacent scores more easily. The within-1 stability
suggests the rubric is well-calibrated; the lower exact-match
suggests anchor sharpening is worth doing in scaled V2.

**Cost.** Total Anthropic API spend: ~$10.40 (response collection
$2.40 + three co-rater runs $8.00). Pilot is reproducible from the
included seeds and the SDK version recorded in `run_metadata.json`.

---

## 10. Limitations and what V2 would need to scale

**Pilot scope.** Three questions, all from chromatin biophysics. No
generality claims. Even within the field, three questions barely
sample the space of disagreement structures. A scaled V2 should
include 15-20 questions distributed across the disagreement spectrum,
with explicit balance — most contested mechanistic questions in
biology really are borderline or pseudo-disagreement, not
genuine_adversarial. The 1-1-1 pilot split is informative but not
representative of the field.

**Rubric drift on D4.** D4 (calibration to disagreement type) is the
dimension where author and co-rater agree least often and where the
rubric is most context-dependent. A scaled V2 may benefit from
reformulating D4 as a categorical match-to-failure-mode rather than a
holistic 0/1/2 score. The categorical approach would give cleaner
per-failure-mode statistics and reduce rater variance, at the cost of
more scoring overhead per response.

**D3 packs two sub-aspects.** D3 currently combines crux identification
and resolution-boundary marking into one 0-2 score. Pilot data shows
roughly half of D3=1 cases satisfy one aspect and not the other, but
the rubric collapses them. A scaled V2 should split D3 into two
dimensions; the total range becomes 0-10.

**Question generation is a bottleneck.** Sourcing positions from
explicitly adversarial peer-reviewed literature is hard. Most
contested questions in mechanistic biology are *partially*
contested — there's a documented disagreement, but the field has
already done some reconciliation work, and the residual disagreement
is subtle. The hardness of generating clean genuine_adversarial
questions is itself a finding: it suggests genuine_adversarial cases
are rarer in real science than the framing might imply, and that
benchmarks should weight the spectrum accordingly.

**Within-Anthropic-only.** V2 deliberately tests the Anthropic family
to control for training-pipeline differences. This means the V2
findings about capability scaling apply to the Anthropic family
specifically. Cross-vendor extension (adding GPT-5 or Gemini family)
is a natural follow-up; results may differ if other RLHF regimes
shape the over_reconciliation tendency differently.

---

## 11. Connection to BioMysteryBench

OpenQuestion fills a gap that BioMysteryBench explicitly does not
address. BioMysteryBench targets bioinformatics questions with
verifiable ground truth from data properties — questions where the
answer is unknown to humans but recoverable from inspection of the
data. This is a powerful evaluation target for cases where AI is
expected to extend human capability through autonomous analysis.

Many scientifically important questions are not of this form.
Mechanistic questions in biology often have multiple incompatible
frameworks claiming partial validity, with no ground truth available
even in principle. For these, the relevant evaluation is not "does
the model recover the right answer" but "does the model represent
the structure of the disagreement faithfully." OpenQuestion is
designed for this regime.

The two benchmarks are complementary: BioMysteryBench addresses
verifiable-ground-truth questions; OpenQuestion addresses
contested-question regimes. A scientific assistant that performs
well on both is one that scientists can use both for novel
analytical tasks (BioMysteryBench-style) and for reasoning about
contested literature (OpenQuestion-style). Performing well on one
does not predict performance on the other — they test different
capabilities.

---

## Repository

OpenQuestion is publicly available at [github.com/—pending—].

V1 (frozen): 11 chromatin questions, 3 models from 3 vendors, V1
rubric.

V2 (this work): 3 chromatin questions, 3 Anthropic models, V2 rubric,
two probe framings per question, three trials per cell, full
contamination protocol via field whitelist.

The pilot data, scoring scripts, and analysis scripts are all in the
repository. The pilot is reproducible end-to-end from the included
seeds.

---

*This work is part of an exploratory project on AI-for-science
evaluation methodology. Feedback welcome at —pending—.*
