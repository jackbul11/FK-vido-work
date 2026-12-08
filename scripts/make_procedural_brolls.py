import os
import math
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

SCRATCH = r"C:\Users\chenc\.gemini\antigravity-cli\brain\34ab1cc1-fc0d-46b2-a260-c43d99cc1fe5\scratch"
ASSETS = os.path.join(SCRATCH, "assets")
os.makedirs(ASSETS, exist_ok=True)
FFMPEG = r"D:\tool\autocut\ffmpeg.exe"

W, H = 1080, 1920


def make_torn_pip_mask_and_border():
    """
    Create exact torn-paper PiP mask and white torn border matching reference video (h_00_00_17_5.jpg).
    PiP rectangle: left side, x=72..556 (w=484), y=495..1385 (h=890).
    """
    x0, y0, x1, y1 = 72, 495, 556, 1385
    rng = np.random.default_rng(2026)

    def jagged_edge(n_pts, amp=9.0, smooth=3):
        raw = rng.uniform(-amp, amp, n_pts)
        # Add low-frequency wave + high-frequency paper fibers
        t = np.linspace(0, 1, n_pts)
        low = 4.5 * np.sin(2 * np.pi * 3 * t + rng.uniform(0, 6)) + 3.0 * np.cos(2 * np.pi * 7 * t)
        kernel = np.ones(smooth) / smooth
        fine = np.convolve(raw, kernel, mode="same")
        return low + fine

    pts = []
    # Top edge (left to right)
    xs = np.linspace(x0, x1, 90)
    dy = jagged_edge(len(xs), amp=8.5, smooth=2)
    for x, d in zip(xs, dy):
        pts.append((float(x), float(y0 + d)))
    # Right edge (top to bottom)
    ys = np.linspace(y0, y1, 160)
    dx = jagged_edge(len(ys), amp=8.5, smooth=2)
    for y, d in zip(ys, dx):
        pts.append((float(x1 + d), float(y)))
    # Bottom edge (right to left)
    xs_b = np.linspace(x1, x0, 90)
    dy_b = jagged_edge(len(xs_b), amp=8.5, smooth=2)
    for x, d in zip(xs_b, dy_b):
        pts.append((float(x), float(y1 + d)))
    # Left edge (bottom to top)
    ys_l = np.linspace(y1, y0, 160)
    dx_l = jagged_edge(len(ys_l), amp=8.5, smooth=2)
    for y, d in zip(ys_l, dx_l):
        pts.append((float(x0 + d), float(y)))

    # Inner mask (speaker video visible inside): 100% solid 255 inside, crisp anti-aliased edge
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    mask.save(os.path.join(ASSETS, "pip_mask.png"))

    # Outer white torn paper border ring ONLY (ZERO dark pixels inside the speaker area!)
    outer = mask.filter(ImageFilter.MaxFilter(15))
    inner = mask.filter(ImageFilter.MinFilter(3))
    outer_arr = np.array(outer, dtype=np.float32)
    inner_arr = np.array(inner, dtype=np.float32)
    mask_arr = np.array(mask, dtype=np.float32)

    # Ring exists strictly around the perimeter, NEVER over the interior of the speaker!
    ring = np.clip(outer_arr - inner_arr, 0, 255)
    # Drop shadow exists strictly OUTSIDE the outer border (zero overlap with speaker!)
    shadow_raw = np.array(outer.filter(ImageFilter.GaussianBlur(radius=18)), dtype=np.float32) * 0.55
    shadow_out = shadow_raw * (1.0 - np.clip(outer_arr / 255.0, 0.0, 1.0))

    border_rgba = np.zeros((H, W, 4), dtype=np.uint8)
    # Paint outside shadow first (strictly outside the white border)
    border_rgba[:, :, 3] = np.clip(shadow_out, 0, 255).astype(np.uint8)
    # Paint crisp pure white torn-paper ring on top
    ring_n = ring / 255.0
    for c, val in enumerate([250, 250, 248]):
        border_rgba[:, :, c] = np.clip(border_rgba[:, :, c] * (1.0 - ring_n) + val * ring_n, 0, 255).astype(np.uint8)
    border_rgba[:, :, 3] = np.clip(np.maximum(border_rgba[:, :, 3], ring), 0, 255).astype(np.uint8)
    # Guarantee 100% transparent interior so speaker keeps exact original colors!
    interior = (inner_arr > 250)
    border_rgba[interior, 3] = 0

    Image.fromarray(border_rgba, "RGBA").save(os.path.join(ASSETS, "pip_border.png"))
    print("Created clean pip_mask.png and zero-tint pip_border.png")


def make_data_matrix_video(dur=15.0, fps=30):
    """
    Generate live animated emerald-green 3D perspective financial data matrix video (matching ref 00:14-00:18).
    """
    out_mp4 = os.path.join(ASSETS, "bg_data_matrix.mp4")
    # Build a large tiled green digital numbers + tech HUD sheet, then apply perspective tilt & smooth scroll!
    TW, TH = 1600, 2600
    sheet = Image.new("RGB", (TW, TH), (3, 10, 7))
    draw = ImageDraw.Draw(sheet)
    try:
        font_sm = ImageFont.truetype(r"C:\Windows\Fonts\consolab.ttf", 24)
        font_lg = ImageFont.truetype(r"C:\Windows\Fonts\consolab.ttf", 64)
    except Exception:
        font_sm = font_lg = ImageFont.load_default()

    rng = np.random.default_rng(77)
    # Subtle grid lines
    for x in range(0, TW, 80):
        draw.line([(x, 0), (x, TH)], fill=(8, 36, 22), width=1)
    for y in range(0, TH, 48):
        draw.line([(0, y), (TW, y)], fill=(8, 36, 22), width=1)

    # Dense financial numeric rows + glowing highlighted data cells
    for y in range(16, TH - 20, 38):
        if rng.random() < 0.14:
            # Highlight bar
            bx = int(rng.integers(40, TW - 400))
            bw = int(rng.integers(140, 420))
            draw.rectangle([bx, y - 4, bx + bw, y + 28], fill=(14, 72, 42))
        row_str = "  ".join(f"{rng.integers(10000, 99999)}" for _ in range(16))
        g_val = int(rng.integers(110, 235))
        r_val = int(g_val * 0.42)
        b_val = int(g_val * 0.55)
        draw.text((20, y), row_str, fill=(r_val, g_val, b_val), font=font_sm)

    # Big HUD code accents like "911-09" / "884-21"
    for y in range(180, TH - 200, 460):
        bx = int(rng.integers(250, TW - 500))
        code = f"{rng.integers(100,999)}-{rng.integers(10,99)}"
        draw.text((bx, y), code, fill=(130, 255, 180), font=font_lg)

    # Add bloom layer
    bloom = sheet.filter(ImageFilter.GaussianBlur(radius=7))
    s_arr = np.array(sheet, dtype=np.float32)
    b_arr = np.array(bloom, dtype=np.float32)
    glow_sheet = np.clip(s_arr + b_arr * 0.85, 0, 255).astype(np.uint8)
    glow_img = Image.fromarray(glow_sheet)

    # Precompute perspective warp map (tilted 3D plane like ref h_00_00_17_5.jpg)
    # Map output (u, v) in [0..W, 0..H] to tilted source coordinates
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx / W - 0.5) * 2.0  # -1..1
    ny = (yy / H - 0.5) * 2.0  # -1..1
    # 3D tilt depth
    z = 1.35 - 0.32 * nx + 0.22 * ny
    src_x = ((nx / z) * 0.52 + 0.5) * (TW - 1)
    src_y_base = ((ny / z) * 0.42 + 0.5) * (TH - 1)
    ix = np.clip(src_x.astype(np.int32), 0, TW - 1)

    # Radial dark vignette (brighter emerald glow across center-right, deep black top & bottom)
    vig = np.exp(-((nx - 0.15) ** 2 / 1.4 + (ny) ** 2 / 0.72))
    vig = np.clip(vig * 1.15, 0.08, 1.0)[:, :, None]

    cmd = [
        FFMPEG, "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(fps),
        "-i", "-", "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20",
        "-pix_fmt", "yuv420p", "-r", "60", out_mp4
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    n_frames = int(dur * fps)
    for f in range(n_frames):
        t = f / fps
        shift_y = int((t * 42.0)) % TH
        iy = (src_y_base.astype(np.int32) + shift_y) % TH
        frame = glow_sheet[iy, ix].astype(np.float32)
        # Subtle breathing emerald pulse
        pulse = 0.90 + 0.14 * math.sin(2 * math.pi * t * 0.45)
        frame = np.clip(frame * vig * pulse, 0, 255).astype(np.uint8)
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    proc.wait()
    print("Created", out_mp4)


def make_warm_bokeh_video(dur=30.0, fps=30):
    """
    Generate dreamy luxury urban night warm golden/crimson bokeh drifting video (matching ref 01:04-01:17).
    """
    out_mp4 = os.path.join(ASSETS, "bg_warm_bokeh.mp4")
    # Render at half-res (540x960) and let FFmpeg smoothly upscale (bokeh is soft by design -> ultra fast & buttery!)
    bw, bh = 540, 960
    yy, xx = np.mgrid[0:bh, 0:bw].astype(np.float32)

    # Rich dark night sky top -> warm amber street reflection bottom
    grad_y = yy / bh
    base = np.zeros((bh, bw, 3), dtype=np.float32)
    base[:, :, 0] = 6 + 68 * (grad_y ** 2.2)
    base[:, :, 1] = 8 + 42 * (grad_y ** 2.4)
    base[:, :, 2] = 16 + 14 * (grad_y ** 2.0)

    rng = np.random.default_rng(303)
    orbs = []
    palette = [
        (255, 225, 145),  # warm gold
        (255, 245, 210),  # ivory streetlamp
        (255, 165, 65),   # deep amber
        (240, 62, 52),    # crimson taillight
        (255, 200, 110),  # soft honey
    ]
    for i in range(42):
        cx = rng.uniform(0.05 * bw, 0.95 * bw)
        cy = rng.uniform(0.22 * bh, 0.92 * bh)
        rad = rng.uniform(16, 62)
        col = palette[i % len(palette)]
        alpha = rng.uniform(0.18, 0.62)
        vx = rng.uniform(-7.0, 7.0)
        vy = rng.uniform(-4.5, 4.5)
        phase = rng.uniform(0, 6.28)
        freq = rng.uniform(0.25, 0.75)
        orbs.append((cx, cy, rad, np.array(col, dtype=np.float32), alpha, vx, vy, phase, freq))

    cmd = [
        FFMPEG, "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{bw}x{bh}", "-pix_fmt", "rgb24", "-r", str(fps),
        "-i", "-", "-vf", f"scale={W}:{H}:flags=bicubic",
        "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "20",
        "-pix_fmt", "yuv420p", "-r", "60", out_mp4
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    n_frames = int(dur * fps)
    for f in range(n_frames):
        t = f / fps
        frame = base.copy()
        for cx, cy, rad, col, alpha, vx, vy, phase, freq in orbs:
            x = (cx + vx * t) % (bw + 2 * rad) - rad
            y = cy + math.sin(t * freq + phase) * 14.0 + vy * math.sin(t * 0.15)
            twinkle = alpha * (0.78 + 0.22 * math.sin(t * freq * 2.0 + phase))
            # Bounding box optimization
            x0 = max(0, int(x - rad * 1.4))
            x1 = min(bw, int(x + rad * 1.4) + 1)
            y0 = max(0, int(y - rad * 1.4))
            y1 = min(bh, int(y + rad * 1.4) + 1)
            if x1 <= x0 or y1 <= y0:
                continue
            dx = xx[y0:y1, x0:x1] - x
            dy = yy[y0:y1, x0:x1] - y
            d2 = (dx * dx + dy * dy) / (rad * rad)
            # Soft cinema bokeh disc profile (flat glowing core + soft feather rim)
            disc = np.clip(1.0 - np.maximum(0.0, d2 - 0.55) / 0.85, 0.0, 1.0) ** 1.6
            frame[y0:y1, x0:x1] += disc[:, :, None] * col[None, None, :] * twinkle
        out = np.clip(frame, 0, 255).astype(np.uint8)
        proc.stdin.write(out.tobytes())
    proc.stdin.close()
    proc.wait()
    print("Created", out_mp4)


def make_dark_grid_bg():
    """
    Create dark perspective neon grid background for Shot 03 (matching ref 00:08 '搞我?').
    """
    img = Image.new("RGB", (W, H), (4, 4, 6))
    draw = ImageDraw.Draw(img)
    # Top and bottom vanishing perspective grids (grey-white subtle lines)
    cx = W // 2
    # Top grid (y = 0..420)
    for y in [0, 35, 78, 128, 186, 254, 330, 415]:
        alpha_v = max(18, int(92 * (1.0 - y / 460.0)))
        draw.line([(0, y), (W, y)], fill=(alpha_v, alpha_v, alpha_v + 8), width=2)
    for k in range(-9, 10):
        x_top = cx + k * 145
        x_bot = cx + k * 82
        draw.line([(x_top, 0), (x_bot, 430)], fill=(58, 58, 66), width=2)
    # Bottom grid (y = 1480..1920)
    for y in [1495, 1575, 1650, 1720, 1785, 1845, 1900]:
        alpha_v = max(18, int(92 * ((y - 1460) / 460.0)))
        draw.line([(0, y), (W, y)], fill=(alpha_v, alpha_v, alpha_v + 8), width=2)
    for k in range(-9, 10):
        x_top = cx + k * 82
        x_bot = cx + k * 150
        draw.line([(x_top, 1480), (x_bot, H)], fill=(58, 58, 66), width=2)

    # Soft vignette fade toward middle black band
    arr = np.array(img, dtype=np.float32)
    yy = np.linspace(0, 1, H)[:, None, None]
    fade = np.where(yy < 0.25, np.clip((0.25 - yy) / 0.14, 0, 1),
           np.where(yy > 0.76, np.clip((yy - 0.76) / 0.14, 0, 1), 0.0))
    arr *= fade
    Image.fromarray(arr.astype(np.uint8)).save(os.path.join(ASSETS, "bg_dark_grid.png"))
    print("Created bg_dark_grid.png")


if __name__ == "__main__":
    make_torn_pip_mask_and_border()
    make_dark_grid_bg()
    make_data_matrix_video(dur=15.5, fps=30)
    make_warm_bokeh_video(dur=30.0, fps=30)
