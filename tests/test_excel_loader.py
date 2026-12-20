from pathlib import Path
import tempfile
import unittest

from openpyxl import Workbook

from excel_loader import ExcelLoadError, load_questions


class ExcelLoaderTests(unittest.TestCase):
    def _create_book(self, path: Path):
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(["קטגוריה", 'גרש"י/גפ"ת', "דף", "שאלה", "תשובה 1", "תשובה 2", "תשובה 3", "תשובה 4", "תשובה נכונה"])
        sheet.append(["בבא מציעא", "גרש\"י", "יח.", "שאלה לדוגמה", "א", "ב", "ג", None, 2])
        sheet.append(["בבא מציעא", "גפ\"ת", "יט:", "שאלת תוספות", "א", "ב", "ג", "ד", 1])
        sheet.append([None, None, None, None, None, None, None, None, None])
        workbook.save(path)

    def test_loads_hebrew_headers_and_skips_blank_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "questions.xlsx"
            self._create_book(path)
            questions, categories, message = load_questions(path)
            self.assertEqual(len(questions), 2)
            self.assertEqual(categories, ["בבא מציעא"])
            self.assertEqual(questions[0].question_type, "rashi")
            self.assertEqual(questions[1].question_type, "gapat")
            self.assertEqual(questions[0].answers, ("א", "ב", "ג", ""))
            self.assertIn("נטענו 2 שאלות", message)

    def test_rejects_excel_temp_lock_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "~$questions.xlsx"
            path.touch()
            with self.assertRaises(ExcelLoadError):
                load_questions(path)

    def test_loads_workbook_even_when_excel_lock_file_exists(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "questions.xlsx"
            self._create_book(path)
            (Path(folder) / "~$questions.xlsx").touch()
            questions, categories, _message = load_questions(path)
            self.assertEqual(len(questions), 2)
            self.assertEqual(categories, ["בבא מציעא"])


if __name__ == "__main__":
    unittest.main()
