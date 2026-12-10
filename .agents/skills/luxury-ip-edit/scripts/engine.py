"""
Reusable 60fps quiet-luxury vertical IP rendering engine for the luxury-ip-edit skill.

Provides:
- Monochromatic palette presets ('sage-emerald', 'mocha-gold')
- 64x64x64 3D LUT fast skin-safe IP grading & unified B-roll grading
- TightOverlay ROI-only alpha compositing
- Cached drop-shadow & hairline-border rounded card compositor
- Smooth 60fps State A (IP UP zoomed) <-> State B (IP DOWN companion + UPPER_BOX focal) vertical morph
- Subpixel-smooth Ken Burns warpAffine
- Safe-zone crisp typography with double-pass drop shadow (handling 南西油墨宋 glyph rules)
- GPU NVENC mezzanine conformer & final MP4 muxer
"""
import os
import math
import subprocess
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FFMPEG = r"D:\tool\autocut\ffmpeg.exe"
if not os.path.exists(FFMPEG):
    FFMPEG = "ffmpeg"

W, H = 1080, 1920
FPS = 60

UPPER_BOX = (70, 155, 940, 880, 28)
LOWER_IP  = (295, 1085, 490, 500, 28)

FONT_DISPLAY = r"D:\天翼云盘下载\ai\南西油墨宋.ttf"
FONT_SUB     = r"C:\Windows\Fonts\STZHONGS.TTF"

# ============================================================
# MONOCHROMATIC PALETTE PRESETS (RGB)
# ============================================================
PALETTES = {
    "sage-emerald": {
        "bg_dark":   (13, 27, 23),    # #0D1B17 墨玉深绿
        "bg_mid":    (20, 38, 32),    # #142620 深林底
        "card_dark": (27, 54, 46),    # #1B362E 深松石绿
        "mid":       (74, 111, 98),   # #4A6F62 黛青鼠尾草
        "accent":    (167, 195, 183), # #A7C3B7 雾玉浅青
        "ivory":     (242, 246, 244), # #F2F6F4 玉脂月白
        "focal":     (226, 230, 213), # #E2E6D5 浅青玉金
        "tint_bgr":  (26.0, 44.0, 20.0),
        "dark_bgr":  (21.0, 25.0, 12.0),
    },
    "mocha-gold": {
        "bg_dark":   (20, 17, 14),    # #14110E 曜石深咖
        "bg_mid":    (34, 28, 22),    # #221C16 暖棕底
        "card_dark": (40, 33, 26),    # #28211A 深摩卡
        "mid":       (107, 89, 71),   # #6B5947 暖岩棕
        "accent":    (198, 174, 138), # #C6AE8A 雾香槟金
        "ivory":     (245, 241, 234), # #F5F1EA 暖象牙白
        "focal":     (230, 213, 184), # #E6D5B8 鎏金象牙
        "tint_bgr":  (22.0, 32.0, 44.0),
        "dark_bgr":  (14.0, 17.0, 20.0),
    },
}


# ============================================================
# EASING & FONTS
# ============================================================
def clamp01(x):
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)

def ease_out_cubic(x):
    x = clamp01(x)
    return 1.0 - (1.0 - x) ** 3

def ease_in_out_cubic(x):
    x = clamp01(x)
    return 4 * x * x * x if x < 0.5 else 1.0 - ((-2 * x + 2) ** 3) / 2.0

def lerp(a, b, t):
    return a + (b - a) * t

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
                    shadow_alpha=215, shadow_blur=10, shadow_off=(0, 5),
                    anchor_center=False, double_shadow=False):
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
            img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(radius=max(2, shadow_blur // 3))))
    ImageDraw.Draw(img).text((x, y), text, font=font, fill=fill)


# ============================================================
# CANVASES, SCRIMS & 64^3 3D LUT COLOR GRADING
# ============================================================
def make_bg_canvas(preset="sage-emerald"):
    pal = PALETTES[preset]
    yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, W, dtype=np.float32)[None, :]
    rad = np.exp(-((xx * 0.85) ** 2 + ((yy - 0.35) * 1.4) ** 2))
    c0 = np.array(pal["bg_dark"][::-1], dtype=np.float32)
    c1 = np.array(pal["card_dark"][::-1], dtype=np.float32)
    img = c0[None, None, :] * (1.0 - 0.50 * rad[:, :, None]) + c1[None, None, :] * (0.50 * rad[:, :, None])
    return np.clip(img, 0, 255).astype(np.uint8)

def make_vertical_scrim(top_h=440, top_a=0.38, bot_h=460, bot_a=0.54, preset="sage-emerald"):
    top_w = ((np.linspace(1.0, 0.0, top_h, dtype=np.float32) ** 1.6) * top_a)[:, None, None] if top_h > 0 else None
    bot_w = ((np.linspace(0.0, 1.0, bot_h, dtype=np.float32) ** 1.5) * bot_a)[:, None, None] if bot_h > 0 else None
    return {
        "top_n": top_h, "top_w": top_w,
        "bot_n": bot_h, "bot_w": bot_w,
        "dark_bgr": np.array(PALETTES[preset]["dark_bgr"], dtype=np.float32),
    }

def apply_scrim(frame_bgr, scrim):
    if frame_bgr.shape[0] != H:
        return frame_bgr
    out = frame_bgr.copy()
    dark = scrim["dark_bgr"]
    if scrim["top_n"] > 0:
        n, w = scrim["top_n"], scrim["top_w"]
        out[:n] = np.clip(out[:n].astype(np.float32) * (1.0 - w) + dark * w, 0, 255).astype(np.uint8)
    if scrim["bot_n"] > 0:
        n, w = scrim["bot_n"], scrim["bot_w"]
        out[H - n:] = np.clip(out[H - n:].astype(np.float32) * (1.0 - w) + dark * w, 0, 255).astype(np.uint8)
    return out


def _build_3d_lut(fn, bits=6):
    n = 1 << bits
    vals = np.linspace(0, 255, n, dtype=np.uint8)
    bb, gg, rr = np.meshgrid(vals, vals, vals, indexing="ij")
    cube = np.stack([bb, gg, rr], axis=-1).reshape(n * n, n, 3)
    return fn(cube).reshape(n, n, n, 3)


def _grade_ip_core(bgr, preset):
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    if preset == "sage-emerald":
        gm = np.clip((h - 22.0) / 10.0, 0, 1) * np.clip((96.0 - h) / 12.0, 0, 1) * np.clip((s - 20.0) / 25.0, 0, 1)
        h = h + gm * 12.0
        s = s * (1.0 - 0.36 * gm)
        v = v * (1.0 - 0.11 * gm)
    else:  # mocha-gold: gently tame cold blues/greens into refined warm neutral
        cm = np.clip((h - 32.0) / 12.0, 0, 1) * np.clip((135.0 - h) / 15.0, 0, 1) * np.clip((s - 20.0) / 25.0, 0, 1)
        s = s * (1.0 - 0.34 * cm)
        v = v * (1.0 - 0.08 * cm)
    out = cv2.cvtColor(
        np.stack([np.clip(h, 0, 179), np.clip(s, 0, 255), np.clip(v, 0, 255)], axis=2).astype(np.uint8),
        cv2.COLOR_HSV2BGR,
    ).astype(np.float32)
    luma = (0.114 * out[:, :, 0] + 0.587 * out[:, :, 1] + 0.299 * out[:, :, 2]) / 255.0
    sh_w = np.clip((0.36 - luma) / 0.36, 0.0, 1.0) ** 1.6
    if preset == "sage-emerald":
        out[:, :, 0] += sh_w * 5.0
        out[:, :, 1] += sh_w * 9.0
        out[:, :, 2] -= sh_w * 3.0
    else:
        out[:, :, 0] -= sh_w * 4.0
        out[:, :, 1] += sh_w * 3.0
        out[:, :, 2] += sh_w * 7.0
    n = np.clip(out / 255.0, 0.0, 1.0)
    n = n * 0.92 + (3 * n * n - 2 * n * n * n) * 0.08
    return np.clip(n * 255.0, 0, 255).astype(np.uint8)


def _grade_broll_core(bgr, preset, sat_scale=0.62, tint_strength=0.28):
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[:, :, 1] *= sat_scale
    h = hsv[:, :, 0]
    if preset == "sage-emerald":
        gm = np.clip((h - 24.0) / 10.0, 0, 1) * np.clip((92.0 - h) / 10.0, 0, 1)
        bm = np.clip((h - 95.0) / 12.0, 0, 1) * np.clip((132.0 - h) / 12.0, 0, 1)
        hsv[:, :, 0] = np.clip(h + gm * 10.0 - bm * 12.0, 0, 179)
    out = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
    luma = (0.114 * out[:, :, 0] + 0.587 * out[:, :, 1] + 0.299 * out[:, :, 2]) / 255.0
    tint_bgr = np.array(PALETTES[preset]["tint_bgr"], dtype=np.float32)
    w = (1.0 - np.clip(luma, 0.0, 1.0) ** 1.15) * tint_strength
    out = out * (1.0 - w[:, :, None]) + tint_bgr[None, None, :] * w[:, :, None]
    n = np.clip(out / 255.0, 0.0, 1.0)
    n = n * 0.84 + (3 * n * n - 2 * n * n * n) * 0.16
    return np.clip(n * 255.0, 0, 255).astype(np.uint8)


_IP_LUTS = {}
_BROLL_LUTS = {}

def grade_ip(bgr, preset="sage-emerald"):
    if preset not in _IP_LUTS:
        _IP_LUTS[preset] = _build_3d_lut(lambda c: _grade_ip_core(c, preset), bits=6)
    lut = _IP_LUTS[preset]
    return lut[bgr[:, :, 0] >> 2, bgr[:, :, 1] >> 2, bgr[:, :, 2] >> 2]

def grade_broll(bgr, preset="sage-emerald", sat_scale=0.62, tint_strength=0.28):
    key = (preset, round(sat_scale, 2), round(tint_strength, 2))
    if key not in _BROLL_LUTS:
        _BROLL_LUTS[key] = _build_3d_lut(lambda c: _grade_broll_core(c, preset, sat_scale, tint_strength), bits=6)
    lut = _BROLL_LUTS[key]
    return lut[bgr[:, :, 0] >> 2, bgr[:, :, 1] >> 2, bgr[:, :, 2] >> 2]


# ============================================================
# ROI COMPOSITING, CACHED ROUNDED CARDS & KEN BURNS
# ============================================================
class TightOverlay:
    """Stores ONLY the non-transparent bounding box of a PIL RGBA overlay for 15x faster compositing."""
    def __init__(self, pil_img):
        arr = np.array(pil_img, dtype=np.uint8)
        ys, xs = np.where(arr[:, :, 3] > 0)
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
        dst_bgr[cy0:cy1, cx0:cx1] = np.clip(dst_roi * (1.0 - a3) + ov_obj.bgr[sy0:sy1, sx0:sx1] * a3, 0, 255).astype(np.uint8)
        return dst_bgr
    a3 = (ov_obj[:, :, 3].astype(np.float32) / 255.0)[:, :, None] * alpha_mult
    ov_bgr = ov_obj[:, :, [2, 1, 0]].astype(np.float32)
    return np.clip(dst_bgr.astype(np.float32) * (1.0 - a3) + ov_bgr * a3, 0, 255).astype(np.uint8)


_rounded_mask_cache = {}
_shadow_cache = {}
_border_cache = {}

def _get_rounded_mask(w, h, r):
    r = max(0, min(int(round(r)), w // 2, h // 2))
    k = (w, h, r)
    if k not in _rounded_mask_cache:
        if r <= 1:
            m = np.ones((h, w), dtype=np.float32)
        else:
            im = Image.new("L", (w * 2, h * 2), 0)
            ImageDraw.Draw(im).rounded_rectangle([0, 0, w * 2 - 1, h * 2 - 1], radius=r * 2, fill=255)
            m = np.array(im.resize((w, h), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
        _rounded_mask_cache[k] = m
    return _rounded_mask_cache[k]

def _get_shadow_patch(w, h, pad=22):
    k = (w, h, pad)
    if k not in _shadow_cache:
        m = np.zeros((h + pad * 2, w + pad * 2), dtype=np.float32)
        m[pad:pad + h, pad:pad + w] = 1.0
        _shadow_cache[k] = cv2.GaussianBlur(m, (0, 0), sigmaX=12, sigmaY=12) * 0.48
    return _shadow_cache[k]

def _get_border_rgba(w, h, r, border_col, border_alpha):
    k = (w, h, int(round(r)), border_col, int(round(border_alpha * 100)))
    if k not in _border_cache:
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(im).rounded_rectangle(
            [1, 1, w - 2, h - 2], radius=int(round(r)), outline=(*border_col, int(255 * border_alpha)), width=2
        )
        _border_cache[k] = np.array(im, dtype=np.uint8)
    return _border_cache[k]

def paste_rounded_card(canvas_bgr, src_bgr, x, y, w, h, radius=26, border_col=None,
                       border_alpha=0.38, shadow=True, card_alpha=1.0):
    if card_alpha <= 0.002 or w <= 4 or h <= 4:
        return canvas_bgr
    x, y, w, h = int(round(x)), int(round(y)), int(round(w)), int(round(h))
    resized = cv2.resize(src_bgr, (w, h), interpolation=cv2.INTER_AREA if src_bgr.shape[1] > w else cv2.INTER_LINEAR)
    mask = _get_rounded_mask(w, h, radius) * card_alpha

    if shadow and radius > 4 and card_alpha > 0.05:
        pad = 22
        sh_full = _get_shadow_patch(w, h, pad)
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
    canvas_bgr[cy0:cy1, cx0:cx1] = np.clip(dst_roi * (1.0 - m3) + resized[sy0:sy1, sx0:sx1].astype(np.float32) * m3, 0, 255).astype(np.uint8)

    if border_col is not None and radius > 4 and card_alpha > 0.05:
        b_np = _get_border_rgba(w, h, radius, border_col, border_alpha * card_alpha)[sy0:sy1, sx0:sx1]
        canvas_bgr[cy0:cy1, cx0:cx1] = alpha_blend_rgba(canvas_bgr[cy0:cy1, cx0:cx1], b_np)
    return canvas_bgr


def ken_burns_frame(img_bgr, out_w, out_h, zoom, cx_frac=0.5, cy_frac=0.5):
    ih, iw = img_bgr.shape[:2]
    base_scale = max(out_w / iw, out_h / ih) * zoom
    tx = min(0.0, max(out_w - iw * base_scale, out_w * 0.5 - cx_frac * iw * base_scale))
    ty = min(0.0, max(out_h - ih * base_scale, out_h * 0.5 - cy_frac * ih * base_scale))
    M = np.array([[base_scale, 0.0, tx], [0.0, base_scale, ty]], dtype=np.float32)
    return cv2.warpAffine(img_bgr, M, (out_w, out_h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)


# ============================================================
# SOURCE READERS & VERTICAL IP STATE COMPOSITOR
# ============================================================
class BrollClip:
    def __init__(self, path, t_start, t_end, out_w=W, out_h=H, extra_crop=1.0,
                 preset="sage-emerald", sat=0.62, tint=0.28):
        cap = cv2.VideoCapture(path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        f0 = max(0, int(math.floor(t_start * fps)))
        f1 = int(math.ceil(t_end * fps)) + 4
        cap.set(cv2.CAP_PROP_POS_FRAMES, f0)
        frames = []
        target_ar = out_w / float(out_h)
        for _ in range(f1 - f0):
            ok, fr = cap.read()
            if not ok:
                break
            ih, iw = fr.shape[:2]
            if (iw / float(ih)) > target_ar:
                nw, nh = int(round(ih * target_ar / extra_crop)), int(round(ih / extra_crop))
            else:
                nw, nh = int(round(iw / extra_crop)), int(round(iw / target_ar / extra_crop))
            x0, y0 = max(0, (iw - nw) // 2), max(0, (ih - nh) // 2)
            crop = fr[y0:y0 + nh, x0:x0 + nw]
            resized = cv2.resize(crop, (out_w, out_h), interpolation=cv2.INTER_AREA if nw > out_w else cv2.INTER_LINEAR)
            frames.append(grade_broll(resized, preset=preset, sat_scale=sat, tint_strength=tint))
        cap.release()
        self.frames = frames
        self.fps = fps

    def get(self, local_t):
        if not self.frames:
            return make_bg_canvas()
        idx = max(0, min(len(self.frames) - 1, int(round(local_t * self.fps))))
        return self.frames[idx]


class MezzanineIP:
    def __init__(self, path, eye_y_frac=0.415, preset="sage-emerald"):
        self.cap = cv2.VideoCapture(path)
        self.total = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.eye_y_frac = eye_y_frac
        self.preset = preset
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

    def crop_ip(self, src_t, zoom=1.18, y_eye_target=0.35, out_w=W, out_h=H):
        raw = self.get_frame(src_t)
        ih, iw = raw.shape[:2]
        target_ar = out_w / float(out_h)
        if (iw / ih) >= target_ar:
            base_h, base_w = ih, ih * target_ar
        else:
            base_w, base_h = iw, iw / target_ar
        cw, ch = base_w / zoom, base_h / zoom
        y0 = max(0.0, min(ih - ch, self.eye_y_frac * ih - y_eye_target * ch))
        x0 = max(0.0, min(iw - cw, (iw - cw) * 0.5))
        sx, sy = out_w / cw, out_h / ch
        M = np.array([[sx, 0.0, -x0 * sx], [0.0, sy, -y0 * sy]], dtype=np.float32)
        cropped = cv2.warpAffine(raw, M, (out_w, out_h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return grade_ip(cropped, preset=self.preset)

    def close(self):
        self.cap.release()


def render_vertical_ip_scene(mezz, src_t, p_down, bg_canvas, scrim_std, preset="sage-emerald",
                             upper_bgr=None, upper_rgba=None, zoom_a=1.18, zoom_b=1.28, ip_alpha=1.0):
    pal = PALETTES[preset]
    e = ease_in_out_cubic(p_down)
    if e <= 0.001:
        frame = mezz.crop_ip(src_t, zoom=zoom_a, y_eye_target=0.35, out_w=W, out_h=H)
        return apply_scrim(frame, scrim_std)

    canvas = bg_canvas.copy()
    ux, uy, uw, uh, ur = UPPER_BOX
    dy_u = int(round(-36.0 * (1.0 - e)))
    if upper_bgr is not None:
        paste_rounded_card(canvas, upper_bgr, ux, uy + dy_u, uw, uh, radius=ur,
                           border_col=pal["mid"], border_alpha=0.55, shadow=True, card_alpha=e)
    if upper_rgba is not None:
        canvas = alpha_blend_rgba(canvas, upper_rgba, alpha_mult=e, dy=dy_u)

    if ip_alpha > 0.002:
        ix = lerp(0.0, LOWER_IP[0], e)
        iy = lerp(0.0, LOWER_IP[1], e)
        iw = lerp(float(W), float(LOWER_IP[2]), e)
        ih = lerp(float(H), float(LOWER_IP[3]), e)
        ir = lerp(0.0, float(LOWER_IP[4]), e)
        ip_img = mezz.crop_ip(src_t, zoom=lerp(zoom_a, zoom_b, e), y_eye_target=lerp(0.35, 0.37, e),
                              out_w=max(64, int(round(iw))), out_h=max(64, int(round(ih))))
        paste_rounded_card(canvas, ip_img, ix, iy, iw, ih, radius=ir,
                           border_col=pal["accent"] if e > 0.15 else None,
                           border_alpha=0.38 * e, shadow=(e > 0.12), card_alpha=ip_alpha)
        if e < 0.08:
            canvas = apply_scrim(canvas, scrim_std)
    return canvas


# ============================================================
# COMMON EDITORIAL OVERLAY BUILDERS & MEZZANINE/MUX HELPERS
# ============================================================
def make_subtitle_overlay(text, emphasis=False, y_pos=1595, preset="sage-emerald"):
    pal = PALETTES[preset]
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    font = get_font(FONT_SUB, 56 if emphasis else 50)
    col = (*pal["focal"], 255) if emphasis else (*pal["ivory"], 255)
    draw_crisp_text(img, (W // 2, y_pos), text, font, fill=col,
                    shadow_alpha=240, shadow_blur=11, shadow_off=(0, 4), anchor_center=True, double_shadow=True)
    return TightOverlay(img)


def make_frosted_panel_img(fill_alpha=225, preset="sage-emerald"):
    pal = PALETTES[preset]
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ux, uy, uw, uh, ur = UPPER_BOX
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([ux, uy, ux + uw, uy + uh], radius=ur, fill=(*pal["card_dark"], fill_alpha))
    d.rounded_rectangle([ux + 1, uy + 1, ux + uw - 2, uy + uh - 2], radius=ur, outline=(*pal["mid"], 145), width=2)
    d.line([(ux + 48, uy + 2), (ux + uw - 48, uy + 2)], fill=(*pal["accent"], 90), width=2)
    return im


def conform_mezzanine(src_video, out_mezz):
    """Conform raw VFR/4K footage to 1440x2560 CFR 60fps mezzanine via GPU NVENC."""
    cmd = [
        FFMPEG, "-y", "-v", "error", "-i", src_video,
        "-vf", "fps=60,scale=1440:2560:flags=lanczos",
        "-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", "16",
        "-b:v", "22M", "-maxrate", "30M", "-pix_fmt", "yuv420p", "-fps_mode", "cfr", "-an", out_mezz,
    ]
    subprocess.run(cmd, check=True)


def mux_master(video_only_mp4, master_wav, final_out):
    """Mux 60fps H.264 stream with 48kHz master WAV into faststart MP4."""
    cmd = [
        FFMPEG, "-y", "-i", video_only_mp4, "-i", master_wav,
        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
        "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", "-shortest", final_out,
    ]
    subprocess.run(cmd, check=True)
