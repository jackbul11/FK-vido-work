import os
import json
import math
import time
import subprocess
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

# ============================================================
# PATHS & GLOBAL CONFIG
# ============================================================
FFMPEG = r"D:\tool\autocut\ffmpeg.exe"
PROJECT_DIR = r"D:\天翼云盘下载\ai"
BROLL_DIR = os.path.join(PROJECT_DIR, "素材")
BRAIN_DIR = r"C:\Users\chenc\.gemini\antigravity\brain\5be03803-9409-4c94-ab77-707150f3b7ae"
SCRATCH = os.path.join(BRAIN_DIR, "scratch")
MEZZ_VIDEO = os.path.join(SCRATCH, "mezz_9301_cfr60.mp4")
TIMELINE_JSON = os.path.join(SCRATCH, "timeline_9301.json")
MASTER_WAV = os.path.join(SCRATCH, "audio_9301_master", "master_9301.wav")
VIDEO_ONLY_MP4 = os.path.join(SCRATCH, "img_9301_video_only.mp4")
FINAL_OUT = os.path.join(PROJECT_DIR, "IMG_9301_成片.mp4")

FONT_DISPLAY = os.path.join(PROJECT_DIR, "南西油墨宋.ttf")
FONT_SUB = r"C:\Windows\Fonts\STZHONGS.TTF"

AI_ASSETS = {
    "AI_1A": os.path.join(BRAIN_DIR, "ai_1a_hotel_security_1796826315325.jpg"),
    "AI_1B": os.path.join(BRAIN_DIR, "ai_1b_hotel_bed_1796826447141.jpg"),
    "AI_2":  os.path.join(BRAIN_DIR, "ai_2_fine_dining_pork_rice_v2_1796826370903.jpg"),
    "AI_3A": os.path.join(BRAIN_DIR, "ai_3a_cold_hotel_room_1796826355672.jpg"),
    "AI_3B": os.path.join(BRAIN_DIR, "ai_3b_warm_home_living_1796826348166.jpg"),
}

BROLL_FILES = {
    "B01": os.path.join(BROLL_DIR, "今日航拍观宸千重锦爱在观音桥是你的家乡吗航拍中国航拍山城_热爱家乡.mp4"),
    "B03": os.path.join(BROLL_DIR, "夜景大桥素材.mp4"),
    "B04": os.path.join(BROLL_DIR, "当夜幕温柔降临珠江新城便开启了一场光的盛宴欢迎您亲临现场感受视觉的极致震撼珠江新城_广州_广州中轴线.mp4"),
    "B07": os.path.join(BROLL_DIR, "棕榈泉山顶别墅别墅_湖景房_湖景别墅.mp4"),
    "B09": os.path.join(BROLL_DIR, "每个特大城市都有自己的地标建筑如果你来重庆必须要到这空中连廊打卡重庆来福士_重庆夜景.mp4"),
    "B11": os.path.join(BROLL_DIR, "这种颜值的外立面你说在重庆算不算天花板_这就是启元2期的实景示范区哇这外立面进度好快呀年前年后两个样.mp4"),
    "B15": os.path.join(BROLL_DIR, "雾都夜画_山城叠影入天街灯火错落的星海浮在江雾里一城夜色淌成斑斓的梦航拍重庆_雾都夜色_朝天门来福士.mp4"),
    "B16": os.path.join(BROLL_DIR, "高尔夫独栋别墅-楼王航拍豪宅_住进风景里_凡哥探房.mp4"),
}

W, H = 1080, 1920
FPS = 60

# ============================================================
# MONOCHROMATIC QUIET-LUXURY EMERALD-SAGE PALETTE (RGB)
# ============================================================
C_BG_DARK    = (13, 27, 23)     # #0D1B17 墨玉深绿
C_BG_MID     = (20, 38, 32)     # #142620 深林底
C_CARD_DARK  = (27, 54, 46)     # #1B362E 深松石绿
C_SAGE_MID   = (74, 111, 98)    # #4A6F62 黛青鼠尾草
C_MIST_JADE  = (167, 195, 183)  # #A7C3B7 雾玉浅青
C_IVORY      = (242, 246, 244)  # #F2F6F4 玉脂月白
C_JADE_GOLD  = (226, 230, 213)  # #E2E6D5 浅青玉金 (极克制微暖高光)

# ============================================================
# EASING & GEOMETRY HELPERS
# ============================================================
def clamp01(x):
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)

def ease_out_cubic(x):
    x = clamp01(x)
    return 1.0 - (1.0 - x) ** 3

def ease_in_out_cubic(x):
    x = clamp01(x)
    return 4*x*x*x if x < 0.5 else 1.0 - ((-2*x + 2) ** 3) / 2.0

def lerp(a, b, t):
    return a + (b - a) * t

# Font cache
_fonts = {}
def get_font(path, size):
    k = (path, size)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(path, size)
    return _fonts[k]

def text_bbox(text, font):
    d = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    bb = d.textbbox((0, 0), text, font=font)
    return bb[2] - bb[0], bb[3] - bb[1], bb[0], bb[1]

def draw_crisp_text(img, xy, text, font, fill=(242, 246, 244, 255),
                    shadow_alpha=215, shadow_blur=10, shadow_off=(0, 5), anchor_center=False, double_shadow=False):
    tw, th, bx, by = text_bbox(text, font)
    x, y = xy
    if anchor_center:
        x = x - tw // 2
    x = int(x - bx)
    y = int(y - by)
    if shadow_alpha > 0 and shadow_blur > 0:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((x + shadow_off[0], y + shadow_off[1]), text, font=font, fill=(4, 12, 9, shadow_alpha))
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(radius=shadow_blur)))
        if double_shadow:
            # Tight core shadow right beneath glyphs for razor readability over bright sunlit wood/glass
            img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(radius=max(2, shadow_blur // 3))))
    ImageDraw.Draw(img).text((x, y), text, font=font, fill=fill)

# Precompute deep jade gradient canvas (1080x1920 BGR) & cinema top/bottom scrims
def make_dark_jade_canvas():
    yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, W, dtype=np.float32)[None, :]
    rad = np.exp(-((xx * 0.85) ** 2 + ((yy - 0.35) * 1.4) ** 2))
    # BGR order
    c0 = np.array([23, 27, 13], dtype=np.float32)  # #0D1B17 BGR
    c1 = np.array([38, 46, 24], dtype=np.float32)  # subtle sage center glow
    img = c0[None, None, :] * (1.0 - 0.55 * rad[:, :, None]) + c1[None, None, :] * (0.55 * rad[:, :, None])
    return np.clip(img, 0, 255).astype(np.uint8)

BG_JADE_CANVAS = make_dark_jade_canvas()

def make_vertical_scrim(top_h=460, top_a=0.45, bot_h=520, bot_a=0.62):
    top_w = ((np.linspace(1.0, 0.0, top_h, dtype=np.float32) ** 1.6) * top_a)[:, None, None] if top_h > 0 else None
    bot_w = ((np.linspace(0.0, 1.0, bot_h, dtype=np.float32) ** 1.5) * bot_a)[:, None, None] if bot_h > 0 else None
    return {"top_n": top_h, "top_w": top_w, "bot_n": bot_h, "bot_w": bot_w}

SCRIM_STANDARD = make_vertical_scrim(top_h=440, top_a=0.38, bot_h=460, bot_a=0.54)
SCRIM_HEAVY    = make_vertical_scrim(top_h=650, top_a=0.52, bot_h=540, bot_a=0.62)

def apply_scrim(frame_bgr, scrim):
    # Fast ROI-only vertical scrim (only blends non-zero top/bottom bands; safe for any size!)
    fh = frame_bgr.shape[0]
    if fh != H:
        return frame_bgr
    out = frame_bgr.copy()
    # Top band & bottom band only
    top_n = scrim["top_n"]
    bot_n = scrim["bot_n"]
    dark = np.array([21.0, 25.0, 12.0], dtype=np.float32)
    if top_n > 0:
        w = scrim["top_w"]
        roi = out[:top_n].astype(np.float32)
        out[:top_n] = np.clip(roi * (1.0 - w) + dark * w, 0, 255).astype(np.uint8)
    if bot_n > 0:
        w = scrim["bot_w"]
        roi = out[H - bot_n:].astype(np.float32)
        out[H - bot_n:] = np.clip(roi * (1.0 - w) + dark * w, 0, 255).astype(np.uint8)
    return out


# ============================================================
# UNIFIED MONOCHROMATIC COLOR GRADING (64^3 3D LUT -> 50x FASTER!)
# ============================================================
def _build_3d_lut(fn, bits=6):
    n = 1 << bits  # 64
    vals = np.linspace(0, 255, n, dtype=np.uint8)
    bb, gg, rr = np.meshgrid(vals, vals, vals, indexing="ij")
    cube = np.stack([bb, gg, rr], axis=-1).reshape(n * n, n, 3)
    graded = fn(cube).reshape(n, n, n, 3)
    return graded

def _grade_ip_sage_core(bgr):
    """Selective foliage -> muted emerald-sage, 100% skin-safe luminous portrait."""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    m_lo = np.clip((h - 22.0) / 10.0, 0.0, 1.0)
    m_hi = np.clip((96.0 - h) / 12.0, 0.0, 1.0)
    m_s  = np.clip((s - 20.0) / 25.0, 0.0, 1.0)
    gm = m_lo * m_hi * m_s

    h = h + gm * 12.0
    s = s * (1.0 - 0.36 * gm)
    v = v * (1.0 - 0.11 * gm)

    out = cv2.cvtColor(
        np.stack([np.clip(h, 0, 179), np.clip(s, 0, 255), np.clip(v, 0, 255)], axis=2).astype(np.uint8),
        cv2.COLOR_HSV2BGR,
    ).astype(np.float32)

    luma = (0.114 * out[:, :, 0] + 0.587 * out[:, :, 1] + 0.299 * out[:, :, 2]) / 255.0
    sh_w = np.clip((0.36 - luma) / 0.36, 0.0, 1.0) ** 1.6
    out[:, :, 0] += sh_w * 5.0
    out[:, :, 1] += sh_w * 9.0
    out[:, :, 2] -= sh_w * 3.0
    n = np.clip(out / 255.0, 0.0, 1.0)
    n = n * 0.92 + (3 * n * n - 2 * n * n * n) * 0.08
    return np.clip(n * 255.0, 0, 255).astype(np.uint8)

def _grade_broll_sage_core(bgr, sat_scale=0.62, jade_tint=0.28):
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[:, :, 1] *= sat_scale
    h = hsv[:, :, 0]
    gm = np.clip((h - 24.0) / 10.0, 0.0, 1.0) * np.clip((92.0 - h) / 10.0, 0.0, 1.0)
    bm = np.clip((h - 95.0) / 12.0, 0.0, 1.0) * np.clip((132.0 - h) / 12.0, 0.0, 1.0)
    hsv[:, :, 0] = np.clip(h + gm * 10.0 - bm * 12.0, 0, 179)
    out = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)

    luma = (0.114 * out[:, :, 0] + 0.587 * out[:, :, 1] + 0.299 * out[:, :, 2]) / 255.0
    tint_bgr = np.array([26.0, 44.0, 20.0], dtype=np.float32)
    w = (1.0 - np.clip(luma, 0.0, 1.0) ** 1.15) * jade_tint
    out = out * (1.0 - w[:, :, None]) + tint_bgr[None, None, :] * w[:, :, None]
    n = np.clip(out / 255.0, 0.0, 1.0)
    n = n * 0.84 + (3 * n * n - 2 * n * n * n) * 0.16
    return np.clip(n * 255.0, 0, 255).astype(np.uint8)

IP_LUT = _build_3d_lut(_grade_ip_sage_core, bits=6)
_BROLL_LUTS = {}

def grade_ip_sage(bgr):
    return IP_LUT[bgr[:, :, 0] >> 2, bgr[:, :, 1] >> 2, bgr[:, :, 2] >> 2]

def grade_broll_sage(bgr, sat_scale=0.62, jade_tint=0.28):
    key = (round(sat_scale, 2), round(jade_tint, 2))
    if key not in _BROLL_LUTS:
        _BROLL_LUTS[key] = _build_3d_lut(lambda c: _grade_broll_sage_core(c, sat_scale, jade_tint), bits=6)
    lut = _BROLL_LUTS[key]
    return lut[bgr[:, :, 0] >> 2, bgr[:, :, 1] >> 2, bgr[:, :, 2] >> 2]


# ============================================================
# COMPOSITING UTILITIES (ROI ALPHA, ROUNDED RECT, KEN BURNS)
# ============================================================
class TightOverlay:
    """Stores ONLY the non-transparent bounding box of a PIL RGBA layer for 15x faster compositing!"""
    def __init__(self, pil_img):
        arr = np.array(pil_img, dtype=np.uint8)
        alpha = arr[:, :, 3]
        ys, xs = np.where(alpha > 0)
        if len(ys) == 0:
            self.empty = True
            return
        self.empty = False
        self.y0, self.y1 = int(ys.min()), int(ys.max()) + 1
        self.x0, self.x1 = int(xs.min()), int(xs.max()) + 1
        crop = arr[self.y0:self.y1, self.x0:self.x1]
        self.bgr = crop[:, :, [2, 1, 0]].astype(np.float32)
        self.a = (crop[:, :, 3].astype(np.float32) / 255.0)[:, :, None]

def alpha_blend_rgba(dst_bgr, ov_obj, alpha_mult=1.0, dy=0):
    """Fast ROI-only alpha-composite (accepts TightOverlay or raw RGBA numpy array)."""
    if alpha_mult <= 0.002 or ov_obj is None:
        return dst_bgr
    if isinstance(ov_obj, TightOverlay):
        if ov_obj.empty:
            return dst_bgr
        y0, y1 = ov_obj.y0 + dy, ov_obj.y1 + dy
        x0, x1 = ov_obj.x0, ov_obj.x1
        cy0, cy1 = max(0, y0), min(dst_bgr.shape[0], y1)
        cx0, cx1 = max(0, x0), min(dst_bgr.shape[1], x1)
        if cy1 <= cy0 or cx1 <= cx0:
            return dst_bgr
        sy0, sy1 = cy0 - y0, cy1 - y0
        sx0, sx1 = cx0 - x0, cx1 - x0
        a3 = ov_obj.a[sy0:sy1, sx0:sx1] * alpha_mult
        dst_roi = dst_bgr[cy0:cy1, cx0:cx1].astype(np.float32)
        src_roi = ov_obj.bgr[sy0:sy1, sx0:sx1]
        dst_bgr[cy0:cy1, cx0:cx1] = np.clip(dst_roi * (1.0 - a3) + src_roi * a3, 0, 255).astype(np.uint8)
        return dst_bgr
    # Fallback for small raw numpy RGBA patches (e.g., card borders)
    a3 = (ov_obj[:, :, 3].astype(np.float32) / 255.0)[:, :, None] * alpha_mult
    ov_bgr = ov_obj[:, :, [2, 1, 0]].astype(np.float32)
    out = dst_bgr.astype(np.float32) * (1.0 - a3) + ov_bgr * a3
    return np.clip(out, 0, 255).astype(np.uint8)


def pil_to_rgba_np(pil_img):
    return TightOverlay(pil_img)


_rounded_mask_cache = {}
def get_rounded_mask(w, h, r):
    r = max(0, min(int(round(r)), w // 2, h // 2))
    key = (w, h, r)
    if key not in _rounded_mask_cache:
        if r <= 1:
            m = np.ones((h, w), dtype=np.float32)
        else:
            # 2x supersampled anti-aliased rounded mask
            im = Image.new("L", (w * 2, h * 2), 0)
            ImageDraw.Draw(im).rounded_rectangle([0, 0, w * 2 - 1, h * 2 - 1], radius=r * 2, fill=255)
            im = im.resize((w, h), Image.Resampling.LANCZOS)
            m = np.array(im, dtype=np.float32) / 255.0
        _rounded_mask_cache[key] = m
    return _rounded_mask_cache[key]


_shadow_cache = {}
def get_shadow_patch(w, h, pad=22):
    key = (w, h, pad)
    if key not in _shadow_cache:
        sw, sh = w + pad * 2, h + pad * 2
        m = np.zeros((sh, sw), dtype=np.float32)
        m[pad:pad + h, pad:pad + w] = 1.0
        m = cv2.GaussianBlur(m, (0, 0), sigmaX=12, sigmaY=12) * 0.48
        _shadow_cache[key] = m
    return _shadow_cache[key]

_border_cache = {}
def get_border_rgba(w, h, r, border_col, border_alpha):
    key = (w, h, int(round(r)), border_col, int(round(border_alpha * 100)))
    if key not in _border_cache:
        b_im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ba = int(255 * border_alpha)
        ImageDraw.Draw(b_im).rounded_rectangle(
            [1, 1, w - 2, h - 2], radius=int(round(r)), outline=(*border_col, ba), width=2
        )
        _border_cache[key] = np.array(b_im, dtype=np.uint8)
    return _border_cache[key]

def paste_rounded_card(canvas_bgr, src_bgr, x, y, w, h, radius=26, border_col=None, border_alpha=0.38,
                       shadow=True, card_alpha=1.0):
    """Place a resized BGR image cleanly inside rounded box with cached drop shadow & hairline border."""
    if card_alpha <= 0.002 or w <= 4 or h <= 4:
        return canvas_bgr
    x, y, w, h = int(round(x)), int(round(y)), int(round(w)), int(round(h))
    resized = cv2.resize(src_bgr, (w, h), interpolation=cv2.INTER_AREA if src_bgr.shape[1] > w else cv2.INTER_LINEAR)
    mask = get_rounded_mask(w, h, radius) * card_alpha

    # Cached soft dark-jade outer shadow (10x faster!)
    if shadow and radius > 4 and card_alpha > 0.05:
        pad = 22
        sh_full = get_shadow_patch(w, h, pad)
        ax0, ay0 = x - pad, y - pad + 10
        cx0, cy0 = max(0, ax0), max(0, ay0)
        cx1, cy1 = min(W, ax0 + w + pad * 2), min(H, ay0 + h + pad * 2)
        if cx1 > cx0 and cy1 > cy0:
            roi = canvas_bgr[cy0:cy1, cx0:cx1].astype(np.float32)
            sh_roi = sh_full[cy0 - ay0:cy1 - ay0, cx0 - ax0:cx1 - ax0] * card_alpha
            canvas_bgr[cy0:cy1, cx0:cx1] = np.clip(roi * (1.0 - sh_roi[:, :, None]), 0, 255).astype(np.uint8)

    cx0, cy0 = max(0, x), max(0, y)
    cx1, cy1 = min(W, x + w), min(H, y + h)
    if cx1 <= cx0 or cy1 <= cy0:
        return canvas_bgr
    sx0, sy0 = cx0 - x, cy0 - y
    sx1, sy1 = sx0 + (cx1 - cx0), sy0 + (cy1 - cy0)

    m3 = mask[sy0:sy1, sx0:sx1, None]
    dst_roi = canvas_bgr[cy0:cy1, cx0:cx1].astype(np.float32)
    src_roi = resized[sy0:sy1, sx0:sx1].astype(np.float32)
    canvas_bgr[cy0:cy1, cx0:cx1] = np.clip(dst_roi * (1.0 - m3) + src_roi * m3, 0, 255).astype(np.uint8)

    if border_col is not None and radius > 4 and card_alpha > 0.05:
        b_np = get_border_rgba(w, h, radius, border_col, border_alpha * card_alpha)[sy0:sy1, sx0:sx1]
        canvas_bgr[cy0:cy1, cx0:cx1] = alpha_blend_rgba(canvas_bgr[cy0:cy1, cx0:cx1], b_np)
    return canvas_bgr


def ken_burns_frame(img_bgr, out_w, out_h, zoom, cx_frac=0.5, cy_frac=0.5):
    """Subpixel-smooth Ken Burns warpAffine (ZERO staircase jitter at 60fps!)."""
    ih, iw = img_bgr.shape[:2]
    # Base cover scale so img fills out_w x out_h cleanly
    base_scale = max(out_w / iw, out_h / ih) * zoom
    # Map center (cx_frac*iw, cy_frac*ih) -> (out_w/2, out_h/2)
    cx = cx_frac * iw
    cy = cy_frac * ih
    tx = out_w * 0.5 - cx * base_scale
    ty = out_h * 0.5 - cy * base_scale
    # Clamp translation so we never expose black borders
    tx = min(0.0, max(out_w - iw * base_scale, tx))
    ty = min(0.0, max(out_h - ih * base_scale, ty))
    M = np.array([[base_scale, 0.0, tx], [0.0, base_scale, ty]], dtype=np.float32)
    return cv2.warpAffine(img_bgr, M, (out_w, out_h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)


# ============================================================
# SOURCE READERS (PRE-CACHED B-ROLL CLIPS + EXACT MEZZANINE)
# ============================================================
class BrollClip:
    """Preloads only the exact needed seconds of a B-roll video, cropped & jade-graded for instant 60fps access."""
    def __init__(self, key, t_start, t_end, out_w=1080, out_h=1920, extra_crop=1.0, sat=0.62, tint=0.28):
        path = BROLL_FILES[key]
        cap = cv2.VideoCapture(path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        f0 = max(0, int(math.floor(t_start * fps)))
        f1 = int(math.ceil(t_end * fps)) + 4
        cap.set(cv2.CAP_PROP_POS_FRAMES, f0)
        frames = []
        for _ in range(f1 - f0):
            ok, fr = cap.read()
            if not ok:
                break
            # Center-crop to match target aspect ratio * extra_crop (crops any tiny corner watermark!)
            ih, iw = fr.shape[:2]
            target_ar = out_w / float(out_h)
            cur_ar = iw / float(ih)
            if cur_ar > target_ar:
                nw = int(round(ih * target_ar / extra_crop))
                nh = int(round(ih / extra_crop))
            else:
                nw = int(round(iw / extra_crop))
                nh = int(round(iw / target_ar / extra_crop))
            x0 = max(0, (iw - nw) // 2)
            y0 = max(0, (ih - nh) // 2)
            crop = fr[y0:y0 + nh, x0:x0 + nw]
            resized = cv2.resize(crop, (out_w, out_h), interpolation=cv2.INTER_AREA if nw > out_w else cv2.INTER_LINEAR)
            frames.append(grade_broll_sage(resized, sat_scale=sat, jade_tint=tint))
        cap.release()
        self.frames = frames
        self.fps = fps
        print(f"  [B-roll] Loaded {key} [{t_start:.1f}-{t_end:.1f}s] -> {len(frames)} graded frames ({out_w}x{out_h})")

    def get(self, local_t):
        if not self.frames:
            return BG_JADE_CANVAS.copy()
        idx = int(round(local_t * self.fps))
        idx = max(0, min(len(self.frames) - 1, idx))
        return self.frames[idx]


class MezzanineIP:
    """Frame-exact 60fps CFR reader for IMG_9301.MOV mezzanine (1440x2560)."""
    def __init__(self, path):
        self.cap = cv2.VideoCapture(path)
        self.total = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.cur_idx = -1
        self.last_frame = None

    def get_frame(self, src_t):
        idx = max(0, min(self.total - 1, int(round(src_t * FPS))))
        if idx == self.cur_idx and self.last_frame is not None:
            return self.last_frame
        if idx != self.cur_idx + 1:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, fr = self.cap.read()
        if ok:
            self.cur_idx = idx
            self.last_frame = fr
        return self.last_frame

    def crop_ip_for_state(self, src_t, zoom=1.18, y_eye_target=0.35, out_w=1080, out_h=1920):
        """
        Crop 冰冰 cleanly from 1440x2560 mezzanine and apply skin-safe sage grading ONLY on output ROI!
        In IMG_9301.MOV, 冰冰's eyes are around cy=0.415 of source height.
        Shifting crop window slightly downward places her eyes higher in frame (y_eye_target ~ 0.34 for State A!).
        """
        raw = self.get_frame(src_t)
        ih, iw = raw.shape[:2]  # 2560, 1440
        # Compute source window size preserving out_w/out_h aspect at requested zoom
        target_ar = out_w / float(out_h)
        # Base cover height in source pixels
        if (iw / ih) >= target_ar:
            base_h = ih
            base_w = ih * target_ar
        else:
            base_w = iw
            base_h = iw / target_ar
        cw = base_w / zoom
        ch = base_h / zoom
        # Place source eye (0.415 * ih) at y_eye_target * ch from top of crop
        eye_y = 0.415 * ih
        y0 = eye_y - y_eye_target * ch
        x0 = (iw - cw) * 0.5
        x0 = max(0.0, min(iw - cw, x0))
        y0 = max(0.0, min(ih - ch, y0))
        # Subpixel affine crop -> out_w x out_h
        sx = out_w / cw
        sy = out_h / ch
        M = np.array([[sx, 0.0, -x0 * sx], [0.0, sy, -y0 * sy]], dtype=np.float32)
        cropped = cv2.warpAffine(raw, M, (out_w, out_h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return grade_ip_sage(cropped)

    def close(self):
        self.cap.release()


# ============================================================
# VERTICAL IP CHOREOGRAPHY COMPOSITOR (State A <-> State B)
# ============================================================
# State A: Full screen (0, 0, 1080, 1920), radius=0, IP zoomed UP (eyes at ~34%)
# State B: Bottom companion card (295, 1085, 490, 500), radius=28, tight portrait (eyes at ~36%)
# Upper Visual Focal Box in State B: (70, 155, 940, 880), radius=28
UPPER_BOX = (70, 155, 940, 880, 28)
LOWER_IP  = (295, 1085, 490, 500, 28)

def render_vertical_ip_scene(mezz, src_t, p_down, upper_bgr=None, upper_rgba=None,
                             zoom_a=1.18, zoom_b=1.28, ip_alpha=1.0):
    """
    p_down = 0.0 -> State A (IP UP, full-screen dominant focal center!)
    p_down = 1.0 -> State B (IP DOWN in sleek companion card, focal center = UPPER_BOX!)
    0 < p_down < 1 -> Butter-smooth 60fps vertical glide & morph!
    """
    e = ease_in_out_cubic(p_down)

    if e <= 0.001:
        # Pure State A: IP UP & ZOOMED dominant
        frame = mezz.crop_ip_for_state(src_t, zoom=zoom_a, y_eye_target=0.35, out_w=W, out_h=H)
        frame = apply_scrim(frame, SCRIM_STANDARD)
        return frame

    # Start from deep obsidian-jade quiet-luxury canvas
    canvas = BG_JADE_CANVAS.copy()

    # 1. Draw UPPER FOCAL CONTENT ZONE (glides gently down 36px & fades in as e -> 1)
    ux, uy, uw, uh, ur = UPPER_BOX
    dy_u = int(round(-36.0 * (1.0 - e)))
    if upper_bgr is not None:
        paste_rounded_card(
            canvas, upper_bgr, ux, uy + dy_u, uw, uh, radius=ur,
            border_col=C_SAGE_MID, border_alpha=0.55, shadow=True, card_alpha=e
        )
    if upper_rgba is not None:
        canvas = alpha_blend_rgba(canvas, upper_rgba, alpha_mult=e, dy=dy_u)

    # 2. Draw IP FRAME morphing smoothly from State A -> State B!
    if ip_alpha > 0.002:
        ix = lerp(0.0, LOWER_IP[0], e)
        iy = lerp(0.0, LOWER_IP[1], e)
        iw = lerp(float(W), float(LOWER_IP[2]), e)
        ih = lerp(float(H), float(LOWER_IP[3]), e)
        ir = lerp(0.0, float(LOWER_IP[4]), e)
        cur_zoom = lerp(zoom_a, zoom_b, e)
        cur_eye = lerp(0.35, 0.37, e)
        ip_img = mezz.crop_ip_for_state(src_t, zoom=cur_zoom, y_eye_target=cur_eye,
                                        out_w=max(64, int(round(iw))), out_h=max(64, int(round(ih))))
        paste_rounded_card(
            canvas, ip_img, ix, iy, iw, ih, radius=ir,
            border_col=C_MIST_JADE if e > 0.15 else None,
            border_alpha=0.38 * e,
            shadow=(e > 0.12),
            card_alpha=ip_alpha,
        )
        if e < 0.08:
            canvas = apply_scrim(canvas, SCRIM_STANDARD)
    return canvas


# ============================================================
# OVERLAY & CARD GENERATORS (QUIET-LUXURY MONOCHROMATIC)
# ============================================================
def make_subtitle_rgba(text, emphasis=False, y_pos=1595):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    fsize = 56 if emphasis else 50
    font = get_font(FONT_SUB, fsize)
    col = (*C_JADE_GOLD, 255) if emphasis else (*C_IVORY, 255)
    draw_crisp_text(img, (W // 2, y_pos), text, font, fill=col,
                    shadow_alpha=240, shadow_blur=11, shadow_off=(0, 4), anchor_center=True, double_shadow=True)
    return pil_to_rgba_np(img)


def make_frosted_panel_img(w=940, h=880, r=28, fill_alpha=215):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ux, uy, uw, uh, ur = UPPER_BOX
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([ux, uy, ux + uw, uy + uh], radius=ur, fill=(*C_CARD_DARK, fill_alpha))
    d.rounded_rectangle([ux + 1, uy + 1, ux + uw - 2, uy + uh - 2], radius=ur, outline=(*C_SAGE_MID, 145), width=2)
    # Subtle top interior highlight line
    d.line([(ux + 48, uy + 2), (ux + uw - 48, uy + 2)], fill=(*C_MIST_JADE, 90), width=2)
    return im


def make_upper_title_overlay(title, sub=None, y=225, title_size=76, col=C_IVORY, sub_col=C_MIST_JADE):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    f_t = get_font(FONT_DISPLAY, title_size)
    draw_crisp_text(im, (W // 2, y), title, f_t, fill=(*col, 255), shadow_alpha=235, shadow_blur=14, shadow_off=(0, 6), anchor_center=True, double_shadow=True)
    if sub:
        f_s = get_font(FONT_SUB, 38)
        draw_crisp_text(im, (W // 2, y + title_size + 28), sub, f_s, fill=(*sub_col, 240), shadow_alpha=215, shadow_blur=8, shadow_off=(0, 3), anchor_center=True, double_shadow=True)
    return pil_to_rgba_np(im)


def make_s02_broll_title():
    """Minimalist editorial badge at top of S02 B04 CBD window."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ux, uy, uw, uh, _ = UPPER_BOX
    # Soft top dark-jade scrim inside upper box
    grad = Image.new("RGBA", (uw, 260), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for row in range(260):
        a = int(175 * (1.0 - row / 260.0) ** 1.4)
        gd.line([(0, row), (uw, row)], fill=(*C_BG_DARK, a))
    im.alpha_composite(grad, (ux, uy))
    f1 = get_font(FONT_SUB, 36)
    f2 = get_font(FONT_DISPLAY, 66)
    draw_crisp_text(im, (W // 2, uy + 48), "TREND · 北上广一线市场", f1, fill=(*C_MIST_JADE, 230), shadow_alpha=160, shadow_blur=8, anchor_center=True)
    draw_crisp_text(im, (W // 2, uy + 106), "连锁大酒店进军长租", f2, fill=(*C_IVORY, 255), shadow_alpha=210, shadow_blur=12, anchor_center=True)
    return pil_to_rgba_np(im)


def make_s02_price_card():
    """Sculptural monochromatic price anchor card inside UPPER_BOX: ¥1500–2000 / 月 (using STZHONGS for complete ¥/– glyphs!)."""
    im = make_frosted_panel_img(fill_alpha=228)
    ux, uy, uw, uh, _ = UPPER_BOX
    d = ImageDraw.Draw(im)
    f_tag = get_font(FONT_SUB, 38)
    f_num = get_font(FONT_SUB, 122)
    f_unit = get_font(FONT_SUB, 44)
    draw_crisp_text(im, (W // 2, uy + 195), "一线连锁酒店 · 长租月付", f_tag, fill=(*C_MIST_JADE, 235), shadow_alpha=150, shadow_blur=6, anchor_center=True)
    d.line([(W // 2 - 120, uy + 275), (W // 2 + 120, uy + 275)], fill=(*C_SAGE_MID, 175), width=2)
    draw_crisp_text(im, (W // 2, uy + 350), "¥1500 – 2000", f_num, fill=(*C_JADE_GOLD, 255), shadow_alpha=235, shadow_blur=18, shadow_off=(0, 8), anchor_center=True, double_shadow=True)
    draw_crisp_text(im, (W // 2, uy + 535), "/ 月 · 拎包即住", f_unit, fill=(*C_IVORY, 240), shadow_alpha=160, shadow_blur=8, anchor_center=True)
    d.line([(W // 2 - 120, uy + 625), (W // 2 + 120, uy + 625)], fill=(*C_SAGE_MID, 145), width=2)
    return pil_to_rgba_np(im)


def make_s03_breath_card():
    """S03 24.22s silent breath pocket negative-space title frame."""
    im = Image.new("RGBA", (W, H), (*C_BG_DARK, 255))
    d = ImageDraw.Draw(im)
    f_big = get_font(FONT_DISPLAY, 114)
    f_sm  = get_font(FONT_SUB, 36)
    d.line([(W // 2 - 90, 775), (W // 2 + 90, 775)], fill=(*C_SAGE_MID, 180), width=2)
    draw_crisp_text(im, (W // 2, 835), "酒店 · 抢饭碗", f_big, fill=(*C_IVORY, 255), shadow_alpha=190, shadow_blur=14, anchor_center=True)
    draw_crisp_text(im, (W // 2, 1000), "长 租 市 场 新 变 局", f_sm, fill=(*C_MIST_JADE, 220), shadow_alpha=120, shadow_blur=6, anchor_center=True)
    d.line([(W // 2 - 90, 1075), (W // 2 + 90, 1075)], fill=(*C_SAGE_MID, 180), width=2)
    return cv2.cvtColor(np.array(im.convert("RGB")), cv2.COLOR_RGB2BGR)


def make_s04_checklist(count):
    """Minimalist frameless vertical checklist in upper-third negative space of AI-1a/1b."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if count <= 0:
        return pil_to_rgba_np(im)
    d = ImageDraw.Draw(im)
    items = [
        ("01", "24H 酒店级安保"),
        ("02", "同款五星床垫"),
        ("03", "拎包直接入住"),
    ]
    x0, y0 = 115, 225
    # Crisp thin vertical accent line
    line_h = count * 102 - 20
    d.line([(x0, y0 + 10), (x0, y0 + line_h)], fill=(*C_MIST_JADE, 185), width=3)
    f_idx = get_font(FONT_SUB, 34)
    f_txt = get_font(FONT_DISPLAY, 58)
    for i in range(min(count, 3)):
        yy = y0 + i * 102
        is_cur = (i == count - 1)
        num_col = (*C_JADE_GOLD, 255) if is_cur else (*C_MIST_JADE, 225)
        txt_col = (*C_IVORY, 255) if is_cur else (*C_IVORY, 215)
        draw_crisp_text(im, (x0 + 32, yy + 14), items[i][0], f_idx, fill=num_col, shadow_alpha=220, shadow_blur=8, double_shadow=True)
        draw_crisp_text(im, (x0 + 105, yy), items[i][1], f_txt, fill=txt_col, shadow_alpha=235, shadow_blur=12, double_shadow=True)
    return pil_to_rgba_np(im)


_dyn_cache = {}
def cached_card(key, fn):
    if key not in _dyn_cache:
        _dyn_cache[key] = fn()
    return _dyn_cache[key]

def make_s05_price_compare(progress):
    """Animated monochromatic price comparison card inside UPPER_BOX (progress 0..1)."""
    q = int(round(clamp01(progress) * 60))
    return cached_card(("s05", q), lambda: _make_s05_price_compare(q / 60.0))

def _make_s05_price_compare(progress):
    p = ease_out_cubic(progress)
    im = make_frosted_panel_img(fill_alpha=228)
    ux, uy, uw, uh, _ = UPPER_BOX
    d = ImageDraw.Draw(im)

    f_sub = get_font(FONT_SUB, 34)
    f_h   = get_font(FONT_DISPLAY, 74)
    f_lbl = get_font(FONT_SUB, 40)
    f_val = get_font(FONT_SUB, 42)

    draw_crisp_text(im, (W // 2, uy + 95), "COST COMPARISON · 价格倒挂", f_sub, fill=(*C_MIST_JADE, 210), shadow_alpha=110, shadow_blur=5, anchor_center=True)
    draw_crisp_text(im, (W // 2, uy + 158), "比合租房 还要便宜", f_h, fill=(*C_IVORY, 255), shadow_alpha=200, shadow_blur=12, anchor_center=True)

    bx = ux + 86
    max_w = uw - 172

    # Bar 1: Hotel long-term rent (shorter, luminous mist-jade)
    y1 = uy + 350
    draw_crisp_text(im, (bx, y1), "连锁大酒店长租（含安保/床品）", f_lbl, fill=(*C_JADE_GOLD, 250), shadow_alpha=120, shadow_blur=5)
    bw1 = max(24, int(max_w * 0.54 * p))
    d.rounded_rectangle([bx, y1 + 64, bx + max_w, y1 + 122], radius=14, fill=(13, 27, 23, 150))
    d.rounded_rectangle([bx, y1 + 64, bx + bw1, y1 + 122], radius=14, fill=(*C_MIST_JADE, 235))
    if p > 0.35:
        draw_crisp_text(im, (bx + bw1 + 24, y1 + 68), "¥1500–2000", f_val, fill=(*C_JADE_GOLD, int(255 * clamp01((p - 0.35) / 0.4))), shadow_alpha=140, shadow_blur=6)

    # Bar 2: Traditional shared apartment (longer, muted sage)
    y2 = uy + 555
    draw_crisp_text(im, (bx, y2), "一线城市普通合租房", f_lbl, fill=(*C_MIST_JADE, 200), shadow_alpha=100, shadow_blur=5)
    bw2 = max(24, int(max_w * 0.84 * p))
    d.rounded_rectangle([bx, y2 + 64, bx + max_w, y2 + 122], radius=14, fill=(13, 27, 23, 150))
    d.rounded_rectangle([bx, y2 + 64, bx + bw2, y2 + 122], radius=14, fill=(*C_SAGE_MID, 215))
    if p > 0.60:
        draw_crisp_text(im, (bx + bw2 - 225, y2 + 72), "¥2200–3000+", get_font(FONT_SUB, 34), fill=(*C_IVORY, int(235 * clamp01((p - 0.60) / 0.35))), shadow_alpha=110, shadow_blur=4)

    return pil_to_rgba_np(im)


def make_s09_drawback_card(progress):
    """Minimalist obsidian-jade card for S09 '酒店的短板'."""
    q = int(round(clamp01(progress) * 45))
    return cached_card(("s09", q), lambda: _make_s09_drawback_card(q / 45.0))

def _make_s09_drawback_card(progress):
    p = ease_out_cubic(progress)
    im = make_frosted_panel_img(fill_alpha=228)
    ux, uy, uw, uh, _ = UPPER_BOX
    d = ImageDraw.Draw(im)
    f_sm = get_font(FONT_SUB, 36)
    f_lg = get_font(FONT_DISPLAY, 98)
    draw_crisp_text(im, (W // 2, uy + 285), "HOWEVER · 另一面", f_sm, fill=(*C_MIST_JADE, int(210 * p)), shadow_alpha=100, shadow_blur=5, anchor_center=True)
    draw_crisp_text(im, (W // 2, uy + 365), "酒店的短板", f_lg, fill=(*C_IVORY, int(255 * p)), shadow_alpha=210, shadow_blur=14, anchor_center=True)
    half_line = int(170 * p)
    if half_line > 2:
        d.line([(W // 2 - half_line, uy + 505), (W // 2 + half_line, uy + 505)], fill=(*C_SAGE_MID, 210), width=3)
    return pil_to_rgba_np(im)


def make_s13_signal_overlay(p1, p2):
    """S13 centered dramatic negative-space signal overlay over misty night skyline."""
    q1, q2 = int(round(clamp01(p1) * 30)), int(round(clamp01(p2) * 30))
    return cached_card(("s13", q1, q2), lambda: _make_s13_signal_overlay(q1 / 30.0, q2 / 30.0))

def _make_s13_signal_overlay(p1, p2):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if p1 > 0.01:
        a1 = int(235 * ease_out_cubic(p1))
        f1 = get_font(FONT_SUB, 44)
        draw_crisp_text(im, (W // 2, 735), "对持有多套房产的房东来说", f1, fill=(*C_MIST_JADE, a1), shadow_alpha=int(180 * p1), shadow_blur=10, anchor_center=True)
        hl = int(110 * ease_out_cubic(p1))
        d.line([(W // 2 - hl, 815), (W // 2 + hl, 815)], fill=(*C_SAGE_MID, int(190 * p1)), width=2)
    if p2 > 0.01:
        e2 = ease_out_cubic(p2)
        a2 = int(255 * e2)
        f2 = get_font(FONT_DISPLAY, 114)
        dy = int(18 * (1.0 - e2))
        draw_crisp_text(im, (W // 2, 865 + dy), "这是一个信号", f2, fill=(*C_JADE_GOLD, a2), shadow_alpha=int(235 * e2), shadow_blur=18, shadow_off=(0, 8), anchor_center=True)
    return pil_to_rgba_np(im)


def make_s14_dual_curves(p_up, p_down):
    """60fps private-banking editorial intersecting curve chart inside UPPER_BOX."""
    q1, q2 = int(round(clamp01(p_up) * 70)), int(round(clamp01(p_down) * 70))
    return cached_card(("s14", q1, q2), lambda: _make_s14_dual_curves(q1 / 70.0, q2 / 70.0))

def _make_s14_dual_curves(p_up, p_down):
    im = make_frosted_panel_img(fill_alpha=232)
    ux, uy, uw, uh, _ = UPPER_BOX
    d = ImageDraw.Draw(im)

    f_hdr = get_font(FONT_SUB, 34)
    f_t   = get_font(FONT_DISPLAY, 62)
    f_lbl = get_font(FONT_SUB, 36)
    draw_crisp_text(im, (W // 2, uy + 72), "RENTAL TREND · 市场剪刀差", f_hdr, fill=(*C_MIST_JADE, 200), shadow_alpha=90, shadow_blur=4, anchor_center=True)
    draw_crisp_text(im, (W // 2, uy + 128), "选择越多  红利越弱", f_t, fill=(*C_IVORY, 255), shadow_alpha=180, shadow_blur=10, anchor_center=True)

    # Chart bounding area
    gx0, gy0 = ux + 95, uy + 275
    gx1, gy1 = ux + uw - 95, uy + uh - 135
    gw, gh = gx1 - gx0, gy1 - gy0

    # Minimal subtle horizontal gridlines
    for k in range(5):
        yy = int(gy0 + gh * k / 4.0)
        d.line([(gx0, yy), (gx1, yy)], fill=(*C_SAGE_MID, 68), width=1)
    # Axes
    d.line([(gx0, gy1), (gx1, gy1)], fill=(*C_SAGE_MID, 155), width=2)
    d.line([(gx0, gy0), (gx0, gy1)], fill=(*C_SAGE_MID, 155), width=2)

    # Smooth curve generator (100 samples)
    N_PTS = 80
    ts = np.linspace(0.0, 1.0, N_PTS)
    # Curve 1: 租客选择 ↑ (smooth S-rise from lower-left to upper-right)
    pts_up = []
    for t in ts:
        x = gx0 + t * gw
        y_norm = 0.14 + 0.76 * (t ** 1.15)
        y = gy1 - y_norm * gh
        pts_up.append((x, y))

    # Curve 2: 租金红利 ↓ (smooth decay from upper-left to lower-right)
    pts_dn = []
    for t in ts:
        x = gx0 + t * gw
        y_norm = 0.86 - 0.72 * (t ** 1.1)
        y = gy1 - y_norm * gh
        pts_dn.append((x, y))

    # Draw Curve 1 up to p_up
    eu = ease_out_cubic(p_up)
    nu = int(round(eu * (N_PTS - 1)))
    if nu >= 2:
        # Soft glow pass
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(glow).line(pts_up[:nu + 1], fill=(*C_MIST_JADE, 120), width=12)
        im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(radius=6)))
        d = ImageDraw.Draw(im)
        d.line(pts_up[:nu + 1], fill=(*C_MIST_JADE, 245), width=6)
        px, py = pts_up[nu]
        d.ellipse([px - 10, py - 10, px + 10, py + 10], fill=(*C_IVORY, 255))
        if eu > 0.45:
            draw_crisp_text(im, (gx1 - 215, gy0 - 12), "租客选择 ↑", f_lbl, fill=(*C_MIST_JADE, int(255 * clamp01((eu - 0.45) / 0.4))), shadow_alpha=150, shadow_blur=6)

    # Draw Curve 2 up to p_down
    ed = ease_out_cubic(p_down)
    nd = int(round(ed * (N_PTS - 1)))
    if nd >= 2:
        glow2 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(glow2).line(pts_dn[:nd + 1], fill=(*C_JADE_GOLD, 110), width=12)
        im.alpha_composite(glow2.filter(ImageFilter.GaussianBlur(radius=6)))
        d = ImageDraw.Draw(im)
        d.line(pts_dn[:nd + 1], fill=(*C_JADE_GOLD, 240), width=6)
        px, py = pts_dn[nd]
        d.ellipse([px - 10, py - 10, px + 10, py + 10], fill=(*C_JADE_GOLD, 255))
        if ed > 0.45:
            draw_crisp_text(im, (gx1 - 215, gy1 + 16), "租金红利 ↓", f_lbl, fill=(*C_JADE_GOLD, int(255 * clamp01((ed - 0.45) / 0.4))), shadow_alpha=150, shadow_blur=6)

    return pil_to_rgba_np(im)


def make_s16_s17_options(active_side):
    """Side-by-side frosted emerald option cards inside UPPER_BOX: active_side in ('left', 'right')."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ux, uy, uw, uh, _ = UPPER_BOX
    d = ImageDraw.Draw(im)

    f_hdr = get_font(FONT_SUB, 36)
    draw_crisp_text(im, (W // 2, uy + 55), "ASSET PLANNING · 资产路径抉择", f_hdr, fill=(*C_MIST_JADE, 225), shadow_alpha=130, shadow_blur=6, anchor_center=True)

    gap = 34
    cw = (uw - gap) // 2
    ch = 620
    cy = uy + 145

    cards = [
        ("left",  ux,          "01", "继续出租", "守住现金流", "承压租金红利减弱"),
        ("right", cx := ux + cw + gap, "02", "择机卖掉", "锁定资产净值", "主动置换优质标的"),
    ]
    for side, bx, num, title, s1, s2 in cards:
        is_act = (side == active_side)
        fill_a = 232 if is_act else 125
        brd_col = C_JADE_GOLD if (is_act and side == "right") else (C_MIST_JADE if is_act else C_SAGE_MID)
        brd_a = 225 if is_act else 85
        d.rounded_rectangle([bx, cy, bx + cw, cy + ch], radius=24, fill=(*C_CARD_DARK, fill_a))
        d.rounded_rectangle([bx + 1, cy + 1, bx + cw - 2, cy + ch - 2], radius=24, outline=(*brd_col, brd_a), width=3 if is_act else 1)

        t_a = 255 if is_act else 110
        s_a = 225 if is_act else 85
        t_col = C_JADE_GOLD if (is_act and side == "right") else C_IVORY
        mid_x = bx + cw // 2
        draw_crisp_text(im, (mid_x, cy + 90), num, get_font(FONT_SUB, 38), fill=(*C_MIST_JADE, s_a), shadow_alpha=100 if is_act else 0, shadow_blur=4, anchor_center=True)
        d.line([(mid_x - 44, cy + 152), (mid_x + 44, cy + 152)], fill=(*brd_col, int(brd_a * 0.75)), width=2)
        draw_crisp_text(im, (mid_x, cy + 215), title, get_font(FONT_DISPLAY, 74), fill=(*t_col, t_a), shadow_alpha=190 if is_act else 0, shadow_blur=12, anchor_center=True)
        draw_crisp_text(im, (mid_x, cy + 375), s1, get_font(FONT_SUB, 36), fill=(*C_IVORY, s_a), shadow_alpha=90 if is_act else 0, shadow_blur=4, anchor_center=True)
        draw_crisp_text(im, (mid_x, cy + 435), s2, get_font(FONT_SUB, 32), fill=(*C_MIST_JADE, s_a), shadow_alpha=80 if is_act else 0, shadow_blur=4, anchor_center=True)
    return pil_to_rgba_np(im)


def make_s17_outro_overlay():
    """Minimalist closing prompt over serene emerald estate aerial."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f_q = get_font(FONT_DISPLAY, 56)
    f_b = get_font(FONT_SUB, 30)
    d.line([(W // 2 - 70, 825), (W // 2 + 70, 825)], fill=(*C_MIST_JADE, 180), width=2)
    draw_crisp_text(im, (W // 2, 875), "你的房产打算出租还是置换？", f_q, fill=(*C_IVORY, 255), shadow_alpha=240, shadow_blur=14, anchor_center=True, double_shadow=True)
    draw_crisp_text(im, (W // 2, 960), "评 论 区 聊 聊", get_font(FONT_SUB, 40), fill=(*C_JADE_GOLD, 255), shadow_alpha=215, shadow_blur=10, anchor_center=True, double_shadow=True)
    draw_crisp_text(im, (W // 2, 1625), "BINGBING  ·  豪宅高端资产单边代理", f_b, fill=(*C_MIST_JADE, 230), shadow_alpha=190, shadow_blur=6, anchor_center=True, double_shadow=True)
    return pil_to_rgba_np(im)


def make_corner_badge(text, ux=70, uy=155, uw=940, uh=880):
    """Subtle bottom-right editorial tag inside UPPER_BOX (uses STZHONGS for complete ↑/· glyphs!)."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = get_font(FONT_SUB, 42)
    tw, th, _, _ = text_bbox(text, f)
    pw, ph = tw + 56, th + 34
    bx = ux + uw - pw - 28
    by = uy + uh - ph - 28
    d.rounded_rectangle([bx, by, bx + pw, by + ph], radius=14, fill=(*C_BG_DARK, 210))
    d.rounded_rectangle([bx, by, bx + pw, by + ph], radius=14, outline=(*C_MIST_JADE, 160), width=2)
    draw_crisp_text(im, (bx + pw // 2, by + 15), text, f, fill=(*C_JADE_GOLD, 255), shadow_alpha=150, shadow_blur=6, anchor_center=True)
    return pil_to_rgba_np(im)


# ============================================================
# MAIN 60FPS STREAMING RENDER PIPELINE
# ============================================================
def main():
    t_start_all = time.time()
    with open(TIMELINE_JSON, encoding="utf-8") as f:
        tl = json.load(f)
    sh = {s["id"]: s for s in tl["shots"]}

    print("=== 1. Preloading AI Nano Banana stills & graded B-roll clips ===")
    ai_imgs = {}
    for k, p in AI_ASSETS.items():
        bgr = cv2.imread(p)
        if bgr is None:
            raise FileNotFoundError(f"Missing AI image: {p}")
        ai_imgs[k] = bgr
        print(f"  [AI] Loaded {k}: {bgr.shape[1]}x{bgr.shape[0]}")

    # Preload ONLY exact needed B-roll windows at exact target dimensions (fast & super crisp!)
    ux, uy, uw, uh, _ = UPPER_BOX
    brolls = {
        "S02_B04":  BrollClip("B04", 4.5, 11.2, out_w=uw, out_h=uh, extra_crop=1.05, sat=0.62, tint=0.28),
        "M1_B04":   BrollClip("B04", 1.5, 2.3,  out_w=W,  out_h=H,  extra_crop=1.04, sat=0.64, tint=0.25),
        "M2_B11":   BrollClip("B11", 11.2, 12.0, out_w=W, out_h=H,  extra_crop=1.10, sat=0.66, tint=0.24),
        "M3_B09":   BrollClip("B09", 4.5, 5.3,  out_w=W,  out_h=H,  extra_crop=1.04, sat=0.60, tint=0.28),
        "M4_B03":   BrollClip("B03", 1.6, 2.4,  out_w=W,  out_h=H,  extra_crop=1.04, sat=0.58, tint=0.30),
        "M5_B11":   BrollClip("B11", 16.0, 16.8, out_w=W, out_h=H,  extra_crop=1.12, sat=0.66, tint=0.24),
        "M6_B07":   BrollClip("B07", 5.0, 6.4,  out_w=W,  out_h=H,  extra_crop=1.02, sat=0.66, tint=0.24),
        "S06_B11":  BrollClip("B11", 12.8, 16.9, out_w=W, out_h=H,  extra_crop=1.12, sat=0.66, tint=0.25),
        "S12_B01":  BrollClip("B01", 3.0, 7.2,  out_w=uw, out_h=uh, extra_crop=1.04, sat=0.58, tint=0.28),
        "S13_B15":  BrollClip("B15", 5.5, 11.2, out_w=W,  out_h=H,  extra_crop=1.04, sat=0.52, tint=0.34),
        "S15_B07":  BrollClip("B07", 1.0, 4.8,  out_w=uw, out_h=uh, extra_crop=1.02, sat=0.66, tint=0.24),
        "S17_B16":  BrollClip("B16", 3.8, 6.4,  out_w=W,  out_h=H,  extra_crop=1.04, sat=0.64, tint=0.26),
    }

    print("=== 2. Pre-rendering static typographic & editorial overlay caches ===")
    ov = {
        "s01_accent":   make_upper_title_overlay("抢房东的饭碗", y=155, title_size=80, col=C_IVORY),
        "s02_broll_t":  make_s02_broll_title(),
        "s02_price":    make_s02_price_card(),
        "s03_breath":   make_s03_breath_card(),
        "s04_c1":       make_s04_checklist(1),
        "s04_c2":       make_s04_checklist(2),
        "s04_c3":       make_s04_checklist(3),
        "s06_tag":      make_upper_title_overlay("硬件 · 安保 · 酒店同款配置", y=225, title_size=56, col=C_IVORY),
        "s07_tag":      make_upper_title_overlay("放下身段 · 抢长租生意", y=160, title_size=60, col=C_MIST_JADE),
        "s08_metaphor": make_upper_title_overlay("高端餐饮 · 卖猪脚饭", sub="降 维 打 击", y=225, title_size=76, col=C_IVORY, sub_col=C_JADE_GOLD),
        "s10_cold":     make_upper_title_overlay("无厨房 · 无客厅", y=235, title_size=72, col=C_MIST_JADE),
        "s10_warm":     make_upper_title_overlay("缺了一点 家的感觉", y=235, title_size=76, col=C_IVORY),
        "s11_q":        make_upper_title_overlay("这算不算好事？", y=155, title_size=82, col=C_JADE_GOLD),
        "s11_a":        make_upper_title_overlay("绝对算是好事", y=155, title_size=82, col=C_IVORY),
        "s12_badge":    make_corner_badge("租客选择权 ↑"),
        "s15_b1":       make_corner_badge("01 · 居家优势？"),
        "s15_q2":       make_upper_title_overlay("是否有差异化？", y=155, title_size=80, col=C_JADE_GOLD),
        "s16_q":        make_upper_title_overlay("资产如何规划？", y=155, title_size=80, col=C_JADE_GOLD),
        "s16_left":     make_s16_s17_options("left"),
        "s17_right":    make_s16_s17_options("right"),
        "s17_outro":    make_s17_outro_overlay(),
    }

    # Exact synchronized breathing subtitles: (shot_id, local_t0, local_t1, text, emphasis, y_pos)
    sub_specs = [
        ("S01", 0.15, 1.60, "不知道你们刷到没有", True,  1595),
        ("S01", 1.66, 4.46, "酒店现在开始抢房东的饭碗了", True, 1595),
        ("S02", 0.28, 1.05, "北上广呢", False, 1640),
        ("S02", 1.34, 3.15, "不少的连锁大酒店", False, 1640),
        ("S02", 3.15, 5.06, "开始进军长租市场", False, 1640),
        ("S02", 5.50, 7.72, "一个月呀 才一千五到两千块钱", True, 1640),
        ("S04", 0.45, 2.68, "而且呀 还有 24 小时的安保", False, 1595),
        ("S04", 3.05, 4.62, "酒店的同款床垫", False, 1595),
        ("S04", 4.95, 6.15, "拎包就能入住", True, 1595),
        ("S05", 0.15, 1.48, "算下来的价格呢", False, 1640),
        ("S05", 1.48, 3.22, "比一些合租房还要便宜", True, 1640),
        ("S06", 0.10, 1.85, "硬件和安保", False, 1595),
        ("S06", 1.85, 3.35, "都是酒店的同款配置", False, 1595),
        ("S07", 0.10, 1.80, "那这些酒店放下身段", False, 1595),
        ("S07", 1.80, 3.32, "来抢长租的生意", False, 1595),
        ("S08", 0.07, 2.00, "就好比高端的餐饮店", False, 1595),
        ("S08", 2.20, 3.45, "出来卖猪脚饭", True, 1595),
        ("S08", 3.50, 4.52, "是一个道理", True, 1595),
        ("S09", 0.05, 2.48, "当然呢 酒店也有酒店的短板", False, 1640),
        ("S10", 0.05, 1.75, "没有厨房 没有客厅", False, 1595),
        ("S10", 2.15, 4.52, "住久了呢 缺了一点家的感觉", True, 1595),
        ("S11", 0.05, 1.88, "但是呢 这算不算好事啊？", True, 1595),
        ("S11", 2.25, 4.58, "对于普通人来说 绝对算是好事", True, 1595),
        ("S12", 0.06, 3.18, "那未来租客的选择性就会越来越多", False, 1640),
        ("S13", 0.06, 0.72, "不过呢", False, 1595),
        ("S13", 0.95, 3.92, "对持有多套房产的房东来说", False, 1595),
        ("S13", 4.30, 5.30, "这是一个信号", True, 1595),
        ("S14", 0.05, 1.92, "租客的选择越多", False, 1640),
        ("S14", 1.98, 4.68, "那租金的红利会慢慢的减弱", True, 1640),
        ("S15", 0.08, 3.12, "那自家房子是否有居家的优势", False, 1640),
        ("S15", 3.30, 4.50, "是否有差异化？", True, 1595),
        ("S16", 0.05, 2.15, "那资产怎么样去规划？", True, 1595),
        ("S16", 2.45, 3.82, "是继续出租呢", False, 1640),
        ("S17", 0.05, 1.72, "还是择机卖掉", True, 1595),
        ("S17", 1.88, 3.42, "值得好好的盘算", True, 1595),
    ]
    subs_by_shot = {}
    for sid, t0, t1, txt, emp, yp in sub_specs:
        subs_by_shot.setdefault(sid, []).append((t0, t1, make_subtitle_rgba(txt, emphasis=emp, y_pos=yp)))

    def apply_shot_sub(frame, sid, lt):
        for t0, t1, rgba in subs_by_shot.get(sid, []):
            if t0 <= lt <= t1:
                a_in = clamp01((lt - t0) / 0.10)
                a_out = clamp01((t1 - lt) / 0.10)
                return alpha_blend_rgba(frame, rgba, alpha_mult=min(a_in, a_out))
        return frame

    # ============================================================
    # 3. LAUNCH GPU H.264 NVENC STREAMING ENCODER
    # ============================================================
    cmd = [
        FFMPEG, "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "bgr24", "-r", str(FPS),
        "-i", "-",
        "-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", "17",
        "-b:v", "16M", "-maxrate", "24M", "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-r", str(FPS), "-fps_mode", "cfr",
        VIDEO_ONLY_MP4,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    mezz = MezzanineIP(MEZZ_VIDEO)

    print(f"=== 3. Rendering {tl['total_frames']} frames ({tl['total_dur']:.2f}s @ 60fps) via GPU NVENC ===")
    written = 0

    for shot in tl["shots"]:
        sid = shot["id"]
        n_f = shot["n_frames"]
        dur = shot["dur"]
        t_shot_start = time.time()

        # Pre-render smooth animation LUT for shots that animate vectors per frame
        for f_i in range(n_f):
            lt = f_i / float(FPS)
            frac = lt / max(dur, 1e-6)

            # ----------------------------------------------------
            # S01: State A — IP UP & ZOOMED (Interactive Hook #1)
            # ----------------------------------------------------
            if sid == "S01":
                src_t = 0.74 + lt
                z = lerp(1.16, 1.22, frac)
                frame = render_vertical_ip_scene(mezz, src_t, p_down=0.0, zoom_a=z)
                # Subtle display accent during "抢房东的饭碗" (2.55 -> 4.35)
                if 2.55 <= lt <= 4.45:
                    a = min(ease_out_cubic((lt - 2.55) / 0.25), clamp01((4.45 - lt) / 0.25))
                    frame = alpha_blend_rgba(frame, ov["s01_accent"], alpha_mult=a)
                # Clean gentle 0.28s fade-in from obsidian-jade
                if lt < 0.28:
                    k = ease_out_cubic(lt / 0.28)
                    frame = cv2.addWeighted(frame, k, BG_JADE_CANVAS, 1.0 - k, 0)

            # ----------------------------------------------------
            # S02: State A -> B (IP glides down, top CBD -> ¥1500-2000)
            # ----------------------------------------------------
            elif sid == "S02":
                src_t = 5.38 + lt
                p_down = clamp01(lt / 0.48)
                b_raw = brolls["S02_B04"].get(lt)
                # Subtle slow push on B04 upper window
                b_win = ken_burns_frame(b_raw, uw, uh, zoom=lerp(1.00, 1.08, frac))
                if lt < 5.35:
                    up_ov = ov["s02_broll_t"]
                    frame = render_vertical_ip_scene(mezz, src_t, p_down=p_down, upper_bgr=b_win, upper_rgba=up_ov, zoom_a=1.22)
                else:
                    # Smoothly bring in frosted price anchor card right on "一个月呀才1500到2000块钱"
                    kp = ease_out_cubic((lt - 5.35) / 0.30)
                    # Darken CBD slightly underneath
                    b_dim = (b_win.astype(np.float32) * (1.0 - 0.55 * kp)).astype(np.uint8)
                    frame = render_vertical_ip_scene(mezz, src_t, p_down=1.0, upper_bgr=b_dim, zoom_a=1.22)
                    frame = alpha_blend_rgba(frame, ov["s02_broll_t"], alpha_mult=max(0.0, 1.0 - kp * 1.4))
                    frame = alpha_blend_rgba(frame, ov["s02_price"], alpha_mult=kp)

            # ----------------------------------------------------
            # S03: State C — 24.22s Breath Pocket + 6-Hit Beat Montage!
            # ----------------------------------------------------
            elif sid == "S03":
                # Exact BGM 24.22 -> 27.82s beat boundaries (local time inside 3.60s S03):
                #   0.00-0.51: silent breath card "酒店 · 抢饭碗"
                #   0.51-0.94: Hit #1 (B04 CBD)
                #   0.94-1.36: Hit #2 (B11 curved glass)
                #   1.36-1.78: Hit #3 (B09 Raffles — PEAK!)
                #   1.78-2.21: Hit #4 (B03 twilight bridge)
                #   2.21-2.63: Hit #5 (B11 hotel lobby)
                #   2.63-3.60: Hit #6 (B07 emerald villas soft breath resolve)
                if lt < 0.51:
                    k = lt / 0.51
                    frame = ken_burns_frame(ov["s03_breath"], W, H, zoom=lerp(0.98, 1.04, k))
                else:
                    cuts = [
                        (0.51, 0.94, "M1_B04", True),
                        (0.94, 1.36, "M2_B11", False),
                        (1.36, 1.78, "M3_B09", True),
                        (1.78, 2.21, "M4_B03", False),
                        (2.21, 2.63, "M5_B11", False),
                        (2.63, 3.61, "M6_B07", False),
                    ]
                    frame = BG_JADE_CANVAS.copy()
                    for ca, cb, bkey, has_flash in cuts:
                        if ca <= lt < cb:
                            ct = lt - ca
                            cd = cb - ca
                            raw_b = brolls[bkey].get(ct)
                            # Beat-synced punch zoom (snaps in at 1.09x -> settles smoothly to 1.01x!)
                            z_hit = 1.01 + 0.085 * math.exp(-ct * 11.0)
                            if bkey == "M6_B07":
                                z_hit = lerp(1.06, 1.00, ct / cd)
                            frame = ken_burns_frame(raw_b, W, H, zoom=z_hit)
                            # Subtle 2-frame ivory jade impact flash on strongest beats (#1 & #3)
                            if has_flash and ct < 0.06:
                                fa = 0.24 * (1.0 - ct / 0.06)
                                flash_col = np.full_like(frame, (215, 232, 224))  # soft jade-ivory BGR
                                frame = cv2.addWeighted(frame, 1.0 - fa, flash_col, fa, 0)
                            # Tail soft breath blur & fade out on final 0.42s of Hit #6
                            if bkey == "M6_B07" and ct > cd - 0.42:
                                bf = clamp01((ct - (cd - 0.42)) / 0.42)
                                frame = cv2.GaussianBlur(frame, (0, 0), sigmaX=1.0 + 7.0 * bf)
                                frame = cv2.addWeighted(frame, 1.0 - 0.65 * bf, BG_JADE_CANVAS, 0.65 * bf, 0)
                            break

            # ----------------------------------------------------
            # S04: State C — AI-1a (24h security) -> AI-1b (mattress/suitcase)
            # ----------------------------------------------------
            elif sid == "S04":
                # Smooth cross-dissolve from AI-1a -> AI-1b across 2.75..3.15s
                f_1a = ken_burns_frame(ai_imgs["AI_1A"], W, H, zoom=lerp(1.00, 1.07, clamp01(lt / 3.2)), cx_frac=0.5, cy_frac=0.52)
                f_1b = ken_burns_frame(ai_imgs["AI_1B"], W, H, zoom=lerp(1.06, 1.00, clamp01((lt - 2.6) / 3.6)),
                                       cx_frac=lerp(0.47, 0.53, clamp01((lt - 2.6) / 3.6)), cy_frac=0.52)
                if lt < 2.75:
                    frame = f_1a
                elif lt < 3.15:
                    k = ease_in_out_cubic((lt - 2.75) / 0.40)
                    frame = cv2.addWeighted(f_1a, 1.0 - k, f_1b, k, 0)
                else:
                    frame = f_1b
                frame = apply_scrim(frame, SCRIM_HEAVY)
                if lt < 0.35:
                    k = ease_out_cubic(lt / 0.35)
                    frame = cv2.addWeighted(frame, k, BG_JADE_CANVAS, 1.0 - k, 0)
                # Progressive minimalist checklist overlays
                if lt >= 5.00:
                    frame = alpha_blend_rgba(frame, ov["s04_c3"], alpha_mult=clamp01((lt - 5.00) / 0.20))
                    if lt < 5.20:
                        frame = alpha_blend_rgba(frame, ov["s04_c2"], alpha_mult=1.0 - clamp01((lt - 5.00) / 0.20))
                elif lt >= 3.08:
                    frame = alpha_blend_rgba(frame, ov["s04_c2"], alpha_mult=clamp01((lt - 3.08) / 0.20))
                    if lt < 3.28:
                        frame = alpha_blend_rgba(frame, ov["s04_c1"], alpha_mult=1.0 - clamp01((lt - 3.08) / 0.20))
                elif lt >= 1.15:
                    frame = alpha_blend_rgba(frame, ov["s04_c1"], alpha_mult=clamp01((lt - 1.15) / 0.22))

            # ----------------------------------------------------
            # S05: State B — IP lower companion, top animated price bars
            # ----------------------------------------------------
            elif sid == "S05":
                src_t = 19.50 + lt
                bar_p = clamp01((lt - 0.15) / 0.85)
                card_ov = make_s05_price_compare(bar_p)
                ip_in = ease_out_cubic(lt / 0.38)
                frame = render_vertical_ip_scene(mezz, src_t, p_down=1.0, upper_rgba=card_ov, ip_alpha=ip_in)

            # ----------------------------------------------------
            # S06: State C — B11 luxury architecture & hotel lobby (hides NG-1!)
            # ----------------------------------------------------
            elif sid == "S06":
                raw_b = brolls["S06_B11"].get(lt)
                frame = ken_burns_frame(raw_b, W, H, zoom=lerp(1.00, 1.06, frac))
                frame = apply_scrim(frame, SCRIM_HEAVY)
                if 0.25 <= lt <= 3.35:
                    a = min(ease_out_cubic((lt - 0.25) / 0.25), clamp01((3.35 - lt) / 0.28))
                    frame = alpha_blend_rgba(frame, ov["s06_tag"], alpha_mult=a)
                if lt < 0.25:
                    k = ease_out_cubic(lt / 0.25)
                    frame = cv2.addWeighted(frame, k, BG_JADE_CANVAS, 1.0 - k, 0)

            # ----------------------------------------------------
            # S07: State A -> gentle lower anticipation (hides NG-2!)
            # ----------------------------------------------------
            elif sid == "S07":
                src_t = 37.25 + lt
                z = lerp(1.15, 1.20, frac)
                frame = render_vertical_ip_scene(mezz, src_t, p_down=0.0, zoom_a=z)
                if 0.35 <= lt <= 3.10:
                    a = min(ease_out_cubic((lt - 0.35) / 0.25), clamp01((3.10 - lt) / 0.25))
                    frame = alpha_blend_rgba(frame, ov["s07_tag"], alpha_mult=a)

            # ----------------------------------------------------
            # S08: State C (AI-2 Michelin Pork Rice) -> State A (Smiling IP!)
            # ----------------------------------------------------
            elif sid == "S08":
                if lt < 3.47:
                    # Pure AI-2 fine-dining pork rice slow cinematic push!
                    k = lt / 3.47
                    frame = ken_burns_frame(ai_imgs["AI_2"], W, H, zoom=lerp(1.00, 1.08, k), cx_frac=0.50, cy_frac=0.55)
                    frame = apply_scrim(frame, SCRIM_STANDARD)
                    if lt >= 0.25:
                        a = min(ease_out_cubic((lt - 0.25) / 0.25), clamp01((3.40 - lt) / 0.20))
                        frame = alpha_blend_rgba(frame, ov["s08_metaphor"], alpha_mult=a)
                else:
                    # Cut right on "是一个道理" to big smiling IP + 0.65s silky smile breath!
                    if lt <= 4.50:
                        src_t = 40.85 + lt
                    else:
                        # Silky 0.60x micro slow-mo over natural silent smile frames (45.35 -> 45.74)
                        src_t = 45.35 + (lt - 4.50) * 0.58
                    k2 = (lt - 3.47) / (dur - 3.47)
                    frame = render_vertical_ip_scene(mezz, src_t, p_down=0.0, zoom_a=lerp(1.18, 1.22, k2))

            # ----------------------------------------------------
            # S09: State A -> B (IP glides smoothly down, top "酒店的短板")
            # ----------------------------------------------------
            elif sid == "S09":
                src_t = 45.76 + lt
                p_down = clamp01(lt / 0.45)
                card_ov = make_s09_drawback_card(clamp01((lt - 0.10) / 0.65))
                frame = render_vertical_ip_scene(mezz, src_t, p_down=p_down, upper_rgba=card_ov, zoom_a=1.22)

            # ----------------------------------------------------
            # S10: State C — AI-3a (cold hotel) -> AI-3b (warm home + 0.75s breath!)
            # ----------------------------------------------------
            elif sid == "S10":
                f_cold = ken_burns_frame(ai_imgs["AI_3A"], W, H, zoom=lerp(1.06, 1.00, clamp01(lt / 2.4)))
                f_warm = ken_burns_frame(ai_imgs["AI_3B"], W, H, zoom=lerp(1.00, 1.065, clamp01((lt - 1.8) / 3.5)),
                                         cx_frac=lerp(0.48, 0.52, clamp01((lt - 1.8) / 3.5)), cy_frac=0.52)
                if lt < 1.85:
                    frame = f_cold
                elif lt < 2.40:
                    k = ease_in_out_cubic((lt - 1.85) / 0.55)
                    frame = cv2.addWeighted(f_cold, 1.0 - k, f_warm, k, 0)
                else:
                    frame = f_warm
                frame = apply_scrim(frame, SCRIM_HEAVY)
                if 0.15 <= lt <= 1.85:
                    a = min(ease_out_cubic((lt - 0.15) / 0.22), clamp01((1.85 - lt) / 0.25))
                    frame = alpha_blend_rgba(frame, ov["s10_cold"], alpha_mult=a)
                elif 2.35 <= lt <= 4.75:
                    a = min(ease_out_cubic((lt - 2.35) / 0.30), clamp01((4.75 - lt) / 0.45))
                    frame = alpha_blend_rgba(frame, ov["s10_warm"], alpha_mult=a)

            # ----------------------------------------------------
            # S11: State A — ★ CORE INTERACTIVE PEAK (Big IP Dominant!)
            # ----------------------------------------------------
            elif sid == "S11":
                src_t = 53.45 + lt
                z = lerp(1.20, 1.26, frac)
                frame = render_vertical_ip_scene(mezz, src_t, p_down=0.0, zoom_a=z)
                if 0.25 <= lt <= 2.00:
                    a = min(ease_out_cubic((lt - 0.25) / 0.20), clamp01((2.00 - lt) / 0.18))
                    frame = alpha_blend_rgba(frame, ov["s11_q"], alpha_mult=a)
                elif 2.25 <= lt <= 4.50:
                    a = min(ease_out_cubic((lt - 2.25) / 0.22), clamp01((4.50 - lt) / 0.22))
                    frame = alpha_blend_rgba(frame, ov["s11_a"], alpha_mult=a)

            # ----------------------------------------------------
            # S12: State A -> B (Urban towers B01 + 0.65s turning-point pause)
            # ----------------------------------------------------
            elif sid == "S12":
                src_t = min(61.85, 58.40 + lt)
                p_down = clamp01(lt / 0.45)
                b_raw = brolls["S12_B01"].get(lt)
                b_win = ken_burns_frame(b_raw, uw, uh, zoom=lerp(1.00, 1.07, frac))
                frame = render_vertical_ip_scene(mezz, src_t, p_down=p_down, upper_bgr=b_win, upper_rgba=ov["s12_badge"], zoom_a=1.26)
                # Subtle contemplative dim during final 0.65s turning-point pause
                if lt > 3.20:
                    dk = ease_in_out_cubic((lt - 3.20) / 0.65) * 0.32
                    frame = cv2.addWeighted(frame, 1.0 - dk, BG_JADE_CANVAS, dk, 0)

            # ----------------------------------------------------
            # S13: State C — Multi-property landlord warning (B15 misty night)
            # ----------------------------------------------------
            elif sid == "S13":
                raw_b = brolls["S13_B15"].get(lt)
                frame = ken_burns_frame(raw_b, W, H, zoom=lerp(1.00, 1.08, frac))
                # Deeper cinema dark-jade veil for commanding negative space legibility
                frame = cv2.addWeighted(frame, 0.72, BG_JADE_CANVAS, 0.28, 0)
                frame = apply_scrim(frame, SCRIM_HEAVY)
                p1 = clamp01((lt - 0.85) / 0.40)
                p2 = clamp01((lt - 4.20) / 0.35)
                if p1 > 0.005:
                    sig_ov = make_s13_signal_overlay(p1, p2)
                    frame = alpha_blend_rgba(frame, sig_ov)

            # ----------------------------------------------------
            # S14: State B — Animated Dual Curves + 0.55s Reflective Pause
            # ----------------------------------------------------
            elif sid == "S14":
                src_t = min(72.60, 67.70 + lt)
                p_up = clamp01((lt - 0.15) / 1.95)
                p_dn = clamp01((lt - 1.95) / 2.25)
                chart_ov = make_s14_dual_curves(p_up, p_dn)
                ip_in = ease_out_cubic(lt / 0.38)
                frame = render_vertical_ip_scene(mezz, src_t, p_down=1.0, upper_rgba=chart_ov, ip_alpha=ip_in)

            # ----------------------------------------------------
            # S15: State B -> A! (B07 Lakeside Villa -> IP climbs UP & expands!)
            # ----------------------------------------------------
            elif sid == "S15":
                src_t = 72.80 + lt
                # Stay in State B (p_down=1) for "居家优势" (0..3.10s), then smoothly CLIMB UP to State A (3.10..3.58s)!
                p_down = 1.0 - clamp01((lt - 3.10) / 0.48)
                b_raw = brolls["S15_B07"].get(min(lt, 3.6))
                b_win = ken_burns_frame(b_raw, uw, uh, zoom=lerp(1.00, 1.07, clamp01(lt / 3.5)))
                frame = render_vertical_ip_scene(mezz, src_t, p_down=p_down, upper_bgr=b_win, upper_rgba=ov["s15_b1"], zoom_a=1.19)
                if lt >= 3.35:
                    a = min(ease_out_cubic((lt - 3.35) / 0.22), clamp01((dur - lt) / 0.20))
                    frame = alpha_blend_rgba(frame, ov["s15_q2"], alpha_mult=a)

            # ----------------------------------------------------
            # S16: State A ("资产如何规划？") -> State B (Left card "继续出租")
            # ----------------------------------------------------
            elif sid == "S16":
                src_t = 77.65 + lt
                p_down = clamp01((lt - 2.28) / 0.45)
                frame = render_vertical_ip_scene(mezz, src_t, p_down=p_down, upper_rgba=ov["s16_left"], zoom_a=lerp(1.19, 1.22, clamp01(lt / 2.3)))
                if 0.15 <= lt <= 2.25:
                    a = min(ease_out_cubic((lt - 0.15) / 0.22), clamp01((2.25 - lt) / 0.20))
                    frame = alpha_blend_rgba(frame, ov["s16_q"], alpha_mult=a)

            # ----------------------------------------------------
            # S17: State B ("择机卖掉") -> State A (Finale Smile!) -> State C (B16 Outro!)
            # ----------------------------------------------------
            elif sid == "S17":
                # 0.00-0.68s: Right card "择机卖掉" illuminates in State B
                # 0.68-1.16s: IP climbs UP & expands into State A commanding close-up (1.20x -> 1.25x)!
                # 3.40-4.45s: Pure warm silent direct-to-lens smile (real frames 84.95 -> 86.00!)
                # 4.35-5.05s: Serene dissolve to B16 emerald luxury estate + closing prompt!
                src_t = min(86.45, 81.55 + lt)
                p_down = 1.0 - clamp01((lt - 0.68) / 0.48)
                z_end = lerp(1.20, 1.25, clamp01((lt - 1.15) / 3.3))
                if lt < 4.35:
                    frame = render_vertical_ip_scene(mezz, src_t, p_down=p_down, upper_rgba=ov["s17_right"], zoom_a=z_end)
                else:
                    outro_t = lt - 4.35
                    b_end = brolls["S17_B16"].get(outro_t)
                    f_outro = ken_burns_frame(b_end, W, H, zoom=lerp(1.07, 1.00, clamp01(outro_t / 1.95)))
                    f_outro = cv2.addWeighted(f_outro, 0.50, BG_JADE_CANVAS, 0.50, 0)
                    f_outro = apply_scrim(f_outro, SCRIM_HEAVY)
                    if lt < 5.05:
                        f_ip = render_vertical_ip_scene(mezz, src_t, p_down=0.0, zoom_a=z_end)
                        k = ease_in_out_cubic((lt - 4.35) / 0.70)
                        frame = cv2.addWeighted(f_ip, 1.0 - k, f_outro, k, 0)
                    else:
                        frame = f_outro
                    # Closing engagement line fades in gently
                    a_out_txt = ease_out_cubic((lt - 4.65) / 0.45)
                    frame = alpha_blend_rgba(frame, ov["s17_outro"], alpha_mult=a_out_txt)
                    # Graceful cinema fade to deep obsidian-jade over final 0.55s
                    if lt > dur - 0.55:
                        fk = ease_in_out_cubic((lt - (dur - 0.55)) / 0.55)
                        frame = cv2.addWeighted(frame, 1.0 - fk, BG_JADE_CANVAS, fk, 0)

            # Apply synchronized breathing subtitle
            frame = apply_shot_sub(frame, sid, lt)
            proc.stdin.write(frame.tobytes())
            written += 1

        print(f"  Rendered {sid} ({n_f:3d}f, {dur:4.2f}s) in {time.time() - t_shot_start:.1f}s", flush=True)

    mezz.close()
    proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", errors="ignore")
    rc = proc.wait()
    if rc != 0:
        print("NVENC ERROR:", err[-2000:])
        raise RuntimeError(f"FFmpeg encode failed with code {rc}")
    print(f"=== Video stream complete: {written} frames in {time.time() - t_start_all:.1f}s ===")

    # ============================================================
    # 4. MUX VIDEO + MASTER AUDIO -> FINAL MP4
    # ============================================================
    print(f"=== 4. Muxing final master -> {FINAL_OUT} ===")
    mux_cmd = [
        FFMPEG, "-y",
        "-i", VIDEO_ONLY_MP4,
        "-i", MASTER_WAV,
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart",
        "-shortest",
        FINAL_OUT,
    ]
    res = subprocess.run(mux_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        print("MUX ERROR:", res.stderr[-2000:])
        raise RuntimeError("Mux failed")
    sz_mb = os.path.getsize(FINAL_OUT) / (1024 * 1024)
    print(f"SUCCESS! Final master saved: {FINAL_OUT} ({sz_mb:.1f} MB, total elapsed {time.time() - t_start_all:.1f}s)")


if __name__ == "__main__":
    main()
