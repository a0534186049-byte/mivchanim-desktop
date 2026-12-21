"""Small reusable Tkinter helpers for scrolling and layout."""
import tkinter as tk

def install_wheel(root: tk.Misc, canvases: tuple[tk.Canvas, ...]) -> None:
    """Route the mouse wheel only to the scroll canvas under the pointer."""
    def wheel(event):
        widget = root.winfo_containing(event.x_root, event.y_root)
        if widget is None:
            return
        top = widget.winfo_toplevel()
        if top is not root:
            return
        while widget is not None:
            if widget in canvases:
                first, last = widget.yview()
                if first > 0 or last < 1:
                    units = -1 if event.delta > 0 else 1
                    widget.yview_scroll(units, "units")
                return "break"
            widget = getattr(widget, "master", None)
    root.bind_all("<MouseWheel>", wheel, add="+")
