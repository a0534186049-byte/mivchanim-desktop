import unittest

from exam_logic import ExamResult, Question
from pdf_builder import build_exam_pdf, _question_marker, _superscript_digits


class PdfBuilderTests(unittest.TestCase):
    def test_question_labels_are_hebrew_letters(self):
        self.assertEqual(_question_marker(1), "א׳.")
        self.assertEqual(_question_marker(2), "ב׳.")
        self.assertEqual(_question_marker(15), "ט״ו.")
        self.assertEqual(_question_marker(16), "ט״ז.")

    def test_internal_numbers_are_superscript(self):
        self.assertEqual(_superscript_digits("1 בשיירות 2 אין שיירות"), "¹ בשיירות ² אין שיירות")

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
