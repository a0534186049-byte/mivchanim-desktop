from pathlib import Path
from urllib.request import urlopen

from PIL import Image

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


# All typefaces are placed in the application bundle. No runtime CDN is used.
DAVID_REVISION = "97b86ff6f36da243cc5de16185f9e82eebec2970"
DAVID_BASE = f"https://raw.githubusercontent.com/google/fonts/{DAVID_REVISION}/ofl/davidlibre"
for filename, target_name in (
    ("DavidLibre-Regular.ttf", "DavidLibre-Regular.ttf"),
    ("DavidLibre-Bold.ttf", "DavidLibre-Bold.ttf"),
    ("OFL.txt", "DavidLibre-OFL.txt"),
):
    download_if_missing(ASSETS / target_name, f"{DAVID_BASE}/{filename}")

HEEBO_REVISION = "804ab16a8ff8ac0072e7c5ecc34e381b4a710177"
HEEBO_BASE = f"https://raw.githubusercontent.com/google/fonts/{HEEBO_REVISION}/ofl/heebo"
download_if_missing(WEB_FONTS / "Heebo[wght].ttf", f"{HEEBO_BASE}/Heebo%5Bwght%5D.ttf")
download_if_missing(WEB_FONTS / "OFL-Heebo.txt", f"{HEEBO_BASE}/OFL.txt")

# The exact transparent book image is supplied as a PNG and must be committed locally.
book_png = ASSETS / "web" / "img" / "book-optimized.png"
if not book_png.is_file() or book_png.stat().st_size < 1000:
    raise RuntimeError("Missing assets/web/img/book-optimized.png; the approved transparent book image must be committed.")
with Image.open(book_png) as book:
    has_alpha = (
        book.mode in {"RGBA", "LA"}
        or (book.mode == "P" and "transparency" in book.info)
    )
    if book.size[0] < 400 or not has_alpha:
        raise RuntimeError("assets/web/img/book-optimized.png must be at least 400 pixels wide and preserve transparency.")
    if book.convert("RGBA").getchannel("A").getpixel((0, 0)) != 0:
        raise RuntimeError("assets/web/img/book-optimized.png must have a transparent background.")
if book_png.stat().st_size > 512_000:
    print(f"Book image is {book_png.stat().st_size} bytes; consider optimizing it to about 500 KB.")

# Build both the executable and installer icons from the exact supplied Design A logo.
logo_png = ASSETS / "logo.png"
if not logo_png.is_file():
    raise RuntimeError("Missing assets/logo.png; the original Design A logo must be committed.")

icon_path = ASSETS / "mivchanim.ico"
if not icon_path.is_file():
    with Image.open(logo_png) as logo:
        logo.convert("RGBA").save(
            icon_path,
            format="ICO",
            sizes=[
                (16, 16), (24, 24), (32, 32), (48, 48),
                (64, 64), (128, 128), (256, 256),
            ],
        )

print(f"Prepared local fonts and Design A application icon in {ASSETS}")
