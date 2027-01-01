import time
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from app import Api


class FakeWindow:
    def __init__(self):
        self.state = "maximized"
        self.calls = []

    def maximize(self):
        self.calls.append("maximize")
        self.state = "maximized"

    def restore(self):
        self.calls.append("restore")
        self.state = "normal"

    def minimize(self):
        self.calls.append("minimize")
        self.state = "minimized"

    def destroy(self):
        self.calls.append("destroy")


class WindowStabilityTests(unittest.TestCase):
    def make_api(self):
        with patch("app.load_settings", return_value={}), patch("app.get_installed_printers", return_value=([], None)):
            api = Api()
        window = FakeWindow()
        api.attach_window(window)
        return api, window

    def test_toggle_uses_real_native_state_after_external_restore_and_minimize(self):
        api, window = self.make_api()
        with patch("app.native_window_state", side_effect=lambda win: win.state):
            self.assertTrue(api.get_window_state()["maximized"])
            self.assertEqual(api.toggle_window()["state"], "normal")
            self.assertEqual(api.toggle_window()["state"], "maximized")
            window.state = "normal"  # an OS/taskbar restore, not our button
            self.assertEqual(api.toggle_window()["state"], "maximized")
            self.assertEqual(api.minimize_window()["state"], "minimized")
            self.assertEqual(api.toggle_window()["state"], "normal")
            self.assertEqual(window.calls, ["restore", "maximize", "maximize", "minimize", "restore"])

    def test_multiple_actions_and_errors_do_not_close_window(self):
        api, window = self.make_api()
        with patch("app.native_window_state", side_effect=lambda win: win.state):
            with patch.object(window, "restore", side_effect=RuntimeError("restore failed")):
                self.assertFalse(api.toggle_window()["ok"])
            self.assertNotIn("destroy", window.calls)
            self.assertEqual(api.toggle_window()["state"], "normal")
            self.assertTrue(api.close_window()["ok"])
            self.assertEqual(window.calls[-1], "destroy")

    def test_native_document_operations_are_serialized(self):
        api, window = self.make_api()
        api.current_result = SimpleNamespace(title='מבחן', subtitle='')
        api.pdf_bytes = b'pdf'
        state = {"running": 0, "max": 0}
        guard = Lock()
        def operation(*args):
            with guard:
                state["running"] += 1
                state["max"] = max(state["max"], state["running"])
            time.sleep(.03)
            with guard:
                state["running"] -= 1
            return {"ok": True}
        def word_operation(result):
            operation()
            return b"word"
        with TemporaryDirectory() as folder:
            target = Path(folder) / "test.docx"
            with patch.object(window, "create_file_dialog", return_value=(str(target),), create=True), patch.object(api, "_update_preview", side_effect=operation), patch.object(api, "_generate_exam", side_effect=operation), patch("app.build_exam_docx", side_effect=word_operation), patch.object(api, "_print_exam", side_effect=operation):
                with ThreadPoolExecutor(max_workers=4) as pool:
                    tasks = [pool.submit(api.update_preview, {}), pool.submit(api.generate_exam, {}), pool.submit(api.save_word), pool.submit(api.print_exam)]
                    self.assertTrue(all(task.result()["ok"] for task in tasks))
            self.assertEqual(target.read_bytes(), b"word")
        self.assertEqual(state["max"], 1)


    def test_word_modal_dialog_does_not_hold_document_lock(self):
        api, window = self.make_api()
        api.current_result = SimpleNamespace(title='מבחן', subtitle='')
        api.pdf_bytes = b'pdf'
        def try_lock():
            acquired = api._document_lock.acquire(timeout=.5)
            if acquired:
                api._document_lock.release()
            return acquired
        def dialog(*args, **kwargs):
            with ThreadPoolExecutor(max_workers=1) as pool:
                self.assertTrue(pool.submit(try_lock).result())
            return None
        with patch.object(window, "create_file_dialog", side_effect=dialog, create=True):
            self.assertTrue(api.save_word()["cancelled"])


if __name__ == "__main__":
    unittest.main()
