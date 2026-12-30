import unittest

from app_utils import _parse_integer_field
from exam_logic import ExamInputError


class AppInputValidationTests(unittest.TestCase):
    def test_integer_field_accepts_decimal_digits_and_keeps_default_for_blank(self):
        self.assertEqual(_parse_integer_field("12", "כמות שאלות", 5), 12)
        self.assertEqual(_parse_integer_field("", "כמות שאלות", 5), 5)
        self.assertEqual(_parse_integer_field("   ", "כמות שאלות", 5), 5)

    def test_integer_field_rejects_non_integer_text_in_hebrew(self):
        for value in ("abc", "1.5", "-2", "2x"):
            with self.subTest(value=value):
                with self.assertRaises(ExamInputError) as context:
                    _parse_integer_field(value, "כמות שאלות", 5)
                self.assertIn("כמות שאלות", str(context.exception))
                self.assertIn("מספרים בלבד", str(context.exception))


if __name__ == "__main__":
    unittest.main()
