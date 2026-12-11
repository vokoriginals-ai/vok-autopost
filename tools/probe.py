"""Scratch: check fresh official photo sources from the GitHub runner."""
import os, re, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
out = []
for name, url in [
    ("tasnim_search", "https://www.tasnimnews.com/en/search?query=Araghchi"),
    ("tasnim_home", "https://www.tasnimnews.com/en"),
    ("ukraine_news", "https://www.president.gov.ua/en/news/all"),
    ("idf_flickr_feed", "https://www.flickr.com/services/feeds/photos_public.gne?tags=netanyahu&format=json&nojsoncallback=1"),
    ("gpo", "https://gpophotoeng.gov.il/"),
    ("state_flickr", "https://www.flickr.com/photos/statephotos/"),
    ("kremlin", "http://en.kremlin.ru/events/president/news"),
    ("number10", "https://www.flickr.com/photos/number10gov/"),
    ("eu_council", "https://newsroom.consilium.europa.eu/"),
    ("pmo_pk", "https://www.pmo.gov.pk/"),
]:
    try:
        b = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25).read().decode("utf8", "ignore")
        imgs = re.findall(r'(https?://[^"\' ]+?\.(?:jpe?g|webp))', b)[:6]
        out.append(f"{name}: OK {len(b)} bytes | {imgs[:4]}")
    except Exception as e:
        out.append(f"{name}: FAIL {str(e)[:80]}")
os.makedirs("samples/probe", exist_ok=True)
open("samples/probe/log.txt", "w").write("\n".join(out)); print("\n".join(out))
