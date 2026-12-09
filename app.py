from __future__ import annotations

import sys
from pathlib import Path

import webview


def resource_path(relative_path: str) -> Path:
    """Resolve resources both from source and from a future PyInstaller bundle."""
    bundle_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return bundle_root / relative_path


def main() -> None:
    ui_file = resource_path("ui/index.html")
    if not ui_file.is_file():
        raise FileNotFoundError(f"קובץ ממשק הבדיקה לא נמצא: {ui_file}")

    webview.create_window(
        title="מערכת מבחנים — בדיקת הדפסה",
        url=str(ui_file),
        width=1180,
        height=900,
        min_size=(820, 650),
        background_color="#e8e5dd",
        text_select=True,
    )

    # Force WebView2 on Windows; do not silently fall back to legacy MSHTML.
    webview.start(gui="edgechromium", debug=False)


if __name__ == "__main__":
    main()
