import ast
import json
import logging
import threading
import unittest
from pathlib import Path

from build.patch_pywebview import patch_source

SOURCE = """
class EdgeChrome:
    def evaluate_js(self, script, parse_json):
        self.webview.Invoke(function)
        semaphore.acquire()
    def on_webview_ready(self):
        self.webview.CoreWebView2.SourceChanged += self.on_source_changed
"""


class Generic:
    def __class_getitem__(cls, _item):
        return cls

    def __new__(cls, callback=None):
        return callback


class FakeTask:
    def __init__(self, fault=False, raw=False, payload=None):
        self.fault = fault
        self.raw = raw
        self.payload = payload

    @property
    def Result(self):
        if self.fault:
            raise RuntimeError("synthetic failed task")
        if self.payload is not None:
            return self.payload
        if self.raw:
            return json.dumps({"ok": True})
        return json.dumps(json.dumps({"ok": True}))

    def ContinueWith(self, callback, _scheduler):
        callback(self)


class FakeView:
    IsDisposed = False

    def __init__(self, invoke_required=True, fault=False, raw=False, payload=None):
        self.InvokeRequired = invoke_required
        self.fault = fault
        self.raw = raw
        self.payload = payload
        self.scheduled = 0

    def BeginInvoke(self, callback):
        self.scheduled += 1
        callback()

    def ExecuteScriptAsync(self, _script):
        return FakeTask(self.fault, self.raw, self.payload)


class StabilityTests(unittest.TestCase):
    def test_patch_guards_unexpected_version(self):
        with self.assertRaises(RuntimeError):
            patch_source(SOURCE.replace("semaphore.acquire()", "pass"))

    def test_patch_is_idempotent_and_preserves_results(self):
        patched = patch_source(SOURCE)
        self.assertEqual(patched, patch_source(patched))
        namespace = dict(logging=logging, json=json, Semaphore=threading.Semaphore,
                         Action=Generic, Task=Generic, String=str)
        exec(patched, namespace)
        chrome = namespace["EdgeChrome"]()
        chrome.syncContextTaskScheduler = None
        chrome.webview = FakeView()
        self.assertEqual({"ok": True}, chrome.evaluate_js("test", True))
        self.assertEqual(1, chrome.webview.scheduled)
        chrome.webview = FakeView(raw=True)
        self.assertEqual({"ok": True}, chrome.evaluate_js("test", True))
        chrome.webview = FakeView(payload='null')
        self.assertIsNone(chrome.evaluate_js('undefined', True))
        chrome.webview = FakeView(payload=json.dumps('not-json'))
        self.assertEqual('not-json', chrome.evaluate_js('test', True))
        chrome.webview = FakeView(payload=json.dumps('keep raw'))
        self.assertEqual('keep raw', chrome.evaluate_js('test', False))
        chrome.webview = FakeView(fault=True)
        self.assertIsNone(chrome.evaluate_js("test", True))
        chrome.webview = FakeView(invoke_required=False)
        self.assertIsNone(chrome.evaluate_js("test", True))
        self.assertEqual(0, chrome.webview.scheduled)
        # Fire-and-forget GUI calls still schedule work but never wait for it.
        self.assertIsNone(chrome.evaluate_js('test', False))

    def test_public_api_exposes_only_declared_methods(self):
        source = Path("app.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
        create_calls = [n for n in ast.walk(main) if isinstance(n, ast.Call)
                        and isinstance(n.func, ast.Attribute) and n.func.attr == "create_window"]
        self.assertEqual(1, len(create_calls))
        self.assertNotIn("js_api", [kw.arg for kw in create_calls[0].keywords])
        expose_calls = [n for n in ast.walk(main) if isinstance(n, ast.Call)
                        and isinstance(n.func, ast.Attribute) and n.func.attr == "expose"]
        self.assertEqual(1, len(expose_calls))
        self.assertTrue({"get_initial_state", "update_preview", "generate_exam", "save_pdf", "save_word", "print_exam", "frontend_ready"}
                        <= {arg.attr for arg in expose_calls[0].args})

if __name__ == "__main__":
    unittest.main()
