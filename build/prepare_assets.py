from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
ASSETS.mkdir(exist_ok=True)

variable = ASSETS / "FrankRuhlLibre-variable.ttf"
regular = ASSETS / "FrankRuhlLibre-Regular.ttf"
bold = ASSETS / "FrankRuhlLibre-Bold.ttf"
if not variable.is_file():
    raise FileNotFoundError(f"Frank Ruhl Libre source font is missing: {variable}")

for weight, output in ((400, regular), (700, bold)):
    font = TTFont(str(variable))
    static = instantiateVariableFont(font, {"wght": weight}, inplace=False)
    static.save(str(output))

icon_path = ASSETS / "mivchanim.ico"
font_path = bold if bold.exists() else regular
sizes = [16, 24, 32, 48, 64, 128, 256]
images = []
for size in sizes:
    image = Image.new("RGBA", (size, size), (23, 40, 63, 255))
    draw = ImageDraw.Draw(image)
    inset = max(2, int(size * 0.08))
    stroke = max(1, int(size * 0.025))
    draw.ellipse((inset, inset, size - inset, size - inset), outline=(182, 154, 98, 255), width=stroke)
    draw.ellipse((inset + stroke * 2, inset + stroke * 2, size - inset - stroke * 2, size - inset - stroke * 2), outline=(128, 109, 71, 255), width=max(1, stroke // 2))
    try:
        font = ImageFont.truetype(str(font_path), int(size * 0.60))
        draw.text((size / 2, size / 2), "מ", font=font, fill=(242, 228, 197, 255), anchor="mm", direction="rtl")
    except Exception:
        # The outer seal remains a valid fallback if a font renderer cannot draw Hebrew.
        draw.line((size * .32, size * .35, size * .32, size * .70), fill=(242, 228, 197, 255), width=max(1, size // 13))
        draw.line((size * .32, size * .70, size * .68, size * .70), fill=(242, 228, 197, 255), width=max(1, size // 13))
    images.append(image)
images[-1].save(icon_path, format="ICO", sizes=[(size, size) for size in sizes])
print(f"Prepared fonts and icon in {ASSETS}")
