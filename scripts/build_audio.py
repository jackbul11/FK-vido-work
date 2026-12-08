import os
import math
import wave
import numpy as np

SR = 44100
DURATION = 181.6
N = int(SR * DURATION)

OUT_DIR = r"C:\Users\chenc\.gemini\antigravity-cli\brain\34ab1cc1-fc0d-46b2-a260-c43d99cc1fe5\scratch\audio"
os.makedirs(OUT_DIR, exist_ok=True)


def lowpass_1pole(x, cutoff_hz):
    # Simple fast IIR low-pass filter using numpy vectorized chunk/loop? Use FFT filter for speed & zero phase!
    freqs = np.fft.rfftfreq(len(x), 1.0 / SR)
    X = np.fft.rfft(x)
    # Smooth 2nd-order Butterworth-like rolloff
    H = 1.0 / np.sqrt(1.0 + (freqs / cutoff_hz) ** 4)
    return np.fft.irfft(X * H, n=len(x))


def bandpass_fft(x, f_lo, f_hi):
    freqs = np.fft.rfftfreq(len(x), 1.0 / SR)
    X = np.fft.rfft(x)
    H_lo = 1.0 / np.sqrt(1.0 + (f_lo / np.maximum(freqs, 1.0)) ** 4)
    H_hi = 1.0 / np.sqrt(1.0 + (freqs / f_hi) ** 4)
    return np.fft.irfft(X * H_lo * H_hi, n=len(x))


def midi_to_hz(m):
    return 440.0 * (2.0 ** ((m - 69) / 12.0))


def synth_epiano_note(freq, dur, vel=0.5):
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    # Warm Rhodes-style electric piano: fundamental + gentle 2nd + soft bell tine
    attack = np.minimum(1.0, t / 0.012)
    decay = np.exp(-t * 1.45)
    tine_decay = np.exp(-t * 14.0)
    sig = (
        1.00 * np.sin(2 * np.pi * freq * t)
        + 0.28 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 2.6)
        + 0.09 * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t * 4.2)
        + 0.06 * np.sin(2 * np.pi * freq * 7.0 * t) * tine_decay
    )
    # Release fade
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
    # Smooth pitch sweep 125Hz -> 48Hz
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


def synth_boom(dur=0.75):
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    phase = 2 * np.pi * (38.0 * t + (85.0 / 12.0) * (1.0 - np.exp(-12.0 * t)))
    env = np.exp(-t * 4.8) * np.minimum(1.0, t / 0.006)
    rng = np.random.default_rng(101)
    thump = lowpass_1pole(rng.standard_normal(n), 280) * np.exp(-t * 22.0) * 0.7
    return (np.sin(phase) * env * 0.85 + thump) * 0.75


def synth_whoosh(dur=0.38):
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(202)
    noise = rng.standard_normal(n)
    env = np.sin(np.pi * t / dur) ** 1.8
    # Mid-warm air swoosh
    w1 = bandpass_fft(noise, 350, 2600) * env
    return w1 * 0.38


def synth_typeclick(seed=1):
    dur = 0.022
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    rng = np.random.default_rng(seed)
    noise = bandpass_fft(rng.standard_normal(n), 1800, 6800)
    env = np.exp(-t * 240.0) * np.minimum(1.0, t / 0.0008)
    wood = np.sin(2 * np.pi * (900 + (seed % 5) * 90) * t) * np.exp(-t * 190.0) * 0.35
    return (noise * env * 0.9 + wood) * 0.32


def synth_ding(freq=1174.66, dur=0.22):
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float64) / SR
    env = np.exp(-t * 14.0) * np.minimum(1.0, t / 0.003)
    sig = (
        0.75 * np.sin(2 * np.pi * freq * t)
        + 0.25 * np.sin(2 * np.pi * freq * 1.5 * t) * np.exp(-t * 22.0)
    )
    return sig * env * 0.26


def add_stereo(buf_l, buf_r, mono_or_pair, start_s, gain_l=1.0, gain_r=1.0):
    idx = int(start_s * SR)
    if idx >= N or idx < 0:
        return
    if isinstance(mono_or_pair, tuple):
        sl, sr = mono_or_pair
    else:
        sl = sr = mono_or_pair
    end = min(N, idx + len(sl))
    ln = end - idx
    if ln > 0:
        buf_l[idx:end] += sl[:ln] * gain_l
        buf_r[idx:end] += sr[:ln] * gain_r


def build_bgm():
    bgm_l = np.zeros(N, dtype=np.float64)
    bgm_r = np.zeros(N, dtype=np.float64)

    bpm = 104.0
    beat = 60.0 / bpm
    bar = 4.0 * beat

    # Main luxury business progression: Am9 -> Fmaj7 -> Cmaj9 -> G6
    prog_main = [
        (45, [57, 60, 64, 67, 71]),  # Am9
        (41, [53, 57, 60, 64, 69]),  # Fmaj7
        (48, [60, 64, 67, 71, 74]),  # Cmaj9
        (43, [55, 59, 62, 64, 67]),  # G6
    ]
    # Emotional sunset finale progression (after 155s): Fmaj7 -> G6 -> Em7 -> Am9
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

        # Tension drop during Shot 03 (00:10.86 - 00:14.33)
        in_tension = (10.5 <= t0 <= 13.8)
        beat_active = (t0 >= 4.2) and (not in_tension) and (t0 < 176.5)

        # Warm stereo pad across the bar
        pad_freqs = [midi_to_hz(m) for m in chord_ms[:4]]
        pad_vel = 0.20 if is_finale else 0.13
        add_stereo(bgm_l, bgm_r, synth_pad_chord(pad_freqs, bar + 0.15, vel=pad_vel), t0)

        # Electric piano rhythmic arpeggio / chord hits
        if not in_tension:
            # Beat 1 warm rolled chord
            for i, m in enumerate(chord_ms):
                note = synth_epiano_note(midi_to_hz(m), beat * 2.1, vel=0.14)
                pan = 0.35 + 0.30 * (i / max(1, len(chord_ms) - 1))
                add_stereo(bgm_l, bgm_r, note, t0 + i * 0.018, 1.0 - pan * 0.4, 0.6 + pan * 0.4)
            # Beat 2.5 gentle melodic upper voicing
            mel_note = chord_ms[(b + 2) % len(chord_ms)] + (12 if is_finale else 0)
            add_stereo(bgm_l, bgm_r, synth_epiano_note(midi_to_hz(mel_note), beat * 1.4, vel=0.11), t0 + beat * 2.5, 0.7, 1.0)
            # Beat 3.5 gentle answer note
            ans_note = chord_ms[(b + 4) % len(chord_ms)]
            add_stereo(bgm_l, bgm_r, synth_epiano_note(midi_to_hz(ans_note), beat * 0.9, vel=0.09), t0 + beat * 3.5, 1.0, 0.7)

        # Sub-bass on beat 1 and beat 3
        if t0 >= 2.0 and t0 < 177.5:
            f_root = midi_to_hz(root_m)
            for bt_off, dur_b in [(0.0, beat * 1.8), (beat * 2.5, beat * 1.3)]:
                n_b = int(SR * dur_b)
                tb = np.arange(n_b) / SR
                bs = np.sin(2 * np.pi * f_root * tb) * np.exp(-tb * 1.8) * np.minimum(1.0, tb / 0.015) * 0.24
                add_stereo(bgm_l, bgm_r, bs, t0 + bt_off)

        # Subtle crisp modern drum beat
        if beat_active:
            add_stereo(bgm_l, bgm_r, kick, t0 + 0.0, 0.55, 0.55)
            add_stereo(bgm_l, bgm_r, kick, t0 + beat * 2.5, 0.42, 0.42)
            add_stereo(bgm_l, bgm_r, snap, t0 + beat * 1.0, 0.36, 0.38)
            add_stereo(bgm_l, bgm_r, snap, t0 + beat * 3.0, 0.38, 0.36)
            for k in range(8):
                hh_g = 0.55 if (k % 2 == 0) else 0.32
                add_stereo(bgm_l, bgm_r, hh_cache[k % 4], t0 + k * beat * 0.5, hh_g * 0.85, hh_g * 1.0)

    # Gentle master warm LP at 9.5kHz so BGM never clashes with vocal sibilance
    bgm_l = lowpass_1pole(bgm_l, 9500)
    bgm_r = lowpass_1pole(bgm_r, 9500)

    # Global fade in (0-2.5s) and fade out (177.5-181.5s)
    t_all = np.arange(N) / SR
    fade_in = np.clip(t_all / 2.5, 0.0, 1.0)
    fade_out = np.clip((181.5 - t_all) / 3.8, 0.0, 1.0)
    env = fade_in * fade_out
    bgm_l *= env
    bgm_r *= env

    # Normalize BGM gently
    peak = max(np.max(np.abs(bgm_l)), np.max(np.abs(bgm_r)), 1e-6)
    bgm_l = bgm_l / peak * 0.65
    bgm_r = bgm_r / peak * 0.65
    return bgm_l, bgm_r


def build_sfx(typewriter_events):
    sfx_l = np.zeros(N, dtype=np.float64)
    sfx_r = np.zeros(N, dtype=np.float64)

    boom = synth_boom()
    whoosh = synth_whoosh()

    # Major Boom/Hit moments
    for t_hit, gain in [
        (10.86, 0.95),  # Shot 03 "全公开？没隐私？"
        (19.46, 0.72),  # Shot 05 "竞价过程公开"
        (22.90, 0.80),  # Shot 05 "≠ 隐私暴露"
        (126.76, 0.82), # Shot 14 "阿里商拍 业主自愿委托 不是法拍"
    ]:
        add_stereo(sfx_l, sfx_r, boom, t_hit, gain, gain)

    # Whoosh transitions
    for t_w, gain in [
        (14.30, 0.55),
        (25.35, 0.50),
        (39.90, 0.45),
        (51.60, 0.50),
        (86.85, 0.55),
        (97.30, 0.50),
        (100.80, 0.50),
        (111.85, 0.42),
        (121.45, 0.42),
        (130.85, 0.50),
        (149.05, 0.45),
        (155.20, 0.55),
        (173.10, 0.45),
    ]:
        add_stereo(sfx_l, sfx_r, whoosh, t_w, gain, gain)

    # Glass-card Pop / Numbered Point Dings
    for t_d, f_d, gain in [
        # Shot 09 numbered points
        (51.70, 1046.5, 0.55),
        (56.60, 1174.7, 0.55),
        (63.60, 1318.5, 0.60),
        # Shot 11 cyan glass card 4 bullets
        (87.00, 1046.5, 0.65),
        (89.73, 1174.7, 0.65),
        (91.50, 1318.5, 0.65),
        (96.06, 1568.0, 0.70),
        # Shot 13 3 scenarios
        (100.90, 1046.5, 0.55),
        (112.00, 1174.7, 0.55),
        (121.53, 1318.5, 0.55),
        # Shot 15 highlight
        (144.50, 1318.5, 0.60),
        # Shot 17 sunset comparison highlights
        (161.10, 1174.7, 0.50),
        (168.66, 1318.5, 0.55),
    ]:
        add_stereo(sfx_l, sfx_r, synth_ding(f_d), t_d, gain, gain)

    # Mechanical typewriter keyclicks synced to typewriter text reveals
    click_cache = [synth_typeclick(seed=100 + i) for i in range(12)]
    for i, t_c in enumerate(typewriter_events):
        add_stereo(sfx_l, sfx_r, click_cache[i % len(click_cache)], t_c, 0.42, 0.42)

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
    # Import exact typewriter click schedule from shared timeline config if present, else generate default
    events_path = os.path.join(OUT_DIR, "typewriter_times.txt")
    tw_times = []
    if os.path.exists(events_path):
        with open(events_path) as f:
            tw_times = [float(x.strip()) for x in f if x.strip()]
    else:
        # Fallback schedule covering the 5 PiP typewriter blocks
        for s0, s1 in [(25.5, 39.2), (51.8, 79.8), (101.0, 126.0), (131.0, 148.5), (155.4, 172.5)]:
            t = s0
            while t < s1:
                tw_times.append(t)
                t += 0.14

    bgm_l, bgm_r = build_bgm()
    sfx_l, sfx_r = build_sfx(tw_times)
    save_wav(os.path.join(OUT_DIR, "bgm.wav"), bgm_l, bgm_r)
    save_wav(os.path.join(OUT_DIR, "sfx.wav"), sfx_l, sfx_r)
    print(f"Saved bgm.wav and sfx.wav ({len(tw_times)} typewriter clicks)")
