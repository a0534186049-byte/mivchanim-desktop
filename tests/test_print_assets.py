from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
CSS = (ROOT / "ui" / "style.css").read_text(encoding="utf-8")
JS = (ROOT / "ui" / "print-probe.js").read_text(encoding="utf-8")


class PrintAssetTests(unittest.TestCase):
    def test_document_is_hebrew_rtl(self):
        self.assertIn('<html lang="he" dir="rtl"', HTML)

    def test_has_a4_and_a5_options(self):
        self.assertIn('value="a4"', HTML)
        self.assertIn('value="a5"', HTML)
        self.assertIn("@page", CSS)

    def test_print_controls_are_hidden(self):
        self.assertIn(".no-print { display: none !important; }", CSS)

    def test_question_blocks_are_not_split(self):
        self.assertIn("break-inside: avoid", CSS)
        self.assertIn("page-break-inside: avoid", CSS)

    def test_has_two_explicit_test_pages(self):
        self.assertIn('class="paper first-page"', HTML)
        self.assertIn('class="paper second-page"', HTML)

    def test_both_actions_use_the_print_pipeline(self):
        self.assertIn("window.print()", JS)
        self.assertIn('openPrintDialog("printer")', JS)
        self.assertIn('openPrintDialog("pdf")', JS)

    def test_no_remote_font_or_script_dependencies(self):
        self.assertNotRegex(HTML + CSS + JS, re.compile(r"https?://", re.IGNORECASE))
        self.assertNotIn("@import url(", CSS)


if __name__ == "__main__":
    unittest.main()
