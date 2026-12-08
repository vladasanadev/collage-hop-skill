"""Original, barely-there music bed for collage-hop reels: synthesized here from scratch (no samples, no
third-party recordings), so it is always safe to bake into a reel posted through the dashboard.

    python music_bed.py OUT.wav SECONDS [--mood prism|citrine] [--seed 3]

prism   : 80 BPM, Dmaj9 - Bm9 - Gmaj9 - A6sus, celesta 8th-note arpeggios, soft FM e-piano, airy string pad,
          round sub. Glassy and light, made for crystal / tech / iridescent palettes.
citrine : 76 BPM, Fmaj9 - Dm9 - Bbmaj9 - C6sus, warmer e-piano lead, same pad. For warm amber palettes.
It is meant to sit ~23 LU under the voice (collage_hop.mix does that), so it reads as air, not as a song.
"""
import sys
import wave

import numpy as np

SR = 48000


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def tvec(dur):
    return np.arange(int(dur * SR)) / SR


def celesta(f, dur=2.2):
    t = tvec(dur)
    s = (np.sin(2 * np.pi * f * t) * np.exp(-t * 2.6)
         + 0.28 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 5)
         + 0.08 * np.sin(2 * np.pi * 3.01 * f * t) * np.exp(-t * 9))
    return s * np.minimum(1, t / 0.004)


def epiano(f, dur):
    dur = max(dur, 0.25) + 0.6
    t = tvec(dur)
    idx = 1.1 * np.exp(-t * 3.0)
    s = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * t))
    env = np.minimum(1, t / 0.006) * np.exp(-t * 0.9) * np.clip((dur - t) / 0.5, 0, 1)
    return s * env


def pad(f, dur, rng, attack=0.9, release=1.2):
    full = dur + release
    t = tvec(full)
    s = np.zeros_like(t)
    for det in (-0.004, 0.0, 0.0045):
        ph = rng.uniform(0, 2 * np.pi)
        phase = 2 * np.pi * f * (1 + det) * t + ph
        for h in range(1, 6):
            s += np.sin(h * phase) / (h * h)
    env = np.minimum(1, t / attack) * np.clip((full - t) / release, 0, 1)
    return s * env / 4


def sub(f, dur):
    t = tvec(dur + 0.3)
    return np.sin(2 * np.pi * f * t) * np.minimum(1, t / 0.02) * np.exp(-t * 0.8) * np.clip((dur + 0.3 - t) / 0.3, 0, 1)


def fft_lowpass(x, hi):
    X = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(len(x), 1 / SR)[:, None]
    return np.fft.irfft(X / (1 + (f / hi) ** 4), n=len(x), axis=0)


def reverb(x, rng, secs=2.4, wet=0.32):
    n = int(secs * SR)
    t = np.arange(n) / SR
    ir = rng.standard_normal((n, 2)) * np.exp(-t * 6.9 / secs)[:, None]
    ir = fft_lowpass(ir, 6000)
    ir /= np.sqrt((ir ** 2).sum(axis=0))
    m = len(x) + n
    y = np.fft.irfft(np.fft.rfft(x, m, axis=0) * np.fft.rfft(ir, m, axis=0), m, axis=0)[: len(x)]
    return x + wet * y


MOODS = {
    "prism": dict(bpm=80, chords=[[50, 54, 57, 61, 64], [47, 50, 54, 57, 61], [43, 47, 50, 54, 57], [45, 47, 52, 54, 57]],
                  lead="celesta", lead_oct=24),
    "citrine": dict(bpm=76, chords=[[53, 57, 60, 64, 67], [50, 53, 57, 60, 64], [46, 50, 53, 57, 60], [48, 50, 55, 57, 60]],
                    lead="epiano", lead_oct=12),
}


def bed(seconds, mood="prism", seed=3):
    rng = np.random.default_rng(seed)
    md = MOODS[mood]
    beat = 60 / md["bpm"]
    bar = 4 * beat
    n = int((seconds + 3) * SR)
    x = np.zeros((n, 2))

    def add(sig, at, gain, pan=0.0):
        i = int(at * SR)
        if i >= n:
            return
        sig = sig[: n - i] * gain
        x[i:i + len(sig), 0] += sig * np.sqrt((1 - pan) / 2)
        x[i:i + len(sig), 1] += sig * np.sqrt((1 + pan) / 2)

    b = 0
    while b * bar < seconds + 1:
        ch = md["chords"][b % 4]
        t0 = b * bar
        add(sub(hz(ch[0] - 12), bar * 0.95), t0, 0.22)
        for k, m in enumerate(ch[1:]):
            add(pad(hz(m), bar, rng), t0, 0.07, pan=-0.5 + k * 0.33)
        for hit in (0, 2.5):
            for m in ch[1:4]:
                add(epiano(hz(m + 12), beat * 1.2), t0 + hit * beat, 0.05, pan=0.15)
        tones = [m + md["lead_oct"] for m in ch[1:]]
        order = [0, 2, 1, 3, 2, 4 % len(tones), 1, 3]
        for k in range(8):
            if rng.random() < 0.18:
                continue
            m = tones[order[k] % len(tones)]
            snd = celesta(hz(m)) if md["lead"] == "celesta" else epiano(hz(m), beat * 0.6)
            add(snd, t0 + k * beat / 2 + rng.uniform(-0.008, 0.008), 0.05 + 0.02 * rng.random(), pan=rng.uniform(-0.6, 0.6))
        b += 1
    x = fft_lowpass(x, 9000)
    x = reverb(x, rng)
    x = x[: int(seconds * SR)]
    fi, fo = int(1.2 * SR), int(2.0 * SR)
    x[:fi] *= np.linspace(0, 1, fi)[:, None]
    x[-fo:] *= np.linspace(1, 0, fo)[:, None] ** 1.5
    x -= x.mean(axis=0)
    x *= 0.5 / max(1e-9, np.abs(x).max())
    return x


def write(x, path):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    args = sys.argv[1:]
    mood = args[args.index("--mood") + 1] if "--mood" in args else "prism"
    seed = int(args[args.index("--seed") + 1]) if "--seed" in args else 3
    write(bed(float(args[1]), mood, seed), args[0])
    print(args[0])
