"""AI illustration for a story when no real, verified photo exists (Saad, 16 Dec).

Free, no key: Pollinations (FLUX). Rules that keep it honest:
- only a scene (place, ships, buildings, crowds seen from afar); never a real person's face
- the post carries a small "AI IMAGE" tag and the caption carries the AI note
"""
import time
import urllib.parse
import urllib.request

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

STYLE = ("photorealistic news photograph, cinematic natural light, 35mm photojournalism, "
         "high detail, dramatic but realistic, no text, no letters, no logos, no watermark")
SAFE = ("people only seen from behind or far away, no recognizable faces, no real public figures, "
        "no gore, no blood, no dead bodies")


def generate(scene: str, out_path: str, seed: int = 0) -> bool:
    prompt = f"{scene.strip().rstrip('.')}. {STYLE}. {SAFE}"
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt[:900]) +
           f"?width=1080&height=1350&model=flux&nologo=true&enhance=false&seed={seed or int(time.time()) % 99991}")
    for attempt in range(3):
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}),
                                          timeout=150).read()
            if len(data) < 20000:
                raise ValueError("image too small")
            tmp = out_path + ".raw"
            open(tmp, "wb").write(data)
            im = Image.open(tmp).convert("RGB")
            # free tier stamps a mark in the bottom-right corner: crop it away, then upscale
            w, h = im.size
            im = im.crop((0, 0, w, int(h * 0.93)))
            im = im.resize((1080, int(1080 * im.height / im.width)), Image.LANCZOS)
            im = im.filter(ImageFilter.UnsharpMask(radius=1.6, percent=60, threshold=2))
            im = ImageEnhance.Contrast(im).enhance(1.04)
            im.save(out_path, "JPEG", quality=94)
            return True
        except Exception as e:
            print(f"  AI image attempt {attempt + 1} failed: {str(e)[:90]}")
            time.sleep(30 * (attempt + 1))          # free tier allows only a few images a minute
    return False


def tag(render_path: str) -> None:
    """Small 'AI IMAGE' tag at the top right of the finished post."""
    from vok import render as R
    im = Image.open(render_path).convert("RGB")
    d = ImageDraw.Draw(im)
    f = R.font(800, 22)
    text = "AI IMAGE"
    tw = d.textlength(text, font=f)
    x1, y0 = im.width - 40, 48
    d.rounded_rectangle((x1 - tw - 24, y0, x1, y0 + 40), 8, fill=(0, 0, 0))
    d.text((x1 - tw - 12, y0 + 7), text, font=f, fill=(255, 255, 255))
    im.save(render_path, "JPEG", quality=92)
