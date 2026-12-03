"""Make VOK's own background beds for reels (original, no copyright).
python tools/make_music.py  -> assets/music/vok_news_*.mp3"""
import subprocess, wave
from pathlib import Path
import numpy as np

SR = 44100
OUT = Path(__file__).resolve().parent.parent / "assets" / "music"
OUT.mkdir(parents=True, exist_ok=True)


def note(f):  # midi -> Hz
    return 440 * 2 ** ((f - 69) / 12)


def env(n, a=0.01, r=0.2):
    e = np.ones(n); ai = int(a * SR); ri = int(r * SR)
    e[:ai] = np.linspace(0, 1, ai); e[-ri:] *= np.linspace(1, 0, ri); return e


def pad(freqs, dur):
    t = np.arange(int(dur * SR)) / SR
    s = sum(np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 1.003 * t) + 0.25 * np.sin(2 * np.pi * 2 * f * t)
            for f in freqs)
    return s / len(freqs) * env(len(t), 0.4, 0.6)


def kick(dur=0.35):
    t = np.arange(int(dur * SR)) / SR
    f = 110 * np.exp(-t * 18) + 45
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)


def tick(dur=0.05):
    n = int(dur * SR); return np.random.randn(n) * np.exp(-np.arange(n) / SR * 90) * 0.25


def pulse(freq, dur):
    t = np.arange(int(dur * SR)) / SR
    return np.sign(np.sin(2 * np.pi * freq * t)) * 0.15 * np.exp(-t * 14)


def track(name, bpm, chords, bass_oct=36, seconds=16, seed=1):
    np.random.seed(seed)
    beat = 60 / bpm; n = int(seconds * SR); mix = np.zeros(n + SR)
    bars = int(seconds / (beat * 4)) + 1
    for b in range(bars):
        ch = chords[b % len(chords)]
        start = int(b * 4 * beat * SR)
        p = pad([note(c) for c in ch], beat * 4) * 0.22
        mix[start:start + len(p)] += p[: len(mix) - start]
        for q in range(4):
            s = int((b * 4 + q) * beat * SR)
            if s >= n: break
            k = kick() * (0.9 if q in (0, 2) else 0.45); mix[s:s + len(k)] += k[: len(mix) - s]
            for h in range(2):
                hs = s + int(h * beat / 2 * SR); tk = tick(); mix[hs:hs + len(tk)] += tk[: len(mix) - hs]
            for e in range(2):     # driving 8th-note bass pulse ("news ticker" feel)
                es = s + int(e * beat / 2 * SR); bp = pulse(note(ch[0] - 12 if ch[0] > bass_oct + 12 else ch[0]), beat / 2)
                mix[es:es + len(bp)] += bp[: len(mix) - es]
    mix = mix[:n]
    mix *= env(n, 0.3, 1.2)
    mix = mix / np.max(np.abs(mix)) * 0.85
    wav = OUT / f"{name}.wav"
    with wave.open(str(wav), "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-ac", "2", "-b:a", "160k",
                    str(OUT / f"{name}.mp3")], check=True)
    wav.unlink()


# A minor news bed, D minor tension bed, C minor steady bed
track("vok_news_1", 112, [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]], seed=1)
track("vok_news_2", 100, [[50, 53, 57], [46, 50, 53], [48, 51, 55], [45, 49, 52]], seed=2)
track("vok_news_3", 120, [[48, 51, 55], [44, 48, 51], [46, 50, 53], [43, 47, 50]], seed=3)
print("done", sorted(p.name for p in OUT.glob("*.mp3")))
