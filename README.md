# collage-hop-skill

A Claude Code skill that edits a vertical talking-head reel in the "hopping face over mood-board collages" style. The look:

- Every line gets its own full-screen, 6-piece **bento collage**: mixed sizes, bright, one colour palette, edge to edge.
- A **cut-out of the speaker's body** from the first frame, popping from seam to seam on spoken words. One size through the hook.
- **Big expanded-caps hook words** and **one-word yellow captions** (Helvetica Neue Bold, `#FAF68C`, never rounded).
- A **boom on the first frame**, and a **punch-in** only when the hook has a word to emphasize.
- A barely-there matching music track, with a **gentle click** on every collage change.

It also writes scripts for the format ("I'm allergic to boring. Here's everything that inspired me in …").

## What's inside

| Path | What it is |
|---|---|
| `SKILL.md` | The house rules and workflow Claude follows |
| `scripts/collage_hop.py` | The engine (pure PIL + numpy + ffmpeg); the parts are listed below |
| `scripts/music_bed.py` | Old synthesized bed. **Don't use it for posts**: generate a matching track instead |
| `references/reference-breakdown.md` | Breakdown of the reference reel the style comes from |
| `references/script-formula.md` | Script formula, plus the final Shenzhen script |
| `examples/quartz_build.py` | A full build: quartz → silicon → your phone, 46 s, 9 collages, plus two posting variations (`build.py main\|A\|B [notext]`) |

The engine (`scripts/collage_hop.py`) covers:

- Collages: palettes, bento layouts, palette grading.
- Her: the cut (spans, 1.1× speed), Apple Vision cut-outs, the hop planner.
- Words: captions and big hook words.
- Sound and picture: the renderer, the voice chain and the mix.

## Install

```bash
git clone https://github.com/vladasanadev/collage-hop-skill.git ~/.claude/skills/collage-hop
```

Requirements:

- **macOS**, because her cut-outs and face tracking use Apple Vision.
- Two companion skills: **reel-studio** (its Python venv, bundled ffmpeg, `face_center`, `vcut` and the `reel` CLI) and **yellow-captions** (the caption renderer).
- A sound-effects folder (`REEL_SFX_DIR`, default `~/Downloads/Whimsical Sound Effects`) for the click.
- Optional: Higgsfield for palette-matched AI tiles, ElevenLabs Music v2.5 tracks, and the Epidemic Sound boom.

## Use

Ask Claude for "the collage edit" or "my face moving around collages", or share a talking head and collages. To build by hand:

```bash
~/.claude/skills/reel-studio/reel run build.py stills   # layout-check PNGs
~/.claude/skills/reel-studio/reel run build.py          # full render, -14 LUFS post copy and phone copy
```
