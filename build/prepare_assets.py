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
