"""Look at the finished file itself and refuse one that a platform would reject or that looks or sounds broken."""
import json
import re
import subprocess


def _run(*a):
    r = subprocess.run(a, capture_output=True, text=True)
    return r.stdout + r.stderr


def check_file(path):
    """-> (facts, problems)"""
    d = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path], capture_output=True, text=True).stdout)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    sec = float(d["format"]["duration"])
    log = _run("ffmpeg", "-hide_banner", "-i", path, "-vf", "scale=270:-1,blackdetect=d=0.2:pix_th=0.05,freezedetect=n=0.0001:d=1.5",
               "-af", "silencedetect=n=-45dB:d=0.7,ebur128=peak=true", "-f", "null", "-")
    loud = re.findall(r"I:\s+(-?[\d.]+) LUFS", log)
    peak = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", log)
    f = {"size": f"{v['width']}x{v['height']}", "fps": v["r_frame_rate"], "seconds": round(sec, 1), "MB": round(int(d["format"]["size"]) / 1e6, 1),
         "video": v["codec_name"], "audio": a and f"{a['codec_name']} {a['sample_rate']} Hz {a['channels']}ch",
         "loudness": float(loud[-1]) if loud else None, "peak": float(peak[-1]) if peak else None}
    bad = []
    if f["size"] != "1080x1920":
        bad.append(f"size is {f['size']}")
    if not 8 <= sec <= 45:
        bad.append(f"{sec:.0f} seconds long; aim for 8 to 45")
    if f["fps"] != "30/1" or v["codec_name"] != "h264" or v["pix_fmt"] != "yuv420p":
        bad.append("wrong video format")
    if not a or a["channels"] != 2:
        bad.append("no stereo sound")
    if f["loudness"] is None or not -17 <= f["loudness"] <= -12:
        bad.append(f"loudness is {f['loudness']}")
    if f["peak"] is not None and f["peak"] > -0.5:
        bad.append(f"sound peaks at {f['peak']} dB and may crackle")
    for name, k in (("black screen", "black_start"), ("frozen picture", "freeze_start"), ("silent gap", "silence_start")):
        for m in re.findall(rf"{k}:\s*([\d.]+)", log):
            if float(m) < sec - 1.0:
                bad.append(f"{name} at {float(m):.1f}s")
    return f, bad
