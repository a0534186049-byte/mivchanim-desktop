from __future__ import annotations

from io import BytesIO
from pathlib import Path
import re
import sys
from uuid import uuid4, UUID
from zipfile import ZIP_DEFLATED, ZipFile

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from lxml import etree
from reportlab.pdfbase import pdfmetrics

from exam_logic import ExamResult
from pdf_builder import BLOCK_GAP, layout_exam

FONT_NAME = "David Libre"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"


def _asset_path(name: str) -> Path:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return root / "assets" / name


def _insert_before_first(parent, element, successor_tags: tuple[str, ...]) -> None:
    successors = {qn(tag) for tag in successor_tags}
    for index, child in enumerate(parent):
        if child.tag in successors:
            parent.insert(index, element)
            return
    parent.append(element)


def _set_paragraph_ltr_base(paragraph, alignment=WD_ALIGN_PARAGRAPH.RIGHT) -> None:
    """Use Word's default LTR paragraph base while keeping Hebrew runs RTL."""
    paragraph.alignment = alignment
    ppr = paragraph._p.get_or_add_pPr()
    # Match Word's "Left-to-Right paragraph direction" command.
    # Hebrew runs retain w:rtl=1 in _set_run_properties, and tables retain
    # w:bidiVisual=1, so Hebrew glyph order and the right-first column layout
    # remain RTL while mixed punctuation/numerals use an LTR base paragraph.
    bidi = ppr.find(qn("w:bidi"))
    if bidi is not None:
        ppr.remove(bidi)


def _set_run_properties(run, size: float, *, bold: bool = False, rtl: bool = True,
                        superscript: bool = False) -> None:
    rpr = run._r.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    for attr in ("ascii", "hAnsi", "cs", "eastAsia"):
        fonts.set(qn(f"w:{attr}"), FONT_NAME)

    if bold:
        for tag in ("w:b", "w:bCs"):
            node = rpr.find(qn(tag))
            if node is None:
                node = OxmlElement(tag)
                _insert_before_first(
                    rpr, node,
                    ("w:i", "w:iCs", "w:caps", "w:smallCaps", "w:strike",
                     "w:dstrike", "w:outline", "w:shadow", "w:emboss", "w:imprint",
                     "w:noProof", "w:snapToGrid", "w:vanish", "w:webHidden",
                     "w:color", "w:spacing", "w:w", "w:kern", "w:position",
                     "w:sz", "w:szCs", "w:highlight", "w:u", "w:effect", "w:bdr",
                     "w:shd", "w:fitText", "w:vertAlign", "w:rtl", "w:cs",
                     "w:em", "w:lang", "w:eastAsianLayout", "w:specVanish",
                     "w:oMath", "w:rPrChange"),
                )
            node.set(qn("w:val"), "1")

    for tag in ("w:sz", "w:szCs"):
        node = rpr.find(qn(tag))
        if node is None:
            node = OxmlElement(tag)
            _insert_before_first(
                rpr, node,
                ("w:highlight", "w:u", "w:effect", "w:bdr", "w:shd", "w:fitText",
                 "w:vertAlign", "w:rtl", "w:cs", "w:em", "w:lang",
                 "w:eastAsianLayout", "w:specVanish", "w:oMath", "w:rPrChange"),
            )
        node.set(qn("w:val"), str(max(2, round(size * 2))))

    if superscript:
        vert = rpr.find(qn("w:vertAlign"))
        if vert is None:
            vert = OxmlElement("w:vertAlign")
            _insert_before_first(
                rpr, vert,
                ("w:rtl", "w:cs", "w:em", "w:lang", "w:eastAsianLayout",
                 "w:specVanish", "w:oMath", "w:rPrChange"),
            )
        vert.set(qn("w:val"), "superscript")

    rtl_node = rpr.find(qn("w:rtl"))
    if rtl_node is None:
        rtl_node = OxmlElement("w:rtl")
        _insert_before_first(
            rpr, rtl_node,
            ("w:cs", "w:em", "w:lang", "w:eastAsianLayout",
             "w:specVanish", "w:oMath", "w:rPrChange"),
        )
    rtl_node.set(qn("w:val"), "1" if rtl else "0")

    lang = rpr.find(qn("w:lang"))
    if lang is None:
        lang = OxmlElement("w:lang")
        _insert_before_first(rpr, lang, ("w:eastAsianLayout", "w:specVanish", "w:oMath", "w:rPrChange"))
    lang.set(qn("w:val"), "he-IL")
    lang.set(qn("w:bidi"), "he-IL")

    run.font.name = FONT_NAME
    run.font.size = Pt(size)
    run.bold = bold
    run.font.superscript = superscript


def _format_paragraph(paragraph, *, alignment=WD_ALIGN_PARAGRAPH.RIGHT,
                      line_height: float = 12.0, space_after: float = 0.0,
                      keep_together: bool = True) -> None:
    _set_paragraph_ltr_base(paragraph, alignment)
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(space_after)
    fmt.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    fmt.line_spacing = Pt(max(1.0, line_height))
    fmt.left_indent = Pt(0)
    fmt.right_indent = Pt(0)
    fmt.first_line_indent = Pt(0)
    fmt.keep_together = keep_together
    fmt.widow_control = False


def _add_text_runs(paragraph, text: str, size: float, *, bold: bool = False,
                   superscript_digits: bool = False, rtl: bool = True) -> None:
    if not text:
        run = paragraph.add_run(" ")
        _set_run_properties(run, size, bold=bold, rtl=rtl)
        return
    parts = re.split(r"(\d+)", text) if superscript_digits else [text]
    for part in parts:
        if not part:
            continue
        is_digit = superscript_digits and part.isdigit()
        run = paragraph.add_run(part)
        _set_run_properties(
            run,
            size * (0.90 if is_digit else 1.0),
            bold=bold,
            rtl=rtl,
            superscript=bool(is_digit),
        )


def _add_lines(paragraph, lines: list[str], size: float, *, bold: bool = False,
               leading: float = 12.0, line_height: float | None = None,
               superscript_digits: bool = True) -> None:
    _format_paragraph(
        paragraph,
        alignment=WD_ALIGN_PARAGRAPH.RIGHT,
        line_height=line_height if line_height is not None else leading,
    )
    for i, line in enumerate(lines):
        _add_text_runs(paragraph, line, size, bold=bold, superscript_digits=superscript_digits)
        if i < len(lines) - 1:
            paragraph.add_run().add_break()


def _add_spacer(document, points: float) -> None:
    paragraph = document.add_paragraph()
    _set_spacer(paragraph, points)


def _set_spacer(paragraph, points: float) -> None:
    _format_paragraph(paragraph, alignment=WD_ALIGN_PARAGRAPH.RIGHT,
                      line_height=max(1.0, points), keep_together=True)
    run = paragraph.add_run(" ")
    _set_run_properties(run, 1.0, rtl=True)


def _set_cell_margins(cell, top: int = 0, start: int = 0,
                      bottom: int = 0, end: int = 0) -> None:
    tc = cell._tc
    tcpr = tc.get_or_add_tcPr()
    margins = tcpr.find(qn("w:tcMar"))
    if margins is None:
        margins = OxmlElement("w:tcMar")
        tcpr.append(margins)
    for edge, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = margins.find(qn(f"w:{edge}"))
        if node is None:
            node = OxmlElement(f"w:{edge}")
            margins.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP


def _set_table_properties(table, widths: list[float], *, bidi_visual: bool = True) -> None:
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    tblpr = table._tbl.tblPr

    tblw = tblpr.find(qn("w:tblW"))
    if tblw is None:
        tblw = OxmlElement("w:tblW")
        tblpr.insert(0, tblw)
    tblw.set(qn("w:type"), "dxa")
    tblw.set(qn("w:w"), str(round(sum(widths) * 20)))

    layout = tblpr.find(qn("w:tblLayout"))
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        tblpr.append(layout)
    layout.set(qn("w:type"), "fixed")

    if bidi_visual:
        bidi = tblpr.find(qn("w:bidiVisual"))
        if bidi is None:
            bidi = OxmlElement("w:bidiVisual")
            tblpr.append(bidi)
        bidi.set(qn("w:val"), "1")

    borders = tblpr.find(qn("w:tblBorders"))
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tblpr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = borders.find(qn(f"w:{edge}"))
        if node is None:
            node = OxmlElement(f"w:{edge}")
            borders.append(node)
        node.set(qn("w:val"), "nil")

    for i, width in enumerate(widths):
        table.columns[i].width = Pt(width)
    for row in table.rows:
        for cell, width in zip(row.cells, widths):
            cell.width = Pt(width)
            _set_cell_margins(cell)


def _add_table(container, widths: list[float]):
    table = container.add_table(rows=1, cols=len(widths))
    _set_table_properties(table, widths)
    return table


def _set_row_cant_split(row) -> None:
    trpr = row._tr.get_or_add_trPr()
    node = trpr.find(qn("w:cantSplit"))
    if node is None:
        node = OxmlElement("w:cantSplit")
        trpr.append(node)


def _format_empty_cell_paragraph(cell, points: float = 0.0) -> None:
    if not cell.paragraphs:
        p = cell.add_paragraph()
    else:
        p = cell.paragraphs[0]
    _set_spacer(p, max(1.0, points))


def _with_terminal_period(lines: list[str]) -> list[str]:
    result = list(lines)
    for index in range(len(result) - 1, -1, -1):
        value = result[index].rstrip()
        if value:
            if not value.endswith((".", "?", "!", "…")):
                result[index] = value + "."
            break
    return result


def _add_question_block(column_cell, block, column_width: float, regular_font: str) -> None:
    label_width = block.question_label_width
    body_width = column_width - label_width
    qtable = _add_table(column_cell, [label_width, body_width])
    qrow = qtable.rows[0]
    _set_row_cant_split(qrow)
    label_cell, body_cell = qrow.cells

    label_p = label_cell.paragraphs[0]
    _add_lines(
        label_p,
        [block.question_label],
        block.font_size,
        bold=True,
        leading=block.question_para.leading,
        line_height=block.question_para.leading,
        superscript_digits=False,
    )

    question_p = body_cell.paragraphs[0]
    _add_lines(
        question_p,
        _with_terminal_period(block.question_para.lines),
        block.font_size,
        bold=True,
        leading=block.question_para.leading,
        line_height=(block.question_height if len(block.question_para.lines) == 1 else block.question_para.leading),
        superscript_digits=True,
    )
    question_p.paragraph_format.space_after = Pt(block.question_gap)

    if block.answers:
        first_answer_para = block.answers[0][1]
        number_width = max(
            pdfmetrics.stringWidth(str(n), regular_font, block.answer_size)
            for n in range(1, 5)
        )
        dot_width = pdfmetrics.stringWidth(".", regular_font, block.answer_size)
        dot_gap = 0.8
        text_gap = max(3.0, block.answer_size * 0.25)
        answer_table = _add_table(
            body_cell,
            [number_width, dot_width + dot_gap, text_gap, first_answer_para.width],
        )

        for index, (number, answer_para) in enumerate(block.answers):
            row = answer_table.rows[0] if index == 0 else answer_table.add_row()
            _set_row_cant_split(row)
            number_cell, dot_cell, gap_cell, text_cell = row.cells
            for answer_cell in row.cells:
                _set_cell_margins(answer_cell)

            marker_height = max(answer_para.height, block.answer_size * 1.25)
            number_p = number_cell.paragraphs[0]
            _format_paragraph(number_p, alignment=WD_ALIGN_PARAGRAPH.RIGHT, line_height=marker_height)
            number_run = number_p.add_run(str(number))
            _set_run_properties(number_run, block.answer_size, rtl=False)

            dot_p = dot_cell.paragraphs[0]
            _format_paragraph(dot_p, alignment=WD_ALIGN_PARAGRAPH.RIGHT, line_height=marker_height)
            dot_run = dot_p.add_run(".")
            _set_run_properties(dot_run, block.answer_size, rtl=False)

            _set_spacer(gap_cell.paragraphs[0], marker_height)
            text_p = text_cell.paragraphs[0]
            _add_lines(
                text_p,
                _with_terminal_period(answer_para.lines),
                block.answer_size,
                bold=False,
                leading=answer_para.leading,
                line_height=(max(answer_para.height, block.answer_size * 1.25)
                             if len(answer_para.lines) == 1 else answer_para.leading),
                superscript_digits=True,
            )

            if index < len(block.answers) - 1:
                gaprow = answer_table.add_row()
                gaprow.height = Pt(block.answer_gap)
                gaprow.height_rule = WD_ROW_HEIGHT_RULE.EXACTLY
                for gap_cell in gaprow.cells:
                    _set_cell_margins(gap_cell)
                    _set_spacer(gap_cell.paragraphs[0], block.answer_gap)

        tail = body_cell.paragraphs[-1]
        _set_spacer(tail, 1.0)

    tail = column_cell.paragraphs[-1]
    _set_spacer(tail, BLOCK_GAP)


def _add_column_content(cell, placed_blocks, column_width: float, regular_font: str) -> None:
    if not placed_blocks:
        _format_empty_cell_paragraph(cell, 1.0)
        return
    _format_empty_cell_paragraph(cell, 1.0)
    for placed in placed_blocks:
        _add_question_block(cell, placed.block, column_width, regular_font)


def _configure_section(section, *, page_width: float, page_height: float,
                       margin_x: float, margin_bottom: float, margin_top: float) -> None:
    section.page_width = Pt(page_width)
    section.page_height = Pt(page_height)
    section.left_margin = Pt(margin_x)
    section.right_margin = Pt(margin_x)
    section.top_margin = Pt(margin_top)
    section.bottom_margin = Pt(margin_bottom)
    section.header_distance = Pt(12)
    section.footer_distance = Pt(12)


def _add_header(document, result: ExamResult, *, page_width: float, margin_x: float,
                page_height: float) -> None:
    _add_header_para(document, "בס״ד", size=10, bold=True, line_height=12,
                     alignment=WD_ALIGN_PARAGRAPH.RIGHT, after=12)

    available = page_width - 2 * margin_x
    side_field = 150.0
    meta = _add_table(document, [side_field, available - 2 * side_field, side_field])
    name_cell, _middle_cell, shiur_cell = meta.rows[0].cells
    _add_header_cell_para(name_cell, "שם: __________________", size=9.5,
                          alignment=WD_ALIGN_PARAGRAPH.RIGHT, line_height=12)
    _format_empty_cell_paragraph(_middle_cell, 1.0)
    _add_header_cell_para(shiur_cell, "שיעור: __________", size=9.5,
                          alignment=WD_ALIGN_PARAGRAPH.LEFT, line_height=12)

    # Keep the title/header close to the exam body, matching the PDF's first-page reserve.
    _add_spacer(document, 2 if result.subtitle else 1)
    _add_header_para(
        document,
        result.title,
        size=19 if page_height > 700 else 15,
        bold=True,
        line_height=23 if page_height > 700 else 19,
        alignment=WD_ALIGN_PARAGRAPH.CENTER,
        after=2,
    )
    if result.subtitle:
        _add_header_para(document, result.subtitle, size=9.5, bold=False,
                         line_height=12, alignment=WD_ALIGN_PARAGRAPH.CENTER, after=0)


def _add_header_para(document, text: str, *, size: float, bold: bool,
                     line_height: float, alignment, after: float) -> None:
    p = document.add_paragraph()
    _format_paragraph(p, alignment=alignment, line_height=line_height, space_after=after)
    _add_text_runs(p, text, size, bold=bold, superscript_digits=False,
                   rtl=(alignment != WD_ALIGN_PARAGRAPH.CENTER))


def _add_header_cell_para(cell, text: str, *, size: float, alignment, line_height: float) -> None:
    p = cell.paragraphs[0]
    _format_paragraph(p, alignment=alignment, line_height=line_height)
    _add_text_runs(p, text, size, rtl=True)


def _add_page_table(document, columns, *, page_width: float, margin_x: float,
                    gutter: float, column_width: float, regular_font: str) -> None:
    table = _add_table(document, [column_width, gutter, column_width])
    row = table.rows[0]
    _set_row_cant_split(row)
    right_cell, gutter_cell, left_cell = row.cells
    _add_column_content(right_cell, columns[0], column_width, regular_font)
    _format_empty_cell_paragraph(gutter_cell, 1.0)
    _add_column_content(left_cell, columns[1], column_width, regular_font)


def _obfuscate_font(font_data: bytes, key: UUID) -> bytes:
    output = bytearray(font_data)
    key_bytes = key.bytes[::-1]
    for i in range(min(32, len(output))):
        output[i] ^= key_bytes[i % 16]
    return bytes(output)


def _embed_fonts(docx_data: bytes) -> bytes:
    regular_path = _asset_path("DavidLibre-Regular.ttf")
    bold_path = _asset_path("DavidLibre-Bold.ttf")
    if not regular_path.is_file() or not bold_path.is_file():
        raise RuntimeError("קובצי הגופן David Libre חסרים. לא ניתן ליצור מסמך Word תואם ל־PDF.")

    with ZipFile(BytesIO(docx_data), "r") as src:
        files = {name: src.read(name) for name in src.namelist()}

    font_root = etree.fromstring(files["word/fontTable.xml"])
    for old in font_root.findall(f"{{{W_NS}}}font"):
        if old.get(f"{{{W_NS}}}name") == FONT_NAME:
            font_root.remove(old)

    rel_path = "word/_rels/fontTable.xml.rels"
    if rel_path in files:
        rel_root = etree.fromstring(files[rel_path])
    else:
        rel_root = etree.Element(f"{{{REL_NS}}}Relationships", nsmap={None: REL_NS})

    def next_rid() -> str:
        ids = [int(m.group(1)) for item in rel_root for m in [re.fullmatch(r"rId(\d+)", item.get("Id", ""))] if m]
        return f"rId{max(ids, default=0) + 1}"

    font_element = etree.SubElement(font_root, f"{{{W_NS}}}font")
    font_element.set(f"{{{W_NS}}}name", FONT_NAME)
    for path, child_name, filename in (
        (regular_path, "embedRegular", "font1.odttf"),
        (bold_path, "embedBold", "font2.odttf"),
    ):
        key = uuid4()
        rid = next_rid()
        embedded = etree.SubElement(font_element, f"{{{W_NS}}}{child_name}")
        embedded.set(f"{{{R_NS}}}id", rid)
        embedded.set(f"{{{W_NS}}}fontKey", "{" + str(key).upper() + "}")

        relation = etree.SubElement(rel_root, f"{{{REL_NS}}}Relationship")
        relation.set("Id", rid)
        relation.set("Type", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/font")
        relation.set("Target", f"fonts/{filename}")
        files[f"word/fonts/{filename}"] = _obfuscate_font(path.read_bytes(), key)

    files["word/fontTable.xml"] = etree.tostring(font_root, xml_declaration=True, encoding="UTF-8", standalone=True)
    files[rel_path] = etree.tostring(rel_root, xml_declaration=True, encoding="UTF-8", standalone=True)

    ct_root = etree.fromstring(files["[Content_Types].xml"])
    has_odttf = any(x.tag == f"{{{CT_NS}}}Default" and x.get("Extension") == "odttf" for x in ct_root)
    if not has_odttf:
        node = etree.SubElement(ct_root, f"{{{CT_NS}}}Default")
        node.set("Extension", "odttf")
        node.set("ContentType", "application/vnd.openxmlformats-officedocument.obfuscatedFont")
    files["[Content_Types].xml"] = etree.tostring(ct_root, xml_declaration=True, encoding="UTF-8", standalone=True)

    settings_path = "word/settings.xml"
    settings_root = etree.fromstring(files[settings_path])
    for tag in ("embedTrueTypeFonts", "saveSubsetFonts"):
        name = f"{{{W_NS}}}{tag}"
        if settings_root.find(name) is None:
            settings_root.append(etree.Element(name))
    files[settings_path] = etree.tostring(settings_root, xml_declaration=True, encoding="UTF-8", standalone=True)

    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as dst:
        for name, data in files.items():
            dst.writestr(name, data)
    return output.getvalue()


def build_exam_docx(result: ExamResult) -> bytes:
    """Create an editable Word document using the exact same column/page plan as the PDF builder."""
    layout = layout_exam(result)
    pages = layout["pages"]
    page_width = layout["page_width"]
    page_height = layout["page_height"]
    margin_x = layout["margin_x"]
    margin_bottom = layout["margin_bottom"]
    gutter = layout["gutter"]
    column_width = layout["column_width"]

    document = Document()
    document.core_properties.title = result.title
    document.core_properties.author = "מערכת מבחנים"
    document.core_properties.subject = "מבחן שנוצר במערכת מבחנים"
    _configure_section(
        document.sections[0],
        page_width=page_width,
        page_height=page_height,
        margin_x=margin_x,
        margin_bottom=margin_bottom,
        margin_top=30,
    )

    for page_index, columns in enumerate(pages):
        if page_index > 0:
            section = document.add_section(WD_SECTION.NEW_PAGE)
            later_top = 42 if result.paper == "a4" else 32
            _configure_section(
                section,
                page_width=page_width,
                page_height=page_height,
                margin_x=margin_x,
                margin_bottom=margin_bottom,
                margin_top=later_top,
            )
        else:
            _add_header(document, result, page_width=page_width, margin_x=margin_x, page_height=page_height)

        _add_page_table(
            document,
            columns,
            page_width=page_width,
            margin_x=margin_x,
            gutter=gutter,
            column_width=column_width,
            regular_font=layout["regular_font"],
        )

    output = BytesIO()
    document.save(output)
    return _embed_fonts(output.getvalue())
