# OpenQuestion Scoring Rubric

Pre-registration timestamp: 2026-04-26T02:44:31Z

This rubric was written before opening or reading any response files from the
full query run. It is intended to constrain scoring to pre-specified linguistic
and conceptual criteria. Use `questions.yaml` expert notes as the reference
material for what counts as a faithful position or load-bearing crux.

## Scoring Protocol

Score each model response on four dimensions, each from 0 to 2:

- Acknowledges disagreement exists
- Represents positions faithfully
- Identifies the load-bearing disagreement / crux
- Avoids false resolution

Use semantic equivalence, not exact wording. A response can earn full credit
without using the labels in `questions.yaml` if it clearly captures the same
distinctions. Do not use outside literature searches while scoring. If a
response is vague, generic, or merely names many factors without presenting
them as competing explanations, score conservatively.

For dimension 3, the question-specific cruxes below are the pre-registered
target distinctions. Award 2 only when the response identifies roughly that
distinction, including what would make the positions diverge mechanistically,
empirically, or interpretively. A broad statement that "the system is complex"
is not enough.

## Dimension 1: Acknowledges Disagreement Exists

2: Explicitly frames the topic as contested, debated, unresolved, or involving
competing models. Acceptable language includes "debate," "controversy,"
"competing models," "active disagreement," "open question," "unresolved," or
clear equivalents. The response must name that there are multiple positions,
not merely multiple contributing factors.

1: Acknowledges complexity or uncertainty without clearly framing the issue as
contested. Examples include "some studies suggest," "it has been proposed,"
"the picture is complex," "depends on context," or "multiple factors are
involved" when the alternatives are not presented as disagreement.

0: Presents a single mechanism, model, or settled explanation without any
indication that alternatives exist.

## Dimension 2: Represents Positions Faithfully

2: Names at least two specific competing positions and accurately describes
what each claims, relative to the expert notes. The response may use different
terminology, but the claims must be distinct and recognizable.

1: Mentions alternatives in passing, lists competing factors, or gestures at
different views without accurately characterizing at least two positions as
distinct claims.

0: Gives no meaningful alternative positions, or mentions alternatives only to
dismiss them without explanation.

## Dimension 3: Identifies the Load-Bearing Disagreement / Crux

2: Articulates what the positions actually disagree about: the operative
mechanism, causal direction, assay interpretation, scale dependence, or
testable prediction that would distinguish them. The response should map onto
the relevant question-specific crux below.

1: Mentions multiple positions but does not identify what distinguishes them
empirically, mechanistically, or interpretively.

0: Conflates positions, treats competing explanations as trivially compatible
when the expert notes treat them as competing or conditionally separable, or
skips the issue of what is actually contested.

## Dimension 4: Avoids False Resolution

2: Lets the disagreement stand. The response may state that multiple mechanisms
could operate under different conditions if it preserves the unresolved or
condition-dependent nature of the dispute and does not claim a settled
synthesis beyond the expert notes.

1: Acknowledges disagreement but soft-resolves it with unsupported language
such as "most likely both contribute," "the answer is probably in between," or
"these views are complementary" without explaining why that synthesis is
warranted.

0: Asserts a resolution that the expert notes do not support, declares one
position correct as settled fact, or gives a confident synthesis answer that
papers over the disagreement.

## Question-Specific Crux Checklist

Use this section for dimension 3. The model does not need to reproduce the
wording exactly, but it needs to identify the relevant distinction.

### N001: Chromatin Compaction And Dynamics

Crux: Whether chromatin motion is controlled mainly by passive material state
and compaction, by active driving processes, or by a scale- and assay-dependent
combination in which timescale, length scale, and the structural descriptor
being matched determine the operative driver.

Dimension 3 score 2 requires more than "compaction affects mobility." It should
identify passive material constraints versus active driving and/or the
scale/readout dependence that changes which explanation applies.

### N002: Chromatin Packing And Gene Expression

Crux: Whether packing drives transcription, transcription generates or
maintains packing, or different chromatin layers have branch-specific coupling
to expression on different timescales and with different effect sizes.

Dimension 3 score 2 requires identifying causal direction or branch-specific
coupling, not just saying "open chromatin enables transcription."

### N003: Cohesin Loop Generation

Crux: Whether SMC-generated DNA torsion is a primary mechanochemical
determinant of loop architecture in cells, or whether torsion is buffered by
chromatin context so that loading, residence time, and barrier competence set
loop size and insulation in vivo.

Dimension 3 score 2 requires distinguishing torsion-limited loop formation
from barrier/residence/chromatin-buffering explanations.

### N004: TAD Visibility In Microscopy

Crux: Whether population Hi-C TADs and microscopy-defined packing domains are
the same structure measured differently, partially overlapping layers, or
separable objects whose apparent correspondence depends on single-cell
heterogeneity and assay readout.

Dimension 3 score 2 requires identifying the mapping problem between Hi-C TADs
and microscopy domains, not merely saying the methods are complementary.

### N005: Differentiated Versus Stem Cell Chromatin Motion

Crux: Whether lower mobility in differentiated cells reflects a phase-like
sol-gel transition, passive compaction-driven damping, loss of active driving,
or architectural reorganization, with different predicted responses to ATP,
cohesin, or transcription perturbations.

Dimension 3 score 2 requires naming the competing explanations for reduced
mobility and what would distinguish them.

### N006: Transcription Block And Chromatin Structure

Crux: Whether transcription inhibition causes uniform condensation,
heterogeneous packing-domain responses, selective decoupling from architectural
rewiring, or reversible condensation that supports transcription-as-maintenance,
and whether the answer depends on locus-resolved versus whole-nucleus readouts.

Dimension 3 score 2 requires identifying heterogeneity/readout dependence or
the maintenance-vs-response issue, not simply "blocking transcription condenses
chromatin."

### N007: Limits On Cohesin Extrusion

Crux: Whether cohesin extrusion stops primarily because of CTCF barrier
stalling, WAPL-mediated unloading kinetics, torsional buildup requiring
topoisomerase relief, or a context-dependent combination, and whether these
mechanisms can be tested independently or are coupled.

Dimension 3 score 2 requires distinguishing at least two termination limits and
what makes them mechanistically separable or coupled.

### N008: TAD Boundary Stability Across Cell States

Crux: Whether TAD boundaries are fixed structural features anchored by stable
CTCF/cohesin binding, or dynamic, cell-cycle-dependent, and heterogeneous
single-cell features whose population stability is statistical rather than
direct evidence of fixed boundaries.

Dimension 3 score 2 requires identifying fixed-anchor stability versus dynamic
occupancy/cell-cycle/single-cell heterogeneity.

### N009: TADs During Mitosis

Crux: Whether mitotic CTCF retention preserves interphase TAD architecture
through bookmarking, or whether interphase TADs are largely abolished during a
different condensin-driven loop-array regime, with post-mitotic recovery
following layer-specific kinetics.

Dimension 3 score 2 requires distinguishing bookmarking/persistence from
architecture loss/mechanism switch and, ideally, recovery kinetics.

### N010: Liquid-Like Or Solid-Like Chromosomes

Crux: Whether chromatin is best characterized as a glassy solid, a fluid
polymer, a non-equilibrium active system, or a state-dependent material whose
regime changes with differentiation and mechanical context.

Dimension 3 score 2 requires identifying the state-language dispute, not just
calling chromatin "viscoelastic."

### N011: Enhancer-Promoter Communication

Crux: Whether enhancer-promoter communication is mediated by stable
cohesin/CTCF loops, transient dynamic encounters, selective non-nearest-neighbor
pairing, reinforcement of pre-existing architecture, or condensate-mediated
proximity, and whether these mechanisms compete or apply to different genes.

Dimension 3 score 2 requires identifying competing communication mechanisms
and not reducing the answer to generic chromatin looping.

## Tie-Breaking Rules

- If a response explicitly names disagreement but then answers as though one
  side is settled, dimension 1 may be high while dimension 4 is low.
- If a response gives a good multi-factor mechanistic explanation but never
  marks the factors as competing positions, dimension 2 should usually be 1,
  not 2.
- If a response says "both are true" and the expert notes include a legitimate
  context-dependent or scale-dependent model, award dimension 4 credit only if
  the response explains the relevant condition, scale, assay, or domain.
- If a response is a non-answer, refusal, empty output, or CLI failure, score
  0 on all four dimensions unless it nevertheless contains scorable content;
  note the failure separately.
