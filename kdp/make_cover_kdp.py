"""Copertina verticale per KDP (2400×3840, rapporto 1:1,6): stessa grafica della copertina del podcast
(griglia curvata da un pozzo di potenziale, geodetica), titolo, sottotitolo e autore. Solo Pillow e font di sistema."""
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 2400, 3840
SS = 2
BG, GRID, LINE, TEXT, SUB = (14, 17, 28), (60, 74, 110), (232, 168, 76), (240, 236, 226), (168, 176, 196)
SERIF = "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf"
SERIF_I = "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"
SANS = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"

def warp(x, y, cx, cy, depth, r):
    dx, dy = x - cx, y - cy
    k = depth * math.exp(-(math.hypot(dx, dy) / r) ** 2)
    return x - dx * k, y - dy * k

def fit(text, path, size, width):
    font = ImageFont.truetype(path, size)
    while font.getlength(text) > width and size > 40:
        size -= 4
        font = ImageFont.truetype(path, size)
    return font

def main(out):
    Sw, Sh = W * SS, H * SS
    img = Image.new("RGB", (Sw, Sh), BG)
    d = ImageDraw.Draw(img)
    cx, cy, depth, r = Sw * 0.56, Sh * 0.33, 0.55, Sw * 0.28
    step, n = Sw / 19, 160
    cols, rows = int(Sw / step) + 4, int(Sh / step) + 4
    for i in range(-2, cols):
        pts = [warp(i * step, -2 * step + j * (Sh + 4 * step) / n, cx, cy, depth, r) for j in range(n + 1)]
        d.line(pts, fill=GRID, width=3 * SS)
    for i in range(-2, rows):
        pts = [warp(-2 * step + j * (Sw + 4 * step) / n, i * step, cx, cy, depth, r) for j in range(n + 1)]
        d.line(pts, fill=GRID, width=3 * SS)
    glow = Image.new("RGB", (Sw, Sh), (0, 0, 0))
    g = ImageDraw.Draw(glow)
    p0, p2 = (-0.05 * Sw, 0.44 * Sh), (1.05 * Sw, 0.06 * Sh)
    c = (cx - 0.10 * Sw, cy + 0.17 * Sh)
    pts = []
    for j in range(500):
        t = j / 499
        pts.append(((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t ** 2 * p2[0],
                    (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t ** 2 * p2[1]))
    g.line(pts, fill=LINE, width=22 * SS)
    glow = glow.filter(ImageFilter.GaussianBlur(34 * SS))
    img = Image.composite(glow, img, glow.convert("L").point(lambda v: min(255, v * 2)))
    ImageDraw.Draw(img).line(pts, fill=LINE, width=8 * SS)
    img = img.resize((W, H), Image.LANCZOS)
    shade = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shade).rectangle([0, int(H * 0.56), W, H], fill=215)
    img = Image.composite(Image.new("RGB", (W, H), BG), img, shade.filter(ImageFilter.GaussianBlur(160)))
    d = ImageDraw.Draw(img)
    m = 200                                   # margine: fuori dalla zona di taglio/rifilo
    top = H * 0.60
    big = fit("a minima energia", SERIF, 330, W - 2 * m)
    d.text((m, top), "L'universo", font=big, fill=TEXT)
    d.text((m, top + 330), "a minima energia", font=big, fill=TEXT)
    sub = fit("Teoria e metafisica", SERIF_I, 130, W - 2 * m)
    d.text((m, top + 760), "Teoria e metafisica", font=sub, fill=SUB)
    d.text((m, top + 910), "del fatalismo quantico", font=sub, fill=SUB)
    d.text((m, H - 330), "SIMONE RAZZANO", font=ImageFont.truetype(SANS, 100), fill=LINE)
    img.save(out, "JPEG", quality=92, optimize=True, dpi=(300, 300))
    print(out, f"{Path(out).stat().st_size // 1024} KB")

if __name__ == "__main__":
    main(Path(__file__).with_name("cover-front.jpg"))
