"""
Reusable footage analyzer for the luxury-ip-edit skill.

Usage:
    python .agents/skills/luxury-ip-edit/scripts/analyze_footage.py "<source_video>" "<out_dir>"

Outputs inside <out_dir>:
    - meta.json              (ffprobe stream/format metadata)
    - audio_16k.wav          (16kHz mono PCM for RMS/VAD analysis)
    - clauses.json           (10ms-resolution fine clause intervals)
    - chunks/chunk_*.mp3     (compact MP3 listening slices for verbatim transcription via read_file)
    - gaze_sheet.jpg         (labeled frame sheet for direct-eye-contact vs side-glance mapping)
    - sample_hi.jpg          (single 720px portrait frame for wardrobe & color-palette selection)
"""
import os
import sys
import json
import math
import wave
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FFMPEG = r"D:\tool\autocut\ffmpeg.exe"
FFPROBE = r"D:\tool\autocut\ffprobe.exe"
if not os.path.exists(FFMPEG):
    FFMPEG = "ffmpeg"
if not os.path.exists(FFPROBE):
    FFPROBE = "ffprobe"


def probe_video(path):
    raw = subprocess.check_output([
        FFPROBE, "-v", "error",
        "-show_entries", "format=duration,size,bit_rate",
        "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,sample_rate,channels,pix_fmt:stream_side_data=rotation:stream_tags=rotate",
        "-of", "json", path,
    ])
    return json.loads(raw)


def detect_clauses(wav_path, gap_sec=0.18, min_dur=0.12, thresh=0.014):
    with wave.open(wav_path, "rb") as wf:
        sr = wf.getframerate()
        data = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    dur = len(data) / float(sr)
    hop = int(0.01 * sr)
    win = int(0.025 * sr)
    n_f = max(1, (len(data) - win) // hop)
    rms = np.array([np.sqrt(np.mean(data[i * hop:i * hop + win] ** 2)) for i in range(n_f)])
    noise_floor = float(np.percentile(rms, 15))
    eff_thresh = max(thresh, noise_floor * 3.5)

    voiced = rms > eff_thresh
    gap_f = int(round(gap_sec * 100))
    min_f = int(round(min_dur * 100))
    segs = []
    in_seg = False
    s0 = 0
    sil = 0
    for i, v in enumerate(voiced):
        if v:
            if not in_seg:
                in_seg = True
                s0 = i
            sil = 0
        else:
            if in_seg:
                sil += 1
                if sil >= gap_f:
                    e = i - sil + 1
                    if (e - s0) >= min_f:
                        segs.append((round(s0 * 0.01, 2), round(e * 0.01, 2)))
                    in_seg = False
                    sil = 0
    if in_seg and (n_f - s0) >= min_f:
        segs.append((round(s0 * 0.01, 2), round(n_f * 0.01, 2)))
    return dur, noise_floor, eff_thresh, segs


def main():
    if len(sys.argv) < 3:
        print("Usage: python analyze_footage.py <source_video> <out_dir>")
        sys.exit(1)

    src_video = sys.argv[1]
    out_dir = sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    chunk_dir = os.path.join(out_dir, "chunks")
    os.makedirs(chunk_dir, exist_ok=True)

    # 1. Probe metadata
    meta = probe_video(src_video)
    dur = float(meta["format"]["duration"])
    with open(os.path.join(out_dir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(f"=== Probed: {os.path.basename(src_video)} | duration={dur:.2f}s ===")

    # 2. Extract 16kHz mono WAV
    wav_path = os.path.join(out_dir, "audio_16k.wav")
    subprocess.run([FFMPEG, "-y", "-v", "error", "-i", src_video, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav_path], check=True)

    # 3. Detect fine clauses (10ms RMS)
    a_dur, nf, th, clauses = detect_clauses(wav_path)
    out_clauses = []
    print(f"=== Fine clauses ({len(clauses)}, noise_floor={nf:.5f}, thresh={th:.4f}) ===")
    for idx, (s, e) in enumerate(clauses, 1):
        gap = round(s - clauses[idx - 2][1], 2) if idx > 1 else s
        rec = {"id": f"C{idx:02d}", "start": s, "end": e, "dur": round(e - s, 2), "gap_before": gap}
        out_clauses.append(rec)
        print(f"  C{idx:02d}: {s:6.2f}s -> {e:6.2f}s (dur={e-s:5.2f}s, gap={gap:4.2f}s)")
    with open(os.path.join(out_dir, "clauses.json"), "w", encoding="utf-8") as f:
        json.dump({"duration": round(a_dur, 3), "clauses": out_clauses}, f, ensure_ascii=False, indent=2)

    # 4. Export compact MP3 listening chunks
    chunk_len = 60 if dur <= 180 else 90
    c = 0
    while c * chunk_len < dur:
        t0 = c * chunk_len
        t1 = min(dur, (c + 1) * chunk_len)
        mp3_out = os.path.join(chunk_dir, f"chunk_{c:02d}_{int(t0)}s_{int(t1)}s.mp3")
        subprocess.run([FFMPEG, "-y", "-v", "error", "-ss", str(t0), "-t", str(t1 - t0), "-i", wav_path, "-b:a", "64k", mp3_out], check=True)
        print(f"  Chunk: {mp3_out}")
        c += 1

    # 5. Fast-extract gaze contact sheet (2s step for <=120s, otherwise ~48 evenly spaced frames)
    step = 2 if dur <= 120 else max(3, int(math.ceil(dur / 48.0)))
    times = list(range(1, max(2, int(dur)), step))[:48]
    tmp_dir = os.path.join(out_dir, "_gaze_tmp")
    os.makedirs(tmp_dir, exist_ok=True)
    imgs = []
    for t in times:
        p = os.path.join(tmp_dir, f"f_{t:04d}.jpg")
        subprocess.run([FFMPEG, "-y", "-v", "error", "-ss", str(t), "-i", src_video, "-frames:v", "1", "-vf", "scale=180:-1", p], check=False)
        if os.path.exists(p):
            imgs.append((t, Image.open(p)))

    if imgs:
        cols, cw, ch = 8, 180, 320
        rows = (len(imgs) + cols - 1) // cols
        canvas = Image.new("RGB", (cols * cw, rows * ch), (18, 18, 18))
        draw = ImageDraw.Draw(canvas)
        font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 18)
        for idx, (t, im) in enumerate(imgs):
            r, col = divmod(idx, cols)
            im.thumbnail((cw, ch))
            canvas.paste(im, (col * cw, r * ch))
            draw.rectangle([col * cw, r * ch, col * cw + 82, r * ch + 24], fill=(0, 0, 0))
            lbl = f"{t // 60:02d}:{t % 60:02d}" if dur >= 120 else f"{t:02d}s"
            draw.text((col * cw + 5, r * ch + 1), lbl, fill=(255, 225, 130), font=font)
        sheet_p = os.path.join(out_dir, "gaze_sheet.jpg")
        canvas.save(sheet_p, quality=86)
        print(f"  Gaze sheet: {sheet_p} ({len(imgs)} frames, step={step}s)")

    # 6. Single high-res portrait frame for palette & wardrobe inspection
    hi_p = os.path.join(out_dir, "sample_hi.jpg")
    subprocess.run([FFMPEG, "-y", "-v", "error", "-ss", f"{min(15.0, dur / 3.0):.2f}", "-i", src_video, "-frames:v", "1", "-vf", "scale=720:-1", hi_p], check=False)
    print(f"  Hi-res frame: {hi_p}")
    print("ANALYSIS COMPLETE")


if __name__ == "__main__":
    main()
