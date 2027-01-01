from __future__ import annotations

import base64
from io import BytesIO
import json
import threading
import os
from pathlib import Path
import random
import re
import sys

import webview
from stability import configure_diagnostics, logger, start_window_watchdog, stop_window_watchdog

from app_utils import ExamApp, _add_pdf_terminal_periods, _parse_integer_field

from exam_logic import ExamInputError, ExamResult, format_hebrew_gematria, generate_exam
from excel_loader import ExcelLoadError, load_questions
from pdf_builder import build_exam_pdf
from word_builder import build_exam_docx

APP_NAME = "מבחנון"
APP_DATA_NAME = "מערכת מבחנים"
BG = "#082A32"


def resource_path(relative: str) -> Path:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return root / relative


def settings_path() -> Path:
    # Keep the former settings folder so existing Excel paths remain available.
    base = Path(os.environ.get("APPDATA") or Path.home() / ".config")
    folder = base / APP_DATA_NAME
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "settings.json"



def native_window_state(window):
    """Query Win32 directly; don't access a WinForms Handle from a JS worker."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        user32.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
        user32.EnumWindows.restype = wintypes.BOOL
        user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
        user32.GetWindow.restype = wintypes.HWND
        user32.IsWindowVisible.argtypes = [wintypes.HWND]
        user32.IsWindowVisible.restype = wintypes.BOOL
        handles = []
        @callback_type
        def collect(hwnd, _):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            # Main visible, unowned window of this process rather than modal dialogs.
            if pid.value == os.getpid() and user32.IsWindowVisible(hwnd) and not user32.GetWindow(hwnd, 4):
                handles.append(hwnd)
            return True

        user32.EnumWindows(collect, 0)
        if not handles:
            return None
        hwnd = handles[0]
        user32.IsZoomed.argtypes = [wintypes.HWND]
        user32.IsZoomed.restype = wintypes.BOOL
        user32.IsIconic.argtypes = [wintypes.HWND]
        user32.IsIconic.restype = wintypes.BOOL
        if user32.IsIconic(hwnd):
            return "minimized"
        return "maximized" if user32.IsZoomed(hwnd) else "normal"
    except Exception:
        return None


def load_settings() -> dict:
    path = settings_path()
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_settings(values: dict) -> None:
    path = settings_path()
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(values, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def get_installed_printers() -> tuple[list[str], str | None]:
    if sys.platform != "win32":
        return [], None
    try:
        import win32print
        flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
        names = sorted({item[2] for item in win32print.EnumPrinters(flags) if len(item) > 2 and item[2]})
        try:
            default = win32print.GetDefaultPrinter()
        except Exception:
            default = None
        return names, default
    except Exception:
        return [], None


def print_pdf_bytes(pdf_bytes: bytes, printer_name: str, paper: str) -> None:
    if sys.platform != "win32":
        raise RuntimeError("הדפסה ישירה זמינה בגרסת Windows בלבד. ניתן לשמור את המבחן כ־PDF.")
    import win32con
    import win32gui
    import win32print
    import win32ui
    from PIL import ImageWin
    import pypdfium2 as pdfium

    if not printer_name:
        raise RuntimeError("יש לבחור מדפסת.")
    printer = win32print.OpenPrinter(printer_name)
    try:
        info = win32print.GetPrinter(printer, 2)
        devmode = info.get("pDevMode")
        if devmode is not None:
            devmode.Fields |= win32con.DM_PAPERSIZE | win32con.DM_ORIENTATION
            devmode.PaperSize = win32con.DMPAPER_A4 if paper == "a4" else win32con.DMPAPER_A5
            devmode.Orientation = win32con.DMORIENT_PORTRAIT
        hdc = win32gui.CreateDC("WINSPOOL", printer_name, devmode)
    finally:
        win32print.ClosePrinter(printer)

    dc = win32ui.CreateDCFromHandle(hdc)
    document = pdfium.PdfDocument(pdf_bytes)
    started = False
    try:
        dc.StartDoc(APP_NAME)
        started = True
        printable_width = dc.GetDeviceCaps(win32con.HORZRES)
        printable_height = dc.GetDeviceCaps(win32con.VERTRES)
        for page in document:
            page_width, page_height = page.get_size()
            scale = min(printable_width / page_width, printable_height / page_height)
            native_bitmap = page.render(scale=scale, rotation=0)
            try:
                image = native_bitmap.to_pil().convert("RGB")
                try:
                    dib = ImageWin.Dib(image)
                    dc.StartPage()
                    dib.draw(dc.GetHandleOutput(), (0, 0, printable_width, printable_height))
                    dc.EndPage()
                finally:
                    image.close()
            finally:
                native_bitmap.close()
                page.close()
        dc.EndDoc()
        started = False
    except Exception:
        if started:
            try:
                dc.AbortDoc()
            except Exception:
                pass
        raise
    finally:
        try:
            dc.DeleteDC()
        except Exception:
            pass
        document.close()


class Api:
    """Bridge between the local HTML interface and the existing exam engine."""

    def __init__(self) -> None:
        self._window_ref = None
        self._document_lock = threading.RLock()
        self._window_lock = threading.Lock()
        self._window_state = "maximized"
        self.settings = load_settings()
        self.questions = []
        self.categories: list[str] = []
        self.excel_path: str | None = None
        self.current_result: ExamResult | None = None
        self.pdf_bytes: bytes | None = None
        logger.info("Printer discovery started")
        self.printers, self.default_printer = get_installed_printers()
        logger.info("Printer discovery completed")

    def attach_window(self, window) -> None:
        self._window_ref = window
        # Track changes initiated by the taskbar, keyboard, or the OS as well.
        events = getattr(window, "events", None)
        if events is not None:
            events.maximized += self._on_maximized
            events.restored += self._on_restored
            events.minimized += self._on_minimized
            events.closed += self._on_closed

    def _on_maximized(self):
        self._window_state = native_window_state(self._window_ref) or "maximized"

    def _on_restored(self):
        self._window_state = native_window_state(self._window_ref) or "normal"

    def _on_minimized(self):
        self._window_state = native_window_state(self._window_ref) or "minimized"

    def _on_closed(self):
        logger.info("Window closed normally")

    def _window(self):
        if self._window_ref is None:
            self._window_ref = webview.active_window()
        if self._window_ref is None:
            raise RuntimeError("חלון התוכנה אינו זמין.")
        return self._window_ref

    def get_window_state(self):
        try:
            state = native_window_state(self._window()) or self._window_state
            return {"ok": True, "state": state, "maximized": state == "maximized"}
        except Exception as exc:
            logger.exception("Unable to read window state")
            return {"ok": False, "message": str(exc)}

    def minimize_window(self):
        with self._window_lock:
            try:
                self._window().minimize()
                self._window_state = "minimized"
                return self.get_window_state()
            except Exception as exc:
                logger.exception("Minimize failed")
                return {"ok": False, "message": str(exc)}

    def toggle_window(self):
        with self._window_lock:
            try:
                window = self._window()
                current = native_window_state(window) or self._window_state
                if current in ("maximized", "minimized"):
                    window.restore()
                    self._window_state = "normal"
                else:
                    window.maximize()
                    self._window_state = "maximized"
                return self.get_window_state()
            except Exception as exc:
                logger.exception("Window maximize/restore failed")
                return {"ok": False, "message": str(exc)}

    def close_window(self):
        # The native confirmation prevents accidental closes from a stray click.
        try:
            self._window().destroy()
            return {"ok": True}
        except Exception as exc:
            logger.exception("Window close failed")
            return {"ok": False, "message": str(exc)}

    def _load_excel(self, path: str, preserve_category: str = "") -> dict:
        questions, categories, status = load_questions(path)
        self.questions = questions
        self.categories = categories
        self.excel_path = str(Path(path).expanduser().resolve())
        save_settings({**self.settings, "last_excel": self.excel_path})
        self.settings["last_excel"] = self.excel_path
        selected = preserve_category if preserve_category in categories else ""
        return {
            "ok": True, "categories": categories, "question_count": len(questions),
            "excel_path": self.excel_path, "selected_category": selected, "status": status,
        }

    def _state(self) -> dict:
        return {
            "categories": self.categories, "question_count": len(self.questions),
            "excel_path": self.excel_path or "", "printers": self.printers,
            "default_printer": self.default_printer or "",
            "status": f"נטענו {len(self.questions)} שאלות." if self.questions else "בחר קובץ Excel כדי להתחיל.",
        }

    def frontend_ready(self) -> dict:
        logger.info("Frontend initialized")
        return {"ok": True}

    def get_initial_state(self) -> dict:
        logger.info("Initial state started")
        state = self._state()
        saved_path = self.settings.get("last_excel")
        if saved_path and Path(saved_path).is_file():
            try:
                loaded = self._load_excel(saved_path)
                state.update(loaded)
                state["selected_category"] = ""
            except (ExcelLoadError, OSError) as exc:
                state["status"] = "טעינת קובץ Excel נכשלה."
                state["startup_error"] = {
                    "title": "שגיאה בטעינת Excel",
                    "message": str(exc),
                }
        elif saved_path:
            state["status"] = "קובץ Excel האחרון אינו נמצא. יש לבחור קובץ מחדש."
        # Match the former startup flow: prompt only when no file was ever saved.
        state["prompt_for_excel"] = not bool(saved_path)
        preview = self.update_preview({
            "category": "", "range1_from": "", "range1_to": "",
            "range2_from": "", "range2_to": "", "paper": "a4",
        })
        state["pages"] = preview.get("pages", [])
        logger.info("Initial state ready")
        return state

    def choose_excel(self) -> dict:
        try:
            selected = self._window().create_file_dialog(
                webview.FileDialog.OPEN, allow_multiple=False,
                file_types=("Excel Workbook (*.xlsx)",),
            )
            if not selected:
                return {"ok": False, "cancelled": True}
            path = selected[0] if isinstance(selected, (tuple, list)) else selected
            with self._document_lock:
                result = self._load_excel(str(path))
            result["status"] = f"נטענו {len(self.questions)} שאלות."
            return result
        except Exception as exc:
            return {"ok": False, "title": "שגיאה בטעינת Excel", "message": str(exc)}

    def reload_excel(self, selected_category: str = "") -> dict:
        with self._document_lock:
            return self._reload_excel(selected_category)

    def _reload_excel(self, selected_category: str = "") -> dict:
        if not self.excel_path:
            return {
                "ok": False, "title": "לא נבחר קובץ Excel",
                "message": "תחילה יש לבחור קובץ Excel באמצעות הכפתור ״בחר קובץ Excel״.",
            }
        try:
            result = self._load_excel(self.excel_path, selected_category)
            result["status"] = f"נטענו {len(self.questions)} שאלות."
            return result
        except (ExcelLoadError, OSError) as exc:
            return {"ok": False, "title": "שגיאה בטעינת Excel", "message": str(exc)}

    @staticmethod
    def _range_subtitle(data: dict) -> str:
        parts = []
        pairs = (
            (str(data.get("range1_from", "")).strip(), str(data.get("range1_to", "")).strip()),
            (str(data.get("range2_from", "")).strip(), str(data.get("range2_to", "")).strip()),
        )
        for start, end in pairs:
            if start or end:
                try:
                    parts.append(f"מדף {format_hebrew_gematria(start)} עד דף {format_hebrew_gematria(end)}")
                except Exception:
                    continue
        return " | ".join(parts)

    @staticmethod
    def _render_pages(pdf_bytes: bytes) -> list[str]:
        import pypdfium2 as pdfium
        document = pdfium.PdfDocument(pdf_bytes)
        pages: list[str] = []
        try:
            for index in range(len(document)):
                page = document[index]
                try:
                    bitmap = page.render(scale=2.0)
                    try:
                        rendered = bitmap.to_pil().convert("RGB")
                        try:
                            buffer = BytesIO()
                            rendered.save(buffer, format="PNG", optimize=True)
                            pages.append(base64.b64encode(buffer.getvalue()).decode("ascii"))
                        finally:
                            rendered.close()
                    finally:
                        bitmap.close()
                finally:
                    page.close()
        finally:
            document.close()
        return pages

    def update_preview(self, data: dict) -> dict:
        with self._document_lock:
            return self._update_preview(data)

    def _update_preview(self, data: dict) -> dict:
        self.current_result = None
        self.pdf_bytes = None
        paper = data.get("paper", "a4")
        if paper not in {"a4", "a5"}:
            paper = "a4"
        category = str(data.get("category", "") or "").strip()
        title = f"מבחן {category}" if category else ""
        result = ExamResult(
            category=category, mode="rashi", title=title,
            subtitle=self._range_subtitle(data), questions=(), paper=paper,
            requested_question_count=0, missing_question_count=0,
        )
        try:
            pdf_bytes = build_exam_pdf(result)
            return {"ok": True, "pages": self._render_pages(pdf_bytes)}
        except Exception as exc:
            return {"ok": False, "title": "תצוגה מקדימה", "message": f"לא ניתן להציג את ה־PDF.\n{exc}"}

    def generate_exam(self, data: dict) -> dict:
        with self._document_lock:
            return self._generate_exam(data)

    def _generate_exam(self, data: dict) -> dict:
        self.current_result = None
        self.pdf_bytes = None
        if not self.questions or not self.excel_path:
            return {"ok": False, "title": "בחירת מאגר שאלות", "message": "יש לבחור קובץ Excel תקין לפני יצירת מבחן."}
        category = str(data.get("category", "") or "").strip()
        if not category:
            return {"ok": False, "title": "חסרה בחירה", "message": "יש לבחור מסכת לפני יצירת המבחן."}
        mode = str(data.get("mode", "") or "")
        if mode not in {"rashi", "gapat"}:
            return {"ok": False, "title": "חסרה בחירה", "message": "יש לבחור סוג מבחן לפני יצירת המבחן."}
        paper = data.get("paper", "a4")
        if paper not in {"a4", "a5"}:
            paper = "a4"
        try:
            result = generate_exam(
                self.questions, category=category, mode=mode,
                range1_from=str(data.get("range1_from", "")),
                range1_to=str(data.get("range1_to", "")),
                range2_from=str(data.get("range2_from", "")),
                range2_to=str(data.get("range2_to", "")),
                questions_per_page=1,
                rashi_total_questions=_parse_integer_field(data.get("rashi_total", ""), "כמות שאלות במבחן רש״י", 10),
                total_questions=_parse_integer_field(data.get("gapat_total", ""), "כמות השאלות הכוללת בגפ״ת", 5),
                gapat_questions=_parse_integer_field(data.get("gapat_count", ""), "כמות שאלות גפ״ת", 0),
                paper=paper, rng=random.Random(),
            )
            pdf_bytes = build_exam_pdf(_add_pdf_terminal_periods(result))
            pages = self._render_pages(pdf_bytes)
            self.current_result = result
            self.pdf_bytes = pdf_bytes
            warning = None
            if result.missing_question_count:
                warning = {
                    "title": "נוצר מבחן עם פחות שאלות מהמבוקש",
                    "message": (
                        f"ביקשת {result.requested_question_count} שאלות, אך נמצאו רק {len(result.questions)}. "
                        f"חסרות {result.missing_question_count} שאלות. אפשר ללחוץ על ״טען Excel מחדש״ לאחר שמירת שינויים בקובץ ולנסות שוב."
                    ),
                    "kind": "warning",
                }
            return {"ok": True, "pages": pages, "warning": warning, "status": "המבחן נוצר בהצלחה."}
        except Exception as exc:
            logger.exception("Exam generation failed")
            return {"ok": False, "title": "לא ניתן ליצור מבחן", "message": str(exc)}

    def save_pdf(self) -> dict:
        with self._document_lock:
            pdf_bytes, result = self.pdf_bytes, self.current_result
        if not pdf_bytes or not result:
            return {"ok": False, "title": "שמירת PDF", "message": "אין כרגע מבחן מוכן לשמירה."}
        try:
            documents = Path.home() / "Documents"
            initial_dir = str(documents if documents.is_dir() else Path.home())
            path = self._window().create_file_dialog(
                webview.FileDialog.SAVE,
                directory=initial_dir,
                save_filename=ExamApp._suggested_pdf_name(result),
                file_types=("PDF file (*.pdf)",),
            )
            if not path:
                return {"ok": False, "cancelled": True}
            target = path[0] if isinstance(path, (tuple, list)) else path
            if not str(target).lower().endswith(".pdf"):
                target = str(target) + ".pdf"
            Path(target).write_bytes(pdf_bytes)
            return {
                "ok": True, "status": "המבחן נשמר בהצלחה.", "title": "נשמר בהצלחה",
                "message": f"קובץ ה־PDF נשמר בהצלחה:\n{target}",
            }
        except Exception as exc:
            return {"ok": False, "title": "שגיאה בשמירה", "message": f"לא ניתן לשמור את הקובץ.\n{exc}"}

    @staticmethod
    def _suggested_word_name(result: ExamResult) -> str:
        name = result.title + ((" – " + result.subtitle) if result.subtitle else "")
        name = re.sub(r'[\\/:*?"<>|]', "-", name).strip(" .-")
        return (name or "מבחן") + ".docx"

    def save_word(self) -> dict:
        with self._document_lock:
            result, pdf_bytes = self.current_result, self.pdf_bytes
        if not result or not pdf_bytes:
            return {"ok": False, "title": "שמירת Word", "message": "אין כרגע מבחן מוכן לשמירה."}
        try:
            documents = Path.home() / "Documents"
            initial_dir = str(documents if documents.is_dir() else Path.home())
            path = self._window().create_file_dialog(
                webview.FileDialog.SAVE,
                directory=initial_dir,
                save_filename=self._suggested_word_name(result),
                file_types=("מסמך Word (*.docx)",),
            )
            if not path:
                return {"ok": False, "cancelled": True}
            target = path[0] if isinstance(path, (tuple, list)) else path
            if not str(target).lower().endswith(".docx"):
                target = str(target) + ".docx"
            # Use the same approved editable document generator as the original main.
            with self._document_lock:
                word_bytes = build_exam_docx(result)
            Path(target).write_bytes(word_bytes)
            return {
                "ok": True, "status": "המבחן נשמר כקובץ Word בהצלחה.", "title": "נשמר בהצלחה",
                "message": f"קובץ ה־Word נשמר בהצלחה:\n{target}",
            }
        except Exception as exc:
            return {"ok": False, "title": "שגיאה בשמירה", "message": f"לא ניתן לשמור את הקובץ.\n{exc}"}

    def print_exam(self, printer_name: str = "") -> dict:
        with self._document_lock:
            return self._print_exam(printer_name)

    def _print_exam(self, printer_name: str = "") -> dict:
        if not self.pdf_bytes or not self.current_result:
            return {"ok": False, "title": "אין מבחן להדפסה", "message": "תחילה יש ליצור מבחן."}
        if not self.printers:
            return {"ok": False, "title": "אין מדפסת", "message": "לא נמצאה מדפסת מותקנת במחשב. ניתן לשמור את המבחן כ־PDF."}
        try:
            print_pdf_bytes(self.pdf_bytes, printer_name, self.current_result.paper)
            return {"ok": True, "title": "ההדפסה נשלחה", "message": "המבחן נשלח למדפסת שנבחרה."}
        except Exception as exc:
            return {
                "ok": False, "title": "שגיאה בהדפסה",
                "message": f"לא ניתן להדפיס את המבחן.\n{exc}\n\nאפשר לשמור את המבחן כ־PDF ולנסות שוב.",
            }


def main() -> None:
    configure_diagnostics(settings_path().parent)
    webview.settings["DRAG_REGION_DIRECT_TARGET_ONLY"] = True
    api = Api()
    window = webview.create_window(
        APP_NAME, url=str(resource_path("web/index.html")),
        width=1020, height=650, min_size=(820, 520), maximized=True,
        background_color=BG, text_select=False, frameless=True, easy_drag=False,
        confirm_close=True, localization={"global.quitConfirmation": "האם לסגור את מבחנון?"},
    )
    api.attach_window(window)
    window.expose(api.get_initial_state, api.choose_excel, api.reload_excel, api.update_preview, api.generate_exam, api.save_pdf, api.save_word, api.print_exam, api.frontend_ready, api.get_window_state, api.minimize_window, api.toggle_window, api.close_window)
    window.events.closed += stop_window_watchdog
    start_window_watchdog()
    try:
        webview.start(gui="edgechromium", debug=False)
        logger.info("WebView loop exited")
    except Exception as exc:
        logger.exception("WebView startup or runtime failure")
        import ctypes
        if sys.platform == "win32":
            ctypes.windll.user32.MessageBoxW(
                0,
                "לא ניתן להפעיל את ממשק התוכנה.\nיש לוודא שרכיב Microsoft Edge WebView2 Runtime מותקן.\n\n" + str(exc),
                APP_NAME,
                0x10,
            )
        raise


if __name__ == "__main__":
    main()
