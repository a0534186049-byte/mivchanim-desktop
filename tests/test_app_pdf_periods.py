import unittest

from app_utils import _add_pdf_terminal_periods
from exam_logic import ExamResult, Question


class PdfTerminalPeriodTests(unittest.TestCase):
    def test_pdf_copy_adds_period_after_question_suffix_and_all_answers(self):
        source_question = Question(
            "בבא מציעא",
            "יח.",
            18,
            "מצא שטר? ",
            ("תשובה ראשונה:", "תשובה שנייה!", "", "תשובה רביעית."),
            "gapat",
            2,
        )
        source_result = ExamResult(
            "בבא מציעא",
            "gapat",
            "מבחן בבא מציעא",
            "",
            (source_question,),
            "a4",
        )

        pdf_result = _add_pdf_terminal_periods(source_result)

        self.assertEqual(
            pdf_result.questions[0].question,
            "מצא שטר [תוס׳] (י״ח.).",
        )
        self.assertEqual(pdf_result.questions[0].question_type, "rashi")
        self.assertEqual(pdf_result.questions[0].page_text, "")
        self.assertEqual(
            pdf_result.questions[0].answers,
            ("תשובה ראשונה.", "תשובה שנייה.", "", "תשובה רביעית."),
        )
        self.assertEqual(source_result.questions[0].question, "מצא שטר? ")
        self.assertEqual(source_result.questions[0].question_type, "gapat")
        self.assertEqual(source_result.questions[0].page_text, "יח.")
        self.assertEqual(
            source_result.questions[0].answers,
            ("תשובה ראשונה:", "תשובה שנייה!", "", "תשובה רביעית."),
        )

    def test_empty_question_and_answers_stay_empty(self):
        source = ExamResult(
            "בבא מציעא", "rashi", "מבחן", "",
            (Question("בבא מציעא", "", 1, "", ("", "", "", ""), "rashi", 2),),
            "a5",
        )
        pdf = _add_pdf_terminal_periods(source)
        self.assertEqual(pdf.questions[0].question, "")
        self.assertEqual(pdf.questions[0].answers, ("", "", "", ""))


if __name__ == "__main__":
    unittest.main()
