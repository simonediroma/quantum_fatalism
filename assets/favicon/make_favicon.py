"""Favicon del sito, dallo stesso segno della copertina: la geodetica dorata che curva
su una griglia piegata da un pozzo. Genera SVG, ICO (16/32/48), PNG 180 (Apple) e 192/512 (Android)."""
from pathlib import Path
from PIL import Image, ImageDraw

HERE = Path(__file__).parent
BG, GRID, GOLD = (14, 17, 28), (60, 74, 110), (232, 168, 76)

SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
<rect width="64" height="64" rx="14" fill="#0e111c"/>
<g fill="none" stroke="#3c4a6e" stroke-width="2.2">
<path d="M20 6 Q30 34 20 58"/><path d="M44 6 Q34 34 44 58"/><path d="M6 22 Q32 32 58 22"/><path d="M6 44 Q32 34 58 44"/>
</g>
<path d="M4 46 Q30 54 60 10" fill="none" stroke="#e8a84c" stroke-width="4.5" stroke-linecap="round"/>
</svg>
"""

def quad(p0, c, p2, n=60):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t ** 2 * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t ** 2 * p2[1]) for t in (i / n for i in range(n + 1))]

def render(size):
    s = 8                                  # supersampling
    W = 64 * s
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, W - 1, W - 1], radius=14 * s, fill=BG)
    k = lambda pts: [(x * s, y * s) for x, y in pts]
    if size >= 48:                          # la griglia si legge solo nelle icone grandi
        for p0, c, p2 in [((20, 6), (30, 34), (20, 58)), ((44, 6), (34, 34), (44, 58)),
                          ((6, 22), (32, 32), (58, 22)), ((6, 44), (32, 34), (58, 44))]:
            d.line(k(quad(p0, c, p2)), fill=GRID, width=int(2.2 * s))
    w = 4.5 if size >= 48 else 9            # tratto più spesso dove l'icona è minuscola
    r = w * s / 2
    for x, y in k(quad((4, 46), (30, 54), (60, 10), n=600)):   # cerchi fitti: curva liscia
        d.ellipse([x - r, y - r, x + r, y + r], fill=GOLD)
    return img.resize((size, size), Image.LANCZOS)

if __name__ == "__main__":
    (HERE / "favicon.svg").write_text(SVG, encoding="utf-8")
    render(48).save(HERE / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)],
                    append_images=[render(16), render(32)])
    for name, size in [("apple-touch-icon.png", 180), ("icon-192.png", 192), ("icon-512.png", 512)]:
        img = render(size)
        if name.startswith("apple"):        # iOS non vuole trasparenza
            bg = Image.new("RGB", img.size, BG); bg.paste(img, mask=img.split()[3]); img = bg
        img.save(HERE / name)
    print("favicon generate in", HERE)
