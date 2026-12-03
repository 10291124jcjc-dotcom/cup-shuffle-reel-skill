import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import wave
import numpy as np


def verify_cup_reel(mp4_path):
    errors = []
    warnings = []

    if not os.path.exists(mp4_path):
        print(f"FAIL: File not found: {mp4_path}")
        return 1

    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", mp4_path
    ], text=True))

    vstream = next((s for s in probe["streams"] if s["codec_type"] == "video"), None)
    astream = next((s for s in probe["streams"] if s["codec_type"] == "audio"), None)
    dur = float(probe["format"]["duration"])

    if not vstream:
        errors.append("Missing video stream.")
    else:
        w, h = int(vstream["width"]), int(vstream["height"])
        codec, pix_fmt = vstream.get("codec_name"), vstream.get("pix_fmt")
        rfr = vstream.get("r_frame_rate", "0/1")
        num, den = [float(x) for x in rfr.split("/")]
        fps = num / max(den, 1.0)
        if (w, h) != (1080, 1920):
            errors.append(f"Expected 1080x1920 vertical video, got {w}x{h}.")
        if codec != "h264" or pix_fmt != "yuv420p":
            errors.append(f"Requires h264/yuv420p for IG/Shorts/X compatibility, got {codec}/{pix_fmt}.")
        if fps < 59.0:
            warnings.append(f"Expected 60fps for crisp fast cup motion, got {fps:.1f}fps.")
        if not (18.0 <= dur <= 38.0):
            warnings.append(f"Duration {dur:.1f}s outside sweet spot (24-32s).")

    if not astream:
        errors.append("Missing audio stream.")
    elif astream.get("codec_name") != "aac":
        errors.append(f"Expected AAC audio, got {astream.get('codec_name')}.")

    with tempfile.TemporaryDirectory() as tmp:
        wav_p = os.path.join(tmp, "aud.wav")
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error", "-i", mp4_path,
            "-vn", "-ac", "1", "-ar", "44100", "-acodec", "pcm_s16le", wav_p
        ], check=True)
        with wave.open(wav_p, "rb") as wf:
            aud = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        rms_db = 20.0 * math.log10(float(np.sqrt(np.mean(aud ** 2))) + 1e-12)
        peak_db = 20.0 * math.log10(float(np.max(np.abs(aud))) + 1e-12)
        if not (-23.0 <= rms_db <= -11.0):
            warnings.append(f"Audio RMS {rms_db:.1f} dBFS outside target range (-22 to -12 dBFS).")
        if peak_db > -0.2:
            errors.append(f"Audio clipping detected (Peak {peak_db:.2f} dBFS).")

    print(f"=== QA VERIFY: {os.path.basename(mp4_path)} ===")
    print(f"  Video: {vstream['width']}x{vstream['height']} {vstream['codec_name']}/{vstream['pix_fmt']} @ {vstream['r_frame_rate']} | Dur={dur:.2f}s")
    print(f"  Audio: {astream['codec_name']} {astream['sample_rate']}Hz {astream['channels']}ch | RMS={rms_db:.1f} dBFS | Peak={peak_db:.1f} dBFS")
    for w_msg in warnings:
        print(f"  WARN: {w_msg}")
    for e_msg in errors:
        print(f"  ERROR: {e_msg}")

    if errors:
        print("RESULT: FAILED")
        return 1
    print("RESULT: PASSED (0 errors)")
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mp4", help="Path to rendered 1080x1920 60fps MP4")
    sys.exit(verify_cup_reel(p.parse_args().mp4))
