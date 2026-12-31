import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import webview
from docx import Document
from lxml import etree

from app import Api
from exam_logic import Question


class SaveDialog:
    def __init__(self, selected):
        self.selected = selected
        self.calls = []

    def create_file_dialog(self, dialog_type, **kwargs):
        self.calls.append((dialog_type, kwargs))
        return self.selected


class WordExportIntegrationTests(unittest.TestCase):
    def make_api(self):
        with patch("app.load_settings", return_value={}), patch("app.get_installed_printers", return_value=([], None)):
            return Api()

    def generate(self, api, paper="a4"):
        api.excel_path = "questions.xlsx"
        api.questions = [Question("בבא מציעא", "יח.", 18, "מצא 12 שטרות?",
                                    ("תשובה 1", "תשובה 2", "", "תשובה 4."), "rashi", 2)]
        result = api.generate_exam({"category": "בבא מציעא", "mode": "rashi", "rashi_total": "1", "paper": paper})
        self.assertTrue(result["ok"], result)
        self.assertTrue(result["pages"])
        self.assertTrue(api.pdf_bytes.startswith(b"%PDF"))
        return api.current_result

    def test_save_word_from_generated_exam_preserves_pdf_and_rtl(self):
        for paper in ("a4", "a5"):
            with self.subTest(paper=paper), tempfile.TemporaryDirectory() as folder:
                api = self.make_api()
                source = self.generate(api, paper)
                original_pdf = api.pdf_bytes
                target = Path(folder) / "exam"
                dialog = SaveDialog((str(target),))
                api.attach_window(dialog)
                result = api.save_word()
                self.assertTrue(result["ok"], result)
                self.assertEqual(dialog.calls[0][0], webview.FileDialog.SAVE)
                self.assertTrue(dialog.calls[0][1]["save_filename"].endswith(".docx"))
                path = target.with_suffix(".docx")
                self.assertTrue(path.is_file())
                doc = Document(path)
                self.assertIsNotNone(doc.tables[0])
                ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
                with ZipFile(path) as z:
                    root = etree.fromstring(z.read("word/document.xml"))
                    runs = root.xpath("//w:t/text()", namespaces=ns)
                    text = "".join(runs)
                    self.assertIn("מצא 12 שטרות", text)
                    self.assertIn("תשובה 1.", text)
                    self.assertIn("תשובה 2.", text)
                    self.assertIn("תשובה 4.", text)
                    self.assertTrue(root.xpath("//w:rPr/w:rtl", namespaces=ns))
                    self.assertIn("word/fonts/font1.odttf", z.namelist())
                self.assertEqual(api.pdf_bytes, original_pdf)
                self.assertIs(api.current_result, source)
                self.assertEqual(source.questions[0].question, "מצא 12 שטרות?")

    def test_cancellation_and_unavailable_exam(self):
        api = self.make_api()
        dialog = SaveDialog(None)
        api.attach_window(dialog)
        self.assertFalse(api.save_word()["ok"])
        self.assertFalse(dialog.calls)
        self.generate(api)
        self.assertEqual(api.save_word(), {"ok": False, "cancelled": True})
        self.assertEqual(len(dialog.calls), 1)

    def test_word_button_matches_toolbar_and_calls_bridge_without_beta(self):
        root = Path(__file__).resolve().parents[1]
        html = (root / "web/index.html").read_text(encoding="utf-8")
        js = (root / "web/app.js").read_text(encoding="utf-8")
        self.assertIn('class="tool-button" id="save-word-button" type="button" disabled', html)
        self.assertIn("שמור Word", html)
        self.assertNotIn("בטא", html)
        self.assertIn('$("save-word-button").addEventListener("click", saveWord)', js)
        self.assertIn('$("save-word-button").disabled = !generated', js)
        self.assertIn("await api.save_word()", js)


if __name__ == "__main__":
    unittest.main()
