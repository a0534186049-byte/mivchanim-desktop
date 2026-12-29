from __future__ import annotations

from io import BytesIO

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from exam_logic import ExamResult, format_hebrew_gematria, number_to_gematria


FONT_NAME = "David Libre"


def _set_paragraph_rtl(paragraph, alignment: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.RIGHT) -> None:
    paragraph.alignment = alignment
    paragraph_properties = paragraph._p.get_or_add_pPr()
    bidi = paragraph_properties.find(qn("w:bidi"))
    if bidi is None:
        bidi = OxmlElement("w:bidi")
        paragraph_properties.append(bidi)
    bidi.set(qn("w:val"), "1")


def _format_run(run, *, size: float, bold: bool = False) -> None:
    run.font.name = FONT_NAME
    run.font.size = Pt(size)
    run.bold = bold

    properties = run._element.get_or_add_rPr()
    fonts = properties.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        properties.insert(0, fonts)
    for attribute in ("ascii", "hAnsi", "cs", "eastAsia"):
        fonts.set(qn(f"w:{attribute}"), FONT_NAME)

    complex_size = properties.find(qn("w:szCs"))
    if complex_size is None:
        complex_size = OxmlElement("w:szCs")
        properties.append(complex_size)
    complex_size.set(qn("w:val"), str(round(size * 2)))

    rtl = properties.find(qn("w:rtl"))
    if rtl is None:
        rtl = OxmlElement("w:rtl")
        properties.append(rtl)
    rtl.set(qn("w:val"), "1")

    if bold:
        bold_complex = properties.find(qn("w:bCs"))
        if bold_complex is None:
            bold_complex = OxmlElement("w:bCs")
            properties.append(bold_complex)
        bold_complex.set(qn("w:val"), "1")


def _add_paragraph(
    document: Document,
    text: str,
    *,
    size: float,
    bold: bool = False,
    alignment: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.RIGHT,
    space_after: float = 0.0,
    keep_with_next: bool = False,
):
    paragraph = document.add_paragraph()
    _set_paragraph_rtl(paragraph, alignment)
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(space_after)
    paragraph.paragraph_format.line_spacing = 1.08
    paragraph.paragraph_format.keep_together = True
    paragraph.paragraph_format.keep_with_next = keep_with_next
    run = paragraph.add_run(text)
    _format_run(run, size=size, bold=bold)
    return paragraph


def _set_two_columns(section) -> None:
    columns = section._sectPr.find(qn("w:cols"))
    if columns is None:
        columns = OxmlElement("w:cols")
        section._sectPr.append(columns)
    columns.set(qn("w:num"), "2")
    columns.set(qn("w:space"), "360")  # 18 pt between columns.
    columns.set(qn("w:equalWidth"), "1")

    # Mark the whole section as right-to-left. Word then fills the right
    # column first and continues into the left column, as expected in Hebrew.
    section_bidi = section._sectPr.find(qn("w:bidi"))
    if section_bidi is None:
        section_bidi = OxmlElement("w:bidi")
        section._sectPr.append(section_bidi)
    section_bidi.set(qn("w:val"), "1")


def _question_marker(number: int) -> str:
    value = number_to_gematria(number).replace("'", "׳").replace('"', "״")
    return value + "."


def build_exam_docx(result: ExamResult) -> bytes:
    """Build an editable, right-to-left Word version of the generated exam."""
    document = Document()
    document.core_properties.title = result.title
    document.core_properties.author = "מערכת מבחנים"

    is_a5 = result.paper == "a5"
    page_width, page_height = (5.83, 8.27) if is_a5 else (8.27, 11.69)
    side_margin = Pt(30 if is_a5 else 42)
    bottom_margin = Pt(25 if is_a5 else 35)
    top_margin = Pt(30)

    header_section = document.sections[0]
    header_section.page_width = Inches(page_width)
    header_section.page_height = Inches(page_height)
    header_section.top_margin = top_margin
    header_section.bottom_margin = bottom_margin
    header_section.left_margin = side_margin
    header_section.right_margin = side_margin

    body_size = 9.0 if is_a5 else 10.0
    answer_size = body_size * 0.96

    _add_paragraph(document, "בס״ד", size=10, bold=True, space_after=6)
    _add_paragraph(
        document,
        "שם: __________________                    שיעור: __________",
        size=9.5,
        space_after=8,
    )
    _add_paragraph(
        document,
        result.title,
        size=17 if not is_a5 else 15,
        bold=True,
        alignment=WD_ALIGN_PARAGRAPH.CENTER,
        space_after=4,
    )
    if result.subtitle:
        _add_paragraph(
            document,
            result.subtitle,
            size=9.5,
            alignment=WD_ALIGN_PARAGRAPH.CENTER,
            space_after=12,
        )
    else:
        _add_paragraph(document, "", size=body_size, space_after=8)

    questions_section = document.add_section(WD_SECTION.CONTINUOUS)
    questions_section.page_width = Inches(page_width)
    questions_section.page_height = Inches(page_height)
    questions_section.top_margin = top_margin
    questions_section.bottom_margin = bottom_margin
    questions_section.left_margin = side_margin
    questions_section.right_margin = side_margin
    _set_two_columns(questions_section)

    for index, question in enumerate(result.questions, start=1):
        parts = [question.question]
        if question.question_type == "gapat":
            parts.append("[תוס׳]")
        if question.page_text:
            parts.append(f"({format_hebrew_gematria(question.page_text)})")
        question_text = f"{_question_marker(index)} " + " ".join(part for part in parts if part)

        visible_answers = [
            (number, answer)
            for number, answer in enumerate(question.answers, start=1)
            if answer.strip()
        ]
        _add_paragraph(
            document,
            question_text,
            size=body_size,
            bold=True,
            space_after=1.5,
            keep_with_next=bool(visible_answers),
        )

        for answer_index, (number, answer) in enumerate(visible_answers):
            is_last_answer = answer_index == len(visible_answers) - 1
            _add_paragraph(
                document,
                f"{number}. {answer}",
                size=answer_size,
                space_after=4 if is_last_answer else 1.2,
                keep_with_next=not is_last_answer,
            )

    output = BytesIO()
    document.save(output)
    return output.getvalue()
