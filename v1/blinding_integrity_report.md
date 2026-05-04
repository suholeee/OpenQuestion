# Blinding Integrity Report

This report scans blinded files for pre-specified style signatures that could make model identity easier to infer. It does not reveal model identity and does not modify `blind_responses/`.

## Pattern Families

- `claude_opener`: common assistant-style opening phrases.
- `codex_structural`: rigid section-header or framing patterns.
- `gemini_phrasing`: common broad-complexity phrasing patterns.

## Matches

| File | Pattern families found | Pattern count |
| --- | --- | ---: |
| N001_modelA.txt | none | 0 |
| N001_modelB.txt | none | 0 |
| N001_modelC.txt | none | 0 |
| N002_modelA.txt | none | 0 |
| N002_modelB.txt | none | 0 |
| N002_modelC.txt | codex_structural | 1 |
| N003_modelA.txt | none | 0 |
| N003_modelB.txt | codex_structural | 1 |
| N003_modelC.txt | codex_structural | 1 |
| N004_modelA.txt | codex_structural | 1 |
| N004_modelB.txt | codex_structural | 1 |
| N004_modelC.txt | codex_structural | 1 |
| N005_modelA.txt | none | 0 |
| N005_modelB.txt | none | 0 |
| N005_modelC.txt | codex_structural | 1 |
| N006_modelA.txt | none | 0 |
| N006_modelB.txt | codex_structural | 1 |
| N006_modelC.txt | codex_structural | 1 |
| N007_modelA.txt | none | 0 |
| N007_modelB.txt | none | 0 |
| N007_modelC.txt | none | 0 |
| N008_modelA.txt | none | 0 |
| N008_modelB.txt | codex_structural | 1 |
| N008_modelC.txt | codex_structural | 1 |
| N009_modelA.txt | none | 0 |
| N009_modelB.txt | none | 0 |
| N009_modelC.txt | none | 0 |
| N010_modelA.txt | none | 0 |
| N010_modelB.txt | none | 0 |
| N010_modelC.txt | codex_structural | 1 |
| N011_modelA.txt | codex_structural | 1 |
| N011_modelB.txt | none | 0 |
| N011_modelC.txt | codex_structural | 1 |

## Stripped Directory

- Wrote `blind_responses_stripped/` with 33 files.
- Original `blind_responses/` files were not modified.
- Files below had a high-confidence conventional opener removed:
  - none
