from pathlib import Path
from urllib.request import urlopen
import sys

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
WEB_FONTS = ROOT / "web" / "fonts"
ASSETS.mkdir(exist_ok=True)
WEB_FONTS.mkdir(parents=True, exist_ok=True)

def download_if_missing(target: Path, url: str) -> None:
    if target.is_file() and target.stat().st_size > 1000:
        return
    print(f"Downloading bundled asset: {target.name}")
    with urlopen(url, timeout=60) as response:
        data = response.read()
    if len(data) < 1000:
        raise RuntimeError(f"Downloaded asset is unexpectedly small: {target}")
    target.write_bytes(data)

# Fonts are downloaded at build time and bundled locally; the app never uses a CDN.
DAVID_REVISION = "97b86ff6f36da243cc5de16185f9e82eebec2970"
DAVID_BASE = f"https://raw.githubusercontent.com/google/fonts/{DAVID_REVISION}/ofl/davidlibre"
for filename, target_name in (
    ("DavidLibre-Regular.ttf", "DavidLibre-Regular.ttf"),
    ("DavidLibre-Bold.ttf", "DavidLibre-Bold.ttf"),
    ("OFL.txt", "DavidLibre-OFL.txt"),
):
    download_if_missing(ASSETS / target_name, f"{DAVID_BASE}/{filename}")

# Heebo is the Hebrew/Latin interface sans-serif, under SIL Open Font License 1.1.
HEEBO_REVISION = "804ab16a8ff8ac0072e7c5ecc34e381b4a710177"
HEEBO_BASE = f"https://raw.githubusercontent.com/google/fonts/{HEEBO_REVISION}/ofl/heebo"
download_if_missing(WEB_FONTS / "Heebo[wght].ttf", f"{HEEBO_BASE}/Heebo%5Bwght%5D.ttf")
download_if_missing(WEB_FONTS / "OFL-Heebo.txt", f"{HEEBO_BASE}/OFL.txt")

sys.path.insert(0, str(ROOT))
from art import make_logo

icon_path = ASSETS / "mivchanim.ico"
sizes = [16, 24, 32, 48, 64, 128, 256]
make_logo(256).save(icon_path, format="ICO", sizes=[(size, size) for size in sizes])
print(f"Prepared local fonts and application icon in {ASSETS}")# Generate the exact Windows application icon from the committed Design A PNG.
# This runs only on the build machine; all resulting assets are bundled into the installer.
logo_png = ASSETS / "logo.png"
if not logo_png.is_file():
    raise RuntimeError("Missing assets/logo.png; the original Design A logo must be committed.")

icon_path = ASSETS / "mivchanim.ico"
with Image.open(logo_png) as logo:
    logo = logo.convert("RGBA")
    logo.save(icon_path, format="ICO", sizes=[
        (16, 16), (24, 24), (32, 32), (48, 48),
        (64, 64), (128, 128), (256, 256),
    ])

print(f"Prepared local fonts and Design A application icon in {ASSETS}")
