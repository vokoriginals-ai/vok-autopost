"""VOK EXPLAINED carousel, design C (research-based).

What the big newsrooms do, applied here:
- open with a bang: the first slide is the hook (Economist "don't bury the lede")
- text on images + explainer format (BBC News Instagram formula)
- big-number slides (BBC "Go Figure": the key figures of a story, huge)
- one distinctive colour decision + a serif = elegance (Semafor's cream canvas)
- strong visual hierarchy: one highlight colour for what matters (Economist charts)
- every slide works like a poster, the series stays one system
Creative touch: slides 1 and 2 share ONE panoramic photo, so the swipe feels continuous.
Rhythm: photo (dark) slides alternate with cream "paper" slides.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from vok.render import LOGO, NAVY, VIRAL_TEAL, W, H, WHITE, _balanced_lines, font

ROOT = Path(__file__).resolve().parent.parent
CREAM = (244, 239, 228)
INK = (20, 26, 30)
MUTED = (98, 104, 108)
TEAL = (14, 134, 122)          # deeper teal that reads on cream
LINE = (205, 198, 184)


def serif(w, s):
    return ImageFont.truetype(str(ROOT / "assets" / f"source-serif-4-latin-{w}-normal.woff"), s)


def even(text, f, max_w, max_lines=7):
    ws = text.split()
    for n in range(1, max_lines + 1):
        r = _balanced_lines(ws, f, max_w, n)
        if r:
            return r[0]
    return [text]


def fit(text, max_w, sizes, max_lines, mk):
    for s in sizes:
        f = mk(s)
        for n in range(1, max_lines + 1):
            r = _balanced_lines(text.split(), f, max_w, n)
            if r and (n == 1 or r[1] < 0.45):
                return f, r[0]
    f = mk(sizes[-1]); return f, even(text, f, max_w, max_lines)


def spaced(d, xy, text, f, fill, track=4):
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=f, fill=fill); x += f.getlength(ch) + track
    return x


def logo(c, x, y, h=50, color=None):
    if not LOGO.exists():
        return
    lg = Image.open(LOGO).convert("RGBA"); lg.thumbnail((400, h), Image.LANCZOS)
    if color:
        a = lg.split()[3]; lg = Image.new("RGBA", lg.size, (*color, 255)); lg.putalpha(a)
    c.alpha_composite(lg, (x, y))


def header(c, d, i, n, topic, dark):
    fg = WHITE if dark else INK
    mute = (225, 232, 234) if dark else MUTED
    logo(c, 60, 52, 46, None if dark else INK)
    f = font(700, 22)
    t = f"{i:02d} / {n:02d}"
    spaced(d, (W - 60 - f.getlength(t) - 4 * len(t), 64), t, f, mute, 4)
    lab = font(700, 20)
    w = sum(lab.getlength(ch) + 4 for ch in topic.upper())
    spaced(d, ((W - w) / 2, 66), topic.upper(), lab, mute, 4)


def footer(d, text, dark):
    d.line((60, H - 108, W - 60, H - 108), fill=(255, 255, 255, 70) if dark else LINE, width=2)
    d.text((60, H - 86), text, font=font(600, 22), fill=(205, 214, 218) if dark else MUTED)


def cover_crop(im, w, h, fy=0.5):
    s = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * s + 0.5), int(im.height * s + 0.5)), Image.LANCZOS)
    x = (im.width - w) // 2
    y = int(max(0, min(im.height - h, im.height * fy - h / 2)))
    return im.crop((x, y, x + w, y + h))


def shade(c, top=0.0, a0=60, a1=235, start=0.0):
    col = Image.new("L", (1, H), 0)
    for y in range(H):
        t = max(0.0, (y / H - start) / (1 - start)) if y / H >= start else 0
        col.putpixel((0, y), int(a0 + (a1 - a0) * t ** 1.4))
    g = Image.new("RGBA", (W, H), (8, 18, 24, 0)); g.putalpha(col.resize((W, H))); c.alpha_composite(g)


# ------------------------------------------------------------------ slide types

def panorama(photo, out1, out2, spec, n):
    """Slides 1+2 cut from ONE wide photo: the swipe continues the picture."""
    im = Image.open(photo).convert("RGB")
    pano = cover_crop(im, 2 * W, H, 0.55).convert("RGBA")
    # 1: the hook
    c = pano.crop((0, 0, W, H)); shade(c, a0=70, a1=240, start=0.25)
    d = ImageDraw.Draw(c, "RGBA"); header(c, d, 1, n, spec["topic"], True)
    kf = font(800, 24)
    f, ls = fit(spec["title"], W - 130, range(96, 62, -4), 4, lambda s: serif(700, s))
    y = H - 300 - int(f.size * 1.08) * len(ls)
    d.rectangle((60, y - 74, 60 + sum(kf.getlength(ch) + 6 for ch in "VOK EXPLAINED") + 28, y - 30), fill=VIRAL_TEAL)
    spaced(d, (74, y - 68), "VOK EXPLAINED", kf, NAVY, 6)
    for l in ls:
        d.text((60, y), l, font=f, fill=WHITE); y += int(f.size * 1.08)
    d.line((64, y + 34, 184, y + 34), fill=VIRAL_TEAL, width=6)
    d.text((64, y + 60), spec["dek"], font=font(600, 30), fill=(222, 230, 232))
    d.text((W - 230, H - 86), "SWIPE", font=font(800, 24), fill=WHITE)
    d.line((W - 140, H - 72, W - 70, H - 72), fill=WHITE, width=4)
    d.polygon([(W - 62, H - 72), (W - 78, H - 82), (W - 78, H - 62)], fill=WHITE)
    c.convert("RGB").save(out1, quality=94)
    # 2: the number, on the second half of the same photo
    c = pano.crop((W, 0, 2 * W, H)); shade(c, a0=110, a1=245, start=0.0)
    d = ImageDraw.Draw(c, "RGBA"); header(c, d, 2, n, spec["topic"], True)
    num = spec["number"]
    nf = serif(700, 300)
    while nf.getlength(num["value"]) > W - 120:
        nf = serif(700, nf.size - 10)
    bf = font(700, 46)
    bl = even(num["text"], bf, W - 130, 4)
    nb = nf.getbbox(num["value"])
    block = (nb[3] - nb[1]) + 60 + len(bl) * 62
    y0 = (H - block) // 2
    d.text((52, y0 - nb[1]), num["value"], font=nf, fill=VIRAL_TEAL)
    y = y0 + (nb[3] - nb[1]) + 60
    d.line((62, y - 30, 182, y - 30), fill=WHITE, width=5)
    y += 8
    for l in bl:
        d.text((60, y), l, font=bf, fill=WHITE); y += 62
    footer(d, f"Source: {num['source']}", True)
    c.convert("RGB").save(out2, quality=94)


def timeline(spec, out, i, n):
    c = Image.new("RGBA", (W, H), (*CREAM, 255)); d = ImageDraw.Draw(c, "RGBA")
    header(c, d, i, n, spec["topic"], False)
    spaced(d, (64, 170), "HOW IT UNFOLDED", font(800, 24), TEAL, 6)
    d.text((60, 210), spec["timeline_title"], font=serif(700, 66), fill=INK)
    ev = spec["timeline"]
    top, bottom = 360, H - 150
    step = (bottom - top) / len(ev)
    x = 250
    d.line((x, top + 14, x, top + step * (len(ev) - 1) + 14), fill=LINE, width=4)
    for k, e in enumerate(ev):
        y = top + k * step
        d.ellipse((x - 13, y + 2, x + 13, y + 28), fill=TEAL if k == len(ev) - 1 else INK)
        df = font(800, 26)
        d.text((60, y + 1), e["date"].upper(), font=df, fill=TEAL)
        tf = font(600, 32)
        yy = y - 4
        for l in even(e["text"], tf, W - x - 100, 3):
            d.text((x + 44, yy), l, font=tf, fill=INK); yy += 42
    c.convert("RGB").save(out, quality=94)


def photo_story(p, out, i, n, topic):
    c = Image.new("RGBA", (W, H), (*CREAM, 255))
    ph = 700
    c.paste(cover_crop(Image.open(p["photo"]).convert("RGB"), W, ph, 0.45), (0, 0))
    band = Image.new("L", (1, 240), 0)
    for y in range(240): band.putpixel((0, y), int(150 * (1 - y / 240) ** 1.5))
    b = Image.new("RGBA", (W, 240), (0, 0, 0, 0)); b.putalpha(band.resize((W, 240))); c.alpha_composite(b)
    d = ImageDraw.Draw(c, "RGBA"); header(c, d, i, n, topic, True)
    spaced(d, (64, ph + 50), p["kicker"].upper(), font(800, 24), TEAL, 6)
    f, ls = fit(p["title"], W - 130, range(68, 48, -4), 3, lambda s: serif(700, s))
    y = ph + 96
    for l in ls:
        d.text((60, y), l, font=f, fill=INK); y += int(f.size * 1.1)
    y += 20
    bf = font(600, 33)
    for l in even(p["body"], bf, W - 130, 5):
        d.text((62, y), l, font=bf, fill=(60, 66, 70)); y += 47
    footer(d, f"Source: {p['source']}", False)
    c.convert("RGB").save(out, quality=94)


def two_numbers(spec, out, i, n):
    c = Image.new("RGBA", (W, H), (*NAVY, 255))
    tex = Image.new("RGBA", (W, H), (0, 0, 0, 0)); td = ImageDraw.Draw(tex)
    for x in range(-H, W, 46):
        td.line((x, H, x + H, 0), fill=(255, 255, 255, 8), width=2)
    c.alpha_composite(tex)
    d = ImageDraw.Draw(c, "RGBA"); header(c, d, i, n, spec["topic"], True)
    spaced(d, (64, 170), "BY THE NUMBERS", font(800, 24), VIRAL_TEAL, 6)
    nf, bf = serif(700, 220), font(600, 38)
    parts = []
    for num in spec["numbers"]:
        nb = nf.getbbox(num["value"]); parts.append((num, nb, even(num["text"], bf, W - 130, 3)))
    block = sum((nb[3] - nb[1]) + 40 + len(bl) * 52 for _, nb, bl in parts) + 100
    y = 230 + max(0, (H - 140 - 230 - block) // 2)
    for k, (num, nb, bl) in enumerate(parts):
        d.text((52, y - nb[1]), num["value"], font=nf, fill=VIRAL_TEAL if k == 0 else WHITE)
        y += (nb[3] - nb[1]) + 40
        for l in bl:
            d.text((62, y), l, font=bf, fill=(222, 230, 232)); y += 52
        if k == 0:
            y += 40; d.line((62, y, W - 62, y), fill=(255, 255, 255, 60), width=2); y += 60
    footer(d, "Source: " + "; ".join(x["source"] for x in spec["numbers"]), True)
    c.convert("RGB").save(out, quality=94)


def whats_next(spec, out, i, n):
    c = Image.new("RGBA", (W, H), (*CREAM, 255)); d = ImageDraw.Draw(c, "RGBA")
    header(c, d, i, n, spec["topic"], False)
    f, ls = fit(spec["next_title"], W - 130, range(86, 56, -4), 4, lambda s: serif(700, s))
    bl0 = even(spec["next_body"], font(600, 36), W - 130, 6)
    block = 50 + len(ls) * int(f.size * 1.08) + 80 + len(bl0) * 52
    y = 140 + (H - 140 - 140 - block) // 2
    spaced(d, (64, y), "WHAT TO WATCH", font(800, 24), TEAL, 6)
    y += 50
    for l in ls:
        d.text((60, y), l, font=f, fill=INK); y += int(f.size * 1.08)
    y += 30
    d.line((64, y, 184, y), fill=TEAL, width=6); y += 50
    bf = font(600, 36)
    for l in even(spec["next_body"], bf, W - 130, 6):
        d.text((62, y), l, font=bf, fill=(60, 66, 70)); y += 52
    footer(d, f"Source: {spec['next_source']}", False)
    c.convert("RGB").save(out, quality=94)


def outro(out, i, n, topic):
    c = Image.new("RGBA", (W, H), (*NAVY, 255)); d = ImageDraw.Draw(c, "RGBA")
    header(c, d, i, n, topic, True)
    logo(c, W // 2 - 170, 400, 150)
    f = serif(700, 70)
    for k, t in enumerate(("Understand the news.", "Every day.")):
        d.text(((W - f.getlength(t)) / 2, 640 + k * 84), t, font=f, fill=WHITE if k == 0 else VIRAL_TEAL)
    pf = font(800, 32); t = "FOLLOW @VOKORIGINALS"
    w = pf.getlength(t) + 70
    d.rectangle(((W - w) / 2, 880, (W + w) / 2, 948), outline=VIRAL_TEAL, width=3)
    d.text(((W - pf.getlength(t)) / 2, 895), t, font=pf, fill=WHITE)
    sf = font(600, 28); t = "Save this explainer  ·  Share it with a friend"
    d.text(((W - sf.getlength(t)) / 2, 1010), t, font=sf, fill=(190, 205, 210))
    c.convert("RGB").save(out, quality=94)


def render_explained(spec: dict, folder) -> list[str]:
    folder = Path(folder); folder.mkdir(parents=True, exist_ok=True)
    n = 7
    f = [str(folder / f"slide{k}.jpg") for k in range(1, n + 1)]
    panorama(spec["pano_photo"], f[0], f[1], spec, n)
    timeline(spec, f[2], 3, n)
    photo_story(spec["story"], f[3], 4, n, spec["topic"])
    two_numbers(spec, f[4], 5, n)
    whats_next(spec, f[5], 6, n)
    outro(f[6], 7, n, spec["topic"])
    return f
