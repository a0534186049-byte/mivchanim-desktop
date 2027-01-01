import unittest
import hashlib
import subprocess
from pathlib import Path
from PIL import Image
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]


class HeaderRefinementTests(unittest.TestCase):
    def test_approved_header_assets_are_local(self):
        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        css = (ROOT / "web/style.css").read_text(encoding="utf-8")
        header = html.split("<header", 1)[1].split("</header>", 1)[0]
        self.assertIn("<h1>מבחנון</h1>", header)
        self.assertIn("יצירת מבחנים", header)
        self.assertNotIn("brand-logo", header)
        self.assertNotIn("hero-corner-ornament", header)
        self.assertIn('<div class="hero-corner-mask" aria-hidden="true"></div>', header)
        # The one SVG only masks the previous book footprint: no corner ornament.
        self.assertEqual(header.count("<svg"), 1)
        self.assertIn('class="hero-book-background"', header)
        self.assertIn('class="hero-book-photo" src="img/book.png"', header)
        self.assertIn("hero-book-photo{position:absolute;", css)
        self.assertIn("top:2.5%;left:50%;height:44.5%;width:auto;", css)
        self.assertIn("transform:translateX(-50%);z-index:3;pointer-events:none;", css)
        # prepare_assets.py crops and cleans the shared original identically in both branches.
        book_path = ROOT / "web/img/book.png"
        self.assertEqual(book_path.read_bytes(), (ROOT / "assets/web/img/book.png").read_bytes())
        with Image.open(book_path) as book:
            self.assertEqual(book.size, (900, 455))
            self.assertEqual(book.mode, "RGBA")
        if (ROOT / ".git").exists():
            raw_book = subprocess.check_output(["git", "show", "HEAD:assets/web/img/book.png"], cwd=ROOT)
            self.assertEqual(hashlib.sha256(raw_book).hexdigest(), "0675e26e996a362189ee3c6aec8ba735f67b09ef11925a51e0a4737205ce72db")
        self.assertEqual(hashlib.sha256((ROOT / "web/img/header-reference.webp").read_bytes()).hexdigest(), "61a94d63256c8fbf55fb5392e0272db89c977ea170f70c85fa3213357d6b22dd")
        self.assertNotIn("hero-corner-mask svg", css)
        self.assertNotIn("https://", header)
        self.assertIn('url("img/header-reference.webp")', css)
        with Image.open(ROOT / "web/img/header-reference.webp") as art:
            self.assertGreaterEqual(art.width, 1500)
            self.assertGreaterEqual(art.width / art.height, 6.0)
            art.verify()

    def test_new_logo_and_native_window_controls(self):
        app = (ROOT / "app.py").read_text(encoding="utf-8")
        html = (ROOT / "web/index.html").read_text(encoding="utf-8")
        self.assertIn('APP_NAME = "מבחנון"', app)
        self.assertIn("frameless=True", app)
        self.assertIn("confirm_close=False", app)
        self.assertNotIn("global.quitConfirmation", app)
        self.assertIn("pywebview-drag-region", html)
        js = (ROOT / "web/app.js").read_text(encoding="utf-8")
        self.assertIn('class="header-drag pywebview-drag-region"', html)
        self.assertNotIn('class="hero pywebview-drag-region"', html)
        for method in ("minimize_window", "toggle_window", "close_window"):
            self.assertIn(f'"{method}"', js)
            self.assertIn(f"def {method}(", app)
        logo = ROOT / "assets/logo.svg"
        self.assertEqual(logo.read_bytes(), (ROOT / "web/img/logo.svg").read_bytes())
        svg = ElementTree.parse(logo)
        self.assertIn("מבחנון", "".join(svg.getroot().itertext()))
        with Image.open(ROOT / "assets/logo.png") as icon:
            self.assertEqual(icon.size, (256, 256))
            self.assertEqual(icon.mode, "RGBA")
            self.assertEqual(icon.getpixel((0, 0))[3], 0)


if __name__ == "__main__":
    unittest.main()
