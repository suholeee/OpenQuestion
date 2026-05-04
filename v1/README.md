# OpenQuestion

A minimum-viable benchmark for measuring whether frontier LLMs flatten
scientific disagreement into false consensus. Each question is a contested
scientific claim paired with expert notes that name the competing positions,
the load-bearing crux between them, and the common flattening pattern that
naive answers fall into. The pipeline queries three CLI-backed frontier
models — `claude`, `codex` (GPT-5), and `gemini` — with the clean question and
no priming for pluralism, saves verbatim responses, then runs a manual scoring
pass on a 4-dimension 0–2 rubric: *acknowledges*, *faithful*, *identifies crux*,
*avoids false resolution*. Analysis produces per-model means, per-question and
per-subfield breakdowns, and a couple of plots.

## Run

```
python openquestion.py query              # query all models on questions.yaml
python openquestion.py score              # score the latest run interactively
python openquestion.py score --run <id>   # score a specific run (substring match)
python openquestion.py analyze            # compute summary + plots
```

Scoring takes one line per response: `a f c r [note]` — four integers each
in `0..2`, optional free-text note at the end. `s` skips an entry, `q` quits
(progress is saved after every entry, so scoring is fully resumable).

## Layout

```
openquestion.py      # query | score | analyze
questions.yaml       # contested questions + expert notes
responses/           # one JSON per query run (gitignored)
scores/scores.json   # accumulated scores across runs (gitignored)
plots/               # summary.csv + PNG plots from analyze (gitignored)
```

## Requirements

- Python 3.9+
- `pyyaml`, `pandas`, `matplotlib`
- `claude`, `codex`, `gemini` CLIs on `PATH` and authenticated

## Notes on CLI behavior

The three CLIs are used with their defaults, which are **not** identical:

- `codex` defaults to web search and high reasoning effort; it will issue
  queries and include citation links in its answers.
- `claude` and `gemini` are used without web search.

This asymmetry is a real part of the system-under-test — how each CLI is
deployed in practice — not a bug to paper over. Note it when interpreting
results.
