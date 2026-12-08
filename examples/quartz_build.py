"""Quartz -> your phone: collage-hop edit, v2 (her cut-out instead of a square, 1.1x, yellow captions, matching track).

    ~/.claude/skills/reel-studio/reel run build.py            # full render -> out/quartz_hop_v2.mp4 (+ _POST, _phone)
    ~/.claude/skills/reel-studio/reel run build.py stills     # layout check PNGs only -> out/stills/
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / ".claude/skills/collage-hop/scripts"))
import collage_hop as ch  # noqa: E402

P = Path(__file__).resolve().parent
SRC, AI, ST, OUT = P / "source", P / "stock/ai", P / "stock", P / "out"
OUT.mkdir(exist_ok=True)
(P / "collages").mkdir(exist_ok=True)
VIDEO, VOICE = SRC / "th.mov", P / "tmp/th_st.wav"
PAL = "prism"
SPEED = 1.1                            # her pick: 1.1 is the safe speed-up (1.2 only if it still sounds natural)
MUSIC = P / "music/take1_garage.mp3"   # ElevenLabs Music v2.5, 2 takes; this one has full energy from the first beat
MUSIC_START = 0.21                     # its first beat
NAME = "quartz_hop_v3"
STILLS = len(sys.argv) > 1 and sys.argv[1] == "stills"

# ------------------------------------------------------------------ 1. the cut (last clean take of every line)
SPANS = [(0.00, 2.92),     # You're able to use your phone because of this rock.
         (3.12, 8.14),     # This is quartz and inside it is silicon, the material that makes modern computing possible.
         (9.50, 11.98),    # But how do you turn a rock into a computer?
         (14.48, 34.36),   # First, silicon is extracted ... called transistors.
         (35.40, 44.82),   # By controlling how these switches ... artificial intelligence.
         (52.58, 54.30),   # (take 2) And here I am in Shenzhen, China,
         (56.45, 59.42),   # (take 2, after the "literally buy..." restart) where I can buy computer chips from a market stall.
         (63.96, 69.29)]   # (take 3) Humanity literally figured out how to make rocks do math and now you're scrolling on one.
cut = ch.Cut(VIDEO, SPANS, wav=VOICE, speed=SPEED)

words = (ch.load_words(SRC / "transcript.json", t1=44.9)
         + ch.load_words(P / "tmp/sz.json", offset=44.8, t0=52.5)
         + ch.load_words(P / "tmp/mid.json", offset=62.6, t0=63.9)
         + ch.load_words(P / "tmp/end.json", offset=60.4, t0=65.5))
words = cut.map_words(words, fixes={"crocs": "rocks"})
print(f"cut: {cut.dur:.2f}s, {len(cut.segs)} spans, splices at {[round(s, 2) for s in cut.splices]}")


def at(word, after=0.0):
    """Output time of the first mapped word matching `word` at/after output time `after`."""
    key = word.lower().strip(".,?!")
    for w in words:
        if w["s"] >= after - 1e-3 and w["w"].lower().strip(".,?!") == key:
            return w["s"]
    raise KeyError(word)


# ------------------------------------------------------------------ 2. collages (one palette: prism)
def C(name):
    return str(P / "collages" / f"{name}.png")


g = dict(grade=True)
A_cells = ch.cells(SRC / "collage_A.jpg", out_dir=P / "collages/A_cells")
L = dict(grade=True)
# v3: bento layouts (mixed sizes, seams that don't line up) and mostly bright, high-key tiles in the prism palette.
# Her own two collages stay exactly as she made them.
collages = {
    "c1": ch.collage_from_image(SRC / "collage_A.jpg", C("c1")),
    "c2": ch.collage_from_image(SRC / "collage_B.jpg", C("c2")),
    "c3": ch.build_collage("bento1", [ch.tile(AI / "31_sand_pour_light.png", (0.45, 0.5)), ch.tile(AI / "02_silicon_lump.png"),
                                      ch.tile(AI / "03_chip_fingertip.png", (0.5, 0.42)), ch.tile(AI / "32_board_macro_light.png"),
                                      ch.tile(AI / "30_quartz_beam_light.png", (0.4, 0.5)), ch.tile(AI / "05_phone_upright.png", (0.5, 0.45))],
                           C("c3"), PAL),
    "c4": ch.build_collage("bento2", [ch.tile(AI / "08_polysilicon.png"), ch.tile(AI / "35_lattice_light.png"),
                                      ch.tile(ST / "monocrystalline-silicon-ingot/01.jpg", (0.5, 0.55), **L),
                                      ch.tile(AI / "33_ingot_light.png", (0.5, 0.45)), ch.tile(AI / "34_crystal_pull_light.png", (0.5, 0.6)),
                                      ch.tile(ST / "silicon-metal/01.jpg", (0.5, 0.6), **L)], C("c4"), PAL),
    "c5": ch.build_collage("bento3", [ch.tile(ST / "silicon-wafer/12.jpg", grade=1.6), ch.tile(ST / "silicon-wafer/07.jpg", grade=1.7),
                                      ch.tile(AI / "36_wafer_stack_light.png"), ch.tile(AI / "11_wafer_glove.png"),
                                      ch.tile(ST / "silicon-wafer/13.jpg", grade=1.7), ch.tile(ST / "silicon-wafer/11.jpg", grade=1.7)],
                           C("c5"), PAL),
    "c6": ch.build_collage("bento4m", [ch.tile(ST / "transistor-microscope/02.jpg", (0.06, 0.06), zoom=2.2, grade=1.2),
                                       ch.tile(ST / "silicon-wafer/09.jpg", **L), ch.tile(AI / "37_uv_lens_light.png", (0.5, 0.55)),
                                       ch.tile(AI / "13_chip_city.png"), ch.tile(ST / "silicon-wafer/08.jpg", **L),
                                       ch.tile(ST / "transistor-microscope/03.jpg", **L)], C("c6"), PAL),
    "c7": ch.build_collage("bento1m", [ch.tile(AI / "18_phone_back.png", (0.55, 0.5)), ch.tile(AI / "14_calculator.png"),
                                       ch.tile(AI / "38_camera_lens_light.png"), ch.tile(AI / "40_switches_light.png"),
                                       ch.tile(AI / "39_cpu_light.png", (0.5, 0.55)), ch.tile(AI / "41_robot_hand_light.png", (0.5, 0.55))],
                           C("c7"), PAL),
    "c8": ch.build_collage("bento2m", [ch.tile(ST / "shenzhen-electronics-market/01.jpg", **L),
                                       ch.tile(AI / "19_market_counter.png"),
                                       ch.tile(ST / "shenzhen-electronics-market/06.jpg", **L),
                                       ch.tile(ST / "huaqiangbei/03.jpg", (0.5, 0.55), **L),
                                       ch.tile(ST / "huaqiangbei/04.jpg", (0.45, 0.5), **L),
                                       ch.tile(ST / "shenzhen-electronics-market/13.jpg", (0.5, 0.45), **L)], C("c8"), PAL),
    "c9": ch.build_collage("bento3m", [ch.tile(A_cells[0]), ch.tile(AI / "30_quartz_beam_light.png", (0.35, 0.5)),
                                       ch.tile(AI / "05_phone_upright.png", (0.5, 0.45)), ch.tile(AI / "33_ingot_light.png"),
                                       ch.tile(AI / "39_cpu_light.png"), ch.tile(ST / "huaqiangbei/03.jpg", **L)], C("c9"), PAL),
}
ch.contact_sheet([collages[k] for k in sorted(collages)], OUT / "collages_sheet.jpg", w=240)

# ------------------------------------------------------------------ 3. sections (one collage per line / topic)
sp = cut.splices                       # each new line starts on a splice: cut the collage right there
t_this, t_but, t_first, t_by, t_sz, t_hum = sp[0], sp[1], sp[2], sp[3], sp[4], sp[6]
t_that, t_eng = at("that", t_first) - 0.06, at("engineers") - 0.04
t_rocks = at("rocks", t_hum)
END = cut.dur
# hook: square window and her cut-out take turns, one shot per big-word chunk; punchline: cut-out, sizes alternate
hook = [(0.0, at("your"), "box", "L"), (at("your"), at("because"), "cut", "XL"),
        (at("because"), at("this"), "box", "L"), (at("this"), t_this, "cut", "XL")]
punch = [(t_rocks, at("do", t_rocks), "cut", "XL"), (at("do", t_rocks), at("and", t_rocks), "cut", "L"),
         (at("and", t_rocks), at("scrolling", t_rocks), "cut", "XL"), (at("scrolling", t_rocks), END + 1, "cut", "L")]
sections = [
    ch.Section(0.0, t_this, collages["c1"], "grid", big=hook),
    ch.Section(t_this, t_but, collages["c2"], "grid"),
    ch.Section(t_but, t_first, collages["c3"], "bento1"),
    ch.Section(t_first, t_that, collages["c4"], "bento2"),
    ch.Section(t_that, t_eng, collages["c5"], "bento3"),
    ch.Section(t_eng, t_by, collages["c6"], "bento4m"),
    ch.Section(t_by, t_sz, collages["c7"], "bento1m"),
    ch.Section(t_sz, t_hum, collages["c8"], "bento2m"),
    ch.Section(t_hum, END + 1, collages["c9"], "bento3m", big=punch),
]

# ------------------------------------------------------------------ 4. hook + punchline words, captions, hops
hk = ch.PALETTES[PAL]["hook"]          # white, pink, aqua, lemon
bigs = [(0.0, at("your"), "you're able to use", hk[0]),
        (at("your"), at("because"), "your phone", hk[1]),
        (at("because"), at("this"), "because of", hk[2]),
        (at("this"), t_this, "this rock.", hk[3]),
        (t_rocks, at("do", t_rocks), "rocks", hk[1]),
        (at("do", t_rocks), at("and", t_rocks), "do math.", hk[3]),
        (at("and", t_rocks), at("scrolling", t_rocks), "and now you're", hk[0]),
        (at("scrolling", t_rocks), END + 1, "scrolling on one.", hk[2])]
quiet = [(0.0, t_this), (t_rocks, END + 1)]
ZOOMS = [(at("rock"), t_this, 1.12)]       # punch-in on the hook's key word (her "zoom in on BORING")
captions = ch.caption_track(words, quiet=quiet)
track = ch.face_track(VIDEO, P / "tmp/face_track.json")
CBOX = ch.cut_box(track)                       # her cut-out: full width, just above her head to mid-chest
ALPHA = ch.cutout_masks(cut, P / "tmp/alpha")  # Apple Vision person masks for every kept frame (cached)
hops = ch.plan_hops(sections, words, cut.splices, seed=7, kind="cut", aspect=CBOX[2] / CBOX[3])
print(f"{len(sections)} collages, {len(hops)} window hops, {len(captions)} caption words")

if STILLS:
    times = [0.5, at("your") + 0.3, at("because") + 0.2, at("this") + 0.3] + [s.t0 + 0.45 for s in sections[1:]] \
        + [h[0] + 0.5 for h in hops[8:40:4]] + [t_rocks + 0.3, END - 0.3]
    paths = ch.render(OUT / "stills", cut, sections, hops, captions, bigs, track, PAL, stills=sorted(times),
                      alpha_dir=ALPHA, cbox=CBOX, zooms=ZOOMS)
    ch.contact_sheet(paths, OUT / "stills_sheet.jpg", w=240)
    print(OUT / "stills_sheet.jpg")
    sys.exit()

# ------------------------------------------------------------------ 5. picture
TAIL = 0.35
video = ch.render(OUT / "_picture.mp4", cut, sections, hops, captions, bigs, track, PAL, tail=TAIL,
                  alpha_dir=ALPHA, cbox=CBOX, zooms=ZOOMS)

# ------------------------------------------------------------------ 6. sound: voice, barely-there matching track, gentle clicks
total = cut.dur + TAIL
cut.voice(VOICE, P / "tmp/voice_cut.wav")
ch.run("-ss", MUSIC_START, "-i", MUSIC, "-t", total + 0.4, "-af", f"afade=t=out:st={total - 0.9:.2f}:d=1.2",
       "-ar", ch.SR, "-ac", 2, P / "tmp/music.wav")
click = ch.load_sfx("Mouse, Apple, Mighty Mouse, Click", -14)
tick = ch.load_sfx("Mouse, Apple, Mighty Mouse, Click", -19)
boom = ch.read_wav(P / "sfx/boom_low_hit.mp3")                              # her opening bomb (Epidemic Sound, sfx/CREDITS.txt)
boom *= 10 ** (-9 / 20) / max(1e-6, float(abs(boom).max()))
sfx = [(0.0, boom)]
sfx += [(s.t0 - 0.012, click) for s in sections[1:]]                       # every collage change
sfx += [(b[0] - 0.012, tick) for b in bigs if b[0] > 0.05 and all(abs(b[0] - s.t0) > 0.1 for s in sections)]
ch.mix(P / "tmp/voice_cut.wav", P / "tmp/mix.wav", total, music_wav=P / "tmp/music.wav", music_lu=-23, sfx=sfx)
master = ch.mux(video, P / "tmp/mix.wav", OUT / f"{NAME}.mp4")
subprocess.run([str(Path.home() / ".claude/skills/reel-studio/reel"), "post", str(master), "-o",
                str(OUT / f"{NAME}_POST.mp4"), "--phone"], check=True)
print("done:", OUT / f"{NAME}_POST.mp4")
