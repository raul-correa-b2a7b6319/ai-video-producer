"""Music bed and sound effects, all synthesised here, so there is no licence or copyright claim to worry about."""
import numpy as np

SR = 44100
CHORDS = [[220, 261.63, 329.63], [174.61, 220, 261.63], [130.81, 164.81, 196], [196, 246.94, 293.66]]


def music(dur, bpm=104):
    n = int(dur * SR)
    t, beat, rng = np.arange(n) / SR, 60 / bpm, np.random.default_rng(1)
    L, R = np.zeros(n), np.zeros(n)
    bar = beat * 4
    for i in range(int(dur / bar) + 1):
        a, b = int(i * bar * SR), min(n, int((i + 1) * bar * SR + 0.3 * SR))
        if a >= n:
            break
        x = t[a:b] - i * bar
        e = np.minimum(x / 0.3, 1) * np.minimum((bar + 0.3 - x) / 0.3, 1)
        c = CHORDS[(i // 2) % 4]
        for j, f in enumerate(c):
            s = 0.05 * e * (np.sin(2 * np.pi * f * x) + 0.25 * np.sin(4 * np.pi * f * 1.002 * x))
            L[a:b] += s * (1.25 - j * 0.25)
            R[a:b] += s * (0.75 + j * 0.25)
        s = 0.13 * e * np.sin(np.pi * c[0] * x)
        L[a:b] += s
        R[a:b] += s
    m = np.zeros(n)

    def add(at, s):
        i = int(at * SR)
        if i < n:
            m[i:i + len(s)] += s[:n - i]
    x = np.arange(int(0.35 * SR)) / SR
    kick = 0.5 * np.sin(2 * np.pi * np.cumsum(48 + 90 * np.exp(-x / 0.035)) / SR) * np.exp(-x / 0.11)
    for k in range(int(dur / beat) + 1):
        add(k * beat, kick)
        h = np.arange(int(0.06 * SR)) / SR
        add((k + 0.5) * beat, 0.05 * np.diff(rng.standard_normal(len(h) + 1)) * np.exp(-h / 0.018))
        if k % 2:
            c = np.arange(int(0.2 * SR)) / SR
            add(k * beat, 0.10 * rng.standard_normal(len(c)) * np.exp(-c / 0.045))
    out = np.stack([L + m, R + m], 1)
    out *= np.minimum(t / 0.15, 1)[:, None] * np.minimum((dur - t) / 0.6, 1)[:, None]
    return out / np.abs(out).max() * 0.30


def _whoosh():
    x = np.arange(int(0.22 * SR)) / SR
    z = np.convolve(np.random.default_rng(3).standard_normal(len(x)), np.ones(9) / 9, "same")
    return 0.22 * z * np.sin(np.pi * x / x[-1]) ** 2


def _ding():
    x = np.arange(int(0.6 * SR)) / SR
    return 0.16 * np.exp(-x / 0.16) * (np.sin(2 * np.pi * 1318.5 * x) + 0.5 * np.sin(2 * np.pi * 1975.5 * x))


def _riser(d):
    """Tension: noise and a tone that climb and get louder, then stop dead."""
    x = np.arange(max(1, int(d * SR))) / SR
    q = x / max(d, 1e-6)
    tone = np.sin(2 * np.pi * np.cumsum(180 * 2 ** (2.2 * q)) / SR)
    z = np.diff(np.random.default_rng(5).standard_normal(len(x) + 1))
    return (0.10 * tone + 0.05 * z) * q ** 2


def _boom():
    """A deep hit for the reveal."""
    x = np.arange(int(1.1 * SR)) / SR
    low = np.sin(2 * np.pi * np.cumsum(38 + 70 * np.exp(-x / 0.06)) / SR) * np.exp(-x / 0.32)
    z = np.convolve(np.random.default_rng(6).standard_normal(len(x)), np.ones(25) / 25, "same") * np.exp(-x / 0.05)
    return 0.55 * low + 0.5 * z


def _thud():
    x = np.arange(int(0.4 * SR)) / SR
    return 0.32 * np.sin(2 * np.pi * np.cumsum(55 + 60 * np.exp(-x / 0.03)) / SR) * np.exp(-x / 0.12)


def _pop():
    x = np.arange(int(0.09 * SR)) / SR
    return 0.13 * np.sin(2 * np.pi * np.cumsum(500 + 700 * x / x[-1]) / SR) * np.exp(-x / 0.025)


def _ticks(d):
    y = np.zeros(int(d * SR) + 800)
    x = np.arange(600) / SR
    for k in range(int(d * 14)):
        i = int(k / 14 * SR)
        y[i:i + 600] += 0.10 * np.sin(2 * np.pi * (900 + 25 * k) * x) * np.exp(-x / 0.003)
    return y


def _resample(y, a, b):
    n = int(len(y) * b / a)
    f = np.fft.rfft(y)
    g = np.zeros(n // 2 + 1, complex)
    k = min(len(f), len(g))
    g[:k] = f[:k]
    return np.fft.irfft(g, n) * n / len(y)


def mix(voice, voice_sr, shots, tail=0.0):
    """Voice on top, music dipping under it, with a riser and a hit on the reveal, a thud on the honest line and a pop on each number. Returns stereo at 44.1 kHz."""
    v = _resample(voice, voice_sr, SR)
    dur = len(v) / SR + tail
    n = int(dur * SR)
    v = np.pad(v, (0, max(0, n - len(v))))[:n]
    v = v / (np.abs(v).max() or 1) * 0.85
    env = np.convolve(np.abs(v), np.ones(4410) / 4410, "same")
    duck = 1 - 0.55 * np.clip(env / 0.05, 0, 1)
    for sh in shots:                                     # the music drops out just before the name, so the hit lands in silence
        if sh["scene"] == "reveal":
            hit = sh["start"] + sh["params"].get("at", 0.12) + 0.15
            tt = np.arange(n) / SR
            duck *= 1 - 0.9 * np.clip((tt - hit + 0.45) / 0.08, 0, 1) * np.clip((hit - tt) / 0.02, 0, 1)
    out = music(dur)[:n] * duck[:, None] + v[:, None]

    def add(at, s):
        i = max(0, int(at * SR))
        s = s[:max(0, n - i)]
        out[i:i + len(s)] += s[:, None]
    for i, sh in enumerate(shots):
        if sh["scene"] == "hidden_buy":
            add(sh["start"], _ticks(min(1.5, (sh["end"] - sh["start"]) * 0.6)))
        if sh["scene"] == "reveal":
            at = sh["params"].get("at", 0.12) + 0.15
            add(sh["start"] + at, _boom())
            add(sh["start"] + at, _ding())
            rise = min(1.4, at + 0.6)
            add(sh["start"] + at - rise, _riser(rise))
        elif sh["scene"] == "caution":
            add(sh["start"], _thud())
        elif i:
            for h in sh.get("hits", [])[:3]:
                add(sh["start"] + h, _pop())
        if i and not (sh["scene"] == "versus" and shots[i - 1]["scene"] == "versus"):
            add(sh["start"] - 0.1, _whoosh())
    return (out / max(1, np.abs(out).max())).astype(np.float32)
