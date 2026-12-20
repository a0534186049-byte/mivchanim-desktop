from __future__ import annotations
from pathlib import Path
import re
import shutil

ROOT=Path(__file__).resolve().parents[1]

def once(s, old, new, name):
    n=s.count(old)
    if n!=1: raise RuntimeError(f"{name}: expected 1 match, found {n}")
    return s.replace(old,new,1)

WIDGETS=r'''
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
        self.canvas.lower()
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
        self.canvas=tk.Canvas(self,bg=bg,bd=0,highlightthickness=0,cursor="hand2")
        self.canvas.place(x=0,y=0,relwidth=1,relheight=1)
        self.label=tk.Label(self,textvariable=self.variable,bg="#FFFFFF",fg=INK,
            font=(FONT_NAME,11),anchor="e",cursor="hand2")
        self.label.place(x=12,y=3,relwidth=1,width=-42,relheight=1,height=-6)
        self.arrow=tk.Label(self,text="⌄",bg="#FFFFFF",fg=TEAL,font=(FONT_NAME,17,"bold"),cursor="hand2")
        self.arrow.place(relx=1,x=-30,y=1,width=24,height=36)
        for item in (self,self.canvas,self.label,self.arrow):
            item.bind("<Button-1>",self.open_popup,add="+")
        self.bind("<Configure>",self.redraw,add="+")
        self.variable.trace_add("write",lambda *_:self.redraw())
        self.redraw()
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
        if self.state=="disabled" or not self.values: return
        if self.popup is not None and self.popup.winfo_exists(): self.popup.destroy()
        popup=tk.Toplevel(self); self.popup=popup
        popup.overrideredirect(True); popup.configure(bg=BG)
        width=max(self.winfo_width(),210); height=min(260,max(44,len(self.values)*38+12))
        popup.geometry(f"{width}x{height}+{self.winfo_rootx()}+{self.winfo_rooty()+self.winfo_height()+4}")
        card=RoundedPanel(popup,fill="#FFFFFF",outer_bg=BG,border="#B9D8D3",radius=13)
        card.pack(fill="both",expand=True)
        inner=tk.Frame(card,bg="#FFFFFF"); inner.pack(fill="both",expand=True,padx=7,pady=7)
        for value in self.values:
            option=tk.Label(inner,text=value,bg="#FFFFFF",fg=INK,anchor="e",
                font=(FONT_NAME,11),padx=10,pady=5,cursor="hand2")
            option.pack(fill="x",pady=1)
            option.bind("<Enter>",lambda e:e.widget.configure(bg=MINT))
            option.bind("<Leave>",lambda e:e.widget.configure(bg="#FFFFFF"))
            option.bind("<Button-1>",lambda _e,v=value:self.choose(v))
        popup.bind("<Escape>",lambda _e:self.close_popup())
        popup.focus_force()
    def choose(self,value):
        self.variable.set(value)
        self.event_generate("<<ComboboxSelected>>")
        self.close_popup()
    def close_popup(self):
        if self.popup is not None:
            try:
                if self.popup.winfo_exists(): self.popup.destroy()
            except tk.TclError: pass
        self.popup=None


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


def show_app_dialog(parent,title,message,kind="error"):
    accent={"error":RED,"warning":TEAL,"success":GREEN,"info":TEAL_DARK}.get(kind,TEAL_DARK)
    dialog=tk.Toplevel(parent); dialog.title(title); dialog.configure(bg=BG)
    dialog.transient(parent); dialog.resizable(False,False)
    width,height=450,230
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
    dialog.protocol("WM_DELETE_WINDOW",dialog.destroy)
    dialog.grab_set(); dialog.focus_force(); parent.wait_window(dialog)
'''


def patch_app():
    p=ROOT/"app.py"; s=p.read_text(encoding="utf-8")
    if "class RoundedPanel" in s: return
    s=once(s,'APP_NAME = "מערכת מבחנים"\nBG = "#e8e4da"\nPANEL = "#fbf8f0"\nNAVY = "#17283f"\nNAVY_LIGHT = "#243a56"\nGOLD = "#b69a62"\nGOLD_PALE = "#e8dbb7"\nINK = "#24231f"\nMUTED = "#716c61"\nRED = "#9f3b32"\nGREEN = "#47664d"\n',
'''APP_NAME = "מערכת מבחנים"
BG = "#F3F8F7"
PANEL = "#FFFFFF"
NAVY = "#164E56"
NAVY_LIGHT = "#1D6870"
GOLD = "#279B9B"
GOLD_PALE = "#DDF2EF"
TEAL_DARK = "#164E56"
TEAL = "#279B9B"
TEAL_SOFT = "#70C5BE"
MINT = "#DDF2EF"
INK = "#263C3C"
MUTED = "#637978"
RED = "#B04B55"
GREEN = "#2E7770"
FONT_NAME = "David Libre"
''',"palette")
    s=once(s,'resource_path("assets/FrankRuhlLibre-Regular.ttf"),\n        resource_path("assets/FrankRuhlLibre-Bold.ttf"),',
             'resource_path("assets/DavidLibre-Regular.ttf"),\n        resource_path("assets/DavidLibre-Bold.ttf"),',"font paths")
    s=s.replace('"Frank Ruhl Libre"','FONT_NAME')
    s=s.replace("import random\\nimport sys", "import random\\nimport re\\nimport sys")
    s=s.replace('bg="#f4efe4"', 'bg="#EAF5F2"')
    s=s.replace('bg="#d9d4c9"', 'bg="#E6F1EF"')
    s=s.replace('highlightbackground="#b9ae98"', 'highlightbackground="#C8DEDA"')
    for old_color, new_color in {
        "#fffaf0": "#F3F8F7", "#d2c7b0": "#B8DAD5", "#8f784d": "#70C5BE",
        "#f0dfb8": "#DDF2EF", "#fffdf8": "#FFFFFF", "#c9c0ae": "#C8DEDA",
        "#c6ac77": "#70C5BE", "#eee8da": "#DDF2EF", "#5e574a": "#637978",
    }.items():
        s=s.replace(old_color, new_color)
    s=once(s,'class ExamApp(tk.Tk):',WIDGETS+'\n\nclass ExamApp(tk.Tk):',"widget classes")
    s=re.sub(r'    def _configure_styles\(self\) -> None:\n.*?(?=    def _label\()',
        '    def _configure_styles(self) -> None:\n        style = ttk.Style(self)\n        try:\n            style.theme_use("clam")\n        except tk.TclError:\n            pass\n        style.configure("TScrollbar", background=MINT, troughcolor=BG, bordercolor=BG, arrowcolor=TEAL_DARK, relief="flat")\n\n',
        s,count=1,flags=re.S)
    s=once(s,'    def _panel(self, parent, **kwargs) -> tk.Frame:\n        return tk.Frame(parent, bg=PANEL, highlightbackground="#d4c7a8", highlightthickness=1, **kwargs)\n',
        '    def _panel(self, parent, **kwargs) -> tk.Frame:\n        return RoundedPanel(parent, fill=PANEL, outer_bg=parent.cget("bg"), **kwargs)\n',"rounded panel")
    s=re.sub(r'    def _entry\(self, parent, variable: tk.StringVar, width: int = 14\).*?(?=    def _show_editor\()',
        '    def _entry(self, parent, variable: tk.StringVar, width: int = 14):\n        return RoundedEntry(parent, variable, width)\n\n',s,count=1,flags=re.S)
    s=re.sub(r'    def _field_combo\(self, parent, label: str, variable: tk.StringVar, choices: list, row: int, column: int, \*, values_are_pairs: bool = False, state: str = "readonly"\):.*?(?=    def _field_pair\()',
'''    def _field_combo(self, parent, label: str, variable: tk.StringVar, choices: list, row: int, column: int, *, values_are_pairs: bool = False, state: str = "readonly"):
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
            variable.trace_add("write", sync_label)
        else:
            combo = RoundedCombo(frame, textvariable=variable, values=choices, state=state)
        combo.pack(fill="x")
        return combo

''',s,count=1,flags=re.S)
    s=once(s,'        self.qpp_frame = self._field_entry(form, "כמות שאלות רש״י לכל דף", self.qpp_var, 2, 1)\n',
        '        # Fixed internal default for Rashi; no quantity selector is displayed.\n        self.qpp_frame = None\n',"hide Rashi quantity")
    s=once(s,'        for widget in (self.total_frame, self.gapat_frame):\n            widget.grid() if is_gapat else widget.grid_remove()\n        self.qpp_frame.grid() if not is_gapat else self.qpp_frame.grid_remove()\n',
        '        for widget in (self.total_frame, self.gapat_frame):\n            widget.grid() if is_gapat else widget.grid_remove()\n',"mode fields")
    s=once(s,'        for widget in walk(self.main_frame):\n            if isinstance(widget, ttk.Combobox) and widget.cget("textvariable") == str(self.category_var):\n                widget.configure(values=self.categories)\n',
        '        for widget in walk(self.main_frame):\n            if isinstance(widget, RoundedCombo) and widget.variable is self.category_var:\n                widget.configure_values(self.categories)\n',"category refresh")
    pairs=[
('ttk.Button(file_actions, text="בחר קובץ Excel", style="Gold.TButton", command=self._choose_excel).pack(side="right")',
 'RoundedButton(file_actions, text="בחר קובץ Excel", command=self._choose_excel, variant="accent").pack(side="right")'),
('ttk.Button(footer, text="צור מבחן", style="Navy.TButton", command=self._generate).pack(side="right")',
 'RoundedButton(footer, text="צור מבחן", command=self._generate, variant="primary").pack(side="right")'),
('ttk.Button(actions, text="חזרה לעריכה", style="Light.TButton", command=self._show_editor).pack(side="right", padx=4)',
 'RoundedButton(actions, text="חזרה לעריכה", command=self._show_editor, variant="soft").pack(side="right", padx=4)'),
('ttk.Button(actions, text="הגרל מחדש", style="Light.TButton", command=self._generate).pack(side="right", padx=4)',
 'RoundedButton(actions, text="הגרל מחדש", command=self._generate, variant="soft").pack(side="right", padx=4)'),
('ttk.Button(actions, text="שמור PDF", style="Gold.TButton", command=self._save_pdf).pack(side="right", padx=4)',
 'RoundedButton(actions, text="שמור PDF", command=self._save_pdf, variant="accent").pack(side="right", padx=4)'),
('ttk.Button(actions, text="הדפס", style="Navy.TButton", command=self._print).pack(side="right", padx=4)',
 'RoundedButton(actions, text="הדפס", command=self._print, variant="primary").pack(side="right", padx=4)')]
    for old,new in pairs: s=s.replace(old,new)
    s=once(s,'        printer_combo = ttk.Combobox(printer_bar, textvariable=self.printer_var, values=self.printers, state="readonly", width=42, justify="right")\n',
        '        printer_combo = RoundedCombo(printer_bar, textvariable=self.printer_var, values=self.printers, state="readonly", width=42)\n',"printer dropdown")
    dialogs=[
('messagebox.showerror("שגיאה בטעינת Excel", str(exc), parent=self)','show_app_dialog(self, "שגיאה בטעינת Excel", str(exc), "error")'),
('messagebox.showwarning("בחירת מאגר שאלות", "יש לבחור קובץ Excel תקין לפני יצירת מבחן.", parent=self)','show_app_dialog(self, "בחירת מאגר שאלות", "יש לבחור קובץ Excel תקין לפני יצירת מבחן.", "warning")'),
('messagebox.showerror("לא ניתן ליצור מבחן", str(exc), parent=self)','show_app_dialog(self, "לא ניתן ליצור מבחן", str(exc), "error")'),
('messagebox.showerror("תצוגה מקדימה", f"לא ניתן להציג את ה־PDF.\\n{exc}", parent=self)','show_app_dialog(self, "תצוגה מקדימה", f"לא ניתן להציג את ה־PDF.\\n{exc}", "error")'),
('messagebox.showinfo("נשמר בהצלחה", f"קובץ ה־PDF נשמר בהצלחה:\\n{path}", parent=self)','show_app_dialog(self, "נשמר בהצלחה", f"קובץ ה־PDF נשמר בהצלחה:\\n{path}", "success")'),
('messagebox.showerror("שגיאה בשמירה", f"לא ניתן לשמור את הקובץ.\\n{exc}", parent=self)','show_app_dialog(self, "שגיאה בשמירה", f"לא ניתן לשמור את הקובץ.\\n{exc}", "error")'),
('messagebox.showwarning("אין מדפסת", "לא נמצאה מדפסת מותקנת במחשב. ניתן לשמור את המבחן כ־PDF.", parent=self)','show_app_dialog(self, "אין מדפסת", "לא נמצאה מדפסת מותקנת במחשב. ניתן לשמור את המבחן כ־PDF.", "warning")'),
('messagebox.showinfo("ההדפסה נשלחה", "המבחן נשלח למדפסת שנבחרה.", parent=self)','show_app_dialog(self, "ההדפסה נשלחה", "המבחן נשלח למדפסת שנבחרה.", "success")'),
('messagebox.showerror("שגיאה בהדפסה", f"לא ניתן להדפיס את המבחן.\\n{exc}\\n\\nאפשר לשמור את המבחן כ־PDF ולנסות שוב.", parent=self)','show_app_dialog(self, "שגיאה בהדפסה", f"לא ניתן להדפיס את המבחן.\\n{exc}\\n\\nאפשר לשמור את המבחן כ־PDF ולנסות שוב.", "error")')]
    for old,new in dialogs: s=s.replace(old,new)
    s=once(s,'        suggested = "מבחן.pdf"\n',
        '        suggested = self._suggested_pdf_name(self.current_result)\n',"save filename")
    s=once(s,'    def _save_pdf(self) -> None:\n',
'''    @staticmethod
    def _suggested_pdf_name(result: ExamResult) -> str:
        name = result.title + ((" – " + result.subtitle) if result.subtitle else "")
        name = re.sub(r'[\\\\/:*?"<>|]', "-", name).strip(" .-")
        return (name or "מבחן") + ".pdf"

    def _save_pdf(self) -> None:
''',"filename method")
    s=once(s,'            for page_number, page in enumerate(document, start=1):\n','            for page in document:\n',"preview pages")
    s=s.replace('                tk.Label(wrap, text=f"עמוד {page_number}", bg="#ffffff", fg=MUTED, font=(FONT_NAME, 9)).pack(fill="x", pady=(2, 5))\n','')
    p.write_text(s,encoding="utf-8")


def patch_logic():
    p=ROOT/"exam_logic.py"; s=p.read_text(encoding="utf-8")
    s=s.replace('title = f"מבחן על {category} (רש״י)"','title = f"מבחן {category}"')
    s=s.replace('title = f"מבחן על {category} (גפ״ת)"','title = f"מבחן {category}"')
    p.write_text(s,encoding="utf-8")


def patch_pdf():
    p=ROOT/"pdf_builder.py"; s=p.read_text(encoding="utf-8")
    s=s.replace('import os\nimport sys\n','import os\nimport re\nimport sys\n')
    s=s.replace('regular = _asset_path("FrankRuhlLibre-Regular.ttf")','regular = _asset_path("DavidLibre-Regular.ttf")')
    s=s.replace('bold = _asset_path("FrankRuhlLibre-Bold.ttf")','bold = _asset_path("DavidLibre-Bold.ttf")')
    s=s.replace('pdf.setFillColor(colors.HexColor("#17283f"))','pdf.setFillColor(colors.HexColor("#164E56"))')
    s=once(s,'''@dataclass(slots=True)
class _QuestionBlock:
    question: Question
    index: int
    paragraphs: list[Paragraph]
    height: float
    gap: float
''','''@dataclass(slots=True)
class _QuestionBlock:
    question: Question
    index: int
    question_label: str
    question_para: Paragraph
    answers: list[tuple[str, Paragraph]]
    question_height: float
    height: float
    question_gap: float
    answer_gap: float
    font_size: float
    answer_size: float
''',"PDF block data")
    start=s.index("def _make_block("); end=s.index("\n\ndef _fit_one_page(",start)
    make=r'''def _ensure_period(text: str) -> str:
    value = (text or "").strip()
    if not value:
        return ""
    value = re.sub(r"[.!?…,:;]+$", "", value).rstrip()
    return value + "."


def _superscript_digits(text: str) -> str:
    return (text or "").translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹"))


def _question_marker(number: int) -> str:
    value = number_to_gematria(number).replace("'", "׳").replace('"', "״")
    return value + "."


def _question_label_width(number: int, font: str, size: float) -> float:
    marker_width = pdfmetrics.stringWidth(_visual(_question_marker(number)), font, size)
    breathing_room = max(5.0, size * 0.60)
    return max(size * 1.8, marker_width + breathing_room)


def _make_block(question: Question, index: int, column_width: float, font: str, bold_font: str, size: float, compact: bool) -> _QuestionBlock:
    label_width = _question_label_width(index + 1, bold_font, size)
    body_width = column_width - label_width
    answer_size = size * 0.96
    parts = [question.question.strip()]
    if question.question_type == "gapat":
        parts.append("[תוס׳]")
    if question.page_text:
        parts.append(f"({format_hebrew_gematria(question.page_text)})")
    parts[0] = _superscript_digits(re.sub(r"[.!?…,:;]+$", "", parts[0]).rstrip())
    question_text = _ensure_period(" ".join(part for part in parts if part))
    q_para = _paragraph(question_text, font=bold_font, size=size,
        leading=size * (1.24 if compact else 1.38), bold=True)
    _, body_height = q_para.wrap(body_width, 10000)
    question_height = max(body_height, size * 1.30)

    answers: list[tuple[str, Paragraph]] = []
    for number, answer in enumerate(question.answers, start=1):
        if not answer.strip():
            continue
        answer_text = _superscript_digits(_ensure_period(answer))
        para = _paragraph(answer_text, font=font, size=answer_size,
            leading=answer_size * (1.24 if compact else 1.36))
        para.wrap(body_width, 10000)
        answers.append((str(number), para))

    question_gap = size * (0.55 if compact else 0.95)
    answer_gap = max(1.2, answer_size * (0.12 if compact else 0.22))
    label_height = answer_size * 1.25
    total_height = question_height + question_gap
    if answers:
        total_height += sum(max(para.height, label_height) for _, para in answers)
        total_height += answer_gap * (len(answers)-1)
    return _QuestionBlock(question,index,_question_marker(index+1),q_para,answers,
        question_height,total_height,question_gap,answer_gap,size,answer_size)
'''
    s=s[:start]+make+s[end:]
    start=s.index("def _draw_blocks("); end=s.index("\n\ndef build_exam_pdf(",start)
    draw=r'''def _draw_blocks(pdf: canvas.Canvas, page_columns: list[list[_PlacedBlock]], *, page_width: float, page_height: float, margin_x: float, margin_bottom: float, first_page: bool, content_top: float, gap: float) -> None:
    gutter = 18
    column_width = (page_width - 2 * margin_x - gutter) / 2
    x_positions = [page_width - margin_x - column_width, margin_x]
    for col_index, placed_blocks in enumerate(page_columns):
        cursor = content_top
        column_x = x_positions[col_index]
        right_edge = column_x + column_width
        for placed in placed_blocks:
            block = placed.block
            pdf.setFillColor(colors.HexColor("#164E56"))
            pdf.setFont("MivchanimHebrewBold", block.font_size)
            pdf.drawRightString(right_edge-1,cursor-block.font_size*0.98,_visual(block.question_label))
            block.question_para.drawOn(pdf,column_x,cursor-block.question_para.height)
            cursor -= block.question_height + block.question_gap
            for answer_index,(number,paragraph) in enumerate(block.answers):
                line_height=max(paragraph.height,block.answer_size*1.25)
                pdf.setFillColor(colors.HexColor("#263C3C"))
                pdf.setFont("MivchanimHebrew",block.answer_size)
                pdf.drawRightString(right_edge-1,cursor-block.answer_size*0.93,_visual(number+"."))
                paragraph.drawOn(pdf,column_x,cursor-paragraph.height)
                cursor -= line_height
                if answer_index < len(block.answers)-1:
                    cursor -= block.answer_gap
            cursor -= gap
'''
    s=s[:start]+draw+s[end:]
    p.write_text(s,encoding="utf-8")


def patch_assets():
    p=ROOT/"build"/"prepare_assets.py"
    p.write_text(r'''from pathlib import Path
from urllib.request import urlopen
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
ASSETS.mkdir(exist_ok=True)

# Font download happens only during packaging; the TTF is embedded in the app.
FONT_REVISION = "97b86ff6f36da243cc5de16185f9e82eebec2970"
FONT_BASE = f"https://raw.githubusercontent.com/google/fonts/{FONT_REVISION}/ofl/davidlibre"
for filename in ("DavidLibre-Regular.ttf", "DavidLibre-Bold.ttf", "OFL.txt"):
    target = ASSETS / ("DavidLibre-OFL.txt" if filename == "OFL.txt" else filename)
    if not target.is_file():
        with urlopen(f"{FONT_BASE}/{filename}", timeout=45) as response:
            target.write_bytes(response.read())

icon_path = ASSETS / "mivchanim.ico"
font_path = ASSETS / "DavidLibre-Bold.ttf"
sizes = [16, 24, 32, 48, 64, 128, 256]
images = []
for size in sizes:
    image = Image.new("RGBA", (size, size), (22, 78, 86, 255))
    draw = ImageDraw.Draw(image)
    inset = max(2, int(size*.08)); stroke = max(1, int(size*.025))
    draw.ellipse((inset,inset,size-inset,size-inset),outline=(112,197,190,255),width=stroke)
    draw.ellipse((inset+stroke*2,inset+stroke*2,size-inset-stroke*2,size-inset-stroke*2),
                 outline=(39,155,155,255),width=max(1,stroke//2))
    try:
        font=ImageFont.truetype(str(font_path),int(size*.60))
        draw.text((size/2,size/2),"מ",font=font,fill=(232,250,247,255),anchor="mm",direction="rtl")
    except Exception:
        draw.line((size*.32,size*.35,size*.32,size*.70),fill=(232,250,247,255),width=max(1,size//13))
        draw.line((size*.32,size*.70,size*.68,size*.70),fill=(232,250,247,255),width=max(1,size//13))
    images.append(image)
images[-1].save(icon_path,format="ICO",sizes=[(size,size) for size in sizes])
print(f"Prepared David Libre fonts and turquoise icon in {ASSETS}")
''',encoding="utf-8")


def patch_tests():
    p=ROOT/"tests"/"test_pdf_builder.py"; s=p.read_text(encoding="utf-8")
    s=s.replace('from pdf_builder import build_exam_pdf',
        'from pdf_builder import build_exam_pdf, _question_marker, _superscript_digits, _question_label_width, _register_fonts')
    s=once(s,'class PdfBuilderTests(unittest.TestCase):\n',
'''class PdfBuilderTests(unittest.TestCase):
    def test_question_labels_are_hebrew_letters(self):
        self.assertEqual(_question_marker(1), "א׳.")
        self.assertEqual(_question_marker(2), "ב׳.")
        self.assertEqual(_question_marker(15), "ט״ו.")
        self.assertEqual(_question_marker(16), "ט״ז.")

    def test_internal_numbers_are_superscript(self):
        self.assertEqual(_superscript_digits("1 בשיירות 2 אין שיירות"), "¹ בשיירות ² אין שיירות")

    def test_question_marker_spacing_scales_after_ten(self):
        _regular_font, bold_font = _register_fonts()
        self.assertGreater(
            _question_label_width(11, bold_font, 10),
            _question_label_width(1, bold_font, 10),
        )

''',"PDF unit tests")
    p.write_text(s,encoding="utf-8")
    p=ROOT/"tests"/"test_exam_logic.py"; s=p.read_text(encoding="utf-8")
    s=s.replace('        self.assertEqual(len(result.questions), 5)\n',
        '        self.assertEqual(len(result.questions), 5)\n        self.assertEqual(result.title, "מבחן בבא מציעא")\n',1)
    p.write_text(s,encoding="utf-8")


def patch_readme():
    (ROOT/"README.md").write_text('''# מערכת מבחנים

תוכנת Windows בעברית ליצירת מבחני גמרא מתוך קובץ Excel מקומי.

## מה כלול
- בחירת מאגר Excel ושמירת הנתיב האחרון.
- יצירת מבחני רש״י וגפ״ת עם טווחי דפים.
- שמירת סדר השאלות לפי הדפים וסדר השורות המקורי בתוך כל דף.
- שמירת סדר התשובות בדיוק לפי עמודות Excel.
- תצוגה מקדימה, שמירת PDF והדפסה.
- ממשק עברי RTL בעיצוב טורקיז עם תיבות וכפתורים מעוגלים.
- גופן David Libre מוטמע מקומית.

## הפעלה למפתח
דרישות: Windows 10 ומעלה, Python 3.13 ו־WebView2 בהתאם לסביבת Windows.

~~~powershell
py -3.13 -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements-build.txt
python build/prepare_assets.py
.\\.venv\\Scripts\\python.exe app.py
~~~

## בניית מתקין Windows
GitHub Actions בונה את Mivchanim-Setup.exe באמצעות PyInstaller ו־Inno Setup. המשתמש הסופי אינו צריך להתקין Python או Node.js. הגופן נארז מראש, ולכן התוכנה אינה צריכה חיבור רשת בזמן הפעלה.

## קובץ Excel
הקובץ נקרא בלבד. המערכת משתמשת בעמודות A–I: קטגוריה, גרש״י/גפ״ת, דף, שאלה, תשובה 1–4 ותשובה נכונה (מידע בלבד).

## בדיקות
~~~powershell
.\\.venv\\Scripts\\python.exe -m unittest discover -s tests -v
~~~
''',encoding="utf-8")


def cleanup():
    shutil.rmtree(ROOT/"ui",ignore_errors=True)
    stale=ROOT/"tests"/"test_print_assets.py"
    if stale.exists(): stale.unlink()
    for name in ("materialize-source-temp.yml","export-source-temp.yml"):
        p=ROOT/".github"/"workflows"/name
        if p.exists(): p.unlink()


def main():
    marker = ROOT / "scripts" / ".approved-fixes-applied"
    if marker.exists():
        print("Approved UI/PDF corrections were already applied.")
        return
    patch_app()
    patch_logic()
    patch_pdf()
    patch_assets()
    patch_tests()
    patch_readme()
    cleanup()
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("Applied once by GitHub Actions.\n", encoding="utf-8")
    print("Approved turquoise UI and PDF fixes applied.")


if __name__=="__main__":
    main()
