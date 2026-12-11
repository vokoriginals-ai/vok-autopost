"""Scratch: can we read recent photos (id, title, date, big url) from official Flickr photostreams without a key?"""
import os, re, json, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25).read().decode("utf8", "ignore")
out = []
for acc in ["statephotos", "secdef", "usarmy", "usnavy", "usairforce", "whitehouse", "europeanparliament", "idfonline", "number10gov", "dvidshub", "centcom"]:
    try:
        h = get(f"https://www.flickr.com/photos/{acc}/")
        ids = re.findall(r'"id":"(\d{10,12})"', h)
        titles = re.findall(r'"title":"([^"]{5,120})"', h)
        lic = re.findall(r'"license":(\d+)', h)[:5]
        out.append(f"{acc}: OK ids={len(set(ids))} first={list(dict.fromkeys(ids))[:3]} titles={titles[:4]} lic={lic}")
    except Exception as e:
        out.append(f"{acc}: FAIL {str(e)[:60]}")
# sizes page of one statephotos photo
try:
    h = get("https://www.flickr.com/photos/statephotos/")
    pid = list(dict.fromkeys(re.findall(r'"id":"(\d{10,12})"', h)))[0]
    s = get(f"https://www.flickr.com/photos/statephotos/{pid}/sizes/k/")
    urls = re.findall(r'(https://live\.staticflickr\.com/[^"\']+_k\.jpg)', s)
    p = get(f"https://www.flickr.com/photos/statephotos/{pid}/")
    dt = re.findall(r'"dateTaken":"?([^",]+)', p)[:2]; lic = re.findall(r'"license":"?(\d+)', p)[:2]
    t = re.findall(r'<title>([^<]+)</title>', p)[:1]
    out.append(f"sizes {pid}: {urls[:1]} dateTaken={dt} lic={lic} title={t}")
except Exception as e:
    out.append(f"sizes: FAIL {e}")
os.makedirs("samples/probe", exist_ok=True)
open("samples/probe/log.txt", "w").write("\n".join(out)); print("\n".join(out))
