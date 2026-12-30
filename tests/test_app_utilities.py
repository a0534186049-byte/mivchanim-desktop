import unittest

from app_utils import ExamApp
from exam_logic import ExamResult


class AppUtilityTests(unittest.TestCase):
    def test_pdf_filename_contains_exam_title_and_page_range(self):
        result = ExamResult(
            category="בבא מציעא",
            mode="gapat",
            title="מבחן בבא מציעא",
            subtitle="מדף י״ח עד דף כ׳",
            questions=(),
            paper="a4",
        )
        self.assertEqual(
            ExamApp._suggested_pdf_name(result),
            "מבחן בבא מציעא – מדף י״ח עד דף כ׳.pdf",
        )

    def test_pdf_filename_without_range_still_contains_exam_name(self):
        result = ExamResult(
            category="בבא מציעא",
            mode="rashi",
            title="מבחן בבא מציעא",
            subtitle="",
            questions=(),
            paper="a5",
        )
        self.assertEqual(ExamApp._suggested_pdf_name(result), "מבחן בבא מציעא.pdf")


if __name__ == "__main__":
    unittest.main()
