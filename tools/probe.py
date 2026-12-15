import os, sys, json, time, urllib.request, urllib.parse
sys.path.insert(0, os.getcwd())
out = []
os.makedirs("samples/probe", exist_ok=True)
# 1) which Gemini models can make images on our keys
key = os.environ.get("GEMINI_API_KEY", "")
try:
    r = json.loads(urllib.request.urlopen(f"https://generativelanguage.googleapis.com/v1beta/models?key={key}&pageSize=200", timeout=30).read())
    names = [m["name"] for m in r.get("models", []) if "image" in m["name"] or "imagen" in m["name"]]
    out.append("gemini image models: " + ", ".join(names))
except Exception as e:
    out.append(f"list models: {e}")
prompt = ("Cinematic news photograph: a large oil tanker on fire at sea at dusk in the Strait of Hormuz, "
          "thick black smoke, navy patrol boat nearby, realistic, photojournalism, no text")
for m in [n.split("/")[-1] for n in (names if 'names' in dir() else [])][:4]:
    try:
        body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                           "generationConfig": {"responseModalities": ["IMAGE", "TEXT"]}}).encode()
        req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={key}",
                                     data=body, headers={"Content-Type": "application/json"})
        t = time.time(); r = json.loads(urllib.request.urlopen(req, timeout=120).read())
        import base64
        for p in r["candidates"][0]["content"]["parts"]:
            if "inlineData" in p:
                open(f"samples/probe/gem_{m}.png", "wb").write(base64.b64decode(p["inlineData"]["data"]))
                out.append(f"{m}: OK {time.time()-t:.0f}s"); break
        else:
            out.append(f"{m}: no image")
    except Exception as e:
        out.append(f"{m}: {str(e)[:120]}")
# 2) pollinations (free, no key)
for model in ["flux", "turbo"]:
    try:
        t = time.time()
        u = "https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt) + f"?width=1080&height=1350&model={model}&nologo=true&seed=7"
        data = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=180).read()
        open(f"samples/probe/poll_{model}.jpg", "wb").write(data)
        out.append(f"pollinations {model}: {len(data)} bytes {time.time()-t:.0f}s")
    except Exception as e:
        out.append(f"pollinations {model}: {str(e)[:120]}")
open("samples/probe/log.txt", "w").write("\n".join(out)); print("\n".join(out))
