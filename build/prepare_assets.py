from pathlib import Path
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

# Generate a transparent circular test-sheet icon from the original project artwork.
import sys
sys.path.insert(0, str(ROOT))
from art import make_logo

icon_path = ASSETS / "mivchanim.ico"
sizes = [16, 24, 32, 48, 64, 128, 256]
make_logo(256).save(icon_path, format="ICO", sizes=[(size, size) for size in sizes])
print(f"Prepared David Libre fonts and circular test-sheet icon in {ASSETS}")
