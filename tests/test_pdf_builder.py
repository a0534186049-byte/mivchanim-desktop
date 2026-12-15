import unittest

from exam_logic import ExamResult, Question
from pdf_builder import build_exam_pdf, _font_scale, _question_marker, RTLTextFlowable, _make_block


class PdfBuilderTests(unittest.TestCase):
    def test_question_labels_are_hebrew_letters(self):
        self.assertEqual(_question_marker(1), "א׳.")
        self.assertEqual(_question_marker(2), "ב׳.")
        self.assertEqual(_question_marker(15), "ט״ו.")
        self.assertEqual(_question_marker(16), "ט״ז.")

    def test_inline_numbers_remain_ordinary_text(self):
        original = "אמר תנו 1 בשיירות מצויות / 2 אין שיירות מצויות"
        flowable = RTLTextFlowable(original, font="Helvetica", size=10, leading=12)
        flowable.wrap(300, 1000)
        self.assertEqual(flowable.logical_text, original)
        self.assertEqual(" ".join(flowable.lines), original)

    def test_question_and_answers_keep_excel_text_and_punctuation(self):
        question_text = "אמר תנו? 1 בשיירות מצויות / 2 אין שיירות מצויות"
        answer_text = "1 א. לא יחזיר; 2 ב. מחלוקת רבה ור׳ זירא."
        question = Question(
            "בבא מציעא",
            "",
            18,
            question_text,
            (answer_text, "2. יחזיר?", "", ""),
            "rashi",
            2,
        )
        block = _make_block(
            question,
            0,
            300,
            "Helvetica",
            "Helvetica-Bold",
            10,
            compact=True,
        )
        self.assertEqual(block.question_para.logical_text, question_text)
        self.assertEqual(block.answers[0][1].logical_text, answer_text)
        self.assertEqual(block.answers[1][1].logical_text, "2. יחזיר?")

    def test_logical_text_is_wrapped_before_visual_reordering(self):
        original = "שאלה ארוכה עם מספר 1 ולאחריו עוד מילים"
        flowable = RTLTextFlowable(original, font="Helvetica", size=10, leading=12)
        flowable.wrap(90, 1000)
        self.assertEqual(" ".join(flowable.lines), original)

    def test_a5_uses_a_slightly_smaller_body_font(self):
        self.assertEqual(_font_scale("a4"), 1.0)
        self.assertEqual(_font_scale("a5"), 0.90)

    def test_builds_valid_pdf_bytes(self):
        question = Question("בבא מציעא", "יח.", 18, "מצא גט לא יחזיר", ("תשובה ראשונה", "תשובה שנייה", "תשובה שלישית"), "rashi", 2)
        result = ExamResult("בבא מציעא", "rashi", "מבחן בבא מציעא", 'מדף י"ח. עד דף י"ט.', (question,), "a4")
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
