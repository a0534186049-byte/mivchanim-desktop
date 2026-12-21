from __future__ import annotations

import ctypes
import json
import os
from pathlib import Path
import random
import re
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from exam_logic import ExamInputError, ExamResult, generate_exam
from excel_loader import ExcelLoadError, load_questions
from pdf_builder import build_exam_pdf
from exam_logic import format_hebrew_gematria


APP_NAME = "מערכת מבחנים"
BG = "#F4F8F8"
PANEL = "#FFFFFF"
NAVY = "#0F4C5C"
NAVY_LIGHT = "#1F9A9A"
GOLD = "#C5A467"
GOLD_PALE = "#F4E8C9"
TEAL_DARK = "#0F4C5C"
TEAL = "#1F9A9A"
TEAL_SOFT = "#70C5BE"
MINT = "#E4F2F0"
INK = "#263C3C"
MUTED = "#637978"
RED = "#B04B55"
GREEN = "#2E7770"
FONT_NAME = "David Libre"


def _parse_integer_field(value: str, field_label: str, default: int) -> int:
    text = str(value or "").strip()
    if not text:
        return default
    if not text.isdecimal():
        raise ExamInputError(f"בשדה {field_label} יש להזין מספרים בלבד.")
    return int(text)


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
        resource_path("assets/DavidLibre-Regular.ttf"),
        resource_path("assets/DavidLibre-Bold.ttf"),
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



def _rounded_points(x1,y1,x2,y2,radius):
    r=max(5,min(radius,(x2-x1)/2,(y2-y1)/2))
    return [x1+r,y1,x2-r,y1,x2,y1,x2,y1+r,x2,y2-r,x2,y2,
            x2-r,y2,x1+r,y2,x1,y2,x1,y2-r,x1,y1+r,x1,y1]


class RoundedPanel(tk.Frame):
    def __init__(self,master,*,fill=PANEL,outer_bg=BG,border="#C8DEDA",radius=17,**kwargs):
        super().__init__(master,bg=outer_bg,bd=0,highlightthickness=0,**kwargs)
        self.fill,self.outer_bg,self.border,self.radius=fill,outer_bg,border,radius
        self.canvas=tk.Canvas(self,bg=outer_bg,bd=0,highlightthickness=0)
        self.canvas.place(x=0,y=0,relwidth=1,relheight=1)
        self.canvas.tk.call("lower", self.canvas._w)
        self.bind("<Configure>",self.redraw,add="+")
    def redraw(self,_event=None):
        self.canvas.delete("panel")
        w,h=self.winfo_width(),self.winfo_height()
        if w>4 and h>4:
            self.canvas.create_polygon(_rounded_points(1,1,w-2,h-2,self.radius),smooth=True,
                splinesteps=24,fill=self.fill,outline=self.border,tags="panel")


class RoundedEntry(tk.Frame):
    def __init__(self,master,variable,width=14):
        bg=master.cget("bg")
        super().__init__(master,bg=bg,bd=0,highlightthickness=0,width=width*10,height=38)
        self.pack_propagate(False)
        self.canvas=tk.Canvas(self,bg=bg,bd=0,highlightthickness=0)
        self.canvas.place(x=0,y=0,relwidth=1,relheight=1)
        self.focused=False
        self.entry=tk.Entry(self,textvariable=variable,justify="right",relief="flat",bd=0,
            bg="#FFFFFF",fg=INK,insertbackground=TEAL_DARK,font=(FONT_NAME,12),highlightthickness=0)
        self.entry.place(x=10,y=5,relwidth=1,width=-20,relheight=1,height=-10)
        self.bind("<Configure>",self.redraw,add="+")
        self.entry.bind("<FocusIn>",lambda _e:self.set_focus(True),add="+")
        self.entry.bind("<FocusOut>",lambda _e:self.set_focus(False),add="+")
        self.redraw()
    def set_focus(self,value):
        self.focused=value
        self.redraw()
    def redraw(self,_event=None):
        self.canvas.delete("entry")
        w,h=self.winfo_width(),self.winfo_height()
        if w>4 and h>4:
            self.canvas.create_polygon(_rounded_points(1,1,w-2,h-2,12),smooth=True,
                splinesteps=20,fill="#FFFFFF",outline=TEAL if self.focused else "#C8DEDA",
                width=2 if self.focused else 1,tags="entry")


class RoundedCombo(tk.Frame):
    def __init__(self,master,*,textvariable,values,state="readonly",width=28):
        bg=master.cget("bg")
        super().__init__(master,bg=bg,bd=0,highlightthickness=0,height=40,width=max(180,width*8))
        self.pack_propagate(False)
        self.variable,self.values,self.state,self.popup=textvariable,list(values),state,None
        self._extra_traces = []
        self.canvas=tk.Canvas(self,bg=bg,bd=0,highlightthickness=0,cursor="hand2")
        self.canvas.place(x=0,y=0,relwidth=1,relheight=1)
        self.label=tk.Label(self,textvariable=self.variable,bg="#FFFFFF",fg=INK,
            font=(FONT_NAME,11),anchor="e",cursor="hand2")
        self.label.place(x=12,y=3,relwidth=1,width=-42,relheight=1,height=-6)
        self.arrow=tk.Canvas(self,bg="#FFFFFF",bd=0,highlightthickness=0,cursor="hand2")
        self.arrow.place(relx=1,x=-32,y=2,width=28,height=36)
        self.arrow.create_line(7,14,14,21,21,14,fill=TEAL,width=2.2,capstyle="round",joinstyle="round")
        for item in (self,self.canvas,self.label,self.arrow):
            item.bind("<Button-1>",self.open_popup,add="+")
        self.bind("<Configure>",self.redraw,add="+")
        self._trace = self.variable.trace_add("write",lambda *_:self.redraw())
        self.bind("<Destroy>",self._on_destroy,add="+")
        self.redraw()

    def add_variable_trace(self, variable, callback):
        trace_id = variable.trace_add("write", callback)
        self._extra_traces.append((variable, trace_id))
        return trace_id

    def _on_destroy(self,event):
        if event.widget is not self:
            return
        traces = [(self.variable, self._trace), *self._extra_traces]
        for variable, trace_id in traces:
            if trace_id:
                try:
                    variable.trace_remove("write", trace_id)
                except tk.TclError:
                    pass
        self._trace = None
        self._extra_traces.clear()
        self.close_popup()

    def configure_values(self,values):
        self.values=list(values)
        self.redraw()

    def redraw(self,_event=None):
        self.canvas.delete("combo")
        w,h=self.winfo_width(),self.winfo_height()
        if w>4 and h>4:
            self.canvas.create_polygon(_rounded_points(1,1,w-2,h-2,12),smooth=True,
                splinesteps=20,fill="#FFFFFF",outline="#C8DEDA",tags="combo")

    def open_popup(self,_event=None):
        if self.state=="disabled" or not self.values:
            return
        if self.popup is not None:
            self.close_popup()
            return

        popup=tk.Toplevel(self)
        self.popup=popup
        popup.overrideredirect(True)
        popup.configure(bg=BG)

        card=RoundedPanel(popup,fill="#FFFFFF",outer_bg=BG,border="#B9D8D3",radius=13)
        card.pack(fill="both",expand=True)
        inner=tk.Frame(card,bg="#FFFFFF")
        inner.pack(fill="both",expand=True,padx=7,pady=7)

        row_count=min(len(self.values),8)
        listbox=tk.Listbox(
            inner,
            height=row_count,
            justify="right",
            activestyle="none",
            exportselection=False,
            relief="flat",
            borderwidth=0,
            bg="#FFFFFF",
            fg=INK,
            selectbackground=MINT,
            selectforeground=INK,
            font=(FONT_NAME,11),
        )
        for index,value in enumerate(self.values):
            listbox.insert(tk.END,value)
            if value == self.variable.get():
                listbox.selection_set(index)
                listbox.activate(index)
                listbox.see(index)

        scrollbar=ttk.Scrollbar(inner,orient="vertical",command=listbox.yview)
        listbox.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="left",fill="y")
        listbox.pack(side="right",fill="both",expand=True)

        def choose_clicked(event):
            index=listbox.nearest(event.y)
            if 0 <= index < len(self.values):
                self.choose(self.values[index])
            return "break"

        def choose_active(_event=None):
            selection=listbox.curselection()
            index=selection[0] if selection else listbox.index(tk.ACTIVE)
            if index != tk.NONE and 0 <= index < len(self.values):
                self.choose(self.values[index])
            return "break"

        def scroll_popup(event):
            units=int(-event.delta/120)
            if units == 0 and event.delta:
                units=-1 if event.delta > 0 else 1
            if units:
                listbox.yview_scroll(units,"units")
            return "break"

        def schedule_focus_check(_event=None):
            try:
                popup.after(1,lambda:self._close_popup_if_focus_left(popup))
            except tk.TclError:
                pass

        listbox.bind("<ButtonRelease-1>",choose_clicked,add="+")
        listbox.bind("<Return>",choose_active,add="+")
        listbox.bind("<Escape>",lambda _e:(self.close_popup(),"break")[1],add="+")
        listbox.bind("<MouseWheel>",scroll_popup,add="+")
        scrollbar.bind("<MouseWheel>",scroll_popup,add="+")
        popup.bind("<Escape>",lambda _e:(self.close_popup(),"break")[1],add="+")
        popup.bind("<FocusOut>",schedule_focus_check,add="+")

        popup.update_idletasks()
        screen_width=popup.winfo_screenwidth()
        screen_height=popup.winfo_screenheight()
        width=min(max(self.winfo_width(),210),max(1,screen_width-16))
        height=min(popup.winfo_reqheight(),max(1,screen_height-16))
        x=max(8,min(self.winfo_rootx(),screen_width-width-8))
        below_y=self.winfo_rooty()+self.winfo_height()+4
        if below_y+height <= screen_height-8:
            y=below_y
        else:
            y=max(8,self.winfo_rooty()-height-4)
        if y+height > screen_height-8:
            y=max(8,screen_height-height-8)
        popup.geometry("%dx%d+%d+%d"%(width,height,x,y))
        popup.focus_force()
        listbox.focus_set()

    def _close_popup_if_focus_left(self,popup):
        if self.popup is not popup:
            return
        try:
            if not popup.winfo_exists():
                self.popup=None
                return
            focused=popup.focus_get()
            popup_path=str(popup)
            if focused is None:
                self.close_popup()
                return
            focused_path=str(focused)
            if focused_path != popup_path and not focused_path.startswith(popup_path+"."):
                self.close_popup()
        except tk.TclError:
            self.popup=None

    def choose(self,value):
        self.variable.set(value)
        self.event_generate("<<ComboboxSelected>>")
        self.close_popup()

    def close_popup(self):
        popup,self.popup=self.popup,None
        if popup is not None:
            try:
                if popup.winfo_exists():
                    popup.destroy()
            except tk.TclError:
                pass

class RoundedButton(tk.Frame):
    STYLES={"primary":(TEAL_DARK,"#FFFFFF","#1D6870"),
            "accent":(TEAL,"#FFFFFF","#218787"),
            "soft":(MINT,TEAL_DARK,"#CBE8E4"),
            "light":("#FFFFFF",TEAL_DARK,"#E7F4F1")}
    def __init__(self,master,*,text,command,variant="primary",width=None):
        bg=master.cget("bg")
        super().__init__(master,bg=bg,bd=0,highlightthickness=0,height=40,
                         width=width or max(104,len(text)*11+34))
        self.pack_propagate(False)
        self.command=command
        self.text=text
        self.fill,self.foreground,self.hover=self.STYLES.get(variant,self.STYLES["primary"])
        self.canvas=tk.Canvas(self,bg=bg,bd=0,highlightthickness=0,cursor="hand2")
        self.canvas.pack(fill="both",expand=True)
        self.active=False
        for item in (self,self.canvas):
            item.bind("<Button-1>",self.click,add="+")
            item.bind("<Enter>",lambda _e:self.draw(True),add="+")
            item.bind("<Leave>",lambda _e:self.draw(False),add="+")
        self.bind("<Configure>",lambda _e:self.draw(self.active),add="+")
        self.draw(False)
    def draw(self,active):
        self.active=active; self.canvas.delete("button")
        w,h=max(self.winfo_width(),20),max(self.winfo_height(),20)
        fill=self.hover if active else self.fill
        self.canvas.create_polygon(_rounded_points(1,1,w-2,h-2,13),smooth=True,
            splinesteps=20,fill=fill,outline=fill,tags="button")
        self.canvas.create_text(w/2,h/2,text=self.text,fill=self.foreground,
            font=(FONT_NAME,11,"bold"),tags="button")
    def click(self,_event=None):
        if callable(self.command): self.command()


class ScrollableFrame(tk.Frame):
    """A vertically scrollable container for screens taller than the display."""

    def __init__(self, master, *, bg=BG):
        super().__init__(master, bg=bg, bd=0, highlightthickness=0)
        self.canvas = tk.Canvas(self, bg=bg, bd=0, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=bg, bd=0, highlightthickness=0)
        self.window_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._update_scroll_region, add="+")
        self.canvas.bind("<Configure>", self._resize_inner, add="+")
        self.canvas.bind("<MouseWheel>", self._on_mousewheel, add="+")
        self.bind("<Destroy>", self._cleanup, add="+")

    def _update_scroll_region(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _resize_inner(self, event):
        self.canvas.itemconfigure(self.window_id, width=event.width)

    def _on_mousewheel(self, event):
        if not self.winfo_exists():
            return
        units = int(-event.delta / 120)
        if units == 0 and event.delta:
            units = -1 if event.delta > 0 else 1
        if units:
            self.canvas.yview_scroll(units, "units")

    def _cleanup(self, event):
        if event.widget is self:
            try:
                self.canvas.unbind("<MouseWheel>")
            except tk.TclError:
                pass


def show_app_dialog(parent,title,message,kind="error"):
    accent={"error":RED,"warning":TEAL,"success":GREEN,"info":TEAL_DARK}.get(kind,TEAL_DARK)
    dialog=tk.Toplevel(parent); dialog.title(title); dialog.configure(bg=BG)
    dialog.transient(parent); dialog.resizable(False,False)
    width = min(520, max(400, parent.winfo_width()-60))
    estimated_lines = max(2, sum(max(1, (len(line)+58)//59) for line in str(message).splitlines()))
    height = min(520, max(190, 145 + estimated_lines*25))
    x=parent.winfo_rootx()+max(20,(parent.winfo_width()-width)//2)
    y=parent.winfo_rooty()+max(20,(parent.winfo_height()-height)//2)
    dialog.geometry(f"{width}x{height}+{x}+{y}")
    card=RoundedPanel(dialog,fill="#FFFFFF",outer_bg=BG,border="#C8DEDA",radius=18)
    card.pack(fill="both",expand=True,padx=8,pady=8)
    tk.Label(card,text=title,bg="#FFFFFF",fg=accent,font=(FONT_NAME,16,"bold"),
        anchor="e").pack(fill="x",padx=22,pady=(18,8))
    tk.Label(card,text=message,bg="#FFFFFF",fg=INK,font=(FONT_NAME,12),anchor="ne",
        justify="right",wraplength=390).pack(fill="both",expand=True,padx=22,pady=8)
    actions=tk.Frame(card,bg="#FFFFFF"); actions.pack(fill="x",padx=20,pady=(6,16))
    RoundedButton(actions,text="אישור",command=dialog.destroy,variant="accent",width=92).pack(side="left")
    dialog.bind("<Escape>",lambda _e:dialog.destroy())
    dialog.bind("<Return>",lambda _e:dialog.destroy())
    dialog.protocol("WM_DELETE_WINDOW",dialog.destroy)
    dialog.grab_set(); dialog.focus_force(); parent.wait_window(dialog)


class ExamApp(tk.Tk):
    def __init__(self) -> None:
        if sys.platform == "win32":
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(1)
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Mivchanim.App")
            except Exception:
                pass
        super().__init__()
        self.title(APP_NAME)
        self.geometry("1366x768")
        self.minsize(1000, 600)
        if sys.platform == "win32":
            try:
                self.state("zoomed")
            except tk.TclError:
                pass
        self.configure(bg=BG)
        self.option_add("*Font", (FONT_NAME, 10))
        register_private_font()
        self.questions = []
        self.categories: list[str] = []
        self.excel_path: str | None = None
        self.pdf_bytes: bytes | None = None
        self.current_result: ExamResult | None = None
        self.preview_photos = []
        self._preview_render_after_id = None
        self._live_after_id = None
        self._preview_width = 0
        self.settings = load_settings()
        self.printers, default_printer = get_installed_printers()
        self.category_var = tk.StringVar()
        self.mode_var = tk.StringVar(value="")
        self.range1_from_var = tk.StringVar()
        self.range1_to_var = tk.StringVar()
        self.range2_from_var = tk.StringVar()
        self.range2_to_var = tk.StringVar()
        self.qpp_var = tk.StringVar(value="1")
        self.rashi_total_var = tk.StringVar(value="10")
        self.total_var = tk.StringVar(value="5")
        self.gapat_var = tk.StringVar(value="5")
        self.paper_var = tk.StringVar(value="a4")
        self.printer_var = tk.StringVar(value=default_printer or (self.printers[0] if self.printers else ""))
        self.file_label_var = tk.StringVar(value="עדיין לא נבחר קובץ Excel")
        self.status_var = tk.StringVar(value="בחר קובץ Excel כדי להתחיל.")
        self._configure_styles()
        self._build_ui()
        self._install_live_updates()
        if sys.platform == "win32":
            try:
                self.iconbitmap(default=str(resource_path("assets/mivchanim.ico")))
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Mivchanim.App")
            except Exception:
                pass
        saved_path = self.settings.get("last_excel")
        if saved_path and Path(saved_path).is_file():
            self._load_excel(saved_path, show_errors=True)
        elif not saved_path:
            self.after(250, self._prompt_first_file)
        else:
            self.status_var.set("קובץ Excel האחרון אינו נמצא. יש לבחור קובץ מחדש.")
        self.after(350, self._refresh_live_preview)

    def _configure_styles(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TScrollbar", background=MINT, troughcolor=BG, bordercolor=BG,
                        arrowcolor=TEAL_DARK, relief="flat")

    def _label(self, parent, text: str, *, size: int = 10, color: str = INK, bold: bool = False) -> tk.Label:
        return tk.Label(parent, text=text, bg=parent.cget("bg"), fg=color,
                        font=(FONT_NAME, size, "bold" if bold else "normal"),
                        anchor="e", justify="right")

    def _panel(self, parent, **kwargs) -> tk.Frame:
        return RoundedPanel(parent, fill=PANEL, outer_bg=parent.cget("bg"), **kwargs)

    def _entry(self, parent, variable: tk.StringVar, width: int = 14):
        entry = RoundedEntry(parent, variable, width)
        entry.configure(height=34)
        return entry

    def _build_ui(self) -> None:
        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=0, minsize=380)
        self.header = tk.Canvas(self, height=100, bg=NAVY, highlightthickness=0)
        self.header.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.header.bind("<Configure>", self._draw_header, add="+")
        self._draw_header()
        self.preview_side = tk.Frame(self, bg=BG)
        self.preview_side.grid(row=1, column=0, sticky="nsew", padx=(14, 7), pady=12)
        self.preview_side.grid_rowconfigure(1, weight=1)
        self.preview_side.grid_columnconfigure(0, weight=1)
        toolbar = tk.Frame(self.preview_side, bg=BG, height=48)
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.print_button = RoundedButton(toolbar, text="הדפס", command=self._print, variant="light", width=92)
        self.print_button.pack(side="right", padx=4)
        self.save_button = RoundedButton(toolbar, text="שמור PDF", command=self._save_pdf, variant="light", width=105)
        self.save_button.pack(side="right", padx=4)
        self.regenerate_button = RoundedButton(toolbar, text="הגרל מחדש", command=self._regenerate, variant="light", width=110)
        self.regenerate_button.pack(side="right", padx=4)
        self.printer_combo = RoundedCombo(toolbar, textvariable=self.printer_var,
                                          values=self.printers, state="readonly", width=25)
        self.printer_combo.pack(side="left", padx=5)
        tk.Label(toolbar, text="מדפסת:", bg=BG, fg=NAVY, font=(FONT_NAME, 10, "bold")).pack(side="left")
        self.preview_card = RoundedPanel(self.preview_side, fill="#EAF2F1", outer_bg=BG, border="#D5E4E1", radius=16)
        self.preview_card.grid(row=1, column=0, sticky="nsew")
        self.preview_card.grid_rowconfigure(0, weight=1)
        self.preview_card.grid_columnconfigure(0, weight=1)
        self.preview_canvas = tk.Canvas(self.preview_card, bg="#EAF2F1", highlightthickness=0,
                                        yscrollincrement=20)
        self.preview_scrollbar = ttk.Scrollbar(self.preview_card, orient="vertical",
                                                command=self.preview_canvas.yview)
        self.preview_canvas.configure(yscrollcommand=self.preview_scrollbar.set)
        self.preview_scrollbar.grid(row=0, column=1, sticky="ns")
        self.preview_canvas.grid(row=0, column=0, sticky="nsew")
        self.preview_inner = tk.Frame(self.preview_canvas, bg="#EAF2F1")
        self.preview_window = self.preview_canvas.create_window((0, 14), window=self.preview_inner, anchor="n")
        self.preview_inner.bind("<Configure>", lambda _e: self.preview_canvas.configure(
            scrollregion=self.preview_canvas.bbox("all")))
        self.preview_canvas.bind("<Configure>", self._center_preview)
        self.preview_canvas.bind("<MouseWheel>", self._on_preview_wheel, add="+")
        self.editor_side = tk.Frame(self, bg=BG)
        self.editor_side.grid(row=1, column=1, sticky="nsew", padx=(7, 14), pady=12)
        self.editor_side.grid_rowconfigure(0, weight=1)
        self.editor_side.grid_columnconfigure(0, weight=1)
        self.editor_canvas = tk.Canvas(self.editor_side, bg=BG, highlightthickness=0, yscrollincrement=20)
        self.editor_scrollbar = ttk.Scrollbar(self.editor_side, orient="vertical", command=self.editor_canvas.yview)
        self.editor_canvas.configure(yscrollcommand=self.editor_scrollbar.set)
        self.editor_scrollbar.grid(row=0, column=1, sticky="ns")
        self.editor_canvas.grid(row=0, column=0, sticky="nsew")
        self.editor_inner = tk.Frame(self.editor_canvas, bg=BG)
        self.editor_window = self.editor_canvas.create_window((0, 0), window=self.editor_inner, anchor="nw")
        self.editor_inner.bind("<Configure>", lambda _e: self.editor_canvas.configure(
            scrollregion=self.editor_canvas.bbox("all")))
        self.editor_canvas.bind("<Configure>", lambda e: self.editor_canvas.itemconfigure(
            self.editor_window, width=e.width))
        self.editor_canvas.bind("<MouseWheel>", self._on_editor_wheel, add="+")
        self._build_editor_panel()
        self._set_action_state(False)

    def _draw_header(self, _event=None) -> None:
        try:
            from art import make_header
            from PIL import ImageTk
            width = max(600, self.header.winfo_width())
            image = make_header(width, 100)
            self._header_photo = ImageTk.PhotoImage(image)
            self.header.delete("all")
            self.header.create_image(0, 0, image=self._header_photo, anchor="nw")
            self.header.create_text(width-34, 17, text="בס״ד", anchor="ne",
                                    fill="#F4E8C9", font=(FONT_NAME, 10))
            self.header.create_text(width-34, 47, text=APP_NAME, anchor="ne",
                                    fill="#FFFFFF", font=(FONT_NAME, 25, "bold"))
            self.header.create_text(width-34, 77, text="יצירת מבחנים מקצועית למוסדות התורה",
                                    anchor="ne", fill="#D5EBE7", font=(FONT_NAME, 11))
        except Exception:
            self.header.delete("all")
            self.header.create_text(self.header.winfo_width()-24, 48, text=APP_NAME,
                                    anchor="e", fill="white", font=(FONT_NAME, 23, "bold"))

    def _build_editor_panel(self) -> None:
        card = RoundedPanel(self.editor_inner, fill="#FFFFFF", outer_bg=BG, border="#D7E6E3", radius=16)
        card.pack(fill="x", padx=2, pady=2)
        body = tk.Frame(card, bg="#FFFFFF")
        body.pack(fill="x", padx=14, pady=12)
        tk.Label(body, text="פרטי המבחן", bg="#FFFFFF", fg=NAVY,
                 font=(FONT_NAME, 15, "bold"), anchor="e").pack(fill="x", pady=(0, 8))
        self._label(body, "קובץ Excel", color=NAVY, bold=True).pack(fill="x", pady=(3, 3))
        file_buttons = tk.Frame(body, bg="#FFFFFF")
        file_buttons.pack(fill="x")
        RoundedButton(file_buttons, text="בחר קובץ", command=self._choose_excel, variant="accent", width=108).pack(side="right")
        RoundedButton(file_buttons, text="טען מחדש", command=self._reload_excel, variant="soft", width=100).pack(side="right", padx=5)
        tk.Label(body, textvariable=self.file_label_var, bg="#FFFFFF", fg=MUTED,
                 font=(FONT_NAME, 8), anchor="e", justify="right", wraplength=320).pack(fill="x", pady=(5, 8))
        self._field_combo(body, "מסכת", self.category_var,
                          [("בחר מסכת", "")] + [(x, x) for x in self.categories],
                          values_are_pairs=True)
        self._field_combo(body, "סוג מבחן", self.mode_var,
                          [("בחר סוג מבחן", ""), ("רש״י — גמרא ורש״י", "rashi"),
                           ("גפ״ת — גמרא, רש״י ותוספות", "gapat")],
                          values_are_pairs=True)
        self._field_pair(body, "טווח א׳ — מדף עד דף", self.range1_from_var, self.range1_to_var)
        self._field_pair(body, "טווח ב׳ — אופציונלי", self.range2_from_var, self.range2_to_var)
        self.rashi_total_frame = self._field_entry(body, "כמות שאלות במבחן רש״י", self.rashi_total_var)
        self.total_frame = self._field_entry(body, "כמות שאלות כוללת במבחן גפ״ת", self.total_var)
        self.gapat_frame = self._field_entry(body, "מתוכן — כמות שאלות גפ״ת", self.gapat_var)
        self.paper_frame = self._field_combo(body, "גודל דף להדפסה", self.paper_var,
                          [("A4", "a4"), ("A5 — חוברת", "a5")], values_are_pairs=True)
        RoundedButton(body, text="צור מבחן", command=self._generate, variant="primary", width=150).pack(
            fill="x", pady=(12, 7))
        tk.Label(body, textvariable=self.status_var, bg="#FFFFFF", fg=MUTED,
                 font=(FONT_NAME, 9), anchor="e", justify="right", wraplength=320).pack(fill="x")
        self._mode_changed()

    def _field_combo(self, parent, label: str, variable: tk.StringVar, choices: list,
                     *, values_are_pairs: bool = False, state: str = "readonly"):
        frame = tk.Frame(parent, bg="#FFFFFF")
        frame.pack(fill="x", pady=5)
        self._label(frame, label, color=NAVY, bold=True).pack(fill="x", pady=(0, 3))
        if values_are_pairs:
            labels = {item[0]: item[1] for item in choices}
            reverse = {item[1]: item[0] for item in choices}
            shown = tk.StringVar(value=reverse.get(variable.get(), choices[0][0] if choices else "בחר..."))
            combo = RoundedCombo(frame, textvariable=shown, values=list(labels), state=state, width=35)
            combo._label_to_value = labels
            combo._value_to_label = reverse
            combo.bind("<<ComboboxSelected>>", lambda _e, m=variable, v=shown, mp=labels: m.set(mp.get(v.get(), "")), add="+")
            combo.add_variable_trace(variable, lambda *_a, m=variable, v=shown, mp=reverse:
                                     v.set(mp.get(m.get(), choices[0][0] if choices else "")))
        else:
            combo = RoundedCombo(frame, textvariable=variable, values=choices, state=state, width=35)
        combo.configure(height=34)
        combo.pack(fill="x")
        return combo

    def _field_pair(self, parent, label: str, first: tk.StringVar, second: tk.StringVar) -> None:
        frame = tk.Frame(parent, bg="#FFFFFF")
        frame.pack(fill="x", pady=5)
        self._label(frame, label, color=NAVY, bold=True).pack(fill="x", pady=(0, 3))
        line = tk.Frame(frame, bg="#FFFFFF")
        line.pack(fill="x")
        self._label(line, "מ־", color=MUTED).pack(side="right", padx=4)
        self._entry(line, first, 8).pack(side="right", fill="x", expand=True)
        self._label(line, "עד", color=MUTED).pack(side="right", padx=4)
        self._entry(line, second, 8).pack(side="right", fill="x", expand=True)

    def _field_entry(self, parent, label: str, variable: tk.StringVar) -> tk.Frame:
        frame = tk.Frame(parent, bg="#FFFFFF")
        frame.pack(fill="x", pady=5)
        self._label(frame, label, color=NAVY, bold=True).pack(fill="x", pady=(0, 3))
        self._entry(frame, variable, 12).pack(fill="x")
        return frame

    def _install_live_updates(self) -> None:
        variables = (self.category_var, self.mode_var, self.range1_from_var, self.range1_to_var,
                     self.range2_from_var, self.range2_to_var, self.qpp_var, self.rashi_total_var,
                     self.total_var, self.gapat_var, self.paper_var)
        for variable in variables:
            variable.trace_add("write", self._selection_changed)
        self.mode_var.trace_add("write", self._mode_changed)

    def _selection_changed(self, *_args) -> None:
        self.current_result = None
        self.pdf_bytes = None
        self._set_action_state(False)
        self.status_var.set("הבחירות השתנו — יש ליצור מבחן מחדש.")
        if self._live_after_id is not None:
            try:
                self.after_cancel(self._live_after_id)
            except tk.TclError:
                pass
        self._live_after_id = self.after(300, self._refresh_live_preview)

    def _set_action_state(self, enabled: bool) -> None:
        # RoundedButton has no native disabled state; its command is guarded below.
        for button in (getattr(self, "print_button", None), getattr(self, "save_button", None),
                       getattr(self, "regenerate_button", None)):
            if button:
                button.configure(cursor="hand2" if enabled else "arrow")
                button.canvas.configure(cursor="hand2" if enabled else "arrow")
                button.fill = button.STYLES["light"][0] if enabled else "#E3EAE8"
                button.foreground = TEAL_DARK if enabled else "#8A9996"
                button.draw(False)
        self._actions_enabled = enabled

    def _on_editor_wheel(self, event):
        self.editor_canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
        return "break"

    def _on_preview_wheel(self, event):
        self.preview_canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
        return "break"

    def _center_preview(self, event) -> None:
        self.preview_canvas.coords(self.preview_window, event.width // 2, 14)
        if abs(event.width - self._preview_width) > 12:
            self._preview_width = event.width
            if self.pdf_bytes:
                self._schedule_preview_render()

    def _schedule_preview_render(self) -> None:
        self._cancel_preview_render()
        self._preview_render_after_id = self.after(80, self._render_preview_pages)

    def _prompt_first_file(self) -> None:
        if self.excel_path is None:
            self._choose_excel()

    def _choose_excel(self) -> None:
        path = filedialog.askopenfilename(parent=self, title="בחירת מאגר שאלות Excel",
            filetypes=[("קובצי Excel", "*.xlsx"), ("כל הקבצים", "*.*")])
        if path:
            self._load_excel(path, show_errors=True)

    def _reload_excel(self) -> None:
        if not self.excel_path:
            show_app_dialog(self, "לא נבחר קובץ Excel",
                "תחילה יש לבחור קובץ Excel באמצעות הכפתור ״בחר קובץ״.", "warning")
            return
        self._load_excel(self.excel_path, show_errors=True, preserve_category=self.category_var.get())

    def _load_excel(self, path: str, *, show_errors: bool, preserve_category: str | None = None) -> None:
        try:
            questions, categories, status = load_questions(path)
        except ExcelLoadError as exc:
            self.status_var.set("טעינת קובץ Excel נכשלה.")
            if show_errors:
                show_app_dialog(self, "שגיאה בטעינת Excel", str(exc), "error")
            return
        self.questions = questions
        self.categories = categories
        self.excel_path = str(Path(path).resolve())
        self.file_label_var.set(self.excel_path)
        selected_category = preserve_category if preserve_category in categories else ""
        self.category_var.set(selected_category)
        save_settings({**self.settings, "last_excel": self.excel_path})
        self.settings["last_excel"] = self.excel_path
        self.status_var.set(status)
        self._refresh_category_choices()
        self._selection_changed()

    def _refresh_category_choices(self) -> None:
        def walk(parent):
            for child in parent.winfo_children():
                yield child
                yield from walk(child)
        for widget in walk(self.editor_inner):
            if isinstance(widget, RoundedCombo):
                for variable, _trace in getattr(widget, "_extra_traces", []):
                    if variable is self.category_var:
                        labels = getattr(widget, "_label_to_value", {})
                        reverse = getattr(widget, "_value_to_label", {})
                        labels.clear(); labels.update({"בחר מסכת": ""})
                        labels.update({name: name for name in self.categories})
                        reverse.clear(); reverse.update({"": "בחר מסכת"})
                        reverse.update({name: name for name in self.categories})
                        widget.configure_values(list(labels))

    def _mode_changed(self, _event=None) -> None:
        mode = self.mode_var.get()
        if not hasattr(self, "rashi_total_frame"):
            return
        if mode == "rashi":
            self.rashi_total_frame.pack(fill="x", pady=5, before=self.paper_frame)
        else:
            self.rashi_total_frame.pack_forget()
        if mode == "gapat":
            self.total_frame.pack(fill="x", pady=5, before=self.paper_frame)
            self.gapat_frame.pack(fill="x", pady=5, before=self.paper_frame)
        else:
            self.total_frame.pack_forget()
            self.gapat_frame.pack_forget()

    def _range_subtitle(self) -> str:
        parts = []
        for a, b in ((self.range1_from_var.get(), self.range1_to_var.get()),
                     (self.range2_from_var.get(), self.range2_to_var.get())):
            if a.strip() and b.strip():
                try:
                    parts.append(f"מדף {format_hebrew_gematria(a)} עד דף {format_hebrew_gematria(b)}")
                except Exception:
                    pass
        return " | ".join(parts)

    def _refresh_live_preview(self) -> None:
        self._live_after_id = None
        category = self.category_var.get()
        title = f"מבחן {category}" if category else ""
        try:
            result = ExamResult(category=category, mode="rashi", title=title,
                subtitle=self._range_subtitle(), questions=(), paper=self.paper_var.get(),
                requested_question_count=0, missing_question_count=0)
            self.pdf_bytes = build_exam_pdf(result)
            self._schedule_preview_render()
        except Exception as exc:
            self.status_var.set(f"לא ניתן לעדכן תצוגה מקדימה: {exc}")

    def _regenerate(self) -> None:
        if getattr(self, "_actions_enabled", False):
            self._generate()

    def _generate(self) -> None:
        if not self.questions or not self.excel_path:
            show_app_dialog(self, "בחירת מאגר שאלות", "יש לבחור קובץ Excel תקין לפני יצירת מבחן.", "warning")
            return
        if not self.category_var.get():
            show_app_dialog(self, "חסרה בחירה", "יש לבחור מסכת לפני יצירת המבחן.", "warning")
            return
        if self.mode_var.get() not in {"rashi", "gapat"}:
            show_app_dialog(self, "חסרה בחירה", "יש לבחור סוג מבחן לפני יצירת המבחן.", "warning")
            return
        try:
            result = generate_exam(self.questions, category=self.category_var.get(),
                mode=self.mode_var.get(), range1_from=self.range1_from_var.get(),
                range1_to=self.range1_to_var.get(), range2_from=self.range2_from_var.get(),
                range2_to=self.range2_to_var.get(),
                questions_per_page=_parse_integer_field(self.qpp_var.get(), "כמות שאלות לדף", 1),
                rashi_total_questions=_parse_integer_field(self.rashi_total_var.get(), "כמות שאלות במבחן רש״י", 10),
                total_questions=_parse_integer_field(self.total_var.get(), "כמות השאלות הכוללת בגפ״ת", 5),
                gapat_questions=_parse_integer_field(self.gapat_var.get(), "כמות שאלות גפ״ת", 0),
                paper=self.paper_var.get(), rng=random.Random())
            self.current_result = result
            self.pdf_bytes = build_exam_pdf(result)
            self.status_var.set("המבחן נוצר בהצלחה.")
            self._set_action_state(True)
            self._schedule_preview_render()
            if result.missing_question_count:
                show_app_dialog(self, "נוצר מבחן עם פחות שאלות מהמבוקש",
                    f"ביקשת {result.requested_question_count} שאלות, אך נמצאו רק {len(result.questions)}. "
                    f"חסרות {result.missing_question_count} שאלות. אפשר לטעון את Excel מחדש לאחר שמירת השינויים.",
                    "warning")
        except (ExamInputError, ValueError, RuntimeError) as exc:
            self.current_result = None
            self.pdf_bytes = None
            self._set_action_state(False)
            show_app_dialog(self, "לא ניתן ליצור מבחן", str(exc), "error")
            self.status_var.set("יצירת המבחן לא הושלמה.")

    def _show_preview(self) -> None:
        self._schedule_preview_render()

    def _cancel_preview_render(self) -> None:
        if self._preview_render_after_id is not None:
            try:
                self.after_cancel(self._preview_render_after_id)
            except tk.TclError:
                pass
            self._preview_render_after_id = None

    def _render_preview_pages(self) -> None:
        self._preview_render_after_id = None
        for child in self.preview_inner.winfo_children():
            child.destroy()
        self.preview_photos.clear()
        if not self.pdf_bytes:
            return
        try:
            import pypdfium2 as pdfium
            from PIL import ImageTk
            document = pdfium.PdfDocument(self.pdf_bytes)
            available = max(260, self.preview_canvas.winfo_width() - 70)
            for page in document:
                page_width, _page_height = page.get_size()
                scale = min(1.4, max(0.5, (available - 20) / page_width))
                image = page.render(scale=scale).to_pil().convert("RGB")
                photo = ImageTk.PhotoImage(image)
                self.preview_photos.append(photo)
                wrap = tk.Frame(self.preview_inner, bg="#FFFFFF",
                                highlightbackground="#C8DEDA", highlightthickness=1)
                wrap.pack(pady=(0, 18))
                tk.Label(wrap, image=photo, bg="#FFFFFF", borderwidth=0).pack()
            document.close()
        except Exception as exc:
            show_app_dialog(self, "תצוגה מקדימה", f"לא ניתן להציג את ה־PDF.\n{exc}", "error")

    @staticmethod
    def _suggested_pdf_name(result: ExamResult) -> str:
        name = result.title + ((" – " + result.subtitle) if result.subtitle else "")
        name = re.sub(r'[\\/:*?"<>|]', "-", name).strip(" .-")
        return (name or "מבחן") + ".pdf"

    def _save_pdf(self) -> None:
        if not getattr(self, "_actions_enabled", False) or not self.pdf_bytes or not self.current_result:
            return
        suggested = self._suggested_pdf_name(self.current_result)
        try:
            self.update_idletasks()
            documents = Path.home() / "Documents"
            initial_dir = documents if documents.is_dir() else Path.home()
            path = filedialog.asksaveasfilename(parent=self, title="שמירת מבחן כ־PDF",
                defaultextension=".pdf", initialdir=str(initial_dir), initialfile=suggested,
                filetypes=[("קובץ PDF", "*.pdf")], confirmoverwrite=True)
            if not path:
                return
            Path(path).write_bytes(self.pdf_bytes)
            self.status_var.set("המבחן נשמר בהצלחה.")
            show_app_dialog(self, "נשמר בהצלחה", f"קובץ ה־PDF נשמר בהצלחה:\n{path}", "success")
        except Exception as exc:
            show_app_dialog(self, "שגיאה בשמירה", f"לא ניתן לשמור את הקובץ.\n{exc}", "error")

    def _print(self) -> None:
        if not getattr(self, "_actions_enabled", False) or not self.pdf_bytes or not self.current_result:
            return
        if not self.printers:
            show_app_dialog(self, "אין מדפסת", "לא נמצאה מדפסת מותקנת במחשב. ניתן לשמור את המבחן כ־PDF.", "warning")
            return
        try:
            print_pdf_bytes(self.pdf_bytes, self.printer_var.get(), self.current_result.paper)
            show_app_dialog(self, "ההדפסה נשלחה", "המבחן נשלח למדפסת שנבחרה.", "success")
        except Exception as exc:
            show_app_dialog(self, "שגיאה בהדפסה",
                f"לא ניתן להדפיס את המבחן.\n{exc}\n\nאפשר לשמור את המבחן כ־PDF ולנסות שוב.", "error")

    def __init__(self) -> None:
        super().__init__()
        self.title(APP_NAME)
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        initial_width = min(1100, max(760, screen_width - 80))
        initial_height = min(820, max(560, screen_height - 100))
        self.geometry(f"{initial_width}x{initial_height}")
        self.minsize(min(initial_width, 760), min(initial_height, 560))
        self.configure(bg=BG)
        self.option_add("*Font", (FONT_NAME, 11))
        register_private_font()

        self.questions = []
        self.categories: list[str] = []
        self.excel_path: str | None = None
        self.pdf_bytes: bytes | None = None
        self.current_result: ExamResult | None = None
        self.preview_photos = []
        self._preview_render_after_id = None
        self.settings = load_settings()
        self.printers, default_printer = get_installed_printers()

        self.category_var = tk.StringVar()
        self.mode_var = tk.StringVar(value="rashi")
        self.range1_from_var = tk.StringVar()
        self.range1_to_var = tk.StringVar()
        self.range2_from_var = tk.StringVar()
        self.range2_to_var = tk.StringVar()
        self.qpp_var = tk.StringVar(value="1")
        self.rashi_total_var = tk.StringVar(value="10")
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
        style.configure("TScrollbar", background=MINT, troughcolor=BG, bordercolor=BG, arrowcolor=TEAL_DARK, relief="flat")

    def _label(self, parent, text: str, *, size: int = 11, color: str = INK, bold: bool = False) -> tk.Label:
        return tk.Label(
            parent,
            text=text,
            bg=parent.cget("bg"),
            fg=color,
            font=(FONT_NAME, size, "bold" if bold else "normal"),
            anchor="e",
            justify="right",
        )

    def _panel(self, parent, **kwargs) -> tk.Frame:
        return RoundedPanel(parent, fill=PANEL, outer_bg=parent.cget("bg"), **kwargs)

    def _entry(self, parent, variable: tk.StringVar, width: int = 14):
        return RoundedEntry(parent, variable, width)

    def _show_editor(self) -> None:
        self._cancel_preview_render()
        if hasattr(self, "main_frame"):
            try:
                if self.main_frame.winfo_exists():
                    self.main_frame.destroy()
            except tk.TclError:
                pass
        if hasattr(self, "editor_scroll"):
            try:
                if self.editor_scroll.winfo_exists():
                    self.editor_scroll.destroy()
            except tk.TclError:
                pass
        self.editor_scroll = ScrollableFrame(self, bg=BG)
        self.editor_scroll.pack(fill="both", expand=True)
        self.main_frame = self.editor_scroll.inner

        header = tk.Frame(self.main_frame, bg=NAVY, height=132)
        header.pack(fill="x")
        header.pack_propagate(False)
        seal = tk.Canvas(header, width=76, height=76, bg=NAVY, highlightthickness=0)
        seal.pack(side="right", padx=(30, 22), pady=17)
        seal.create_oval(5, 5, 71, 71, outline=GOLD, width=2)
        seal.create_oval(10, 10, 66, 66, outline="#70C5BE", width=1)
        seal.create_text(38, 39, text="מ", fill="#DDF2EF", font=(FONT_NAME, 31, "bold"))
        title_box = tk.Frame(header, bg=NAVY)
        title_box.pack(side="right", fill="y", pady=17)
        tk.Label(title_box, text="בס״ד", bg=NAVY, fg=GOLD_PALE, font=(FONT_NAME, 10), anchor="e").pack(anchor="e")
        tk.Label(title_box, text=APP_NAME, bg=NAVY, fg="#F3F8F7", font=(FONT_NAME, 25, "bold"), anchor="e").pack(anchor="e")
        tk.Label(title_box, text="יצירת מבחנים להדפסה מתוך מאגר שאלות Excel", bg=NAVY, fg="#B8DAD5", font=(FONT_NAME, 11), anchor="e").pack(anchor="e")

        content = tk.Frame(self.main_frame, bg=BG)
        content.pack(fill="both", expand=True, padx=28, pady=22)

        file_panel = self._panel(content)
        file_panel.pack(fill="x", pady=(0, 16))
        file_inner = tk.Frame(file_panel, bg=PANEL)
        file_inner.pack(fill="x", padx=18, pady=15)
        file_actions = tk.Frame(file_inner, bg=PANEL)
        file_actions.pack(side="right")
        RoundedButton(file_actions, text="בחר קובץ Excel", command=self._choose_excel, variant="accent").pack(side="right")
        RoundedButton(file_actions, text="טען Excel מחדש", command=self._reload_excel, variant="soft").pack(side="right", padx=(0, 8))
        self._label(file_inner, "מאגר השאלות", size=13, color=NAVY, bold=True).pack(side="right", padx=(0, 18))
        tk.Label(file_panel, textvariable=self.file_label_var, bg=PANEL, fg=MUTED, font=(FONT_NAME, 10), anchor="e", justify="right", wraplength=760).pack(fill="x", padx=20, pady=(0, 12))

        form_panel = self._panel(content)
        form_panel.pack(fill="both", expand=True)
        tk.Label(form_panel, text="הגדרות המבחן", bg=PANEL, fg=NAVY, font=(FONT_NAME, 16, "bold"), anchor="e").pack(fill="x", padx=20, pady=(16, 10))

        form = tk.Frame(form_panel, bg=PANEL)
        form.pack(fill="both", expand=True, padx=20, pady=(0, 10))
        form.grid_columnconfigure(0, weight=1)
        form.grid_columnconfigure(1, weight=1)

        self._field_combo(form, "קטגוריה / מסכת", self.category_var, self.categories, 0, 1, state="readonly")
        mode_combo = self._field_combo(form, "סוג מבחן", self.mode_var, [("רש״י — גמרא ורש״י", "rashi"), ("גפ״ת — גמרא, רש״י ותוספות", "gapat")], 0, 0, values_are_pairs=True)
        mode_combo.bind("<<ComboboxSelected>>", self._mode_changed, add="+")

        self._field_pair(form, "טווח א׳ — מדף עד דף", self.range1_from_var, self.range1_to_var, 1, 1)
        self._field_pair(form, "טווח ב׳ — אופציונלי", self.range2_from_var, self.range2_to_var, 1, 0)
        self.rashi_total_frame = self._field_entry(form, "כמות שאלות במבחן רש״י", self.rashi_total_var, 2, 0)
        self.total_frame = self._field_entry(form, "כמות שאלות כוללת במבחן גפ״ת", self.total_var, 2, 0)
        self.gapat_frame = self._field_entry(form, "מתוכן — כמות שאלות גפ״ת", self.gapat_var, 3, 0)
        self._field_combo(form, "גודל דף להדפסה", self.paper_var, [("A4", "a4"), ("A5 — חוברת", "a5")], 3, 1, values_are_pairs=True)

        footer = tk.Frame(form_panel, bg=PANEL)
        footer.pack(fill="x", padx=20, pady=(4, 18))
        RoundedButton(footer, text="צור מבחן", command=self._generate, variant="primary").pack(side="right")
        tk.Label(footer, textvariable=self.status_var, bg=PANEL, fg=MUTED, font=(FONT_NAME, 10), anchor="e", justify="right").pack(side="right", padx=16, fill="x", expand=True)
        self._mode_changed()

    def _field_combo(self, parent, label: str, variable: tk.StringVar, choices: list, row: int, column: int, *, values_are_pairs: bool = False, state: str = "readonly"):
        frame = tk.Frame(parent, bg=PANEL)
        frame.grid(row=row, column=column, sticky="nsew", padx=9, pady=9)
        self._label(frame, label, color=NAVY, bold=True).pack(fill="x", pady=(0, 5))
        if values_are_pairs:
            label_to_value = {item[0]: item[1] for item in choices}
            value_to_label = {item[1]: item[0] for item in choices}
            display_var = tk.StringVar(value=value_to_label.get(variable.get(), choices[0][0] if choices else ""))
            def apply_selection(_event=None, model=variable, shown=display_var, mapping=label_to_value):
                model.set(mapping.get(shown.get(), model.get()))
            def sync_label(*_args, model=variable, shown=display_var, mapping=value_to_label):
                value = model.get()
                if value in mapping and shown.get() != mapping[value]:
                    shown.set(mapping[value])
            combo = RoundedCombo(frame, textvariable=display_var, values=list(label_to_value), state=state)
            combo.bind("<<ComboboxSelected>>", apply_selection, add="+")
            combo.add_variable_trace(variable, sync_label)
        else:
            combo = RoundedCombo(frame, textvariable=variable, values=choices, state=state)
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

    def _reload_excel(self) -> None:
        if not self.excel_path:
            show_app_dialog(
                self,
                "לא נבחר קובץ Excel",
                "תחילה יש לבחור קובץ Excel באמצעות הכפתור ״בחר קובץ Excel״.",
                "warning",
            )
            return
        # Keep the active category when re-reading the same workbook.
        previous_category = self.category_var.get()
        self._load_excel(
            self.excel_path,
            show_errors=True,
            preserve_category=previous_category,
        )

    def _load_excel(
        self,
        path: str,
        *,
        show_errors: bool,
        preserve_category: str | None = None,
    ) -> None:
        try:
            questions, categories, status = load_questions(path)
        except ExcelLoadError as exc:
            self.status_var.set("טעינת קובץ Excel נכשלה.")
            if show_errors:
                show_app_dialog(self, "שגיאה בטעינת Excel", str(exc), "error")
            return
        self.questions = questions
        self.categories = categories
        self.excel_path = str(Path(path).resolve())
        self.file_label_var.set(self.excel_path)
        selected_category = (
            preserve_category
            if preserve_category in categories
            else (categories[0] if categories else "")
        )
        self.category_var.set(selected_category)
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
            if isinstance(widget, RoundedCombo) and widget.variable is self.category_var:
                widget.configure_values(self.categories)

    def _mode_changed(self, _event=None) -> None:
        mode = self.mode_var.get()
        # Values stored in the variables remain stable even though combo labels are Hebrew.
        is_gapat = mode == "gapat"
        self.rashi_total_frame.grid() if not is_gapat else self.rashi_total_frame.grid_remove()
        for widget in (self.total_frame, self.gapat_frame):
            widget.grid() if is_gapat else widget.grid_remove()

    def _generate(self) -> None:
        if not self.questions or not self.excel_path:
            show_app_dialog(self, "בחירת מאגר שאלות", "יש לבחור קובץ Excel תקין לפני יצירת מבחן.", "warning")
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
                questions_per_page=_parse_integer_field(self.qpp_var.get(), "כמות שאלות לדף", 1),
                rashi_total_questions=_parse_integer_field(self.rashi_total_var.get(), "כמות שאלות במבחן רש״י", 10),
                total_questions=_parse_integer_field(self.total_var.get(), "כמות השאלות הכוללת בגפ״ת", 5),
                gapat_questions=_parse_integer_field(self.gapat_var.get(), "כמות שאלות גפ״ת", 0),
                paper=self.paper_var.get(),
                rng=random.Random(),
            )
            pdf_bytes = build_exam_pdf(result)
        except (ExamInputError, ValueError, RuntimeError) as exc:
            show_app_dialog(self, "לא ניתן ליצור מבחן", str(exc), "error")
            self.status_var.set("יצירת המבחן לא הושלמה.")
            return
        self.current_result = result
        self.pdf_bytes = pdf_bytes
        self._show_preview()
        if result.missing_question_count:
            generated_count = len(result.questions)
            missing_count = result.missing_question_count
            show_app_dialog(
                self,
                "נוצר מבחן עם פחות שאלות מהמבוקש",
                f"ביקשת {result.requested_question_count} שאלות, אך נמצאו רק {generated_count}. "
                f"חסרות {missing_count} שאלות. אפשר ללחוץ על ״טען Excel מחדש״ לאחר שמירת שינויים בקובץ ולנסות שוב.",
                "warning",
            )

    def _show_preview(self) -> None:
        self._cancel_preview_render()
        if hasattr(self, "main_frame"):
            try:
                if self.main_frame.winfo_exists():
                    self.main_frame.destroy()
            except tk.TclError:
                pass
        if hasattr(self, "editor_scroll"):
            try:
                if self.editor_scroll.winfo_exists():
                    self.editor_scroll.destroy()
            except tk.TclError:
                pass
        self.main_frame = tk.Frame(self, bg=BG)
        self.main_frame.pack(fill="both", expand=True)

        toolbar = tk.Frame(self.main_frame, bg=NAVY, height=104)
        toolbar.pack(fill="x")
        toolbar.pack_propagate(False)
        actions = tk.Frame(toolbar, bg=NAVY)
        actions.pack(side="right", padx=18, pady=18)
        RoundedButton(actions, text="חזרה לעריכה", command=self._show_editor, variant="soft").pack(side="right", padx=4)
        RoundedButton(actions, text="הגרל מחדש", command=self._generate, variant="soft").pack(side="right", padx=4)
        RoundedButton(actions, text="שמור PDF", command=self._save_pdf, variant="accent").pack(side="right", padx=4)
        RoundedButton(actions, text="הדפס", command=self._print, variant="primary").pack(side="right", padx=4)
        heading = tk.Frame(toolbar, bg=NAVY)
        heading.pack(side="right", padx=15, pady=17)
        tk.Label(heading, text="תצוגה מקדימה", bg=NAVY, fg="#F3F8F7", font=(FONT_NAME, 18, "bold"), anchor="e").pack(anchor="e")
        tk.Label(heading, text=(self.current_result.title if self.current_result else ""), bg=NAVY, fg=GOLD_PALE, font=(FONT_NAME, 10), anchor="e").pack(anchor="e")

        printer_bar = tk.Frame(self.main_frame, bg="#EAF5F2", height=46)
        printer_bar.pack(fill="x")
        printer_bar.pack_propagate(False)
        tk.Label(printer_bar, text="מדפסת:", bg="#EAF5F2", fg=NAVY, font=(FONT_NAME, 10, "bold")).pack(side="right", padx=(18, 6), pady=9)
        printer_combo = RoundedCombo(printer_bar, textvariable=self.printer_var, values=self.printers, state="readonly", width=42)
        printer_combo.pack(side="right", pady=8)

        outer = tk.Frame(self.main_frame, bg=BG)
        outer.pack(fill="both", expand=True, padx=22, pady=16)
        canvas_frame = tk.Frame(outer, bg=BG)
        canvas_frame.pack(fill="both", expand=True)
        scrollbar = ttk.Scrollbar(canvas_frame, orient="vertical")
        scrollbar.pack(side="right", fill="y")
        self.preview_canvas = tk.Canvas(canvas_frame, bg="#E6F1EF", highlightthickness=0, yscrollcommand=scrollbar.set)
        self.preview_canvas.pack(side="left", fill="both", expand=True)
        scrollbar.configure(command=self.preview_canvas.yview)
        self.preview_canvas.bind("<MouseWheel>", lambda event: self.preview_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units"))
        self.preview_canvas.bind("<Configure>", self._center_preview)
        self.preview_inner = tk.Frame(self.preview_canvas, bg="#E6F1EF")
        self.preview_window = self.preview_canvas.create_window((0, 0), window=self.preview_inner, anchor="n")
        self.preview_inner.bind("<Configure>", lambda _e: self.preview_canvas.configure(scrollregion=self.preview_canvas.bbox("all")))
        self.preview_photos = []
        self._preview_render_after_id = self.after(80, self._render_preview_pages)

    def _center_preview(self, event) -> None:
        self.preview_canvas.coords(self.preview_window, event.width // 2, 16)

    def _cancel_preview_render(self) -> None:
        after_id = self._preview_render_after_id
        if after_id is None:
            return
        try:
            self.after_cancel(after_id)
        except tk.TclError:
            pass
        self._preview_render_after_id = None

    def _render_preview_pages(self) -> None:
        self._preview_render_after_id = None
        try:
            if not self.winfo_exists() or not self.preview_inner.winfo_exists():
                return
        except (AttributeError, tk.TclError):
            return
        try:
            import pypdfium2 as pdfium
            from PIL import ImageTk

            document = pdfium.PdfDocument(self.pdf_bytes)
            for page in document:
                bitmap = page.render(scale=0.88)
                image = bitmap.to_pil().convert("RGB")
                photo = ImageTk.PhotoImage(image)
                self.preview_photos.append(photo)
                wrap = tk.Frame(self.preview_inner, bg="#ffffff", highlightbackground="#C8DEDA", highlightthickness=1)
                wrap.pack(pady=(0, 22))
                tk.Label(wrap, image=photo, bg="#ffffff", borderwidth=0).pack()
            document.close()
        except Exception as exc:
            show_app_dialog(self, "תצוגה מקדימה", f"לא ניתן להציג את ה־PDF.\n{exc}", "error")

    @staticmethod
    def _suggested_pdf_name(result: ExamResult) -> str:
        name = result.title + ((" – " + result.subtitle) if result.subtitle else "")
        name = re.sub(r'[\\/:*?"<>|]', "-", name).strip(" .-")
        return (name or "מבחן") + ".pdf"

    def _save_pdf(self) -> None:
        if not self.pdf_bytes or not self.current_result:
            show_app_dialog(self, "שמירת PDF", "אין כרגע מבחן מוכן לשמירה.", "warning")
            return

        suggested = self._suggested_pdf_name(self.current_result)
        try:
            self.update_idletasks()
            documents = Path.home() / "Documents"
            initial_dir = documents if documents.is_dir() else Path.home()
            path = filedialog.asksaveasfilename(
                parent=self,
                title="שמירת מבחן כ־PDF",
                defaultextension=".pdf",
                initialdir=str(initial_dir),
                initialfile=suggested,
                filetypes=[("קובץ PDF", "*.pdf")],
                confirmoverwrite=True,
            )
            if not path:
                return

            Path(path).write_bytes(self.pdf_bytes)
            self.status_var.set("המבחן נשמר בהצלחה.")
            show_app_dialog(self, "נשמר בהצלחה", f"קובץ ה־PDF נשמר בהצלחה:\n{path}", "success")
        except Exception as exc:
            show_app_dialog(self, "שגיאה בשמירה", f"לא ניתן לשמור את הקובץ.\n{exc}", "error")

    def _print(self) -> None:
        if not self.pdf_bytes or not self.current_result:
            return
        if not self.printers:
            show_app_dialog(self, "אין מדפסת", "לא נמצאה מדפסת מותקנת במחשב. ניתן לשמור את המבחן כ־PDF.", "warning")
            return
        try:
            print_pdf_bytes(self.pdf_bytes, self.printer_var.get(), self.current_result.paper)
            show_app_dialog(self, "ההדפסה נשלחה", "המבחן נשלח למדפסת שנבחרה.", "success")
        except Exception as exc:
            show_app_dialog(self, "שגיאה בהדפסה", f"לא ניתן להדפיס את המבחן.\n{exc}\n\nאפשר לשמור את המבחן כ־PDF ולנסות שוב.", "error")


if __name__ == "__main__":
    app = ExamApp()
    app.mainloop()
