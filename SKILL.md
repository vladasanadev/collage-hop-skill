---
name: collage-hop
description: Edit Vlada's (@vlada.asana) talking-head reels in the "hopping face over mood-board collages" style. Every line or topic gets its own full-screen 6-piece bento collage (mixed sizes, bright, all in one colour palette), edge to edge with no gutters. Her talking head is a cut-out of her body (no background) that pops from seam to seam round the collage on spoken words, sped up 1.1x; she is a cut-out from the first frame, one size through the hook, punching in only on an emphasized word. One-word captions in her yellow-captions style (Helvetica Neue Bold, #FAF68C, never rounded) sit on the darkest spot near her, and big expanded-caps hook words sit over her at the start. The sound is a barely-there matching ElevenLabs track with a gentle click on every collage change. Also writes the witty "I'm allergic to boring" style scripts for it and builds the collages (her own collages, palette-matched AI tiles, graded real photos). Use it whenever she asks for "the collage edit", "my face moving around collages", a mood-board / "things that inspired me" / explainer reel built from collages, "6-piece collages", "like the I rebuke the boring reel", or shares a talking head plus collages to cut this way, even if she doesn't name the skill.
---

# Collage hop

The reference reel is broken down in `references/reference-breakdown.md`. Read it once per session. Script rules and
a worked Shenzhen script are in `references/script-formula.md`. The first finished reel is
`examples/quartz_build.py`: quartz becoming your phone, 46 s at 1.1x, 9 collages (v4: cut-out from frame 1,
bento, bright tiles, yellow captions, opening boom, ElevenLabs track), plus posting variations A and B. Copy its
structure for every new reel.

Engine: `scripts/collage_hop.py`, pure PIL, numpy and ffmpeg. It runs with reel-studio's Python:
`~/.claude/skills/reel-studio/reel run build.py` (`build.py stills` renders layout-check PNGs only).
Music: a track generated to match the reel (Higgsfield ElevenLabs Music v2.5, instrumental; see radar-remakes SKILL.md "Music must be"). `scripts/music_bed.py` synthesizes a bed but sounds cheap: never use it for posts (her rule).

## The look (house rules for this style)
- **Collages:**
  - 1080×1920, exactly **6 pieces**, edge to edge, no gutters, no borders. The tiles never move.
  - **Bento by default** (her ask, 2026-12-08: "don't make all squares the same size, a bit messy on purpose"): `bento1`–`bento4` and their mirrors `bento1m`–`bento4m`. Six pieces of very different sizes whose seams never line up across columns.
  - The older even layouts (`grid`, `hero`, `stagger`, `tower`) are only for her own ready-made collages.
  - Change the layout from one collage to the next.
- **One palette per reel.** Every new tile is generated or graded inside it (`ch.PALETTES`).
  - `prism`: clear quartz, chrome, and iridescent pastel pink, lilac and aqua on black and pearl white.
  - `citrine`: warm amber.
  - Add a palette when a topic needs one, e.g. "chrome & neon" for Shenzhen.
  - **Mostly bright, high-key tiles** (her ask: "even more bright photos, same colour palette"). Generate with `prompt_light` plus "bright, airy, high-key", and use at most one or two dark tiles per collage for depth. Her black jacket gives the captions their dark backdrop.
  - Her own ready-made collages go in **as she made them** (`collage_from_image`). If one breaks the palette, place it where the story allows and tell her.
- **Her cut-out (her correction, 2026-12-08: "not a square of her, but a cutout of just her body"):**
  - Face and body, no background: Apple Vision person masks for every kept frame (`ch.cutout_masks`, ~1 s/frame,
    6 at a time, cached in `tmp/alpha`). Person mode keeps the phone and rock in her hands and drops the chair.
  - Fixed source crop (`ch.cut_box`): full frame width, from just above her head to mid-chest. She moves naturally
    inside it; nothing tracks or jitters. Masks are smoothed over 3 frames and choked slightly (no room fringe).
  - Sizes `ch.CUT_W`: S 440, M 540, L 680, XL 900 px wide, mixed at random (XL at most once per collage, never the
    same size twice in a row). That size play is most of the "more dynamic" she asked for.
  - She **stands on a seam**: the box bottom sits on a tile edge, a tile's middle or the frame bottom. Her head and
    chin stay in the safe zone.
  - Each hop **pops** her in from the seam (scale 0.86 → 0.97 → 1.03 → 1.0 over 4 frames), with a soft shadow at 30%.
  - It **hops** on a word start every 0.6–1.3 s. It always hops on a collage change and **on every splice**, which is how jump cuts disappear. Each spot is at least 300 px from the last.
- **The hook (her note, 2026-12-08, v4):**
  - She is a **cut-out from the very first frame**: no square window, no room background in the first seconds.
  - **One size through the hook** (one big XL shot, `Section(big=[(0, t_end, "cut", "XL")])`): no pop, no size jump.
  - A **punch-in only when the hook has a word she emphasizes** ("I'm allergic to BORING"). Use
    `render(..., zooms=[(t_word, t_end, 1.12)])`: she eases up about 12% from the seam over 0.17 s, holds, and eases
    back. With no emphasized word (the quartz hook) there is no zoom at all.
  - A splice inside the hook: keep the size and slide her across instead (`(t0, t1, "cut", "XL", "L")` then
    `"R"`), so the hop hides the jump cut.
  - The square window (`"box"`) is only for when she asks for it again. The punchline stays cut-out only, XL and L
    alternating. Big shots never pop.
- **Speed:** `Cut(..., speed=1.1)`. 1.1 is her safe pick; 1.2 only if it still sounds natural. Frames are dropped
  evenly (never blended) and the voice is time-stretched with `atempo` (pitch kept), so lip sync stays exact.
- **Captions: her yellow-captions style, bigger. Never rounded (her global rule, 2026-12-08).**
  - One word at a time, lowercase, Helvetica Neue Bold 84 px (`ch.CAPTION_SIZE`; her yellow-captions base is 51),
    `#FAF68C`, tracking −9%, faint bloom. No outline, no box (`ch.caption_word` uses `yellow_captions.render_part`).
  - Placement per hop (static while she's there): the darkest of her chest, lower jacket, the reference's y≈1384
    line, or under her. Never on her face. Her black jacket is usually the spot.
  - If no spot near her is dark (pearl tiles, her hand over the jacket), the word gets a soft dark halo. The
    renderer warns about each one; look at those frames.
  - None while big words are up.
- **Big words:**
  - SF Pro Expanded Black (width axis 150) caps, up to 2 lines.
  - Colours cycle through the palette's `hook` colours (white, pink, aqua, lemon).
  - Placed over the big window's lower part, so her face stays clear. No outline, no shadow.
  - One chunk per spoken phrase ("YOUR PHONE" / "BECAUSE OF" / "THIS ROCK.").
- **Sound:**
  - Voice chain: high-pass 75 Hz, light de-noise, −2 dB at 250 Hz, +2 dB at 3.5 kHz, de-esser, gentle compression.
  - A matching, good-sounding ElevenLabs track **23 LU under the voice**, ducked 3 dB more under speech. She wants it "very unnoticeable", but it must be there, and it must sound good where it's heard.
  - Generate 2 takes (duration ≥ video + 8 s), check them with `radar-remakes/track_info.py`, and take the one at full energy from its first beat. Start on that beat and fade out over the last second.
  - **A bomb/boom on the very first frame** (her ask). Epidemic Sound "Designed, Boom, Low Hit" via Higgsfield `search_sound_effects` / `download_sound_effect`, peak about −17 dBFS, 1.3 s long with a fade from 0.45 s, so it hits under her voice, not over it. Download it fresh for each new video, as the licence requires.
  - A gentle click (Mighty Mouse click at −14 dBFS) on every collage change, and a softer one (−19) on big-word changes. No whooshes or pops beyond the opening boom.
  - Final level −14 LUFS via `reel post`.
- **Quality never drops:**
  - Picture is rendered once, H.264 crf 14 preset slow, bt709-tagged, 30 fps (her camera's rate).
  - `post` copies the picture untouched.
  - Every tile and window is a downscale. `cover()` and the renderer warn on any upscale, so find a bigger source rather than ship it.

## Workflow
1. **Intake.**
   - Make a project with `reel project <slug>` and copy the talking head and her collages into `source/`.
   - Transcribe with `reel transcribe`.
   - Make a 2 s contact sheet. Measure silences (RMS, 20 ms) to find retakes: whisper often swallows a restart into one long word, e.g. "out@61.9–65.6".
2. **Cut.**
   - List the kept spans (`SPANS`): the **last clean take** of each line, sentence gaps under about 0.3 s.
   - `ch.Cut` snaps every edge to the quietest 10 ms and to whole frames, so picture and voice stay frame-exact.
3. **Map lines to collages.**
   - One collage per line or topic, 3.5–9 s each. A new topic starts on a splice where possible.
   - Write the table (line · collage idea · layout · tile sources) and show it to her if she's around. For a trial she asked for, go ahead and say what you chose.
4. **Tiles.** Use her own collages first. Then:
   - **AI tiles in palette:**
     - Higgsfield `generate_image_batch`, model `gpt_image_2_6`, quality `high`, resolution `2k`, about 2 credits each.
     - Prompt = subject + the palette's `prompt_dark` or `prompt_light`.
     - Aspect: 4:5 for half tiles, 9:16 for tall, 16:9 for hero strips.
     - Tell her the credit spend.
   - **Real photos** of real places or things:
     - `reel stock "<query>" --provider commons|openverse` (free licences, credits recorded).
     - Use them with `tile(..., grade=True)`, or a number like 1.7 when far off-palette.
     - Places she actually went (Huaqiangbei) should be real photos, ideally hers.
   - No Pinterest or Cosmos scraping: neither has an API key here, and their images aren't licensed for her reels.
   - Check `collages_sheet.jpg` before going on.
5. **Build.**
   - Copy `examples/quartz_build.py`.
   - Fill in `SPANS`, the `words` sources, collages, sections, big words and the click list.
   - Run with `stills` first and look at full-size stills of the hook and at least two hops.
6. **Render and post.**
   - The full build writes `out/<name>.mp4`, then runs `reel post … --phone`, which levels to −14 LUFS and makes a phone copy under 30 MB.
   - Send the `_phone` file with SendUserFile.
   - Add her new footage to the footage library (`footage-library` skill).

## Checks before sending
- Look at frames on both sides of every collage change and every splice. She must move on each splice.
- Look at each frame the renderer flags with a dark halo, and at least one full-size cut-out edge (hair, hands).
- Captions and windows stay inside x 36–1044, y 236–1478.
- No word sits on her eyes or mouth. Big words go over her chest.
- The music is audible only in pauses. The clicks are soft but present.
- Duration equals the cut plus the 0.35 s tail, with an exact frame count.

## Posting variations (her rule: Instagram must see each as a different video)
`examples/quartz_build.py` builds every version from one file: `build.py main|A|B [notext] [stills|audio]`.
- **Each variation changes:**
  - the hook: a different line as the cold open, e.g. the punchline or the "I'm in Shenzhen" line
  - line order and length (drop a line or two)
  - the music: a new ElevenLabs take
  - the bento layout of every collage, and tile order so the big slots get big sources
  - the hop seed
  - a light grade (`render(look=...)`: cooler or warmer)
  - the cover
- The cold open follows the hook rules above: one still XL cut-out, big words in chunks, no zoom unless a word is emphasized.
- Cut off a leading "And" at a measured dip, not a guess.
- **`notext`** renders the same cut with no captions and no big words (she asked for these too). The sound is the same, minus the soft ticks on big-word changes.
- Stage the text versions on the dashboard (add-dashboard skill), each with its own captions and cover. Put the slot she
  asked for in the title. She sets the time and approves; you never schedule, approve or post.

## Revisions
- Keep earlier cuts as separate files (`_v1`, `_v2`).
- Change only what she asked for.
- A different hop pattern is just a new `seed` in `plan_hops`. `plan_hops(kind="box")` brings back the v1 square window.
