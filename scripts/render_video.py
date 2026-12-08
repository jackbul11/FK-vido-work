import os
import re
import math
import json
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import List, Tuple, Optional
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

SCRATCH = r"C:\Users\chenc\.gemini\antigravity-cli\brain\34ab1cc1-fc0d-46b2-a260-c43d99cc1fe5\scratch"
ASSETS = os.path.join(SCRATCH, "assets")
OVERLAYS = os.path.join(SCRATCH, "overlays")
SEGMENTS = os.path.join(SCRATCH, "segments")
AUDIO_DIR = os.path.join(SCRATCH, "audio")
for d in (OVERLAYS, SEGMENTS, AUDIO_DIR):
    os.makedirs(d, exist_ok=True)

FFMPEG = r"D:\tool\autocut\ffmpeg.exe"
SRC_VIDEO = r"D:\天翼云盘下载\ai\12.mp4"
SRC_SRT = r"D:\天翼云盘下载\ai\12月8日.srt"
FINAL_OUT = r"D:\天翼云盘下载\ai\12_成片.mp4"

W, H = 1080, 1920
FPS = 60

FONT_SUBTITLE = r"C:\Windows\Fonts\STZHONGS.TTF"
FONT_DISPLAY = r"D:\天翼云盘下载\ai\南西油墨宋.ttf"
FONT_SERIF = FONT_DISPLAY
FONT_BOLD = FONT_DISPLAY
FONT_BLACK = FONT_DISPLAY
FONT_FALLBACK = r"C:\Windows\Fonts\STZHONGS.TTF"

_font_cache = {}
def get_font(path, size):
    key = (path, size)
    if key not in _font_cache:
        try:
            _font_cache[key] = ImageFont.truetype(path, size)
        except Exception:
            _font_cache[key] = ImageFont.truetype(FONT_FALLBACK, size)
    return _font_cache[key]


def draw_text_shadow_outline(base_img, xy, text, font, fill=(255, 255, 255, 255),
                             outline_color=(0, 0, 0, 235), outline_w=0,
                             shadow_offset=(3, 6), shadow_blur=9, shadow_alpha=215,
                             glow_color=None, glow_radius=0):
    """Draw razor-sharp text with clean multi-pass drop shadow (zero outline when outline_w=0)."""
    x, y = int(xy[0]), int(xy[1])
    # Clean drop shadow (double-pass when no outline for rich crisp readability)
    if shadow_blur > 0 and shadow_alpha > 0:
        sh = Image.new("RGBA", base_img.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        if outline_w > 0:
            sd.text((x + shadow_offset[0], y + shadow_offset[1]), text, font=font,
                    fill=(0, 0, 0, shadow_alpha), stroke_width=outline_w + 1,
                    stroke_fill=(0, 0, 0, shadow_alpha))
        else:
            sd.text((x + shadow_offset[0], y + shadow_offset[1]), text, font=font,
                    fill=(0, 0, 0, shadow_alpha))
        sh_wide = sh.filter(ImageFilter.GaussianBlur(radius=shadow_blur))
        base_img.alpha_composite(sh_wide)
        if outline_w == 0:
            # Tighter core shadow right beneath text for sharp contrast without any stroke
            sh_tight = sh.filter(ImageFilter.GaussianBlur(radius=max(2, shadow_blur // 3)))
            base_img.alpha_composite(sh_tight)

    # Optional glow (disabled for shadow-only display text)
    if glow_color is not None and glow_radius > 0:
        gl = Image.new("RGBA", base_img.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(gl)
        gd.text((x, y), text, font=font, fill=glow_color)
        gl = gl.filter(ImageFilter.GaussianBlur(radius=glow_radius))
        base_img.alpha_composite(gl)

    draw = ImageDraw.Draw(base_img)
    if outline_w > 0:
        draw.text((x, y), text, font=font, fill=fill,
                  stroke_width=outline_w, stroke_fill=outline_color)
    else:
        draw.text((x, y), text, font=font, fill=fill)


def text_size(text, font):
    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbox = dummy.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


# ============================================================
# 1. Parse SRT and fix minor awkward line breaks
# ============================================================
def parse_srt(path):
    with open(path, encoding="utf-8-sig") as f:
        blocks = re.split(r"\r?\n\r?\n", f.read().strip())
    cues = []
    for b in blocks:
        lines = [l.strip() for l in b.splitlines() if l.strip()]
        if len(lines) >= 3:
            m = re.match(r"(\d+:\d+:\d+,\d+)\s*-->\s*(\d+:\d+:\d+,\d+)", lines[1])
            if m:
                def to_s(ts):
                    h, mi, s = ts.split(":")
                    s, ms = s.split(",")
                    return int(h) * 3600 + int(mi) * 60 + int(s) + int(ms) / 1000.0
                idx = int(lines[0])
                t0, t1 = to_s(m.group(1)), to_s(m.group(2))
                txt = " ".join(lines[2:])
                # Fix cue 30-31 awkward split "觉得自己 / 的房子..."
                if idx == 30 and txt == "别一听线上就觉得自己":
                    txt = "别一听线上就觉得"
                elif idx == 31 and txt == "的房子被全网扒光了":
                    txt = "自己的房子被全网扒光了"
                cues.append((idx, t0, t1, txt))
    return cues


def render_bottom_subtitle_png(text, out_path, big_emphasis=False):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fsize = 64 if big_emphasis else 56
    font = get_font(FONT_SUBTITLE, fsize)
    tw, th = text_size(text, font)
    x = (W - tw) // 2
    y = 1285 - th // 2
    fill = (255, 240, 195, 255) if big_emphasis else (255, 255, 255, 255)
    draw_text_shadow_outline(
        img, (x, y), text, font,
        fill=fill, outline_color=(10, 10, 10, 230), outline_w=3,
        shadow_offset=(0, 5), shadow_blur=7, shadow_alpha=200
    )
    img.save(out_path)


# ============================================================
# 2. Shot 03 Emotion Impact Text (BEHIND person cutout! Shadow only, no stroke)
# ============================================================
def render_shot03_text_png(text, out_path, tilt_deg=-7):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # Huge tilted bold crimson red text placed behind the speaker's head/shoulders (like ref 00:08 '搞我?')
    font = get_font(FONT_DISPLAY, 248)
    tw, th = text_size(text, font)
    pad = 90
    txt_canvas = Image.new("RGBA", (tw + pad * 2, th + pad * 2), (0, 0, 0, 0))
    draw_text_shadow_outline(
        txt_canvas, (pad, pad), text, font,
        fill=(224, 24, 24, 255),
        outline_w=0,
        shadow_offset=(6, 12), shadow_blur=18, shadow_alpha=235
    )
    rotated = txt_canvas.rotate(tilt_deg, resample=Image.Resampling.BICUBIC, expand=True)
    rw, rh = rotated.size
    x = (W - rw) // 2
    y = 148
    img.alpha_composite(rotated, (max(-60, x), max(0, y)))
    img.save(out_path)


# ============================================================
# 3. Shot 05 Big Title Overlay ("竞价过程公开" / "不等于隐私暴露") - Shadow only
# ============================================================
def render_shot05_title(stage, out_path):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    f1 = get_font(FONT_DISPLAY, 130)
    f2 = get_font(FONT_DISPLAY, 130)

    t1 = "竞价过程公开"
    w1, h1 = text_size(t1, f1)
    y1 = 790 if stage == 1 else 705
    draw_text_shadow_outline(
        img, ((W - w1) // 2, y1), t1, f1,
        fill=(255, 255, 255, 255), outline_w=0,
        shadow_offset=(5, 10), shadow_blur=14, shadow_alpha=235
    )

    if stage >= 2:
        t2 = "不等于隐私暴露"
        w2, h2 = text_size(t2, f2)
        y2 = 915
        draw_text_shadow_outline(
            img, ((W - w2) // 2, y2), t2, f2,
            fill=(255, 96, 36, 255), outline_w=0,
            shadow_offset=(5, 10), shadow_blur=14, shadow_alpha=240
        )
    img.save(out_path)


# ============================================================
# 4. Shot 11 Cyan Glass Card ("线下短板 ▸" + 4 items) - 南西油墨宋, shadow only
# ============================================================
def render_shot11_card(visible_count, out_path):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    header_font = get_font(FONT_DISPLAY, 112)
    hx, hy = 135, 590
    draw_text_shadow_outline(
        img, (hx, hy), "线下短板", header_font,
        fill=(248, 255, 255, 255),
        outline_w=0,
        shadow_offset=(4, 8), shadow_blur=12, shadow_alpha=225
    )
    chev = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd = ImageDraw.Draw(chev)
    cd.rectangle([610, 622, 630, 696], fill=(40, 225, 245, 215))
    cd.polygon([(650, 618), (704, 659), (650, 700)], fill=(40, 225, 245, 230))
    img.alpha_composite(chev.filter(ImageFilter.GaussianBlur(radius=6)))
    img.alpha_composite(chev)

    cx0, cy0, cx1, cy1 = 178, 760, 948, 1345
    panel = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(panel)
    pd.rounded_rectangle([cx0, cy0, cx1, cy1], radius=12, fill=(10, 155, 205, 148))
    pd.rounded_rectangle([cx0, cy0, cx1, cy1], radius=12, outline=(120, 245, 255, 115), width=2)
    img.alpha_composite(panel)

    bar = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bar)
    bd.rectangle([138, 745, 148, 1360], fill=(120, 250, 255, 255))
    img.alpha_composite(bar.filter(ImageFilter.GaussianBlur(radius=10)))
    img.alpha_composite(bar)

    item_ys = [815, 945, 1075, 1205]
    if visible_count >= 1:
        py = item_ys[min(visible_count - 1, 3)] + 32
        tri = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(tri).polygon([(126, py - 20), (170, py), (126, py + 20)], fill=(255, 255, 255, 255))
        img.alpha_composite(tri)

    items = [
        "1，客源局限本地",
        "2，买家数量有限",
        "3，反复压价 被动让步",
        "4，成交周期不可控",
    ]
    item_font = get_font(FONT_DISPLAY, 64)
    for idx in range(min(visible_count, len(items))):
        draw_text_shadow_outline(
            img, (215, item_ys[idx]), items[idx], item_font,
            fill=(255, 255, 255, 255),
            outline_w=0,
            shadow_offset=(3, 6), shadow_blur=9, shadow_alpha=215
        )
    img.save(out_path)


# ============================================================
# 5. Shot 14 Canton Tower Dusk Orange Card - 南西油墨宋, shadow only
# ============================================================
def render_shot14_card(stage, out_path):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    f_lg = get_font(FONT_DISPLAY, 142)
    f_md = get_font(FONT_DISPLAY, 118)
    orange = (242, 138, 42, 255)
    red_orange = (255, 95, 38, 255)

    lines1 = [("阿里商拍", f_lg, orange, 510), ("业主自愿委托", f_md, orange, 690)]
    for txt, fnt, col, yy in lines1:
        tw, _ = text_size(txt, fnt)
        draw_text_shadow_outline(
            img, ((W - tw) // 2, yy), txt, fnt,
            fill=col, outline_w=0,
            shadow_offset=(6, 10), shadow_blur=14, shadow_alpha=235
        )
    if stage >= 2:
        t3 = "不是法拍"
        tw, _ = text_size(t3, f_lg)
        draw_text_shadow_outline(
            img, ((W - tw) // 2, 975), t3, f_lg,
            fill=red_orange, outline_w=0,
            shadow_offset=(6, 10), shadow_blur=16, shadow_alpha=240
        )
    img.save(out_path)


# ============================================================
# 6. PiP Right-Side Kinetic Typewriter Renderer - 南西油墨宋, shadow only
# ============================================================
COLOR_MAP = {
    "white":  (255, 255, 255, 255),
    "red":    (255, 52, 46, 255),
    "orange": (255, 152, 46, 255),
    "gold":   (255, 224, 118, 255),
    "cyan":   (115, 240, 255, 255),
}

def render_typewriter_png(visible_lines, show_cursor, out_path, start_y=600):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    x0 = 582
    y = start_y
    last_xy_end = None
    last_h = 60

    for idx, (txt, ckey, fsize, gap) in enumerate(visible_lines):
        y += gap
        adj_size = int(fsize * 1.05)
        font = get_font(FONT_DISPLAY, adj_size)
        col = COLOR_MAP.get(ckey, (255, 255, 255, 255))
        if txt:
            draw_text_shadow_outline(
                img, (x0, y), txt, font,
                fill=col, outline_w=0,
                shadow_offset=(4, 7), shadow_blur=10, shadow_alpha=230
            )
            tw, th = text_size(txt, font)
        else:
            tw, th = 0, int(adj_size * 0.95)
        last_xy_end = (x0 + tw + 8, y + 6)
        last_h = int(adj_size * 0.98)
        y += int(adj_size * 1.26)

    if show_cursor and last_xy_end is not None:
        cx, cy = last_xy_end
        cw = 28
        ch = last_h
        if cx + cw < W - 18:
            cur = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ImageDraw.Draw(cur).rectangle([cx, cy, cx + cw, cy + ch], fill=(255, 255, 255, 248))
            img.alpha_composite(cur)

    img.save(out_path)


def generate_typewriter_sequence(prefix, screens, shot_t0, shot_t1, click_times_out):
    """
    screens: list of dicts:
      {
        'start': float (global video time),
        'end': float (global video time),
        'start_y': int,
        'lines': [
           (appear_time, text, color_key, fsize, gap_before, char_step_sec)
        ]
      }
    Returns list of (local_t0, local_t1, png_path) covering [0, shot_t1 - shot_t0].
    """
    events = []  # list of (global_t, screen_idx, visible_lines_state, show_cursor)

    for s_idx, scr in enumerate(screens):
        lines = scr["lines"]
        s_start = scr["start"]
        s_end = scr["end"]
        sy = scr.get("start_y", 610)

        # Build timeline of incremental states within this screen
        # Initial blank cursor at s_start if first line starts slightly later
        cur_states = []
        built_lines = []  # completed lines so far
        for l_idx, (l_t0, txt, ckey, fsize, gap, step) in enumerate(lines):
            # Reveal character by character
            n_chars = len(txt)
            # Ensure we don't spill past next line or screen end
            next_t = lines[l_idx + 1][0] if l_idx + 1 < len(lines) else s_end
            avail = max(0.25, next_t - l_t0 - 0.12)
            eff_step = min(step, avail / max(1, n_chars))
            for k in range(1, n_chars + 1):
                t_char = l_t0 + (k - 1) * eff_step
                if t_char >= s_end - 0.04:
                    break
                st = list(built_lines) + [(txt[:k], ckey, fsize, gap)]
                is_last_char = (k == n_chars and l_idx == len(lines) - 1)
                cur_states.append((t_char, sy, st, not is_last_char))
                click_times_out.append(t_char)
            built_lines.append((txt, ckey, fsize, gap))

        # Final clean state without cursor shortly after last char
        if cur_states:
            last_t = cur_states[-1][0]
            if last_t + 0.35 < s_end:
                cur_states.append((last_t + 0.35, sy, list(built_lines), False))

        # Convert cur_states into intervals clipped to [s_start, s_end]
        for i, (t_ev, sy_ev, st_ev, cursor_ev) in enumerate(cur_states):
            t_next = cur_states[i + 1][0] if i + 1 < len(cur_states) else s_end
            t_a = max(shot_t0, t_ev)
            t_b = min(shot_t1, t_next)
            if t_b - t_a < 0.02:
                continue
            png_path = os.path.join(OVERLAYS, f"{prefix}_s{s_idx}_k{i:03d}.png")
            render_typewriter_png(st_ev, cursor_ev, png_path, start_y=sy_ev)
            events.append((t_a - shot_t0, t_b - shot_t0, png_path))

    return events


# ============================================================
# 7. Helper: Build an Overlay Video Stream from Timed PNGs
#    Super fast via ffmpeg concat demuxer (RGBA -> yuva420p or png codec)!
# ============================================================
def build_overlay_mov(shot_name, dur, timed_pngs):
    """
    timed_pngs: list of (t0, t1, png_path) within [0, dur].
    Creates a lightweight lossless-alpha .mov (qtrle) covering exact [0, dur].
    """
    blank_png = os.path.join(OVERLAYS, "_blank.png")
    if not os.path.exists(blank_png):
        Image.new("RGBA", (W, H), (0, 0, 0, 0)).save(blank_png)

    timed_pngs = sorted(timed_pngs, key=lambda x: x[0])
    concat_lines = []
    cur = 0.0
    for t0, t1, p in timed_pngs:
        t0 = max(cur, min(dur, t0))
        t1 = max(t0, min(dur, t1))
        if t0 - cur > 0.008:
            concat_lines.append((blank_png, t0 - cur))
        if t1 - t0 > 0.008:
            concat_lines.append((p, t1 - t0))
            cur = t1
    if dur - cur > 0.008:
        concat_lines.append((blank_png, dur - cur))
    if not concat_lines:
        concat_lines.append((blank_png, dur))

    txt_path = os.path.join(OVERLAYS, f"{shot_name}_concat.txt")
    with open(txt_path, "w", encoding="utf-8") as f:
        for p, d in concat_lines:
            p_esc = p.replace("\\", "/").replace("'", "'\\''")
            f.write(f"file '{p_esc}'\n")
            f.write(f"duration {d:.4f}\n")
        # Append extra hold of final frame so concat demuxer never drops the last PNG duration
        last_p = concat_lines[-1][0].replace("\\", "/").replace("'", "'\\''")
        f.write(f"file '{last_p}'\n")
        f.write("duration 2.0000\n")
        f.write(f"file '{last_p}'\n")

    out_mov = os.path.join(OVERLAYS, f"{shot_name}_ov.mov")
    cmd = [
        FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", txt_path,
        "-vf", f"fps={FPS},tpad=stop_mode=clone:stop_duration=2.0",
        "-t", f"{dur + 0.5:.4f}", "-r", str(FPS),
        "-c:v", "qtrle", "-pix_fmt", "argb", out_mov
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return out_mov


def prepare_bg_9x16(img_path, out_png, darken=0.0, blur=0.0, tint=None):
    """Crop/fit high-res photo to oversized 1260x2240 canvas for buttery smooth Ken Burns motion."""
    im = Image.open(img_path).convert("RGB")
    im = ImageOps.fit(im, (1260, 2240), Image.Resampling.LANCZOS)
    if blur > 0:
        im = im.filter(ImageFilter.GaussianBlur(radius=blur))
    if darken != 0.0 or tint is not None:
        import numpy as np
        arr = np.array(im, dtype=np.float32)
        if darken != 0.0:
            arr *= (1.0 - darken)
        if tint is not None:
            arr = arr * 0.85 + np.array(tint, dtype=np.float32) * 0.15
        # Soft dark edge vignette for cinema readability
        yy, xx = np.mgrid[0:2240, 0:1260].astype(np.float32)
        nx = (xx / 1260.0 - 0.5) * 2.0
        ny = (yy / 2240.0 - 0.5) * 2.0
        vig = 1.0 - 0.28 * np.clip(nx * nx * 0.6 + ny * ny * 0.5, 0, 1.4)
        arr *= vig[:, :, None]
        im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    im.save(out_png, quality=95)
    return out_png


def run_ffmpeg(cmd, label):
    print(f"[Render] {label} ...", flush=True)
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        print(f"ERROR in {label}:\n{res.stderr[-2000:]}", flush=True)
        raise RuntimeError(f"FFmpeg failed on {label}")


# ============================================================
# 8. Segment Renderers (GPU h264_nvenc @ 1080x1920 60fps!)
# ============================================================
NVENC_ARGS = [
    "-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", "18",
    "-b:v", "14M", "-maxrate", "20M", "-pix_fmt", "yuv420p",
    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
    "-r", str(FPS), "-fps_mode", "cfr", "-an"
]


def snap_frame(t):
    return round(t * FPS)


def render_fullscreen_shot(shot_name, f0, f1, cues, zoom_mode="none", big_last_cue=None):
    t0, t1 = f0 / FPS, f1 / FPS
    n_frames = f1 - f0
    dur = n_frames / FPS
    timed_pngs = []
    for idx, ct0, ct1, txt in cues:
        if ct1 <= t0 + 0.02 or ct0 >= t1 - 0.02:
            continue
        la = max(0.0, ct0 - t0)
        lb = min(dur, ct1 - t0)
        if lb - la < 0.04:
            continue
        p = os.path.join(OVERLAYS, f"{shot_name}_sub_{idx:03d}.png")
        render_bottom_subtitle_png(txt, p, big_emphasis=(big_last_cue == idx))
        timed_pngs.append((la, lb, p))

    ov_mov = build_overlay_mov(shot_name, dur, timed_pngs)
    out_mp4 = os.path.join(SEGMENTS, f"{shot_name}.mp4")

    if zoom_mode == "slow_in":
        v_base = (
            f"[0:v]fps={FPS},setpts=PTS-STARTPTS,"
            f"scale=w='trunc(iw*(1+0.05*min(t,{dur:.4f})/{dur:.4f})/2)*2':h='trunc(ih*(1+0.05*min(t,{dur:.4f})/{dur:.4f})/2)*2':eval=frame,"
            f"crop={W}:{H}:(iw-{W})/2:(ih-{H})/2[base]"
        )
    elif zoom_mode == "subtle_in":
        v_base = (
            f"[0:v]fps={FPS},setpts=PTS-STARTPTS,"
            f"scale=w='trunc(iw*(1+0.03*min(t,{dur:.4f})/{dur:.4f})/2)*2':h='trunc(ih*(1+0.03*min(t,{dur:.4f})/{dur:.4f})/2)*2':eval=frame,"
            f"crop={W}:{H}:(iw-{W})/2:(ih-{H})/2[base]"
        )
    else:
        v_base = f"[0:v]fps={FPS},setpts=PTS-STARTPTS[base]"

    fc = f"{v_base};[1:v]fps={FPS},setpts=PTS-STARTPTS[ov];[base][ov]overlay=0:0:eof_action=repeat[vout]"
    cmd = [
        FFMPEG, "-y",
        "-ss", f"{t0:.6f}", "-i", SRC_VIDEO,
        "-i", ov_mov,
        "-filter_complex", fc, "-map", "[vout]",
        "-frames:v", str(n_frames), *NVENC_ARGS, out_mp4
    ]
    run_ffmpeg(cmd, shot_name)
    return out_mp4


def make_dark_grid_rgba():
    """Transparent RGBA dark perspective grid + top/bottom cinema dark vignette (no YUV color shift!)."""
    out = os.path.join(ASSETS, "bg_dark_grid_rgba.png")
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Subtle dark top/bottom gradient bands so red text & grid pop cleanly
    for y in range(0, 520):
        a = int(195 * ((1.0 - y / 520.0) ** 1.3))
        draw.line([(0, y), (W, y)], fill=(4, 4, 8, a))
    for y in range(1420, H):
        a = int(180 * (((y - 1420) / 500.0) ** 1.3))
        draw.line([(0, y), (W, y)], fill=(4, 4, 8, a))

    cx = W // 2
    for y in [0, 35, 78, 128, 186, 254, 330, 415]:
        a = max(22, int(110 * (1.0 - y / 460.0)))
        draw.line([(0, y), (W, y)], fill=(200, 210, 225, a), width=2)
    for k in range(-9, 10):
        draw.line([(cx + k * 145, 0), (cx + k * 82, 430)], fill=(190, 200, 215, 72), width=2)
    for y in [1495, 1575, 1650, 1720, 1785, 1845, 1900]:
        a = max(22, int(110 * ((y - 1460) / 460.0)))
        draw.line([(0, y), (W, y)], fill=(200, 210, 225, a), width=2)
    for k in range(-9, 10):
        draw.line([(cx + k * 82, 1480), (cx + k * 150, H)], fill=(190, 200, 215, 72), width=2)
    img.save(out)
    return out


def render_shot03_impact(shot_name, f0, f1):
    """
    Shot 03 (00:10.86 - 00:14.33): Real MediaPipe person cutout with crisp white outline IN FRONT OF
    dark perspective grid + huge tilted crimson '全公开？' / '没隐私？' (exact ref 00:08 '搞我?' layering!).
    """
    import numpy as np
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision

    t0, t1 = f0 / FPS, f1 / FPS
    n_frames = f1 - f0
    split_frame = round((12.90 - t0) * FPS)

    p1 = os.path.join(OVERLAYS, "s03_t1.png")
    p2 = os.path.join(OVERLAYS, "s03_t2.png")
    render_shot03_text_png("全公开？", p1, tilt_deg=-7)
    render_shot03_text_png("没隐私？", p2, tilt_deg=6)

    bg_base = Image.open(os.path.join(ASSETS, "bg_dark_grid.png")).convert("RGBA")
    bg1 = bg_base.copy()
    bg1.alpha_composite(Image.open(p1).convert("RGBA"))
    bg1_arr = np.array(bg1.convert("RGB"), dtype=np.float32)

    bg2 = bg_base.copy()
    bg2.alpha_composite(Image.open(p2).convert("RGBA"))
    bg2_arr = np.array(bg2.convert("RGB"), dtype=np.float32)

    # Bottom smooth fade-to-dark-grid ramp so bottom torso blends cleanly like ref 00:08
    yy = np.arange(H, dtype=np.float32)[:, None]
    bot_fade = np.clip((H - 20 - yy) / 210.0, 0.0, 1.0)

    model_path = os.path.join(SCRATCH, "selfie_segmenter.tflite")
    options = vision.ImageSegmenterOptions(
        base_options=mp_python.BaseOptions(model_asset_path=model_path),
        output_confidence_masks=True,
        output_category_mask=False,
    )
    segmenter = vision.ImageSegmenter.create_from_options(options)

    # Output-accurate seek (-ss AFTER -i) guarantees exact frame 652 (10.8667s) with 0ms keyframe pre-roll drift!
    dec_cmd = [
        FFMPEG, "-i", SRC_VIDEO,
        "-ss", f"{t0:.6f}",
        "-frames:v", str(n_frames),
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"
    ]
    out_mp4 = os.path.join(SEGMENTS, f"{shot_name}.mp4")
    enc_cmd = [
        FFMPEG, "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-", "-frames:v", str(n_frames), *NVENC_ARGS, out_mp4
    ]
    print(f"[Render] {shot_name} (MediaPipe foreground cutout, {n_frames} frames) ...", flush=True)
    dec = subprocess.Popen(dec_cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    enc = subprocess.Popen(enc_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    frame_bytes = W * H * 3
    shift_down = 72  # lower speaker slightly so text behind head is clearly readable + layered!

    for idx in range(n_frames):
        raw = dec.stdout.read(frame_bytes)
        if len(raw) < frame_bytes:
            break
        sp_np = np.frombuffer(raw, dtype=np.uint8).reshape((H, W, 3))

        # Shift speaker down slightly so head sits nicely over lower portion of giant red text
        shifted = np.zeros_like(sp_np)
        shifted[shift_down:, :, :] = sp_np[:H - shift_down, :, :]

        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=shifted)
        mask_raw = np.squeeze(segmenter.segment(mp_img).confidence_masks[0].numpy_view())

        # Smooth person alpha + crisp white contour rim (like ref 00:08)
        alpha_u8 = np.clip((mask_raw - 0.35) / 0.45 * 255.0, 0, 255).astype(np.uint8)
        alpha_im = Image.fromarray(alpha_u8, "L").filter(ImageFilter.GaussianBlur(radius=1.1))
        rim_im = alpha_im.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(radius=0.7))

        a_sp = (np.array(alpha_im, dtype=np.float32) / 255.0) * bot_fade
        a_rim = (np.array(rim_im, dtype=np.float32) / 255.0) * bot_fade

        # Composite order: Back (Dark grid + Red text) -> White rim -> Speaker foreground!
        bg_cur = bg1_arr if idx < split_frame else bg2_arr
        comp = bg_cur * (1.0 - a_rim[:, :, None]) + 255.0 * a_rim[:, :, None]
        comp = comp * (1.0 - a_sp[:, :, None]) + shifted.astype(np.float32) * a_sp[:, :, None]

        enc.stdin.write(np.clip(comp, 0, 255).astype(np.uint8).tobytes())

    dec.stdout.close()
    dec.wait()
    enc.stdin.close()
    err = enc.stderr.read().decode("utf-8", errors="ignore")
    rc = enc.wait()
    if rc != 0:
        raise RuntimeError(f"Shot 03 encode failed: {err[-1500:]}")
    return out_mp4


def render_broll_card_shot(shot_name, f0, f1, bg_img_path, timed_pngs, darken=0.22, pan_dir="zoom_in"):
    """Full-screen Ken Burns B-roll photo + crisp PNG card overlay (Shots 05, 11, 14)."""
    t0, t1 = f0 / FPS, f1 / FPS
    n_frames = f1 - f0
    dur = n_frames / FPS
    bg_pre = os.path.join(OVERLAYS, f"{shot_name}_bg.jpg")
    prepare_bg_9x16(bg_img_path, bg_pre, darken=darken)
    ov_mov = build_overlay_mov(shot_name, dur, timed_pngs)
    out_mp4 = os.path.join(SEGMENTS, f"{shot_name}.mp4")

    if pan_dir == "zoom_in":
        kb = f"scale=w='trunc(1080*(1+0.10*min(t,{dur:.4f})/{dur:.4f})/2)*2':h='trunc(1920*(1+0.10*min(t,{dur:.4f})/{dur:.4f})/2)*2':eval=frame,crop={W}:{H}:(iw-{W})/2:(ih-{H})/2"
    elif pan_dir == "pan_up":
        kb = f"crop={W}:{H}:90:'trunc(260*(1-min(t,{dur:.4f})/{dur:.4f}))'"
    else:
        kb = f"crop={W}:{H}:'trunc(160*min(t,{dur:.4f})/{dur:.4f})':160"

    fc = (
        f"[0:v]fps={FPS},setpts=PTS-STARTPTS,{kb}[bg];"
        f"[1:v]fps={FPS},setpts=PTS-STARTPTS[ov];"
        f"[bg][ov]overlay=0:0:eof_action=repeat[vout]"
    )
    cmd = [
        FFMPEG, "-y",
        "-loop", "1", "-t", f"{dur + 0.5:.4f}", "-i", bg_pre,
        "-i", ov_mov,
        "-filter_complex", fc, "-map", "[vout]",
        "-frames:v", str(n_frames), *NVENC_ARGS, out_mp4
    ]
    run_ffmpeg(cmd, shot_name)
    return out_mp4


def render_pip_typewriter_shot(shot_name, f0, f1, bg_source, is_video_bg, timed_pngs, darken=0.18, pan_dir="pan_right"):
    """
    Core signature style: Animated B-roll background + Left Torn-Paper Speaker PiP + Right Typewriter Kinetic Text!
    """
    t0, t1 = f0 / FPS, f1 / FPS
    n_frames = f1 - f0
    dur = n_frames / FPS
    ov_mov = build_overlay_mov(shot_name, dur, timed_pngs)
    pip_mask = os.path.join(ASSETS, "pip_mask.png")
    pip_border = os.path.join(ASSETS, "pip_border.png")
    out_mp4 = os.path.join(SEGMENTS, f"{shot_name}.mp4")

    if is_video_bg:
        bg_inputs = ["-stream_loop", "-1", "-i", bg_source]
        bg_chain = f"[0:v]fps={FPS},setpts=PTS-STARTPTS,scale={W}:{H}[bg]"
    else:
        bg_pre = os.path.join(OVERLAYS, f"{shot_name}_bg.jpg")
        prepare_bg_9x16(bg_source, bg_pre, darken=darken)
        bg_inputs = ["-loop", "1", "-t", f"{dur + 0.5:.4f}", "-i", bg_pre]
        if pan_dir == "pan_right":
            kb = f"crop={W}:{H}:'trunc(165*min(t,{dur:.4f})/{dur:.4f})':160"
        elif pan_dir == "pan_up":
            kb = f"crop={W}:{H}:90:'trunc(270*(1-min(t,{dur:.4f})/{dur:.4f}))'"
        else:
            kb = f"scale=w='trunc(1080*(1+0.09*min(t,{dur:.4f})/{dur:.4f})/2)*2':h='trunc(1920*(1+0.09*min(t,{dur:.4f})/{dur:.4f})/2)*2':eval=frame,crop={W}:{H}:(iw-{W})/2:(ih-{H})/2"
        bg_chain = f"[0:v]fps={FPS},setpts=PTS-STARTPTS,{kb}[bg]"

    fc = (
        f"{bg_chain};"
        f"[1:v]fps={FPS},setpts=PTS-STARTPTS,crop=760:1396:160:180,scale=484:890,pad={W}:{H}:72:495:black,format=yuva420p[sp_pad];"
        f"[2:v]fps={FPS},setpts=PTS-STARTPTS,scale=in_range=full:out_range=full,format=gray[msk];"
        f"[sp_pad][msk]alphamerge[sp_masked];"
        f"[bg]format=yuv420p[bg_y];"
        f"[bg_y][sp_masked]overlay=0:0:format=yuv420:eof_action=repeat[b1];"
        f"[3:v]fps={FPS},setpts=PTS-STARTPTS,format=rgba[brd];"
        f"[b1][brd]overlay=0:0:eof_action=repeat[b2];"
        f"[4:v]fps={FPS},setpts=PTS-STARTPTS[ov];"
        f"[b2][ov]overlay=0:0:eof_action=repeat[vout]"
    )
    cmd = [
        FFMPEG, "-y",
        *bg_inputs,
        "-ss", f"{t0:.6f}", "-i", SRC_VIDEO,
        "-loop", "1", "-t", f"{dur + 0.5:.4f}", "-i", pip_mask,
        "-loop", "1", "-t", f"{dur + 0.5:.4f}", "-i", pip_border,
        "-i", ov_mov,
        "-filter_complex", fc, "-map", "[vout]",
        "-frames:v", str(n_frames), *NVENC_ARGS, out_mp4
    ]
    run_ffmpeg(cmd, shot_name)
    return out_mp4


# ============================================================
# 9. MASTER 18-SHOT STORYBOARD EXECUTION (FRAME-EXACT 60FPS!)
# ============================================================
def main():
    cues = parse_srt(SRC_SRT)
    click_times = []
    seg_files = []

    # Exact frame boundaries for zero lip-sync drift across all 18 segments
    B = [snap_frame(x) for x in [
        0.00, 7.80, 10.86, 14.33, 19.46, 25.36, 39.95, 47.93, 51.70,
        80.80, 86.95, 97.36, 100.88, 126.76, 130.90, 149.13, 155.30, 173.15, 181.466
    ]]

    REUSE_SAFE = set()
    jobs = []

    def add_job(name, fn, *args, **kwargs):
        out_p = os.path.join(SEGMENTS, f"{name}.mp4")
        if name in REUSE_SAFE and os.path.exists(out_p) and os.path.getsize(out_p) > 500000:
            print(f"[Reuse] {name}.mp4 already verified", flush=True)
            jobs.append((name, lambda p=out_p: p))
        else:
            jobs.append((name, lambda f=fn, a=args, kw=kwargs: f(*a, **kw)))

    # --- Shot 01: 00:00.00 - 00:07.80 ---
    add_job("s01", render_fullscreen_shot, "s01", B[0], B[1], cues, zoom_mode="slow_in")

    # --- Shot 02: 00:07.80 - 00:10.86 ---
    add_job("s02", render_fullscreen_shot, "s02", B[1], B[2], cues, zoom_mode="none")

    # --- Shot 03: 00:10.86 - 00:14.33 (Emotion Impact) ---
    add_job("s03", render_shot03_impact, "s03", B[2], B[3])

    # --- Shot 04: 00:14.33 - 00:19.46 ---
    add_job("s04", render_fullscreen_shot, "s04", B[3], B[4], cues, zoom_mode="none")

    # --- Shot 05: 00:19.46 - 00:25.36 (Big City Aerial + Title Card) ---
    t0, t1 = B[4] / FPS, B[5] / FPS
    s05_p1 = os.path.join(OVERLAYS, "s05_1.png")
    s05_p2 = os.path.join(OVERLAYS, "s05_2.png")
    render_shot05_title(1, s05_p1)
    render_shot05_title(2, s05_p2)
    add_job("s05", render_broll_card_shot,
        "s05", B[4], B[5],
        os.path.join(ASSETS, "bg_city_aerial.jpg"),
        [(0.0, 22.90 - t0, s05_p1), (22.90 - t0, t1 - t0, s05_p2)],
        darken=0.28, pan_dir="zoom_in"
    )

    # --- Shot 06: 00:25.36 - 00:39.95 (Data Matrix + PiP + Typewriter) ---
    t0, t1 = B[5] / FPS, B[6] / FPS
    s06_screens = [
        {
            "start": t0, "end": 32.86, "start_y": 595,
            "lines": [
                (25.50, "平台公示：", "cyan", 56, 0, 0.08),
                (26.76, "房源 & 产权信息", "white", 58, 10, 0.09),
                (28.96, "身份 / 家庭情况", "white", 56, 48, 0.09),
                (31.16, "通通不外放!", "red", 68, 12, 0.10),
            ],
        },
        {
            "start": 32.86, "end": t1, "start_y": 605,
            "lines": [
                (32.95, "进来看房门槛：", "cyan", 54, 0, 0.08),
                (35.33, "· 缴了保证金", "white", 60, 26, 0.09),
                (37.26, "· 核验过身份", "white", 60, 18, 0.09),
                (38.56, "真实意向买家", "orange", 66, 30, 0.09),
            ],
        },
    ]
    s06_ev = generate_typewriter_sequence("s06", s06_screens, t0, t1, click_times)
    add_job("s06", render_pip_typewriter_shot,
        "s06", B[5], B[6],
        os.path.join(ASSETS, "bg_data_matrix.mp4"), True, s06_ev
    )

    # --- Shot 07 & 08: 00:39.95 - 00:51.70 ---
    add_job("s07", render_fullscreen_shot, "s07", B[6], B[7], cues, zoom_mode="none")
    add_job("s08", render_fullscreen_shot, "s08", B[7], B[8], cues, zoom_mode="subtle_in")

    # --- Shot 09: 00:51.70 - 01:20.80 (Warm Bokeh + PiP + 3 Owner Types) ---
    t0, t1 = B[8] / FPS, B[9] / FPS
    s09_screens = [
        {
            "start": t0, "end": 63.60, "start_y": 585,
            "lines": [
                (51.75, "1. 不着急变现", "gold", 64, 0, 0.09),
                (54.26, "时间成本无所谓", "white", 52, 8, 0.09),
                (56.65, "2. 房源标准化", "gold", 64, 52, 0.09),
                (59.13, "有明确参考价", "white", 52, 8, 0.09),
                (61.16, "无需广找买家", "white", 52, 6, 0.09),
            ],
        },
        {
            "start": 63.60, "end": t1, "start_y": 585,
            "lines": [
                (63.65, "3. 最核心：", "orange", 62, 0, 0.09),
                (65.80, "极小范围出售", "white", 64, 18, 0.10),
                (72.30, "不进入公开挂牌", "white", 56, 36, 0.09),
                (75.56, "小圈子 一对一", "gold", 60, 24, 0.09),
                (78.70, "慢慢磨价谈条件", "white", 56, 12, 0.09),
            ],
        },
    ]
    s09_ev = generate_typewriter_sequence("s09", s09_screens, t0, t1, click_times)
    add_job("s09", render_pip_typewriter_shot,
        "s09", B[8], B[9],
        os.path.join(ASSETS, "bg_warm_bokeh.mp4"), True, s09_ev
    )

    # --- Shot 10: 01:20.80 - 01:26.95 ---
    add_job("s10", render_fullscreen_shot, "s10", B[9], B[10], cues, zoom_mode="none")

    # --- Shot 11: 01:26.95 - 01:37.36 (Night Bridge + Cyan Glowing Glass Card) ---
    t0, t1 = B[10] / FPS, B[11] / FPS
    s11_pngs = []
    for k in range(1, 5):
        p = os.path.join(OVERLAYS, f"s11_c{k}.png")
        render_shot11_card(k, p)
        s11_pngs.append(p)
    add_job("s11", render_broll_card_shot,
        "s11", B[10], B[11],
        os.path.join(ASSETS, "bg_night_bridge.jpg"),
        [
            (0.0, 89.73 - t0, s11_pngs[0]),
            (89.73 - t0, 91.50 - t0, s11_pngs[1]),
            (91.50 - t0, 96.06 - t0, s11_pngs[2]),
            (96.06 - t0, t1 - t0, s11_pngs[3]),
        ],
        darken=0.22, pan_dir="pan_right"
    )

    # --- Shot 12: 01:37.36 - 01:40.88 ---
    add_job("s12", render_fullscreen_shot, "s12", B[11], B[12], cues, zoom_mode="subtle_in")

    # --- Shot 13: 01:40.88 - 02:06.76 (Luxury Villa + PiP + 3 Scenarios) ---
    t0, t1 = B[12] / FPS, B[13] / FPS
    s13_screens = [
        {
            "start": t0, "end": 111.93, "start_y": 605,
            "lines": [
                (101.00, "场景 1", "gold", 54, 0, 0.08),
                (102.50, "明确变现节点", "white", 66, 14, 0.09),
                (105.00, "· 资产调配", "white", 54, 28, 0.09),
                (106.96, "· 出国 / 资金周转", "white", 54, 12, 0.09),
                (109.53, "不想无限期等待", "orange", 58, 28, 0.09),
            ],
        },
        {
            "start": 111.93, "end": 121.50, "start_y": 605,
            "lines": [
                (112.00, "场景 2", "gold", 54, 0, 0.08),
                (112.70, "稀缺豪宅", "white", 68, 14, 0.09),
                (115.56, "特殊资产", "white", 68, 12, 0.09),
                (116.60, "线下难估真实价", "orange", 56, 34, 0.09),
                (119.06, "本地买家盘子小", "orange", 56, 14, 0.09),
            ],
        },
        {
            "start": 121.50, "end": t1, "start_y": 640,
            "lines": [
                (121.55, "场景 3", "gold", 54, 0, 0.08),
                (122.00, "挂牌很久", "white", 68, 14, 0.09),
                (123.33, "一直卡在价格", "red", 64, 18, 0.09),
                (125.00, "谈来谈去谈不拢", "white", 58, 18, 0.08),
            ],
        },
    ]
    s13_ev = generate_typewriter_sequence("s13", s13_screens, t0, t1, click_times)
    add_job("s13", render_pip_typewriter_shot,
        "s13", B[12], B[13],
        os.path.join(ASSETS, "bg_luxury_villa.jpg"), False, s13_ev,
        darken=0.22, pan_dir="pan_right"
    )

    # --- Shot 14: 02:06.76 - 02:10.90 (Canton Tower Night + Orange Bold Card) ---
    t0, t1 = B[13] / FPS, B[14] / FPS
    s14_p1 = os.path.join(OVERLAYS, "s14_1.png")
    s14_p2 = os.path.join(OVERLAYS, "s14_2.png")
    render_shot14_card(1, s14_p1)
    render_shot14_card(2, s14_p2)
    add_job("s14", render_broll_card_shot,
        "s14", B[13], B[14],
        os.path.join(ASSETS, "bg_landmark_dusk.jpg"),
        [(0.0, 129.73 - t0, s14_p1), (129.73 - t0, t1 - t0, s14_p2)],
        darken=0.20, pan_dir="zoom_in"
    )

    # --- Shot 15: 02:10.90 - 02:29.13 (CBD Day Skyline + PiP + Advantages) ---
    t0, t1 = B[14] / FPS, B[15] / FPS
    s15_screens = [
        {
            "start": t0, "end": 140.76, "start_y": 605,
            "lines": [
                (131.50, "面向全国", "gold", 64, 0, 0.09),
                (132.40, "高净值买家曝光", "white", 60, 14, 0.09),
                (136.13, "报名缴保证金", "cyan", 60, 44, 0.09),
                (139.00, "= 真实意向客户", "white", 56, 12, 0.09),
            ],
        },
        {
            "start": 140.76, "end": t1, "start_y": 605,
            "lines": [
                (140.80, "买家公开出价", "white", 64, 0, 0.09),
                (144.50, "价格被竞争", "red", 68, 36, 0.09),
                (145.60, "推上去!", "red", 74, 10, 0.10),
                (146.73, "不是单方面被压价", "gold", 54, 34, 0.08),
            ],
        },
    ]
    s15_ev = generate_typewriter_sequence("s15", s15_screens, t0, t1, click_times)
    add_job("s15", render_pip_typewriter_shot,
        "s15", B[14], B[15],
        os.path.join(ASSETS, "bg_cbd_day.jpg"), False, s15_ev,
        darken=0.26, pan_dir="pan_up"
    )

    # --- Shot 16: 02:29.13 - 02:35.30 ---
    add_job("s16", render_fullscreen_shot, "s16", B[15], B[16], cues, zoom_mode="none")

    # --- Shot 17: 02:35.30 - 02:53.15 (Sunset River + PiP + Essence Comparison) ---
    t0, t1 = B[16] / FPS, B[17] / FPS
    s17_screens = [
        {
            "start": t0, "end": 168.66, "start_y": 585,
            "lines": [
                (155.35, "线下慢慢谈", "gold", 62, 0, 0.09),
                (156.50, "小圈子 等买家磨价", "white", 52, 10, 0.09),
                (161.10, "线上竞价", "orange", 66, 52, 0.09),
                (162.20, "放进更大市场", "white", 58, 12, 0.09),
                (166.53, "用出价证明价值", "gold", 58, 12, 0.09),
            ],
        },
        {
            "start": 168.66, "end": t1, "start_y": 650,
            "lines": [
                (168.70, "业主隐私", "white", 68, 0, 0.09),
                (169.73, "依然受保护", "gold", 68, 14, 0.09),
                (170.80, "变的只是买家池子", "white", 54, 38, 0.09),
            ],
        },
    ]
    s17_ev = generate_typewriter_sequence("s17", s17_screens, t0, t1, click_times)
    add_job("s17", render_pip_typewriter_shot,
        "s17", B[16], B[17],
        os.path.join(ASSETS, "bg_sunset_river.jpg"), False, s17_ev,
        darken=0.25, pan_dir="zoom_in"
    )

    # --- Shot 18: 02:53.15 - 03:01.47 (Closing Elevation) ---
    add_job("s18", render_fullscreen_shot, "s18", B[17], B[18], cues, zoom_mode="slow_in", big_last_cue=123)

    # Render all 18 shots in parallel (3 concurrent NVENC workers!) preserving exact order
    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = [(nm, pool.submit(fn)) for nm, fn in jobs]
        seg_files = [fut.result() for nm, fut in futs]

    # Verify exact frame count on EVERY SINGLE segment before concat!
    FFPROBE = r"D:\tool\autocut\ffprobe.exe"
    total_f = 0
    for idx_s, sp in enumerate(seg_files):
        exp_f = B[idx_s + 1] - B[idx_s]
        got_f = int(subprocess.check_output([
            FFPROBE, "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=nb_frames", "-of", "csv=p=0", sp
        ], text=True).strip())
        print(f"[Verify] {os.path.basename(sp)}: {got_f}/{exp_f} frames", flush=True)
        assert got_f == exp_f, f"Frame mismatch in {sp}: got {got_f}, expected {exp_f}"
        total_f += got_f
    print(f"[Verify] ALL 18 SEGMENTS FRAME-EXACT! Total={total_f} frames ({total_f/FPS:.3f}s)", flush=True)

    # Save exact typewriter click schedule so build_audio.py aligns SFX to the millisecond!
    click_path = os.path.join(AUDIO_DIR, "typewriter_times.txt")
    with open(click_path, "w") as f:
        for t in sorted(click_times):
            f.write(f"{t:.4f}\n")
    print(f"Exported {len(click_times)} exact typewriter click timestamps -> {click_path}")

    # Build synced BGM + SFX audio!
    print("[Audio] Running build_audio.py with synced typewriter timestamps ...", flush=True)
    subprocess.run(["python", os.path.join(os.path.dirname(__file__), "build_audio.py")], check=True)

    # 18-input independent-decoder filtergraph concat + unified GPU BT.709 encode + audio mix
    # Eliminates demuxer range truncation, SPS mismatches, and B-frame DTS discontinuities!
    bgm_wav = os.path.join(AUDIO_DIR, "bgm.wav")
    sfx_wav = os.path.join(AUDIO_DIR, "sfx.wav")
    inputs = []
    fc_parts = []
    concat_in = []
    for i, sp in enumerate(seg_files):
        inputs += ["-i", sp]
        fc_parts.append(f"[{i}:v]fps=60,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1,setpts=PTS-STARTPTS[v{i:02d}]")
        concat_in.append(f"[v{i:02d}]")
    n_seg = len(seg_files)
    inputs += ["-i", SRC_VIDEO, "-i", bgm_wav, "-i", sfx_wav]
    fc_parts.append("".join(concat_in) + f"concat=n={n_seg}:v=1:a=0,setpts=N/(60*TB)[vout]")
    fc_parts.append(f"[{n_seg}:a]highpass=f=80,volume=1.38,alimiter=limit=0.92:attack=2:release=40[av]")
    fc_parts.append(f"[{n_seg+1}:a]volume=0.19[ab]")
    fc_parts.append(f"[{n_seg+2}:a]volume=0.38[as]")
    fc_parts.append("[av][ab][as]amix=inputs=3:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[aout]")

    run_ffmpeg([
        FFMPEG, "-y", *inputs,
        "-filter_complex", ";".join(fc_parts),
        "-map", "[vout]", "-map", "[aout]",
        "-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", "17",
        "-b:v", "15M", "-maxrate", "22M", "-g", "60", "-bf", "2",
        "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
        "-r", str(FPS), "-fps_mode", "cfr",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
        "-movflags", "+faststart",
        "-shortest",
        FINAL_OUT
    ], "unified_18input_filtergraph_concat_and_mix")
    print("ALL DONE! Final video saved to:", FINAL_OUT, flush=True)


if __name__ == "__main__":
    main()
