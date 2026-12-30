"""Turn a script into a finished 1080x1920 video: voice, shots, captions, zooms, music, export.

Frames don't depend on each other, so the video is split into chunks and every processor core draws one.
"""
import json
import os
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor

import soundfile as sf

from . import sound
from .draw import *  # noqa: F401,F403
from .scenes import SCENES

CAP_Y, CAP_SIZE = 1290, 92
SPLIT_CAP_Y, FACE_TOP = 962, 1076          # when a person shares the screen: graphics above, captions between, face below


def drama(shots):
    """Mark the moments that get a zoom and a sound: every number, and the instant the hidden name is said."""
    for s in shots:
        s["hits"] = [a - s["start"] for w, a, _ in s["words"] if any(c.isdigit() for c in w)]
        if s["scene"] == "reveal":
            k = next((i + 1 for i, w in enumerate(s["words"][:-1]) if w[0].endswith("?")), 0)
            at = max(0.12, s["words"][k][1] - s["start"] - 0.12)
            s["params"] = {**s["params"], "at": at}
            s["hits"] = [at + 0.15]
    return shots


def zoom(s, lt, d, first):
    """A slow push in, a punch on each cut, a bump on each marked moment. A full-screen face also jumps closer halfway."""
    z = 1 + 0.025 * lt / max(d, 0.1) + (0 if first else 0.07 * (1 - ease(lt / 0.22)))
    big = 0.10 if s["scene"] == "reveal" else 0.045
    z += sum(big * (1 - ease((lt - h) / 0.4)) for h in s.get("hits", []) if 0 <= lt - h < 0.4)
    if s.get("face") and not s["face"]["split"]:
        z += 0.05 * lt / max(d, 0.1) + (0.10 if lt > d * 0.5 else 0)
    return z


def shake(s, lt):
    """The picture rattles for a third of a second when the name lands."""
    if s["scene"] != "reveal" or not s.get("hits"):
        return 0, 0
    q = lt - s["hits"][0]
    k = 16 * (1 - q / 0.35) if 0 <= q < 0.35 else 0
    return k * math.sin(q * 90), k * math.cos(q * 70)


def _chunks(words, max_words=3, max_w=900):
    """Group caption words into short bites that fit on one line."""
    out, cur = [], []
    f = font("black", CAP_SIZE)
    for w in words:
        if cur and (len(cur) >= max_words or f.getlength(" ".join(x[0] for x in cur + [w])) > max_w or cur[-1][0][-1] in ".?!"):
            out.append(cur)
            cur = []
        cur.append(w)
    out += [cur] if cur else []
    for a, b in zip(out, out[1:]):                       # no lonely last word: borrow one from the bite before
        if len(b) == 1 and len(a) > 1 and a[-1][0][-1] not in ".?!,":
            b.insert(0, a.pop())
    return out


def _merge(shots):
    """Two lines over the same kind of shot (the 45 days vs 2 days race) become one continuous shot."""
    out = []
    for s in shots:
        if s["params"].get("part") == 2 and out and out[-1]["scene"] == s["scene"]:
            p = out[-1]
            d = s["end"] - p["start"]
            p["params"] = {**p["params"], "at": [0.0, (s["start"] - p["start"]) / d]}
            p["end"], p["words"] = s["end"], p["words"] + s["words"]
        else:
            out.append(dict(s))
    return out


def frame(shots, caps, t, total):
    i = next((k for k in range(len(shots) - 1, -1, -1) if t >= shots[k]["start"] - 1e-6), 0)
    s = shots[i]
    lt, d = t - s["start"], s["end"] - s["start"]
    split = s.get("face") and s["face"]["split"]
    if s.get("face") and not split:
        img = _person(s, lt)
    else:
        img = background(t)
        SCENES[s["scene"]](img, lt, d, s["params"])
    z = zoom(s, lt, d, i == 0)
    if z > 1.002:
        w, h = W / z, H / z
        dx, dy = shake(s, lt)
        x = clamp((W - w) / 2 + dx, 0, W - w)
        y = clamp((H - h) * (0.36 if s.get("face") and not split else 0.42) + dy, 0, H - h)
        img = img.resize((W, H), Image.BILINEAR, (x, y, x + w, y + h))
    if split:
        img = _both(img, s, lt, d, t)
    elif s.get("face"):                                  # words go on after the zoom, so they never leave the screen
        img.paste((5, 9, 18), (0, 0), _shade())
        if s["params"].get("head"):
            headline(img, s["params"]["head"], 130, lt + 0.4, 76)
    if s["scene"] != "cta":
        c = next((c for c in reversed(caps) if t >= c[0][1]), None)
        if c and t < c[-1][2] + 0.35:
            _caption(img, c, t, SPLIT_CAP_Y if split else CAP_Y)
    ImageDraw.Draw(img).rectangle((0, 0, int(W * t / total), 9), fill=GREEN)
    return img


def _person(s, lt):
    f = s["face"]
    return Image.open(os.path.join(f["folder"], f"{min(f['n'], int(lt * FPS) + 1):05d}.jpg")).convert("RGB")


def _both(scene, s, lt, d, t):
    """The graphics on top, the person below, so the viewer sees both at once."""
    img = background(t)
    k = 0.84
    top = scene.crop((0, 150, W, 1190)).resize((int(W * k), int(1040 * k)), Image.BILINEAR)
    img.paste(top, ((W - top.width) // 2, 100), _soft(top.size))
    face, h = _person(s, lt), H - FACE_TOP
    z = 1.04 + 0.05 * lt / max(d, 0.1)
    w2, h2 = W / z, h / z
    x, y = (W - w2) / 2, 390 + (h - h2) * 0.4
    img.paste(face.resize((W, h), Image.BILINEAR, (x, y, x + w2, y + h2)), (0, FACE_TOP))
    ImageDraw.Draw(img).rectangle((0, FACE_TOP, W, FACE_TOP + 7), fill=GREEN)
    return img


@lru_cache(4)
def _soft(size):
    """Fades the edges of the shrunken graphics into the background."""
    w, h = size
    x = np.minimum(np.arange(w), np.arange(w)[::-1]) / 50
    y = np.minimum(np.arange(h), np.arange(h)[::-1]) / 16
    return Image.fromarray((255 * np.clip(np.minimum(x[None, :], y[:, None]), 0, 1)).astype(np.uint8))


@lru_cache(1)
def _shade():
    """Darkens the top and the caption band so white text stays readable over any room."""
    col = [int(150 * max(0, 1 - y / 620)) if y < 620 else int(110 * max(0, 1 - abs(y - 1340) / 300)) for y in range(H)]
    m = Image.new("L", (1, H))
    m.putdata(col)
    return m.resize((W, H))


def _caption(img, c, t, cap_y):
    f, sp = font("black", CAP_SIZE), 22
    wid = [f.getlength(w[0]) for w in c]
    size = CAP_SIZE
    tot = sum(wid) + sp * (len(c) - 1)
    if tot > 980:
        size = int(CAP_SIZE * 980 / tot)
        wid = [font("black", size).getlength(w[0]) for w in c]
        tot = sum(wid) + sp * (len(c) - 1)
    x = (W - tot) / 2
    pop = back((t - c[0][1]) / 0.12)
    for (w, a, b), ww in zip(c, wid):
        on = a <= t < b or (w is c[-1][0] and t >= b)
        spr = text_sprite(w, "black", size, GREEN if on else WHITE, 9)
        paste(img, spr, x + ww / 2, cap_y + size / 2 + (1 - pop) * 18, 1, 1.05 if on else 1, "c")
        x += ww + sp


def _work(a):
    shots, caps, f0, f1, total, path = a
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-profile:v", "high", "-level", "4.1",
                          "-pix_fmt", "yuv420p", "-threads", "1", path], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        p.stdin.write(frame(shots, caps, f / FPS, total).tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg could not write a video chunk")
    return path


def make(script, out, voice="af_heart", workers=None, speaker=None):
    """Render one script to out (.mp4). Returns the timeline used."""
    if speaker is None:
        from .voice import speak as speaker
    y, shots = speaker(script["lines"], voice) if voice else speaker(script["lines"])
    shots = drama(_merge(shots))
    total = shots[-1]["end"]
    caps = [c for s in shots for c in _chunks(s["words"])]
    workers = workers or os.cpu_count() or 2
    n = round(total * FPS)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        wav = os.path.join(tmp, "a.wav")
        sf.write(wav, sound.mix(y, 24000, shots), sound.SR)
        k = workers * 2                                      # more, smaller chunks keep every core busy to the end
        cuts = [round(i * n / k) for i in range(k + 1)]
        jobs = [(shots, caps, cuts[i], cuts[i + 1], total, os.path.join(tmp, f"{i}.mp4")) for i in range(k)]
        with ProcessPoolExecutor(workers) as ex:
            parts = list(ex.map(_work, jobs))
        lst = os.path.join(tmp, "l.txt")
        with open(lst, "w") as f:
            f.writelines(f"file '{p}'\n" for p in parts)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", wav, "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
                        "-shortest", "-movflags", "+faststart", out], check=True)
    tl = {"id": script["id"], "seconds": round(total, 2), "frames": n,
          "shots": [{"scene": s["scene"], "start": round(s["start"], 2), "end": round(s["end"], 2)} for s in shots]}
    with open(os.path.splitext(out)[0] + ".timeline.json", "w") as f:
        json.dump(tl, f, indent=1)
    return tl
