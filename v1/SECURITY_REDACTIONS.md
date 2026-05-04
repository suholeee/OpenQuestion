# Security Redactions

This file documents path redactions applied before the initial public commit. No API keys, credentials, tokens, or passwords were found.

## Redactions Applied

### 1. Local filesystem paths (`/Users/<user>/...`)

Found in four locations:

**`blinding_key.json`** (2 instances)
- Fields `source_run_dir` and `output_dir` contained the absolute path to the original development environment.
- Replaced with relative paths (`./responses/run_2026-04-26T02-27-58Z` and `./blind_responses`).

**`contamination_audit.md`** (2 instances)
- Two inline references to the absolute project path, in the context of theoretical filesystem-read attack vectors.
- Replaced with `<project_root>` placeholder, which preserves the methodological meaning without exposing the path.

**`responses/run_2026-04-26T02-27-58Z.json`** (34 instances)
- The run manifest's `entry_dir` field and all 33 `entry_path` fields in the `entries[]` array contained the absolute path to the original run directory.
- Replaced with relative paths (`./responses/run_2026-04-26T02-27-58Z/...`).

**`responses/run_2026-04-26T02-27-58Z/*.json`** (33 files, 1 instance each)
- Each per-entry JSON contained an `entry_path` field with the absolute path to itself.
- Replaced with relative paths.

**Total redacted instances: 71 path strings across 36 files.**

### 2. Private repository commit hashes

`run_log.md` referenced commit hashes from the private development repository. These hashes have no meaning in the public repo (which starts from a clean commit zero) and could allow cross-referencing development history.

- Removed 14 commit hash references from `run_log.md` (Phase 4 commit order entries and the contamination audit commit pointer).
- Removed 3 git blob hash references from the Phase 2 pre-run repository state section.
- All commit *descriptions* (e.g., "Add destyled blinded responses to fix structural blinding leak") were preserved, as they document methodological decisions.

## Items Reviewed and Not Redacted

- `OPENAI_API_KEY` references in `cor_score.py` and `run_log.md`: these are standard environment variable names (code reads from the environment; no key value is present in any file).
- `/tmp/openquestion_run` and `/private/tmp/openquestion_run`: macOS temp directories; do not contain username.
- SHA-256 file integrity hashes: retained; these are content hashes used for pre-run verification, not credentials.
