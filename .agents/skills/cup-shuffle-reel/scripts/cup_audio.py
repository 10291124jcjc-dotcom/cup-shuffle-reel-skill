import math
import wave
import numpy as np
from scipy.signal import butter, lfilter

SR = 44100


def bandpass(sig, low, high, sr=SR, order=2):
    nyq = 0.5 * sr
    b, a = butter(order, [max(20.0, low) / nyq, min(nyq * 0.94, high) / nyq], btype="band")
    return lfilter(b, a, sig)


def add_tone(buf_l, buf_r, t0, freq, dur, amp=0.35, pan=0.0, harmonic=0.25):
    n_tot = len(buf_l)
    i0 = int(round(t0 * SR))
    if i0 < 0 or i0 >= n_tot:
        return
    ln = min(int(dur * SR), n_tot - i0)
    t = np.arange(ln, dtype=np.float64) / SR
    env = np.minimum(1.0, t / 0.006) * np.exp(-t / (dur * 0.34))
    sig = (np.sin(2.0 * np.pi * freq * t) + harmonic * np.sin(4.0 * np.pi * freq * t)) * env * amp
    gl = math.cos((pan + 1.0) * 0.25 * math.pi)
    gr = math.sin((pan + 1.0) * 0.25 * math.pi)
    buf_l[i0:i0 + ln] += sig * gl
    buf_r[i0:i0 + ln] += sig * gr


def add_slide_whoosh(buf_l, buf_r, t0, dur, pan=0.0, pitch_mul=1.0, rng=None, is_rewind=False):
    """Realistic tabletop cup sliding foley (low woody table slide + crisp air swish)."""
    n_tot = len(buf_l)
    i0 = int(round(t0 * SR))
    if i0 < 0 or i0 >= n_tot:
        return
    ln = min(int(max(0.14, dur * 0.85) * SR), n_tot - i0)
    if ln < 64:
        return
    t = np.arange(ln, dtype=np.float64) / SR
    u = np.linspace(0.0, 1.0, ln)
    # Smooth bell envelope peaking at mid-swap velocity!
    env = (np.sin(np.pi * u) ** 1.35)
    raw = rng.standard_normal(ln)

    # Low wooden table slide friction (95-260 Hz) + mid crisp plastic swish (600-2200 Hz)
    low_slide = bandpass(raw, 85.0 * pitch_mul, 280.0 * pitch_mul, order=2) * 1.45
    mid_swish = bandpass(raw, 550.0 * pitch_mul, 2400.0 * pitch_mul, order=2) * 0.95
    sig = (low_slide + mid_swish) * env * 0.52

    if is_rewind:
        # Subtle reverse tape pitch zip on BACKTRACK moves!
        f_zip = 420.0 + 780.0 * u
        zip_s = np.sin(np.cumsum(2.0 * np.pi * f_zip / SR)) * env * 0.22
        sig += zip_s

    gl = math.cos((pan + 1.0) * 0.25 * math.pi)
    gr = math.sin((pan + 1.0) * 0.25 * math.pi)
    buf_l[i0:i0 + ln] += sig * gl
    buf_r[i0:i0 + ln] += sig * gr


def synthesize_cup_audio(assets, out_wav_path):
    """
    100% Frame-Synced Procedural Arcade & Cup-Foley Audio (44.1 kHz Stereo):
      - Opening reveal sparkle chime + cup-down woody knock
      - 3 · 2 · 1 crisp arcade countdown beeps
      - Per-swap stereo-panned sliding tabletop whooshes (accelerating naturally with swaps!)
      - Special FX (SWITCH teleport zap / BACKTRACK tape rewind)
      - 8 rising-pitch game-show guess timer ticks (1.6 -> 2.4 kHz)
      - Bright major-9th win fanfare chord at final reveal
    """
    duration = assets["duration"]
    n = int(round(duration * SR))
    rng = np.random.default_rng(777)

    mix_l = np.zeros(n, dtype=np.float64)
    mix_r = np.zeros(n, dtype=np.float64)

    # 1. Opening Reveal Sparkle Chime (0.05s) + Cup-Down Woody Knock (1.65s)
    add_tone(mix_l, mix_r, 0.05, 1318.5, 0.55, amp=0.30, pan=-0.15)  # E6
    add_tone(mix_l, mix_r, 0.11, 1568.0, 0.55, amp=0.24, pan=+0.15)  # G6

    # Cup landing knock at reveal_end - 0.12s
    tk = assets["reveal_end"] - 0.12
    ik = int(tk * SR)
    kl = min(int(0.12 * SR), n - ik)
    if kl > 32:
        kt = np.arange(kl) / SR
        knock = np.sin(2.0 * np.pi * (175.0 * np.exp(-kt * 12.0)) * kt) * np.exp(-kt / 0.025) * 0.55
        tap_n = bandpass(rng.standard_normal(kl), 400.0, 1800.0, order=2) * np.exp(-kt / 0.012) * 0.35
        mix_l[ik:ik + kl] += knock + tap_n
        mix_r[ik:ik + kl] += knock + tap_n

    # 2. 3 · 2 · 1 Countdown Beeps
    cs = assets["countdown_start"]
    add_tone(mix_l, mix_r, cs + 0.00, 659.25, 0.22, amp=0.32, harmonic=0.15)  # 3
    add_tone(mix_l, mix_r, cs + 0.43, 659.25, 0.22, amp=0.32, harmonic=0.15)  # 2
    add_tone(mix_l, mix_r, cs + 0.86, 987.77, 0.34, amp=0.38, harmonic=0.20)  # 1 (higher GO tone!)

    # 3. Per-Swap Tabletop Sliding Whooshes + Special Twist FX
    for si, stg in enumerate(assets["stages"]):
        pitch_m = 0.92 if si == 0 else 1.14  # Subtle acoustic separation between Top & Bottom boards!
        for m in stg["schedule"]["moves"]:
            dur_m = m["t1"] - m["t0"]
            if m["kind"] in ("swap", "rewind"):
                pan = (m["slot_a"] - m["slot_b"]) * 0.22
                pan = max(-0.65, min(0.65, pan))
                add_slide_whoosh(mix_l, mix_r, m["t0"], dur_m, pan=pan, pitch_mul=pitch_m, rng=rng, is_rewind=(m["kind"] == "rewind"))
            elif m["kind"] == "switch":
                # Dramatic sparkling teleport jump sweep!
                ix = int(m["t0"] * SR)
                sl = min(int(dur_m * SR), n - ix)
                st_a = np.arange(sl) / SR
                u = st_a / max(dur_m, 0.1)
                f_sw = 420.0 + 1150.0 * np.sin(np.pi * u)
                zap = np.sin(np.cumsum(2.0 * np.pi * f_sw / SR)) * np.sin(np.pi * u) * 0.36
                mix_l[ix:ix + sl] += zap
                mix_r[ix:ix + sl] += zap

    # 4. 4-Second Rising-Pitch Guess Timer Ticks (guess_start -> answer_start)
    gs, ans = assets["guess_start"], assets["answer_start"]
    n_ticks = 8
    for k in range(n_ticks):
        tt = gs + k * ((ans - gs - 0.15) / n_ticks)
        freq_t = 1650.0 + k * 115.0  # Rising tension 1.65 kHz -> 2.45 kHz!
        ix = int(tt * SR)
        tl = min(int(0.06 * SR), n - ix)
        if tl > 32:
            t_a = np.arange(tl) / SR
            tick = np.sin(2.0 * np.pi * freq_t * t_a) * np.exp(-t_a / 0.011) * 0.34
            mix_l[ix:ix + tl] += tick
            mix_r[ix:ix + tl] += tick

    # 5. Triumphant C-Major-9th Win Fanfare Chord at Answer Reveal!
    chord = [(523.25, 0.00, -0.3), (659.25, 0.04, 0.2), (783.99, 0.08, -0.2), (1046.5, 0.12, 0.3), (1318.5, 0.17, 0.0)]
    for cf, off, pan in chord:
        add_tone(mix_l, mix_r, ans + off, cf, 1.55, amp=0.28, pan=pan, harmonic=0.22)

    # Mastering: punchy arcade loudness (-16.5 dBFS RMS, clean soft limiter)
    stereo = np.stack([mix_l, mix_r], axis=1)
    rms_cur = np.sqrt(np.mean(stereo ** 2)) + 1e-12
    target_rms = 10.0 ** (-16.5 / 20.0)
    stereo *= (target_rms / rms_cur)
    stereo = np.tanh(stereo * 1.15) * 0.85

    final_rms = 20.0 * math.log10(float(np.sqrt(np.mean(stereo ** 2))) + 1e-12)
    final_peak = 20.0 * math.log10(float(np.max(np.abs(stereo))) + 1e-12)

    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(out_wav_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    return {"duration": duration, "rms_db": final_rms, "peak_db": final_peak}
