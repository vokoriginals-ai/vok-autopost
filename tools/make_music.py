"""VOK's own news music for reels: original, made in code, no copyright.

Built from what broadcast news themes have in common (not copying any of them):
- 120 to 128 BPM, a steady ticking pulse (the "clock" feel)
- staccato string ostinato in a minor key, synth bass on 8th notes
- timpani / low hits, brass stabs on bar starts
- an opening impact + riser, minor-to-major lift at the end, a final sting
Our own signature: a 3-note "V-O-K" motif on bells.

python tools/make_music.py  -> assets/music/*.mp3
"""
import subprocess, wave
from pathlib import Path
import numpy as np
from scipy.signal import butter, lfilter, fftconvolve

SR = 44100
OUT = Path(__file__).resolve().parent.parent / "assets" / "music"
OUT.mkdir(parents=True, exist_ok=True)
for old in OUT.glob("*.mp3"):
    old.unlink()


def hz(m): return 440 * 2 ** ((m - 69) / 12)
def t_(d): return np.arange(int(d * SR)) / SR
def lp(x, f, o=2): b, a = butter(o, f / (SR / 2)); return lfilter(b, a, x)
def hp(x, f, o=2): b, a = butter(o, f / (SR / 2), "high"); return lfilter(b, a, x)


def adsr(n, a=0.005, d=0.05, s=0.6, r=0.05):
    e = np.full(n, s); ai, di, ri = int(a * SR), int(d * SR), int(r * SR)
    e[:ai] = np.linspace(0, 1, max(ai, 1)); e[ai:ai + di] = np.linspace(1, s, len(e[ai:ai + di]))
    e[-ri:] *= np.linspace(1, 0, ri); return e


def saw(f, d, detune=(0, 0.006, -0.006)):
    t = t_(d); return sum(2 * ((t * f * (1 + k)) % 1) - 1 for k in detune) / len(detune)


def strings_stac(m, d):          # short bowed note
    x = saw(hz(m), d); x = lp(x, 2600); return x * adsr(len(x), 0.004, 0.06, 0.25, 0.04)


def brass(ch, d):               # chord stab, slow-ish attack, bright then darker
    x = sum(saw(hz(m), d, (0, 0.004, -0.004)) for m in ch) / len(ch)
    x = lp(x, 1800, 3); return x * adsr(len(x), 0.03, 0.25, 0.45, 0.25)


def bass(m, d):
    t = t_(d); x = np.sin(2 * np.pi * hz(m) * t) + 0.4 * np.sign(np.sin(2 * np.pi * hz(m) * t))
    return lp(x, 400) * adsr(len(t), 0.003, 0.08, 0.5, 0.03)


def timp(m=40, d=0.9):
    t = t_(d); f = hz(m) * (1 + 0.25 * np.exp(-t * 25))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.15 * lp(np.random.randn(len(t)), 600)
    return x * np.exp(-t * 4.5)


def kick(d=0.3):
    t = t_(d); f = 120 * np.exp(-t * 22) + 42
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 10)


def tick(d=0.03):               # woodblock-like clock tick
    t = t_(d); return (np.sin(2 * np.pi * 1850 * t) * 0.6 + hp(np.random.randn(len(t)), 3000) * 0.4) * np.exp(-t * 160)


def bell(m, d=1.2):
    t = t_(d); f = hz(m)
    x = np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * 2.76 * f * t) + 0.25 * np.sin(2 * np.pi * 5.4 * f * t)
    return x * np.exp(-t * 3.2)


def impact(d=2.5):
    t = t_(d); boom = np.sin(2 * np.pi * np.cumsum(60 * np.exp(-t * 3) + 30) / SR) * np.exp(-t * 2.2)
    noise = lp(np.random.randn(len(t)), 3000) * np.exp(-t * 6)
    return boom + 0.5 * noise


def riser(d):
    t = t_(d); n = hp(np.random.randn(len(t)), 800) * (t / d) ** 2
    sw = saw(1, d) * 0  # placeholder for length
    tone = np.sin(2 * np.pi * np.cumsum(200 + 1200 * (t / d) ** 2) / SR) * (t / d) ** 2 * 0.3
    return 0.4 * n + tone + sw


def reverb(x, secs=1.6, mix=0.22):
    ir = np.random.randn(int(secs * SR)) * np.exp(-np.linspace(0, 7, int(secs * SR)))
    ir = lp(ir, 5000); wet = fftconvolve(x, ir)[: len(x)]
    wet /= (np.max(np.abs(wet)) + 1e-9) / (np.max(np.abs(x)) + 1e-9)
    return (1 - mix) * x + mix * wet


def put(buf, x, at, g=1.0):
    s = int(at * SR)
    if s >= len(buf): return
    e = min(len(buf), s + len(x)); buf[s:e] += g * x[: e - s]


def build(name, bpm, prog, ost, motif, end_major, seconds=14.5, seed=1, intensity=1.0, ticks=True):
    np.random.seed(seed)
    b = 60 / bpm; n = int(seconds * SR)
    drums, mus, fx = np.zeros(n), np.zeros(n), np.zeros(n)
    bars = int(seconds / (4 * b)) + 1
    put(fx, impact(), 0.0, 0.9)
    for bar in range(bars):
        t0 = bar * 4 * b
        if t0 >= seconds: break
        last = t0 + 4 * b >= seconds - 2.5
        ch = end_major if last else prog[bar % len(prog)]
        root = ch[0]
        put(mus, brass([m + 12 for m in ch], 4 * b * 0.9), t0, 0.32 * intensity)
        for step in range(16):                       # 16th-note string ostinato
            st = t0 + step * b / 4
            m = root + 12 + ost[step % len(ost)]
            put(mus, strings_stac(m, b / 4 * 0.9), st, 0.28 if step % 4 == 0 else 0.18)
        for e in range(8):
            put(mus, bass(root - 12, b / 2 * 0.9), t0 + e * b / 2, 0.45)
        for q in range(4):
            bt = t0 + q * b
            if bar > 0 or q >= 2:
                put(drums, kick(), bt, 0.8 if q in (0, 2) else 0.5)
            if ticks:
                put(drums, tick(), bt, 0.55); put(drums, tick(), bt + b / 2, 0.25)
        put(drums, timp(root - 24 + 12), t0, 0.55 * intensity)
        if bar % 2 == 1: put(drums, timp(root - 24 + 19), t0 + 3.5 * b, 0.4 * intensity)
    for i, (m, beat) in enumerate(motif):            # the V-O-K bell motif, bar 2
        put(mus, bell(m + 24), 4 * b + beat * b, 0.22)
    put(fx, riser(2 * b), seconds - 2.5 - 2 * b, 0.35)
    put(fx, impact(2.0), seconds - 2.5, 0.6)          # final sting
    put(mus, brass([m + 12 for m in end_major], 2.3), seconds - 2.5, 0.5)
    mix = reverb(mus, 1.8, 0.25) + reverb(drums, 0.6, 0.08) + reverb(fx, 2.2, 0.3)
    fade = np.ones(n); fo = int(0.6 * SR); fade[-fo:] = np.linspace(1, 0, fo); mix *= fade
    mix = np.tanh(mix / np.max(np.abs(mix)) * 1.6) * 0.89          # glue + loudness
    st = np.stack([mix, np.roll(reverb(mix, 0.05, 0.3), 220)], 1)   # a little width
    wav = OUT / f"{name}.wav"
    with wave.open(str(wav), "w") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st / np.max(np.abs(st)) * 0.92 * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-af", "loudnorm=I=-14:TP=-1.5",
                    "-b:a", "192k", str(OUT / f"{name}.mp3")], check=True)
    wav.unlink()


# Breaking: urgent, 128 BPM, A minor (Am F C G -> A major sting)
build("vok_breaking", 128, [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]],
      [0, 0, 7, 0, 12, 0, 7, 3], [(69, 0), (72, 1), (76, 2)], [57, 61, 64], seed=1, intensity=1.2)
# World: steady 120 BPM, D minor (Dm Bb Gm A)
build("vok_world", 120, [[50, 53, 57], [46, 50, 53], [43, 46, 50], [45, 49, 52]],
      [0, 7, 3, 7, 0, 7, 5, 7], [(62, 0), (65, 1), (69, 2.5)], [50, 54, 57], seed=2)
# Middle East: 116 BPM, Hijaz flavour (E F G# A B C D) — b2 and maj3 give the regional colour
build("vok_mideast", 116, [[52, 56, 59], [53, 57, 60], [52, 56, 59], [50, 53, 57]],
      [0, 1, 4, 1, 0, 1, 4, 5], [(64, 0), (65, 1), (68, 2)], [52, 56, 59], seed=3)
# Calm/viral: lighter, 108 BPM, C minor -> Eb major, no ticking
build("vok_light", 108, [[48, 51, 55], [44, 48, 51], [51, 55, 58], [46, 50, 53]],
      [0, 7, 12, 7, 3, 7, 12, 7], [(67, 0), (70, 1), (74, 2)], [51, 55, 58], seed=4, intensity=0.7, ticks=False)
print("done", sorted(p.name for p in OUT.glob("*.mp3")))
