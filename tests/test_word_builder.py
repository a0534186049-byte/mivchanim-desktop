import unittest
import zipfile
from io import BytesIO

from docx import Document

from exam_logic import ExamResult, Question
from word_builder import build_exam_docx


class WordBuilderTests(unittest.TestCase):
    def _result(self, *, paper="a4", answers=None):
        question = Question(
            "בבא מציעא",
            "יח.",
            18,
            "מצא גט לא יחזיר",
            tuple(answers or ("תשובה ראשונה", "תשובה שנייה", "תשובה שלישית", "")),
            "gapat",
            2,
            correct_answer=2,
        )
        return ExamResult(
            "בבא מציעא",
            "gapat",
            "מבחן בבא מציעא",
            'מדף י"ח. עד דף י"ט.',
            (question,),
            paper,
        )

    def test_creates_a_valid_editable_docx_with_rtl_hebrew_content(self):
        data = build_exam_docx(self._result())
        self.assertTrue(zipfile.is_zipfile(BytesIO(data)))
        self.assertGreater(len(data), 1000)

        document = Document(BytesIO(data))
        paragraphs = [paragraph.text for paragraph in document.paragraphs]
        content = "\n".join(paragraphs)
        self.assertIn("בס״ד", content)
        self.assertIn("מבחן בבא מציעא", content)
        self.assertIn("א׳.", content)
        self.assertIn("מצא גט לא יחזיר", content)
        self.assertIn("[תוס׳]", content)
        self.assertIn("(י\"ח.)", content)
        self.assertIn("1. תשובה ראשונה", content)
        self.assertNotIn("התשובה הנכונה", content)

        xml_bytes = zipfile.ZipFile(BytesIO(data)).read("word/document.xml")
        from lxml import etree

        root = etree.fromstring(xml_bytes)
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        section_properties = root.findall(".//w:sectPr", ns)[-1]
        columns = section_properties.find("w:cols", ns)
        self.assertIsNotNone(columns)
        self.assertEqual(columns.get("{%s}num" % ns["w"]), "2")
        self.assertIsNotNone(section_properties.find("w:bidi", ns))

        paragraph_properties = root.find(".//w:pPr", ns)
        paragraph_children = [child.tag for child in paragraph_properties]
        self.assertLess(
            paragraph_children.index("{%s}bidi" % ns["w"]),
            paragraph_children.index("{%s}jc" % ns["w"]),
        )

        run_properties = root.find(".//w:rPr", ns)
        run_children = [child.tag for child in run_properties]
        self.assertLess(
            run_children.index("{%s}szCs" % ns["w"]),
            run_children.index("{%s}rtl" % ns["w"]),
        )
        self.assertLess(
            run_children.index("{%s}rtl" % ns["w"]),
            run_children.index("{%s}lang" % ns["w"]),
        )
        self.assertEqual(
            run_properties.find("w:lang", ns).get("{%s}val" % ns["w"]),
            "he-IL",
        )

    def test_blank_answer_slots_keep_their_original_answer_numbers(self):
        data = build_exam_docx(self._result(answers=("", "תשובה שנייה", "", "תשובה רביעית")))
        content = "\n".join(paragraph.text for paragraph in Document(BytesIO(data)).paragraphs)
        self.assertIn("2. תשובה שנייה", content)
        self.assertIn("4. תשובה רביעית", content)
        self.assertNotIn("1. ", content)
        self.assertNotIn("3. ", content)

    def test_a5_export_keeps_a5_page_dimensions(self):
        data = build_exam_docx(self._result(paper="a5"))
        document = Document(BytesIO(data))
        self.assertAlmostEqual(document.sections[-1].page_width.inches, 5.83, places=2)
        self.assertAlmostEqual(document.sections[-1].page_height.inches, 8.27, places=2)


if __name__ == "__main__":
    unittest.main()
