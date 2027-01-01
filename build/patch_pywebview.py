"""Bound the pinned pywebview 6.2.1 EdgeChromium bridge wait during builds."""
import ast
from importlib.metadata import distribution
from pathlib import Path

PINNED_VERSION = "6.2.1"
REPLACEMENT = '''
    def evaluate_js(self, script: str, parse_json: bool):
        # WebView2 requires the GUI message pump to remain free. Post work rather
        # than synchronously invoking the GUI, and never wait indefinitely.
        diag = logging.getLogger("pywebview.mivchanim")
        result = None
        completed = Semaphore(0)

        def _done(task):
            nonlocal result
            try:
                value = json.loads(task.Result)
                result = value
                if parse_json and value is not None:
                    try:
                        result = json.loads(value)
                    except (TypeError, ValueError):
                        # Preserve the pinned backend's fallback for non-JSON values.
                        result = value
            except Exception as exc:
                diag.warning("WebView2 script completion failed: %s", type(exc).__name__)
            finally:
                completed.release()

        def _schedule():
            try:
                self.webview.ExecuteScriptAsync(script).ContinueWith(
                    Action[Task[String]](_done), self.syncContextTaskScheduler
                )
            except Exception as exc:
                diag.warning("WebView2 script scheduling failed: %s", type(exc).__name__)
                completed.release()

        try:
            if self.webview.IsDisposed:
                return None
            if not self.webview.InvokeRequired:
                # A GUI callback cannot synchronously wait for its own completion.
                if parse_json:
                    diag.warning("Refused synchronous WebView2 evaluation on GUI thread")
                    return None
                _schedule()
                return None
            self.webview.BeginInvoke(Action(_schedule))
            if not completed.acquire(timeout=30):
                diag.warning("WebView2 script completion timed out")
                return None
            return result
        except Exception as exc:
            diag.warning("WebView2 script dispatch failed: %s", type(exc).__name__)
            return None

    def _mivchanim_process_failed(self, sender, args):
        logging.getLogger("pywebview.mivchanim").warning(
            "WebView2 process failed: %s", args.ProcessFailedKind
        )

    def _mivchanim_browser_exited(self, sender, args):
        logging.getLogger("pywebview.mivchanim").info(
            "WebView2 browser process exited: %s", args.BrowserProcessExitKind
        )

'''
EVENT_MARKER = "        self.webview.CoreWebView2.SourceChanged += self.on_source_changed"
EVENTS = '''
        try:
            core = self.webview.CoreWebView2
            core.ProcessFailed += self._mivchanim_process_failed
            core.Environment.BrowserProcessExited += self._mivchanim_browser_exited
            logging.getLogger("pywebview.mivchanim").info(
                "WebView2 runtime=%s", core.Environment.BrowserVersionString
            )
        except Exception as exc:
            logging.getLogger("pywebview.mivchanim").warning(
                "WebView2 process diagnostics unavailable: %s", type(exc).__name__
            )
'''


def patch_source(source: str) -> str:
    if "def _mivchanim_process_failed(" in source:
        return source
    tree = ast.parse(source)
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "EdgeChrome")
    method = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == "evaluate_js")
    lines = source.splitlines(keepends=True)
    old = "".join(lines[method.lineno - 1:method.end_lineno])
    if "semaphore.acquire()" not in old or "self.webview.Invoke(" not in old:
        raise RuntimeError("Unexpected pywebview bridge source; refusing unverified patch")
    if source.count(EVENT_MARKER) != 1:
        raise RuntimeError("Unexpected pywebview event source")
    new_source = "".join(lines[:method.lineno - 1]) + REPLACEMENT.lstrip("\n") + "".join(lines[method.end_lineno:])
    new_source = new_source.replace(EVENT_MARKER, EVENTS.lstrip("\n") + EVENT_MARKER, 1)
    compile(new_source, "<patched-edgechromium>", "exec")
    return new_source


def main() -> None:
    pkg = distribution("pywebview")
    if pkg.version != PINNED_VERSION:
        raise RuntimeError(f"Expected pywebview {PINNED_VERSION}, got {pkg.version}")
    path = Path(pkg.locate_file("webview/platforms/edgechromium.py"))
    original = path.read_text(encoding="utf-8")
    patched = patch_source(original)
    path.write_text(patched, encoding="utf-8")
    print("Verified and hardened pinned EdgeChromium bridge")


if __name__ == "__main__":
    main()
