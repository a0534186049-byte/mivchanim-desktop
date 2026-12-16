from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import random
import re
from typing import Iterable, Sequence


_GEMATRIA = {
    "א": 1, "ב": 2, "ג": 3, "ד": 4, "ה": 5,
    "ו": 6, "ז": 7, "ח": 8, "ט": 9, "י": 10,
    "כ": 20, "ך": 20, "ל": 30, "מ": 40, "ם": 40,
    "נ": 50, "ן": 50, "ס": 60, "ע": 70, "פ": 80,
    "ף": 80, "צ": 90, "ץ": 90, "ק": 100, "ר": 200,
    "ש": 300, "ת": 400,
}
_UNITS = ["", "א", "ב", "ג", "ד", "ה", "ו", "ז", "ח", "ט"]
_TENS = ["", "י", "כ", "ל", "מ", "נ", "ס", "ע", "פ", "צ"]
_HUNDREDS = ["", "ק", "ר", "ש", "ת"]


class ExamInputError(ValueError):
    """An error that can be shown directly to the user in Hebrew."""


@dataclass(frozen=True, slots=True)
class Question:
    category: str
    page_text: str
    page_number: int
    question: str
    answers: tuple[str, ...]
    question_type: str
    source_row: int
    correct_answer: int | None = None


@dataclass(frozen=True, slots=True)
class ExamResult:
    category: str
    mode: str
    title: str
    subtitle: str
    questions: tuple[Question, ...]
    paper: str
    requested_question_count: int = 0
    missing_question_count: int = 0


def clean_text(value: object | None) -> str:
    if value is None:
        return ""
    return str(value).replace("\u200e", "").replace("\u200f", "").strip()


def parse_page_value(value: object | None) -> int | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            numeric = float(value)
            return int(numeric) if numeric.is_integer() and numeric > 0 else None
        except (TypeError, ValueError, OverflowError):
            return None
    text = clean_text(value).replace("׳", "'").replace("״", '"')
    text = text.replace("'", "").replace('"', "")
    if not text:
        return None
    if re.fullmatch(r"\d+(?:\.0+)?", text):
        try:
            return int(float(text))
        except ValueError:
            return None
    digits = re.sub(r"\D", "", text)
    if digits:
        try:
            return int(digits)
        except ValueError:
            return None
    letters = re.sub(r"[^א-ת]", "", text)
    if not letters:
        return None
    total = sum(_GEMATRIA.get(char, 0) for char in letters)
    return total or None


def format_hebrew_gematria(value: object | None) -> str:
    raw = clean_text(value)
    if not raw:
        return ""
    # A final dot/colon denotes the side of the daf and must remain at the end.
    suffix = raw[-1] if raw[-1] in ".:" else ""
    core = raw[:-1] if suffix else raw
    core = core.replace("׳", "'").replace("״", '"').replace("'", "").replace('"', "")
    if not core:
        return suffix
    if re.fullmatch(r"\d+(?:\.0+)?", core):
        return str(int(float(core))) + suffix
    letters = re.sub(r"[^א-ת]", "", core)
    if not letters:
        return raw
    marked = letters + "'" if len(letters) == 1 else letters[:-1] + '"' + letters[-1]
    return marked + suffix


def number_to_gematria(number: int) -> str:
    if number <= 0:
        return str(number)
    remainder = number
    output = ""
    while remainder >= 400:
        output += "ת"
        remainder -= 400
    if remainder >= 100:
        hundreds = min(remainder // 100, 4)
        output += _HUNDREDS[hundreds]
        remainder %= 100
    if remainder == 15:
        output += "טו"
    elif remainder == 16:
        output += "טז"
    else:
        if remainder >= 10:
            output += _TENS[remainder // 10]
            remainder %= 10
        if remainder:
            output += _UNITS[remainder]
    return format_hebrew_gematria(output)


def normalize_question_type(value: object | None) -> str:
    text = clean_text(value).lower()
    text = text.replace("׳", "'").replace("״", '"')
    text = re.sub(r"['\"/\\\s]", "", text)
    if text in {"רשי", "גרשי"}:
        return "rashi"
    if text == "גפת":
        return "gapat"
    return "unknown"


def _parse_bound(raw: str, label: str) -> int | None:
    if not raw.strip():
        return None
    value = parse_page_value(raw)
    if value is None:
        raise ExamInputError(f"הערך בשדה {label} אינו מספר דף או גימטריה תקינים.")
    return value


def _matches_range(page: int, lower: int | None, upper: int | None) -> bool:
    return (lower is None or page >= lower) and (upper is None or page <= upper)


def generate_exam(
    questions: Sequence[Question],
    *,
    category: str,
    mode: str,
    range1_from: str = "",
    range1_to: str = "",
    range2_from: str = "",
    range2_to: str = "",
    questions_per_page: int = 1,
    rashi_total_questions: int = 10,
    total_questions: int = 5,
    gapat_questions: int = 5,
    paper: str = "a4",
    rng: random.Random | None = None,
) -> ExamResult:
    rng = rng or random.Random()
    if paper not in {"a4", "a5"}:
        raise ExamInputError("יש לבחור גודל נייר A4 או A5.")
    if mode not in {"rashi", "gapat"}:
        raise ExamInputError("יש לבחור סוג מבחן תקין.")

    a_from = _parse_bound(range1_from, "טווח א׳ — מדף")
    a_to = _parse_bound(range1_to, "טווח א׳ — עד דף")
    b_from = _parse_bound(range2_from, "טווח ב׳ — מדף")
    b_to = _parse_bound(range2_to, "טווח ב׳ — עד דף")

    if a_from is not None and a_to is not None and a_from > a_to:
        raise ExamInputError("טווח א׳ הפוך: הדף הראשון גדול מהדף האחרון.")
    if b_from is not None and b_to is not None and b_from > b_to:
        raise ExamInputError("טווח ב׳ הפוך: הדף הראשון גדול מהדף האחרון.")

    has_a = a_from is not None or a_to is not None
    has_b = b_from is not None or b_to is not None

    if mode == "rashi":
        if not isinstance(rashi_total_questions, int) or not 1 <= rashi_total_questions <= 500:
            raise ExamInputError("יש להזין כמות שאלות במבחן רש״י בין 1 ל־500.")
    else:
        if not isinstance(total_questions, int) or not 1 <= total_questions <= 500:
            raise ExamInputError("יש להזין כמות שאלות כוללת בין 1 ל־500.")
        if not isinstance(gapat_questions, int) or not 0 <= gapat_questions <= total_questions:
            raise ExamInputError("כמות שאלות גפ״ת אינה תקינה או גדולה מהכמות הכוללת.")

    filtered: list[Question] = []
    for item in questions:
        if item.category != category:
            continue
        in_a = _matches_range(item.page_number, a_from, a_to) if has_a else False
        in_b = _matches_range(item.page_number, b_from, b_to) if has_b else False
        if (not has_a and not has_b) or in_a or in_b:
            filtered.append(item)

    if not filtered:
        raise ExamInputError("לא נמצאו שאלות בקטגוריה ובטווח הדפים שנבחרו.")

    selected: list[Question] = []
    requested_question_count = 0
    missing_question_count = 0
    if mode == "rashi":
        # Select the requested total from all matching Rashi questions, across all
        # pages in the chosen category/range. If fewer exist, use every available
        # question and report the shortage instead of failing the exam generation.
        rashi_pool = [item for item in filtered if item.question_type == "rashi"]
        if not rashi_pool:
            raise ExamInputError("לא נמצאו שאלות רש״י במסכת או בטווח הדפים שנבחר.")
        requested_question_count = rashi_total_questions
        rng.shuffle(rashi_pool)
        selected = rashi_pool[:rashi_total_questions]
        missing_question_count = max(0, rashi_total_questions - len(selected))
        title = f"מבחן {category}"
    else:
        rashi_pool = [q for q in filtered if q.question_type == "rashi"]
        gapat_pool = [q for q in filtered if q.question_type == "gapat"]
        wanted_rashi = total_questions - gapat_questions
        if len(rashi_pool) < wanted_rashi or len(gapat_pool) < gapat_questions:
            raise ExamInputError(
                "אין מספיק שאלות בטווח שנבחר. "
                f"נדרשות {wanted_rashi} שאלות רש״י ו־{gapat_questions} שאלות גפ״ת; "
                f"נמצאו {len(rashi_pool)} שאלות רש״י ו־{len(gapat_pool)} שאלות גפ״ת."
            )
        rng.shuffle(rashi_pool)
        rng.shuffle(gapat_pool)
        selected.extend(rashi_pool[:wanted_rashi])
        selected.extend(gapat_pool[:gapat_questions])
        title = f"מבחן {category}"
        requested_question_count = total_questions

    # Keep daf order stable, but reshuffle selected questions inside each daf
    # every time a test is generated. Selection above is also random, so alternate
    # questions from the same daf can replace one another on a new generation.
    by_page: dict[int, list[Question]] = defaultdict(list)
    for item in selected:
        by_page[item.page_number].append(item)

    selected_in_page_order: list[Question] = []
    for page_number in sorted(by_page):
        page_questions = by_page[page_number]
        rng.shuffle(page_questions)
        selected_in_page_order.extend(page_questions)
    selected = selected_in_page_order

    ranges: list[str] = []
    if range1_from.strip() or range1_to.strip():
        ranges.append(
            f"מדף {format_hebrew_gematria(range1_from)} עד דף {format_hebrew_gematria(range1_to)}"
        )
    if range2_from.strip() or range2_to.strip():
        ranges.append(
            f"מדף {format_hebrew_gematria(range2_from)} עד דף {format_hebrew_gematria(range2_to)}"
        )
    subtitle = " | ".join(ranges)
    return ExamResult(
        category=category,
        mode=mode,
        title=title,
        subtitle=subtitle,
        questions=tuple(selected),
        paper=paper,
        requested_question_count=requested_question_count,
        missing_question_count=missing_question_count,
    )
