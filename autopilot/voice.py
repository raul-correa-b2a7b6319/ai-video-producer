"""Voiceover with Kokoro (free, runs on your own computer), plus the time each caption word should light up."""
import os
import re

import numpy as np

SR = 24000
MODEL_DIR = os.environ.get("AUTOPILOT_TTS", os.path.expanduser("~/tts"))
_k = None


def _model():
    global _k
    if _k is None:
        from kokoro_onnx import Kokoro
        _k = Kokoro(f"{MODEL_DIR}/kokoro-v1.0.onnx", f"{MODEL_DIR}/voices-v1.0.bin")
    return _k


def _trim(y, th=0.008, pad=0.03):
    on = np.flatnonzero(np.abs(y) > th)
    if not len(on):
        return y
    p = int(pad * SR)
    return y[max(0, on[0] - p):on[-1] + p]


def clauses(text):
    return [c for c in re.split(r"(?<=[,.?!])\s+", text.strip()) if c]


def _phonemes(text):
    return _model().tokenizer.phonemize(text, "en-us")


def speak(lines, voice="af_heart", speed=1.12):
    """-> (audio, shots). Each shot: start, end, and caption words with their own start and end."""
    audio, shots, t = [], [], 0.0
    for ln in lines:
        start, words = t, []
        say, cap = clauses(ln["say"]), clauses(ln["cap"])
        spans = []
        for i, c in enumerate(say):
            y, sr = _model().create(_phonemes(c), voice=voice, speed=speed, is_phonemes=True)
            assert sr == SR
            y = _trim(np.asarray(y, np.float32))
            gap = ln["pause"] if i == len(say) - 1 else (0.08 if c.endswith(",") else 0.17)
            audio += [y, np.zeros(int(gap * SR), np.float32)]
            spans.append((t, t + len(y) / SR))
            t += (len(y) + int(gap * SR)) / SR
        if len(cap) != len(say):                      # captions split differently: spread over the whole line
            cap, spans = [" ".join(cap)], [(spans[0][0], spans[-1][1])]
        for c, (a, b) in zip(cap, spans):
            ws = c.split()
            # Longer words take longer to say; figures like $23 are read out in full.
            w = np.array([len(x) + 2 + (6 if re.search(r"\d", x) else 0) for x in ws], float)
            edges = a + (b - a) * np.concatenate([[0], np.cumsum(w) / w.sum()])
            words += [(x, float(edges[j]), float(edges[j + 1])) for j, x in enumerate(ws)]
        shots.append({"start": start, "end": t, "scene": ln["scene"], "params": ln["params"], "words": words})
    return np.concatenate(audio), shots
