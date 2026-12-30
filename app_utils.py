from __future__ import annotations

import re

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
