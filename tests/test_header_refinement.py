import unittest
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
        self.assertNotIn("<svg", header)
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
