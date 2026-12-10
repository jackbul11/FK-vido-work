# Audio, BGM Beat Sync & Mixing Specification

## 1. `BGM/开头.mp3` Exact Beat Map (`27.820s`, `142.0 BPM`)

Beat interval = `0.4225s` (1 bar = `1.690s`).

### Pre-Drop Phrase Downbeats (Choose `hook_end` to Align Cleanly!)
| `开头.mp3` Start Offset | Distance to `24.22s` (Target `hook_end`) | Musical Feel |
| :---: | :---: | :--- |
| `11.85s` / `12.06s` | `12.37s` / `12.16s` | Full emotional swell climb (ideal for **3-sentence escalation hook**) |
| `15.44s` | `8.78s` | Mid-length build (ideal for **2-sentence hook**) |
| `18.82s` / `19.68s` | `5.40s` / `4.54s` | Rapid ramp into fill (ideal for **1-sentence rapid hook**) |

**Alignment Formula (Mandatory)**:
```python
intro_bgm_offset = 24.220 - hook_end  # where hook_end is the exact frame-snapped end of spoken opening hook
```
- Before `hook_end`: duck `开头.mp3` smoothly to `gain = 0.21` (`0.35s` fade-in at `t = 0`).
- At `hook_end - 0.06s → hook_end + 0.04s`: ramp smoothly up to **`gain = 0.78`** right as `24.22s` hits!

### Post-`24.22s` Beat-Synced Montage Grid (`3.600s` total)
| Local Montage Time | `开头.mp3` Time | Acoustic Event | Recommended Visual Treatment |
| :---: | :---: | :--- | :--- |
| `0.00s – 0.51s` | `24.22s – 24.73s` | **Silent breath vacuum** (`rms ≈ 0.02`) | Minimalist dark negative-space title card (subtle `0.98→1.04x` breath zoom) |
| `0.51s – 0.94s` | `24.73s – 25.16s` | **Hit #1** (heavy low kick) | `素材/` Cut #1 + punch-zoom `1.09→1.01x` + 2-frame soft flash + subtle trailer boom |
| `0.94s – 1.36s` | `25.16s – 25.58s` | **Hit #2** (bass kick) | `素材/` Cut #2 + punch-zoom |
| `1.36s – 1.78s` | `25.58s – 26.00s` | **Hit #3 (PEAK `rms=0.415`)** | Strongest landmark aerial `素材/` Cut #3 + punch-zoom + 2-frame flash + punch thud |
| `1.78s – 2.21s` | `26.00s – 26.43s` | **Hit #4** (kick) | `素材/` Cut #4 + punch-zoom |
| `2.21s – 2.63s` | `26.43s – 26.85s` | **Hit #5** (impact) | `素材/` Cut #5 + punch-zoom |
| `2.63s – 3.60s` | `26.85s – 27.82s` | **Hit #6 + natural ring-out** | `素材/` Cut #6 slow ease-out + final `0.42s` soft blur & fade into middle BGM |

---

## 2. `BGM/中段.mp3` Vocal-Free Phase-Locked Splice (`79.386s`, `103.0 BPM`)

- **CRITICAL GOTCHA**: `中段.mp3` contains loud English male vocals from **`~35.2s – 58.1s`** AND a vocal breath pickup at **`~78.1s – 79.38s`**. Never let those overlap Chinese speech!
- Beat period = `0.5825s` (4-beat bar = `2.330s`). Verified kick downbeats:
  - Pre-vocal pure piano + warm beat: `0.00s – 30.50s` (stop strictly by `30.79s` before vocal enters!)
  - Post-vocal pure orchestral strings climax: `58.46s – 77.10s` (stop strictly by `77.39s` before tail vocal pickup!)
- **Seamless Looping Recipe** (`0.58s` equal-power cosine crossfade, `0` audible seam, extends effortlessly to any video length `45s–180s`!):
  - Slice A: `0.00s – 30.79s` (`30.79s`, crystalline piano → warm beat)
  - Slice B: `58.17s – 77.39s` (`19.22s`, lush instrumental strings)
  - Repeat Slice C (`62.83s – 77.39s`, `14.56s`, exact 6-bar progression) as many times as needed to cover total duration!
- Start `中段.mp3` at `montage_end - 0.25s` (`0.70s` fade-in), low-pass gently at `10.5 kHz`, and fade out over the final `2.60s`.

---

## 3. Voice Polish, Breathing Sidechain & SFX Guidelines

1. **Voice Chain** (`48kHz` stereo centered mono):
   `highpass=f=85,lowpass=f=13500,equalizer=f=240:t=q:w=1.2:g=-1.8,equalizer=f=3200:t=q:w=1.4:g=2.0,acompressor=threshold=-20dB:ratio=2.4:attack=8:release=110:makeup=2.5dB,alimiter=limit=0.92`
   Normalize active speech RMS to `-15.0 dBFS`, apply `25ms` fade-in / `35ms` fade-out at non-contiguous cut boundaries (zero clicks/pops).
2. **Breathing Sidechain**:
   Compute 100Hz speech activity from the assembled voice track with `attack = 0.10s`, `release = 0.48s`. Modulate middle BGM gain smoothly between `0.21` (under speech) and `0.44` (during intentional pauses & silent B-roll breaths), with a subtle `+0.14` emotional lift in the final `3.0s` outro.
3. **Restrained CC0 SFX (`sfx/`)**:
   Keep SFX gains quiet and refined (`0.07–0.18` for whooshes/bops/pops/bells; `0.28–0.34` max for `24.73s` montage boom and major warning sub-impact). Never let SFX overpower speech.
4. **Mandatory Audio QA Check**:
   Always export 4 short MP3 audit clips (`24.22s` drop, NG seams, BGM splice seam, finale fade) and listen directly via `read_file` before starting video render.
