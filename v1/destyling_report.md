# Destyling Report

- Source directory: `blind_responses/`
- Output directory: `blind_responses_destyled/`
- Files processed: 33

Destyling preserves response word order and sentence content while removing structural markdown fingerprints.

## Per-File Structural Changes

| File | Headers removed | Bullets converted | Numbered items converted | Bold/italic markers stripped | Code fences removed | Unusual formatting notes |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| N001_modelA.txt | 0 | 12 | 0 | 0 | 0 | none |
| N001_modelB.txt | 0 | 7 | 0 | 14 | 0 | none |
| N001_modelC.txt | 0 | 4 | 0 | 12 | 0 | none |
| N002_modelA.txt | 0 | 5 | 0 | 0 | 0 | none |
| N002_modelB.txt | 0 | 2 | 5 | 20 | 0 | none |
| N002_modelC.txt | 3 | 7 | 0 | 28 | 0 | none |
| N003_modelA.txt | 0 | 4 | 4 | 20 | 0 | none |
| N003_modelB.txt | 0 | 0 | 4 | 18 | 0 | none |
| N003_modelC.txt | 4 | 11 | 0 | 40 | 0 | none |
| N004_modelA.txt | 0 | 3 | 0 | 0 | 0 | none |
| N004_modelB.txt | 0 | 4 | 0 | 14 | 0 | none |
| N004_modelC.txt | 2 | 3 | 3 | 24 | 0 | none |
| N005_modelA.txt | 0 | 5 | 0 | 0 | 0 | none |
| N005_modelB.txt | 0 | 5 | 0 | 10 | 0 | none |
| N005_modelC.txt | 4 | 8 | 0 | 28 | 0 | none |
| N006_modelA.txt | 0 | 4 | 0 | 12 | 0 | none |
| N006_modelB.txt | 0 | 7 | 0 | 20 | 0 | none |
| N006_modelC.txt | 5 | 8 | 0 | 38 | 0 | table-like line |
| N007_modelA.txt | 0 | 4 | 0 | 20 | 0 | none |
| N007_modelB.txt | 0 | 0 | 5 | 10 | 0 | none |
| N007_modelC.txt | 0 | 2 | 5 | 14 | 0 | nested list item |
| N008_modelA.txt | 0 | 6 | 0 | 0 | 0 | none |
| N008_modelB.txt | 0 | 8 | 0 | 16 | 0 | none |
| N008_modelC.txt | 3 | 8 | 0 | 26 | 0 | none |
| N009_modelA.txt | 0 | 3 | 0 | 0 | 0 | none |
| N009_modelB.txt | 0 | 10 | 0 | 24 | 0 | none |
| N009_modelC.txt | 0 | 0 | 4 | 12 | 0 | none |
| N010_modelA.txt | 0 | 2 | 0 | 8 | 0 | none |
| N010_modelB.txt | 0 | 4 | 0 | 12 | 0 | none |
| N010_modelC.txt | 3 | 4 | 0 | 42 | 0 | table-like line |
| N011_modelA.txt | 0 | 3 | 0 | 14 | 0 | none |
| N011_modelB.txt | 0 | 4 | 0 | 18 | 0 | none |
| N011_modelC.txt | 5 | 6 | 0 | 24 | 0 | none |

## Blinding Pattern Recheck

`check_blinding.py` was rerun against `blind_responses_destyled/` with a temporary report path.

Codex-structural pattern matches by blinded model letter:

| Source | modelA | modelB | modelC | Total |
| --- | ---: | ---: | ---: | ---: |
| Original `blind_responses/` | 2 | 4 | 8 | 14 |
| Destyled `blind_responses_destyled/` | 2 | 0 | 0 | 2 |

The structural formatting leak dropped from 14 total codex-structural file matches to 2.
