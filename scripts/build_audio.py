import os
import math
import wave
import subprocess
import numpy as np

SR = 44100
DURATION = 181.6
N = int(SR * DURATION)

FFMPEG = r"D:\tool\autocut\ffmpeg.exe"
PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SFX_DIR = os.path.join(PROJECT_DIR, "sfx")
OUT_DIR = r"C:\Users\chenc\.gemini\antigravity-cli\brain\34ab1cc1-fc0d-46b2-a260-c43d99cc1fe5\scratch\audio"
os.makedirs(OUT_DIR, exist_ok=True)


def lowpass_1pole(x, cutoff_hz):
    freqs = np.fft.rfftfreq(len(x), 1.0 / SR)
    X = np.fft.rfft(x)
    H = 1.0 / np.sqrt(1.0 + (freqs / cutoff_hz) ** 4)
    return np.fft.irfft(X * H, n=len(x))


def highpass_fft(x, cutoff_hz):
    freqs = np.fft.rfftfreq(len(x), 1.0 / SR)
    X = np.fft.rfft(x)
    H = 1.0 / np.sqrt(1.0 + (cutoff_hz / np.maximum(freqs, 1.0)) ** 4)
    return np.fft.irfft(X * H, n=len(x))


def bandpass_fft(x, f_lo, f_hi):
    freqs = np.fft.rfftfreq(len(x), 1.0 / SR)
    X = np.fft.rfft(x)
    H_lo = 1.0 / np.sqrt(1.0 + (f_lo / np.maximum(freqs, 1.0)) ** 4)
    H_hi = 1.0 / np.sqrt(1.0 + (freqs / f_hi) ** 4)
    return np.fft.irfft(X * H_lo * H_hi, n=len(x))


def midi_to_hz(m):
    return 440.0 * (2.0 ** ((m - 69) / 12.0))


def load_sfx_clip(
    filename,
    t_start=0.0,
    t_end=None,
    fade_in=0.005,
    fade_out=0.04,
    hp_hz=None,
    lp_hz=None,
    pitch=1.0,
    normalize=True,
):
    """Load a real Freesound clip via ffmpeg, trim, EQ, pitch-shift, fade, and normalize."""
    path = os.path.join(SFX_DIR, filename)
    raw = subprocess.check_output(
        [FFMPEG, "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
        stderr=subprocess.DEVNULL,
    )
    arr = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).astype(np.float64)
    i0 = max(0, int(t_start * SR))
    i1 = len(arr) if t_end is None else min(len(arr), int(t_end * SR))
    sl = arr[i0:i1, 0].copy()
    sr = arr[i0:i1, 1].copy()

    if len(sl) < 16:
        return np.zeros(16), np.zeros(16)

    if pitch != 1.0:
        old_n = len(sl)
        new_n = max(16, int(old_n / pitch))
        x_old = np.linspace(0.0, 1.0, old_n)
        x_new = np.linspace(0.0, 1.0, new_n)
        sl = np.interp(x_new, x_old, sl)
        sr = np.interp(x_new, x_old, sr)

    if hp_hz is not None and lp_hz is not None:
        sl = bandpass_fft(sl, hp_hz, lp_hz)
        sr = bandpass_fft(sr, hp_hz, lp_hz)
    elif hp_hz is not None:
        sl = highpass_fft(sl, hp_hz)
        sr = highpass_fft(sr, hp_hz)
    elif lp_hz is not None:
        sl = lowpass_1pole(sl, lp_hz)
        sr = lowpass_1pole(sr, lp_hz)

    n = len(sl)
    if fade_in > 0:
        fi = min(n, max(1, int(fade_in * SR)))
        ramp = np.linspace(0.0, 1.0, fi)
        sl[:fi] *= ramp
        sr[:fi] *= ramp
    if fade_out > 0:
        fo = min(n, max(1, int(fade_out * SR)))
        ramp = np.linspace(1.0, 0.0, fo) ** 1.4
        sl[-fo:] *= ramp
        sr[-fo:] *= ramp

    if normalize:
        pk = max(float(np.max(np.abs(sl))), float(np.max(np.abs(sr))), 1e-9)
        sl /= pk
        sr /= pk

    return sl, sr


def synth_epiano_note(freq, dur, vel=0.5):
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    attack = np.minimum(1.0, t / 0.012)
    decay = np.exp(-t * 1.45)
    tine_decay = np.exp(-t * 14.0)
    sig = (
        1.00 * np.sin(2 * np.pi * freq * t)
        + 0.28 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 2.6)
        + 0.09 * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t * 4.2)
        + 0.06 * np.sin(2 * np.pi * freq * 7.0 * t) * tine_decay
    )
    rel = np.ones(n)
    rel_n = min(n, int(0.08 * SR))
    rel[-rel_n:] = np.linspace(1.0, 0.0, rel_n)
    return sig * attack * decay * rel * vel


def synth_pad_chord(freqs, dur, vel=0.14):
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    sig_l = np.zeros(n)
    sig_r = np.zeros(n)
    env = np.minimum(1.0, t / 0.45) * np.minimum(1.0, (dur - t) / 0.45)
    env = np.clip(env, 0.0, 1.0)
    for f in freqs:
        sig_l += np.sin(2 * np.pi * (f * 0.9985) * t) + 0.18 * np.sin(2 * np.pi * (f * 2.001) * t)
        sig_r += np.sin(2 * np.pi * (f * 1.0015) * t) + 0.18 * np.sin(2 * np.pi * (f * 1.999) * t)
    return sig_l * env * vel / len(freqs), sig_r * env * vel / len(freqs)


def synth_kick(dur=0.22):
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    phase = 2 * np.pi * (48.0 * t + (77.0 / 28.0) * (1.0 - np.exp(-28.0 * t)))
    env = np.exp(-t * 16.0) * np.minimum(1.0, t / 0.003)
    click = np.exp(-t * 180.0) * np.sin(2 * np.pi * 1200 * t) * 0.15
    return (np.sin(phase) * env + click) * 0.55


def synth_snap(dur=0.12):
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(42)
    noise = rng.standard_normal(n)
    noise = bandpass_fft(noise, 1100, 4800)
    env = np.exp(-t * 36.0) * np.minimum(1.0, t / 0.002)
    tone = np.sin(2 * np.pi * 240 * t) * np.exp(-t * 45.0) * 0.25
    return (noise * env * 0.42 + tone) * 0.6


def synth_hihat(dur=0.055, seed=7):
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed)
    noise = bandpass_fft(rng.standard_normal(n), 6500, 14000)
    env = np.exp(-t * 75.0) * np.minimum(1.0, t / 0.001)
    return noise * env * 0.14


def add_stereo(buf_l, buf_r, mono_or_pair, start_s, gain_l=1.0, gain_r=None):
    if gain_r is None:
        gain_r = gain_l
    if isinstance(mono_or_pair, tuple):
        sl, sr = mono_or_pair
    else:
        sl = sr = mono_or_pair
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
        buf_l[idx:end] += sl[src_off : src_off + ln] * gain_l
        buf_r[idx:end] += sr[src_off : src_off + ln] * gain_r


def build_bgm():
    bgm_l = np.zeros(N, dtype=np.float64)
    bgm_r = np.zeros(N, dtype=np.float64)

    bpm = 104.0
    beat = 60.0 / bpm
    bar = 4.0 * beat

    prog_main = [
        (45, [57, 60, 64, 67, 71]),  # Am9
        (41, [53, 57, 60, 64, 69]),  # Fmaj7
        (48, [60, 64, 67, 71, 74]),  # Cmaj9
        (43, [55, 59, 62, 64, 67]),  # G6
    ]
    prog_finale = [
        (41, [53, 57, 60, 64, 69]),
        (43, [55, 59, 62, 67, 71]),
        (40, [52, 55, 59, 64, 67]),
        (45, [57, 60, 64, 69, 71]),
    ]

    kick = synth_kick()
    snap = synth_snap()
    hh_cache = [synth_hihat(seed=10 + i) for i in range(4)]

    num_bars = int(math.ceil(DURATION / bar))
    for b in range(num_bars):
        t0 = b * bar
        is_finale = t0 >= 155.0
        prog = prog_finale if is_finale else prog_main
        root_m, chord_ms = prog[b % 4]

        in_tension = (10.5 <= t0 <= 13.8)
        beat_active = (t0 >= 4.2) and (not in_tension) and (t0 < 176.5)

        pad_freqs = [midi_to_hz(m) for m in chord_ms[:4]]
        pad_vel = 0.20 if is_finale else 0.13
        add_stereo(bgm_l, bgm_r, synth_pad_chord(pad_freqs, bar + 0.15, vel=pad_vel), t0)

        if not in_tension:
            for i, m in enumerate(chord_ms):
                note = synth_epiano_note(midi_to_hz(m), beat * 2.1, vel=0.14)
                pan = 0.35 + 0.30 * (i / max(1, len(chord_ms) - 1))
                add_stereo(bgm_l, bgm_r, note, t0 + i * 0.018, 1.0 - pan * 0.4, 0.6 + pan * 0.4)
            mel_note = chord_ms[(b + 2) % len(chord_ms)] + (12 if is_finale else 0)
            add_stereo(bgm_l, bgm_r, synth_epiano_note(midi_to_hz(mel_note), beat * 1.4, vel=0.11), t0 + beat * 2.5, 0.7, 1.0)
            ans_note = chord_ms[(b + 4) % len(chord_ms)]
            add_stereo(bgm_l, bgm_r, synth_epiano_note(midi_to_hz(ans_note), beat * 0.9, vel=0.09), t0 + beat * 3.5, 1.0, 0.7)

        if t0 >= 2.0 and t0 < 177.5:
            f_root = midi_to_hz(root_m)
            for bt_off, dur_b in [(0.0, beat * 1.8), (beat * 2.5, beat * 1.3)]:
                n_b = int(SR * dur_b)
                tb = np.arange(n_b) / SR
                bs = np.sin(2 * np.pi * f_root * tb) * np.exp(-tb * 1.8) * np.minimum(1.0, tb / 0.015) * 0.24
                add_stereo(bgm_l, bgm_r, bs, t0 + bt_off)

        if beat_active:
            add_stereo(bgm_l, bgm_r, kick, t0 + 0.0, 0.55, 0.55)
            add_stereo(bgm_l, bgm_r, kick, t0 + beat * 2.5, 0.42, 0.42)
            add_stereo(bgm_l, bgm_r, snap, t0 + beat * 1.0, 0.36, 0.38)
            add_stereo(bgm_l, bgm_r, snap, t0 + beat * 3.0, 0.38, 0.36)
            for k in range(8):
                hh_g = 0.55 if (k % 2 == 0) else 0.32
                add_stereo(bgm_l, bgm_r, hh_cache[k % 4], t0 + k * beat * 0.5, hh_g * 0.85, hh_g * 1.0)

    bgm_l = lowpass_1pole(bgm_l, 9500)
    bgm_r = lowpass_1pole(bgm_r, 9500)

    t_all = np.arange(N) / SR
    fade_in = np.clip(t_all / 2.5, 0.0, 1.0)
    fade_out = np.clip((181.5 - t_all) / 3.8, 0.0, 1.0)
    env = fade_in * fade_out
    bgm_l *= env
    bgm_r *= env

    peak = max(np.max(np.abs(bgm_l)), np.max(np.abs(bgm_r)), 1e-6)
    bgm_l = bgm_l / peak * 0.65
    bgm_r = bgm_r / peak * 0.65
    return bgm_l, bgm_r


def build_sfx(typewriter_events):
    """Build studio-grade SFX track using real CC0 Freesound recordings synced to all 18 shots."""
    sfx_l = np.zeros(N, dtype=np.float64)
    sfx_r = np.zeros(N, dtype=np.float64)

    # 1. Cinematic Trailer Boom (fs:816376, CC0, peak at 0.00s, warm 396Hz centroid)
    boom_heavy = load_sfx_clip(
        "fs_816376_DSGNStngr_basic-trailer-boom-impact.mp3",
        t_start=0.0, t_end=1.85, fade_in=0.002, fade_out=0.55, lp_hz=2800,
    )
    boom_tight = load_sfx_clip(
        "fs_816376_DSGNStngr_basic-trailer-boom-impact.mp3",
        t_start=0.0, t_end=0.95, fade_in=0.002, fade_out=0.35, lp_hz=2400, pitch=1.08,
    )

    # 2. Crisp Punch / Stamp Thud (fs:653370, CC0, peak at 0.01s, 0.45s)
    thud_punch = load_sfx_clip(
        "fs_653370_DullThud-wav.mp3",
        t_start=0.0, t_end=0.45, fade_in=0.002, fade_out=0.14, hp_hz=70, lp_hz=3500,
    )
    thud_soft = load_sfx_clip(
        "fs_653370_DullThud-wav.mp3",
        t_start=0.0, t_end=0.35, fade_in=0.002, fade_out=0.12, hp_hz=90, lp_hz=2800, pitch=1.15,
    )

    # 3. Stereo Light Transition Whoosh (fs:701104, CC0, onset 0.30s, peak 0.50s -> +0.24s after 0.26s trim)
    whoosh_stereo = load_sfx_clip(
        "fs_701104_Whoosh-stereo-light-transition.mp3",
        t_start=0.26, t_end=0.84, fade_in=0.04, fade_out=0.14, hp_hz=180, lp_hz=7500,
    )
    WHOOSH_STEREO_PEAK = 0.24

    # 4. Quick Crisp Whoosh (fs:683101, CC0, onset 0.19s, peak 0.22s -> +0.07s after 0.15s trim)
    whoosh_quick = load_sfx_clip(
        "fs_683101_quick-woosh.mp3",
        t_start=0.15, t_end=0.40, fade_in=0.015, fade_out=0.07, hp_hz=200, lp_hz=6800,
    )
    WHOOSH_QUICK_PEAK = 0.07

    # 5. Torn-Paper PiP Slide & Page Flip (fs:464302 & fs:466375, CC0)
    paper_slide = load_sfx_clip(
        "fs_464302_PaperSlide-wav.mp3",
        t_start=0.78, t_end=1.42, fade_in=0.05, fade_out=0.12, hp_hz=280, lp_hz=6200,
    )
    PAPER_SLIDE_PEAK = 0.34  # peak at ~1.12s -> +0.34s

    page_flip = load_sfx_clip(
        "fs_466375_Page-flipping-wav.mp3",
        t_start=0.96, t_end=1.32, fade_in=0.015, fade_out=0.08, hp_hz=260, lp_hz=6500,
    )
    PAGE_FLIP_PEAK = 0.12

    # 6. Modern UI Pop-in (fs:824189, CC0, onset 0.13s, peak 0.17s) — pitched series for Shot 11 cyan card
    ui_pops = {
        p: load_sfx_clip(
            "fs_824189_Pop-in-sfx.mp3",
            t_start=0.11, t_end=0.28, fade_in=0.004, fade_out=0.04, hp_hz=180, lp_hz=6500, pitch=p,
        )
        for p in (1.00, 1.07, 1.15, 1.24)
    }

    # 7. Warm Organic Acoustic UI Bop (fs:686542, CC0, 369Hz guitar pluck) — for numbered points & scenarios
    warm_bops = {
        p: load_sfx_clip(
            "fs_686542_bop-sound-effect-button.mp3",
            t_start=0.0, t_end=0.16, fade_in=0.003, fade_out=0.04, hp_hz=120, lp_hz=4500, pitch=p,
        )
        for p in (1.00, 1.10, 1.12, 1.22)
    }

    # 8. Soft Warm Bell Highlight Chime (fs:571513, CC0, 0.02..0.70s)
    chime_warm = load_sfx_clip(
        "fs_571513_Soft-Notifications-Bell-Ding-Dong-mp3.mp3",
        t_start=0.02, t_end=0.72, fade_in=0.008, fade_out=0.18, hp_hz=300, lp_hz=7200,
    )
    chime_finale = load_sfx_clip(
        "fs_571513_Soft-Notifications-Bell-Ding-Dong-mp3.mp3",
        t_start=0.02, t_end=0.72, fade_in=0.012, fade_out=0.22, hp_hz=260, lp_hz=6200, pitch=0.92,
    )

    # 9. Organic Mechanical Typewriter / Keyboard Pool (4 real CC0 clips x subtle pitch variants)
    key_specs = [
        ("fs_160678_typewriter-wav.mp3", 0.0, 0.075),
        ("fs_194799_keyboard5-wav.mp3", 0.0, 0.070),
        ("fs_348238_MECH-KEYBOARD-02-wav.mp3", 0.0, 0.068),
        ("fs_348239_MECH-KEYBOARD-01-wav.mp3", 0.0, 0.068),
    ]
    key_pool = []
    pitches = [0.95, 1.00, 1.05]
    for fn, ks, ke in key_specs:
        for pt in pitches:
            key_pool.append(
                load_sfx_clip(
                    fn, t_start=ks, t_end=ke, fade_in=0.001, fade_out=0.018,
                    hp_hz=350, lp_hz=6000, pitch=pt,
                )
            )

    # ============================================================
    # CUE PLACEMENT (Synced to exact 18-shot storyboard timestamps)
    # ============================================================

    # A. Major Cinematic Impacts (Boom + subtle punch transient)
    for t_hit, g_boom, g_punch in [
        (10.86, 0.92, 0.32),   # Shot 03: "全公开？" (dark grid cutout reveal)
        (19.46, 0.68, 0.24),   # Shot 05: "竞价过程公开" (city aerial title)
        (126.76, 0.80, 0.30),  # Shot 14: "阿里商拍 业主自愿委托" (Canton Tower dusk)
    ]:
        add_stereo(sfx_l, sfx_r, boom_heavy, t_hit, g_boom)
        add_stereo(sfx_l, sfx_r, thud_punch, t_hit, g_punch)

    # B. Secondary Reveal Punches / Emphasis Stamps
    for t_hit, g_thud, g_sub in [
        (12.90, 0.72, 0.48),   # Shot 03: "没隐私？"
        (22.90, 0.68, 0.45),   # Shot 05: "不等于隐私暴露"
        (129.73, 0.74, 0.50),  # Shot 14: "不是法拍"
    ]:
        add_stereo(sfx_l, sfx_r, thud_punch, t_hit, g_thud)
        add_stereo(sfx_l, sfx_r, boom_tight, t_hit, g_sub)

    # Compact red-text stamp inside PiP (Shot 06: "通通不外放!")
    add_stereo(sfx_l, sfx_r, thud_soft, 31.16, 0.42)

    # C. Smooth Stereo Whoosh Shot Transitions (peak-aligned onto cut!)
    for t_cut, gain in [
        (14.33, 0.62),  # Shot 03 -> 04 exit impact
        (39.95, 0.46),  # Shot 06 -> 07 back to speaker
        (80.80, 0.44),  # Shot 09 -> 10 back to speaker
        (86.95, 0.62),  # Shot 10 -> 11 cyan glass card enter
        (97.36, 0.50),  # Shot 11 -> 12 glass card exit
        (149.13, 0.48), # Shot 15 -> 16 back to speaker
        (173.15, 0.52), # Shot 17 -> 18 sunset closing speaker
    ]:
        add_stereo(sfx_l, sfx_r, whoosh_stereo, t_cut - WHOOSH_STEREO_PEAK, gain)

    # D. Torn-Paper PiP Entrances (Quick Air Whoosh + Tactile Paper Slide layered!)
    for t_cut, gain in [
        (25.36, 0.56),  # Shot 06 PiP enter
        (51.70, 0.56),  # Shot 09 PiP enter
        (100.88, 0.56), # Shot 13 PiP enter
        (130.90, 0.56), # Shot 15 PiP enter
        (155.30, 0.58), # Shot 17 PiP enter
    ]:
        add_stereo(sfx_l, sfx_r, whoosh_quick, t_cut - WHOOSH_QUICK_PEAK, gain)
        add_stereo(sfx_l, sfx_r, paper_slide, t_cut - PAPER_SLIDE_PEAK + 0.04, gain * 0.64, gain * 0.52)

    # E. PiP Screen Flips (Crisp Page Flip sound right on screen switch!)
    for t_flip, gain in [
        (32.86, 0.52),  # Shot 06 Screen 2 ("进来看房门槛：")
        (63.60, 0.52),  # Shot 09 Screen 2 ("3. 最核心：")
        (111.93, 0.50), # Shot 13 Screen 2 ("场景 2")
        (121.50, 0.50), # Shot 13 Screen 3 ("场景 3")
        (140.76, 0.50), # Shot 15 Screen 2 ("买家公开出价")
        (168.66, 0.52), # Shot 17 Screen 2 ("业主隐私依然受保护")
    ]:
        add_stereo(sfx_l, sfx_r, page_flip, t_flip - PAGE_FLIP_PEAK, gain * 0.85, gain)

    # F. Shot 11 Cyan Glass Card 4 Bullets (Rising pitch modern UI pops!)
    for t_p, pt, gain in [
        (87.00, 1.00, 0.56),  # 1, 客源局限本地
        (89.73, 1.07, 0.60),  # 2, 买家数量有限
        (91.50, 1.15, 0.62),  # 3, 反复压价 被动让步
        (96.06, 1.24, 0.66),  # 4, 成交周期不可控
    ]:
        add_stereo(sfx_l, sfx_r, ui_pops[pt], t_p, gain)

    # G. Warm Acoustic UI Bops for Numbered Points & Scenarios
    for t_b, pt, gain in [
        # Shot 09: 3 offline owner types
        (51.75, 1.00, 0.52),
        (56.65, 1.10, 0.54),
        (63.65, 1.22, 0.58),
        # Shot 13: 3 online auction scenarios
        (101.00, 1.00, 0.52),
        (112.00, 1.10, 0.54),
        (121.55, 1.22, 0.56),
        # Shot 17: "线上竞价" comparison turn
        (161.10, 1.12, 0.54),
    ]:
        add_stereo(sfx_l, sfx_r, warm_bops[pt], t_b, gain * 0.88, gain)

    # H. Warm Positive Bell Chimes on Key Takeaways
    for t_c, clip, gain in [
        (38.56, chime_warm, 0.46),    # Shot 06: "真实意向买家"
        (144.50, chime_warm, 0.52),   # Shot 15: "价格被竞争推上去!"
        (168.70, chime_warm, 0.48),   # Shot 17: "业主隐私依然受保护"
        (179.93, chime_finale, 0.44), # Shot 18: golden closing subtitle "守住它的价值"
    ]:
        add_stereo(sfx_l, sfx_r, clip, t_c, gain)

    # I. Real Mechanical Typewriter Keystrokes (302 exact events, subtly right-panned to match right-side text)
    rng = np.random.default_rng(2026)
    for i, t_k in enumerate(typewriter_events):
        clip = key_pool[(i * 5 + int(rng.integers(0, 3))) % len(key_pool)]
        vel = float(rng.uniform(0.27, 0.37))
        # Subtle right-side spatial placement (typewriter column sits on right half of 9:16 frame)
        add_stereo(sfx_l, sfx_r, clip, t_k, vel * 0.78, vel * 1.00)

    # Gentle safety soft-clip / limiter ceiling so peaks stay clean
    sfx_l = np.tanh(sfx_l * 1.05) / 1.05
    sfx_r = np.tanh(sfx_r * 1.05) / 1.05
    return sfx_l, sfx_r


def save_wav(path, l, r):
    stereo = np.stack([l, r], axis=1)
    stereo = np.clip(stereo, -0.98, 0.98)
    pcm = (stereo * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


if __name__ == "__main__":
    events_path = os.path.join(OUT_DIR, "typewriter_times.txt")
    backup_events_path = os.path.join(SFX_DIR, "typewriter_times.txt")
    if os.path.exists(events_path):
        with open(events_path) as f:
            tw_times = [float(x.strip()) for x in f if x.strip()]
        # Keep a local backup in sfx/ for portability
        if not os.path.exists(backup_events_path):
            with open(backup_events_path, "w") as bf:
                for t in tw_times:
                    bf.write(f"{t:.4f}\n")
    elif os.path.exists(backup_events_path):
        with open(backup_events_path) as f:
            tw_times = [float(x.strip()) for x in f if x.strip()]
    else:
        tw_times = []
        for s0, s1 in [(25.5, 39.2), (51.8, 79.8), (101.0, 126.0), (131.0, 148.5), (155.4, 172.5)]:
            t = s0
            while t < s1:
                tw_times.append(t)
                t += 0.14

    bgm_l, bgm_r = build_bgm()
    sfx_l, sfx_r = build_sfx(tw_times)
    save_wav(os.path.join(OUT_DIR, "bgm.wav"), bgm_l, bgm_r)
    save_wav(os.path.join(OUT_DIR, "sfx.wav"), sfx_l, sfx_r)

    pk_sfx = max(float(np.max(np.abs(sfx_l))), float(np.max(np.abs(sfx_r))))
    rms_sfx = float(np.sqrt(np.mean(0.5 * (sfx_l ** 2 + sfx_r ** 2))))
    print(
        f"Saved bgm.wav and upgraded real-SFX sfx.wav ({len(tw_times)} typewriter clicks, "
        f"SFX peak={20*np.log10(pk_sfx+1e-9):.1f}dBFS, mean RMS={20*np.log10(rms_sfx+1e-9):.1f}dBFS)"
    )
