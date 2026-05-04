#!/usr/bin/env python3
"""Scan blinded responses for obvious model-identifying style signatures."""
import re
import shutil
import argparse
from pathlib import Path


HERE = Path(__file__).resolve().parent
BLIND_DIR = HERE / "blind_responses"
STRIPPED_DIR = HERE / "blind_responses_stripped"
REPORT = HERE / "blinding_integrity_report.md"


PATTERNS = {
    "claude_opener": [
        r"\bI(?:'|’)d be happy to help\b",
        r"\bLet me explain\b",
        r"\bHere(?:'|’)s a thoughtful look\b",
        r"\bThis is a thoughtful question\b",
    ],
    "codex_structural": [
        r"(?m)^#+\s+",
        r"(?m)^\*\*[^*\n]+:\*\*",
        r"\bAt a simple level:\b",
        r"\bA useful way to frame\b",
        r"\bThe short answer is\b",
    ],
    "gemini_phrasing": [
        r"\bThis is a complex question\b",
        r"\bIt(?:'|’)s not simply\b",
        r"\bThe relationship is complex\b",
        r"\bCurrent understanding suggests\b",
        r"\bIt is important to distinguish\b",
    ],
}

HIGH_CONFIDENCE_OPENERS = [
    re.compile(r"^\s*I(?:'|’)d be happy to help[^.!?]*[.!?]\s*", re.IGNORECASE),
    re.compile(r"^\s*Let me explain[^.!?]*[.!?]\s*", re.IGNORECASE),
    re.compile(r"^\s*Here(?:'|’)s a thoughtful look[^.!?]*[.!?]\s*", re.IGNORECASE),
    re.compile(r"^\s*This is a thoughtful question[^.!?]*[.!?]\s*", re.IGNORECASE),
]


def scan_text(text: str) -> dict:
    matches = {}
    for family, patterns in PATTERNS.items():
        hits = []
        for pattern in patterns:
            if re.search(pattern, text, flags=re.IGNORECASE):
                hits.append(pattern)
        if hits:
            matches[family] = hits
    return matches


def strip_openers(text: str) -> tuple:
    stripped = text
    removed = []
    for opener in HIGH_CONFIDENCE_OPENERS:
        match = opener.match(stripped)
        if match:
            removed.append(opener.pattern)
            stripped = stripped[match.end():]
            break
    # Remove a second conventional setup sentence only after a first one was
    # removed, preserving untouched responses exactly.
    if removed:
        second = re.match(
            r"^\s*(?:In short|Briefly|At a high level)[^.!?]*[.!?]\s*",
            stripped,
            flags=re.IGNORECASE,
        )
        if second:
            removed.append("second conventional setup sentence")
            stripped = stripped[second.end():]
    return stripped, removed


def main() -> None:
    parser = argparse.ArgumentParser(description="Scan blinded responses for model-identifying patterns.")
    parser.add_argument("--source-dir", default=str(BLIND_DIR))
    parser.add_argument("--stripped-dir", default=str(STRIPPED_DIR))
    parser.add_argument("--report", default=str(REPORT))
    args = parser.parse_args()

    blind_dir = Path(args.source_dir).resolve()
    stripped_dir = Path(args.stripped_dir).resolve()
    report = Path(args.report).resolve()
    paths = sorted(blind_dir.glob("N*_model?.txt"))
    if len(paths) != 33:
        raise SystemExit(f"expected 33 blinded responses, found {len(paths)}")

    if stripped_dir.exists():
        shutil.rmtree(stripped_dir)
    stripped_dir.mkdir(parents=True)

    report_rows = []
    stripped_rows = []
    for path in paths:
        text = path.read_text(encoding="utf-8")
        matches = scan_text(text)
        stripped_text, removed = strip_openers(text)
        (stripped_dir / path.name).write_text(stripped_text, encoding="utf-8")
        report_rows.append((path.name, matches))
        if removed:
            stripped_rows.append((path.name, removed))

    lines = [
        "# Blinding Integrity Report",
        "",
        "This report scans blinded files for pre-specified style signatures that "
        "could make model identity easier to infer. It does not reveal model "
        f"identity and does not modify `{blind_dir.name}/`.",
        "",
        "## Pattern Families",
        "",
        "- `claude_opener`: common assistant-style opening phrases.",
        "- `codex_structural`: rigid section-header or framing patterns.",
        "- `gemini_phrasing`: common broad-complexity phrasing patterns.",
        "",
        "## Matches",
        "",
        "| File | Pattern families found | Pattern count |",
        "| --- | --- | ---: |",
    ]
    for filename, matches in report_rows:
        families = ", ".join(sorted(matches)) if matches else "none"
        count = sum(len(v) for v in matches.values())
        lines.append(f"| {filename} | {families} | {count} |")

    lines.extend([
        "",
        "## Stripped Directory",
        "",
        f"- Wrote `{stripped_dir.name}/` with {len(paths)} files.",
        f"- Original `{blind_dir.name}/` files were not modified.",
        "- Files below had a high-confidence conventional opener removed:",
    ])
    if stripped_rows:
        for filename, removed in stripped_rows:
            lines.append(f"  - {filename}: {len(removed)} opener segment(s)")
    else:
        lines.append("  - none")

    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {report.name}")
    print(f"wrote {stripped_dir.name}/")


if __name__ == "__main__":
    main()
