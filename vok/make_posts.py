"""Make new posts: find stories → write with Gemini → find photo → design →
send to Telegram for approval. Runs a few times a day from GitHub.
"""

from __future__ import annotations

import sys
from datetime import timedelta

import shutil

from vok import collect, gh, images, telegram
from vok.words import add_ai_note, clean
from vok.render import render
from vok.state import (all_posts, config, load_state, now, save_post, save_state, slug,
                       POSTS)
from vok.write import WriteError, write_post


def _save_to_github(post_id: str) -> None:
    """Commit each post as soon as it exists, so a stopped run loses nothing."""
    import os
    if os.environ.get("GITHUB_ACTIONS"):
        os.system('git config user.name vok-bot; git config user.email vok-bot@users.noreply.github.com; '
                  f'git add posts data && git commit -qm "New post {post_id} [skip ci]" '
                  '&& (git pull -q --rebase -X theirs || git rebase --abort) && git push -q')


def main(count: int | None = None, auto_approve: bool = False, hold: bool = False,
         big_only: bool = False) -> int:
    cfg = config()
    from vok import write as _w
    print(f"gemini keys available: {len(_w._keys())}")
    st = load_state()
    from vok.state import cycle_day
    from datetime import datetime as _dt
    today = cycle_day()

    made_today = sum(1 for _, m in all_posts()
                     if m.get("created_at") and cycle_day(_dt.fromisoformat(m["created_at"])) == today
                     and m.get("status") not in ("rejected", "expired", "needs_photo", "failed"))
    room = min(count or cfg["posts_per_run"], cfg["posts_per_day"] - made_today)
    breaking_only = False
    if room <= 0:
        # the daily target is reached, but BREAKING news must still go out
        print(f"daily limit reached ({made_today} made today): breaking news only")
        breaking_only, room = True, 2

    recent = (now() - timedelta(days=2)).isoformat()
    last12 = (now() - timedelta(hours=12)).isoformat()
    seen = [s["words"] for s in st["seen"] if s.get("at", "") >= last12]
    soft_seen = [s["words"] for s in st["seen"] if recent <= s.get("at", "") < last12]
    # stories VOK already posted (by anyone on the team) count as seen
    try:
        from vok.publish import recent_vok_posts
        seen += recent_vok_posts()
    except Exception as e:
        print(f"couldn't read VOK's recent posts: {str(e)[:100]}")
    stories = collect.top_stories(cfg, seen, limit=room * 3, soft_seen=soft_seen)
    if big_only:                       # the queue is full: only stories that must not wait
        stories = [g for g in stories if collect.is_big(g)]
        room = min(room, 1)
    for g in stories:
        g["big"] = collect.is_big(g)
    print(f"{len(stories)} candidate stories, room for {room}")

    if gh.enabled():
        gh.ensure_label()
    import time as _time
    run_started = _time.time()
    made = 0
    asked = 0          # photo requests sent this run (max 2, so emails stay few)
    for story in stories:
        if made >= room:
            break
        if _time.time() - run_started > 40 * 60:      # job limit is 55 min: stop cleanly
            print("time budget used up; the next run continues")
            break
        def mark_seen():
            st["seen"].append({"at": now().isoformat(), "words": sorted(story["words"]),
                               "headline": story["headline"]})
        try:
            w = write_post(story, cfg["gemini_models"])
        except Exception as e:
            if not isinstance(e, WriteError):
                print(f"writer crashed on this story, skipping: {str(e)[:100]}")
                continue
            print(f"writer error: {e}")
            if "rejected" in str(e):
                break                     # bad key: no point continuing
            import time
            time.sleep(20)                # Gemini busy: short pause, then the next story
            continue
        mark_seen()
        if not w.get("publishable"):
            print(f"skip: {story['headline'][:70]} – {w.get('reason')}")
            continue
        if story.get("big") and int(w.get("priority") or 1) < 2:
            w["priority"] = 2             # big story: goes ahead of the normal queue
        if breaking_only and int(w.get("priority") or 1) < 3:
            print(f"skip (daily limit, not breaking): {w['headline'][:70]}")
            continue

        # Breaking is rare on purpose (Saad, 5 Dec): at most 3 a cycle (12pm to 10am), 3 hours apart.
        # Anything else stays a normal NEWS post (and then never becomes a headline card).
        if w["label"] == "BREAKING":
            _t = now()
            _start = _t.replace(hour=12, minute=0, second=0, microsecond=0)
            if _t < _start:
                _start -= timedelta(days=1)
            _br = [m.get("published_at") or m.get("created_at", "") for _, m in all_posts()
                   if m.get("label") == "BREAKING" and m.get("status") in ("published", "approved", "pending")
                   and (m.get("published_at") or m.get("created_at", "")) >= _start.isoformat()[:16]]
            _recent = [x for x in _br if x >= (_t - timedelta(hours=3)).isoformat()[:16]]
            if len(_br) >= 3 or _recent or int(w.get("priority") or 1) < 3:
                print(f"  breaking limit ({len(_br)} this cycle): posting as NEWS")
                w["label"] = "NEWS"
        if breaking_only and w["label"] != "BREAKING":
            print(f"skip (daily limit, not breaking): {w['headline'][:70]}")
            continue

        week_ago = (now() - timedelta(days=7)).isoformat()
        # web photos: never twice. Saad's library photos: not again within 7 days
        two_days = (now() - timedelta(days=2)).isoformat()
        # real-photo bank (8 per leader): may come back after 2 days, so Trump or Netanyahu
        # stories always get a real photo of them (16 Dec)
        used = {u["page"] for u in st.setdefault("photos", [])
                if not u["page"].startswith("library:")
                or u.get("at", "") >= (two_days if u["page"].startswith("library:bank/") else week_ago)}
        post_id = f"{now():%Y%m%d-%H%M}-{slug(w['headline'])}"
        n = 2
        while (POSTS / post_id).exists():          # never overwrite another post
            post_id = f"{now():%Y%m%d-%H%M}-{slug(w['headline'])}-{n}"
            n += 1
        folder = POSTS / post_id
        headline = clean(w["headline"])
        highlight = clean(w.get("highlight") or "")
        # The person photo must be of someone the story actually names (blunder 3 Dec: a story
        # about Iran's parliament speaker got President Pezeshkian's photo)
        _pp = (w.get("photo_person") or "").strip()
        if _pp:
            import re as _re
            _sur = _re.sub(r"[^a-z]", "", _pp.lower().split()[-1])
            _txt = _re.sub(r"[^a-z ]", " ", (w["headline"] + " " + w["caption"]).lower())
            if len(_sur) < 3 or _sur[:5] not in _txt:
                print(f"  photo person {_pp!r} is not named in the story: not using a person photo")
                w["photo_person"] = ""
        # Photo search in rounds: 1) the person / the event itself, 2) safe generic pictures
        # (Pexels, Pixabay, Openverse). Every pick must pass the Gemini photo check.
        # Saad, 12 Dec: news gets real, recent photos only. Generic stock pictures (gavels,
        # microphones, flags, classrooms) are for VIRAL stories; a news story without a real
        # photo is skipped (breaking news gets the headline card).
        rounds = [([w.get("photo_person", ""), w.get("image_query", ""),
                    w.get("image_query_backup", "")], False)]
        if w["label"] == "VIRAL":
            rounds.append(([q for q in (w.get("photo_ideas") or [])[:3] if isinstance(q, str)], True))
        photo, why = None, "no safe photo found"
        folder.mkdir(parents=True, exist_ok=True)
        # words a real photo of this story must carry in its title/description
        from vok import mapcard
        place = mapcard.find_country(w.get("country") or "", headline, w["caption"][:300])
        anchors = [k for k in (w.get("photo_keywords") or []) if isinstance(k, str)]
        anchors += [w.get("country") or ""] + ([place["name"]] + place["names"] if place else [])
        anchors += [k for k, v in mapcard.ALIASES.items()
                    if place and v == place["name"] and len(k) > 3]
        anchors = list(dict.fromkeys(a.strip() for a in anchors if a and a.strip()))
        # up to 4 candidates per round: a rejected photo is excluded and the next best one is
        # checked (12 Dec: Eisenkot, Merz, De Wever stories were dropped after ONE group photo
        # failed the face check although good portraits had been found)
        for queries, generic in rounds:
            if photo or not any(queries):
                continue
            for _attempt in range(4):
                cand = images.best_photo(queries, person="" if generic else w.get("photo_person", ""),
                                         exclude=used, workdir=str(folder / "_candidates"), generic=generic,
                                         fresh_only=w["label"] != "VIRAL",
                                         anchors=None if generic else anchors)
                if not cand:
                    break                      # nothing more in this round
                used.add(cand["page"])         # never offer the same picture twice
                try:
                    shutil.copy(cand["path"], folder / "photo.jpg")
                    render(str(folder / "photo.jpg"), headline, str(folder / "render.jpg"), w["label"],
                           highlight=highlight)
                except Exception as e:
                    print(f"render failed: {e}")
                    continue
                from vok.render import face_visible, face_zoom
                is_person = not generic and w.get("photo_person") and cand.get("query") == w.get("photo_person")
                if is_person and not cand["page"].startswith("library:") \
                        and not face_visible(str(folder / "render.jpg")):
                    # 16 Dec: official portraits (Comey, Guterres, Pashinyan) failed only because the
                    # face was small in a wide photo. Zoom in on the face and try once more.
                    if face_zoom(str(folder / "photo.jpg")):
                        render(str(folder / "photo.jpg"), headline, str(folder / "render.jpg"), w["label"],
                               highlight=highlight)
                    if not face_visible(str(folder / "render.jpg")):
                        print("  photo REJECTED: the person's face is not fully visible in the post")
                        continue
                    print("  face zoomed in: person now clearly visible")
                from vok.write import check_photo
                ok, why = check_photo(str(folder / "photo.jpg"), headline, w["caption"][:600], cfg["gemini_models"])
                print(f"  photo check ({'generic' if generic else 'main'}): {'OK' if ok else 'REJECTED'} ({why})")
                if ok:
                    photo = cand
                    break
                (folder / "render.jpg").unlink(missing_ok=True)
                (folder / "photo.jpg").unlink(missing_ok=True)
        shutil.rmtree(folder / "_candidates", ignore_errors=True)

        def _maps_this_cycle():
            import json as _j
            start = now().replace(hour=12, minute=0, second=0, microsecond=0)
            if now().hour < 12:
                start -= timedelta(days=1)
            n = 0
            for pj in POSTS.glob(f"{start:%Y%m%d}*/post.json"):
                try:
                    n += _j.loads(pj.read_text()).get("photo_page", "").startswith("map:")
                except Exception:
                    pass
            return n
        if not photo and w["label"] in ("NEWS", "BREAKING") and (w.get("ai_scene") or "").strip():
            # Saad, 16 Dec: no real verified photo -> AI illustration of the scene (tagged + noted)
            from vok import ai_image
            if ai_image.generate(w["ai_scene"], str(folder / "photo.jpg")):
                render(str(folder / "photo.jpg"), headline, str(folder / "render.jpg"), w["label"],
                       highlight=highlight)
                ai_image.tag(str(folder / "render.jpg"))
                photo = {"credit": "", "page": f"ai:{post_id}", "sharpness": 0, "ai_generated": True,
                         "path": str(folder / "photo.jpg")}
                print(f"  no verified photo ({why}): AI image of the scene: {w['ai_scene'][:90]}")

        if False and not photo and place and w["label"] in ("NEWS", "BREAKING") and \
                (w["label"] == "BREAKING" or int(w.get("priority") or 1) >= 2 or _maps_this_cycle() < 6):
            # Saad, 15 Dec: no wrong pictures. No verified photo of the story: an accurate VOK
            # map of where it happened instead of a random picture from the same country.
            mapcard.render_map_card(place, headline, str(folder / "render.jpg"), w["label"], highlight)
            photo = {"credit": "", "page": f"map:{place['name']}:{post_id}", "sharpness": 0,
                     "text_card": True, "map_card": True}
            print(f"  no verified photo ({why}): map card of {place['name']}")

        if not photo and w["label"] == "BREAKING":
            # hard news never waits for a photo: clean VOK headline card instead
            from vok.render import render_text_card
            render_text_card(headline, str(folder / "render.jpg"), w["label"], highlight)
            photo = {"credit": "", "page": "text-card", "sharpness": 0, "text_card": True}
            print(f"  no usable photo ({why}): headline card used")

        if not photo:
            # Saad: no headline cards for normal news; pick another story that has a photo
            if True:
                print(f"skip (no safe photo, trying another story): {headline}")
                shutil.rmtree(folder, ignore_errors=True)
                continue
            meta = {
                "headline": headline, "label": w["label"], "highlight": highlight,
                "caption": clean(w["caption"].rstrip()), "status": "needs_photo",
                "priority": int(w.get("priority") or 1),
                "ai_image": False, "created_at": now().isoformat(timespec="minutes"),
                "targets": ["facebook", "instagram"],
                "photo_hint": ", ".join(x for x in (w.get("photo_person"), w.get("image_query")) if x)
                              + f" ({why})",
                "sources_named": story["sources"],
                "source_links": [i["link"] for i in story["items"][:8]],
            }
            meta["issue"] = gh.create_photo_request_issue(post_id, meta)
            save_post(folder, meta)
            asked += 1
            made += 1
            _save_to_github(post_id)
            continue

        caption = clean(w["caption"].rstrip())
        if photo.get("ai_generated"):
            caption = add_ai_note(caption)
        elif photo.get("ai_enhanced"):
            from vok.words import AI_ENHANCED_NOTE
            caption = add_ai_note(caption, AI_ENHANCED_NOTE)
        if photo.get("credit"):
            caption += f"\n\n📸 {photo['credit']}"
        meta = {
            "headline": headline,
            "label": w["label"],
            "highlight": highlight,
            "caption": caption,
            "status": "hold" if hold else ("approved" if auto_approve else "pending"),
            "priority": int(w.get("priority") or 1),
            "ai_image": bool(photo.get("ai_generated")),
            "created_at": now().isoformat(timespec="minutes"),
            "targets": ["facebook", "instagram"],
            "photo_credit": photo["credit"],
            "photo_page": photo["page"],
            "photo_sharpness": photo["sharpness"],
            "photo_queries": {"person": w.get("photo_person", ""),
                              "event": [q for q in (w.get("image_query"), w.get("image_query_backup")) if q],
                              "ideas": [q for q in (w.get("photo_ideas") or [])[:3] if isinstance(q, str)]},
            "sources_named": story["sources"],
            "source_links": [i["link"] for i in story["items"][:8]],
        }
        if hold:
            meta["note"] = "held for review (no email); set status to approved to release"
        elif auto_approve:
            meta["decided_at"] = now().isoformat(timespec="minutes")
            meta["note"] = "auto-approved batch (no email)"
        elif gh.enabled():
            import os
            from vok.publish import host_image
            preview = host_image(str(folder / "render.jpg")) if os.environ.get("META_PAGE_TOKEN") else None
            meta["issue"] = gh.create_post_issue(post_id, meta, preview)
        save_post(folder, meta)
        if not photo.get("text_card"):     # library photos are recorded too (no repeat within 7 days)
            st["photos"].append({"at": now().isoformat(), "page": photo["page"]})
        if telegram.enabled() and not (auto_approve or hold):
            telegram.send_for_approval(post_id, str(folder / "render.jpg"), meta)
        print(f"made {post_id}")
        made += 1
        save_state(st)
        _save_to_github(post_id)

    save_state(st)
    print(f"done: {made} new posts")
    return 0


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=None, help="how many posts to make this run")
    ap.add_argument("--approve", action="store_true", help="approve them immediately (no email)")
    ap.add_argument("--hold", action="store_true", help="park them for review (no email, not posted)")
    a = ap.parse_args()
    sys.exit(main(a.count, a.approve, a.hold))
