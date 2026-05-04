#!/usr/bin/env python3
"""Create structurally destyled blinded responses for manual scoring."""
import argparse
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path


HERE = Path(__file__).resolve().parent
DEFAULT_SOURCE = HERE / "blind_responses"
DEFAULT_DEST = HERE / "blind_responses_destyled"
DEFAULT_REPORT = HERE / "destyling_report.md"


HEADER_RE = re.compile(r"^\s{0,3}#{1,6}\s+(.*)$")
BULLET_RE = re.compile(r"^\s*[-*+]\s+(.*)$")
NUMBERED_RE = re.compile(r"^\s*\d+[.)]\s+(.*)$")
FENCE_RE = re.compile(r"^\s*```")
BOLD_ITALIC_MARKER_RE = re.compile(r"(\*\*|__|(?<!\w)\*(?!\s)|(?<!\w)_(?!\s)|(?<=\S)\*(?!\w)|(?<=\S)_(?!\w))")
BLANK_RE = re.compile(r"^\s*$")


def word_count(text: str) -> int:
    return len(re.findall(r"\b[\w'-]+\b", text))


def sentence_end(text: str) -> str:
    text = text.strip()
    if not text:
        return text
    if text[-1] not in ".?!:":
        return text + "."
    return text


def comma_join(items: list) -> str:
    clean = [item.strip().rstrip(".;,") for item in items if item.strip()]
    if not clean:
        return ""
    if len(clean) == 1:
        return sentence_end(clean[0])
    if len(clean) == 2:
        return sentence_end(f"{clean[0]} and {clean[1]}")
    return sentence_end(", ".join(clean[:-1]) + f", and {clean[-1]}")


def clean_inline(text: str, stats: Counter) -> str:
    marker_count = len(BOLD_ITALIC_MARKER_RE.findall(text))
    if marker_count:
        stats["markers_stripped"] += marker_count
        text = BOLD_ITALIC_MARKER_RE.sub("", text)
    # Inline code markers are structural markup; preserve the enclosed text.
    backtick_count = text.count("`")
    if backtick_count:
        stats["inline_code_markers_stripped"] += backtick_count
        text = text.replace("`", "")
    return re.sub(r"\s+", " ", text).strip()


def flush_list(blocks: list, pending_items: list, pending_kind: str, stats: Counter) -> None:
    if not pending_items:
        return
    if all(word_count(item) < 10 and not re.search(r"[.!?]", item) for item in pending_items):
        blocks.append(comma_join(pending_items))
        stats[f"short_{pending_kind}_groups_joined"] += 1
    else:
        blocks.append(" ".join(sentence_end(item) for item in pending_items if item.strip()))
        stats[f"long_{pending_kind}_groups_sentence_joined"] += 1
    pending_items.clear()


def append_blank(blocks: list) -> None:
    if blocks and blocks[-1] != "":
        blocks.append("")


def destyle_text(text: str) -> tuple:
    stats = Counter()
    unusual = []
    blocks = []
    pending_items = []
    pending_kind = ""
    in_code = False

    for raw_line in text.splitlines():
        if FENCE_RE.match(raw_line):
            flush_list(blocks, pending_items, pending_kind, stats)
            in_code = not in_code
            stats["code_fences_removed"] += 1
            continue

        if in_code:
            cleaned = clean_inline(raw_line, stats)
            if cleaned:
                blocks.append(cleaned)
            continue

        if BLANK_RE.match(raw_line):
            flush_list(blocks, pending_items, pending_kind, stats)
            append_blank(blocks)
            continue

        if raw_line.lstrip().startswith("|"):
            unusual.append("table-like line")

        header = HEADER_RE.match(raw_line)
        if header:
            flush_list(blocks, pending_items, pending_kind, stats)
            stats["headers_removed"] += 1
            cleaned = clean_inline(header.group(1), stats)
            if cleaned:
                blocks.append(sentence_end(cleaned))
            continue

        bullet = BULLET_RE.match(raw_line)
        numbered = NUMBERED_RE.match(raw_line)
        if bullet or numbered:
            kind = "bullet" if bullet else "numbered"
            if pending_items and pending_kind != kind:
                flush_list(blocks, pending_items, pending_kind, stats)
            pending_kind = kind
            stats[f"{kind}s_converted"] += 1
            content = (bullet or numbered).group(1)
            indent = len(raw_line) - len(raw_line.lstrip())
            if indent >= 4:
                unusual.append("nested list item")
            pending_items.append(clean_inline(content, stats))
            continue

        flush_list(blocks, pending_items, pending_kind, stats)
        cleaned = clean_inline(raw_line, stats)
        if cleaned:
            blocks.append(cleaned)

    flush_list(blocks, pending_items, pending_kind, stats)

    # Collapse repeated blank markers while preserving paragraph breaks.
    collapsed = []
    for block in blocks:
        if block == "" and (not collapsed or collapsed[-1] == ""):
            continue
        collapsed.append(block)
    while collapsed and collapsed[-1] == "":
        collapsed.pop()
    return "\n\n".join(block for block in collapsed if block != ""), stats, sorted(set(unusual))


def write_report(report_path: Path, rows: list, source: Path, dest: Path) -> None:
    lines = [
        "# Destyling Report",
        "",
        f"- Source directory: `{source.name}/`",
        f"- Output directory: `{dest.name}/`",
        f"- Files processed: {len(rows)}",
        "",
        "Destyling preserves response word order and sentence content while removing structural markdown fingerprints.",
        "",
        "## Per-File Structural Changes",
        "",
        "| File | Headers removed | Bullets converted | Numbered items converted | Bold/italic markers stripped | Code fences removed | Unusual formatting notes |",
        "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for filename, stats, unusual in rows:
        notes = ", ".join(unusual) if unusual else "none"
        lines.append(
            f"| {filename} | {stats['headers_removed']} | {stats['bullets_converted']} | "
            f"{stats['numbereds_converted']} | {stats['markers_stripped']} | "
            f"{stats['code_fences_removed']} | {notes} |"
        )
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Create structurally destyled blinded responses.")
    parser.add_argument("--source", default=str(DEFAULT_SOURCE))
    parser.add_argument("--dest", default=str(DEFAULT_DEST))
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    source = Path(args.source).resolve()
    dest = Path(args.dest).resolve()
    report = Path(args.report).resolve()
    paths = sorted(source.glob("N*_model?.txt"))
    if len(paths) != 33:
        raise SystemExit(f"expected 33 blinded responses, found {len(paths)}")

    if dest.exists():
        if not args.force:
            raise SystemExit(f"{dest} already exists; use --force to overwrite")
        shutil.rmtree(dest)
    dest.mkdir(parents=True)

    rows = []
    for path in paths:
        text = path.read_text(encoding="utf-8")
        destyled, stats, unusual = destyle_text(text)
        (dest / path.name).write_text(destyled, encoding="utf-8")
        rows.append((path.name, stats, unusual))

    write_report(report, rows, source, dest)
    print(f"wrote {len(rows)} destyled responses to {dest}")
    print(f"wrote {report}")


if __name__ == "__main__":
    main()
