import unittest

from exam_logic import Question
from pdf_builder import _make_block


class PdfTerminalPeriodTests(unittest.TestCase):
    def test_question_and_every_answer_end_with_one_period_in_rendered_lines(self):
        question_text = "האם אמר תנו? [נוסח המקור]"
        first_answer = "תשובה ראשונה:"
        second_answer = "תשובה שנייה?"
        question = Question(
            "בבא מציעא",
            "יח.",
            18,
            question_text,
            (first_answer, second_answer, "", ""),
            "gapat",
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
        block.question_para.wrap(300, 1000)
        for _number, answer in block.answers:
            answer.wrap(300, 1000)

        # Keep the source wording unchanged; only the rendered PDF lines gain punctuation.
        self.assertEqual(block.question_para.logical_text, f"{question_text} [תוס׳] (י״ח.)")
        self.assertTrue(block.question_para.lines[-1].endswith("."))
        self.assertEqual(block.answers[0][1].logical_text, first_answer)
        self.assertEqual(block.answers[0][1].lines[-1], "תשובה ראשונה.")
        self.assertEqual(block.answers[1][1].logical_text, second_answer)
        self.assertEqual(block.answers[1][1].lines[-1], "תשובה שנייה.")


if __name__ == "__main__":
    unittest.main()
