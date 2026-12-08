"""Quartz -> your phone: collage-hop edit. v4 = the final cut, plus two posting variations (A, B) with their own hook.

    ~/.claude/skills/reel-studio/reel run build.py main            # final -> out/quartz_hop_v4.mp4 (+ _POST, _phone)
    ~/.claude/skills/reel-studio/reel run build.py A               # variation A -> out/quartz_hop_A...
    ~/.claude/skills/reel-studio/reel run build.py B notext        # variation B with no captions / words on top
    ~/.claude/skills/reel-studio/reel run build.py A stills        # layout-check PNGs only -> out/stills_A/
    ~/.claude/skills/reel-studio/reel run build.py main audio      # re-mix the sound onto the existing picture

Her notes for v4 (2026-12-08): no size jump or zoom at the start, because no word is emphasized there. She is a
cut-out from the first frame (no background, no square window) at one size through the hook.

Variations (her rule: IG must see them as different videos). Each one changes the hook, line order, length, music,
collage layouts, cut-out pattern (seed), grade and cover:
  A  cold open "Humanity literally figured out how to make rocks do math..." -> quartz -> how it's made -> Shenzhen
     -> ends on the callback "You're able to use your phone because of this rock." Drops "But how...". Cool grade.
  B  cold open "Here I am in Shenzhen, China, where I can buy computer chips from a market stall." -> the original
     hook -> the rest in order. Warm grade.
"""
import subprocess
import sys

import numpy as np
from pathlib import Path

sys.path.insert(0, str(Path.home() / ".claude/skills/collage-hop/scripts"))
import collage_hop as ch  # noqa: E402

P = Path(__file__).resolve().parent
SRC, AI, ST, OUT = P / "source", P / "stock/ai", P / "stock", P / "out"
OUT.mkdir(exist_ok=True)
(P / "collages").mkdir(exist_ok=True)
VIDEO, VOICE = SRC / "th.mov", P / "tmp/th_st.wav"
PAL = "prism"
SPEED = 1.1                            # her pick: 1.1 is the safe speed-up

args = sys.argv[1:]
V = next((a for a in args if a in ("main", "A", "B")), "main")
NOTEXT = "notext" in args              # her ask: the variations also without any caption or text on top
STILLS = "stills" in args
AUDIO_ONLY = "audio" in args           # re-mix sound onto the existing out/_picture_<name>.mp4

# ------------------------------------------------------------------ 1. lines (last clean take of each)
LINE = dict(
    hook=[(0.00, 2.92)],                    # You're able to use your phone because of this rock.
    quartz=[(3.12, 8.14)],                  # This is quartz and inside it is silicon, ... modern computing possible.
    how=[(9.50, 11.98)],                    # But how do you turn a rock into a computer?
    first=[(14.48, 34.36)],                 # First, silicon is extracted ... called transistors.
    by=[(35.40, 44.82)],                    # By controlling how these switches ... artificial intelligence.
    sz=[(52.58, 54.30), (56.45, 59.42)],    # (And) here I am in Shenzhen, China, / where I can buy computer chips ...
    hum=[(63.96, 69.29)],                   # Humanity literally figured out how to make rocks do math and now ...
)
SZ_COLD = [(52.82, 54.30), (56.45, 59.42)]  # as a cold open, without the "And" (there's a dip at ~52.80)

CFG = {
    "main": dict(name="quartz_hop_v4", order=["hook", "quartz", "how", "first", "by", "sz", "hum"], seed=7,
                 music=P / "music/take1_garage.mp3", music_start=0.21, look=None),
    "A": dict(name="quartz_hop_A", order=["hum", "quartz", "first", "by", "sz", "hook"], seed=23,
              music=P / "music/take3_y2k.mp3", music_start=0.02,
              look="colorbalance=rs=-0.02:bs=0.03:rm=-0.01:bm=0.02,eq=saturation=1.04"),
    "B": dict(name="quartz_hop_B", order=["sz", "hook", "quartz", "how", "first", "by", "hum"], seed=41,
              music=P / "music/take2_citypop.mp3", music_start=0.07,
              look="colorbalance=rs=0.03:bs=-0.03:rm=0.02:bm=-0.02,eq=saturation=1.05:contrast=1.02"),
}[V]
NAME = CFG["name"] + ("_notext" if NOTEXT else "")
spans = []
for line in CFG["order"]:
    spans += SZ_COLD if (line == "sz" and CFG["order"][0] == "sz") else LINE[line]
cut = ch.Cut(VIDEO, spans, wav=VOICE, speed=SPEED)

words = (ch.load_words(SRC / "transcript.json", t1=44.9)
         + ch.load_words(P / "tmp/sz.json", offset=44.8, t0=52.5)
         + ch.load_words(P / "tmp/mid.json", offset=62.6, t0=63.9)
         + ch.load_words(P / "tmp/end.json", offset=60.4, t0=65.5))
words = sorted(cut.map_words(words, fixes={"crocs": "rocks"}), key=lambda w: w["s"])   # lines are reordered
print(f"{V}: cut {cut.dur:.2f}s, {len(cut.segs)} spans, splices at {[round(s, 2) for s in cut.splices]}")
print("  first words:", " ".join(w["w"] for w in words[:6]))


def at(word, after=0.0):
    """Output time of the first word matching `word` at/after output time `after`."""
    key = word.lower().strip(".,?!")
    for w in words:
        if w["s"] >= after - 1e-3 and w["w"].lower().strip(".,?!") == key:
            return w["s"]
    raise KeyError(word)


# line -> output start (each line starts on a splice)
starts, i = {}, 0
for line in CFG["order"]:
    starts[line] = 0.0 if i == 0 else cut.splices[i - 1]
    i += len(SZ_COLD if (line == "sz" and CFG["order"][0] == "sz") else LINE[line])
END = cut.dur
nxt = {a: (starts[b] if b else END + 1) for a, b in zip(CFG["order"], CFG["order"][1:] + [None])}

# ------------------------------------------------------------------ 2. collages (one palette: prism)
L = dict(grade=True)
A_cells = ch.cells(SRC / "collage_A.jpg", out_dir=P / "collages/A_cells")
TILES = {
    "c3": [ch.tile(AI / "31_sand_pour_light.png", (0.45, 0.5)), ch.tile(AI / "02_silicon_lump.png"),
           ch.tile(AI / "03_chip_fingertip.png", (0.5, 0.42)), ch.tile(AI / "32_board_macro_light.png"),
           ch.tile(AI / "30_quartz_beam_light.png", (0.4, 0.5)), ch.tile(AI / "05_phone_upright.png", (0.5, 0.45))],
    "c4": [ch.tile(AI / "08_polysilicon.png"), ch.tile(AI / "35_lattice_light.png"),
           ch.tile(ST / "monocrystalline-silicon-ingot/01.jpg", (0.5, 0.55), **L),
           ch.tile(AI / "33_ingot_light.png", (0.5, 0.45)), ch.tile(AI / "34_crystal_pull_light.png", (0.5, 0.6)),
           ch.tile(ST / "silicon-metal/01.jpg", (0.5, 0.6), **L)],
    "c5": [ch.tile(ST / "silicon-wafer/12.jpg", grade=1.6), ch.tile(ST / "silicon-wafer/07.jpg", grade=1.7),
           ch.tile(AI / "36_wafer_stack_light.png"), ch.tile(AI / "11_wafer_glove.png"),
           ch.tile(ST / "silicon-wafer/13.jpg", grade=1.7), ch.tile(ST / "silicon-wafer/11.jpg", grade=1.7)],
    "c6": [ch.tile(ST / "transistor-microscope/02.jpg", (0.06, 0.06), zoom=2.2, grade=1.2),
           ch.tile(ST / "silicon-wafer/09.jpg", **L), ch.tile(AI / "37_uv_lens_light.png", (0.5, 0.55)),
           ch.tile(AI / "13_chip_city.png"), ch.tile(ST / "silicon-wafer/08.jpg", **L),
           ch.tile(ST / "transistor-microscope/03.jpg", **L)],
    "c7": [ch.tile(AI / "18_phone_back.png", (0.55, 0.5)), ch.tile(AI / "14_calculator.png"),
           ch.tile(AI / "38_camera_lens_light.png"), ch.tile(AI / "40_switches_light.png"),
           ch.tile(AI / "39_cpu_light.png", (0.5, 0.55)), ch.tile(AI / "41_robot_hand_light.png", (0.5, 0.55))],
    "c8": [ch.tile(ST / "shenzhen-electronics-market/01.jpg", **L), ch.tile(AI / "19_market_counter.png"),
           ch.tile(ST / "shenzhen-electronics-market/06.jpg", **L), ch.tile(ST / "huaqiangbei/03.jpg", (0.5, 0.55), **L),
           ch.tile(ST / "huaqiangbei/04.jpg", (0.45, 0.5), **L),
           ch.tile(ST / "shenzhen-electronics-market/13.jpg", (0.5, 0.45), **L)],
    "c9": [ch.tile(A_cells[0]), ch.tile(AI / "30_quartz_beam_light.png", (0.35, 0.5)),
           ch.tile(AI / "05_phone_upright.png", (0.5, 0.45)), ch.tile(AI / "33_ingot_light.png"),
           ch.tile(AI / "39_cpu_light.png"), ch.tile(ST / "huaqiangbei/03.jpg", **L)],
}
# Each version gets its own layout per collage (variations must look different frame by frame).
LAYOUT = {
    "main": dict(c3="bento1", c4="bento2", c5="bento3", c6="bento4m", c7="bento1m", c8="bento2m", c9="bento3m"),
    "A": dict(c3="bento4", c4="bento2m", c5="bento4", c6="bento1", c7="bento3m", c8="bento1m", c9="bento3"),
    "B": dict(c3="bento4", c4="bento3m", c5="bento1m", c6="bento2", c7="bento4m", c8="bento1", c9="bento2m"),
}[V]
# Tile order per version (a big source in each layout's big slot: never an upscale).
SWAP = {"main": {}, "A": {"c6": (0, 3), "c8": (0, 1)}, "B": {"c8": (0, 1), "c9": (0, 1)}}[V]
for k, (a, b) in SWAP.items():
    TILES[k] = TILES[k][:]
    TILES[k][a], TILES[k][b] = TILES[k][b], TILES[k][a]
sfx_ = "" if V == "main" else f"_{V}"
collages = {"c1": ch.collage_from_image(SRC / "collage_A.jpg", str(P / "collages" / f"c1{sfx_}.png")),
            "c2": ch.collage_from_image(SRC / "collage_B.jpg", str(P / "collages" / f"c2{sfx_}.png"))}
LAYOUT.update(c1="grid", c2="grid")
for k, tiles in TILES.items():
    collages[k] = ch.build_collage(LAYOUT[k], tiles, str(P / "collages" / f"{k}{sfx_}.png"), PAL)
ch.contact_sheet([collages[k] for k in sorted(collages)], OUT / f"collages_sheet{sfx_}.jpg", w=240)


def S(t0, t1, key, big=None):
    return ch.Section(t0, t1, collages[key], LAYOUT[key], big=big)


# ------------------------------------------------------------------ 3. sections + words on top
hk = ch.PALETTES[PAL]["hook"]          # white, pink, aqua, lemon
t0f = starts["first"]
t_that, t_eng = at("that", t0f) - 0.06, at("engineers", t0f) - 0.04


def hook_line(t0, t1, opener):
    """'You're able to use your phone because of this rock.' As the opener she's big and still (one size, no zoom:
    nothing is emphasized there, her note). As A's closing callback the sizes alternate like a punchline."""
    y, b, th = at("your", t0), at("because", t0), at("this", t0)
    words_ = [(t0, y, "you're able to use", hk[0]), (y, b, "your phone", hk[1]),
              (b, th, "because of", hk[2]), (th, t1, "this rock.", hk[3])]
    big = [(t0, t1, "cut", "XL")] if opener else [(t0, y, "cut", "XL"), (y, b, "cut", "L"),
                                                  (b, th, "cut", "XL"), (th, t1, "cut", "L")]
    return big, words_


def hum_line(t0, t1, opener):
    """'Humanity literally figured out how to make rocks do math and now you're scrolling on one.'"""
    r = at("rocks", t0)
    d, a, s = at("do", r), at("and", r), at("scrolling", r)
    if opener:                         # A's cold open: one still XL shot, the line in six chunks
        li, hw = at("literally", t0), at("how", t0)
        words_ = [(t0, li, "humanity", hk[0]), (li, hw, "literally figured out", hk[1]), (hw, r, "how to make", hk[2]),
                  (r, a, "rocks do math.", hk[3]), (a, s, "and now you're", hk[0]), (s, t1, "scrolling on one.", hk[1])]
        return [(t0, t1, "cut", "XL")], words_
    words_ = [(r, d, "rocks", hk[1]), (d, a, "do math.", hk[3]), (a, s, "and now you're", hk[0]),
              (s, t1, "scrolling on one.", hk[2])]
    return [(r, d, "cut", "XL"), (d, a, "cut", "L"), (a, s, "cut", "XL"), (s, t1, "cut", "L")], words_


def sz_cold(t0, t_splice, t1):
    """B's cold open: one size the whole time; she slides left -> right on the splice (hides the jump cut)."""
    w_ = at("where", t_splice)
    sh, c, f = at("shenzhen,", t0), at("computer", t_splice), at("from", t_splice)
    words_ = [(t0, sh, "here I am in", hk[0]), (sh, t_splice, "shenzhen, china,", hk[1]),
              (t_splice, c, "where I can buy", hk[2]), (c, f, "computer chips", hk[3]),
              (f, t1, "from a market stall.", hk[0])]
    assert abs(w_ - t_splice) < 0.4
    return [(t0, t_splice, "cut", "XL", "L"), (t_splice, t1, "cut", "XL", "R")], words_


first_secs = lambda: [S(t0f, t_that, "c4"), S(t_that, t_eng, "c5"), S(t_eng, nxt["first"], "c6")]  # noqa: E731
bigs = []
if V == "main":
    hb, hw = hook_line(0.0, nxt["hook"], True)
    pb, pw = hum_line(starts["hum"], END + 1, False)
    sections = [S(0.0, nxt["hook"], "c1", hb), S(starts["quartz"], nxt["quartz"], "c2"),
                S(starts["how"], nxt["how"], "c3"), *first_secs(), S(starts["by"], nxt["by"], "c7"),
                S(starts["sz"], nxt["sz"], "c8"), S(starts["hum"], END + 1, "c9", pb)]
    bigs = hw + pw
elif V == "A":
    ob, ow = hum_line(0.0, nxt["hum"], True)
    cb, cw = hook_line(starts["hook"], END + 1, False)
    sections = [S(0.0, nxt["hum"], "c9", ob), S(starts["quartz"], nxt["quartz"], "c2"), *first_secs(),
                S(starts["by"], nxt["by"], "c7"), S(starts["sz"], nxt["sz"], "c8"), S(starts["hook"], END + 1, "c1", cb)]
    bigs = ow + cw
else:
    ob, ow = sz_cold(0.0, cut.splices[0], nxt["sz"])
    pb, pw = hum_line(starts["hum"], END + 1, False)
    sections = [S(0.0, nxt["sz"], "c8", ob), S(starts["hook"], nxt["hook"], "c1"),
                S(starts["quartz"], nxt["quartz"], "c2"), S(starts["how"], nxt["how"], "c3"), *first_secs(),
                S(starts["by"], nxt["by"], "c7"), S(starts["hum"], END + 1, "c9", pb)]
    bigs = ow + pw
for a, b in zip(sections, sections[1:]):
    assert abs(a.t1 - b.t0) < 1e-6 and a.layout != b.layout or a.layout == "grid", (a.t0, a.layout, b.layout)

quiet = [(b[0], b[1]) for b in bigs]
captions = ch.caption_track(words, quiet=quiet)
if NOTEXT:
    captions, bigs = [], []
ZOOMS = []                                     # v4: no punch-in anywhere (nothing to emphasize at the start)
track = ch.face_track(VIDEO, P / "tmp/face_track.json")
CBOX = ch.cut_box(track)
ALPHA = ch.cutout_masks(cut, P / "tmp/alpha")
hops = ch.plan_hops(sections, words, cut.splices, seed=CFG["seed"], kind="cut", aspect=CBOX[2] / CBOX[3])
print(f"  {len(sections)} collages, {len(hops)} hops, {len(captions)} caption words, {len(bigs)} big chunks")

if STILLS:
    times = [0.03, 0.5, 1.2, 2.0, 2.9] + [s.t0 + 0.45 for s in sections[1:]] + [h[0] + 0.5 for h in hops[10:44:5]] \
        + [END - 0.3]
    paths = ch.render(OUT / f"stills{sfx_}", cut, sections, hops, captions, bigs, track, PAL,
                      stills=sorted(t for t in times if t < END), alpha_dir=ALPHA, cbox=CBOX, zooms=ZOOMS)
    ch.contact_sheet(paths, OUT / f"stills_sheet{sfx_}.jpg", w=240)
    print(OUT / f"stills_sheet{sfx_}.jpg")
    sys.exit()

# ------------------------------------------------------------------ 4. picture
TAIL = 0.35
pic = OUT / f"_picture_{NAME}.mp4"
video = pic if AUDIO_ONLY else ch.render(pic, cut, sections, hops, captions, bigs, track, PAL, tail=TAIL,
                                         alpha_dir=ALPHA, cbox=CBOX, zooms=ZOOMS, look=CFG["look"])

# ------------------------------------------------------------------ 5. sound: voice, matching track, boom, clicks
total = cut.dur + TAIL
tmp = P / "tmp"
cut.voice(VOICE, tmp / f"voice_{NAME}.wav")
ch.run("-ss", CFG["music_start"], "-i", CFG["music"], "-t", total + 0.4, "-af",
       f"afade=t=out:st={total - 0.9:.2f}:d=1.2", "-ar", ch.SR, "-ac", 2, tmp / f"music_{NAME}.wav")
click = ch.load_sfx("Mouse, Apple, Mighty Mouse, Click", -14)
tick = ch.load_sfx("Mouse, Apple, Mighty Mouse, Click", -19)
boom = ch.read_wav(P / "sfx/boom_low_hit.mp3")                              # her opening bomb (sfx/CREDITS.txt)
boom = boom[:int(1.3 * ch.SR)] * 10 ** (-17 / 20) / max(1e-6, float(abs(boom).max()))
boom[int(0.45 * ch.SR):] *= np.linspace(1, 0, len(boom) - int(0.45 * ch.SR))[:, None]
sfx = [(0.0, boom)]
sfx += [(s.t0 - 0.012, click) for s in sections[1:]]
sfx += [(b[0] - 0.012, tick) for b in bigs if b[0] > 0.05 and all(abs(b[0] - s.t0) > 0.1 for s in sections)]
ch.mix(tmp / f"voice_{NAME}.wav", tmp / f"mix_{NAME}.wav", total, music_wav=tmp / f"music_{NAME}.wav",
       music_lu=-23, sfx=sfx)
master = ch.mux(video, tmp / f"mix_{NAME}.wav", OUT / f"{NAME}.mp4")
subprocess.run([str(Path.home() / ".claude/skills/reel-studio/reel"), "post", str(master), "-o",
                str(OUT / f"{NAME}_POST.mp4"), "--phone"], check=True)
print("done:", OUT / f"{NAME}_POST.mp4")
