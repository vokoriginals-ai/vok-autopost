"""VOK carousels and the nightly "TODAY IN 5" roundup (1080x1350, house style).

Carousel = cover + 3 to 5 point slides + save/follow slide.
spec = {"title": "...", "highlight": "5 POINTS", "kicker": "EXPLAINED",
        "cover_photo": path, "points": [{"title", "body", "source", "photo"}...]}
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from vok.render import (H, NAVY, RED, VIRAL_TEAL, W, WHITE, _balanced_lines, _draw_hl, _fit_hl,
                        _gradient, _hl_words, _logo, _pill, font, smart_crop)

DEEP = (5, 22, 30)


def _bg() -> Image.Image:
    c = Image.new("RGBA", (W, H), (*DEEP, 255))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
    for r, a in ((620, 30), (480, 40), (340, 50)):
        gd.ellipse((W - 200 - r, 150 - r, W - 200 + r, 150 + r), fill=(40, 150, 150, a + 30))
    c.alpha_composite(glow.filter(ImageFilter.GaussianBlur(90)))
    tex = Image.new("RGBA", (W, H), (0, 0, 0, 0)); td = ImageDraw.Draw(tex)
    for x in range(-H, W, 46):
        td.line((x, H, x + H, 0), fill=(255, 255, 255, 9), width=2)
    c.alpha_composite(tex)
    return c


def _crop(path, w, h) -> Image.Image:
    im = smart_crop(Image.open(path))                       # 1080x1350, subject placed well
    r = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * r), int(im.height * r)), Image.LANCZOS)
    x = (im.width - w) // 2
    y = max(0, min(int(im.height * 0.36 - h * 0.45), im.height - h))
    return im.crop((x, y, x + w, y + h))


def _wrap_even(text, f, max_w, max_lines=6):
    words = text.split()
    for n in range(1, max_lines + 1):
        r = _balanced_lines(words, f, max_w, n)
        if r:
            return r[0]
    return [text]


def _counter(d, i, n):
    f = font(700, 26); t = f"{i}/{n}"
    w = f.getlength(t)
    d.rounded_rectangle((W - 60 - w - 28, 44, W - 60, 92), 24, fill=(0, 0, 0, 120))
    d.text((W - 60 - w - 14, 52), t, font=f, fill=WHITE)


def _swipe(d, y=H - 96):
    f = font(800, 26); t = "SWIPE"
    w = f.getlength(t) + 54
    x = W - 60 - w
    d.text((x, y), t, font=f, fill=VIRAL_TEAL)
    ax, ay = x + f.getlength(t) + 16, y + 18          # drawn arrow (the font has no arrow sign)
    d.line((ax, ay, ax + 34, ay), fill=VIRAL_TEAL, width=5)
    d.polygon([(ax + 38, ay), (ax + 24, ay - 11), (ax + 24, ay + 11)], fill=VIRAL_TEAL)


def cover(spec, out, n):
    c = Image.open(spec["cover_photo"]).convert("RGB")
    c = smart_crop(c).convert("RGBA")
    _gradient(c); _logo(c)
    d = ImageDraw.Draw(c)
    f, lines = _fit_hl(_hl_words(spec["title"], spec.get("highlight", "")), W - 120, (84, 78, 72, 66, 60), 5)
    lh = round(f.size * 1.14)
    y = 1180 - lh * len(lines)
    _pill(d, 60, y - 92, spec.get("kicker", "EXPLAINED"), font(800, 28), VIRAL_TEAL, NAVY)
    _draw_hl(d, lines, f, 60, y, lh, VIRAL_TEAL)
    _counter(d, 1, n); _swipe(d, 1236)
    c.convert("RGB").save(out, quality=92)


def point(p, i, out, n):
    c = _bg()
    ph = 700 if p.get("photo") else 0
    if ph:
        c.paste(_crop(p["photo"], W, ph), (0, 0))
        fade = Image.new("L", (1, 220), 0)
        for y in range(220):
            fade.putpixel((0, y), int(255 * (y / 219) ** 1.5))
        band = Image.new("RGBA", (W, 220), (*DEEP, 255)); band.putalpha(fade.resize((W, 220)))
        c.alpha_composite(band, (0, ph - 220))
    _logo(c)
    d = ImageDraw.Draw(c)
    _counter(d, i + 1, n)
    tf = font(800, 58 if ph else 72)
    bf = font(600, 38 if ph else 46)
    tl = _wrap_even(p["title"].upper(), tf, W - 120, 3)
    bl = _wrap_even(p["body"], bf, W - 120, 7)
    tlh, blh = int(tf.size * 1.2), int(bf.size * 1.38)
    block = 120 + len(tl) * tlh + 24 + len(bl) * blh
    top = ph - 50 if ph else 160
    bottom = H - 130
    y = top + max(0, (bottom - top - block) // 2) if not ph else top
    d.text((56, y - 30), f"{i:02d}", font=font(800, 130), fill=VIRAL_TEAL)
    y += 120
    for line in tl:
        d.text((60, y), line, font=tf, fill=WHITE); y += tlh
    y += 24
    for line in bl:
        d.text((60, y), line, font=bf, fill=(214, 228, 232)); y += blh
    if p.get("source"):
        d.text((60, H - 92), f"Source: {p['source']}", font=font(600, 26), fill=(140, 170, 178))
    _swipe(d)
    c.convert("RGB").save(out, quality=92)


def outro(out, n, line="Save this post to stay updated"):
    c = _bg(); _logo(c); d = ImageDraw.Draw(c); _counter(d, n, n)
    # bookmark icon
    x, y = W // 2 - 60, 380
    d.polygon([(x, y), (x + 120, y), (x + 120, y + 160), (x + 60, y + 115), (x, y + 160)], fill=VIRAL_TEAL)
    f1 = font(800, 64); t1 = "SAVE & SHARE"
    d.text(((W - f1.getlength(t1)) / 2, 610), t1, font=f1, fill=WHITE)
    f2 = font(600, 34)
    d.text(((W - f2.getlength(line)) / 2, 700), line, font=f2, fill=(214, 228, 232))
    f3 = font(800, 44); t3 = "Follow @vokoriginals"
    d.text(((W - f3.getlength(t3)) / 2, 900), t3, font=f3, fill=VIRAL_TEAL)
    c.convert("RGB").save(out, quality=92)


def render_carousel(spec: dict, folder: str | Path) -> list[str]:
    folder = Path(folder); folder.mkdir(parents=True, exist_ok=True)
    n = len(spec["points"]) + 2
    files = [str(folder / f"slide{i + 1}.jpg") for i in range(n)]
    cover(spec, files[0], n)
    for i, p in enumerate(spec["points"], 1):
        point(p, i, files[i], n)
    outro(files[-1], n)
    return files


# ------------------------------------------------------------------ TODAY IN 5

def render_roundup(items: list[dict], date_text: str, out: str) -> str:
    """items: [{"headline", "label", "photo" (path or None)}] x5"""
    c = _bg(); _logo(c); d = ImageDraw.Draw(c)
    hf = font(800, 96)
    d.text((60, 140), "TODAY", font=hf, fill=WHITE)
    d.text((60 + hf.getlength("TODAY "), 140), "IN 5", font=hf, fill=VIRAL_TEAL)
    d.text((62, 258), date_text.upper(), font=font(700, 30), fill=(150, 180, 188))
    y = 350
    row = 186
    for i, it in enumerate(items[:5], 1):
        d.line((60, y - 14, W - 60, y - 14), fill=(255, 255, 255, 30), width=2)
        th = 160
        if it.get("photo"):
            t = _crop(it["photo"], th, th)
            m = Image.new("L", (th, th), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, th, th), 18, fill=255)
            c.paste(t, (60, y), m)
        else:
            d.rounded_rectangle((60, y, 60 + th, y + th), 18, fill=(20, 60, 70))
            d.text((60 + 34, y + 30), f"{i}", font=font(800, 80), fill=VIRAL_TEAL)
        x = 60 + th + 30
        lab = it.get("label", "NEWS").upper()
        lf = font(800, 20)
        bg = RED if lab == "BREAKING" else VIRAL_TEAL
        lw = lf.getlength(lab)
        d.rounded_rectangle((x, y + 4, x + lw + 20, y + 34), 6, fill=bg)
        d.text((x + 10, y + 8), lab, font=lf, fill=WHITE if lab == "BREAKING" else NAVY)
        d.text((x + lw + 34, y + 2), f"{i:02d}", font=font(800, 28), fill=(150, 180, 188))
        for size in (34, 31, 28, 26):                   # always 2 lines max
            tf = font(700, size)
            r = _balanced_lines(it["headline"].split(), tf, W - x - 60, 2) or \
                _balanced_lines(it["headline"].split(), tf, W - x - 60, 1)
            if r: lines = r[0]; break
        else:
            lines = [it["headline"][:60] + "..."]
        for k, line in enumerate(lines):
            d.text((x, y + 50 + k * int(tf.size * 1.25)), line, font=tf, fill=WHITE)
        y += row
    f3 = font(800, 34); t3 = "Follow @vokoriginals for more"
    d.text(((W - f3.getlength(t3)) / 2, H - 92), t3, font=f3, fill=VIRAL_TEAL)
    c.convert("RGB").save(out, quality=92)
    return out
