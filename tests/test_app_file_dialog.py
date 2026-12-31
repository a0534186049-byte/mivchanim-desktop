from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import webview

from app import Api


class FakeWindow:
    def __init__(self, selected=None):
        self.selected = selected
        self.dialog_type = None
        self.dialog_kwargs = None

    def create_file_dialog(self, dialog_type, **kwargs):
        self.dialog_type = dialog_type
        self.dialog_kwargs = kwargs
        return self.selected


class FileDialogCompatibilityTests(unittest.TestCase):
    @patch("app.load_settings", return_value={})
    @patch("app.get_installed_printers", return_value=([], None))
    def test_choose_excel_uses_pywebview_open_dialog(self, _printers, _settings):
        window = FakeWindow(selected=None)
        api = Api()
        api.attach_window(window)

        result = api.choose_excel()

        self.assertEqual(window.dialog_type, webview.FileDialog.OPEN)
        self.assertFalse(result["ok"])
        self.assertTrue(result["cancelled"])
        self.assertEqual(
            window.dialog_kwargs["file_types"],
            ("Excel Workbook (*.xlsx)",),
        )

    @patch("app.load_settings", return_value={})
    @patch("app.get_installed_printers", return_value=([], None))
    @patch("app.save_settings")
    @patch("app.load_questions", return_value=([], ["בבא מציעא"], "נטען בהצלחה."))
    def test_selected_excel_is_loaded_and_saved(
        self, _load_questions, _save_settings, _printers, _settings
    ):
        with tempfile.TemporaryDirectory() as folder:
            excel_path = Path(folder) / "questions.xlsx"
            excel_path.write_bytes(b"test")
            window = FakeWindow(selected=(str(excel_path),))
            api = Api()
            api.attach_window(window)

            result = api.choose_excel()

            self.assertEqual(window.dialog_type, webview.FileDialog.OPEN)
            self.assertTrue(result["ok"])
            self.assertEqual(api.excel_path, str(excel_path.resolve()))
            self.assertEqual(api.categories, ["בבא מציעא"])
            self.assertEqual(result["selected_category"], "")
            self.assertEqual(result["status"], "נטענו 0 שאלות.")
            _load_questions.assert_called_once_with(str(excel_path))


if __name__ == "__main__":
    unittest.main()
