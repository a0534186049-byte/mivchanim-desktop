from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import os
import re
import sys

try:
    from bidi.algorithm import get_display
except ImportError:  # The packaged build includes python-bidi; this is a development fallback.
    import re
    def get_display(text: str) -> str:
        parts = re.findall(r"[0-9]+|[A-Za-z]+|[א-ת]+|[^0-9A-Za-zא-ת]+", text or "")
        parts.reverse()
        return "".join(part[::-1] if re.fullmatch(r"[א-ת]+", part) else part for part in parts)
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, A5
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Flowable

from exam_logic import ExamResult, Question, format_hebrew_gematria, number_to_gematria


BLOCK_GAP = 1.5


@dataclass(slots=True)
class _QuestionBlock:
    question: Question
    index: int
    question_label: str
    question_para: RTLTextFlowable
    answers: list[tuple[str, RTLTextFlowable]]
    question_height: float
    height: float
    question_gap: float
    answer_gap: float
    font_size: float
    answer_size: float
    question_label_width: float


@dataclass(slots=True)
class _PlacedBlock:
    block: _QuestionBlock
    x: float
    top: float


def _asset_path(name: str) -> Path:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return root / "assets" / name


def _register_fonts() -> tuple[str, str]:
    regular = _asset_path("DavidLibre-Regular.ttf")
    bold = _asset_path("DavidLibre-Bold.ttf")
    if not regular.is_file():
        candidates = [
            Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "times.ttf",
            Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "arial.ttf",
            Path("/usr/share/fonts/truetype/noto/NotoSerifHebrew-Regular.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSansHebrew-Regular.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"),
        ]
        regular = next((item for item in candidates if item.is_file()), None)
    if regular is None or not Path(regular).is_file():
        raise RuntimeError("לא נמצא גופן עברי מתאים ליצירת PDF.")

    regular_name = "MivchanimHebrew"
    bold_name = regular_name
    if regular_name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(regular_name, str(regular)))
    if not bold.is_file():
        bold_candidates = [
            Path("/usr/share/fonts/truetype/noto/NotoSerifHebrew-Bold.ttf"),
            Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "timesbd.ttf",
        ]
        bold = next((item for item in bold_candidates if item.is_file()), regular)
    if bold.is_file():
        bold_name = "MivchanimHebrewBold"
        if bold_name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(bold_name, str(bold)))
    pdfmetrics.registerFontFamily(
        regular_name,
        normal=regular_name,
        bold=bold_name,
        italic=regular_name,
        boldItalic=bold_name,
    )
    return regular_name, bold_name


def _visual(text: str) -> str:
    # Treat every wrapped text line as an RTL paragraph, including lines that
    # begin with Latin characters, numbers, brackets, or punctuation.
    try:
        return get_display(text or "", base_dir="R")
    except TypeError:
        return get_display(text or "")


class RTLTextFlowable(Flowable):
    """Wrap Hebrew in logical order, then draw visual lines with raised numeric runs."""

    def __init__(self, text: str, *, font: str, size: float, leading: float):
        super().__init__()
        self.font = font
        self.font_size = float(size)
        self.leading = float(leading)
        self.logical_text = (text or "").strip()
        self.lines: list[str] = []
        self.height = 0.0
        self.width = 0.0

    @staticmethod
    def _visual_runs(visual_line: str) -> list[tuple[str, bool]]:
        # Keep digits as normal text but draw them smaller and higher. This avoids
        # Unicode superscript glyphs that may be missing in Hebrew fonts.
        return [
            (part, bool(re.fullmatch(r"\d+", part)))
            for part in re.split(r"(\d+)", visual_line)
            if part
        ]

    def _runs_width(self, runs: list[tuple[str, bool]]) -> float:
        total = 0.0
        for part, is_number in runs:
            run_size = max(5.5, self.font_size * 0.72) if is_number else self.font_size
            total += pdfmetrics.stringWidth(part, self.font, run_size)
        return total

    def _line_width(self, logical_line: str) -> float:
        return self._runs_width(self._visual_runs(_visual(logical_line)))

    def wrap(self, availWidth: float, availHeight: float) -> tuple[float, float]:
        self.width = availWidth
        words = self.logical_text.split()
        lines: list[str] = []
        current = ""
        # Determine line breaks before visual reordering so bidi cannot move words
        # across lines. The line's visual width accounts for smaller raised digits.
        for word in words:
            candidate = f"{current} {word}".strip()
            if not current or self._line_width(candidate) <= availWidth:
                current = candidate
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
        if not lines:
            lines = [""]
        self.lines = lines
        self.height = max(self.leading, len(lines) * self.leading)
        return availWidth, self.height

    def draw(self) -> None:
        self.canv.saveState()
        try:
            for line_index, logical_line in enumerate(self.lines):
                runs = self._visual_runs(_visual(logical_line))
                cursor_x = self.width - self._runs_width(runs)
                baseline = (
                    self.height
                    - (line_index + 1) * self.leading
                    + max(1.0, (self.leading - self.font_size) * 0.5)
                )
                for part, is_number in runs:
                    run_size = max(5.5, self.font_size * 0.72) if is_number else self.font_size
                    y = baseline + (self.font_size * 0.34 if is_number else 0.0)
                    self.canv.setFont(self.font, run_size)
                    self.canv.drawString(cursor_x, y, part)
                    cursor_x += pdfmetrics.stringWidth(part, self.font, run_size)
        finally:
            self.canv.restoreState()

def _paragraph(text: str, *, font: str, size: float, leading: float, bold: bool = False) -> RTLTextFlowable:
    return RTLTextFlowable(text, font=font, size=size, leading=leading)


def _ensure_period(text: str) -> str:
    value = (text or "").strip()
    if not value:
        return ""
    value = re.sub(r"[.!?…,:;]+$", "", value).rstrip()
    return value + "."


def _question_marker(number: int) -> str:
    value = number_to_gematria(number).replace("'", "׳").replace('"', "״")
    return value + "."


def _question_label_width(number: int, font: str, size: float) -> float:
    marker_width = pdfmetrics.stringWidth(_visual(_question_marker(number)), font, size)
    breathing_room = max(5.0, size * 0.60)
    return max(size * 1.8, marker_width + breathing_room)


def _draw_answer_marker(pdf, number: str, right_edge: float, baseline: float, font: str, size: float) -> None:
    # In RTL reading order the digit is at the right and its period immediately left.
    pdf.drawRightString(right_edge, baseline, number)
    number_width = pdfmetrics.stringWidth(number, font, size)
    pdf.drawRightString(right_edge - number_width - 0.8, baseline, ".")

def _make_block(question: Question, index: int, column_width: float, font: str, bold_font: str, size: float, compact: bool) -> _QuestionBlock:
    label_width = _question_label_width(index + 1, bold_font, size)
    body_width = column_width - label_width
    answer_size = size * 0.96
    parts = [question.question]
    if question.question_type == "gapat":
        parts.append("[תוס׳]")
    if question.page_text:
        parts.append(f"({format_hebrew_gematria(question.page_text)})")
    # Keep the Excel question wording and punctuation unchanged.
    question_text = " ".join(part for part in parts if part)
    q_para = _paragraph(question_text, font=bold_font, size=size,
        leading=size * (1.24 if compact else 1.38), bold=True)
    _, body_height = q_para.wrap(body_width, 10000)
    question_height = max(body_height, size * 1.30)

    # Reserve room for the answer number and punctuation directly to the
    # left of the question text's starting edge.
    answer_marker_width = (
        max(pdfmetrics.stringWidth(str(number), font, answer_size) for number in range(1, 5))
        + pdfmetrics.stringWidth(".", font, answer_size)
        + 0.8
    )
    answer_text_gap = max(3.0, answer_size * 0.25)
    answer_body_width = max(1.0, body_width - answer_marker_width - answer_text_gap)

    answers: list[tuple[str, RTLTextFlowable]] = []
    for number, answer in enumerate(question.answers, start=1):
        if not answer.strip():
            continue
        # Keep the Excel answer wording and punctuation unchanged.
        answer_text = answer
        para = _paragraph(answer_text, font=font, size=answer_size,
            leading=answer_size * (1.24 if compact else 1.36))
        para.wrap(answer_body_width, 10000)
        answers.append((str(number), para))

    question_gap = size * (0.55 if compact else 0.95)
    answer_gap = max(1.2, answer_size * (0.12 if compact else 0.22))
    label_height = answer_size * 1.25
    total_height = question_height + question_gap
    if answers:
        total_height += sum(max(para.height, label_height) for _, para in answers)
        total_height += answer_gap * (len(answers)-1)
    total_height += BLOCK_GAP
    return _QuestionBlock(question,index,_question_marker(index+1),q_para,answers,
        question_height,total_height,question_gap,answer_gap,size,answer_size,label_width)

def _fit_one_page(blocks: list[_QuestionBlock], column_height: float) -> bool:
    column = 0
    used = 0.0
    for block in blocks:
        if block.height > column_height:
            return False
        if used + block.height <= column_height:
            used += block.height
        else:
            column += 1
            used = block.height
            if column >= 2:
                return False
    return True


def _paginate(blocks: list[_QuestionBlock], first_height: float, later_height: float) -> list[list[list[_PlacedBlock]]]:
    pages: list[list[list[_PlacedBlock]]] = [[[], []]]
    page_index = 0
    column_index = 0
    used = 0.0
    for block in blocks:
        while True:
            available = first_height if page_index == 0 else later_height
            if block.height > available:
                raise RuntimeError(
                    f"שאלה מספר {block.index + 1} ארוכה מדי לעמוד גם לאחר הקטנת הגופן. "
                    "יש לקצר את נוסח השאלה או התשובות באקסל."
                )
            if used + block.height <= available:
                break
            column_index += 1
            used = 0.0
            if column_index >= 2:
                page_index += 1
                pages.append([[], []])
                column_index = 0
        pages[page_index][column_index].append(_PlacedBlock(block=block, x=0, top=0))
        used += block.height
    return pages


def _draw_header(pdf: canvas.Canvas, result: ExamResult, page_width: float, page_height: float, font: str, bold_font: str, margin_x: float) -> float:
    top = page_height - 30
    pdf.setFillColor(colors.black)
    pdf.setFont(bold_font, 10)
    pdf.drawRightString(page_width - margin_x, top, _visual("בס״ד"))

    meta_y = top - 26
    pdf.setFillColor(colors.black)
    pdf.setFont(font, 9.5)
    pdf.drawRightString(page_width - margin_x, meta_y, _visual("שם: __________________"))
    pdf.drawString(margin_x, meta_y, _visual("שיעור: __________"))

    title_y = meta_y - 27
    pdf.setFillColor(colors.black)
    pdf.setFont(bold_font, 19 if page_height > 700 else 15)
    pdf.drawCentredString(page_width / 2, title_y, _visual(result.title))

    if result.subtitle:
        subtitle_y = title_y - 18
        pdf.setFillColor(colors.black)
        pdf.setFont(font, 9.5)
        pdf.drawCentredString(page_width / 2, subtitle_y, _visual(result.subtitle))
        return subtitle_y - 14

    # Do not reserve a blank subtitle line when no page range was selected.
    return title_y - 18

def _draw_blocks(pdf: canvas.Canvas, page_columns: list[list[_PlacedBlock]], *, page_width: float, page_height: float, margin_x: float, margin_bottom: float, first_page: bool, content_top: float) -> None:
    gutter = 18
    column_width = (page_width - 2 * margin_x - gutter) / 2
    x_positions = [page_width - margin_x - column_width, margin_x]

    for col_index, placed_blocks in enumerate(page_columns):
        cursor = content_top
        column_x = x_positions[col_index]
        right_edge = column_x + column_width
        for placed in placed_blocks:
            block = placed.block
            pdf.setFillColor(colors.black)
            pdf.setFont("MivchanimHebrewBold", block.font_size)
            pdf.drawRightString(right_edge - 1, cursor - block.font_size * 0.98, _visual(block.question_label))
            block.question_para.drawOn(pdf, column_x, cursor - block.question_para.height)

            cursor -= block.question_height + block.question_gap
            for answer_index, (number, paragraph) in enumerate(block.answers):
                line_height = max(paragraph.height, block.answer_size * 1.25)
                pdf.setFillColor(colors.black)
                pdf.setFont("MivchanimHebrew", block.answer_size)
                _draw_answer_marker(
                    pdf,
                    number,
                    right_edge - block.question_label_width,
                    cursor - block.answer_size * 0.93,
                    "MivchanimHebrew",
                    block.answer_size,
                )
                paragraph.drawOn(pdf, column_x, cursor - paragraph.height)
                cursor -= line_height
                if answer_index < len(block.answers) - 1:
                    cursor -= block.answer_gap
            cursor -= BLOCK_GAP

def _font_scale(paper: str) -> float:
    return 0.90 if paper == "a5" else 1.0


def layout_exam(result: ExamResult) -> dict:
    regular_font, bold_font = _register_fonts()
    page_size = A4 if result.paper == "a4" else A5
    page_width, page_height = page_size
    margin_x = 42 if result.paper == "a4" else 30
    margin_bottom = 35 if result.paper == "a4" else 25
    header_reserve = 115 if result.subtitle else 101
    first_top = page_height - header_reserve
    later_top = page_height - (42 if result.paper == "a4" else 32)
    first_height = first_top - margin_bottom
    later_height = later_top - margin_bottom
    gutter = 18
    column_width = (page_width - 2 * margin_x - gutter) / 2
    scale = _font_scale(result.paper)

    compact_sizes = tuple(round(size * scale, 2) for size in (10.0, 9.5, 9.0))
    multipage_sizes = tuple(round(size * scale, 2) for size in (11.0, 10.0, 9.0, 8.5))

    compact_blocks: list[_QuestionBlock] = []
    fit = False
    for size in compact_sizes:
        compact_blocks = [
            _make_block(q, i, column_width, regular_font, bold_font, size, compact=True)
            for i, q in enumerate(result.questions)
        ]
        if _fit_one_page(compact_blocks, first_height):
            fit = True
            break

    if fit:
        blocks = compact_blocks
        pages = _paginate(blocks, first_height, later_height)
    else:
        blocks = []
        pages = []
        for size in multipage_sizes:
            blocks = [
                _make_block(q, i, column_width, regular_font, bold_font, size, compact=False)
                for i, q in enumerate(result.questions)
            ]
            try:
                pages = _paginate(blocks, first_height, later_height)
                break
            except RuntimeError:
                pages = []
        if not pages:
            raise RuntimeError("לא ניתן לפרוס את אחת השאלות בעמוד. יש לקצר את נוסח השאלה או התשובות.")

    return {
        "pages": pages,
        "page_size": page_size,
        "page_width": page_width,
        "page_height": page_height,
        "margin_x": margin_x,
        "margin_bottom": margin_bottom,
        "later_top": later_top,
        "gutter": gutter,
        "column_width": column_width,
        "regular_font": regular_font,
        "bold_font": bold_font,
    }


def build_exam_pdf(result: ExamResult) -> bytes:
    # The PDF and editable Word export share this exact layout calculation.
    layout = layout_exam(result)
    regular_font = layout["regular_font"]
    bold_font = layout["bold_font"]
    page_size = layout["page_size"]
    page_width = layout["page_width"]
    page_height = layout["page_height"]
    margin_x = layout["margin_x"]
    margin_bottom = layout["margin_bottom"]
    later_top = layout["later_top"]
    pages = layout["pages"]

    output = BytesIO()
    pdf = canvas.Canvas(output, pagesize=page_size, pageCompression=1)
    pdf.setTitle(result.title)
    pdf.setAuthor("מערכת מבחנים")
    for page_index, columns in enumerate(pages):
        if page_index == 0:
            content_top = _draw_header(pdf, result, page_width, page_height, regular_font, bold_font, margin_x)
        else:
            content_top = later_top
        _draw_blocks(
            pdf,
            columns,
            page_width=page_width,
            page_height=page_height,
            margin_x=margin_x,
            margin_bottom=margin_bottom,
            first_page=(page_index == 0),
            content_top=content_top,
        )
        pdf.showPage()
    pdf.save()
    return output.getvalue()
