# Security Redactions

This file documents path redactions applied before public-release
commits. No API keys, credentials, tokens, or passwords were found.

## Redactions Applied

### 1. Local filesystem paths (`/Users/<user>/...`)

Absolute local development paths were replaced with relative paths or
`<project_root>` placeholders where preserving the methodological
meaning mattered.

Affected files include:

- `v1/blinding_key.json`
- `v1/contamination_audit.md`
- `v1/SECURITY_REDACTIONS.md`
- `v2/blinding_key.json`

### 2. Private repository commit hashes

V1 public-release preparation removed private development repository
commit hashes from release-facing documentation while preserving the
methodological descriptions those hashes referred to.

## Items Reviewed and Not Redacted

- Environment variable names such as `OPENAI_API_KEY` and
  `ANTHROPIC_API_KEY`: retained because they are standard variable
  names and no key values are present.
- `/tmp/...` and `/private/tmp/...` paths: retained where they refer
  to generic temporary directories and do not contain usernames.
- SHA-256 file integrity hashes: retained; these are content hashes
  used for verification, not credentials.
