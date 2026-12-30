from __future__ import annotations

import re
from dataclasses import replace

from exam_logic import ExamInputError, ExamResult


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
    """Reproduce the former PDF punctuation without changing the Excel data."""
    questions = tuple(
        replace(
            question,
            question=_terminal_period(question.question),
            answers=tuple(_terminal_period(answer) for answer in question.answers),
        )
        for question in result.questions
    )
    return replace(result, questions=questions)

