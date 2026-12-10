# Visual, Vertical Motion, Color & AI Prompt Specification

## 1. Canvas & Safe-Zone Geometry (`1080 × 1920 @ 60fps`)

- **Platform Safe Zone**: Keep all text and key graphics within `Y = 140 .. 1700px` (avoiding top status bar `<140px` and Douyin/WeChat Channels bottom caption bar `>1740px`).
- **Three-State Vertical IP System**:
  - **State A (IP UP & Dominant — 互动句 / 强钩子 / 金句落点)**:
    - Full-screen `(0, 0, 1080, 1920)`, `radius = 0`.
    - Optical zoom `1.16x–1.26x` from `1440×2560` mezzanine; lock speaker's eyes around **`Y ≈ 34%–36%`** (upper golden focal center).
    - Upper display headline sits cleanly **above hair crown at `Y = 155–165px`** (never colliding with hair).
    - Single-line breathing subtitle sits at **`Y = 1595px`**.
  - **State B (IP DOWN Companion — 视觉中心锁定上方内容区)**:
    - Background canvas: deep monochromatic gradient (`#0D1B17` or `#14110E`).
    - **Upper Visual Focal Box (`UPPER_BOX`)**: `x=70, y=155, w=940, h=880, radius=28` with `2px` hairline border. Holds moving B-roll windows, frosted data cards, horizontal comparison bars, live dual curves, or dual option cards.
    - **Lower IP Companion Box (`LOWER_IP`)**: `x=295, y=1085, w=490, h=500, radius=28`, cropped tightly around face/shoulders (`zoom ≈ 1.28x`, `y_eye ≈ 37%`), subtle hairline border + soft cached drop shadow.
    - Single-line breathing subtitle sits cleanly below IP at **`Y = 1640px`**.
  - **State A ↔ State B Vertical Transition**:
    - Continuous 60fps cubic ease-in-out (`0.42–0.48s`): interpolate `(x, y, w, h, radius)` and zoom smoothly while the upper focal card glides vertically (`dy = -36px → 0`) and fades in/out.
  - **State C (IP Absent `0%` — 纯空镜 / 蒙太奇 / 情绪留白)**:
    - 100% full-screen graded `素材/` footage or subpixel-smooth Ken Burns AI still.
    - Apply top/bottom dark monochromatic scrim (`SCRIM_STANDARD` or `SCRIM_HEAVY` for bright ceilings/glass) so upper-third editorial text (`Y = 220–245px`) and bottom subtitle (`Y = 1595px`) remain razor-sharp.

---

## 2. Monochromatic Color Presets (同色系色彩规范)

Never mix clashing hues (e.g., neon red + cyan + orange). Pick **ONE** monochromatic ramp aligned with the speaker's actual footage:

### Preset A: `sage-emerald`（静奢黛青 · 墨玉森绿 — 适用户外绿植 / 深色穿搭，如 `IMG_9301`）
| Role | Hex | RGB | Usage |
| :--- | :---: | :---: | :--- |
| Deep Background | `#0D1B17` | `(13, 27, 23)` | Canvas, breath cards, scrims, shadow tint |
| Card Container | `#1B362E` | `(27, 54, 46)` | Frosted glass panels (78%–90% alpha) |
| Structural Mid | `#4A6F62` | `(74, 111, 98)` | `1–2px` hairlines, chart grid, inactive bars |
| Accent Highlight | `#A7C3B7` | `(167, 195, 183)` | Sub-tags, rising trend lines, active borders |
| Primary Text | `#F2F6F4` | `(242, 246, 244)` | Main headlines & breathing subtitles |
| Restrained Focal | `#E2E6D5` | `(226, 230, 213)` | Key figures (`¥1500–2000`), signal words, CTAs |

- **IP Grade (`64³` 3D LUT)**: Selective HSV foliage grading (`H ∈ [22, 96]` shifted `+12` toward emerald-sage, saturation `-36%`, brightness `-11%`); **skin tones remain 100% untouched and luminous**.

### Preset B: `mocha-gold`（静奢摩卡 · 暖棕香槟 — 适用室内木质书房 / 暖调穿搭，如 `IMG_9738`）
| Role | Hex | RGB | Usage |
| :--- | :---: | :---: | :--- |
| Deep Background | `#14110E` | `(20, 17, 14)` | Obsidian-espresso canvas & scrims |
| Card Container | `#28211A` | `(40, 33, 26)` | Frosted warm espresso panels |
| Structural Mid | `#6B5947` | `(107, 89, 71)` | Fine hairlines, gridlines, muted labels |
| Accent Highlight | `#C6AE8A` | `(198, 174, 138)` | Champagne-bronze accent & trend arrows |
| Primary Text | `#F5F1EA` | `(245, 241, 234)` | Warm ivory headlines & subtitles |
| Restrained Focal | `#E6D5B8` | `(230, 213, 184)` | Key metrics, interactive questions, CTAs |

---

## 3. Typography & Verified Font Glyph Gotchas

- **Display Font**: `D:\天翼云盘下载\ai\南西油墨宋.ttf` — zero black stroke, clean soft double-pass shadow (`double_shadow=True`).
  - **CRITICAL GOTCHA**: `南西油墨宋.ttf` is **missing glyphs** for `¥`, `–`, `→`, `↑`, `↓`. ALWAYS render price ranges (`¥1500 – 2000`), directional badges (`租客选择权 ↑`), and chart axis labels using `C:\Windows\Fonts\STZHONGS.TTF`, and use `·` instead of `→` in `南西油墨宋` titles!
- **Subtitle Font**: `C:\Windows\Fonts\STZHONGS.TTF` (`50px` regular / `56px` emphasis on interactive lines, `double_shadow=True` so text stays legible over bright sunlit glass/wood).

---

## 4. `素材/` Asset Quality & Watermark Notes

- **Cleanest Vertical `1080×1920` Clips**:
  - `B04` 珠江新城夜景 (`12.5s`, CBD night skyline)
  - `B03` 夜景大桥素材 (`9.8s`, `1.5–3.0s` cool twilight blue-hour; `5.0–9.2s` warm amber traffic trails)
  - `B07` 棕榈泉山顶别墅 (`13.1s`, emerald lakeside luxury villas)
  - `B16` 高尔夫独栋别墅-楼王 (`11.0s`, emerald golf estate manor)
  - `B11` 启元2期实景示范区 (`18.2s`, curved glass facade `11–14s` + hotel lobby `15.5–18s`; **MUST apply `extra_crop >= 1.10`** to cleanly remove tiny bottom-right text)
- **Clean Vertical `720×1280` Clips**: `B01` 观宸千重锦 (dense urban residential towers), `B08` 来福士黄昏, `B17` 龙湖新江与城天钜 (`82.5s` river-view villas).
- **Clean Horizontal Clips (Center-Crop to `9:16`)**: `B02` 嘉陵江夕阳, `B06` 来福士暮色, `B09` 来福士空中连廊 (`1080p`), `B10` 保利高尔夫 (`338s`), `B13` 朝天门夜景 (`1080p`), `B15` 雾都夜画 (`5.5–12s` misty skyline).
- **Watermark / Text Caution**: Avoid `B05` (centered text mid-clip), `B12` (big text `"玫瑰园"` in final third — only `0–8s` clean), `B14` (top-right `"小陆看房"` watermark — requires `>=1.18x` crop).

---

## 5. Nano Banana / Flow Prompt Template

When `素材/` lacks a concrete scene (e.g., interiors, lifestyle, visual metaphors), lock every prompt to:
- `Vertical 9:16 photorealistic editorial photography / cinematography`
- Explicit monochromatic color hexes matching the active preset (`#0D1B17`, `#1B362E`, `#4A6F62`, `#A7C3B7`, `#F2F6F4` for `sage-emerald`; or `#14110E`, `#28211A`, `#6B5947`, `#C6AE8A`, `#F5F1EA` for `mocha-gold`)
- `Generous clean minimalist negative space in the upper third for typography`
- `35mm/50mm Architectural Digest / Kinfolk editorial lighting, subtle film grain, strictly NO text, NO logos, NO watermarks`
