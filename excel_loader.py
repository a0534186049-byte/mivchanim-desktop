from __future__ import annotations

from pathlib import Path
import re

from openpyxl import load_workbook

from exam_logic import Question, normalize_question_type, parse_page_value


class ExcelLoadError(ValueError):
    """A readable Excel-loading error suitable for the Hebrew UI."""


def _header_key(value: object | None) -> str:
    text = "" if value is None else str(value)
    text = text.replace("׳", "'").replace("״", '"')
    text = re.sub(r"[\s'\"/\\]", "", text).lower()
    return text


def _value(row: tuple, index: int | None) -> str:
    if index is None or index >= len(row) or row[index] is None:
        return ""
    return str(row[index]).strip()


def load_questions(path: str | Path) -> tuple[list[Question], list[str], str]:
    file_path = Path(path).expanduser()
    if file_path.name.startswith("~$"):
        raise ExcelLoadError("נבחר קובץ נעילה זמני של Excel. יש לבחור את קובץ השאלות המקורי.")
    if file_path.suffix.lower() != ".xlsx":
        raise ExcelLoadError("יש לבחור קובץ Excel בפורמט ‎.xlsx.")
    if not file_path.is_file():
        raise ExcelLoadError("קובץ Excel שנבחר אינו נמצא. יש לבחור את הקובץ מחדש.")
    # Excel creates a sibling lock file while the workbook is open. Respect it
    # instead of trying to read a workbook that may be changing.
    lock_file = file_path.with_name("~$" + file_path.name)
    if lock_file.exists():
        raise ExcelLoadError("קובץ Excel פתוח כעת בתוכנת Excel. יש לסגור אותו ולנסות שוב.")

    workbook = None
    try:
        workbook = load_workbook(file_path, read_only=True, data_only=True)
        sheet = workbook.active
        rows = sheet.iter_rows(values_only=True)
        try:
            header_row = next(rows)
        except StopIteration:
            raise ExcelLoadError("קובץ Excel ריק.")

        columns: dict[str, int] = {}
        for index, title in enumerate(header_row):
            if title is not None:
                columns[_header_key(title)] = index

        category_index = columns.get("קטגוריה", columns.get("מסכת"))
        page_index = columns.get("דף")
        question_index = columns.get("שאלה")
        type_index = next(
            (columns[key] for key in ("גרשיגפת", "גפתגרשי", "סוגשאלה", "סוג") if key in columns),
            None,
        )
        answer_indices = [columns.get(f"תשובה{i}") for i in range(1, 5)]
        correct_index = columns.get("תשובהנכונה")

        missing = []
        if category_index is None:
            missing.append("קטגוריה או מסכת")
        if page_index is None:
            missing.append("דף")
        if question_index is None:
            missing.append("שאלה")
        if type_index is None:
            missing.append("גרש״י/גפ״ת")
        if answer_indices[0] is None:
            missing.append("תשובה 1")
        if answer_indices[1] is None:
            missing.append("תשובה 2")
        if answer_indices[2] is None:
            missing.append("תשובה 3")
        if missing:
            raise ExcelLoadError("בקובץ חסרות העמודות הנדרשות: " + ", ".join(missing) + ".")

        questions: list[Question] = []
        skipped_invalid = 0
        for excel_row, row in enumerate(rows, start=2):
            category = _value(row, category_index)
            page_text = _value(row, page_index)
            question_text = _value(row, question_index)
            # Empty rows and rows without a page/question are excluded from the exam bank.
            if not category or not page_text or not question_text:
                continue
            page_number = parse_page_value(page_text)
            q_type = normalize_question_type(_value(row, type_index))
            if page_number is None or q_type == "unknown":
                skipped_invalid += 1
                continue
            # Preserve the four source slots so the printed answer numbers match
            # the Excel columns even when one of the middle cells is blank.
            answers = tuple(_value(row, idx) for idx in answer_indices)
            correct_raw = _value(row, correct_index)
            correct_answer = int(correct_raw) if correct_raw.isdigit() else None
            questions.append(
                Question(
                    category=category,
                    page_text=page_text,
                    page_number=page_number,
                    question=question_text,
                    answers=answers,
                    question_type=q_type,
                    source_row=excel_row,
                    correct_answer=correct_answer,
                )
            )

        if not questions:
            raise ExcelLoadError("לא נמצאו שאלות תקינות בקובץ Excel. יש לבדוק את הכותרות ואת הנתונים.")
        categories = sorted({question.category for question in questions})
        message = f"נטענו {len(questions)} שאלות בהצלחה."
        if skipped_invalid:
            message += f" דולגו {skipped_invalid} שורות עם סוג שאלה או מספר דף לא תקינים."
        return questions, categories, message

    except ExcelLoadError:
        raise
    except PermissionError as exc:
        raise ExcelLoadError("אין אפשרות לקרוא את קובץ Excel. יש לסגור אותו ולנסות שוב.") from exc
    except OSError as exc:
        raise ExcelLoadError("קובץ Excel אינו נגיש או נעול. יש לסגור אותו ולנסות שוב.") from exc
    except Exception as exc:
        raise ExcelLoadError(f"לא ניתן לקרוא את קובץ Excel. ייתכן שהוא פגום או בפורמט לא מתאים.\nפרטים: {exc}") from exc
    finally:
        if workbook is not None:
            workbook.close()
