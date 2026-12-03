"""Carousel + TODAY IN 5, second round of designs (A: full bleed, B: editorial paper)."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from vok.render import (H, LOGO, NAVY, RED, VIRAL_TEAL, W, WHITE, _balanced_lines, font, smart_crop)

ROOT = Path(__file__).resolve().parent.parent
PAPER = (246, 243, 237)
INK = (18, 24, 28)
TEAL_DK = (16, 128, 116)


def serif(w, s):
    return ImageFont.truetype(str(ROOT / "assets" / f"source-serif-4-latin-{w}-normal.woff"), s)


def logo(c, x=50, y=44, dark=False, h=64):
    if not LOGO.exists():
        return
    lg = Image.open(LOGO).convert("RGBA")
    lg.thumbnail((400, h), Image.LANCZOS)
    if dark:                                   # navy version of the white logo for paper backgrounds
        a = lg.split()[3]
        lg = Image.new("RGBA", lg.size, (*INK, 255)); lg.putalpha(a)
    c.alpha_composite(lg, (x, y))


def full(path, blur=0):
    im = smart_crop(Image.open(path).convert("RGB"))
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    return im.convert("RGBA")


def shade(c, start=0.35, top_alpha=0, bottom=248, color=NAVY, top_band=True):
    col = Image.new("L", (1, H), 0)
    for y in range(H):
        t = (y / H - start) / (1 - start)
        a = top_alpha if t <= 0 else int(top_alpha + (bottom - top_alpha) * min(1, t) ** 1.2)
        col.putpixel((0, y), a)
    g = Image.new("RGBA", (W, H), (*color, 0)); g.putalpha(col.resize((W, H))); c.alpha_composite(g)
    if top_band:
        tb = Image.new("L", (1, 220), 0)
        for y in range(220):
            tb.putpixel((0, y), int(120 * (1 - y / 220) ** 1.6))
        b = Image.new("RGBA", (W, 220), (0, 0, 0, 0)); b.putalpha(tb.resize((W, 220))); c.alpha_composite(b)


def lines_even(words, f, max_w, max_lines=6):
    for n in range(1, max_lines + 1):
        r = _balanced_lines(words, f, max_w, n)
        if r:
            return r[0]
    return [" ".join(words)]


def fit(words, max_w, sizes, max_lines, mk):
    for s in sizes:
        f = mk(s)
        for n in range(1, max_lines + 1):
            r = _balanced_lines(words, f, max_w, n)
            if r and (n == 1 or r[1] < 0.4):
                return f, r[0]
    f = mk(sizes[-1]); return f, lines_even(words, f, max_w, max_lines)


def highlighted(d, lines, f, x, y, lh, hl: set, fg=WHITE, box=VIRAL_TEAL, box_fg=NAVY, pad=10):
    """Draw text; words in `hl` get a solid highlighter box behind them."""
    sp = f.getlength(" ")
    for line in lines:
        cx = x
        words = line.split()
        i = 0
        while i < len(words):
            j = i
            if words[i].upper().strip(",.:") in hl:
                while j + 1 < len(words) and words[j + 1].upper().strip(",.:") in hl:
                    j += 1
                chunk = " ".join(words[i:j + 1])
                w = f.getlength(chunk)
                bb = f.getbbox("Hg")
                d.rectangle((cx - pad, y + bb[1] - pad * 0.6, cx + w + pad, y + bb[3] + pad * 0.4), fill=box)
                d.text((cx, y), chunk, font=f, fill=box_fg)
            else:
                chunk = words[i]; w = f.getlength(chunk)
                d.text((cx, y), chunk, font=f, fill=fg)
            cx += w + sp
            i = j + 1
        y += lh
    return y


def progress(d, i, n, color=WHITE, dim=(255, 255, 255, 90), y=128):
    gap, x0, x1 = 10, 50, W - 50
    seg = (x1 - x0 - gap * (n - 1)) / n
    for k in range(n):
        a = x0 + k * (seg + gap)
        d.rounded_rectangle((a, y, a + seg, y + 7), 3, fill=color if k <= i else dim)


# =================================================================== A: FULL BLEED

def a_cover(spec, out, n):
    c = full(spec["cover_photo"]); shade(c, 0.30)
    logo(c); d = ImageDraw.Draw(c, "RGBA"); progress(d, 0, n)
    kf = font(800, 30); k = spec["kicker"].upper()
    kw = kf.getlength(k)
    words = spec["title"].upper().split()
    f, ls = fit(words, W - 120, range(104, 60, -4), 5, lambda s: font(800, s))
    lh = int(f.size * 1.18)
    y = 1240 - lh * len(ls)
    ky = y - 90
    d.rectangle((50, ky, 50 + kw + 36, ky + 50), fill=RED); d.text((68, ky + 5), k, font=kf, fill=WHITE)
    highlighted(d, ls, f, 60, y, lh, {w.upper() for w in spec.get("highlight", "").split()})
    c.convert("RGB").save(out, quality=93)


def a_point(p, i, out, n, fallback_bg):
    c = full(p["photo"]) if p.get("photo") else full(fallback_bg, blur=28)
    shade(c, 0.22 if p.get("photo") else 0.0, 0 if p.get("photo") else 150, 250)
    logo(c); d = ImageDraw.Draw(c, "RGBA"); progress(d, i, n)
    words = p["text"].split()
    f, ls = fit(words, W - 130, range(66, 44, -2), 7, lambda s: font(800, s))
    lh = int(f.size * 1.28)
    y = 1180 - lh * len(ls)
    # number badge
    nf = font(800, 54); t = f"{i}"
    d.ellipse((60, y - 130, 160, y - 30), fill=VIRAL_TEAL)
    d.text((110 - nf.getlength(t) / 2, y - 117), t, font=nf, fill=NAVY)
    highlighted(d, ls, f, 64, y, lh, {w.upper().strip(",.:") for w in p.get("highlight", "").split()})
    d.text((64, 1252), f"SOURCE: {p['source'].upper()}", font=font(700, 22), fill=(200, 215, 220))
    c.convert("RGB").save(out, quality=93)


def a_outro(spec, out, n):
    c = full(spec["cover_photo"], blur=30); shade(c, 0.0, 190, 245)
    logo(c, W // 2 - 150, 380, h=120); d = ImageDraw.Draw(c, "RGBA"); progress(d, n - 1, n)
    f = font(800, 70)
    for k, t in enumerate(("FOLLOW FOR DAILY", "MIDDLE EAST NEWS")):
        d.text(((W - f.getlength(t)) / 2, 600 + k * 86), t, font=f, fill=WHITE if k == 0 else VIRAL_TEAL)
    pf = font(800, 34); t = "@vokoriginals"
    w = pf.getlength(t) + 60
    d.rounded_rectangle(((W - w) / 2, 820, (W + w) / 2, 888), 34, fill=VIRAL_TEAL)
    d.text(((W - pf.getlength(t)) / 2, 832), t, font=pf, fill=NAVY)
    sf = font(600, 30); t = "Save this post  •  Share it with a friend"
    d.text(((W - sf.getlength(t)) / 2, 950), t, font=sf, fill=(215, 228, 232))
    c.convert("RGB").save(out, quality=93)


# =================================================================== B: EDITORIAL PAPER

def b_frame(i, n, dark_logo=True):
    c = Image.new("RGBA", (W, H), (*PAPER, 255))
    d = ImageDraw.Draw(c, "RGBA")
    logo(c, 50, 46, dark=True, h=54)
    f = font(700, 24); t = f"{i} / {n}"
    d.text((W - 50 - f.getlength(t), 60), t, font=f, fill=(120, 120, 120))
    d.line((50, 130, W - 50, 130), fill=INK, width=3)
    return c, d


def rounded_photo(c, path, box, r=26):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    im = smart_crop(Image.open(path).convert("RGB"))
    s = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
    cx = (im.width - w) // 2
    cy = max(0, min(int(im.height * 0.33 - h * 0.4), im.height - h))
    im = im.crop((cx, cy, cx + w, cy + h))
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, w, h), r, fill=255)
    c.paste(im, (x0, y0), m)


def b_cover(spec, out, n):
    c, d = b_frame(1, n)
    rounded_photo(c, spec["cover_photo"], (50, 160, W - 50, 760))
    kf = font(800, 28)
    d.text((54, 800), spec["kicker"].upper(), font=kf, fill=TEAL_DK)
    f, ls = fit(spec["title"].split(), W - 110, range(92, 58, -4), 4, lambda s: serif(700, s))
    lh = int(f.size * 1.1)
    y = 850
    for l in ls:
        d.text((52, y), l, font=f, fill=INK); y += lh
    d.text((54, 1250), "SWIPE TO READ", font=font(800, 26), fill=INK)
    ax = 54 + font(800, 26).getlength("SWIPE TO READ") + 18
    d.line((ax, 1266, ax + 40, 1266), fill=INK, width=5)
    d.polygon([(ax + 46, 1266), (ax + 30, 1254), (ax + 30, 1278)], fill=INK)
    c.convert("RGB").save(out, quality=93)


def b_point(p, i, out, n):
    c, d = b_frame(i + 1, n)
    y = 170
    if p.get("photo"):
        rounded_photo(c, p["photo"], (50, 160, W - 50, 690)); y = 730
    else:                                     # no photo: centre the text block
        bf0 = font(600, 40)
        nb = len(lines_even(p["body"].split(), bf0, W - 110, 7))
        nt = len(lines_even(p["title"].split(), serif(700, 60), W - 110, 3))
        block = 140 + nt * 68 + 22 + nb * 57
        y = 150 + (1230 - 150 - block) // 2
    nf = serif(700, 150 if not p.get("photo") else 110)
    d.text((48, y - 30), f"{i:02d}", font=nf, fill=TEAL_DK)
    y += nf.size - 10
    tf = serif(700, 60)
    for l in lines_even(p["title"].split(), tf, W - 110, 3):
        d.text((52, y), l, font=tf, fill=INK); y += 68
    y += 22
    bf = font(600, 34 if p.get("photo") else 40)
    for l in lines_even(p["body"].split(), bf, W - 110, 7):
        d.text((54, y), l, font=bf, fill=(60, 66, 70)); y += int(bf.size * 1.42)
    d.line((50, 1230, W - 50, 1230), fill=(200, 196, 188), width=2)
    d.text((54, 1254), f"Source: {p['source']}", font=font(600, 24), fill=(110, 110, 110))
    c.convert("RGB").save(out, quality=93)


def b_outro(out, n):
    c, d = b_frame(n, n)
    f = serif(700, 84)
    for k, t in enumerate(("Stay informed.", "Follow VOK.")):
        d.text(((W - f.getlength(t)) / 2, 470 + k * 100), t, font=f, fill=INK if k == 0 else TEAL_DK)
    pf = font(800, 34); t = "@vokoriginals"
    w = pf.getlength(t) + 60
    d.rounded_rectangle(((W - w) / 2, 730, (W + w) / 2, 798), 34, fill=INK)
    d.text(((W - pf.getlength(t)) / 2, 742), t, font=pf, fill=PAPER)
    sf = font(600, 30); t = "Save this post  •  Share it with a friend"
    d.text(((W - sf.getlength(t)) / 2, 860), t, font=sf, fill=(90, 90, 90))
    c.convert("RGB").save(out, quality=93)


# =================================================================== TODAY IN 5

def t_lead(items, date_text, out):
    """A: the top story big on top, the other 4 as a clean numbered list."""
    c = Image.new("RGBA", (W, H), (*NAVY, 255))
    top = 700
    lead = full(items[0]["photo"]).crop((0, 80, W, 80 + top))
    c.paste(lead, (0, 0))
    g = Image.new("L", (1, top), 0)
    for y in range(top):
        g.putpixel((0, y), int(250 * max(0, (y / top - 0.25) / 0.75) ** 1.3))
    sh = Image.new("RGBA", (W, top), (*NAVY, 0)); sh.putalpha(g.resize((W, top))); c.alpha_composite(sh)
    tb = Image.new("RGBA", (W, 200), (0, 0, 0, 0)); tg = Image.new("L", (1, 200), 0)
    for y in range(200): tg.putpixel((0, y), int(130 * (1 - y / 200)))
    tb.putalpha(tg.resize((W, 200))); c.alpha_composite(tb)
    logo(c)
    d = ImageDraw.Draw(c, "RGBA")
    hf = font(800, 40); t1, t2 = "TODAY ", "IN 5"
    x = W - 50 - hf.getlength(t1 + t2)
    d.text((x, 50), t1, font=hf, fill=WHITE); d.text((x + hf.getlength(t1), 50), t2, font=hf, fill=VIRAL_TEAL)
    df = font(600, 22); d.text((W - 50 - df.getlength(date_text.upper()), 100), date_text.upper(), font=df, fill=(210, 222, 226))
    # lead headline
    lab = items[0]["label"].upper()
    lf = font(800, 24); lw = lf.getlength(lab)
    f, ls = fit(items[0]["headline"].upper().split(), W - 120, range(54, 38, -2), 3, lambda s: font(800, s))
    lh = int(f.size * 1.16)
    y = top - 30 - lh * len(ls)
    d.rectangle((60, y - 54, 60 + lw + 28, y - 14), fill=RED if lab == "BREAKING" else VIRAL_TEAL)
    d.text((74, y - 50), lab, font=lf, fill=WHITE if lab == "BREAKING" else NAVY)
    d.text((60 + lw + 44, y - 54), "01", font=font(800, 34), fill=VIRAL_TEAL)
    for l in ls:
        d.text((60, y), l, font=f, fill=WHITE); y += lh
    # the list
    y = top + 20
    row = (H - 110 - y) // 4
    for k, it in enumerate(items[1:5], 2):
        d.line((60, y, W - 60, y), fill=(255, 255, 255, 40), width=2)
        d.text((60, y + 22), f"{k:02d}", font=font(800, 56), fill=VIRAL_TEAL)
        tf = None
        for s in (34, 31, 28):
            tf = font(700, s)
            r = _balanced_lines(it["headline"].split(), tf, W - 240, 2) or _balanced_lines(it["headline"].split(), tf, W - 240, 1)
            if r: break
        ls = r[0] if r else [it["headline"]]
        ty = y + (row - len(ls) * int(tf.size * 1.25)) // 2
        for l in ls:
            d.text((180, ty), l, font=tf, fill=WHITE); ty += int(tf.size * 1.25)
        y += row
    sf = font(800, 28); t = "FOLLOW @VOKORIGINALS"
    d.text(((W - sf.getlength(t)) / 2, H - 70), t, font=sf, fill=VIRAL_TEAL)
    c.convert("RGB").save(out, quality=93)


def t_strips(items, date_text, out):
    """B: five full-width photo strips, each with a big number and the headline."""
    c = Image.new("RGBA", (W, H), (*NAVY, 255))
    d = ImageDraw.Draw(c, "RGBA")
    logo(c, 50, 46, h=58)
    hf = font(800, 64); t1, t2 = "TODAY ", "IN 5"
    d.text((50, 120), t1, font=hf, fill=WHITE); d.text((50 + hf.getlength(t1), 120), t2, font=hf, fill=VIRAL_TEAL)
    df = font(700, 26); d.text((W - 50 - df.getlength(date_text.upper()), 150), date_text.upper(), font=df, fill=(170, 195, 202))
    y0, gap = 230, 12
    sh_ = (H - y0 - 30 - gap * 4) // 5
    for k, it in enumerate(items[:5], 1):
        y = y0 + (k - 1) * (sh_ + gap)
        im = full(it["photo"])
        cy = max(0, min(int(H * 0.36 - sh_ / 2), H - sh_))
        strip = im.crop((0, cy, W - 100, cy + sh_))
        g = Image.new("L", (W - 100, 1), 0)
        for x in range(W - 100):
            g.putpixel((x, 0), int(235 * max(0, 1 - x / ((W - 100) * 0.95)) ** 0.7))
        ov = Image.new("RGBA", (W - 100, sh_), (*NAVY, 0)); ov.putalpha(g.resize((W - 100, sh_)))
        strip.alpha_composite(ov)
        m = Image.new("L", strip.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, *strip.size), 18, fill=255)
        c.paste(strip, (50, y), m)
        d = ImageDraw.Draw(c, "RGBA")
        d.text((78, y + sh_ / 2 - 52), f"{k}", font=font(800, 92), fill=VIRAL_TEAL)
        tf = None
        for s in (32, 29, 27, 25):
            tf = font(800, s)
            r = _balanced_lines(it["headline"].upper().split(), tf, 600, 3)
            if r: break
        ls = r[0] if r else [it["headline"].upper()]
        ty = y + (sh_ - len(ls) * int(tf.size * 1.2)) // 2
        for l in ls:
            d.text((160, ty), l, font=tf, fill=WHITE); ty += int(tf.size * 1.2)
        if it["label"].upper() == "BREAKING":
            d.rounded_rectangle((W - 50 - 150, y + 14, W - 50 - 14, y + 46), 6, fill=RED)
            d.text((W - 50 - 138, y + 17), "BREAKING", font=font(800, 20), fill=WHITE)
    c.convert("RGB").save(out, quality=93)
