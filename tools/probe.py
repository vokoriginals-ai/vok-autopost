"""Which VOK posts did Saad delete from the page? Compare Instagram media with our published posts."""
import json, os, sys
from pathlib import Path
sys.path.insert(0, os.getcwd())
from vok import net
from vok.publish import GRAPH, IG_ID, _token
live, url = set(), f"{GRAPH}/{IG_ID}/media?fields=id,timestamp&limit=100&access_token={_token()}"
for _ in range(3):
    d = net.get_json(url)
    live |= {m["id"] for m in d.get("data", [])}
    url = (d.get("paging") or {}).get("next")
    if not url:
        break
out = [f"live instagram media: {len(live)}"]
for pj in sorted(Path("posts").glob("2026121[56]*/post.json")):
    m = json.loads(pj.read_text())
    mid = ((m.get("result") or {}).get("instagram") or {}).get("media_id")
    if m.get("status") == "published" and mid and mid not in live:
        m["status"] = "deleted"; m["note"] = "deleted from the page by Saad (16 Dec)"
        pj.write_text(json.dumps(m, ensure_ascii=False, indent=2))
        out.append(f"DELETED: {pj.parent.name} | {m['headline'][:70]} | {m.get('photo_page','')[:15]}")
os.makedirs("samples/probe", exist_ok=True)
open("samples/probe/log.txt", "w").write("\n".join(out)); print("\n".join(out))
