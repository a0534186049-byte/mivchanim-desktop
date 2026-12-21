"""Original Pillow artwork used by the offline application."""
from PIL import Image, ImageDraw, ImageFilter
from theme import TEAL_DARK, TEAL, GOLD

def make_header(width: int, height: int = 200) -> Image.Image:
    width, height = max(1, int(width)), max(1, int(height))
    image = Image.new("RGB", (width, height), TEAL_DARK)
    pixels = image.load()
    left = (15, 76, 92)
    right = (31, 154, 154)
    for x in range(width):
        t = x / max(1, width - 1)
        color = tuple(int(left[i] * (1-t) + right[i] * t) for i in range(3))
        for y in range(height):
            glow = max(0.0, 1 - abs(y - height * .45) / (height * .8)) * .12
            pixels[x, y] = tuple(min(255, int(v + (255-v)*glow)) for v in color)
    draw = ImageDraw.Draw(image, "RGBA")
    # Flowing horizon bands and subtle gold accents.
    draw.arc((-width*.18, -height*.95, width*.88, height*1.75), 195, 345,
             fill=(197,164,103,190), width=max(2, height//38))
    draw.arc((width*.30, -height*.75, width*1.18, height*1.65), 195, 345,
             fill=(225,244,240,110), width=max(2, height//55))
    # Open book illustration, drawn entirely in original vector-like shapes.
    cx, cy = int(width*.14), int(height*.52)
    scale = min(height/150, width/420)
    book_w, book_h = int(145*scale), int(70*scale)
    shadow = Image.new("RGBA", image.size, (0,0,0,0))
    sd = ImageDraw.Draw(shadow)
    sd.ellipse((cx-book_w*.9, cy+book_h*.35, cx+book_w*.9, cy+book_h*.62),
               fill=(0,0,0,65))
    shadow = shadow.filter(ImageFilter.GaussianBlur(max(2,int(5*scale))))
    image = Image.alpha_composite(image.convert("RGBA"), shadow)
    draw = ImageDraw.Draw(image, "RGBA")
    draw.polygon([(cx,cy+book_h*.42),(cx-book_w,cy-book_h*.35),
                  (cx-book_w*.95,cy-book_h*.95),(cx,cy-book_h*.48)],
                 fill=(250,248,239,255), outline=(197,164,103,255))
    draw.polygon([(cx,cy+book_h*.42),(cx+book_w,cy-book_h*.35),
                  (cx+book_w*.95,cy-book_h*.95),(cx,cy-book_h*.48)],
                 fill=(255,253,246,255), outline=(197,164,103,255))
    draw.line((cx,cy-book_h*.48,cx,cy+book_h*.42), fill=(15,76,92,220), width=max(2,int(2*scale)))
    for n in range(3):
        yy = cy-book_h*.68+n*book_h*.22
        draw.line((cx-book_w*.82,yy,cx-book_w*.20,yy+book_h*.08),
                  fill=(31,110,112,130), width=max(1,int(1.5*scale)))
        draw.line((cx+book_w*.20,yy+book_h*.08,cx+book_w*.82,yy),
                  fill=(31,110,112,130), width=max(1,int(1.5*scale)))
    return image.convert("RGB")

def make_logo(size: int = 256) -> Image.Image:
    s = 1024
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((8, 8, s-8, s-8), fill="#0F4C5C", outline="#C5A467", width=40)
    d.rounded_rectangle((290, 210, 734, 814), 44, fill="white")
    for y in (330, 450, 570, 690):
        d.ellipse((622, y-34, 690, y+34), outline="#1F9A9A", width=20)
        d.line((350, y, 570, y), fill="#0F4C5C", width=36)
    # Small gold pen accent.
    d.line((690, 270, 790, 170), fill="#C5A467", width=28)
    d.polygon([(790,170),(812,148),(800,185)], fill="#F4E8C9")
    return im.resize((size, size), Image.Resampling.LANCZOS)
