from pathlib import Path
from urllib.request import urlopen
import shutil

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
WEB_FONTS = ROOT / "web" / "fonts"
WEB_IMG = ROOT / "web" / "img"
ASSETS.mkdir(exist_ok=True)
WEB_FONTS.mkdir(parents=True, exist_ok=True)
WEB_IMG.mkdir(parents=True, exist_ok=True)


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

# Keep every typeface beside the local HTML/CSS entry point. This avoids relying on
# parent-directory file URLs inside the packaged WebView.
for filename in (
    "FrankRuhlLibre-variable.ttf",
    "DavidLibre-Regular.ttf",
    "DavidLibre-Bold.ttf",
):
    source_font = ASSETS / filename
    target_font = WEB_FONTS / filename
    if not source_font.is_file() or source_font.stat().st_size < 1000:
        raise RuntimeError(f"Missing required bundled font: {source_font}")
    if not target_font.is_file() or target_font.stat().st_size != source_font.stat().st_size:
        shutil.copyfile(source_font, target_font)

# Clean the supplied transparent image, keeping only the connected book and ribbon.
from collections import deque

book_png = ASSETS / "web" / "img" / "book.png"
book_temp = ASSETS / "web" / "img" / "book-cleaned.tmp.png"
if not book_png.is_file() or book_png.stat().st_size < 1000:
    raise RuntimeError("Missing assets/web/img/book.png; the approved transparent book image must be committed.")

with Image.open(book_png) as source:
    source = source.convert("RGBA")
    if source.width < 400 or source.getchannel("A").getpixel((0, 0)) != 0:
        raise RuntimeError("The approved book image must be at least 400 pixels wide with a transparent background.")
    width, height = source.size
    alpha = source.getchannel("A")
    alpha_data = alpha.load()
    seen = bytearray(width * height)
    largest_component = []
    largest_bbox = None

    for y in range(height):
        for x in range(width):
            index = y * width + x
            if seen[index] or alpha_data[x, y] == 0:
                continue
            queue = deque([(x, y)])
            seen[index] = 1
            component = []
            min_x = max_x = x
            min_y = max_y = y
            while queue:
                px, py = queue.popleft()
                component.append((px, py))
                min_x, max_x = min(min_x, px), max(max_x, px)
                min_y, max_y = min(min_y, py), max(max_y, py)
                for nx, ny in ((px - 1, py), (px + 1, py), (px, py - 1), (px, py + 1)):
                    if 0 <= nx < width and 0 <= ny < height:
                        ni = ny * width + nx
                        if not seen[ni] and alpha_data[nx, ny] > 0:
                            seen[ni] = 1
                            queue.append((nx, ny))
            if len(component) > len(largest_component):
                largest_component = component
                largest_bbox = (min_x, min_y, max_x, max_y)

    if len(largest_component) < 50_000 or largest_bbox is None:
        raise RuntimeError("The book image could not be isolated safely.")

    clean_alpha = Image.new("L", (width, height), 0)
    clean_pixels = clean_alpha.load()
    for px, py in largest_component:
        clean_pixels[px, py] = alpha_data[px, py]

    clean = source.copy()
    clean.putalpha(clean_alpha)
    min_x, min_y, max_x, max_y = largest_bbox
    padding = 12
    clean = clean.crop((
        max(0, min_x - padding),
        max(0, min_y - padding),
        min(width, max_x + padding + 1),
        min(height, max_y + padding + 1),
    ))
    # 900px is more than 2x the on-screen display width and keeps the PNG below ~500KB.
    clean.thumbnail((900, 900), Image.Resampling.LANCZOS)
    clean.save(book_temp, format="PNG", optimize=True, compress_level=9)

book_temp.replace(book_png)

with Image.open(book_png) as clean_book:
    if clean_book.mode != "RGBA" or clean_book.getchannel("A").getpixel((0, 0)) != 0:
        raise RuntimeError("The cleaned book PNG did not preserve transparency.")

if book_png.stat().st_size > 512_000:
    print(f"Cleaned book image is {book_png.stat().st_size} bytes; expected target is about 500KB.")

# The HTML loads the book relative to web/index.html; include it inside the web bundle.
web_book = WEB_IMG / "book.png"
shutil.copyfile(book_png, web_book)
if not web_book.is_file() or web_book.stat().st_size != book_png.stat().st_size:
    raise RuntimeError("The cleaned transparent book image was not copied into web/img.")

# Build both the executable and installer icons from the exact supplied Design A logo.
logo_png = ASSETS / "logo.png"
if not logo_png.is_file():
    raise RuntimeError("Missing assets/logo.png; the original Design A logo must be committed.")

icon_path = ASSETS / "mivchanim.ico"
if not icon_path.is_file():
    with Image.open(logo_png) as source_logo:
        logo = source_logo.convert("RGBA")
        # The approved raster logo is 128px; upscale once for the 256px icon layer.
        if logo.size != (256, 256):
            logo = logo.resize((256, 256), Image.Resampling.LANCZOS)
        logo.save(
            icon_path,
            format="ICO",
            sizes=[
                (16, 16), (24, 24), (32, 32), (48, 48),
                (64, 64), (128, 128), (256, 256),
            ],
        )

expected_icon_sizes = {(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)}
with Image.open(icon_path) as application_icon:
    actual_icon_sizes = application_icon.ico.sizes()
if not expected_icon_sizes.issubset(actual_icon_sizes):
    raise RuntimeError(
        "The application icon is stale or incomplete. Remove assets/mivchanim.ico "
        "and rebuild it from the approved assets/logo.png."
    )

print(f"Prepared local fonts, transparent book image, and Design A application icon in {ASSETS}")
