import random
import unittest

from exam_logic import ExamInputError, Question, format_hebrew_gematria, generate_exam, number_to_gematria, parse_page_value


def q(row, page, kind="rashi", category="בבא מציעא"):
    return Question(category, page, parse_page_value(page), f"שאלה {row}", ("א", "ב", "ג"), kind, row)


class GematriaTests(unittest.TestCase):
    def test_hebrew_daf_values(self):
        self.assertEqual(parse_page_value("יח."), 18)
        self.assertEqual(parse_page_value("יח:"), 18)
        self.assertEqual(parse_page_value("כ"), 20)
        self.assertEqual(parse_page_value("22"), 22)

    def test_question_numbers_15_and_16(self):
        self.assertEqual(number_to_gematria(15), 'ט"ו')
        self.assertEqual(number_to_gematria(16), 'ט"ז')
        self.assertEqual(number_to_gematria(23), 'כ"ג')
        self.assertEqual(format_hebrew_gematria('יח.'), 'י"ח.')


class ExamGenerationTests(unittest.TestCase):
    def setUp(self):
        self.questions = [
            q(2, "יח."),
            q(3, "יח.", "gapat"),
            q(4, "יח:"),
            q(5, "יט."),
            q(6, "יט.", "gapat"),
            q(7, "כ"),
            q(8, "כ", "gapat"),
        ]

    def test_rashi_limit_per_source_page(self):
        result = generate_exam(
            self.questions, category="בבא מציעא", mode="rashi", questions_per_page=1,
            rng=random.Random(5),
        )
        self.assertEqual(len(result.questions), 4)
        counts = {}
        for item in result.questions:
            counts[item.page_text] = counts.get(item.page_text, 0) + 1
        self.assertTrue(all(count == 1 for count in counts.values()))

    def test_gapat_total_and_requested_subset(self):
        result = generate_exam(
            self.questions, category="בבא מציעא", mode="gapat", total_questions=5,
            gapat_questions=2, rng=random.Random(9),
        )
        self.assertEqual(len(result.questions), 5)
        self.assertEqual(result.title, "מבחן בבא מציעא")
        self.assertEqual(sum(item.question_type == "gapat" for item in result.questions), 2)
        self.assertEqual(sum(item.question_type == "rashi" for item in result.questions), 3)

    def test_overlapping_ranges_do_not_duplicate(self):
        result = generate_exam(
            self.questions, category="בבא מציעא", mode="gapat", total_questions=3,
            gapat_questions=1, range1_from="יח.", range1_to="יט.",
            range2_from="יט.", range2_to="כ", rng=random.Random(1),
        )
        self.assertEqual(len({item.source_row for item in result.questions}), 3)

    def test_page_order_and_original_order_within_page(self):
        # Input list deliberately starts with a later daf; output is sorted by daf,
        # while equal daf entries retain their original Excel row order.
        pool = [q(10, "יט."), q(3, "יח."), q(2, "יח."), q(11, "יט:")]
        result = generate_exam(pool, category="בבא מציעא", mode="gapat", total_questions=4,
                               gapat_questions=0, rng=random.Random(2))
        self.assertEqual([item.source_row for item in result.questions], [2, 3, 10, 11])

    def test_reverse_range_is_rejected(self):
        with self.assertRaises(ExamInputError):
            generate_exam(self.questions, category="בבא מציעא", mode="rashi",
                          range1_from="כ", range1_to="יח.")


if __name__ == "__main__":
    unittest.main()
