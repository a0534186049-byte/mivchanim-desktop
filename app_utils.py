from __future__ import annotations

import re
from dataclasses import replace

from exam_logic import ExamInputError, ExamResult, format_hebrew_gematria


def _parse_integer_field(value: str, field_label: str, default: int) -> int:
    text = str(value or "").strip()
    if not text:
        return default
    if not text.isdecimal():
        raise ExamInputError(f"בשדה {field_label} יש להזין מספרים בלבד.")
    return int(text)


def _suggested_pdf_name(result: ExamResult) -> str:
    name = result.title + ((" – " + result.subtitle) if result.subtitle else "")
    name = re.sub(r'[\\/:*?"<>|]', "-", name).strip(" .-")
    return (name or "מבחן") + ".pdf"


class ExamApp:
    _suggested_pdf_name = staticmethod(_suggested_pdf_name)


def _terminal_period(text: str) -> str:
    value = (text or "").strip()
    if not value:
        return ""
    value = re.sub(r"[.!?…,:;]+$", "", value).rstrip()
    return value + "."


def _add_pdf_terminal_periods(result: ExamResult) -> ExamResult:
    """Apply the legacy PDF punctuation to a copy, without editing workbook data."""
    prepared_questions = []
    for question in result.questions:
        body = (question.question or "").strip()
        body = re.sub(r"[.!?…,:;]+$", "", body).rstrip()
        parts = [body]
        if question.question_type == "gapat":
            parts.append("[תוס׳]")
        if question.page_text:
            parts.append(f"({format_hebrew_gematria(question.page_text)})")
        rendered_question = _terminal_period(" ".join(part for part in parts if part))
        prepared_questions.append(
            replace(
                question,
                question=rendered_question,
                question_type="rashi",
                page_text="",
                answers=tuple(_terminal_period(answer) for answer in question.answers),
            )
        )
    return replace(result, questions=tuple(prepared_questions))
