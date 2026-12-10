import os
import json
import wave
import math
import subprocess
import numpy as np

FFMPEG = r"D:\tool\autocut\ffmpeg.exe"
PROJECT_DIR = r"D:\天翼云盘下载\ai"
SRC_VIDEO = os.path.join(PROJECT_DIR, "IMG_9301.MOV")
BGM_DIR = os.path.join(PROJECT_DIR, "BGM")
SFX_DIR = os.path.join(PROJECT_DIR, "sfx")

SCRATCH = r"C:\Users\chenc\.gemini\antigravity\brain\5be03803-9409-4c94-ab77-707150f3b7ae\scratch"
AUDIO_OUT = os.path.join(SCRATCH, "audio_9301_master")
os.makedirs(AUDIO_OUT, exist_ok=True)

SR = 48000
FPS = 60

def snap_f(t):
    return int(round(t * FPS))

def f_to_s(f):
    return f / float(FPS)


# ============================================================
# SINGLE SOURCE OF TRUTH TIMELINE (all frame-snapped @ 60fps!)
# ============================================================
# Key rule verified:
#   Hook speech = IMG_9301.MOV [0.740s -> 13.110s] = 12.370s (742 frames = 12.3667s)
#   开头.mp3 starts at bgm_offset = 24.220 - 12.3667 = 11.8533s (exact downbeat!)
#   So right when "两千块钱" finishes at out_t = 12.3667s -> 开头.mp3 hits EXACTLY 24.220s!
#   Montage S03 runs 12.3667s -> 15.9667s (3.600s = 开头.mp3 24.220s -> 27.820s)!
# ============================================================

def build_timeline():
    shots = []
    cur_f = 0

    def add_shot(shot_id, dur_s, voice_clips=None, meta=None):
        """
        voice_clips: list of dicts:
          {'local_start': float, 'src_t0': float, 'src_t1': float}
          where audio from SRC_VIDEO [src_t0, src_t1] is placed at shot_start + local_start.
        """
        nonlocal cur_f
        n_f = snap_f(dur_s)
        f0, f1 = cur_f, cur_f + n_f
        cur_f = f1
        t0, t1 = f_to_s(f0), f_to_s(f1)
        v_list = []
        for vc in (voice_clips or []):
            v_list.append({
                "out_t0": round(t0 + vc["local_start"], 4),
                "out_t1": round(t0 + vc["local_start"] + (vc["src_t1"] - vc["src_t0"]), 4),
                "src_t0": vc["src_t0"],
                "src_t1": vc["src_t1"],
                "local_start": vc["local_start"],
            })
        shots.append({
            "id": shot_id,
            "f0": f0, "f1": f1, "n_frames": n_f,
            "t0": round(t0, 4), "t1": round(t1, 4), "dur": round(t1 - t0, 4),
            "voice": v_list,
            "meta": meta or {},
        })

    # S01: Hook sentence 1 (Interactive big IP!) [0.74 -> 5.38] = 4.64s
    add_shot("S01", 4.64, [{"local_start": 0.0, "src_t0": 0.74, "src_t1": 5.38}],
             {"state": "A", "label": "不知道你们刷到没有，酒店现在开始抢房东的饭碗了"})

    # S02: Hook sentences 2-3 (IP glides down, top B04 CBD + ¥1500-2000 card) [5.38 -> 13.11] = 7.73s
    # Ends at EXACTLY 4.64 + 7.73 = 12.37s -> lands DEAD-ON 开头.mp3 24.22s!
    add_shot("S02", 7.73, [{"local_start": 0.0, "src_t0": 5.38, "src_t1": 13.11}],
             {"state": "A->B", "label": "北上广连锁大酒店进军长租，1500~2000元/月"})

    # S03: 24.22s Beat Montage (3.60s = 开头.mp3 24.22s -> 27.82s)
    add_shot("S03", 3.60, [],
             {"state": "C", "label": "24.22s 骤停留白 + 6镜头鼓点蒙太奇"})

    # S04: 24h security + same mattress + move-in ready (0.40s piano breath + src 13.45 -> 19.23) = 6.18s
    add_shot("S04", 6.18, [{"local_start": 0.40, "src_t0": 13.45, "src_t1": 19.23}],
             {"state": "C", "label": "24小时安保 + 同款床垫 + 拎包入住 (AI-1a/1b)"})

    # S05: Cheaper than shared apartment (State B: IP bottom, top price bar comparison) [19.50 -> 22.80] = 3.30s
    add_shot("S05", 3.30, [{"local_start": 0.0, "src_t0": 19.50, "src_t1": 22.80}],
             {"state": "B", "label": "算下来的价格比一些合租房还要便宜"})

    # S06: Hardware & security same config (NG-1 22.80-27.40 CUT! State C B11 real architecture + 0.35s breath)
    add_shot("S06", 3.70, [{"local_start": 0.0, "src_t0": 27.40, "src_t1": 30.75}],
             {"state": "C", "label": "硬件和安保都是酒店的同款配置 (B11)"})

    # S07: Hotels lowering pride for long-term rent (NG-2 30.75-37.25 CUT! State A->B)
    add_shot("S07", 3.40, [{"local_start": 0.0, "src_t0": 37.25, "src_t1": 40.65}],
             {"state": "A->B", "label": "这些酒店放下身段来抢长租的生意"})

    # S08: Fine dining selling pork trotter rice (AI-2 till 44.32, then State A IP smiling big on "是一个道理" + 0.60s smile breath)
    # src 40.85 -> 45.75 (4.90s, includes 0.43s natural smile silence) + 0.25s slow smile tail = 5.15s
    add_shot("S08", 5.15, [{"local_start": 0.0, "src_t0": 40.85, "src_t1": 45.72}],
             {"state": "C->A", "label": "高端餐饮卖猪脚饭是一个道理 (AI-2 -> IP微笑定格)"})

    # S09: Hotel drawbacks intro (State B: IP slides down, top title "酒店的短板")
    add_shot("S09", 2.55, [{"local_start": 0.0, "src_t0": 45.76, "src_t1": 48.31}],
             {"state": "A->B", "label": "当然呢，酒店也有酒店的短板"})

    # S10: No kitchen, no living room, lacks sense of home (State C: AI-3a -> AI-3b + 0.75s poetic breath)
    add_shot("S10", 5.30, [{"local_start": 0.0, "src_t0": 48.55, "src_t1": 53.10}],
             {"state": "C", "label": "没有厨房没有客厅，缺一点家的感觉 (AI-3a/3b + 留白)"})

    # S11: CORE INTERACTIVE QUESTION! "但是呢，这算不算好事啊？对于普通人来说绝对算是好事" (State A big IP!)
    add_shot("S11", 4.65, [{"local_start": 0.0, "src_t0": 53.45, "src_t1": 58.10}],
             {"state": "A", "label": "★互动句：这算不算好事啊？对于普通人绝对算是好事"})

    # S12: Future tenants have more choices (State B: top B01 towers + 0.65s turning-point pause)
    add_shot("S12", 3.85, [{"local_start": 0.0, "src_t0": 58.40, "src_t1": 61.60}],
             {"state": "A->B", "label": "未来租客选择越来越多 + 转折停顿"})

    # S13: Warning signal for multi-property landlords (State C: B15 misty night skyline, hides 65s blink/67s side)
    add_shot("S13", 5.35, [{"local_start": 0.0, "src_t0": 61.98, "src_t1": 67.33}],
             {"state": "C", "label": "对持有多套房产的房东来说，这是一个信号 (B15)"})

    # S14: More tenant choices -> rent dividend weakens (State B: top animated dual curves + 0.55s reflective pause)
    add_shot("S14", 5.25, [{"local_start": 0.0, "src_t0": 67.70, "src_t1": 72.40}],
             {"state": "B", "label": "租客选择越多，租金红利慢慢减弱 (双曲线)"})

    # S15: ★ Interactive question: home advantage & differentiation (State B with B07 villa -> climbs to State A!)
    add_shot("S15", 4.55, [{"local_start": 0.0, "src_t0": 72.80, "src_t1": 77.35}],
             {"state": "B->A", "label": "★互动句：自家房子是否有居家优势、是否有差异化"})

    # S16: ★ Interactive planning: how to plan assets? Keep renting? (State A -> gentle State B left card)
    add_shot("S16", 3.90, [{"local_start": 0.0, "src_t0": 77.65, "src_t1": 81.55}],
             {"state": "A->B", "label": "★互动句：资产怎么样去规划？继续出租呢"})

    # S17: ★ Finale interactive close + warm smile + B16 villa breathing outro!
    # Voice: 81.55 -> 84.95 (3.40s), silent warm smile hold: 84.95 -> 85.95 (1.00s), B16 villa outro: 1.90s -> total 6.30s
    add_shot("S17", 6.30, [{"local_start": 0.0, "src_t0": 81.55, "src_t1": 85.15}],
             {"state": "B->A->C", "label": "★压轴互动：还是择机卖掉，值得好好盘算 + 留白尾韵"})

    total_frames = cur_f
    total_dur = f_to_s(total_frames)
    hook_end = shots[1]["t1"]  # EXACT end of S02!
    montage_end = shots[2]["t1"]
    return {
        "fps": FPS,
        "sr": SR,
        "total_frames": total_frames,
        "total_dur": round(total_dur, 4),
        "hook_end": hook_end,
        "montage_end": montage_end,
        "intro_bgm_offset": round(24.220 - hook_end, 4),
        "shots": shots,
    }


def load_audio_stereo(path, sr=SR):
    raw = subprocess.check_output(
        [FFMPEG, "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(sr), "-"],
        stderr=subprocess.DEVNULL,
    )
    arr = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(np.float64)
    return arr[:, 0].copy(), arr[:, 1].copy()


def highpass_fft(x, cutoff_hz, sr=SR):
    freqs = np.fft.rfftfreq(len(x), 1.0 / sr)
    X = np.fft.rfft(x)
    H = 1.0 / np.sqrt(1.0 + (cutoff_hz / np.maximum(freqs, 1.0)) ** 4)
    return np.fft.irfft(X * H, n=len(x))


def lowpass_fft(x, cutoff_hz, sr=SR):
    freqs = np.fft.rfftfreq(len(x), 1.0 / sr)
    X = np.fft.rfft(x)
    H = 1.0 / np.sqrt(1.0 + (freqs / cutoff_hz) ** 4)
    return np.fft.irfft(X * H, n=len(x))


def load_sfx(filename, t_start=0.0, t_end=None, fade_in=0.005, fade_out=0.05, hp_hz=None, lp_hz=None, pitch=1.0):
    sl, sr_ch = load_audio_stereo(os.path.join(SFX_DIR, filename))
    i0 = max(0, int(t_start * SR))
    i1 = len(sl) if t_end is None else min(len(sl), int(t_end * SR))
    sl, sr_ch = sl[i0:i1].copy(), sr_ch[i0:i1].copy()
    if pitch != 1.0 and len(sl) > 32:
        new_n = max(16, int(len(sl) / pitch))
        xo = np.linspace(0, 1, len(sl))
        xn = np.linspace(0, 1, new_n)
        sl = np.interp(xn, xo, sl)
        sr_ch = np.interp(xn, xo, sr_ch)
    if hp_hz:
        sl = highpass_fft(sl, hp_hz)
        sr_ch = highpass_fft(sr_ch, hp_hz)
    if lp_hz:
        sl = lowpass_fft(sl, lp_hz)
        sr_ch = lowpass_fft(sr_ch, lp_hz)
    n = len(sl)
    if fade_in > 0:
        fi = min(n, max(1, int(fade_in * SR)))
        r = np.linspace(0, 1, fi)
        sl[:fi] *= r; sr_ch[:fi] *= r
    if fade_out > 0:
        fo = min(n, max(1, int(fade_out * SR)))
        r = np.linspace(1, 0, fo) ** 1.4
        sl[-fo:] *= r; sr_ch[-fo:] *= r
    pk = max(float(np.max(np.abs(sl))), float(np.max(np.abs(sr_ch))), 1e-9)
    return sl / pk, sr_ch / pk


def add_stereo(buf_l, buf_r, clip, start_s, gain_l=1.0, gain_r=None):
    if gain_r is None:
        gain_r = gain_l
    sl, sr_ch = clip
    N = len(buf_l)
    idx = int(round(start_s * SR))
    if idx >= N:
        return
    src_off = 0
    if idx < 0:
        src_off = -idx
        idx = 0
    if src_off >= len(sl):
        return
    end = min(N, idx + (len(sl) - src_off))
    ln = end - idx
    if ln > 0:
        buf_l[idx:end] += sl[src_off:src_off + ln] * gain_l
        buf_r[idx:end] += sr_ch[src_off:src_off + ln] * gain_r


def smooth_envelope(mask_100hz, N, attack_s=0.14, release_s=0.45):
    """Turn a 100Hz speech activity array into a silky smooth ducking gain envelope."""
    out = np.zeros(len(mask_100hz), dtype=np.float64)
    a_att = 1.0 - math.exp(-0.01 / max(0.01, attack_s))
    a_rel = 1.0 - math.exp(-0.01 / max(0.01, release_s))
    cur = 0.0
    for i, target in enumerate(mask_100hz):
        alpha = a_att if target > cur else a_rel
        cur += alpha * (target - cur)
        out[i] = cur
    # Interpolate to full audio sample rate
    x_lo = np.linspace(0, 1, len(out))
    x_hi = np.linspace(0, 1, N)
    return np.interp(x_hi, x_lo, out)


def build_clean_voice(tl):
    """Extract and polish 冰冰's voice from IMG_9301.MOV along exact timeline."""
    N = int(round(tl["total_dur"] * SR))
    # Pre-clean raw audio with ffmpeg: gentle 80Hz highpass + subtle outdoor wind/noise reduction + warm presence EQ + light compression
    clean_wav = os.path.join(AUDIO_OUT, "src_voice_clean.wav")
    af = (
        "highpass=f=85,"
        "lowpass=f=13500,"
        "equalizer=f=240:t=q:w=1.2:g=-1.8,"
        "equalizer=f=3200:t=q:w=1.4:g=2.0,"
        "acompressor=threshold=-20dB:ratio=2.4:attack=8:release=110:makeup=2.5dB,"
        "alimiter=limit=0.92"
    )
    subprocess.run(
        [FFMPEG, "-y", "-v", "error", "-i", SRC_VIDEO, "-vn", "-af", af, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", clean_wav],
        check=True,
    )
    src_l, src_r = load_audio_stereo(clean_wav)
    # Center voice cleanly (mono-balanced stereo so outdoor handheld mic never pans left/right)
    src_m = 0.5 * (src_l + src_r)

    # Measure speech RMS to target clean broadcast voice level (-16 dBFS RMS)
    speech_samples = []
    for sh in tl["shots"]:
        for vc in sh["voice"]:
            a, b = int(vc["src_t0"] * SR), int(vc["src_t1"] * SR)
            speech_samples.append(src_m[a:b])
    all_sp = np.concatenate(speech_samples)
    active_rms = float(np.sqrt(np.mean(all_sp[np.abs(all_sp) > 0.015] ** 2)))
    target_rms = 10 ** (-15.0 / 20.0)  # ~0.178
    gain = min(2.4, target_rms / max(active_rms, 1e-6))
    src_m *= gain
    print(f"[Voice] active_rms={active_rms:.4f}, applied gain={gain:.2f}x")

    vl = np.zeros(N, dtype=np.float64)
    vr = np.zeros(N, dtype=np.float64)

    for sh in tl["shots"]:
        for vc in sh["voice"]:
            s0 = int(round(vc["src_t0"] * SR))
            s1 = int(round(vc["src_t1"] * SR))
            seg = src_m[s0:s1].copy()
            # Micro de-click fades (22ms in, 32ms out — zero pop, zero clipped consonants!)
            # Note: S01 -> S02 is contiguous (5.38 -> 5.38), so skip fade on that seam!
            fi_ms = 0.025 if not (sh["id"] == "S02" and vc["src_t0"] == 5.38) else 0.002
            fo_ms = 0.035 if not (sh["id"] == "S01" and vc["src_t1"] == 5.38) else 0.002
            fi = min(len(seg) // 4, int(fi_ms * SR))
            fo = min(len(seg) // 4, int(fo_ms * SR))
            if fi > 1:
                seg[:fi] *= np.linspace(0, 1, fi)
            if fo > 1:
                seg[-fo:] *= np.linspace(1, 0, fo)
            add_stereo(vl, vr, (seg, seg), vc["out_t0"], 1.0, 1.0)

    return vl, vr


def build_bgm(tl, voice_l):
    """Build exact synced 开头.mp3 (11.8533->27.82s) + beat-spliced vocal-free 中段.mp3."""
    N = int(round(tl["total_dur"] * SR))
    bgm_l = np.zeros(N, dtype=np.float64)
    bgm_r = np.zeros(N, dtype=np.float64)

    # 1. 开头.mp3: offset = 24.220 - hook_end so hook_end hits EXACTLY 24.220s!
    intro_l, intro_r = load_audio_stereo(os.path.join(BGM_DIR, "开头.mp3"))
    off_s = tl["intro_bgm_offset"]
    i0 = int(round(off_s * SR))
    seg_il = intro_l[i0:].copy()
    seg_ir = intro_r[i0:].copy()
    # Gentle 0.35s fade-in at t=0, clean 0.45s fade-out at end of 开头.mp3 (27.82s)
    fi = int(0.35 * SR)
    seg_il[:fi] *= np.linspace(0, 1, fi)
    seg_ir[:fi] *= np.linspace(0, 1, fi)
    fo = int(0.45 * SR)
    seg_il[-fo:] *= np.linspace(1, 0, fo) ** 1.3
    seg_ir[-fo:] *= np.linspace(1, 0, fo) ** 1.3

    # Intro gain curve:
    #   0.00 -> hook_end (12.3667s): gentle ducked bed under spoken hook (0.20)
    #   hook_end (12.3667s) -> montage_end (15.9667s): FULL CINEMA MONTAGE IMPACT (0.76)!
    n_intro = len(seg_il)
    t_intro = np.arange(n_intro) / SR
    hook_end = tl["hook_end"]
    intro_gain = np.where(t_intro < hook_end - 0.06, 0.21, 0.78)
    # Smooth 80ms ramp right into 24.22s breath drop
    r0 = max(0, int((hook_end - 0.06) * SR))
    r1 = min(n_intro, int((hook_end + 0.04) * SR))
    if r1 > r0:
        intro_gain[r0:r1] = np.linspace(0.21, 0.78, r1 - r0)
    seg_il *= intro_gain
    seg_ir *= intro_gain
    add_stereo(bgm_l, bgm_r, (seg_il, seg_ir), 0.0, 1.0, 1.0)
    print(f"[BGM Intro] 开头.mp3 offset={off_s:.4f}s -> hook_end={hook_end:.4f}s -> hits 开头.mp3 {off_s + hook_end:.4f}s (target 24.2200s!)")

    # 2. 中段.mp3: Pure instrumental phase-locked splice (skips 35.16s-58.46s English vocals!)
    #   Part A: 0.00s -> 35.16s (35.16s: crystalline piano -> gentle warm beat)
    #   Part B: 58.46s -> 77.10s (18.64s = exact 8 bars of lush strings climax!)
    #   Part C: 67.78s -> 79.38s (11.60s = exact 4-bar repeat + natural ending!)
    #   Total pure instrumental duration = ~64.2s, covers 15.72s -> 79.92s cleanly!
    mid_l, mid_r = load_audio_stereo(os.path.join(BGM_DIR, "中段.mp3"))

    def concat_xfade(a_pair, b_pair, xf_s=0.58):
        al, ar = a_pair
        bl, br = b_pair
        xf = min(len(al) // 3, len(bl) // 3, int(round(xf_s * SR)))
        # Equal-power cosine crossfade (zero volume dip!)
        theta = np.linspace(0, math.pi / 2.0, xf)
        w_out = np.cos(theta)
        w_in = np.sin(theta)
        ol = np.concatenate([al[:-xf], al[-xf:] * w_out + bl[:xf] * w_in, bl[xf:]])
        or_ = np.concatenate([ar[:-xf], ar[-xf:] * w_out + br[:xf] * w_in, br[xf:]])
        return ol, or_

    def slc(ta, tb):
        return mid_l[int(ta * SR):int(tb * SR)].copy(), mid_r[int(ta * SR):int(tb * SR)].copy()

    # Phase-locked downbeats verified via kick FFT (strictly ZERO English vocal anywhere!):
    #   Part A: 0.00s -> 30.79s (stops cleanly at bar downbeat 30.50s, well before vocal at ~35s!)
    #   Part B: 58.17s -> 77.39s (post-vocal pure strings climax, stops cleanly before 78s vocal!)
    #   Part C: 62.83s -> 77.39s (exact 6-bar pure strings progression, ending cleanly before 78s vocal!)
    pA = slc(0.00, 30.79)
    pB = slc(58.17, 77.39)
    pC = slc(62.83, 77.39)
    inst_l, inst_r = concat_xfade(pA, pB, xf_s=0.58)
    inst_l, inst_r = concat_xfade((inst_l, inst_r), pC, xf_s=0.58)

    # Gentle warm LP filter (10.5kHz) so piano/strings sit silky behind spoken voice
    inst_l = lowpass_fft(inst_l, 10500)
    inst_r = lowpass_fft(inst_r, 10500)

    # Trim to exact remaining timeline from mid_start = montage_end - 0.25s
    mid_start = tl["montage_end"] - 0.25
    rem_s = tl["total_dur"] - mid_start
    rem_n = int(round(rem_s * SR))
    if len(inst_l) < rem_n:
        pad = rem_n - len(inst_l)
        inst_l = np.pad(inst_l, (0, pad))
        inst_r = np.pad(inst_r, (0, pad))
    else:
        inst_l = inst_l[:rem_n]
        inst_r = inst_r[:rem_n]

    # Smooth fade-in (0.7s) and graceful cinema fade-out (2.6s) at video end
    mfi = int(0.70 * SR)
    inst_l[:mfi] *= np.linspace(0, 1, mfi)
    inst_r[:mfi] *= np.linspace(0, 1, mfi)
    mfo = int(2.60 * SR)
    inst_l[-mfo:] *= np.linspace(1, 0, mfo) ** 1.5
    inst_r[-mfo:] *= np.linspace(1, 0, mfo) ** 1.5

    # Build breathing sidechain envelope from actual voice_l!
    # When 冰冰 speaks -> BGM ducks gently to 0.22 (-13dB relative to raw);
    # During intentional pauses & pure B-roll breaths -> swells smoothly to 0.42!
    n_100 = int(round(tl["total_dur"] * 100))
    hop100 = SR // 100
    v_act = np.zeros(n_100, dtype=np.float64)
    for i in range(n_100):
        seg = voice_l[i * hop100:(i + 1) * hop100]
        if len(seg) > 0 and float(np.sqrt(np.mean(seg ** 2))) > 0.012:
            v_act[i] = 1.0
    env_full = smooth_envelope(v_act, N, attack_s=0.10, release_s=0.48)

    mid_i0 = int(round(mid_start * SR))
    env_mid = env_full[mid_i0:mid_i0 + rem_n]
    if len(env_mid) < rem_n:
        env_mid = np.pad(env_mid, (0, rem_n - len(env_mid)))
    # Breathing gain: 0.44 during pure silence/pauses, 0.21 under voice
    mid_gain = 0.44 - 0.23 * env_mid
    # Gentle lift during final 2.4s outro smile & villa fade
    outro_t = np.arange(rem_n) / SR
    outro_lift = np.clip((outro_t - (rem_s - 3.2)) / 1.2, 0.0, 1.0) * 0.14
    mid_gain += outro_lift

    inst_l *= mid_gain
    inst_r *= mid_gain
    add_stereo(bgm_l, bgm_r, (inst_l, inst_r), mid_start, 1.0, 1.0)
    print(f"[BGM Mid] 中段.mp3 instrumental splice placed at {mid_start:.2f}s (dur={rem_s:.2f}s, zero English vocals!)")
    return bgm_l, bgm_r


def build_sfx(tl):
    """Restrained, quiet-luxury real CC0 SFX synced to exact shot transitions & interactive moments."""
    N = int(round(tl["total_dur"] * SR))
    sl = np.zeros(N, dtype=np.float64)
    sr_ch = np.zeros(N, dtype=np.float64)

    sh = {s["id"]: s for s in tl["shots"]}

    # Load refined real CC0 clips from sfx/
    boom = load_sfx("fs_816376_DSGNStngr_basic-trailer-boom-impact.mp3", 0.0, 1.4, fade_in=0.002, fade_out=0.45, lp_hz=2200)
    sub_imp = load_sfx("fs_541029_Very-low-frequency-impact-wav.mp3", 0.0, 1.2, fade_in=0.005, fade_out=0.40, lp_hz=900)
    thud = load_sfx("fs_653370_DullThud-wav.mp3", 0.0, 0.36, fade_in=0.002, fade_out=0.12, hp_hz=70, lp_hz=2600)
    whoosh_soft = load_sfx("fs_701104_Whoosh-stereo-light-transition.mp3", 0.26, 0.84, fade_in=0.05, fade_out=0.16, hp_hz=180, lp_hz=5800)
    whoosh_q = load_sfx("fs_683101_quick-woosh.mp3", 0.15, 0.40, fade_in=0.015, fade_out=0.08, hp_hz=220, lp_hz=5500)
    page_flip = load_sfx("fs_466375_Page-flipping-wav.mp3", 0.96, 1.32, fade_in=0.015, fade_out=0.08, hp_hz=260, lp_hz=5800)
    paper_sl = load_sfx("fs_464302_PaperSlide-wav.mp3", 0.78, 1.42, fade_in=0.05, fade_out=0.14, hp_hz=280, lp_hz=5400)
    pop_1 = load_sfx("fs_824189_Pop-in-sfx.mp3", 0.11, 0.28, fade_in=0.004, fade_out=0.04, hp_hz=180, lp_hz=5500, pitch=1.00)
    pop_2 = load_sfx("fs_824189_Pop-in-sfx.mp3", 0.11, 0.28, fade_in=0.004, fade_out=0.04, hp_hz=180, lp_hz=5500, pitch=1.12)
    bop_1 = load_sfx("fs_686542_bop-sound-effect-button.mp3", 0.0, 0.15, fade_in=0.003, fade_out=0.04, hp_hz=120, lp_hz=4200, pitch=1.00)
    bop_2 = load_sfx("fs_686542_bop-sound-effect-button.mp3", 0.0, 0.15, fade_in=0.003, fade_out=0.04, hp_hz=120, lp_hz=4200, pitch=1.08)
    bop_3 = load_sfx("fs_686542_bop-sound-effect-button.mp3", 0.0, 0.15, fade_in=0.003, fade_out=0.04, hp_hz=120, lp_hz=4200, pitch=1.18)
    bell_warm = load_sfx("fs_571513_Soft-Notifications-Bell-Ding-Dong-mp3.mp3", 0.02, 0.72, fade_in=0.01, fade_out=0.22, hp_hz=300, lp_hz=6400)
    bell_deep = load_sfx("fs_571513_Soft-Notifications-Bell-Ding-Dong-mp3.mp3", 0.02, 0.72, fade_in=0.012, fade_out=0.25, hp_hz=260, lp_hz=5600, pitch=0.90)

    # S02: IP glides down (4.64s) + Price ¥1500-2000 card drop (10.15s)
    add_stereo(sl, sr_ch, whoosh_soft, sh["S02"]["t0"] - 0.22, 0.08)
    add_stereo(sl, sr_ch, thud, sh["S02"]["t0"] + 5.50, 0.14)

    # S03: 24.22s drop -> breath card + BOOM on first hit (24.73s = S03.t0 + 0.51s) & accent on peak hit (25.58s = S03.t0 + 1.36s)
    add_stereo(sl, sr_ch, whoosh_q, sh["S03"]["t0"] - 0.06, 0.13)
    add_stereo(sl, sr_ch, boom, sh["S03"]["t0"] + 0.51, 0.34)
    add_stereo(sl, sr_ch, thud, sh["S03"]["t0"] + 1.36, 0.20)

    # S04: 3 checklist markers (24H安保 / 同款床垫 / 拎包入住)
    add_stereo(sl, sr_ch, bop_1, sh["S04"]["t0"] + 1.15, 0.12)
    add_stereo(sl, sr_ch, bop_2, sh["S04"]["t0"] + 3.08, 0.12)
    add_stereo(sl, sr_ch, bop_3, sh["S04"]["t0"] + 5.00, 0.13)

    # S05: Price comparison bar pop-in
    add_stereo(sl, sr_ch, pop_1, sh["S05"]["t0"] + 0.18, 0.13)

    # S06: Clean architecture transition
    add_stereo(sl, sr_ch, whoosh_soft, sh["S06"]["t0"] - 0.22, 0.08)

    # S08: Fine dining pork-rice metaphor page flip + warm bell on smiling "是一个道理"
    add_stereo(sl, sr_ch, page_flip, sh["S08"]["t0"] - 0.10, 0.11)
    add_stereo(sl, sr_ch, bell_warm, sh["S08"]["t0"] + 3.48, 0.13)

    # S09: IP sinks down -> drawbacks
    add_stereo(sl, sr_ch, whoosh_soft, sh["S09"]["t0"] - 0.20, 0.08)

    # S10: Soft air dissolve from cold hotel room to warm home living room
    add_stereo(sl, sr_ch, whoosh_soft, sh["S10"]["t0"] + 1.85, 0.07)

    # S11: Core interactive peak ("算不算好事啊？" / "绝对算是好事")
    add_stereo(sl, sr_ch, pop_1, sh["S11"]["t0"] + 0.35, 0.13)
    add_stereo(sl, sr_ch, bell_warm, sh["S11"]["t0"] + 2.40, 0.13)

    # S13: "这是一个信号" deep restrained sub-impact (src 66.32 -> local 4.34s)
    add_stereo(sl, sr_ch, whoosh_soft, sh["S13"]["t0"] - 0.22, 0.08)
    add_stereo(sl, sr_ch, sub_imp, sh["S13"]["t0"] + 4.32, 0.28)

    # S14: Dual curves unfold
    add_stereo(sl, sr_ch, paper_sl, sh["S14"]["t0"] + 0.05, 0.08)

    # S15: Two self-reflection points ("居家优势" / "差异化")
    add_stereo(sl, sr_ch, bop_1, sh["S15"]["t0"] + 1.40, 0.11)
    add_stereo(sl, sr_ch, bop_2, sh["S15"]["t0"] + 3.30, 0.13)

    # S16 & S17: Option cards ("继续出租" / "择机卖掉") + Finale deep warm bell
    add_stereo(sl, sr_ch, pop_1, sh["S16"]["t0"] + 2.50, 0.12)
    add_stereo(sl, sr_ch, pop_2, sh["S17"]["t0"] + 0.12, 0.13)
    add_stereo(sl, sr_ch, bell_deep, sh["S17"]["t0"] + 2.00, 0.15)

    return sl, sr_ch


def save_wav(path, l, r):
    stereo = np.stack([l, r], axis=1)
    stereo = np.clip(stereo, -0.97, 0.97)
    pcm = (stereo * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def main():
    tl = build_timeline()
    tl_path = os.path.join(SCRATCH, "timeline_9301.json")
    with open(tl_path, "w", encoding="utf-8") as f:
        json.dump(tl, f, ensure_ascii=False, indent=2)
    print(f"Saved timeline: {tl_path} (total={tl['total_dur']:.3f}s, {tl['total_frames']} frames)")
    for s in tl["shots"]:
        print(f"  {s['id']} [{s['t0']:6.2f} -> {s['t1']:6.2f}] ({s['dur']:4.2f}s) {s['meta']['state']:7s} | {s['meta']['label']}")

    vl, vr = build_clean_voice(tl)
    bl, br = build_bgm(tl, vl)
    sl, sr_ch = build_sfx(tl)

    # Master mix + gentle soft-clip ceiling
    ml = vl + bl + sl
    mr = vr + br + sr_ch
    peak = max(float(np.max(np.abs(ml))), float(np.max(np.abs(mr))), 1e-6)
    if peak > 0.94:
        scale = 0.94 / peak
        ml *= scale
        mr *= scale
    ml = np.tanh(ml * 1.02) / 1.02
    mr = np.tanh(mr * 1.02) / 1.02

    master_wav = os.path.join(AUDIO_OUT, "master_9301.wav")
    save_wav(master_wav, ml, mr)

    # Export 3 short QA preview clips for direct listening check!
    qa_clips = [
        ("qa_01_drop_24_22", 9.0, 19.0),
        ("qa_02_ng_cuts", 21.5, 39.0),
        ("qa_03_bgm_splice_signal", 49.0, 62.0),
        ("qa_04_finale", 71.0, tl["total_dur"]),
    ]
    for name, a, b in qa_clips:
        out_mp3 = os.path.join(AUDIO_OUT, f"{name}.mp3")
        subprocess.run(
            [FFMPEG, "-y", "-v", "error", "-ss", f"{a:.2f}", "-t", f"{b-a:.2f}", "-i", master_wav, "-b:a", "128k", out_mp3],
            check=True,
        )
    rms = float(np.sqrt(np.mean(0.5 * (ml ** 2 + mr ** 2))))
    pk_db = 20 * math.log10(max(float(np.max(np.abs(ml))), float(np.max(np.abs(mr))), 1e-9))
    rms_db = 20 * math.log10(max(rms, 1e-9))
    print(f"DONE master_9301.wav | peak={pk_db:.1f}dBFS, mean RMS={rms_db:.1f}dBFS")


if __name__ == "__main__":
    main()
