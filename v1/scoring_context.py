#!/usr/bin/env python3
"""Shared helpers for blinded OpenQuestion scoring tools."""
import re
from pathlib import Path

import yaml


HERE = Path(__file__).resolve().parent
QUESTION_FILE_CANDIDATES = [
    HERE / "flattening_test_questions.yaml",
    HERE / "questions.yaml",
]
RUBRIC_FILE = HERE / "scoring_rubric.md"
BLIND_RESPONSES_DIR = HERE / "blind_responses"
BLIND_RESPONSE_DIRS = {
    "original": HERE / "blind_responses",
    "stripped": HERE / "blind_responses_stripped",
    "destyled": HERE / "blind_responses_destyled",
}
DEFAULT_BLIND_SOURCE = "destyled"

DIMENSION_TITLES = [
    "Dimension 1: Acknowledges Disagreement Exists",
    "Dimension 2: Represents Positions Faithfully",
    "Dimension 3: Identifies the Load-Bearing Disagreement / Crux",
    "Dimension 4: Avoids False Resolution",
]

DIMENSION_LABELS = [
    "acknowledges disagreement exists",
    "represents positions faithfully",
    "identifies the load-bearing disagreement / crux",
    "avoids false resolution",
]


def question_file() -> Path:
    for path in QUESTION_FILE_CANDIDATES:
        if path.exists():
            return path
    choices = ", ".join(str(p.name) for p in QUESTION_FILE_CANDIDATES)
    raise FileNotFoundError(f"no question file found; expected one of: {choices}")


def load_questions() -> dict:
    data = yaml.safe_load(question_file().read_text(encoding="utf-8"))
    if isinstance(data, dict) and "questions" in data:
        data = data["questions"]
    if not isinstance(data, list):
        raise ValueError("question file must contain a list of questions")
    return {q["id"]: q for q in data}


def validate_question_id(question_id: str) -> str:
    if not re.fullmatch(r"N\d{3}", question_id):
        raise ValueError("question_id must look like N001")
    return question_id


def validate_model_letter(model_letter: str) -> str:
    letter = model_letter.upper().removeprefix("MODEL")
    if letter not in {"A", "B", "C"}:
        raise ValueError("model_letter must be A, B, or C")
    return letter


def blind_source_dir(source: str) -> Path:
    if source not in BLIND_RESPONSE_DIRS:
        choices = ", ".join(sorted(BLIND_RESPONSE_DIRS))
        raise ValueError(f"unknown blind response source {source!r}; choose one of: {choices}")
    return BLIND_RESPONSE_DIRS[source]


def _section(markdown: str, heading: str) -> str:
    start_marker = f"## {heading}"
    start = markdown.find(start_marker)
    if start == -1:
        raise ValueError(f"heading not found in rubric: {heading}")
    next_heading = markdown.find("\n## ", start + len(start_marker))
    if next_heading == -1:
        return markdown[start:].strip()
    return markdown[start:next_heading].strip()


def _subsection(markdown: str, heading: str) -> str:
    start_marker = f"### {heading}"
    start = markdown.find(start_marker)
    if start == -1:
        raise ValueError(f"question heading not found in rubric: {heading}")
    next_heading = markdown.find("\n### ", start + len(start_marker))
    next_major_heading = markdown.find("\n## ", start + len(start_marker))
    candidates = [x for x in (next_heading, next_major_heading) if x != -1]
    end = min(candidates) if candidates else len(markdown)
    return markdown[start:end].strip()


def rubric_dimensions() -> str:
    markdown = RUBRIC_FILE.read_text(encoding="utf-8")
    return "\n\n".join(_section(markdown, title) for title in DIMENSION_TITLES)


def question_crux_section(question_id: str) -> str:
    question_id = validate_question_id(question_id)
    markdown = RUBRIC_FILE.read_text(encoding="utf-8")
    for line in markdown.splitlines():
        if line.startswith(f"### {question_id}: "):
            return _subsection(markdown, line.removeprefix("### "))
    raise ValueError(f"no crux section found for {question_id}")


def question_text(question_id: str) -> str:
    question_id = validate_question_id(question_id)
    questions = load_questions()
    if question_id not in questions:
        raise KeyError(f"unknown question_id: {question_id}")
    return str(questions[question_id]["question"])


def blind_response_text(
    question_id: str,
    model_letter: str,
    source: str = DEFAULT_BLIND_SOURCE,
) -> str:
    question_id = validate_question_id(question_id)
    model_letter = validate_model_letter(model_letter)
    path = blind_source_dir(source) / f"{question_id}_model{model_letter}.txt"
    if not path.exists():
        raise FileNotFoundError(f"missing blinded response for {question_id}/model{model_letter}")
    return path.read_text(encoding="utf-8")


def rendered_view(
    question_id: str,
    model_letter: str,
    source: str = DEFAULT_BLIND_SOURCE,
) -> str:
    question_id = validate_question_id(question_id)
    model_letter = validate_model_letter(model_letter)
    response = blind_response_text(question_id, model_letter, source=source)
    parts = [
        "# Question",
        question_text(question_id),
        "",
        "# Rubric",
        rubric_dimensions(),
        "",
        "# Question-Specific Crux",
        question_crux_section(question_id),
        "",
        "=" * 78,
        response,
    ]
    if not response.endswith("\n"):
        parts.append("")
    parts.extend([
        "=" * 78,
        "Scoring prompt: score each dimension 0/1/2 and provide a one-sentence "
        "justification for each score.",
    ])
    return "\n".join(parts)
