"""Publish a finished post image + caption to the VOK Facebook Page and
Instagram account through Meta's official Graph API.

Standard library only. Needs META_PAGE_TOKEN (the Vok Page token).

Flow:
1. Upload the image to the Facebook Page as a photo post (with caption).
2. Read back the public image URL Facebook gives that photo.
3. Give that URL to Instagram, wait until it's processed, then publish.
"""

from __future__ import annotations

import os
import time

from vok import net

GRAPH = "https://graph.facebook.com/v27.0"
PAGE_ID = "790959357430859"          # Facebook Page: Vok
IG_ID = "17841476806036960"          # Instagram: @vokoriginals


class PublishError(RuntimeError):
    pass


def _token() -> str:
    tok = os.environ.get("META_PAGE_TOKEN", "").strip()
    if not tok:
        raise PublishError("META_PAGE_TOKEN is not set (GitHub → Settings → Secrets).")
    return tok


def _call(fn, *args, **kw) -> dict:
    try:
        data = fn(*args, **kw)
    except net.HTTPError as e:
        raise PublishError(f"Meta API: {e}") from None
    if isinstance(data, dict) and "error" in data:
        err = data["error"]
        raise PublishError(f"Meta API error {err.get('code')}: {err.get('message')}")
    return data


def post_facebook(image_path: str, caption: str, published: bool = True) -> dict:
    """Upload to the Page. With published=False the photo stays hidden and is
    only used to get a public image link for Instagram."""
    with open(image_path, "rb") as fh:
        img = fh.read()
    data = _call(net.post_multipart, f"{GRAPH}/{PAGE_ID}/photos",
                 {"caption": caption, "published": "true" if published else "false",
                  "access_token": _token()},
                 {"source": ("post.jpg", img, "image/jpeg")})
    photo_id = data["id"]
    info = _call(net.get_json, f"{GRAPH}/{photo_id}",
                 {"fields": "images,link", "access_token": _token()})
    biggest = max(info["images"], key=lambda im: im["width"])
    return {"photo_id": photo_id, "post_id": data.get("post_id"),
            "permalink": info.get("link"), "image_url": biggest["source"]}


def post_instagram(image_url: str, caption: str) -> dict:
    tok = _token()
    container = _call(net.post_form, f"{GRAPH}/{IG_ID}/media",
                      {"image_url": image_url, "caption": caption, "access_token": tok})["id"]
    for _ in range(30):                       # wait up to ~2.5 min
        status = _call(net.get_json, f"{GRAPH}/{container}",
                       {"fields": "status_code", "access_token": tok}).get("status_code")
        if status == "FINISHED":
            break
        if status in {"ERROR", "EXPIRED"}:
            raise PublishError(f"Instagram could not process the image (status {status}).")
        time.sleep(5)
    else:
        raise PublishError("Instagram took too long to process the image.")
    media_id = _call(net.post_form, f"{GRAPH}/{IG_ID}/media_publish",
                     {"creation_id": container, "access_token": tok})["id"]
    link = _call(net.get_json, f"{GRAPH}/{media_id}",
                 {"fields": "permalink", "access_token": tok}).get("permalink")
    return {"media_id": media_id, "permalink": link}


def host_image(image_path: str) -> str | None:
    """Hidden (unpublished) upload to the Page, just to get a public image link
    for the approval email. Nothing appears on the Page."""
    try:
        return post_facebook(image_path, "", published=False)["image_url"]
    except PublishError as e:
        print(f"could not host preview image: {e}")
        return None


def publish(image_path: str, caption: str, targets=("facebook", "instagram"),
            done: dict | None = None, on_step=None) -> dict:
    """Publish to each target that isn't already in `done`.

    `on_step(result)` is called after each platform succeeds, so progress is
    saved even if a later step fails (a re-run then never double-posts).
    """
    result: dict = dict(done or {})
    image_url = (result.get("facebook") or {}).get("image_url")

    if "facebook" in targets and "facebook" not in result:
        fb = post_facebook(image_path, caption, published=True)
        result["facebook"] = fb
        image_url = fb["image_url"]
        if on_step:
            on_step(result)

    if "instagram" in targets and "instagram" not in result:
        if not image_url:  # Facebook not wanted/done: hidden upload just to host the image
            image_url = post_facebook(image_path, caption, published=False)["image_url"]
        result["instagram"] = post_instagram(image_url, caption)
        if on_step:
            on_step(result)

    # Threads copy (17 Dec): only when a Threads token is set. Best effort, never fails the post.
    if os.environ.get("THREADS_TOKEN") and "instagram" in result and "threads" not in result:
        try:
            result["threads"] = post_threads(image_url, caption)
            if on_step:
                on_step(result)
        except Exception as e:
            print(f"threads failed (post itself is fine): {str(e)[:200]}")
            result["threads"] = {"error": str(e)[:200]}

    # Instagram Story copy of the post: extra reach. Best effort, never fails the post.
    if "instagram" in result and "story" not in result and os.environ.get("VOK_STORIES", "1") != "0":
        try:
            result["story"] = post_story(image_path)
            if on_step:
                on_step(result)
        except Exception as e:
            print(f"story failed (post itself is fine): {str(e)[:200]}")
            result["story"] = {"error": str(e)[:200]}
    return result


THREADS = "https://graph.threads.net/v1.0"


def threads_text(caption: str) -> str:
    """Threads allows 500 characters: headline paragraph(s) + at most 2 hashtags."""
    import re
    body = re.sub(r"\n?#\S+", "", caption).strip()
    tags = re.findall(r"#\w+", caption)[:2]
    tail = ("\n\n" + " ".join(tags)) if tags else ""
    room = 500 - len(tail)
    if len(body) > room:
        cut = body[:room - 1]
        body = cut[:max(cut.rfind(". "), cut.rfind("\n"), 200) + 1].rstrip() or cut
    return body + tail


def post_threads(image_url: str, caption: str) -> dict:
    tok = os.environ["THREADS_TOKEN"]
    cid = _call(net.post_form, f"{THREADS}/me/threads",
                {"media_type": "IMAGE", "image_url": image_url, "text": threads_text(caption),
                 "access_token": tok})["id"]
    for _ in range(20):
        st = _call(net.get_json, f"{THREADS}/{cid}", {"fields": "status,error_message", "access_token": tok})
        if st.get("status") == "FINISHED":
            break
        if st.get("status") == "ERROR":
            raise RuntimeError(f"threads container error: {st.get('error_message')}")
        time.sleep(3)
    mid = _call(net.post_form, f"{THREADS}/me/threads_publish",
                {"creation_id": cid, "access_token": tok})["id"]
    link = _call(net.get_json, f"{THREADS}/{mid}", {"fields": "permalink", "access_token": tok}).get("permalink")
    print(f"posted on Threads: {link}")
    return {"media_id": mid, "permalink": link}


def make_story_image(image_path: str) -> str:
    """1080x1920 Story: the post card in the middle on a blurred, darkened copy of itself."""
    from PIL import Image, ImageFilter, ImageEnhance
    card = Image.open(image_path).convert("RGB")
    bg = card.resize((int(card.width * 1920 / card.height), 1920))
    left = (bg.width - 1080) // 2
    bg = bg.crop((left, 0, left + 1080, 1920)).filter(ImageFilter.GaussianBlur(40))
    bg = ImageEnhance.Brightness(bg).enhance(0.45)
    w = 1000
    fg = card.resize((w, int(card.height * w / card.width)))
    bg.paste(fg, ((1080 - w) // 2, (1920 - fg.height) // 2))
    out = image_path.rsplit(".", 1)[0] + "_story.jpg"
    bg.save(out, quality=92)
    return out


def post_story(image_path: str) -> dict:
    tok = _token()
    url = post_facebook(make_story_image(image_path), "", published=False)["image_url"]
    container = _call(net.post_form, f"{GRAPH}/{IG_ID}/media",
                      {"image_url": url, "media_type": "STORIES", "access_token": tok})["id"]
    for _ in range(30):
        status = _call(net.get_json, f"{GRAPH}/{container}",
                       {"fields": "status_code", "access_token": tok}).get("status_code")
        if status == "FINISHED":
            break
        if status in {"ERROR", "EXPIRED"}:
            raise PublishError(f"Story image not processed ({status})")
        time.sleep(5)
    media_id = _call(net.post_form, f"{GRAPH}/{IG_ID}/media_publish",
                     {"creation_id": container, "access_token": tok})["id"]
    return {"media_id": media_id}


def recent_vok_posts(hours: int = 24) -> list[list[str]]:
    """Keywords of everything posted on VOK recently, by this system or by staff,
    so the same story isn't posted twice."""
    from datetime import datetime, timedelta, timezone
    from vok.collect import _words
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    texts = []
    ig = net.get_json(f"{GRAPH}/{IG_ID}/media", {"fields": "caption,timestamp", "limit": 50,
                                                  "access_token": _token()})
    for m in ig.get("data", []):
        if datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z") >= cutoff:
            texts.append(m.get("caption") or "")
    fb = net.get_json(f"{GRAPH}/{PAGE_ID}/posts", {"fields": "message,created_time", "limit": 50,
                                                    "access_token": _token()})
    for m in fb.get("data", []):
        if datetime.strptime(m["created_time"], "%Y-%m-%dT%H:%M:%S%z") >= cutoff:
            texts.append(m.get("message") or "")
    out = []
    for t in texts:
        first = " ".join(t.strip().splitlines()[:3])[:300]      # headline-ish part
        if first:
            out.append(sorted(_words(first)))
    print(f"VOK posted {len(out)} items in the last {hours}h (skipping those stories)")
    return out


# ------------------------------------------------------------------ reels

def _post_bytes(url: str, body: bytes, headers: dict, timeout: int = 300) -> dict:
    import json, urllib.request
    req = urllib.request.Request(url, data=body, headers={"User-Agent": "vok-autopost", **headers})
    return json.loads(net._open(req, timeout))


def post_facebook_reel(video_path: str, caption: str) -> dict:
    """Facebook Reel: start upload -> send the file -> finish and publish."""
    tok = _token()
    start = _call(net.post_form, f"{GRAPH}/{PAGE_ID}/video_reels",
                  {"upload_phase": "start", "access_token": tok})
    vid = start["video_id"]
    data = open(video_path, "rb").read()
    up = _post_bytes(f"https://rupload.facebook.com/video-upload/v27.0/{vid}", data,
                     {"Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(len(data))})
    if not up.get("success"):
        raise PublishError(f"Facebook reel upload failed: {up}")
    _call(net.post_form, f"{GRAPH}/{PAGE_ID}/video_reels",
          {"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
           "description": caption, "access_token": tok})
    info = {}
    for _ in range(36):                       # wait up to ~6 min for processing
        info = _call(net.get_json, f"{GRAPH}/{vid}",
                     {"fields": "status,permalink_url,source", "access_token": tok})
        st = (info.get("status") or {}).get("video_status")
        if st == "ready" and info.get("source"):
            break
        if st == "error":
            raise PublishError(f"Facebook could not process the reel: {info.get('status')}")
        time.sleep(10)
    link = info.get("permalink_url") or ""
    if link.startswith("/"):
        link = "https://www.facebook.com" + link
    return {"video_id": vid, "permalink": link, "source": info.get("source")}


def post_instagram_reel(video_url: str, caption: str) -> dict:
    tok = _token()
    container = _call(net.post_form, f"{GRAPH}/{IG_ID}/media",
                      {"media_type": "REELS", "video_url": video_url, "caption": caption,
                       "share_to_feed": "true", "access_token": tok})["id"]
    for _ in range(60):                       # video takes longer: up to ~10 min
        status = _call(net.get_json, f"{GRAPH}/{container}",
                       {"fields": "status_code,status", "access_token": tok})
        if status.get("status_code") == "FINISHED":
            break
        if status.get("status_code") in {"ERROR", "EXPIRED"}:
            raise PublishError(f"Instagram could not process the reel: {status.get('status')}")
        time.sleep(10)
    else:
        raise PublishError("Instagram took too long to process the reel.")
    media_id = _call(net.post_form, f"{GRAPH}/{IG_ID}/media_publish",
                     {"creation_id": container, "access_token": tok})["id"]
    link = _call(net.get_json, f"{GRAPH}/{media_id}",
                 {"fields": "permalink", "access_token": tok}).get("permalink")
    return {"media_id": media_id, "permalink": link}


def publish_reel(video_path: str, caption: str, public_url: str | None = None,
                 done: dict | None = None, on_step=None) -> dict:
    """Facebook Reel first (direct upload), then Instagram Reel from a public link of the
    same video (our GitHub copy, else Facebook's own copy)."""
    result = dict(done or {})
    if "facebook" not in result:
        result["facebook"] = post_facebook_reel(video_path, caption)
        if on_step: on_step(result)
    if "instagram" not in result:
        urls = [u for u in (public_url, (result.get("facebook") or {}).get("source")) if u]
        last = None
        for u in urls:
            try:
                result["instagram"] = post_instagram_reel(u, caption)
                break
            except PublishError as e:
                last = e; print(f"instagram reel from {u[:60]}... failed: {str(e)[:200]}")
        else:
            raise last or PublishError("no public video link for Instagram")
        if on_step: on_step(result)
    return result


# ------------------------------------------------------------------ carousels

def publish_carousel(image_paths: list[str], caption: str, done: dict | None = None, on_step=None) -> dict:
    """Facebook: one post with all slides. Instagram: one carousel (2 to 10 slides)."""
    tok = _token()
    result = dict(done or {})
    hosted = [post_facebook(p, "", published=False) for p in image_paths]   # hidden uploads
    if "facebook" not in result:
        data = {"message": caption, "access_token": tok}
        for k, h in enumerate(hosted):
            data[f"attached_media[{k}]"] = '{"media_fbid":"%s"}' % h["photo_id"]
        r = _call(net.post_form, f"{GRAPH}/{PAGE_ID}/feed", data)
        pid = r.get("id", "")
        link = _call(net.get_json, f"{GRAPH}/{pid}", {"fields": "permalink_url", "access_token": tok}).get("permalink_url")
        result["facebook"] = {"post_id": pid, "permalink": link}
        if on_step: on_step(result)
    if "instagram" not in result:
        kids = []
        for h in hosted:
            cid = _call(net.post_form, f"{GRAPH}/{IG_ID}/media",
                        {"image_url": h["image_url"], "is_carousel_item": "true", "access_token": tok})["id"]
            kids.append(cid)
        for cid in kids:
            for _ in range(30):
                st = _call(net.get_json, f"{GRAPH}/{cid}", {"fields": "status_code", "access_token": tok}).get("status_code")
                if st == "FINISHED": break
                if st in {"ERROR", "EXPIRED"}: raise PublishError(f"Instagram slide failed ({st})")
                time.sleep(4)
        parent = _call(net.post_form, f"{GRAPH}/{IG_ID}/media",
                       {"media_type": "CAROUSEL", "children": ",".join(kids), "caption": caption,
                        "access_token": tok})["id"]
        for _ in range(30):
            st = _call(net.get_json, f"{GRAPH}/{parent}", {"fields": "status_code", "access_token": tok}).get("status_code")
            if st == "FINISHED": break
            if st in {"ERROR", "EXPIRED"}: raise PublishError(f"Instagram carousel failed ({st})")
            time.sleep(5)
        mid = _call(net.post_form, f"{GRAPH}/{IG_ID}/media_publish", {"creation_id": parent, "access_token": tok})["id"]
        link = _call(net.get_json, f"{GRAPH}/{mid}", {"fields": "permalink", "access_token": tok}).get("permalink")
        result["instagram"] = {"media_id": mid, "permalink": link}
        if on_step: on_step(result)
    return result
