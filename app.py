from __future__ import annotations

import ctypes
import json
import os
from pathlib import Path
import random
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from exam_logic import ExamInputError, ExamResult, generate_exam
from excel_loader import ExcelLoadError, load_questions
from pdf_builder import build_exam_pdf


APP_NAME = "מערכת מבחנים"
BG = "#e8e4da"
PANEL = "#fbf8f0"
NAVY = "#17283f"
NAVY_LIGHT = "#243a56"
GOLD = "#b69a62"
GOLD_PALE = "#e8dbb7"
INK = "#24231f"
MUTED = "#716c61"
RED = "#9f3b32"
GREEN = "#47664d"


def resource_path(relative: str) -> Path:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return root / relative


def settings_path() -> Path:
    base = Path(os.environ.get("APPDATA") or Path.home() / ".config")
    folder = base / APP_NAME
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "settings.json"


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


def register_private_font() -> None:
    font_paths = [
        resource_path("assets/FrankRuhlLibre-Regular.ttf"),
        resource_path("assets/FrankRuhlLibre-Bold.ttf"),
    ]
    if sys.platform != "win32":
        return
    try:
        # The fonts are loaded privately for this process; they are not installed system-wide.
        for font_path in font_paths:
            if font_path.is_file():
                ctypes.windll.gdi32.AddFontResourceExW(str(font_path), 0x10, 0)
    except Exception:
        pass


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
        dc.StartDoc("מערכת מבחנים")
        started = True
        printable_width = dc.GetDeviceCaps(win32con.HORZRES)
        printable_height = dc.GetDeviceCaps(win32con.VERTRES)
        for page in document:
            page_width, page_height = page.get_size()
            scale = min(printable_width / page_width, printable_height / page_height)
            bitmap = page.render(scale=scale, rotation=0).to_pil().convert("RGB")
            dib = ImageWin.Dib(bitmap)
            dc.StartPage()
            dib.draw(dc.GetHandleOutput(), (0, 0, printable_width, printable_height))
            dc.EndPage()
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


class ExamApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(APP_NAME)
        self.geometry("1100x820")
        self.minsize(880, 680)
        self.configure(bg=BG)
        self.option_add("*Font", ("Frank Ruhl Libre", 11))
        register_private_font()

        self.questions = []
        self.categories: list[str] = []
        self.excel_path: str | None = None
        self.pdf_bytes: bytes | None = None
        self.current_result: ExamResult | None = None
        self.preview_photos = []
        self.settings = load_settings()
        self.printers, default_printer = get_installed_printers()

        self.category_var = tk.StringVar()
        self.mode_var = tk.StringVar(value="rashi")
        self.range1_from_var = tk.StringVar()
        self.range1_to_var = tk.StringVar()
        self.range2_from_var = tk.StringVar()
        self.range2_to_var = tk.StringVar()
        self.qpp_var = tk.StringVar(value="1")
        self.total_var = tk.StringVar(value="5")
        self.gapat_var = tk.StringVar(value="5")
        self.paper_var = tk.StringVar(value="a4")
        self.printer_var = tk.StringVar(value=default_printer or (self.printers[0] if self.printers else ""))
        self.file_label_var = tk.StringVar(value="עדיין לא נבחר קובץ Excel")
        self.status_var = tk.StringVar(value="בחר קובץ Excel כדי להתחיל.")

        self._configure_styles()
        self._show_editor()

        saved_path = self.settings.get("last_excel")
        if saved_path and Path(saved_path).is_file():
            self._load_excel(saved_path, show_errors=True)
        elif not saved_path:
            self.after(250, self._prompt_first_file)
        else:
            self.status_var.set("קובץ Excel האחרון אינו נמצא. יש לבחור קובץ מחדש.")

    def _configure_styles(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TCombobox", padding=7, fieldbackground="#fffdf8", background="#fffdf8")
        style.configure("TEntry", padding=7, fieldbackground="#fffdf8")
        style.configure("TButton", padding=(12, 8), font=("Frank Ruhl Libre", 11, "bold"))
        style.configure("Gold.TButton", background=GOLD, foreground=NAVY, borderwidth=0)
        style.map("Gold.TButton", background=[("active", "#c6ac77")])
        style.configure("Navy.TButton", background=NAVY, foreground="#ffffff", borderwidth=0)
        style.map("Navy.TButton", background=[("active", NAVY_LIGHT)])
        style.configure("Light.TButton", background="#eee8da", foreground=NAVY, borderwidth=1)
        style.configure("TCheckbutton", background=PANEL)

    def _label(self, parent, text: str, *, size: int = 11, color: str = INK, bold: bool = False) -> tk.Label:
        return tk.Label(
            parent,
            text=text,
            bg=parent.cget("bg"),
            fg=color,
            font=("Frank Ruhl Libre", size, "bold" if bold else "normal"),
            anchor="e",
            justify="right",
        )

    def _panel(self, parent, **kwargs) -> tk.Frame:
        return tk.Frame(parent, bg=PANEL, highlightbackground="#d4c7a8", highlightthickness=1, **kwargs)

    def _entry(self, parent, variable: tk.StringVar, width: int = 14) -> tk.Entry:
        return tk.Entry(
            parent,
            textvariable=variable,
            width=width,
            justify="right",
            relief="flat",
            bg="#fffdf8",
            fg=INK,
            insertbackground=NAVY,
            font=("Frank Ruhl Libre", 12),
            highlightthickness=1,
            highlightbackground="#c9c0ae",
            highlightcolor=GOLD,
        )

    def _show_editor(self) -> None:
        if hasattr(self, "main_frame"):
            self.main_frame.destroy()
        self.main_frame = tk.Frame(self, bg=BG)
        self.main_frame.pack(fill="both", expand=True)

        header = tk.Frame(self.main_frame, bg=NAVY, height=116)
        header.pack(fill="x")
        header.pack_propagate(False)
        seal = tk.Canvas(header, width=76, height=76, bg=NAVY, highlightthickness=0)
        seal.pack(side="right", padx=(30, 22), pady=17)
        seal.create_oval(5, 5, 71, 71, outline=GOLD, width=2)
        seal.create_oval(10, 10, 66, 66, outline="#8f784d", width=1)
        seal.create_text(38, 39, text="מ", fill="#f0dfb8", font=("Frank Ruhl Libre", 31, "bold"))
        title_box = tk.Frame(header, bg=NAVY)
        title_box.pack(side="right", fill="y", pady=17)
        tk.Label(title_box, text="בס״ד", bg=NAVY, fg=GOLD_PALE, font=("Frank Ruhl Libre", 10), anchor="e").pack(anchor="e")
        tk.Label(title_box, text=APP_NAME, bg=NAVY, fg="#fffaf0", font=("Frank Ruhl Libre", 25, "bold"), anchor="e").pack(anchor="e")
        tk.Label(title_box, text="יצירת מבחנים להדפסה מתוך מאגר שאלות Excel", bg=NAVY, fg="#d2c7b0", font=("Frank Ruhl Libre", 11), anchor="e").pack(anchor="e")

        content = tk.Frame(self.main_frame, bg=BG)
        content.pack(fill="both", expand=True, padx=28, pady=22)

        file_panel = self._panel(content)
        file_panel.pack(fill="x", pady=(0, 16))
        file_inner = tk.Frame(file_panel, bg=PANEL)
        file_inner.pack(fill="x", padx=18, pady=15)
        file_actions = tk.Frame(file_inner, bg=PANEL)
        file_actions.pack(side="right")
        ttk.Button(file_actions, text="בחר קובץ Excel", style="Gold.TButton", command=self._choose_excel).pack(side="right")
        self._label(file_inner, "מאגר השאלות", size=13, color=NAVY, bold=True).pack(side="right", padx=(0, 18))
        tk.Label(file_panel, textvariable=self.file_label_var, bg=PANEL, fg=MUTED, font=("Frank Ruhl Libre", 10), anchor="e", justify="right", wraplength=760).pack(fill="x", padx=20, pady=(0, 12))

        form_panel = self._panel(content)
        form_panel.pack(fill="both", expand=True)
        tk.Label(form_panel, text="הגדרות המבחן", bg=PANEL, fg=NAVY, font=("Frank Ruhl Libre", 16, "bold"), anchor="e").pack(fill="x", padx=20, pady=(16, 10))

        form = tk.Frame(form_panel, bg=PANEL)
        form.pack(fill="both", expand=True, padx=20, pady=(0, 10))
        form.grid_columnconfigure(0, weight=1)
        form.grid_columnconfigure(1, weight=1)

        self._field_combo(form, "קטגוריה / מסכת", self.category_var, self.categories, 0, 1, state="readonly")
        mode_combo = self._field_combo(form, "סוג מבחן", self.mode_var, [("רש״י — גמרא ורש״י", "rashi"), ("גפ״ת — גמרא, רש״י ותוספות", "gapat")], 0, 0, values_are_pairs=True)
        mode_combo.bind("<<ComboboxSelected>>", self._mode_changed, add="+")

        self._field_pair(form, "טווח א׳ — מדף עד דף", self.range1_from_var, self.range1_to_var, 1, 1)
        self._field_pair(form, "טווח ב׳ — אופציונלי", self.range2_from_var, self.range2_to_var, 1, 0)
        self.qpp_frame = self._field_entry(form, "כמות שאלות רש״י לכל דף", self.qpp_var, 2, 1)
        self.total_frame = self._field_entry(form, "כמות שאלות כוללת במבחן גפ״ת", self.total_var, 2, 0)
        self.gapat_frame = self._field_entry(form, "מתוכן — כמות שאלות גפ״ת", self.gapat_var, 3, 0)
        self._field_combo(form, "גודל דף להדפסה", self.paper_var, [("A4", "a4"), ("A5 — חוברת", "a5")], 3, 1, values_are_pairs=True)

        footer = tk.Frame(form_panel, bg=PANEL)
        footer.pack(fill="x", padx=20, pady=(4, 18))
        ttk.Button(footer, text="צור מבחן", style="Navy.TButton", command=self._generate).pack(side="right")
        tk.Label(footer, textvariable=self.status_var, bg=PANEL, fg=MUTED, font=("Frank Ruhl Libre", 10), anchor="e", justify="right").pack(side="right", padx=16, fill="x", expand=True)
        self._mode_changed()

    def _field_combo(self, parent, label: str, variable: tk.StringVar, choices: list, row: int, column: int, *, values_are_pairs: bool = False, state: str = "readonly"):
        frame = tk.Frame(parent, bg=PANEL)
        frame.grid(row=row, column=column, sticky="nsew", padx=9, pady=9)
        self._label(frame, label, color=NAVY, bold=True).pack(fill="x", pady=(0, 5))
        if values_are_pairs:
            label_to_value = {item[0]: item[1] for item in choices}
            value_to_label = {item[1]: item[0] for item in choices}
            display_var = tk.StringVar(value=value_to_label.get(variable.get(), choices[0][0] if choices else ""))
            combo = ttk.Combobox(frame, textvariable=display_var, values=list(label_to_value), state=state, justify="right", font=("Frank Ruhl Libre", 11))

            def apply_selection(_event=None, model=variable, shown=display_var, mapping=label_to_value):
                model.set(mapping.get(shown.get(), model.get()))

            def sync_label(*_args, model=variable, shown=display_var, mapping=value_to_label):
                value = model.get()
                if value in mapping and shown.get() != mapping[value]:
                    shown.set(mapping[value])

            combo.bind("<<ComboboxSelected>>", apply_selection)
            variable.trace_add("write", sync_label)
        else:
            combo = ttk.Combobox(frame, textvariable=variable, values=choices, state=state, justify="right", font=("Frank Ruhl Libre", 11))
        combo.pack(fill="x")
        return combo

    def _field_pair(self, parent, label: str, first: tk.StringVar, second: tk.StringVar, row: int, column: int) -> None:
        frame = tk.Frame(parent, bg=PANEL)
        frame.grid(row=row, column=column, sticky="nsew", padx=9, pady=9)
        self._label(frame, label, color=NAVY, bold=True).pack(fill="x", pady=(0, 5))
        line = tk.Frame(frame, bg=PANEL)
        line.pack(fill="x")
        self._label(line, "מ־", color=MUTED).pack(side="right", padx=7)
        self._entry(line, first, 10).pack(side="right", fill="x", expand=True)
        self._label(line, "עד", color=MUTED).pack(side="right", padx=7)
        self._entry(line, second, 10).pack(side="right", fill="x", expand=True)

    def _field_entry(self, parent, label: str, variable: tk.StringVar, row: int, column: int) -> tk.Frame:
        frame = tk.Frame(parent, bg=PANEL)
        frame.grid(row=row, column=column, sticky="nsew", padx=9, pady=9)
        self._label(frame, label, color=NAVY, bold=True).pack(fill="x", pady=(0, 5))
        entry = self._entry(frame, variable, 12)
        entry.pack(anchor="e")
        return frame

    def _prompt_first_file(self) -> None:
        if self.excel_path is None:
            self._choose_excel()

    def _choose_excel(self) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            title="בחירת מאגר שאלות Excel",
            filetypes=[("קובצי Excel", "*.xlsx"), ("כל הקבצים", "*.*")],
        )
        if path:
            self._load_excel(path, show_errors=True)

    def _load_excel(self, path: str, *, show_errors: bool) -> None:
        try:
            questions, categories, status = load_questions(path)
        except ExcelLoadError as exc:
            self.status_var.set("טעינת קובץ Excel נכשלה.")
            if show_errors:
                messagebox.showerror("שגיאה בטעינת Excel", str(exc), parent=self)
            return
        self.questions = questions
        self.categories = categories
        self.excel_path = str(Path(path).resolve())
        self.file_label_var.set(self.excel_path)
        self.category_var.set(categories[0] if categories else "")
        save_settings({**self.settings, "last_excel": self.excel_path})
        self.settings["last_excel"] = self.excel_path
        self.status_var.set(status)
        self._refresh_category_choices()

    def _refresh_category_choices(self) -> None:
        def walk(parent):
            for child in parent.winfo_children():
                yield child
                yield from walk(child)

        for widget in walk(self.main_frame):
            if isinstance(widget, ttk.Combobox) and widget.cget("textvariable") == str(self.category_var):
                widget.configure(values=self.categories)

    def _mode_changed(self, _event=None) -> None:
        mode = self.mode_var.get()
        # Values stored in the variables remain stable even though combo labels are Hebrew.
        is_gapat = mode == "gapat"
        for widget in (self.total_frame, self.gapat_frame):
            widget.grid() if is_gapat else widget.grid_remove()
        self.qpp_frame.grid() if not is_gapat else self.qpp_frame.grid_remove()

    def _generate(self) -> None:
        if not self.questions or not self.excel_path:
            messagebox.showwarning("בחירת מאגר שאלות", "יש לבחור קובץ Excel תקין לפני יצירת מבחן.", parent=self)
            return
        try:
            mode = self.mode_var.get()
            result = generate_exam(
                self.questions,
                category=self.category_var.get(),
                mode=mode,
                range1_from=self.range1_from_var.get(),
                range1_to=self.range1_to_var.get(),
                range2_from=self.range2_from_var.get(),
                range2_to=self.range2_to_var.get(),
                questions_per_page=int(self.qpp_var.get() or "1"),
                total_questions=int(self.total_var.get() or "5"),
                gapat_questions=int(self.gapat_var.get() or "0"),
                paper=self.paper_var.get(),
                rng=random.Random(),
            )
            pdf_bytes = build_exam_pdf(result)
        except (ExamInputError, ValueError, RuntimeError) as exc:
            messagebox.showerror("לא ניתן ליצור מבחן", str(exc), parent=self)
            self.status_var.set("יצירת המבחן לא הושלמה.")
            return
        self.current_result = result
        self.pdf_bytes = pdf_bytes
        self._show_preview()

    def _show_preview(self) -> None:
        if self.main_frame.winfo_exists():
            self.main_frame.destroy()
        self.main_frame = tk.Frame(self, bg=BG)
        self.main_frame.pack(fill="both", expand=True)

        toolbar = tk.Frame(self.main_frame, bg=NAVY, height=82)
        toolbar.pack(fill="x")
        toolbar.pack_propagate(False)
        actions = tk.Frame(toolbar, bg=NAVY)
        actions.pack(side="right", padx=18, pady=18)
        ttk.Button(actions, text="חזרה לעריכה", style="Light.TButton", command=self._show_editor).pack(side="right", padx=4)
        ttk.Button(actions, text="הגרל מחדש", style="Light.TButton", command=self._generate).pack(side="right", padx=4)
        ttk.Button(actions, text="שמור PDF", style="Gold.TButton", command=self._save_pdf).pack(side="right", padx=4)
        ttk.Button(actions, text="הדפס", style="Navy.TButton", command=self._print).pack(side="right", padx=4)
        heading = tk.Frame(toolbar, bg=NAVY)
        heading.pack(side="right", padx=15, pady=17)
        tk.Label(heading, text="תצוגה מקדימה", bg=NAVY, fg="#fffaf0", font=("Frank Ruhl Libre", 18, "bold"), anchor="e").pack(anchor="e")
        tk.Label(heading, text=(self.current_result.title if self.current_result else ""), bg=NAVY, fg=GOLD_PALE, font=("Frank Ruhl Libre", 10), anchor="e").pack(anchor="e")

        printer_bar = tk.Frame(self.main_frame, bg="#f4efe4", height=46)
        printer_bar.pack(fill="x")
        printer_bar.pack_propagate(False)
        tk.Label(printer_bar, text="מדפסת:", bg="#f4efe4", fg=NAVY, font=("Frank Ruhl Libre", 10, "bold")).pack(side="right", padx=(18, 6), pady=9)
        printer_combo = ttk.Combobox(printer_bar, textvariable=self.printer_var, values=self.printers, state="readonly", width=42, justify="right")
        printer_combo.pack(side="right", pady=8)

        outer = tk.Frame(self.main_frame, bg=BG)
        outer.pack(fill="both", expand=True, padx=22, pady=16)
        canvas_frame = tk.Frame(outer, bg=BG)
        canvas_frame.pack(fill="both", expand=True)
        scrollbar = ttk.Scrollbar(canvas_frame, orient="vertical")
        scrollbar.pack(side="right", fill="y")
        self.preview_canvas = tk.Canvas(canvas_frame, bg="#d9d4c9", highlightthickness=0, yscrollcommand=scrollbar.set)
        self.preview_canvas.pack(side="left", fill="both", expand=True)
        scrollbar.configure(command=self.preview_canvas.yview)
        self.preview_canvas.bind("<MouseWheel>", lambda event: self.preview_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units"))
        self.preview_canvas.bind("<Configure>", self._center_preview)
        self.preview_inner = tk.Frame(self.preview_canvas, bg="#d9d4c9")
        self.preview_window = self.preview_canvas.create_window((0, 0), window=self.preview_inner, anchor="n")
        self.preview_inner.bind("<Configure>", lambda _e: self.preview_canvas.configure(scrollregion=self.preview_canvas.bbox("all")))
        self.preview_photos = []
        self.after(80, self._render_preview_pages)

    def _center_preview(self, event) -> None:
        self.preview_canvas.coords(self.preview_window, event.width // 2, 16)

    def _render_preview_pages(self) -> None:
        try:
            import pypdfium2 as pdfium
            from PIL import ImageTk

            document = pdfium.PdfDocument(self.pdf_bytes)
            for page_number, page in enumerate(document, start=1):
                bitmap = page.render(scale=0.88)
                image = bitmap.to_pil().convert("RGB")
                photo = ImageTk.PhotoImage(image)
                self.preview_photos.append(photo)
                wrap = tk.Frame(self.preview_inner, bg="#ffffff", highlightbackground="#b9ae98", highlightthickness=1)
                wrap.pack(pady=(0, 22))
                tk.Label(wrap, image=photo, bg="#ffffff", borderwidth=0).pack()
                tk.Label(wrap, text=f"עמוד {page_number}", bg="#ffffff", fg=MUTED, font=("Frank Ruhl Libre", 9)).pack(fill="x", pady=(2, 5))
            document.close()
        except Exception as exc:
            messagebox.showerror("תצוגה מקדימה", f"לא ניתן להציג את ה־PDF.\n{exc}", parent=self)

    def _save_pdf(self) -> None:
        if not self.pdf_bytes or not self.current_result:
            return
        suggested = "מבחן.pdf"
        path = filedialog.asksaveasfilename(
            parent=self,
            title="שמירת מבחן כ־PDF",
            defaultextension=".pdf",
            initialfile=suggested,
            filetypes=[("קובץ PDF", "*.pdf")],
        )
        if not path:
            return
        try:
            Path(path).write_bytes(self.pdf_bytes)
            messagebox.showinfo("נשמר בהצלחה", f"קובץ ה־PDF נשמר בהצלחה:\n{path}", parent=self)
        except OSError as exc:
            messagebox.showerror("שגיאה בשמירה", f"לא ניתן לשמור את הקובץ.\n{exc}", parent=self)

    def _print(self) -> None:
        if not self.pdf_bytes or not self.current_result:
            return
        if not self.printers:
            messagebox.showwarning("אין מדפסת", "לא נמצאה מדפסת מותקנת במחשב. ניתן לשמור את המבחן כ־PDF.", parent=self)
            return
        try:
            print_pdf_bytes(self.pdf_bytes, self.printer_var.get(), self.current_result.paper)
            messagebox.showinfo("ההדפסה נשלחה", "המבחן נשלח למדפסת שנבחרה.", parent=self)
        except Exception as exc:
            messagebox.showerror("שגיאה בהדפסה", f"לא ניתן להדפיס את המבחן.\n{exc}\n\nאפשר לשמור את המבחן כ־PDF ולנסות שוב.", parent=self)


if __name__ == "__main__":
    app = ExamApp()
    app.mainloop()
