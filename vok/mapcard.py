"""VOK map card: when no verified photo of the story exists, show WHERE it happened.

An accurate map of the story's country (highlighted in VOK teal, neighbours in slate,
city pin when known) is always truthful, unlike a random photo from the same country.
Saad, 15 Dec: no wrong pictures, fully automatic."""
import json
import math
import re
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from vok import render as R

GEO = Path(__file__).resolve().parent.parent / "assets" / "geo" / "countries.json"

ALIASES = {
    "us": "United States of America", "usa": "United States of America", "u.s.": "United States of America",
    "united states": "United States of America", "america": "United States of America",
    "american": "United States of America", "uk": "United Kingdom", "britain": "United Kingdom",
    "british": "United Kingdom", "england": "United Kingdom", "iranian": "Iran", "israeli": "Israel",
    "gaza": "Palestine", "west bank": "Palestine", "palestinian": "Palestine", "saudi": "Saudi Arabia",
    "uae": "United Arab Emirates", "emirati": "United Arab Emirates", "dubai": "United Arab Emirates",
    "abu dhabi": "United Arab Emirates", "kuwaiti": "Kuwait", "qatari": "Qatar", "omani": "Oman",
    "yemeni": "Yemen", "houthi": "Yemen", "houthis": "Yemen", "syrian": "Syria", "iraqi": "Iraq",
    "lebanese": "Lebanon", "hezbollah": "Lebanon", "turkish": "Turkey", "türkiye": "Turkey",
    "turkiye": "Turkey", "egyptian": "Egypt", "jordanian": "Jordan", "russian": "Russia",
    "ukrainian": "Ukraine", "chinese": "China", "indian": "India", "pakistani": "Pakistan",
    "afghan": "Afghanistan", "german": "Germany", "french": "France", "japanese": "Japan",
    "korean": "South Korea", "north korean": "North Korea", "nigerian": "Nigeria", "sudanese": "Sudan",
    "libyan": "Libya", "serbian": "Serbia", "belgian": "Belgium", "polish": "Poland",
    "bahraini": "Bahrain", "moroccan": "Morocco", "algerian": "Algeria", "somali": "Somalia",
    "ethiopian": "Ethiopia", "kenyan": "Kenya", "bangladeshi": "Bangladesh", "venezuelan": "Venezuela",
    "mexican": "Mexico", "canadian": "Canada", "brazilian": "Brazil", "italian": "Italy",
    "spanish": "Spain", "greek": "Greece", "armenian": "Armenia", "azerbaijani": "Azerbaijan",
    "czech": "Czechia", "taiwanese": "Taiwan", "philippine": "Philippines", "filipino": "Philippines",
    "indonesian": "Indonesia", "malaysian": "Malaysia", "thai": "Thailand", "vietnamese": "Vietnam",
    "australian": "Australia", "eritrean": "Eritrea", "tunisian": "Tunisia", "maldivian": "Maldives",
    "jerusalem": "Israel", "tel aviv": "Israel", "tehran": "Iran", "kyiv": "Ukraine", "moscow": "Russia",
    "beijing": "China", "islamabad": "Pakistan", "karachi": "Pakistan", "lahore": "Pakistan",
    "riyadh": "Saudi Arabia", "doha": "Qatar", "beirut": "Lebanon", "damascus": "Syria",
    "baghdad": "Iraq", "cairo": "Egypt", "ankara": "Turkey", "istanbul": "Turkey", "taiz": "Yemen",
    "sanaa": "Yemen", "aden": "Yemen", "strait of hormuz": "Iran", "hormuz": "Iran", "odesa": "Ukraine",
    "kabul": "Afghanistan", "new delhi": "India", "london": "United Kingdom", "paris": "France",
    "berlin": "Germany", "washington": "United States of America", "white house": "United States of America",
    "pentagon": "United States of America", "kremlin": "Russia", "milwaukee": "United States of America",
    "nairobi": "Kenya", "khartoum": "Sudan", "tripoli": "Libya", "muscat": "Oman",
}


@lru_cache(1)
def _countries():
    return json.loads(GEO.read_text())


def find_country(*texts: str) -> dict | None:
    """The first country named in the texts (headline first), by name, demonym or city."""
    by_name = {}
    for c in _countries():
        for n in c["names"]:
            by_name[n.lower()] = c
    by_name.update({k: by_name.get(v.lower()) for k, v in ALIASES.items() if by_name.get(v.lower())})
    keys = sorted(by_name, key=len, reverse=True)
    for t in texts:
        low = " " + re.sub(r"[^a-z.ü' ]", " ", (t or "").lower()) + " "
        best = None
        for k in keys:
            i = low.find(" " + k + " ")
            if i >= 0 and (best is None or i < best[0]):
                best = (i, by_name[k])
        if best:
            return best[1]
    return None


def _proj(lon, lat):
    lat = max(min(lat, 84), -80)
    return lon, math.degrees(math.log(math.tan(math.radians(45 + lat / 2))))


def render_map_card(country: dict, headline: str, out_path: str, label: str = "NEWS",
                    highlight: str = "") -> str:
    S = 2                                             # supersample for smooth edges
    MW, MH = R.W * S, 860 * S                         # map area on top
    rings = country["rings"]
    # zoom to the country's main land mass (largest ring) so far islands don't shrink it
    def area(r):
        return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1]))) / 2
    main = max(rings, key=area)
    pts = [_proj(*p) for r in rings if area(r) > area(main) * 0.05 for p in r]
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    span = max(x1 - x0, (y1 - y0) * MW / MH, 6.0)     # never zoom in closer than ~6 degrees
    span *= 1.9                                       # show the neighbours around it
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    scale = MW / span

    def xy(lon, lat):
        x, y = _proj(lon, lat)
        return (MW / 2 + (x - cx) * scale, MH * 0.52 - (y - cy) * scale)

    canvas = Image.new("RGBA", (R.W * S, R.H * S), (4, 20, 28, 255))
    sea = ImageDraw.Draw(canvas)
    for gx in range(-180, 181, 5):                    # faint graticule: reads as a map
        sea.line([xy(gx, -80), xy(gx, 84)], fill=(18, 52, 62, 255), width=S)
    for gy in range(-80, 85, 5):
        sea.line([xy(-180, gy), xy(180, gy)], fill=(18, 52, 62, 255), width=S)
    land = ImageDraw.Draw(canvas)
    for c in _countries():
        if c is country:
            continue
        for r in c["rings"]:
            poly = [xy(*p) for p in r]
            if max(p[0] for p in poly) < 0 or min(p[0] for p in poly) > MW:
                continue
            land.polygon(poly, fill=(34, 68, 80, 255), outline=(78, 118, 128, 255), width=S)
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r in rings:
        gd.polygon([xy(*p) for p in r], fill=R.VIRAL_TEAL + (255,))
    canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(28 * S)))
    hi = ImageDraw.Draw(canvas)
    for r in rings:
        hi.polygon([xy(*p) for p in r], fill=(52, 178, 165, 255), outline=(190, 255, 244, 255), width=2 * S)
    canvas = canvas.resize((R.W, R.H), Image.LANCZOS)

    # country name over the map, VOK style
    d = ImageDraw.Draw(canvas)
    name = country["name"].upper()
    if name == "UNITED STATES OF AMERICA":
        name = "UNITED STATES"
    nf = R.font(800, 30)
    tw = d.textlength(name, font=nf)
    mx, my = MW / 2 / S, MH * 0.52 / S              # screen centre of the country
    for rr, a in ((34, 70), (22, 130)):              # pulse pin at the centre
        d.ellipse((mx - rr, my - rr, mx + rr, my + rr), outline=(255, 255, 255, a), width=3)
    d.ellipse((mx - 10, my - 10, mx + 10, my + 10), fill=R.RED)
    ly = my + 50
    d.rounded_rectangle((mx - tw / 2 - 16, ly - 4, mx + tw / 2 + 16, ly + 44), 10, fill=(4, 20, 28))
    d.text((mx - tw / 2, ly), name, font=nf, fill=WHITE_T)

    R._gradient(canvas)
    R._logo(canvas)
    d = ImageDraw.Draw(canvas)
    hf, lines = R.fit_headline(headline)
    line_h = round(hf.size * 1.14)
    y = R.HEADLINE_BOTTOM - line_h * len(lines)
    if label.upper() == "BREAKING":
        tf = R.font(700, 34)
        text = "•  B R E A K I N G"
        th = tf.getbbox(text)[3] - tf.getbbox(text)[1] + 20
        R._boxed_label(d, text, tf, R.MARGIN_X, y - th - 18, 16, 10, bg=R.RED, fg=R.WHITE)
    else:
        tf = R.font(800, 30)
        th = tf.getbbox(label)[3] - tf.getbbox(label)[1] + 14
        R._boxed_label(d, label.upper(), tf, R.MARGIN_X, y - th - 16, 10, 7)
    ws = R._hl_words(headline, highlight)
    hl_lines = R._wrap_hl(ws, hf, R.HEADLINE_MAX_W)
    if len(hl_lines) == len(lines):
        R._draw_hl(d, hl_lines, hf, R.MARGIN_X, y, line_h, R.VIRAL_TEAL)
    else:
        for i, ln in enumerate(lines):
            d.text((R.MARGIN_X, y + i * line_h), ln, font=hf, fill=R.WHITE)
    R._boxed_label(d, "READ CAPTION", R.font(800, 22), 0, 1240, 8, 5, center=True)
    canvas.convert("RGB").save(out_path, "JPEG", quality=92)
    return out_path


WHITE_T = (255, 255, 255)
