"""Build a bank of REAL photos (6 each) for the people VOK covers most, so person stories
always get a real, recognisable photo instead of a card (Saad, 16 Dec)."""
import json, os, re, shutil, sys, time
from pathlib import Path
sys.path.insert(0, os.getcwd())
from PIL import Image
from vok import images
from vok.render import render, face_visible, face_zoom

PEOPLE = ["Donald Trump", "Benjamin Netanyahu", "Vladimir Putin", "Volodymyr Zelenskyy", "Xi Jinping",
          "Recep Tayyip Erdoğan", "Ali Khamenei", "Masoud Pezeshkian", "Abbas Araghchi", "Gadi Eisenkot",
          "Mohammed bin Salman", "Emmanuel Macron", "Keir Starmer", "Friedrich Merz", "Narendra Modi",
          "Shehbaz Sharif", "Asim Munir", "Imran Khan", "Marco Rubio", "JD Vance", "Pete Hegseth",
          "Elon Musk", "Antonio Guterres", "Ursula von der Leyen", "Abdel Fattah el-Sisi", "Tamim bin Hamad Al Thani",
          "Mohamed bin Zayed Al Nahyan", "King Abdullah II", "Ahmed al-Sharaa", "Kim Jong Un",
          "Pope Leo XIV", "Andy Burnham", "Mark Carney", "Javier Milei", "Steve Witkoff", "Scott Bessent",
          "Nikol Pashinyan", "Ilham Aliyev", "Sergey Lavrov", "Ishaq Dar"]
LIB = Path("assets/library"); BANK = LIB / "bank"; BANK.mkdir(parents=True, exist_ok=True)
lib = json.loads((LIB / "library.json").read_text())
have = {e["file"] for e in lib}
log = []
for name in PEOPLE:
    slug = re.sub(r"[^a-z]+", "-", name.lower()).strip("-")
    got = len([e for e in lib if e["file"].startswith(f"bank/{slug}-")])
    if got >= 6:
        continue
    used, tries = set(), 0
    while got < 6 and tries < 10:
        tries += 1
        c = images.best_photo([name], exclude=used, workdir="/tmp/bank", person=name)
        if not c:
            break
        used.add(c["page"])
        try:
            shutil.copy(c["path"], "/tmp/bank_p.jpg")
            face_zoom("/tmp/bank_p.jpg")
            im = Image.open("/tmp/bank_p.jpg").convert("RGB")
            if im.width < 650:
                continue
            render("/tmp/bank_p.jpg", f"{name} test headline for the photo bank check", "/tmp/bank_r.jpg", "NEWS")
            if not face_visible("/tmp/bank_r.jpg"):
                continue
            got += 1
            fn = f"bank/{slug}-{got}.jpg"
            im.save(LIB / fn, "JPEG", quality=92)
            lib.append({"file": fn, "people": [name], "tags": [], "ai": False, "credit": c["credit"],
                        "size": list(im.size), "note": f"real photo, source {c['page']}"})
        except Exception as e:
            print("  error", e)
    log.append(f"{name}: {got}")
    print(log[-1], flush=True)
    (LIB / "library.json").write_text(json.dumps(lib, ensure_ascii=False, indent=1))
    os.system('git add assets/library && git commit -qm "photo bank: %s [skip ci]" && '
              '(git pull -q --rebase -X ours; git push -q)' % name)
os.makedirs("samples/probe", exist_ok=True)
open("samples/probe/log.txt", "w").write("\n".join(log))
