"""Put a real person in the video. Read the script aloud with a full second of silence between lines, as a voice memo or a
selfie video. The recording is cut into lines at those silences, and the captions, shots and music are fitted to it.
"""
import os
import re
import subprocess

import numpy as np
import soundfile as sf

from . import brand
from .voice import SR

VIDEO = (".mp4", ".mov", ".m4v", ".webm")
FACE_SCENES = ("caution",)          # besides the opening, the lines where the face fills the screen; elsewhere it shares it


def _audio(path, tmp):
    wav = os.path.join(tmp, "person.wav")
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(SR),
                        "-af", "highpass=f=80,afftdn=nf=-30", wav], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"Couldn't read sound from {os.path.basename(path)}")
    return sf.read(wav, dtype="float32")[0]


def split_lines(y, n):
    """Cut the recording at its n-1 longest silences -> [(start, end)] in seconds."""
    hop = int(0.02 * SR)
    e = np.sqrt(np.array([np.mean(y[i:i + hop] ** 2) for i in range(0, len(y) - hop, hop)]) + 1e-12)
    loud = np.percentile(e, 95)
    on = e > max(loud * 0.07, np.percentile(e, 5) * 2.0)
    idx = np.flatnonzero(on)
    if not len(idx):
        raise SystemExit("There's no speech in that recording.")
    gaps = [(b - a, a, b) for a, b in zip(idx, idx[1:]) if (b - a) * 0.02 >= 0.4]
    if len(gaps) < n - 1:
        raise SystemExit(f"I heard {len(gaps) + 1} parts, but the script has {n} lines. Read it again with a full second of silence between lines.")
    cuts = sorted(sorted(gaps, reverse=True)[:n - 1], key=lambda g: g[1])
    edges = [idx[0]] + [x for _, a, b in cuts for x in (a, b)] + [idx[-1]]
    return [(max(0, edges[2 * i] * 0.02 - 0.05), edges[2 * i + 1] * 0.02 + 0.10) for i in range(n)]


def speaker(path, tmp):
    """-> a function with the same shape as voice.speak, using the person's recording."""
    def speak(lines, voice=None):
        y = _audio(path, tmp)
        spans = split_lines(y, len(lines))
        audio, shots, t = [], [], 0.0
        for i, (ln, (a, b)) in enumerate(zip(lines, spans)):
            seg = y[int(a * SR):int(b * SR)]
            gap = int(min(ln["pause"], 0.3 if i < len(lines) - 1 else 0.9) * SR)
            audio += [seg, np.zeros(gap, np.float32)]
            ws = ln["cap"].split()
            w = np.array([len(x) + 2 + (6 if re.search(r"\d", x) else 0) + (4 if x[-1] in ".?!" else 0) for x in ws], float)
            ed = t + 0.05 + (len(seg) / SR - 0.15) * np.concatenate([[0], np.cumsum(w) / w.sum()])
            end = t + (len(seg) + gap) / SR
            sh = {"start": t, "end": end, "scene": ln["scene"], "params": ln["params"],
                  "words": [(x, float(ed[j]), float(ed[j + 1])) for j, x in enumerate(ws)]}
            if path.lower().endswith(VIDEO) and ln["scene"] != "cta":        # the end card stays whole: it carries the disclaimer
                sh["face"] = {**_frames(path, a, end - t, os.path.join(tmp, f"face{i}")), "split": bool(i) and ln["scene"] not in FACE_SCENES}
            shots.append(sh)
            t = end
        return np.concatenate(audio), shots
    return speak


def _frames(path, a, dur, folder):
    os.makedirs(folder)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{a:.3f}", "-t", f"{dur + 0.1:.3f}", "-i", path, "-an", "-vf",
                    "fps=30,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920", "-q:v", "3", os.path.join(folder, "%05d.jpg")], check=True)
    n = len(os.listdir(folder))
    if not n:
        raise SystemExit("Couldn't read pictures from that video.")
    return {"folder": folder, "n": n}


RECORDING_DAY = "RECORDING-DAY.md"      # the README names this file, so don't rename it


def recording_day(batch, day):
    """Every script of the week on one page, for one person in one sitting."""
    secs = sum(sum(len(x["say"].split()) for x in s["lines"]) / 2.4 + len(s["lines"]) for s in batch)
    out = [f"# Recording day: {len(batch)} scripts, week of {day}", "",
           f"Reading them all once takes about {max(1, round(secs / 60))} minutes. With retakes, plan on half an hour.", "",
           "## Before you start", "",
           "1. Pick a quiet room with a window in front of you, not behind you.",
           "2. Prop the phone upright, with your eyes about a third of the way down the picture. Normal 1080p video is fine. A voice memo works too, without your face.",
           "3. Make one recording per script and name it by its number: 1.mov, 2.mov, and so on.",
           "4. Stay silent for a full second between lines. That silence is where the video gets cut.",
           "5. If you slip, start that script again. Keep only the good take.",
           f"6. Say the site as \"{brand.SPOKEN}\".", "",
           "**LOOK UP** marks the lines where your face fills the screen, so look at the lens and play it up: raise an eyebrow, lean in. On the other lines you share the screen with the graphics, so a glance at the page is fine.", "",
           "Don't edit anything. The cuts, zooms, sound effects, music and captions are all added for you.", ""]
    for s in batch:
        out += [f"## {s['n']}. {s['title']}", ""]
        for i, x in enumerate(s["lines"]):
            face = i == 0 or x["scene"] in FACE_SCENES
            out += [f"{i + 1}. {'**LOOK UP** ' if face else ''}{x['cap']}"]
        out += [""]
    out += ["## When you're done", "",
            "Put them in one folder and run: python3 -m autopilot film <this week's folder> <recordings folder>. "
            "Any script without a recording keeps its AI voice.", ""]
    return "\n".join(out)


def read_aloud(script):
    """The page a person reads from."""
    out = [f"# Read this aloud: {script['title']}", "",
           "Film yourself on a phone held upright, or record a voice memo. Leave a full second of silence between lines. "
           "If you slip, start the whole read again.", ""]
    face = [i for i, x in enumerate(script["lines"]) if i == 0 or x["scene"] in FACE_SCENES]
    for i, x in enumerate(script["lines"]):
        out.append(f"{i + 1}. {x['cap']}" + ("  (your face fills the screen here, so look at the lens)" if i in face else ""))
    return "\n".join(out) + "\n"
