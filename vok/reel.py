"""VOK news reel maker (free: Pillow + ffmpeg).

Turns a finished post folder (photo.jpg + post.json) into a 1080x1920 vertical reel:
  1. 0-4.5 s   photo with a slow zoom, tag + headline slide in
  2. 4.5-12 s  2-3 key facts from the caption, one at a time, big and readable
  3. 12-14.5 s VOK end card: "Follow @vokoriginals"
Music: if assets/music/*.mp3 exists, one track is picked (quiet, faded); otherwise silent track.

Usage:  python -m vok.reel posts/<id>  [out.mp4]
"""
from __future__ import annotations

import json, random, re, subprocess, sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from vok.render import _balanced_lines, LOGO, NAVY, RED, VIRAL_TEAL, WHITE, _subject, font

ROOT = Path(__file__).resolve().parent.parent
W, H, FPS = 1080, 1920, 30
T_HEAD, T_FACTS, T_END = 4.5, 7.5, 2.5


def _ease(t: float) -> float:
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)


def _cover(img: Image.Image, focus, zoom: float) -> Image.Image:
    """Crop to 9:16 around the subject, zoomed by `zoom` (>=1)."""
    sw, sh = img.size
    scale = max(W / sw, H / sh) * zoom
    nw, nh = int(sw * scale), int(sh * scale)
    fx, fy = focus
    x = int(min(max(fx * nw - W / 2, 0), nw - W))
    y = int(min(max(fy * nh - H * 0.38, 0), nh - H))
    # crop in source space first (fast), then resize
    box = (x / scale, y / scale, (x + W) / scale, (y + H) / scale)
    return img.crop(box).resize((W, H), Image.BILINEAR)


def _wrap(text, f, max_w):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if f.getlength(t) <= max_w: cur = t
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines


def _fit(text, max_w, sizes, max_lines, weight=800):
    """Biggest size whose lines are balanced (even widths, no lonely last word)."""
    words = text.split()
    best = None
    for s in sizes:
        f = font(weight, s)
        for n in range(1, max_lines + 1):
            r = _balanced_lines(words, f, max_w, n)
            if r:
                lines, sc = r
                if len(lines) == 1 or sc < 0.35:
                    return f, lines
                if best is None or sc < best[2]:
                    best = (f, lines, sc)
                break
    if best: return best[0], best[1]
    f = font(weight, sizes[-1]); return f, _wrap(text, f, max_w)


def _grad(alpha_top: int, alpha_bottom: int, start: float) -> Image.Image:
    col = Image.new("L", (1, H), 0)
    for y in range(H):
        t = max(0.0, (y / H - start) / (1 - start))
        col.putpixel((0, y), int(alpha_top + (alpha_bottom - alpha_top) * _ease(t)) if y / H >= start else alpha_top)
    g = Image.new("RGBA", (W, H), (*NAVY, 0)); g.putalpha(col.resize((W, H))); return g


def facts_from(caption: str, headline: str, n: int = 3) -> list[str]:
    txt = re.sub(r"[^\w\s.,'%$&:!?\-()/]", "", caption)          # drop emoji/flags
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", txt) if s.strip()]
    out = []
    for s in sents:
        if s.endswith("?") or len(s.split()) < 6: continue           # skip questions / scraps
        if s.lower().startswith(("follow", "note:", "source")): continue
        s = re.sub(r"^According to [^,]+,\s*", "", s)
        s = re.sub(r",?\s*according to [^.]+\.$", ".", s)
        s = s[0].upper() + s[1:]
        if s.lower()[:40] == headline.lower()[:40]: continue
        if len(s.split()) > 28: s = " ".join(s.split()[:26]).rstrip(",") + "..."
        out.append(s)
        if len(out) == n: break
    return out


def make_reel(folder: str | Path, out: str | Path | None = None, photos: list | None = None) -> Path:
    """photos: extra scene photos (paths); the post's own photo always opens the reel."""
    folder = Path(folder)
    m = json.loads((folder / "post.json").read_text())
    out = Path(out or folder / "reel.mp4")
    label = (m.get("label") or "NEWS").upper()
    headline = m["headline"]
    facts = facts_from(m.get("caption", ""), headline)
    paths = [folder / "photo.jpg"] if (folder / "photo.jpg").exists() else []
    paths += [Path(x) for x in (photos or []) if Path(x).exists()]
    if not paths:
        raise ValueError("no photo for the reel")
    pics = [Image.open(x).convert("RGB") for x in paths]
    focs = [_subject(x) for x in pics]
    photo, focus = pics[0], focs[0]
    tag_bg = RED if label == "BREAKING" else (VIRAL_TEAL if label == "VIRAL" else WHITE)
    tag_fg = WHITE if label == "BREAKING" else NAVY
    tag_txt = "•  B R E A K I N G" if label == "BREAKING" else " ".join(label)

    logo = Image.open(LOGO).convert("RGBA") if LOGO.exists() else None
    if logo: logo.thumbnail((190, 84), Image.LANCZOS)
    grad_head = _grad(0, 250, 0.30)
    dark = Image.new("RGBA", (W, H), (*NAVY, 205))
    hf, hl = _fit(headline.upper(), W - 120, list(range(86, 50, -4)), 5)
    tf = font(700, 34)
    ff = font(700, 30)

    total = T_HEAD + T_FACTS + T_END
    n = int(total * FPS)
    blurred = photo.filter(ImageFilter.GaussianBlur(18))
    proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset",
                             "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(out) + ".v.mp4"],
                            stdin=subprocess.PIPE)
    per_fact = T_FACTS / max(len(facts), 1)
    fact_fits = [_fit(x, W - 160, list(range(64, 40, -4)), 7, 700) for x in facts]
    for i in range(n):
        t = i / FPS
        if t < T_HEAD:
            zoom = 1.0 + 0.06 * (t / T_HEAD)
            frame = _cover(photo, focus, zoom).convert("RGBA")
        elif t < T_HEAD + T_FACTS:
            j0 = min(int((t - T_HEAD) / per_fact), max(len(facts) - 1, 0))
            k = (j0 + 1) % len(pics) if len(pics) > 1 else 0
            lt0 = (t - T_HEAD) - j0 * per_fact
            zoom = 1.04 + 0.06 * (lt0 / per_fact) if len(pics) > 1 else 1.06 + 0.05 * ((t - T_HEAD) / T_FACTS)
            frame = _cover(pics[k], focs[k], zoom).convert("RGBA")
        else:
            frame = _cover(blurred, focus, 1.12).convert("RGBA")
        d = ImageDraw.Draw(frame)
        if t < T_HEAD:
            frame.alpha_composite(grad_head)
            d = ImageDraw.Draw(frame)
            a = _ease((t - 0.2) / 0.6)
            lh = int(hf.size * 1.12)
            y0 = H - 330 - lh * len(hl) + int((1 - a) * 60)
            tw = tf.getlength(tag_txt)
            d.rounded_rectangle((60, y0 - 96, 60 + tw + 44, y0 - 30), 10, fill=tag_bg)
            d.text((82, y0 - 89), tag_txt, font=tf, fill=tag_fg)
            for k, line in enumerate(hl):
                la = _ease((t - 0.35 - 0.12 * k) / 0.5)
                if la <= 0: continue
                c = tuple(int(v * la + n_ * (1 - la)) for v, n_ in zip(WHITE, NAVY))
                d.text((63, y0 + k * lh + 3), line, font=hf, fill=(0, 0, 0))
                d.text((60, y0 + k * lh), line, font=hf, fill=c)
        elif t < T_HEAD + T_FACTS:
            frame.alpha_composite(dark)
            d = ImageDraw.Draw(frame)
            j = min(int((t - T_HEAD) / per_fact), len(facts) - 1)
            lt = (t - T_HEAD) - j * per_fact
            a = _ease(lt / 0.4) * (1 - _ease((lt - per_fact + 0.3) / 0.3))
            if facts:
                f, ls = fact_fits[j]
                lh = int(f.size * 1.25)
                y0 = (H - lh * len(ls)) // 2 + int((1 - a) * 40)
                col = tuple(int(255 * a + NAVY[q] * (1 - a)) for q in range(3))
                d.rectangle((80, y0 - 50, 80 + 90, y0 - 42), fill=VIRAL_TEAL)
                for k, line in enumerate(ls):
                    d.text((80, y0 + k * lh), line, font=f, fill=col)
                # progress dots
                for q in range(len(facts)):
                    cx = W // 2 + (q - (len(facts) - 1) / 2) * 34
                    d.ellipse((cx - 7, H - 260, cx + 7, H - 246), fill=VIRAL_TEAL if q == j else (255, 255, 255, 90))
        else:
            frame.alpha_composite(Image.new("RGBA", (W, H), (*NAVY, 215)))
            d = ImageDraw.Draw(frame)
            a = _ease((t - T_HEAD - T_FACTS) / 0.5)
            if logo:
                big = logo.resize((logo.width * 2, logo.height * 2), Image.LANCZOS)
                frame.alpha_composite(big, ((W - big.width) // 2, 720))
            f1 = font(800, 58); s1 = "FOLLOW FOR MORE"
            f2 = font(700, 44); s2 = "@vokoriginals"
            col = tuple(int(255 * a + NAVY[q] * (1 - a)) for q in range(3))
            d.text(((W - f1.getlength(s1)) / 2, 960), s1, font=f1, fill=col)
            d.text(((W - f2.getlength(s2)) / 2, 1045), s2, font=f2, fill=VIRAL_TEAL)
        if logo and t < T_HEAD + T_FACTS:
            frame.alpha_composite(logo, (60, 90))
        proc.stdin.write(frame.convert("RGB").tobytes())
    proc.stdin.close(); proc.wait()

    music = sorted((ROOT / "assets" / "music").glob("*.mp3")) if (ROOT / "assets" / "music").exists() else []
    v = str(out) + ".v.mp4"
    if music:
        names = {p.stem: p for p in music}
        mideast = re.search(r"\b(iran|israel|gaza|saudi|uae|dubai|qatar|yemen|houthi|syria|lebanon|hezbollah|iraq|"
                            r"jordan|egypt|oman|kuwait|bahrain|palestin|gulf|riyadh|tehran|beirut)", headline.lower())
        want = ("vok_light" if label in ("VIRAL", "QUOTE") else "vok_mideast" if mideast
                else "vok_breaking" if label == "BREAKING" else "vok_world")
        track = names.get(want) or random.choice(music)
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", v, "-i", str(track), "-filter_complex",
               f"[1:a]volume=0.9,afade=t=out:st={total-1.5}:d=1.5[a]", "-map", "0:v", "-map", "[a]",
               "-shortest", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", str(out)]
    else:
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", v, "-f", "lavfi", "-i",
               "anullsrc=r=44100:cl=stereo", "-shortest", "-c:v", "copy", "-c:a", "aac", str(out)]
    subprocess.run(cmd, check=True)
    Path(v).unlink(missing_ok=True)
    return out


if __name__ == "__main__":
    print(make_reel(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
