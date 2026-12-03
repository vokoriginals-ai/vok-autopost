import sys, json, shutil
import os; os.makedirs('samples/carousel_photos', exist_ok=True)
sys.path.insert(0, os.getcwd())
from vok import images
Q = {"rial":["Iranian rial banknotes","Tehran Grand Bazaar"],
     "majlis":["Islamic Consultative Assembly building Tehran","Baharestan Tehran parliament"],
     "whitehouse":["White House Washington north facade"],
     "tanker":["oil tanker Persian Gulf","crude oil tanker at sea"],
     "aluminium":["aluminium smelter potline","Emirates Global Aluminium"],
     "lng":["LNG carrier Qatar","LNG tanker ship"],
     "irgc":["IRGC Navy speedboats","Islamic Revolutionary Guard Corps Navy boats"],
     "doha":["Doha skyline West Bay"],
     "un":["United Nations headquarters New York"],
     "capitol":["United States Capitol building"]}
out = {}
for k, qs in Q.items():
    try:
        c = images.best_photo(qs, exclude=set(), workdir=f"/tmp/_w_{k}")
    except Exception as e:
        print(k, "ERR", e); continue
    if c:
        shutil.copy(c["path"], f"samples/carousel_photos/{k}.jpg"); out[k] = {"credit": c.get("credit"), "page": c["page"]}
        print(k, c["page"][:110])
    else:
        print(k, "none")
json.dump(out, open("samples/carousel_photos/credits.json","w"), indent=1)
