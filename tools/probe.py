"""Scratch: fetch official pages from the GitHub runner and save their photos for review."""
import os, re, json, urllib.request, urllib.parse
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
OUT = "samples/probe"; os.makedirs(OUT, exist_ok=True)
PAGES = ["https://www.barrick.com/English/operations/reko-diq/default.aspx",
         "https://www.barrick.com/English/news/default.aspx",
         "https://www.pmo.gov.pk/",
         "https://www.pmo.gov.pk/press_release.php",
         "https://pid.gov.pk/site/photo_gallery",
         "https://ispr.gov.pk/press-release-archive"]
log = []
n = 0
for p in PAGES:
    try:
        html = urllib.request.urlopen(urllib.request.Request(p, headers=UA), timeout=30).read().decode("utf8", "ignore")
    except Exception as e:
        log.append(f"{p} FAIL {e}"); continue
    imgs = re.findall(r'<img[^>]+?(?:src|data-src)="([^"]+\.(?:jpe?g|png|webp)[^"]*)"[^>]*?(?:alt="([^"]*)")?', html, re.I)
    log.append(f"{p} OK {len(html)} bytes, {len(imgs)} imgs")
    for src, alt in imgs[:25]:
        u = urllib.parse.urljoin(p, src)
        try:
            b = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=30).read()
        except Exception as e:
            continue
        if len(b) < 40000:
            continue
        n += 1
        fn = f"{OUT}/{n:02d}.{u.split('?')[0].rsplit('.',1)[-1][:4]}"
        open(fn, "wb").write(b)
        log.append(f"  {fn} {len(b)//1024}KB {u} | {alt[:80]}")
open(f"{OUT}/log.txt", "w").write("\n".join(log))
print("\n".join(log))
