"""Daily VOK reels (Saad: decide the count, photos found online by the system itself).

Plan: up to 4 reels a cycle (12pm to 10am), at least 3 hours apart, so they don't crowd the feed:
roughly 2pm, 5pm, 8pm and 11pm PKT (window 2pm to 2am).
Pick: the strongest story published in the last 3 hours (BREAKING > VIRAL > NEWS, then
priority), not already a reel. Photos: the post's own photo opens the reel, then up to 2
MORE photos are found online (official sources, Wikimedia, Openverse, Pexels, Pixabay)
for the fact scenes. Every photo passes the same Gemini safety check as posts.
Headline-card posts (no photo) only get a reel if at least 2 safe photos are found.
"""
from __future__ import annotations

import json, os, re, shutil, subprocess
from datetime import timedelta
from pathlib import Path

from vok import images
from vok.state import all_posts, config, load_state, now, save_post, save_state

MAX_PER_CYCLE = 4          # 15 Dec: reels reach ~5x photo posts, so up to 4 a cycle
MIN_GAP_H = 3.0
REPO = os.environ.get("GITHUB_REPOSITORY", "vokoriginals-ai/vok-autopost")


def _cycle_start(t):
    s = t.replace(hour=12, minute=0, second=0, microsecond=0)
    return s if t >= s else s - timedelta(days=1)


def _queries(m: dict) -> tuple[str, list[str], list[str]]:
    q = m.get("photo_queries") or {}
    person = q.get("person", "")
    if person:                                       # only someone the story names
        sur = re.sub(r"[^a-z]", "", person.lower().split()[-1])[:5]
        if not sur or sur not in (m["headline"] + " " + m.get("caption", "")).lower():
            person = ""
    event = list(q.get("event") or [])
    ideas = list(q.get("ideas") or [])
    # older posts have no saved searches: their reel uses the post's own photo only
    return person, event, ideas


def find_extra_photos(m: dict, folder: Path, need: int, used: set, cfg: dict) -> list[dict]:
    from vok.write import check_photo
    person, event, ideas = _queries(m)
    got: list[dict] = []
    rounds = [([q for q in event if q], False), ([person] if person else [], False), (ideas, True)]
    tries = 0
    for queries, generic in rounds:
        if len(got) >= need or not queries:
            continue
        for _ in range(3):                           # a few candidates per round
            if len(got) >= need or tries >= 7:
                break
            tries += 1
            c = images.best_photo(queries, person="" if generic else person, generic=generic,
                                  exclude=used | {g["page"] for g in got},
                                  workdir=str(folder / "_reel_cand"))
            if not c:
                break
            used.add(c["page"])
            dst = folder / f"reel_photo{len(got) + 2}.jpg"
            shutil.copy(c["path"], dst)
            strict = ("STRICT FOR VIDEO: reject unless the photo DIRECTLY shows this story's people, place, "
                      "event or its exact subject (e.g. a boat at sea for a boat disaster). Everyday scenes, "
                      "people relaxing, tourism or loosely related places are NOT ok. Story: ")
            ok, why = check_photo(str(dst), m["headline"], strict + m.get("caption", "")[:500], cfg["gemini_models"])
            print(f"  reel photo {c['page'][:70]}: {'OK' if ok else 'REJECTED'} ({why})")
            if ok:
                c["file"] = str(dst); got.append(c)
            else:
                dst.unlink(missing_ok=True)
    shutil.rmtree(folder / "_reel_cand", ignore_errors=True)
    return got


def pick(st: dict) -> tuple[str, dict] | None:
    t = now()
    rank = {"BREAKING": 0, "VIRAL": 1, "NEWS": 2}
    best = None
    for pid, m in all_posts():
        if m.get("status") != "published" or m.get("reel") or m.get("label") == "QUOTE" \
                or m.get("photo_page") == "text-card":
            continue
        pa = m.get("published_at", "")
        if not pa or pa < (t - timedelta(hours=3)).isoformat()[:16]:
            continue
        key = (rank.get(m.get("label"), 3), -int(m.get("priority") or 1),
               m.get("photo_page") == "text-card", pa)
        if best is None or key < best[0]:
            best = (key, pid.name if hasattr(pid, 'name') else pid, m)
    return (best[1], best[2]) if best else None


def due(st: dict) -> bool:
    t = now()
    start = _cycle_start(t).isoformat()
    done = [r for r in st.get("reels", []) if r.get("at", "") >= start]
    if len(done) >= MAX_PER_CYCLE:
        return False
    if 2 <= t.hour < 12:                              # reels from noon to 2am PKT (peak hours)
        return False
    last = max((r["at"] for r in st.get("reels", [])), default="")
    return not last or last <= (t - timedelta(hours=MIN_GAP_H)).isoformat()


def _push(path: Path, msg: str) -> str | None:
    """Commit the video so GitHub serves a public link Instagram can fetch."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return None
    os.system(f'git add "{path}" posts data; git commit -qm "{msg} [skip ci]"; '
              '(git pull -q --rebase -X ours || git rebase --abort); git push -q')
    sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    return f"https://raw.githubusercontent.com/{REPO}/{sha or 'main'}/{path.as_posix()}"


def make_and_publish(pid: str | None = None, publish: bool = True) -> str | None:
    from vok.publish import publish_reel
    from vok.reel import make_reel
    from vok.state import POSTS
    cfg, st = config(), load_state()
    if pid:
        m = json.loads((POSTS / pid / "post.json").read_text())
    else:
        got = pick(st)
        if not got:
            print("reel: no fresh story to turn into a reel")
            return None
        pid, m = got
    folder = POSTS / pid
    used = {u["page"] for u in st.setdefault("photos", [])} | {m.get("photo_page", "")}
    card = m.get("photo_page") == "text-card" or not (folder / "photo.jpg").exists()
    if card:                                    # no safe photo was found for the post itself:
        print(f"reel skipped (headline card post): {pid}")   # don't spend the Gemini quota retrying
        m["reel"] = {"skipped": "headline card post"}; save_post(folder, m)
        return None
    extra = find_extra_photos(m, folder, 3 if card else 2, used, cfg)
    if card and len(extra) < 2:
        print(f"reel skipped (headline card and only {len(extra)} safe photo found): {pid}")
        m["reel"] = {"skipped": "not enough safe photos"}; save_post(folder, m)
        return None
    if card:                                    # first found photo opens the reel instead
        shutil.copy(extra[0]["file"], folder / "photo.jpg"); extra = extra[1:]
    out = make_reel(folder, folder / "reel.mp4", [e["file"] for e in extra])
    for e in extra:
        Path(e["file"]).unlink(missing_ok=True)       # only the video is kept
    credits = [c["credit"] for c in extra if c.get("credit")]
    caption = m.get("caption", "")
    if credits:
        caption += "\n📸 " + "; ".join(credits)
    if not publish:
        print(f"reel made (not published): {out}")
        return str(out)
    url = _push(out.relative_to(POSTS.parent), f"Reel for {pid}")
    st = load_state()
    st.setdefault("reels", []).append({"at": now().isoformat(), "post": pid})
    save_state(st)
    def step(r):
        m["reel"] = r; save_post(folder, m)
    res = publish_reel(str(out), caption, url, done=(m.get("reel") or {}) if isinstance(m.get("reel"), dict)
                       and "skipped" not in m.get("reel", {}) else None, on_step=step)
    for e in extra:
        st.setdefault("photos", []).append({"at": now().isoformat(), "page": e["page"]})
    save_state(st)
    m["reel"] = res; m["reel"]["at"] = now().isoformat(timespec="minutes"); save_post(folder, m)
    print(f"reel published: {pid} fb={res.get('facebook', {}).get('permalink')} "
          f"ig={res.get('instagram', {}).get('permalink')}")
    return pid


def maybe() -> None:
    """Called by the publisher loop every few minutes."""
    if os.environ.get("VOK_REELS", "1") == "0":
        return
    st = load_state()
    if due(st):
        make_and_publish()


if __name__ == "__main__":
    import sys
    a = sys.argv[1:]
    if a and a[0] == "test":            # make only, don't publish
        make_and_publish(a[1] if len(a) > 1 else None, publish=False)
    else:
        make_and_publish(a[0] if a else None)
    if os.environ.get("GITHUB_ACTIONS"):          # save the result; retry if the publisher pushed first
        for _ in range(4):
            if os.system('git add posts data; git commit -qm "reel result [skip ci]"; '
                         'git pull -q --rebase -X ours && git push -q') == 0:
                break
