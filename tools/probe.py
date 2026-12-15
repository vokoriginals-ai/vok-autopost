"""Redo the queued map-card posts: real person photo (face zoomed) or an AI scene image."""
import json, os, shutil, sys
from pathlib import Path
sys.path.insert(0, os.getcwd())
from vok import images, ai_image
from vok.render import render, face_visible, face_zoom
from vok.words import add_ai_note
from vok.write import _gemini
cfg = json.load(open("config.json"))
for pj in sorted(Path("posts").glob("2026121[56]*/post.json")):
    m = json.loads(pj.read_text())
    if m.get("status") != "hold" or not m.get("photo_page", "").startswith("map:"):
        continue
    f = pj.parent
    person = (m.get("photo_queries") or {}).get("person", "")
    surname = person.split()[-1].lower() if person else ""
    done = None
    if person and surname in (m["headline"] + m["caption"]).lower():
        used = set()
        for _ in range(4):
            c = images.best_photo([person], exclude=used, workdir=str(f / "_c"), person=person)
            if not c:
                break
            used.add(c["page"])
            shutil.copy(c["path"], f / "photo.jpg")
            render(str(f / "photo.jpg"), m["headline"], str(f / "render.jpg"), m["label"], highlight=m.get("highlight", ""))
            if not face_visible(str(f / "render.jpg")) and face_zoom(str(f / "photo.jpg")):
                render(str(f / "photo.jpg"), m["headline"], str(f / "render.jpg"), m["label"], highlight=m.get("highlight", ""))
            if face_visible(str(f / "render.jpg")):
                done = c; break
        shutil.rmtree(f / "_c", ignore_errors=True)
    if done:
        m.update(photo_page=done["page"], photo_credit=done["credit"])
        m["caption"] += f"\n\n📸 {done['credit']}"
        print(f"{f.name}: person photo {done['page'][-50:]}")
    else:
        try:
            scene = _gemini("In ONE sentence, describe a realistic photo scene for this news story that an AI "
                            "image model could draw: place, objects, action. No real person's face or likeness, "
                            "no text, no gore. Reply as JSON {\"scene\": \"...\"}.\n\nStory: " + m["headline"] +
                            "\n" + m["caption"][:500], cfg["gemini_models"])["scene"]
        except Exception as e:
            scene = f"realistic news scene showing the setting of this story: {m['headline']}"
        if not ai_image.generate(scene, str(f / "photo.jpg")):
            print(f"{f.name}: AI image failed, left on hold"); continue
        render(str(f / "photo.jpg"), m["headline"], str(f / "render.jpg"), m["label"], highlight=m.get("highlight", ""))
        ai_image.tag(str(f / "render.jpg"))
        m.update(photo_page=f"ai:{f.name}", photo_credit="", ai_image=True)
        m["caption"] = add_ai_note(m["caption"])
        print(f"{f.name}: AI image: {scene[:100]}")
    m["status"] = "approved"; m.pop("note", None)
    pj.write_text(json.dumps(m, ensure_ascii=False, indent=2))
