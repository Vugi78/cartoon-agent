# SafeToon – Project Handover Package

**Owner:** Vugar Hasanov (QHSE Expert)
**Prepared:** 6 December 2026
**Purpose:** Give a new Claude agent (in another account) everything needed to continue producing SafeToon workplace-safety cartoons in exactly the same style, without access to the original conversation.

---

## 1. Project summary

SafeToon is a YouTube channel of short animated cartoons about workplace safety (HSE / SƏTƏM). Each episode shows a **mistake → its consequence → the safe way (best practice)**, with minimal on-screen text, bright cartoon visuals and a voiceover.

Key creative and production rules agreed with the owner:

| Rule | Detail |
| --- | --- |
| Language | Videos in English (AZ and RU versions planned later). Chat with the owner in Russian. |
| Music | **No music, ever.** Audio = voice only (owner's own TTS/voice tracks). Otherwise silent. |
| File names | No underscores in deliverable file names (use hyphens). |
| Style | Bright, flat "sticker" cartoon: thick dark outline (#1B2233) around characters, big heads, rosy cheeks, saturated backgrounds, sunburst title cards. |
| Format | 1920×1080, 30 fps, H.264 (CRF 18–19, preset veryfast), AAC 192 kbps audio, loudness −16 LUFS. |
| Brand | Wordmark "Safe" (orange-red #FF5A36) + "Toon" (white), yellow helmet on the "S". Slogan: "Safety at work — in cartoons". |

Contact shown in videos for business enquiries: info@qhseexpert.com (earlier versions used Vhasannov@hotmail.com).

---

## 2. What is in this package

| Path | What it is |
| --- | --- |
| `code/anim.py` | Base helpers: palette, easing, text, rounded rects, icons, background, hazard stripes, wipe transition, scene renderer. Also the first Russian trailer (SƏTƏM TV). |
| `code/anim_en.py` | English slide-style trailer (superseded, kept for reference). |
| `code/anim_en_logo.py` | Small SafeToon wordmark helper. |
| `code/story.py` | **Character rig v1**: articulated characters (hips, knees, shoulders, elbows, head), poses (walk, climb, flail, thumbs, wave), props, camera. First character cartoon. |
| `code/explainer.py` | **Character rig v2 (current style)**: sticker outlines, bigger heads, moods, speech bubbles, outlined text, sunburst/hills backgrounds. Channel explainer video "About the channel". |
| `code/lifting.py` | **Episode 1 – Lifting Operations** (5:01). Mobile crane rig, slings, loads, barriers, power lines, wind, gauges, rule cards, freeze-frame "wrong way", checklists. Best template for new episodes. |
| `code/logo.py` | Generates avatar, transparent logo and YouTube banner. |
| `code/grid.py` | Makes contact sheets of preview frames. |
| `voice/part1.mp3 … part8.mp3` | Owner's TTSMaker voice files for Episode 1 (blocks 01–29). |
| `voice/full.py` | Voice aligner: finds sentence pauses, maps them to script blocks (character-count model + dynamic programming). |
| `voice/map.json` | Final cut points (file, start, end) for each of the 29 blocks. |
| `voice/align.py`, `voice/build.py` | Earlier alignment / mixing drafts (reference). |
| `voice/mix-episode1.py` | Final mixing script used for the voiced Episode 1 (placement times included). |
| `script/E01-voiceover-script.txt` | The 29-block English narration with start times and max lengths. |
| `brand/` | SafeToon-avatar.png (1024²), SafeToon-logo.png (transparent 2400×900), SafeToon-banner.png (2560×1440). |

Final MP4 files are delivered separately (they are large):
SafeToon-E01-Lifting-Operations-voice.mp4 (final, voiced), SafeToon-E01-Lifting-Operations.mp4 (silent), SafeToon-about-the-channel.mp4, SafeToon-cartoon-EN.mp4, SafeToon-trailer-EN.mp4, SETEM-TV-trailer.mp4.

---

## 3. Environment needed

- Linux with **Python 3.11+**, **pycairo** (`pip install pycairo`), **Pillow**, **ffmpeg/ffprobe**.
- Fonts: **Inter** family (Inter, Inter Black, Inter SemiBold, Inter Medium) installed for fontconfig. Inter covers Latin, Cyrillic and Azerbaijani letters (Ə, ğ, ı, ş).
- No internet access is needed for rendering.

Put all files from `code/` in one working folder (they import each other: `lifting.py` → `explainer.py` → `story.py` → `anim.py`).

---

## 4. How rendering works

1. Every scene is a Python function `scene(ctx, t, D)` that draws one frame at time `t` (seconds) with **pycairo** on a 1920×1080 surface.
2. A scene list `SC = [(function, duration), …]` defines the episode.
3. `frame(idx, t)` draws the scene and adds the hazard-stripe **wipe transition** (0.55 s) at the start/end of each scene.
4. `render(idx)` pipes raw BGRA frames into ffmpeg → one MP4 per scene (`lf00.mp4`, `lf01.mp4` …), written to a temporary name and renamed when ffmpeg succeeds.
5. Scenes are joined with the concat demuxer and `-c copy`.

Commands (Episode 1 example):

```
python3 lifting.py still 3 10 preview.png          # one frame: scene 3 at t=10 s
python3 lifting.py render 0 1 3 5 7 9 11 &         # process A
python3 lifting.py render 2 4 6 8 10 12            # process B (2 CPU cores)
for i in $(seq -w 0 12); do echo "file 'lf$i.mp4'"; done > list.txt
ffmpeg -f concat -safe 0 -i list.txt -c copy -movflags +faststart SafeToon-E01-Lifting-Operations.mp4
```

Full render of a 5-minute episode takes about 15 minutes on 2 cores. **Always render a contact sheet of key frames first** (`still` + `grid.py`) and fix layout before the full render.

Known pitfall: `ctx.scale(0, 0)` raises "invalid matrix". All pop-in animations must use `max(k, 1e-3)` (already done in `lifting.py`).

---

## 5. Character system (explainer.py / story.py)

Pose = a dict created by `P0(**overrides)`:

| Key | Meaning |
| --- | --- |
| `x, y` | Hip position (world). Standing on ground `gy`: `y = gy − s·124`. |
| `s, f` | Scale (0.8 standard) and facing (1 right, −1 left). |
| `rot, tilt, head` | Whole-body rotation, torso lean, head tilt (radians). |
| `ll1/ll2, rl1/rl2` | Left/right leg: hip angle, knee bend. |
| `la1/la2, ra1/ra2` | Left/right arm: shoulder angle, elbow bend. Angle 0 = hanging down, π = straight up. |
| `lh, rh` | Hand shape: `open`, `point`, `thumb`. |
| `mood` | `happy, calm, talk, laugh, worried, shock, dizzy, sleep, yawn, love`. |
| `helmet, harness, hdy, gloves, sq, look` | Helmet on/off, harness, helmet drop offset, gloves, squash-and-stretch, eye direction. |

Helpers: `walk(p, phase)`, `move(p, t, t0, t1, x0, x1)`, `climb(p, phase)`, `flail(p, t)`, `thumbs(p)`, `wave(p, t)`, `hand_world(p)`, `to_world(p, lx, ly)`.
Draw with outline: `char(ctx, name, pose, t)` (explainer.py). The outline is made by drawing the character on an offscreen surface and stamping its alpha mask in 12 directions in #1B2233.

**Cast** (appearance in `SY.APP`):

| Name | Role in Episode 1 | Look |
| --- | --- | --- |
| Ali | Signaller (banksman), main host | Orange vest, blue shirt, yellow helmet |
| Boss | Lift Supervisor | Blue vest, white helmet, moustache |
| Leyla | Rigger | Lime vest, purple shirt, ponytail |
| Rauf | Crane operator (sits in cab) | Orange-red vest, green shirt, beard |
| Nika | Lift Planner / engineer | Teal vest, white helmet, glasses, long hair |
| Sam | New careless worker (makes the mistakes) | Yellow vest, magenta shirt, orange helmet |
| Kid, Wife | Family (explainer "goal" scene) | No PPE |

---

## 6. Episode template (as used in lifting.py)

1. Title card (sunburst, logo, episode number) – ~7 s
2. Meet the team (roles appear one by one) – ~18 s
3. Why it matters – ~12 s
4. **N rules × ~30 s each**: rule card (3.2 s, orange sunburst, icon, "RULE n", title) → WRONG WAY (red chip, mistake, consequence, freeze-frame with red tint, red X, one caption) → RIGHT WAY (green chip, best practice, info panel/gauge, then dimmed background with 3 green-check bullet chips)
5. Summary grid of all rules with ticks – ~16 s
6. Outro: logo, "Everyone goes home safe.", Subscribe button, cast waving – ~8 s

Consequences are always cartoon-like and non-graphic (stars, dust clouds, near misses, freeze before impact).

---

## 7. Voiceover workflow (Episode 1)

1. Claude writes the narration as numbered blocks with start time and maximum length (≈ 2.4 words per second). See `script/E01-voiceover-script.txt`.
2. The owner generates audio in **TTSMaker** (free plan allows commercial use, no attribution). He pastes several blocks at once, one block per paragraph, producing a few MP3 files.
3. `voice/full.py` detects pauses (`silencedetect noise=-38dB d=0.25`), estimates block boundaries from character counts, snaps them to pauses with dynamic programming and writes `map.json`. **Always sanity-check short blocks** (rule cards): one boundary in part 1 had to be corrected by hand (block 04 = 32.38–34.10 s, block 05 = 34.40–45.53 s).
4. `voice/mix-episode1.py` trims each block, adds 20–60 ms fades, places it at its start time with `adelay`, mixes, applies `loudnorm I=-16 TP=-1.5`, and muxes onto the silent video with `-c:v copy`.

Alternative with best voice quality: ElevenLabs paid Starter plan (commercial licence); the free plan is not allowed for monetised videos.

Known timing note: in Rule 6 (right way) the spoken words "Hoist. Lower. Stop. Emergency stop." come about 2 s after Ali shows each signal; they can be split and placed per gesture (gestures at 202.8, 205.0, 207.2, 209.4 s).

---

## 8. Ideas already discussed for next steps

- AZ and RU versions of Episode 1 (same video, new captions + voice).
- Thumbnail for Episode 1; Canva connector can be used for thumbnails, banners and promo posts.
- Next episode topics: Working at height, Electrical safety / LOTO, PPE, Fire safety, Confined spaces, Slips & trips.
- Custom videos for companies as a paid service (QHSE Expert).

---

## 9. Instructions for the new agent

1. Unpack this archive into the working directory; install pycairo, Pillow, ffmpeg and Inter fonts.
2. Run `python3 lifting.py still 7 22 test.png` to confirm the environment renders correctly.
3. For a new episode: copy `lifting.py`, keep the helpers (crane, characters, overlays), replace the rule scenes, and follow the template in section 6.
4. Respect the rules in section 1 (no music, English, hyphenated file names, sticker style).
5. Preview → fix → full render → join → add voice → send the MP4 to the owner.
