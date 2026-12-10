"""
Reusable 30-frame visual & technical QA storyboard generator for luxury-ip-edit.

Usage:
    python .agents/skills/luxury-ip-edit/scripts/qa_storyboard.py "<final_mp4>" "<out_dir>" [--timeline "<timeline.json>"]

Outputs inside <out_dir>:
    - qa_final_sheet_1.jpg  (15 frames, 5x3 @ 270x480 each)
    - qa_final_sheet_2.jpg  (15 frames, 5x3 @ 270x480 each)
"""
import os
import sys
import json
import subprocess
from PIL import Image, ImageDraw, ImageFont

FFMPEG = r"D:\tool\autocut\ffmpeg.exe"
FFPROBE = r"D:\tool\autocut\ffprobe.exe"
if not os.path.exists(FFMPEG):
    FFMPEG = "ffmpeg"
if not os.path.exists(FFPROBE):
    FFPROBE = "ffprobe"


def main():
    if len(sys.argv) < 3:
        print("Usage: python qa_storyboard.py <final_mp4> <out_dir> [--timeline <timeline.json>]")
        sys.exit(1)

    final_mp4 = sys.argv[1]
    out_dir = sys.argv[2]
    tl_path = None
    if "--timeline" in sys.argv:
        i = sys.argv.index("--timeline")
        if i + 1 < len(sys.argv):
            tl_path = sys.argv[i + 1]

    os.makedirs(out_dir, exist_ok=True)
    probe_raw = subprocess.check_output([
        FFPROBE, "-v", "error",
        "-show_entries", "format=duration,size,bit_rate",
        "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,sample_rate,channels",
        "-of", "json", final_mp4,
    ])
    probe = json.loads(probe_raw)
    dur = float(probe["format"]["duration"])
    print("=== FINAL MP4 PROBE ===")
    print(json.dumps(probe, indent=2))

    # Build 30 labeled inspection timestamps (timeline-aware if provided, otherwise evenly spaced)
    qa_points = []
    if tl_path and os.path.exists(tl_path):
        with open(tl_path, encoding="utf-8") as f:
            tl = json.load(f)
        shots = tl.get("shots", [])
        # Sample 1-2 representative points per shot until we have ~30 frames
        for s in shots:
            t0, t1 = float(s["t0"]), float(s["t1"])
            d = t1 - t0
            sid = s["id"]
            st = s.get("meta", {}).get("state", "")
            if d >= 4.0:
                qa_points.append((round(t0 + d * 0.28, 2), f"{sid} {st}"))
                qa_points.append((round(t0 + d * 0.78, 2), f"{sid} end"))
            else:
                qa_points.append((round(t0 + d * 0.50, 2), f"{sid} {st}"))
        # Pad or trim cleanly to 30 frames
        if len(qa_points) > 30:
            idxs = [int(round(i * (len(qa_points) - 1) / 29.0)) for i in range(30)]
            qa_points = [qa_points[k] for k in idxs]
    if len(qa_points) < 30:
        qa_points = [(round(0.4 + (dur - 0.8) * i / 29.0, 2), f"F{i + 1:02d}") for i in range(30)]

    font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 20)
    cw, ch = 270, 480
    tmp_dir = os.path.join(out_dir, "_qa_tmp")
    os.makedirs(tmp_dir, exist_ok=True)

    for sheet_i, chunk in enumerate([qa_points[:15], qa_points[15:30]], 1):
        cols, rows = 5, 3
        canvas = Image.new("RGB", (cols * cw, rows * ch), (13, 27, 23))
        draw = ImageDraw.Draw(canvas)
        for idx, (ts, tag) in enumerate(chunk):
            r, c = divmod(idx, cols)
            tmp = os.path.join(tmp_dir, f"q_{sheet_i}_{idx}.jpg")
            subprocess.run([
                FFMPEG, "-y", "-v", "error", "-ss", f"{min(dur - 0.05, max(0.0, ts)):.2f}",
                "-i", final_mp4, "-frames:v", "1", "-vf", f"scale={cw}:{ch}", tmp,
            ], check=False)
            if os.path.exists(tmp):
                canvas.paste(Image.open(tmp), (c * cw, r * ch))
            draw.rectangle([c * cw, r * ch, c * cw + 220, r * ch + 30], fill=(10, 20, 16))
            draw.text((c * cw + 6, r * ch + 3), f"{ts:05.2f}s {tag}", fill=(226, 230, 213), font=font)
        out_p = os.path.join(out_dir, f"qa_final_sheet_{sheet_i}.jpg")
        canvas.save(out_p, quality=92)
        print("Saved QA sheet:", out_p)


if __name__ == "__main__":
    main()
