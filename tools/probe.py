import os, sys
sys.path.insert(0, os.getcwd())
from vok import write
out = []
for t in ["France seeks UN vote this week on reduced Lebanon peacekeeper role",
          "Meta sought to scan up to 20 million books to train AI models",
          "Amazon leader Raoni Metuktire"]:
    links = write._bing_links(t)
    out.append(f"{t[:40]}: {len(links)} links {links[:2]}")
    a = write._article_text({"items": [{"title": t, "link": "https://news.google.com/x", "source": "g"}]})
    out.append(f"   article: {(a[0], len(a[1]), a[1][:120]) if a else None}")
os.makedirs("samples/probe", exist_ok=True)
open("samples/probe/log.txt", "w").write("\n".join(out)); print("\n".join(out))
