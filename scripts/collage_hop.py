"""collage_hop: the "hopping face over mood-board collages" edit.

Her talking head hops between spots of a full-screen 6-piece collage, landing on spoken words. It is a cut-out of
her body (face + torso, no background; Apple Vision person masks), sitting on a tile seam and popping in on each hop.
A plain square window of her footage is used for a few hook shots. The collage hard-cuts to the next one on every
new topic, with a gentle click. One-word captions in her yellow-captions style (Helvetica Neue Bold, #FAF68C, tight
tracking, never rounded) sit on the darkest spot near her. Big wide-caps hook words sit over a big window at the
start (and, optionally, for the punchline). A matching, barely-there music track runs underneath.

Library use (run with reel-studio's Python: ~/.claude/skills/reel-studio/reel run build.py):

    sys.path.insert(0, str(Path.home() / ".claude/skills/collage-hop/scripts"))
    import collage_hop as ch
    cut = ch.Cut(VIDEO, [(0.0, 2.92), (3.12, 8.14), ...], wav=VOICE_WAV)      # kept source spans, refined to silences
    words = cut.map_words(ch.load_words(TRANSCRIPT), fixes={"crocs": "rocks"})
    ch.build_collage("hero", [tile, ...], OUT / "c3.png", palette="prism")
    ...see examples/quartz_build.py for the full pipeline.
"""
import json
import math
import os
import random
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFont

sys.path.insert(0, str(Path.home() / ".claude/skills/reel-studio/scripts"))
from common import ffmpeg_exe  # noqa: E402  (reel-studio's bundled ffmpeg)

FF = ffmpeg_exe()
FACE_TOOL = Path.home() / ".claude/skills/reel-studio/scripts/face_center"
SFX_DIR = Path(os.environ.get("REEL_SFX_DIR", str(Path.home() / "Downloads/Whimsical Sound Effects")))

W, H, FPS, SR = 1080, 1920, 30, 48000
# Instagram covers the top ~220 px and the bottom ~440 px; windows and words stay inside this box.
SAFE = dict(x0=36, x1=1044, y0=236, y1=1478)

SFNS = "/System/Library/Fonts/SFNS.ttf"
# Captions use her yellow-captions skill (Helvetica Neue Bold, #FAF68C). Never a rounded font: a global rule of hers.
sys.path.insert(0, str(Path.home() / ".claude/skills/yellow-captions/scripts"))
import yellow_captions as yc  # noqa: E402
CAPTION_SIZE = 84            # px on 1080 wide: her yellow-captions base is 51; she wants them bigger here
HALO_AT, HALO_PAD = 0.38, 40 # placement score above which a word gets a soft dark halo (no dark spot near her)


def run(*args):
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", *map(str, args)], check=True)


def warn(msg):
    print(f"  ! {msg}", file=sys.stderr)


# ===================================================================== palettes
# One palette per reel. Every new collage tile is generated/graded inside it; hook words and captions take
# their colours from it. Her own collages are used as she made them (flag any that break the palette).
PALETTES = {
    "prism": dict(
        about="clear quartz, polished chrome, iridescent pastel pink / lilac / aqua with a hint of gold, "
              "on deep black and pearl white",
        prompt_dark="Palette strictly: deep black background, clear crystal, polished chrome silver, and soft "
                    "iridescent rainbow light in pastel pink, lilac and aqua with a hint of gold. High-end editorial "
                    "still-life photography, crisp studio light, prism light leaks, ultra sharp, magazine quality. "
                    "No text, no logos, no watermark.",
        prompt_light="Soft pearl-white seamless backdrop. Palette strictly: pearl white, clear crystal, polished "
                     "chrome silver, and soft iridescent rainbow light in pastel pink, lilac and aqua with a hint of "
                     "gold. High-end editorial still-life photography, crisp studio light, ultra sharp, magazine "
                     "quality. No text, no logos, no watermark.",
        hook=["#FFFFFF", "#FFC4EE", "#A8F2FF", "#F4FF86"],   # white, pastel pink, aqua, lemon (cycled per chunk)
        caption="#FAF68C",                                   # her yellow-captions yellow
        tint=((255, 190, 236), (160, 236, 255)),             # soft-light gradient laid over graded real photos
        shadow=(14, 10, 22),                                  # lifted lilac-black
    ),
    "citrine": dict(
        about="amber, honey, citrine and clear quartz on black and warm cream",
        prompt_dark="Palette strictly: deep black background, clear quartz, warm amber, honey and citrine light, "
                    "a touch of brushed gold. High-end editorial still-life photography, crisp studio light, ultra "
                    "sharp, magazine quality. No text, no logos, no watermark.",
        prompt_light="Warm cream seamless backdrop. Palette strictly: cream, clear quartz, warm amber, honey and "
                     "citrine, a touch of brushed gold. High-end editorial still-life photography, ultra sharp, "
                     "magazine quality. No text, no logos, no watermark.",
        hook=["#FFFFFF", "#FFD27A", "#FFF3D6", "#FF9E5E"],
        caption="#FAF68C",
        tint=((255, 200, 120), (255, 240, 210)),
        shadow=(18, 12, 6),
    ),
}


def hexrgb(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


# ===================================================================== collages
# Six pieces, edge to edge, no gutters (the reference's look). Rects are (x, y, w, h) on 1080x1920.
LAYOUTS = {
    "grid": [(0, 0, 540, 640), (540, 0, 540, 640), (0, 640, 540, 640), (540, 640, 540, 640),
             (0, 1280, 540, 640), (540, 1280, 540, 640)],
    "hero": [(0, 0, 1080, 640), (0, 640, 540, 640), (540, 640, 540, 640),
             (0, 1280, 360, 640), (360, 1280, 360, 640), (720, 1280, 360, 640)],
    "stagger": [(0, 0, 540, 560), (540, 0, 540, 760), (0, 560, 540, 760), (540, 760, 540, 600),
                (0, 1320, 540, 600), (540, 1360, 540, 560)],
    "tower": [(0, 0, 540, 1280), (540, 0, 540, 640), (540, 640, 540, 640),
              (0, 1280, 360, 640), (360, 1280, 360, 640), (720, 1280, 360, 640)],
    # Bento (her pick, 2026-12-08: "don't make all squares the same size, a bit messy on purpose"): six pieces of
    # very different sizes whose seams never line up across columns. Still edge to edge, no gutters.
    "bento1": [(0, 0, 640, 1150), (640, 0, 440, 520), (640, 520, 440, 630),
               (0, 1150, 420, 770), (420, 1150, 660, 330), (420, 1480, 660, 440)],
    "bento2": [(0, 0, 460, 700), (0, 700, 460, 560), (0, 1260, 460, 660),
               (460, 0, 620, 980), (460, 980, 620, 520), (460, 1500, 620, 420)],
    "bento3": [(0, 0, 380, 560), (380, 0, 700, 560), (0, 560, 720, 900),
               (720, 560, 360, 1360), (0, 1460, 300, 460), (300, 1460, 420, 460)],
    "bento4": [(0, 0, 400, 760), (0, 760, 400, 580), (400, 0, 680, 460),
               (400, 460, 680, 880), (0, 1340, 620, 580), (620, 1340, 460, 580)],
}
for _k in [k for k in LAYOUTS if k.startswith("bento")]:            # mirrored versions: bento1m ... bento4m
    LAYOUTS[_k + "m"] = [(W - x - w, y, w, h) for x, y, w, h in LAYOUTS[_k]]


def tile(src, focus=(0.5, 0.5), zoom=1.0, grade=False, flip=False):
    """One collage piece. focus = point of the image (0..1) kept in view; grade=True pulls a real photo into
    the palette (use it on stock/location photos, never on her own collages or the generated tiles); pass a number
    (e.g. 1.6) for photos that are far off-palette."""
    return dict(src=str(src), focus=focus, zoom=zoom, grade=grade, flip=flip)


def cover(im, w, h, focus=(0.5, 0.5), zoom=1.0, name=""):
    """Cover-crop to w x h around focus with Lanczos. Warns on any upscale (quality must never drop)."""
    iw, ih = im.size
    s = max(w / iw, h / ih) * zoom
    if s > 1.02:
        warn(f"{name}: upscaled {s:.2f}x into a {w}x{h} slot; find a bigger source")
    cw, ch_ = min(w / s, iw), min(h / s, ih)            # (float rounding can overshoot the source by a hair)
    x0 = min(max(focus[0] * iw - cw / 2, 0), iw - cw)
    y0 = min(max(focus[1] * ih - ch_ / 2, 0), ih - ch_)
    return im.resize((w, h), Image.LANCZOS, box=(x0, y0, x0 + cw, y0 + ch_))


def grade(im, palette="prism", k=1.0):
    """Pull a real photo into the palette: calmer saturation, lifted tinted blacks, a soft iridescent wash."""
    pal = PALETTES[palette]
    im = ImageEnhance.Color(im.convert("RGB")).enhance(1 - 0.22 * k)
    a = np.asarray(im).astype(np.float32) / 255
    sh = np.array(pal["shadow"], np.float32) / 255
    a = sh + a * (1 - sh * 0.9)                                     # lift + tint the blacks
    hh, ww = a.shape[:2]
    gx = np.linspace(0, 1, ww)[None, :, None]
    gy = np.linspace(0, 1, hh)[:, None, None]
    g = np.clip(0.55 * gx + 0.45 * gy, 0, 1)
    t1, t2 = (np.array(c, np.float32) / 255 for c in pal["tint"])
    ov = t1 * (1 - g) + t2 * g
    soft = np.where(ov < 0.5, 2 * a * ov + a * a * (1 - 2 * ov), 2 * a * (1 - ov) + np.sqrt(a) * (2 * ov - 1))
    a = a + (soft - a) * 0.28 * k
    a = np.clip((a - 0.5) * 1.04 + 0.5, 0, 1)
    return Image.fromarray((a * 255 + 0.5).astype(np.uint8))


def build_collage(layout, tiles, out, palette="prism"):
    rects = LAYOUTS[layout] if isinstance(layout, str) else layout
    if len(rects) != len(tiles):
        raise ValueError(f"{layout}: {len(rects)} slots, {len(tiles)} tiles")
    canvas = Image.new("RGB", (W, H), (0, 0, 0))
    for (x, y, w, h), t in zip(rects, tiles):
        im = Image.open(t["src"]).convert("RGB")
        if t.get("flip"):
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        if t.get("grade"):
            im = grade(im, palette, k=float(t["grade"]))          # grade=True -> 1.0, or a strength like 1.6
        canvas.paste(cover(im, w, h, t.get("focus", (0.5, 0.5)), t.get("zoom", 1.0), Path(t["src"]).name), (x, y))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    return str(out)


def collage_from_image(src, out):
    """Her ready-made collage (e.g. a 2x3 screenshot) fitted to 1080x1920 untouched apart from the cover-crop."""
    im = Image.open(src).convert("RGB")
    cover(im, W, H, name=Path(src).name).save(out)
    return str(out)


def cells(src, cols=2, rows=3, inset=6, out_dir=None):
    """Cut a ready-made grid collage into its pieces (to reuse them in a recap collage)."""
    im = Image.open(src).convert("RGB")
    out_dir = Path(out_dir or Path(src).with_suffix(""))
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for r in range(rows):
        for c in range(cols):
            box = (c * im.width // cols + inset, r * im.height // rows + inset,
                   (c + 1) * im.width // cols - inset, (r + 1) * im.height // rows - inset)
            p = out_dir / f"cell_{r}{c}.png"
            im.crop(box).save(p)
            paths.append(str(p))
    return paths


def contact_sheet(pngs, out, w=270):
    ims = [Image.open(p).convert("RGB") for p in pngs]
    h = int(w * H / W)
    sheet = Image.new("RGB", (w * len(ims) + 8 * (len(ims) - 1), h), "white")
    for i, im in enumerate(ims):
        sheet.paste(im.resize((w, h), Image.LANCZOS), (i * (w + 8), 0))
    sheet.save(out, quality=88)
    return out


# ===================================================================== face tracking
def face_track(video, cache, fps=5):
    """Face centre and height (full-res source px) every 1/fps s, via Apple Vision (reel-studio's face_center).
    Cached in `cache` (json). Returns dict of numpy arrays t, cx, cy, fh (gaps interpolated, then smoothed)."""
    cache = Path(cache)
    if cache.exists():
        d = json.loads(cache.read_text())
    else:
        tmp = cache.with_suffix("")
        tmp.mkdir(parents=True, exist_ok=True)
        run("-i", video, "-vf", f"fps={fps},scale=540:-2", str(tmp / "f%05d.png"))
        rows = subprocess.run([str(FACE_TOOL), str(tmp)], check=True, capture_output=True, text=True).stdout.split("\n")
        d = dict(t=[], cx=[], cy=[], fh=[])
        for line in rows:
            p = line.split()
            if len(p) < 4 or p[1] == "none":
                continue
            i = int(re.search(r"(\d+)", p[0]).group(1)) - 1
            d["t"].append((i + 0.5) / fps)
            for k, v in zip(("cx", "cy", "fh"), p[1:4]):
                d[k].append(int(v) * 2)      # frames were analysed at half size
        cache.write_text(json.dumps(d))
        for f in tmp.glob("*.png"):
            f.unlink()
        tmp.rmdir()
    out = {k: np.array(v, np.float32) for k, v in d.items()}
    for k in ("cx", "cy", "fh"):            # median 5 then moving average 7 (~1.4 s): follows her, never jitters
        x = out[k]
        med = np.array([np.median(x[max(0, i - 2):i + 3]) for i in range(len(x))])
        ker = np.ones(7) / 7
        out[k] = np.convolve(np.pad(med, 3, mode="edge"), ker, mode="valid")
    return out


def face_at(track, ts):
    return tuple(float(np.interp(ts, track["t"], track[k])) for k in ("cx", "cy", "fh"))


# ===================================================================== the cut (kept spans of her talking head)
def _wav_mono(path):
    with wave.open(str(path)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        return a.reshape(-1, w.getnchannels()).mean(axis=1), w.getframerate()


class Cut:
    """Kept spans (source seconds) of her take, joined butt to butt. Span edges are snapped to the quietest
    10 ms within +-snap s (cut on silence) and then to whole frames, so picture and voice stay frame-exact.
    Every join is a splice: the window always hops on a splice, so the jump cut is never seen.
    speed > 1 plays her faster (1.1 is her safe pick): output frame i shows cut frame floor(i * speed), so frames
    are dropped evenly (never blended), and the voice is time-stretched by the same factor (pitch kept)."""

    def __init__(self, video, spans, wav=None, snap=0.12, speed=1.0):
        self.video = str(video)
        self.speed = float(speed)
        if wav:
            a, sr = _wav_mono(wav)
            hop = sr // 100
            db = 20 * np.log10(np.sqrt(np.convolve(a ** 2, np.ones(hop) / hop, mode="same")[::hop]) + 1e-9)

            def quiet(t):
                i0, i1 = max(0, int((t - snap) * 100)), min(len(db) - 1, int((t + snap) * 100))
                return (i0 + int(np.argmin(db[i0:i1 + 1]))) / 100 if i1 > i0 else t
            spans = [(quiet(s0) if s0 > 0.05 else s0, quiet(s1)) for s0, s1 in spans]
        self.segs = []          # (src_f0, n_frames, out_f0)
        of = 0
        for s0, s1 in spans:
            f0, f1 = round(s0 * FPS), round(s1 * FPS)
            self.segs.append((f0, f1 - f0, of))
            of += f1 - f0
        self.cframes = of                                   # length of the cut at 1x, in frames
        self.frames = int(of / self.speed)                  # output frames
        self.dur = self.frames / FPS
        self.splices = [o / self.speed / FPS for _, _, o in self.segs[1:]]

    def src_frame(self, i):
        """Source frame shown on output frame i."""
        c = min(int(i * self.speed + 1e-6), self.cframes - 1)
        for f0, n, o in self.segs:
            if o <= c < o + n:
                return f0 + c - o
        f0, n, o = self.segs[-1]
        return f0 + n - 1

    def src(self, t_out):
        return self.src_frame(int(round(t_out * FPS))) / FPS

    def out(self, t_src):
        """Output time of a source time, or None if that moment was cut."""
        f = t_src * FPS
        for f0, n, o in self.segs:
            if f0 - 0.5 <= f <= f0 + n + 0.5:
                return (o / FPS + (f - f0) / FPS) / self.speed
        return None

    def map_words(self, words, fixes=None):
        fixes = fixes or {}
        out = []
        for w in words:
            a, b = self.out(w["s"]), self.out(w["e"])
            if a is None or b is None:
                continue
            txt = w["w"].strip()
            key = re.sub(r"[^\w'-]", "", txt.lower())
            out.append(dict(w=fixes.get(key, txt), s=a, e=b, src=w["s"]))
        merged = []
        for w in out:                          # whisper splits "mirror -like": glue suffixes back on
            if merged and w["w"].startswith("-"):
                merged[-1]["w"] += w["w"]
                merged[-1]["e"] = w["e"]
            else:
                merged.append(w)
        return merged

    def voice(self, src_wav, out_wav, fade_ms=6):
        """Her voice for the cut, sample-exact to the picture, with tiny fades at each splice (no clicks)."""
        with wave.open(str(src_wav)) as w:
            sr, ch = w.getframerate(), w.getnchannels()
            a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32).reshape(-1, ch)
        parts = []
        nf = int(sr * fade_ms / 1000)
        for f0, n, _ in self.segs:
            p = a[int(f0 * sr / FPS): int(f0 * sr / FPS) + int(round(n * sr / FPS))].copy()
            ramp = np.linspace(0, 1, nf)[:, None]
            p[:nf] *= ramp
            p[-nf:] *= ramp[::-1]
            parts.append(p)
        y = np.concatenate(parts)
        raw = Path(out_wav).with_name(Path(out_wav).stem + "_1x.wav") if self.speed != 1 else Path(out_wav)
        with wave.open(str(raw), "wb") as w:
            w.setnchannels(ch)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(np.clip(y, -32768, 32767).astype("<i2").tobytes())
        if self.speed != 1:                                 # pitch-preserving time stretch, same factor as picture
            run("-i", raw, "-af", f"atempo={self.speed}", "-c:a", "pcm_s16le", out_wav)
        return out_wav


def load_words(transcript_json, t0=None, t1=None, offset=0.0):
    """Words from `reel transcribe` json ({segments:[{words:[{w,s,e}]}]}), optionally a source-time window."""
    d = json.loads(Path(transcript_json).read_text())
    ws = []
    for seg in d["segments"]:
        for w in seg["words"]:
            s, e = w["s"] + offset, w["e"] + offset
            if (t0 is None or s >= t0) and (t1 is None or e <= t1):
                ws.append(dict(w=w["w"], s=s, e=e))
    return ws


# ===================================================================== timeline: sections, hops, words
class Section:
    def __init__(self, t0, t1, collage, layout=None, big=None):
        """big = output windows where she is big and still for hook / punchline words: (t0, t1) for the big square
        window, or (t0, t1, kind, size) with kind "box" (square window of her footage) or "cut" (her cut-out),
        size "L" or "XL". Each big shot starts with a hop, so alternating box / cut makes the hook move."""
        self.t0, self.t1, self.collage, self.layout = t0, t1, collage, layout
        self.big = [tuple(b) + (("box", "L") if len(b) == 2 else ()) for b in (big or [])]


WIN_SIZES = {"S": (330, 400), "M": (392, 472), "L": (760, 900)}          # square window (her footage, no border)
# Her cut-out is a crop box of the source (full width, from just above her head to mid-chest: see cut_box) shown
# at these widths. Height follows the box's aspect. Bigger sizes read well because there's no background.
CUT_W = {"S": 440, "M": 540, "L": 680, "XL": 900}
CUT_WEIGHTS = (("S", 0.30), ("M", 0.38), ("L", 0.22), ("XL", 0.10))
CUT_FACE = dict(head=0.07, face=0.365, chin=0.51, chest=0.80)          # where she sits inside the box (fractions)
POP = (0.86, 0.97, 1.03, 1.0)                                           # cut-out scale on the first frames of a hop


def cut_box(track, src_w=1080, src_h=1920):
    """Source crop for her cut-out, fixed for the whole video so she moves naturally inside it: full frame width,
    from 1.25 face heights above her face centre, 3.4 face heights tall (head, shoulders, hands, phone)."""
    cy, fh = float(np.median(track["cy"])), float(np.median(track["fh"]))
    h = min(src_h, 3.4 * fh)
    y0 = min(max(cy - 1.25 * fh, 0), src_h - h)
    return (0, int(y0), src_w, int(h))


def _slots(rects, w, h, inset=0):
    xs, ys = set(), set()
    for x, y, tw, th in rects:
        for v in (x + inset, x + tw - w - inset, x + tw / 2 - w / 2, x - w / 2):
            xs.add(int(v))
        for v in (y + inset, y + th - h - inset, y + th / 2 - h / 2, y - h / 2):
            ys.add(int(v))
    out = [(x, y) for x in xs for y in ys
           if SAFE["x0"] <= x and x + w <= SAFE["x1"] and SAFE["y0"] <= y and y + h <= SAFE["y1"]]
    return sorted(set(out))


def _cut_slots(rects, w, h):
    """Cut-out spots: she stands on a tile seam (box bottom on a tile's bottom or middle, or on the frame bottom),
    centred on a tile or on a vertical seam. Her head and chin stay inside the safe zone; the transparent sides of
    the box may hang outside it."""
    xs, bottoms = set(), {H}
    for x, y, tw, th in rects:
        for c in (x + tw / 2, x, x + tw):
            xs.add(int(c - w / 2))
        bottoms |= {y + th, y + th // 2}
    out = []
    for x in xs:
        if x < SAFE["x0"] - 0.14 * w or x + w > SAFE["x1"] + 0.14 * w:
            continue
        for b in bottoms:
            y = int(b - h)
            if y + CUT_FACE["head"] * h >= SAFE["y0"] and y + CUT_FACE["chin"] * h <= SAFE["y1"] - 30 and b <= H:
                out.append((x, y))
    return sorted(set(out))


def _big_rect(kind, size, aspect, rects=(), pos="C"):
    """Big hook / punchline shot. pos "L" / "C" / "R" slides a cut-out across at the same size (a hop with no size
    jump, e.g. to hide a splice inside the hook)."""
    if kind == "box":
        w, h = WIN_SIZES["L"]
        return (W - w) // 2, 330, w, h
    w = {"L": 760, "XL": 900}[size]
    h = int(w / aspect)
    x = {"L": int(SAFE["x0"] - 0.10 * w), "C": (W - w) // 2, "R": int(SAFE["x1"] + 0.10 * w - w)}[pos]
    seams = [y + th for _, y, _, th in rects if 1100 <= y + th <= 1480]   # stand on the seam nearest y=1280
    b = min(seams, key=lambda v: abs(v - 1280)) if seams else 1280
    return x, b - h, w, h


def plan_hops(sections, words, splices, seed=11, min_gap=0.62, max_gap=1.3, kind="cut", aspect=0.9):
    """Window positions over time: [(t, x, y, w, h, kind, big)]. Hops land on word starts every ~0.6-1.3 s, always on
    a section change, on every splice and on every big shot, never twice on the same spot, far enough to read as a
    hop. kind "cut" = her cut-out (sizes S..XL, standing on seams), "box" = the square window. aspect = cut box w/h."""
    rng = random.Random(seed)
    hops = []
    for sec in sections:
        rects = LAYOUTS[sec.layout] if isinstance(sec.layout, str) else (sec.layout or LAYOUTS["grid"])
        forced = sorted({sec.t0} | {s for s in splices if sec.t0 < s < sec.t1 - 0.2}
                        | {b[0] for b in sec.big} | {b[1] for b in sec.big if b[1] < sec.t1 - 0.3})
        starts = [w["s"] for w in words if sec.t0 + 0.05 < w["s"] < sec.t1 - 0.25]
        times, last = [], None
        for t in sorted(set(forced) | set(starts)):
            if t in forced:
                if times and t - times[-1] < 0.3:
                    times[-1] = t
                else:
                    times.append(t)
                last = t
            elif last is None or t - last >= min_gap:
                nxt_forced = min([f for f in forced if f > t] or [1e9])
                if nxt_forced - t >= 0.45:
                    times.append(t)
                    last = t
        filled = []                                     # fill long silences
        for i, t in enumerate(times):
            filled.append(t)
            nxt = times[i + 1] if i + 1 < len(times) else sec.t1
            while nxt - filled[-1] > max_gap * 1.6:
                filled.append(filled[-1] + max_gap)
        prev = hops[-1] if hops else None
        xl_used = False
        for t in filled:
            big = next((b for b in sec.big if b[0] - 1e-3 <= t < b[1]), None)
            if big:
                k = big[2]
                x, y, w, h = _big_rect(k, big[3], aspect, rects, big[4] if len(big) > 4 else "C")
            else:
                k = kind
                for _ in range(8):
                    if k == "box":
                        w, h = WIN_SIZES["S" if rng.random() < 0.6 else "M"]
                        slots = _slots(rects, w, h)
                    else:
                        r, acc = rng.random(), 0.0
                        for size, p in CUT_WEIGHTS:
                            acc += p
                            if r < acc:
                                break
                        if size == "XL" and xl_used:
                            size = "M"
                        if prev and prev[3] == CUT_W[size]:          # never the same size twice in a row
                            size = {"S": "M", "M": "L", "L": "S", "XL": "M"}[size]
                        w = CUT_W[size]
                        h = int(w / aspect)
                        slots = _cut_slots(rects, w, h)
                    if slots:
                        break
                if prev:
                    pc = (prev[1] + prev[3] / 2, prev[2] + prev[4] / 2)
                    far = [s for s in slots if math.hypot(s[0] + w / 2 - pc[0], s[1] + h / 2 - pc[1]) > 300]
                    slots = far or slots
                x, y = rng.choice(slots)
                xl_used |= w == CUT_W["XL"]
            hop = (t, x, y, w, h, k, bool(big))                # last field: a big (still, no-pop) shot
            hops.append(hop)
            prev = hop
    return hops


def window_at(hops, t):
    cur = hops[0]
    for h in hops:
        if h[0] <= t + 1e-6:
            cur = h
        else:
            break
    return cur


# ===================================================================== type
def sf_expanded(size, weight=900, width=150):
    f = ImageFont.truetype(SFNS, size)
    f.set_variation_by_axes([width, 96, 400, weight])
    return f


def big_words(text, color, max_w=960, size=150, min_size=86):
    """Hook / punchline chunk: SF Pro Expanded Black caps, no outline, no shadow, 1-2 lines centred."""
    text = text.upper()
    words = text.split()
    while True:
        f = sf_expanded(size)
        d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
        lines, cur = [], ""
        for wd in words:
            trial = (cur + " " + wd).strip()
            if cur and d.textlength(trial, font=f) > max_w:
                lines.append(cur)
                cur = wd
            else:
                cur = trial
        lines.append(cur)
        widest = max(d.textlength(l, font=f) for l in lines)
        if (widest <= max_w and len(lines) <= 2) or size <= min_size:
            break
        size -= 6
    lh = int(size * 0.98)
    img = Image.new("RGBA", (int(widest) + 20, lh * len(lines) + int(size * 0.3)), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    for i, l in enumerate(lines):
        lw = dr.textlength(l, font=f)
        dr.text(((img.width - lw) / 2, i * lh), l, font=f, fill=color)
    return img.crop(img.getbbox())


def caption_word(word, size=CAPTION_SIZE, max_w=900):
    """One-word caption in her yellow-captions style: Helvetica Neue Bold, pale yellow #FAF68C, tight tracking,
    a barely-there bloom, lowercase. No outline, no box, and never a rounded font (her global rule)."""
    word = re.sub(r"[^\w'’-]", "", word.lower())
    im = yc.render_part(word, "C", size)
    ix0, _, ix1, _ = im.info["ink"]
    if ix1 - ix0 > max_w:
        return caption_word(word, int(size * max_w / (ix1 - ix0)), max_w)
    im.info["size"] = size
    return im


def caption_track(words, quiet=(), hold=0.9, tail=0.22):
    """[(t0, t1, word)] one word at a time; nothing during `quiet` windows (hook/punchline big words)."""
    out = []
    for i, w in enumerate(words):
        if any(a - 1e-3 <= w["s"] < b for a, b in quiet):
            continue
        nxt = words[i + 1]["s"] if i + 1 < len(words) else 1e9
        end = nxt if nxt - w["e"] < 0.35 else w["e"] + tail     # flowing speech: word stays until the next one
        end = min(end, w["s"] + max(hold, w["e"] - w["s"] + tail))
        out.append((w["s"], max(end, w["s"] + 0.12), w["w"]))
    return out


# ===================================================================== her cut-out
VCUT = Path.home() / ".claude/skills/reel-studio/bin/vcut"


def cutout_masks(cut, alpha_dir, margin=2, workers=6):
    """Apple Vision person mask (her alone: hair-accurate, keeps what she holds close, drops the chair) for every
    kept source frame, saved as full-res L PNGs <alpha_dir>/<frame>.png. About 1 s per frame, 6 at a time; cached."""
    from concurrent.futures import ThreadPoolExecutor
    A = Path(alpha_dir)
    T = A.parent / (A.name + "_work")
    A.mkdir(parents=True, exist_ok=True)
    T.mkdir(exist_ok=True)
    todo = sorted({f0 + k for f0, n, _ in cut.segs for k in range(-margin, n + margin)
                   if f0 + k >= 0 and not (A / f"{f0 + k:05d}.png").exists()})

    def one(f):
        src, rgba = T / f"src_{f:05d}.png", T / f"cut_{f:05d}.png"
        if not src.exists():                            # margin frame past the end of her take
            return
        subprocess.run([str(VCUT), "person", str(src), str(rgba)], check=True, capture_output=True)
        Image.open(rgba).getchannel("A").save(A / f"{f:05d}.png", compress_level=3)
        src.unlink()
        rgba.unlink()

    i = 0
    while i < len(todo):
        lo = todo[i]
        chunk = [f for f in todo[i:i + 90] if f < lo + 90]
        run("-ss", f"{lo / FPS:.4f}", "-i", cut.video, "-frames:v", chunk[-1] - lo + 1, "-vf",
            "scale=in_color_matrix=bt709:in_range=tv:out_range=pc,format=rgb24", "-start_number", lo, T / "src_%05d.png")
        for f in range(lo, chunk[-1] + 1):
            if f not in chunk and (T / f"src_{f:05d}.png").exists():
                (T / f"src_{f:05d}.png").unlink()
        with ThreadPoolExecutor(workers) as ex:
            list(ex.map(one, chunk))
        i += len(chunk)
        print(f"  cut-outs {i}/{len(todo)}", flush=True)
    return A


def _over(canvas, im, x, y):
    """alpha_composite that allows the layer to hang off the canvas."""
    x, y = int(round(x)), int(round(y))
    sx, sy = max(0, -x), max(0, -y)
    ex, ey = min(im.width, canvas.width - x), min(im.height, canvas.height - y)
    if ex > sx and ey > sy:
        canvas.alpha_composite(im.crop((sx, sy, ex, ey)), (x + sx, y + sy))


# ===================================================================== render
def _decoder(video, f0, n):
    return subprocess.Popen([FF, "-hide_banner", "-loglevel", "error", "-ss", f"{f0 / FPS:.4f}", "-i", str(video),
                             "-frames:v", str(n), "-vf",
                             f"fps={FPS},scale=in_color_matrix=bt709:in_range=tv:out_range=pc,format=rgb24",
                             "-f", "rawvideo", "-"], stdout=subprocess.PIPE)


class _Frames:
    """Source frames by index, read forward from one decoder per kept span. Frames a speed-up skips are read and
    dropped (never blended), so every frame shown is a real frame of her camera."""

    def __init__(self, video, segs, size=(1080, 1920)):
        self.video, self.segs, self.size = video, segs, size
        self.dec, self.next, self.end, self.last = None, 0, 0, None

    def get(self, f):
        if self.dec is None or f < self.next - 1 or f >= self.end:
            self._open(f)
        fsize = self.size[0] * self.size[1] * 3
        while self.next <= f:
            buf = self.dec.stdout.read(fsize)
            self.next += 1
            if len(buf) < fsize:
                warn(f"short read at source frame {self.next - 1}; repeating the last frame")
                break
            self.last = Image.frombuffer("RGB", self.size, buf, "raw", "RGB", 0, 1)
        return self.last

    def _open(self, f):
        self.close()
        f0, n, _ = next((s for s in self.segs if s[0] <= f < s[0] + s[1]), (f, 1, 0))
        self.end = f0 + n
        self.dec, self.next = _decoder(self.video, f, self.end - f), f

    def close(self):
        if self.dec:
            self.dec.stdout.close()
            self.dec.wait()
            self.dec = None


def render(out_mp4, cut, sections, hops, captions, bigs, track, palette="prism", tail=0.35,
           face_frac=(0.37, 0.26), crf=14, stills=None, alpha_dir=None, cbox=None, shadow=0.30, zooms=(),
           look=None):
    """Picture only (no audio), 1080x1920 @30 fps, H.264 crf 14 (near-lossless), bt709 tagged.
    captions: [(t0, t1, word)]   bigs: [(t0, t1, text, colour)]   stills: list of output times -> PNGs, no video.
    alpha_dir / cbox: her cut-out masks (cutout_masks) and source crop (cut_box), needed for "cut" hops.
    shadow: opacity of the soft shadow under her cut-out (0 = none).
    look: an extra ffmpeg filter for a variation's grade (e.g. "colorbalance=rs=.03:bs=-.02,eq=saturation=1.06").
    zooms: [(t0, t1, scale)] punch-ins on a word (her "zoom in on BORING"): she eases up to `scale` (about 1.12)
    over ~0.17 s from the seam she stands on, holds, and eases back over 0.1 s."""
    from PIL import ImageFilter
    src_w, src_h = 1080, 1920
    fh_med = float(np.median(track["fh"]))
    coll, cap_cache, big_cache, alpha_cache, anchors = {}, {}, {}, {}, {}
    hop_t = [h[0] for h in hops]

    def collage(path):
        if path not in coll:
            coll[path] = Image.open(path).convert("RGBA")
        return coll[path]

    def cap_img(word):
        if word not in cap_cache:
            cap_cache[word] = caption_word(word)
        return cap_cache[word]

    def big_img(text, color):
        if (text, color) not in big_cache:
            big_cache[(text, color)] = big_words(text, color)
        return big_cache[(text, color)]

    def mask(f):
        if f not in alpha_cache:
            p = Path(alpha_dir) / f"{f:05d}.png"
            if not p.exists():
                return None
            bx, by, bw, bh = cbox
            alpha_cache[f] = np.asarray(Image.open(p).crop((bx, by, bx + bw, by + bh)), np.float32)
            while len(alpha_cache) > 6:                 # oldest first: lines can be reordered (variations)
                alpha_cache.pop(next(iter(alpha_cache)))
        return alpha_cache[f]

    def alpha_at(f):
        """Her mask, lightly smoothed over 3 frames (no edge flicker) and choked a touch (no room fringe)."""
        a = mask(f)
        if a is None:
            raise FileNotFoundError(f"no cut-out mask for source frame {f}: run cutout_masks first")
        p, n = mask(f - 1), mask(f + 1)
        a = 0.5 * a + 0.25 * (p if p is not None else a) + 0.25 * (n if n is not None else a)
        a = np.clip((a - 18) * (255 / 225), 0, 255)
        return Image.fromarray(a.astype(np.uint8), "L")

    halo_cache = {}

    def halo(wd, im):
        """Diffuse dark glow from the word's own ink (no offset, no edge): readable on bright tiles, still clean."""
        if wd not in halo_cache:
            m = Image.new("L", (im.width + 2 * HALO_PAD, im.height + 2 * HALO_PAD), 0)
            m.paste(im.getchannel("A").point(lambda v: 255 if v > 200 else 0), (HALO_PAD, HALO_PAD))
            m = m.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(im.info["size"] * 0.22))
            g = Image.new("RGBA", m.size, (14, 10, 22, 0))
            g.putalpha(m.point(lambda v: int(min(255, v * 1.6) * 0.62)))
            halo_cache[wd] = g
        return halo_cache[wd]

    def face_rect(x, y, w, h, kind):
        if kind == "cut":
            return (x + 0.30 * w, y + 0.18 * h, x + 0.70 * w, y + 0.54 * h)
        return (x + 0.2 * w, y + 0.1 * h, x + 0.8 * w, y + 0.62 * h)

    def anchor(hop, canvas, sec):
        """Where this hop's captions sit: the darkest of (her chest, the reference's fixed line, under her), never on
        her face. Pale yellow needs a dark backdrop; her black jacket is usually it."""
        if hop[0] in anchors:
            return anchors[hop[0]]
        _, x, y, w, h, kind = hop[:6]
        k = hop_t.index(hop[0])
        t_next = hop_t[k + 1] if k + 1 < len(hop_t) else 1e9
        ws = [cap_img(wd) for c0, _, wd in captions if hop[0] - 1e-3 <= c0 < t_next and c0 >= sec.t0 - 0.05]
        if not ws:
            return None
        mw = max(im.info["ink"][2] - im.info["ink"][0] for im in ws)
        capw = CAPTION_SIZE * 0.78
        luma = np.asarray(canvas.convert("L"), np.float32)
        fx0, fy0, fx1, fy1 = face_rect(x, y, w, h, kind)
        cands = ([("chest", y + CUT_FACE["chest"] * h), ("jacket", y + 0.90 * h)] if kind == "cut" else []) + \
                [("line", 1384), ("below", y + h + CAPTION_SIZE * 0.85)]
        best = None
        for name, cy in cands:
            cx = min(max(x + w / 2, 50 + mw / 2), W - 50 - mw / 2)
            r = (cx - mw / 2, cy - capw / 2, cx + mw / 2, cy + capw / 2)
            if r[1] < SAFE["y0"] or r[3] > SAFE["y1"]:
                continue
            if r[0] < fx1 and r[2] > fx0 and r[1] < fy1 and r[3] > fy0:
                continue                                   # never on her face
            reg = luma[int(r[1]):int(r[3]), int(r[0]):int(r[2])]
            score = float((reg > 125).mean()) + 0.3 * float(reg.mean()) / 255 - (0.05 if kind == "cut" and
                                                                                   name in ("chest", "jacket") else 0)
            if best is None or score < best[2]:
                best = (cx, cy, score, name)
        anchors[hop[0]] = best
        if best and best[2] > HALO_AT:
            warn(f"caption at {hop[0]:.2f}s has no dark spot near her (score {best[2]:.2f}): soft dark halo added")
        return best

    def zoom_at(t):
        z = 1.0
        for z0, z1, zs in zooms:
            if z0 <= t < z1 + 0.1:
                k = min(1.0, (t - z0) / 0.17) if t < z1 else max(0.0, 1 - (t - z1) / 0.1)
                k = k * k * (3 - 2 * k)                      # smoothstep
                z = max(z, 1 + (zs - 1) * k)
        return z

    def compose(t, frame, f):
        sec = next((s for s in sections if s.t0 - 1e-6 <= t < s.t1), sections[-1])
        zf = zoom_at(t)
        canvas = collage(sec.collage).copy()
        hop = window_at(hops, t)
        th, x, y, w, h, kind = hop[:6]
        big_shot = len(hop) > 6 and hop[6]
        if kind == "box":
            cx, cy, _ = face_at(track, cut.src(min(t, cut.dur - 1 / FPS)))
            big = w >= WIN_SIZES["L"][0]
            frac = face_frac[1] if big else face_frac[0]
            chh = min(src_h, fh_med / frac) / zf
            cw = chh * w / h
            if cw > src_w:
                cw, chh = src_w, src_w * h / w
            if cw < w or chh < h:
                warn(f"window {w}x{h} wider than its crop {cw:.0f}x{chh:.0f} (upscale)")
            x0 = min(max(cx - cw / 2, 0), src_w - cw)
            y0 = min(max(cy - (0.30 if big else 0.40) * chh, 0), src_h - chh)
            canvas.paste(frame.resize((w, h), Image.LANCZOS, box=(x0, y0, x0 + cw, y0 + chh)), (x, y))
        else:
            k = int(round((t - th) * FPS))
            s = (POP[k] if 0 <= k < len(POP) and not big_shot else 1.0) * zf   # big shots never pop (no size jump)
            dw, dh = round(w * s), round(h * s)
            dx, dy = x + (w - dw) / 2, y + h - dh                 # pops up from the seam she stands on
            bx, by, bw, bh = cbox
            if bw < dw:
                warn(f"cut-out {dw}px wide from a {bw}px crop (upscale)")
            piece = frame.crop((bx, by, bx + bw, by + bh)).convert("RGBA")
            piece.putalpha(alpha_at(f))
            piece = piece.resize((dw, dh), Image.LANCZOS)
            if shadow:
                a = piece.getchannel("A").filter(ImageFilter.GaussianBlur(max(2, dw * 0.02)))
                off = max(2, int(dw * 0.012))
                sh = Image.new("RGBA", (dw, dh - off), (12, 8, 20, 0))
                sh.putalpha(a.crop((0, 0, dw, dh - off)).point(lambda v: int(v * shadow)))
                _over(canvas, sh, dx + off / 2, dy + off)
            _over(canvas, piece, dx, dy)
        for b0, b1, text, color in bigs:
            if b0 <= t < b1:
                im = big_img(text, color)
                canvas.alpha_composite(im, ((W - im.width) // 2, int(y + h * 0.68 - im.height / 2)))
        cur = [(c0, wd) for c0, c1, wd in captions if c0 <= t < c1 and c0 >= sec.t0 - 0.05]
        if cur:
            a = anchor(hop, canvas, sec)
            if a:
                for c0, wd in cur:
                    im = cap_img(wd)
                    ix0, _, ix1, _ = im.info["ink"]
                    base = a[1] + im.info["size"] * yc.CAP / 2
                    px, py = int(a[0] - (ix0 + ix1) / 2), int(base - im.info["baseline"])
                    if a[2] > HALO_AT:                     # only where there's no dark spot: a soft dark halo
                        _over(canvas, halo(wd, im), px - HALO_PAD, py - HALO_PAD)
                    canvas.alpha_composite(im, (px, py))
        return canvas.convert("RGB")

    total = cut.frames + int(round(tail * FPS))
    if stills:
        out_dir = Path(out_mp4)
        out_dir.mkdir(parents=True, exist_ok=True)
        paths = []
        for t in stills:
            i = min(int(round(t * FPS)), cut.frames - 1)
            f = cut.src_frame(i)
            tmp = out_dir / "_src.png"
            run("-ss", f"{f / FPS:.4f}", "-i", cut.video, "-frames:v", "1", "-vf",
                "scale=in_color_matrix=bt709:in_range=tv:out_range=pc,format=rgb24", tmp)
            p = out_dir / f"still_{t:06.2f}.png"
            compose(i / FPS, Image.open(tmp).convert("RGB"), f).save(p)
            paths.append(str(p))
        tmp.unlink()
        return paths

    enc = subprocess.Popen([FF, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-vf",
                            (look + "," if look else "") + "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                            "-c:v", "libx264",
                            "-preset", "slow", "-crf", str(crf), "-profile:v", "high", "-colorspace", "bt709",
                            "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
                            "-movflags", "+faststart", str(out_mp4)], stdin=subprocess.PIPE)
    frames = _Frames(cut.video, cut.segs, (src_w, src_h))
    for i in range(total):
        ic = min(i, cut.frames - 1)                     # closing hold on her last frame
        f = cut.src_frame(ic)
        enc.stdin.write(compose(ic / FPS, frames.get(f), f).tobytes())
        if i % 150 == 0:
            print(f"  rendered {i}/{total} frames", flush=True)
    frames.close()
    enc.stdin.close()
    enc.wait()
    return str(out_mp4)


# ===================================================================== sound
def load_sfx(part, peak_db, start=0.0, dur=None):
    name = next((f for f in sorted(os.listdir(SFX_DIR)) if part in f), None)
    if not name:
        raise FileNotFoundError(f"no sound matching '{part}' in {SFX_DIR}")
    af = f"atrim={start}" + (f":{start + dur}" if dur else "") + ",asetpts=PTS-STARTPTS"
    raw = subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-i", str(SFX_DIR / name), "-af", af, "-ac", "2",
                          "-ar", str(SR), "-f", "f32le", "-"], check=True, capture_output=True).stdout
    a = np.frombuffer(raw, np.float32).reshape(-1, 2).copy()
    a *= 10 ** (peak_db / 20) / max(1e-6, float(np.abs(a).max()))
    nf = min(len(a), int(0.008 * SR))
    a[-nf:] *= np.linspace(1, 0, nf)[:, None]
    return a


VOICE_CHAIN = ("highpass=f=75,afftdn=nf=-30:nr=8,equalizer=f=250:t=q:w=1.2:g=-2,"
               "equalizer=f=3500:t=q:w=1.0:g=2,deesser=i=0.35,"
               "acompressor=threshold=-20dB:ratio=3:attack=6:release=90:makeup=2,alimiter=limit=0.89")


def read_wav(path):
    raw = subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-i", str(path), "-ac", "2", "-ar", str(SR),
                          "-f", "f32le", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def lufs(x):
    """Rough integrated loudness (K-weighting approximated, gated) for relative levelling."""
    from numpy.fft import rfft, irfft, rfftfreq
    m = x.mean(axis=1)
    f = rfftfreq(len(m), 1 / SR)
    g = 1 / (1 + (60 / np.maximum(f, 1)) ** 2) * (1 + 0.585 * (f > 1500))
    k = irfft(rfft(m) * g, n=len(m))
    blk = int(0.4 * SR)
    e = np.array([np.mean(k[i:i + blk] ** 2) for i in range(0, len(k) - blk, blk // 4)])
    e = e[e > 10 ** (-70 / 10)]
    e = e[10 * np.log10(e) > 10 * np.log10(e.mean()) - 10] if len(e) else e
    return 10 * np.log10(e.mean() + 1e-12) - 0.69 if len(e) else -70.0


def mix(voice_wav, out_wav, total_s, music_wav=None, music_lu=-23.0, sfx=(), duck_db=3.0):
    """Voice (cleaned) + music `music_lu` LU under the voice, ducked a little more under speech + sound effects.
    sfx = [(t, array)]. Writes a 48 kHz stereo wav; levelling to -14 LUFS happens in `reel post`."""
    vproc = Path(out_wav).with_name("voice_clean.wav")
    run("-i", voice_wav, "-af", VOICE_CHAIN, "-ar", SR, "-ac", 2, vproc)
    v = read_wav(vproc)
    n = int(total_s * SR) + SR // 2
    y = np.zeros((n, 2), np.float32)
    y[:min(n, len(v))] += v[:n]
    vl = lufs(v)
    if music_wav:
        m = read_wav(music_wav)[:n]
        m = m * 10 ** ((vl + music_lu - lufs(m)) / 20)
        env = np.sqrt(np.convolve(v.mean(axis=1) ** 2, np.ones(2400) / 2400, mode="same"))
        act = (env > 10 ** ((vl - 18) / 20)).astype(np.float32)
        a = np.zeros_like(act)                          # attack ~60 ms, release ~450 ms
        ka, kr = 1 - math.exp(-1 / (0.06 * SR)), 1 - math.exp(-1 / (0.45 * SR))
        acc = 0.0
        for i in range(0, len(act), 48):
            tgt = act[i]
            acc += (tgt - acc) * (1 - (1 - (ka if tgt > acc else kr)) ** 48)
            a[i:i + 48] = acc
        gain = 10 ** (-duck_db * a / 20)
        L = min(len(m), len(gain))
        m[:L] *= gain[:L, None]
        y[:len(m)] += m
    for t, s in sfx:
        i = int(t * SR)
        j = min(n, i + len(s))
        if i < n:
            y[i:j] += s[:j - i]
    y = np.clip(y, -1, 1)
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((y * 32767).astype("<i2").tobytes())
    return out_wav


def mux(video_mp4, audio_wav, out_mp4):
    run("-i", video_mp4, "-i", audio_wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
        "-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1",  # full bt709 tags
        "-c:a", "aac", "-b:a", "320k", "-ar", SR, "-shortest", "-movflags", "+faststart", out_mp4)
    return out_mp4
