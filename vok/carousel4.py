"""VOK EXPLAINED, design D: magazine-poster style.

Techniques: duotone photos (VOK navy -> paper), film grain, giant word BEHIND the cut-out
person (depth), oversized numbers that bleed off the edge, a diagonal two-sides split,
serif headlines, one accent colour per slide.
"""
from __future__ import annotations

import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

from vok.render import LOGO, W, H, _balanced_lines, font

ROOT = Path(__file__).resolve().parent.parent
NAVY = (6, 24, 33)
PAPER = (240, 234, 220)
TEAL = (94, 214, 196)
TEAL_DK = (12, 128, 116)
RED = (222, 52, 52)
INK = (16, 22, 26)


def serif(w, s):
    return ImageFont.truetype(str(ROOT / "assets" / f"source-serif-4-latin-{w}-normal.woff"), s)


def even(text, f, max_w, max_lines=7):
    ws = text.split()
    for n in range(1, max_lines + 1):
        r = _balanced_lines(ws, f, max_w, n)
        if r:
            return r[0]
    return [text]


def grain(c: Image.Image, amount=18):
    random.seed(7)
    n = Image.effect_noise((W, H), 40).convert("L")
    n = ImageOps.autocontrast(n)
    g = Image.merge("RGBA", (n, n, n, Image.new("L", (W, H), amount)))
    return Image.alpha_composite(c, g)


def duotone(im: Image.Image, dark=NAVY, light=PAPER, contrast=1.25) -> Image.Image:
    g = ImageOps.autocontrast(im.convert("L"), cutoff=1)
    g = g.point(lambda v: max(0, min(255, int((v - 128) * contrast + 128))))
    return ImageOps.colorize(g, dark, light).convert("RGBA")


def cover_crop(im, w, h, fx=0.5, fy=0.45):
    s = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * s + .5), int(im.height * s + .5)), Image.LANCZOS)
    x = int(max(0, min(im.width - w, im.width * fx - w / 2)))
    y = int(max(0, min(im.height - h, im.height * fy - h / 2)))
    return im.crop((x, y, x + w, y + h))


def logo(c, x, y, h=46, color=None):
    lg = Image.open(LOGO).convert("RGBA"); lg.thumbnail((400, h), Image.LANCZOS)
    if color:
        a = lg.split()[3]; lg = Image.new("RGBA", lg.size, (*color, 255)); lg.putalpha(a)
    c.alpha_composite(lg, (x, y))


def chrome(c, i, n, dark=True, label="VOK EXPLAINED"):
    d = ImageDraw.Draw(c, "RGBA")
    fg = PAPER if dark else INK
    logo(c, 60, 56, 44, None if dark else INK)
    f = font(700, 21)
    t = f"{i}/{n}"
    d.text((W - 60 - f.getlength(t), 66), t, font=f, fill=fg)
    x = W - 60 - f.getlength(t) - 30 - f.getlength(label)
    d.text((x, 66), label, font=f, fill=fg)
    d.line((x - 20, 79, x - 70, 79), fill=fg, width=2)
    return d


def src(d, text, dark=True):
    d.text((60, H - 80), text.upper(), font=font(700, 19), fill=(PAPER if dark else (110, 106, 98)))


# ------------------------------------------------------------------ slides

def s_cover(spec, out, n):
    photo = Image.open(spec["cover_photo"]).convert("RGB")
    cut = Image.open(spec["cover_cutout"]).convert("RGBA")
    bg = duotone(cover_crop(photo, W, H, 0.6, 0.4))
    # dark veil so the giant word reads
    bg.alpha_composite(Image.new("RGBA", (W, H), (*NAVY, 120)))
    d = ImageDraw.Draw(bg, "RGBA")
    word = spec["big_word"]
    f = font(800, 400)
    while f.getlength(word) > W - 80:
        f = font(800, f.size - 10)
    bb = f.getbbox(word)
    d.text(((W - (bb[2] - bb[0])) / 2 - bb[0], 205 - bb[1]), word, font=f, fill=TEAL)
    # the person in front of the word
    p = duotone(cover_crop(photo, W, H, 0.6, 0.4), contrast=1.15)
    m = cover_crop(cut.split()[3], W, H, 0.6, 0.4)
    m = m.point(lambda v: 255 if v > 128 else 0).filter(ImageFilter.GaussianBlur(1.2))
    bg.paste(p, (0, 0), m)
    # bottom fade + title
    fade = Image.new("L", (1, H), 0)
    for y in range(H):
        fade.putpixel((0, y), int(250 * max(0, (y / H - 0.55) / 0.45) ** 1.2))
    sh = Image.new("RGBA", (W, H), (*NAVY, 0)); sh.putalpha(fade.resize((W, H))); bg.alpha_composite(sh)
    d = chrome(bg, 1, n)
    tf = serif(700, 76)
    ls = even(spec["title"], tf, W - 140, 3)
    y = H - 140 - len(ls) * 84
    for l in ls:
        d.text((60, y), l, font=tf, fill=PAPER); y += 84
    d.text((62, H - 112), "SWIPE TO UNDERSTAND  →".replace("→", ""), font=font(800, 22), fill=TEAL)
    ax = 62 + font(800, 22).getlength("SWIPE TO UNDERSTAND  ")
    d.line((ax, H - 100, ax + 44, H - 100), fill=TEAL, width=4)
    d.polygon([(ax + 52, H - 100), (ax + 38, H - 110), (ax + 38, H - 90)], fill=TEAL)
    grain(bg).convert("RGB").save(out, quality=94)


def veil(c, a0, a1, start=0.0, color=NAVY):
    col = Image.new("L", (1, H), 0)
    for y in range(H):
        t = max(0.0, (y / H - start) / (1 - start)) if y / H >= start else 0.0
        col.putpixel((0, y), int(a0 + (a1 - a0) * t ** 1.2))
    g = Image.new("RGBA", (W, H), (*color, 0)); g.putalpha(col.resize((W, H))); c.alpha_composite(g)


def tile(path, w, h, dark=NAVY, light=PAPER, r=0):
    im = duotone(cover_crop(Image.open(path).convert("RGB"), w, h), dark, light)
    if r:
        m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w, h), r, fill=255)
        im.putalpha(m)
    return im


def s_number(spec, out, i, n):
    c = tile(spec["photo"], W, H)
    veil(c, 150, 245, 0.0)
    d = chrome(c, i, n)
    v = spec["value"]
    f = serif(700, 720)
    bb = f.getbbox(v)
    d.text((30 - bb[0], 150 - bb[1]), v, font=f, fill=TEAL)      # bleeds off the edge on purpose
    y = 150 + (bb[3] - bb[1]) + 70
    d.rectangle((60, y, 200, y + 10), fill=PAPER); y += 52
    d.text((60, y), spec["unit"].upper(), font=font(800, 34), fill=PAPER); y += 70
    bf = serif(400, 60)
    for l in even(spec["text"], bf, W - 140, 4):
        d.text((60, y), l, font=bf, fill=PAPER); y += 74
    src(d, "Source: " + spec["source"] + "   |   Photo: " + spec["credit"])
    grain(c, 14).convert("RGB").save(out, quality=94)


def s_split(spec, out, i, n):
    """Two sides on a diagonal, each with its own photo."""
    a, b = spec["sides"]
    c = tile(b["photo"], W, H, dark=(150, 140, 120), light=PAPER)          # light print for the lower side
    c.alpha_composite(Image.new("RGBA", (W, H), (*PAPER, 150)))
    top = tile(a["photo"], W, H)
    top.alpha_composite(Image.new("RGBA", (W, H), (*NAVY, 150)))
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon([(0, 0), (W, 0), (W, 560), (0, 760)], fill=255)
    c.paste(top, (0, 0), m)
    d = chrome(c, i, n)
    d.text((60, 170), a["who"].upper(), font=font(800, 28), fill=TEAL)
    y = 220
    for l in even(a["said"], serif(700, 70), W - 140, 5):
        d.text((60, y), l, font=serif(700, 70), fill=PAPER); y += 82
    vs = font(800, 44); t = "VS"
    d.ellipse((W / 2 - 60, 600, W / 2 + 60, 720), fill=RED)
    d.text((W / 2 - vs.getlength(t) / 2, 632), t, font=vs, fill=PAPER)
    d.text((60, 860), b["who"].upper(), font=font(800, 28), fill=TEAL_DK)
    y = 910
    for l in even(b["said"], serif(700, 70), W - 140, 5):
        d.text((60, y), l, font=serif(700, 70), fill=INK); y += 82
    src(d, "Source: " + spec["source"], dark=False)
    grain(c, 12).convert("RGB").save(out, quality=94)


def s_ripples(spec, out, i, n):
    c = Image.new("RGBA", (W, H), (*NAVY, 255))
    d = chrome(c, i, n)
    d.text((60, 150), spec["kicker"].upper(), font=font(800, 26), fill=TEAL)
    d.text((60, 190), spec["title"], font=serif(700, 70), fill=PAPER)
    y, rh = 320, 300
    for k, it in enumerate(spec["items"]):
        t = tile(it["photo"], 400, rh - 40, r=18)
        c.alpha_composite(t, (60, y))
        g = Image.new("RGBA", (400, rh - 40), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
        for yy in range(rh - 40):
            gd.line((0, yy, 400, yy), fill=(*NAVY, int(200 * max(0, (yy / (rh - 40) - 0.35) / 0.65))))
        m = Image.new("L", (400, rh - 40), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, 400, rh - 40), 18, fill=255)
        g.putalpha(ImageChops.multiply(g.split()[3], m)); c.alpha_composite(g, (60, y))
        d = ImageDraw.Draw(c, "RGBA")
        nf = serif(700, 96)
        nb = nf.getbbox(it["value"])
        d.text((84, y + rh - 40 - 20 - nb[3]), it["value"], font=nf, fill=TEAL)
        tf = font(600, 34)
        ls = even(it["text"], tf, W - 560, 4)
        yy = y + (rh - 40 - len(ls) * 46) // 2
        for l in ls:
            d.text((500, yy), l, font=tf, fill=PAPER); yy += 46
        y += rh
    src(d, "Sources: " + spec["source"])
    grain(c, 14).convert("RGB").save(out, quality=94)


def s_statement(spec, out, i, n):
    """A strong line over a red-toned photo."""
    c = tile(spec["photo"], W, H, dark=(52, 6, 8), light=(250, 120, 110))
    c.alpha_composite(Image.new("RGBA", (W, H), (*RED, 120)))
    veil(c, 40, 200, 0.2, color=(60, 6, 8))
    d = chrome(c, i, n)
    f = serif(700, 120)
    ls = even(spec["line"], f, W - 120, 6)
    while len(ls) * f.size * 1.08 > 700:
        f = serif(700, f.size - 6); ls = even(spec["line"], f, W - 120, 6)
    y = H - 230 - len(ls) * int(f.size * 1.08) - 120
    d.text((60, y), spec["kicker"].upper(), font=font(800, 28), fill=PAPER)
    d.rectangle((60, y + 50, 180, y + 58), fill=PAPER)
    y += 120
    for l in ls:
        d.text((58, y), l, font=f, fill=PAPER); y += int(f.size * 1.08)
    d.text((60, y + 40), spec["who"].upper(), font=font(800, 26), fill=PAPER)
    src(d, "Source: " + spec["source"])
    grain(c, 16).convert("RGB").save(out, quality=94)


def s_next(spec, out, i, n):
    c = Image.new("RGBA", (W, H), (*PAPER, 255))
    d = chrome(c, i, n, dark=False)
    d.text((60, 170), "WHAT HAPPENS NEXT", font=font(800, 26), fill=TEAL_DK)
    y, rh, ps = 235, 330, 250
    tw = W - 60 - ps - 50 - 60
    for k, it in enumerate(spec["items"], 1):
        t = tile(it["photo"], ps, ps, r=ps // 2)              # round photo
        c.alpha_composite(t, (W - 60 - ps, y + 20))
        d = ImageDraw.Draw(c, "RGBA")
        d.text((60, y), f"0{k}", font=serif(700, 50), fill=TEAL_DK)
        yy = y + 70
        tf = serif(700, 52)
        for l in even(it["title"], tf, tw, 2):
            d.text((60, yy), l, font=tf, fill=INK); yy += 60
        yy += 6
        bf = font(600, 29)
        for l in even(it["text"], bf, tw, 3):
            d.text((62, yy), l, font=bf, fill=(70, 70, 66)); yy += 38
        y = max(y + rh, yy + 40)
        if k < len(spec["items"]):
            d.line((60, y - 22, W - 60, y - 22), fill=(205, 196, 178), width=2)
    src(d, "Sources: " + spec["source"], dark=False)
    grain(c, 12).convert("RGB").save(out, quality=94)


def s_outro(out, i, n, photos=()):
    c = Image.new("RGBA", (W, H), (*NAVY, 255))
    ph = [p for p in photos if p][:6]
    if ph:                                       # soft collage of the photos used in this carousel
        cw, chh = W // 2, H // 3
        for k, p in enumerate(ph):
            c.alpha_composite(tile(p, cw, chh), ((k % 2) * cw, (k // 2) * chh))
        c.alpha_composite(Image.new("RGBA", (W, H), (*NAVY, 215)))
    d = chrome(c, i, n, label="")
    logo(c, W // 2 - 190, 420, 170)
    f = serif(700, 72)
    for k, t in enumerate(("Where vision", "gets to speak.")):      # VOK tagline (Saad)
        d.text(((W - f.getlength(t)) / 2, 650 + k * 86), t, font=f, fill=PAPER if k == 0 else TEAL)
    bf = font(800, 30); t = "FOLLOW @VOKORIGINALS"
    d.text(((W - bf.getlength(t)) / 2, 900), t, font=bf, fill=PAPER)
    d.line((W / 2 - 60, 960, W / 2 + 60, 960), fill=TEAL, width=4)
    grain(c, 14).convert("RGB").save(out, quality=94)
