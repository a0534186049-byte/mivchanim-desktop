import unittest
from unittest.mock import Mock, patch

from exam_logic import ExamResult, Question
from pdf_builder import (
    build_exam_pdf,
    _draw_blocks,
    _PlacedBlock,
    _font_scale,
    _question_marker,
    _question_label_width,
    _register_fonts,
    RTLTextFlowable,
    _make_block,
    _draw_answer_marker,
    _visual,
    layout_exam,
)


class PdfBuilderTests(unittest.TestCase):
    def test_question_labels_are_hebrew_letters(self):
        self.assertEqual(_question_marker(1), "א׳.")
        self.assertEqual(_question_marker(2), "ב׳.")
        self.assertEqual(_question_marker(15), "ט״ו.")
        self.assertEqual(_question_marker(16), "ט״ז.")

    def test_question_marker_spacing_scales_after_ten(self):
        _regular_font, bold_font = _register_fonts()
        self.assertGreater(
            _question_label_width(11, bold_font, 10),
            _question_label_width(1, bold_font, 10),
        )
        self.assertGreater(
            _question_label_width(12, bold_font, 10),
            _question_label_width(2, bold_font, 10),
        )

    def test_inline_numbers_remain_text_but_are_rendered_smaller_and_raised(self):
        original = "אמר תנו 1 בשיירות מצויות / 2 אין שיירות מצויות"
        flowable = RTLTextFlowable(original, font="Helvetica", size=10, leading=12)
        flowable.wrap(300, 1000)
        self.assertEqual(flowable.logical_text, original)
        self.assertEqual(" ".join(flowable.lines), original)
        runs = flowable._visual_runs(_visual(original))
        # The visual left-to-right run order is reversed for an RTL paragraph;
        # reading from the right edge still yields 1 followed by 2.
        self.assertEqual([part for part, is_number in runs if is_number], ["2", "1"])

    def test_answer_period_is_drawn_left_of_number(self):
        class CanvasSpy:
            def __init__(self):
                self.calls = []
            def drawRightString(self, x, y, text):
                self.calls.append((x, y, text))

        spy = CanvasSpy()
        _draw_answer_marker(spy, "1", 200, 12, "Helvetica", 10)
        self.assertEqual([call[2] for call in spy.calls], ["1", "."])
        self.assertLess(spy.calls[1][0], spy.calls[0][0])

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

    def test_answer_number_aligns_with_question_text_start(self):
        question = Question(
            "בבא מציעא",
            "",
            18,
            "שאלה לדוגמה עם נוסח",
            ("תשובה לדוגמה עם נוסח ארוך", "", "", ""),
            "rashi",
            2,
        )
        regular_font, bold_font = _register_fonts()
        block = _make_block(
            question, 0, 251, regular_font, bold_font, 10, compact=True
        )

        # The answer paragraph must leave room to the right for its number.
        self.assertLess(block.answers[0][1].width, block.question_para.width)

        page_width = 600
        margin_x = 40
        right_edge = page_width - margin_x
        expected_number_right_edge = right_edge - block.question_label_width

        with patch("pdf_builder._draw_answer_marker") as draw_marker:
            with patch.object(RTLTextFlowable, "drawOn"):
                _draw_blocks(
                    Mock(),
                    [[_PlacedBlock(block, 0, 0)], []],
                    page_width=page_width,
                    page_height=800,
                    margin_x=margin_x,
                    margin_bottom=25,
                    first_page=True,
                    content_top=700,
                )

        self.assertEqual(draw_marker.call_count, 1)
        actual_number_right_edge = draw_marker.call_args.args[2]
        self.assertAlmostEqual(
            actual_number_right_edge,
            expected_number_right_edge,
            places=4,
        )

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

    def test_question_text_stays_above_bottom_margin_for_a4_and_a5(self):
        original_draw_on = RTLTextFlowable.drawOn
        for paper, margin_bottom in (("a4", 35), ("a5", 25)):
            for question_count in (20, 60, 150):
                questions = tuple(
                    Question(
                        "בבא מציעא",
                        "",
                        1,
                        f"שאלה קצרה מספר {index + 1}",
                        ("תשובה ראשונה", "תשובה שנייה", "תשובה שלישית", ""),
                        "rashi",
                        2,
                    )
                    for index in range(question_count)
                )
                result = ExamResult(
                    "בבא מציעא",
                    "rashi",
                    "בדיקת שוליים",
                    "",
                    questions,
                    paper,
                )
                drawn_y = []

                def track_draw_on(flowable, pdf_canvas, x, y, _sW=0):
                    drawn_y.append(y)
                    return original_draw_on(flowable, pdf_canvas, x, y, _sW)

                with patch.object(RTLTextFlowable, "drawOn", new=track_draw_on):
                    data = build_exam_pdf(result)

                self.assertTrue(data.startswith(b"%PDF-"))
                self.assertTrue(drawn_y)
                self.assertGreaterEqual(
                    min(drawn_y),
                    margin_bottom,
                    f"{paper} with {question_count} questions crossed the {margin_bottom}pt bottom margin; "
                    f"lowest text position was {min(drawn_y):.2f}pt.",
                )

    def test_pdf_can_be_created_when_an_answer_slot_is_blank(self):
        question = Question("בבא מציעא", "יח.", 18, "שאלה", ("תשובה א", "", "תשובה ג", ""), "rashi", 2)
        result = ExamResult("בבא מציעא", "rashi", "מבחן", "", (question,), "a5")
        data = build_exam_pdf(result)
        self.assertTrue(data.startswith(b"%PDF-"))


    def test_layout_exam_returns_shared_pdf_word_layout_plan(self):
        question = Question("בבא מציעא", "יח.", 18, "שאלה לדוגמה", ("תשובה א", "תשובה ב", "", ""), "rashi", 2)
        result = ExamResult("בבא מציעא", "rashi", "מבחן בבא מציעא", "", (question,), "a4")
        layout = layout_exam(result)
        self.assertEqual(tuple(layout["page_size"]), (layout["page_width"], layout["page_height"]))
        self.assertGreater(layout["page_width"], 500)
        self.assertEqual(layout["pages"][0][0][0].block.question, question)
        self.assertAlmostEqual(
            layout["column_width"],
            (layout["page_width"] - 2 * layout["margin_x"] - layout["gutter"]) / 2,
        )


if __name__ == "__main__":
    unittest.main()
