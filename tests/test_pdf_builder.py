import unittest

from exam_logic import ExamResult, Question
from pdf_builder import build_exam_pdf


class PdfBuilderTests(unittest.TestCase):
    def test_builds_valid_pdf_bytes(self):
        question = Question("בבא מציעא", "יח.", 18, "מצא גט לא יחזיר", ("תשובה ראשונה", "תשובה שנייה", "תשובה שלישית"), "rashi", 2)
        result = ExamResult("בבא מציעא", "rashi", "מבחן על בבא מציעא", 'מדף י"ח. עד דף י"ט.', (question,), "a4")
        data = build_exam_pdf(result)
        self.assertTrue(data.startswith(b"%PDF-"))
        self.assertGreater(len(data), 1000)

    def test_pdf_can_be_created_when_an_answer_slot_is_blank(self):
        question = Question("בבא מציעא", "יח.", 18, "שאלה", ("תשובה א", "", "תשובה ג", ""), "rashi", 2)
        result = ExamResult("בבא מציעא", "rashi", "מבחן", "", (question,), "a5")
        data = build_exam_pdf(result)
        self.assertTrue(data.startswith(b"%PDF-"))


if __name__ == "__main__":
    unittest.main()
