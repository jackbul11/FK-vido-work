---
name: luxury-ip-edit
description: >-
  End-to-end quiet-luxury vertical IP video editing workflow for talking-head footage in this repository.
  Use whenever the user asks to edit a new talking-head video with the project template, create an editing script
  matching the IMG_9301 style, sync an opening 1-3 sentence hook to BGM/开头.mp3 at 24.22s with a beat-synced
  B-roll montage, apply vertical up/down IP choreography with interactive-sentence close-ups, monochromatic
  color grading, breathing pauses, B-roll matching with Flow/Nano Banana fallback, and visual/audio QA.
---

# Quiet-Luxury Vertical IP Editing Workflow (`luxury-ip-edit`)

Reusable editorial and rendering runbook for `1080×1920 @ 60fps` vertical talking-head IP videos (e.g., `IMG_9301.MOV`, `IMG_9738.MOV`).

## Hard Rules (Never Violate)

1. **Script-First Gate**: ALWAYS analyze the footage and deliver a complete shot-by-shot editing script artifact (`RequestFeedback: true`) for user confirmation BEFORE generating AI assets or rendering video.
2. **Strict `24.22s` Opening Sync**: Select 1–3 strongest retention hook sentences from the raw video, place them at the start with `BGM/开头.mp3`, and set `intro_bgm_offset = 24.220 - hook_end` so the final syllable of the spoken hook lands **dead-on `24.220s`** of `BGM/开头.mp3`. Immediately run a `3.60s` (`24.22s–27.82s`) beat-synced montage using clips strictly from `素材/`, then transition into instrumental middle BGM (`BGM/中段.mp3` vocal-free splice).
3. **Vertical IP Choreography & Focal Center**:
   - **State A (IP UP & Zoomed `1.16x–1.26x`)**: IP occupies main frame & upper-center focal point (`Y_eye ≈ 35%`). **Mandatory for all interactive sentences (互动句), questions, hooks, and punchlines.**
   - **State B (IP DOWN Companion)**: IP glides smoothly (`0.42–0.48s` cubic ease) down into a rounded lower window; the **visual focal center stays locked in the upper content zone** (B-roll window, frosted monochromatic data/comparison card, animated curves, option cards).
   - **State C (IP Absent `0%`)**: Cut to full-screen empty shots during concrete visual scenes, rhythmic montage, emotional breathing room, NG jump-cut concealment, and whenever the speaker glances away/blinks.
4. **Asset Priority (Material Library First → Flow / Nano Banana Fallback)**: Match `素材/` clips first; only generate missing concrete/interior/metaphor scenes via **Flow** (dynamic video) or **Nano Banana** (`image-generator` 9:16 stills with subpixel Ken Burns motion).
5. **Monochromatic Palette & Breathing Rhythm**: Enforce one unified monochromatic color family across IP, `素材/`, AI shots, cards, and typography (no clashing neon hues). Engineer deliberate `0.35s–1.60s` breathing pauses and ≥35% visual negative space.

For detailed specs and verified pitfall workarounds, read:
- [Visual, Motion, Color & AI Prompt Spec](./references/visual-and-color-spec.md)
- [Audio, BGM Beats & Vocal-Free Splice Spec](./references/audio-and-bgm-spec.md)

---

## Step-by-Step Execution Procedure

### Step 1: Analyze Target Footage & B-Roll Inventory
1. Verify source video path, `BGM/` (`开头.mp3`, `中段.mp3`, `中段1.mp3`), `素材/`, `sfx/`, and `南西油墨宋.ttf`.
2. Run the reusable analysis helper to probe metadata, detect 10ms speech/clause boundaries, export compact 60s–90s listening MP3 chunks, and build a 2-second gaze/expression contact sheet:
   ```powershell
   python .agents/skills/luxury-ip-edit/scripts/analyze_footage.py "<source_video>" "<scratch_dir>"
   ```
3. Listen directly to every exported MP3 chunk via `read_file` to produce a 100% verbatim Chinese transcript, mark every NG/stumble/retake with exact millisecond cut points, and identify all **互动句 (interactive sentences)**.
4. Visually inspect the generated gaze contact sheet via `read_file` to map direct-eye-contact windows (State A) vs side-glance/blink windows (State B/C).
5. Review `素材/` clips visually (checking for watermarks or embedded text; see [visual-and-color-spec.md](./references/visual-and-color-spec.md)).

### Step 2: Draft Editing Script Artifact & Wait for Approval
Create a structured Markdown artifact (`editing_script_<stem>.md`, `UserFacing: true`, `RequestFeedback: true`) containing:
- Content diagnosis, exact NG excision table, and overall timeline diagram.
- Exact `24.22s` opening hook selection (recommend 3-sentence escalation hook if contiguous & zero-repetition, plus 1-sentence rapid alternative) with verified `intro_bgm_offset = 24.220 - hook_end`.
- 6-hit beat-synced montage shot list (`24.22s` breath card + hits at `24.73 / 25.16 / 25.58 / 26.00 / 26.43 / 26.85s`).
- Vocal-free middle BGM splice strategy.
- Monochromatic palette recommendation matched to the speaker's actual wardrobe/background (default: `sage-emerald` for outdoor green/dark outfits; `mocha-gold` for indoor warm wood/champagne setups).
- Full shot-by-shot storyboard table (output timecode, source timecode, verbatim line, pause duration, State A/B/C, visual source, overlays, SFX).
- Missing empty-shot AI generation list (exact 9:16 monochromatic prompts for Flow / Nano Banana).

**STOP and wait for user approval before proceeding to Step 3.**

### Step 3: Generate Missing Empty-Shot Visuals (If Needed)
- Invoke `image-generator` (Nano Banana) in parallel for approved missing empty shots (or ingest user-provided Flow clips). Lock every prompt to `9:16 vertical`, the chosen monochromatic palette, upper-third negative space, and `no text, no watermark`.
- Visually inspect every generated image via `read_file` before proceeding.

### Step 4: Build Single-Source-of-Truth Timeline & Master Audio
Create `scripts/build_audio_<stem>.py` modeled on [build_audio_9301.py](../../../scripts/build_audio_9301.py) and [audio-and-bgm-spec.md](./references/audio-and-bgm-spec.md):
- Snap every shot boundary to exact `60fps` frames and export `timeline_<stem>.json` as the single source of truth for both audio and video.
- Clean voice (`85Hz` HPF, warm presence EQ, gentle compression, `-15 dBFS` active RMS, de-clicked micro-fades).
- Sync `开头.mp3` at `intro_bgm_offset = 24.220 - hook_end`, ducking to `0.21` under hook speech and lifting to `0.78` at `24.220s`.
- Splice `中段.mp3` strictly on verified phase-locked instrumental downbeats (skipping English vocals at `~35s–58s` and `~78s+`) with speech-activity breathing sidechain (`0.21` under voice, `0.44` during pauses).
- Mix restrained CC0 SFX from `sfx/`.
- **Validation**: Export 4 short MP3 audit slices (`24.22s` drop, NG cuts, BGM splice, finale) and listen to ALL of them via `read_file` to verify zero vocal bleed, zero pops, and dead-on rhythm.

### Step 5: Conform CFR Mezzanine & Render 60fps Video
1. Conform the raw iPhone/VFR video ONCE to `1440×2560 @ 60.000fps CFR` mezzanine via GPU `h264_nvenc` (guarantees `0.000s` lip-sync and 25% lossless optical zoom headroom).
2. Create `scripts/render_video_<stem>.py` importing the reusable fast compositor from [engine.py](./scripts/engine.py) (`64³` 3D LUT color grading, `TightOverlay` ROI blending, cached drop-shadow rounded cards, smooth State A↔B vertical morph, subpixel Ken Burns).
3. Remember the `南西油墨宋.ttf` glyph rule: render `¥`, `–`, `→`, `↑`, `↓` with `STZHONGS.TTF`, never with `南西油墨宋.ttf`.
4. Render video via `h264_nvenc` (`1080×1920`, `60fps`, `bt709`) and mux with `master_<stem>.wav` (`AAC 256k 48kHz`, `+faststart`) into `<stem>_成片.mp4`.

### Step 6: Mandatory 30-Frame Visual & Technical QA
1. Run the QA storyboard extractor:
   ```powershell
   python .agents/skills/luxury-ip-edit/scripts/qa_storyboard.py "<final_mp4>" "<scratch_dir>"
   ```
2. Visually inspect BOTH generated 15-frame sheets (`qa_final_sheet_1.jpg`, `qa_final_sheet_2.jpg`) via `read_file`.
3. Verify:
   - Zero missing glyphs (`¥`, `–`, `↑`, `↓`, `→`) and zero clipped/overlapping text.
   - Upper titles clear speaker's hair crown (`Y ≈ 155–165px`); subtitles stay inside platform safe zones (`Y = 1595–1640px`) with crisp double-pass shadows over bright areas.
   - Zero leaked watermarks on `素材/` clips (`B11` cropped `≥1.10x`, `B05`/`B12`/`B14` avoided or cleanly cropped).
   - Cohesive monochromatic tone across every State A, B, and C shot.
4. Fix any visual flaw immediately and re-verify before final delivery.
