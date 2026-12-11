import os, sys, json
sys.path.insert(0, os.getcwd())
from vok import images
out = []
for q in ["Marco Rubio", "Donald Trump", "Hegseth", "Zelensky", "Gaza"]:
    r = images.flickr_streams(q)
    out.append(f"{q}: {len(r)}")
    for c in r[:3]:
        out.append(f"   {c['page']} | {c['title'][:80]} | {c['credit']} | {c['url'][-30:]}")
os.makedirs("samples/probe", exist_ok=True)
open("samples/probe/log.txt", "w").write("\n".join(out)); print("\n".join(out))
