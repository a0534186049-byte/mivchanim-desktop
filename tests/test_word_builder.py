import unittest
import zipfile
from io import BytesIO

from docx import Document
from lxml import etree

from exam_logic import ExamResult, Question
from pdf_builder import layout_exam
from word_builder import build_exam_docx


W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}


def iter_cell_text(cell):
    for paragraph in cell.paragraphs:
        if paragraph.text.strip():
            yield paragraph.text
    for table in cell.tables:
        for row in table.rows:
            for nested_cell in row.cells:
                yield from iter_cell_text(nested_cell)


def full_document_text(document):
    values = [p.text for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                values.extend(iter_cell_text(cell))
    return "\n".join(values)


class WordBuilderTests(unittest.TestCase):
    def _result(self, *, paper="a4", answers=None, count=1):
        questions = []
        for i in range(count):
            question_answers = tuple(answers or (
                "תשובה ראשונה עם הסבר",
                "תשובה שנייה",
                "תשובה שלישית",
                "",
            ))
            questions.append(Question(
                "בבא מציעא",
                "יח.",
                18,
                f"מצא גט לא יחזיר - שאלה {i + 1}",
                question_answers,
                "gapat" if i == 0 else "rashi",
                i + 2,
                correct_answer=2,
            ))
        return ExamResult(
            "בבא מציעא",
            "gapat",
            "מבחן בבא מציעא",
            'מדף י"ח. עד דף י"ט.',
            tuple(questions),
            paper,
        )

    def test_creates_editable_docx_with_ltr_paragraph_base_and_rtl_hebrew_runs(self):
        data = build_exam_docx(self._result())
        self.assertTrue(zipfile.is_zipfile(BytesIO(data)))
        self.assertGreater(len(data), 10_000)

        document = Document(BytesIO(data))
        content = full_document_text(document)
        self.assertIn("בס״ד", content)
        self.assertIn("מבחן בבא מציעא", content)
        self.assertIn("א׳.", content)
        self.assertIn("מצא גט לא יחזיר", content)
        self.assertIn("[תוס׳]", content)
        self.assertIn("תשובה ראשונה", content)
        self.assertNotIn("התשובה הנכונה", content)

        with zipfile.ZipFile(BytesIO(data)) as package:
            names = set(package.namelist())
            self.assertIn("word/fonts/font1.odttf", names)
            self.assertIn("word/fonts/font2.odttf", names)
            self.assertIn("word/_rels/fontTable.xml.rels", names)
            font_table = etree.fromstring(package.read("word/fontTable.xml"))
            font_element = font_table.find(f"{{{W_NS}}}font[@{{{W_NS}}}name='David Libre']")
            self.assertIsNotNone(font_element)
            self.assertIsNotNone(font_element.find(f"{{{W_NS}}}embedRegular"))
            self.assertIsNotNone(font_element.find(f"{{{W_NS}}}embedBold"))
            settings = etree.fromstring(package.read("word/settings.xml"))
            self.assertIsNotNone(settings.find(f"{{{W_NS}}}embedTrueTypeFonts"))
            self.assertIsNotNone(settings.find(f"{{{W_NS}}}saveSubsetFonts"))

            root = etree.fromstring(package.read("word/document.xml"))
            paragraphs = root.findall(".//w:pPr", NS)
            self.assertTrue(paragraphs)
            self.assertTrue(all(p.find("w:bidi", NS) is None for p in paragraphs))
            rtl_runs = root.findall(".//w:rPr/w:rtl", NS)
            self.assertTrue(rtl_runs)
            languages = root.findall(".//w:rPr/w:lang", NS)
            self.assertTrue(languages)
            self.assertTrue(all(lang.get(f"{{{W_NS}}}val") == "he-IL" for lang in languages))

    def test_header_spacing_leaves_room_for_questions_on_first_page(self):
        data = build_exam_docx(self._result())
        document = Document(BytesIO(data))
        paragraphs = document.paragraphs
        self.assertEqual(paragraphs[0].text, "בס״ד")
        self.assertAlmostEqual(paragraphs[0].paragraph_format.space_after.pt, 12.0)
        title = next(p for p in paragraphs if p.text == "מבחן בבא מציעא")
        self.assertAlmostEqual(title.paragraph_format.space_after.pt, 2.0)
        spacer = next(p for p in paragraphs if p.text == " ")
        self.assertAlmostEqual(spacer.paragraph_format.line_spacing.pt, 2.0)

    def test_header_without_subtitle_uses_compact_spacer(self):
        result = self._result()
        result = ExamResult(
            result.category, result.mode, result.title, "", result.questions, result.paper
        )
        data = build_exam_docx(result)
        document = Document(BytesIO(data))
        spacer = next(p for p in document.paragraphs if p.text == " ")
        self.assertAlmostEqual(spacer.paragraph_format.line_spacing.pt, 1.0)

    def test_fixed_two_column_table_uses_the_same_right_then_left_plan_as_pdf(self):
        result = self._result(count=12)
        layout = layout_exam(result)
        data = build_exam_docx(result)
        document = Document(BytesIO(data))
        page_table = document.tables[1]
        self.assertEqual(len(page_table.rows[0].cells), 3)

        with zipfile.ZipFile(BytesIO(data)) as package:
            root = etree.fromstring(package.read("word/document.xml"))
            tables = root.findall(".//w:tbl", NS)
            page_outer = tables[-1]
            bidi = page_outer.find("w:tblPr/w:bidiVisual", NS)
            self.assertIsNotNone(bidi)
            self.assertEqual(bidi.get(f"{{{W_NS}}}val"), "1")

        right_cell, _gutter, left_cell = page_table.rows[0].cells
        expected_right = len(layout["pages"][0][0])
        expected_left = len(layout["pages"][0][1])
        self.assertEqual(len(right_cell.tables), expected_right)
        self.assertEqual(len(left_cell.tables), expected_left)

        # The question groups remain normal Word tables/text, not page images.
        self.assertGreater(expected_right + expected_left, 0)
        self.assertTrue(all(cell.text or cell.tables for row in page_table.rows for cell in row.cells))

    def test_blank_answer_slots_preserve_original_answer_numbers(self):
        data = build_exam_docx(self._result(answers=("", "תשובה שנייה", "", "תשובה רביעית")))
        content = full_document_text(Document(BytesIO(data)))
        self.assertIn("תשובה שנייה", content)
        self.assertIn("תשובה רביעית", content)
        self.assertNotIn("תשובה ראשונה", content)
        self.assertNotIn("תשובה שלישית", content)
        # Number markers are separate cells, and remain 2 and 4.
        self.assertIn("2", content)
        self.assertIn("4", content)

    def test_a5_export_keeps_a5_page_dimensions(self):
        data = build_exam_docx(self._result(paper="a5"))
        document = Document(BytesIO(data))
        self.assertAlmostEqual(document.sections[-1].page_width.inches, 5.83, places=2)
        self.assertAlmostEqual(document.sections[-1].page_height.inches, 8.27, places=2)


if __name__ == "__main__":
    unittest.main()
