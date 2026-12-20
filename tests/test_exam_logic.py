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

    def test_rashi_uses_requested_total_across_all_pages(self):
        result = generate_exam(
            self.questions, category="בבא מציעא", mode="rashi",
            rashi_total_questions=3, rng=random.Random(5),
        )
        self.assertEqual(len(result.questions), 3)
        self.assertEqual(result.requested_question_count, 3)
        self.assertEqual(result.missing_question_count, 0)
        self.assertEqual([q.page_number for q in result.questions],
                         sorted(q.page_number for q in result.questions))

    def test_rashi_shortage_creates_all_available_and_reports_missing(self):
        result = generate_exam(
            self.questions, category="בבא מציעא", mode="rashi",
            rashi_total_questions=10, rng=random.Random(5),
        )
        self.assertEqual(len(result.questions), 4)
        self.assertEqual(result.requested_question_count, 10)
        self.assertEqual(result.missing_question_count, 6)

    def test_rashi_limit_applies_only_to_selected_range(self):
        result = generate_exam(
            self.questions, category="בבא מציעא", mode="rashi",
            rashi_total_questions=5,
            range1_from="יח.", range1_to="יט.",
            rng=random.Random(5),
        )
        self.assertEqual(len(result.questions), 3)
        self.assertEqual(result.missing_question_count, 2)
        self.assertTrue(all(q.page_number in {18,19} for q in result.questions))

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

    def test_page_order_is_preserved_and_questions_shuffle_within_page(self):
        pool = [
            q(10, "יט."), q(3, "יח."), q(2, "יח."),
            q(11, "יט:"), q(4, "יח."), q(12, "יט."),
        ]
        first = generate_exam(pool, category="בבא מציעא", mode="gapat", total_questions=6,
                              gapat_questions=0, rng=random.Random(1))
        second = generate_exam(pool, category="בבא מציעא", mode="gapat", total_questions=6,
                               gapat_questions=0, rng=random.Random(2))

        first_pages = [item.page_number for item in first.questions]
        second_pages = [item.page_number for item in second.questions]
        self.assertEqual(first_pages, sorted(first_pages))
        self.assertEqual(second_pages, sorted(second_pages))

        first_by_page = {}
        second_by_page = {}
        for item in first.questions:
            first_by_page.setdefault(item.page_number, []).append(item.source_row)
        for item in second.questions:
            second_by_page.setdefault(item.page_number, []).append(item.source_row)
        self.assertNotEqual(first_by_page, second_by_page)

    def test_reverse_range_is_rejected(self):
        with self.assertRaises(ExamInputError):
            generate_exam(self.questions, category="בבא מציעא", mode="rashi",
                          range1_from="כ", range1_to="יח.")


if __name__ == "__main__":
    unittest.main()
