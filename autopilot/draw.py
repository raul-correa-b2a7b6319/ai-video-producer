"""Drawing helpers. Text and cards are drawn once into sprites and then pasted, which keeps rendering fast."""
import math
import os
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
GREEN, GREEN_D, NAVY, INK = (16, 185, 129), (5, 150, 105), (9, 15, 28), (15, 23, 42)
WHITE, MUTED, RED, AMBER, PAPER = (255, 255, 255), (160, 174, 192), (248, 113, 113), (251, 191, 36), (244, 247, 251)
CARD = (22, 32, 50)

_DIRS = [os.environ.get("AUTOPILOT_FONTS", ""), "/usr/share/fonts/opentype/inter",
         os.path.expanduser("~/Library/Fonts"), "/Library/Fonts", os.path.join(os.path.dirname(__file__), "..", "assets", "fonts")]
_FILES = {"black": "InterDisplay-Black.otf", "bold": "InterDisplay-Bold.otf", "semi": "Inter-SemiBold.otf"}


@lru_cache(None)
def font(weight, size):
    for d in _DIRS:
        p = os.path.join(d, _FILES[weight])
        if d and os.path.exists(p):
            return ImageFont.truetype(p, size)
    raise FileNotFoundError("Inter font not found. Install it (free, rsms.me/inter) or set AUTOPILOT_FONTS to its folder.")


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(t):
    return 1 - (1 - clamp(t)) ** 3


def back(t):
    t = clamp(t) - 1
    return 1 + 2.4 * t ** 3 + 1.4 * t ** 2


def inout(t):
    t = clamp(t)
    return 3 * t * t - 2 * t ** 3


# ---------- sprites ----------
@lru_cache(512)
def text_sprite(txt, weight, size, color, stroke=0):
    f = font(weight, size)
    x0, y0, x1, y1 = f.getbbox(txt, stroke_width=stroke)
    im = Image.new("RGBA", (max(1, x1 - x0 + 4), int(size * 1.3) + stroke * 2), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((2 - x0, stroke), txt, font=f, fill=color, stroke_width=stroke, stroke_fill=(0, 0, 0))
    return im


def paste(img, sp, x, y, alpha=1.0, scale=1.0, anchor="lt"):
    """Paste sprite; anchor c = centre on (x, y), t = top centre."""
    if alpha <= 0.01 or scale <= 0.02:
        return
    if abs(scale - 1) > 0.004:
        sp = sp.resize((max(1, int(sp.width * scale)), max(1, int(sp.height * scale))), Image.BILINEAR)
    if anchor == "c":
        x, y = x - sp.width / 2, y - sp.height / 2
    elif anchor == "t":
        x = x - sp.width / 2
    m = sp.getchannel("A")
    if alpha < 0.995:
        m = m.point(lambda v: int(v * alpha))
    img.paste(sp, (int(x), int(y)), m)


def text(img, txt, x, y, size, weight="black", color=WHITE, alpha=1.0, scale=1.0, anchor="t"):
    paste(img, text_sprite(txt, weight, size, color), x, y, alpha, scale, anchor)


def fit(txt, weight, size, max_w):
    while size > 24 and font(weight, size).getlength(txt) > max_w:
        size -= 2
    return size


def wrap(txt, weight, size, max_w):
    f, lines, cur = font(weight, size), [], ""
    for w in txt.split():
        t = (cur + " " + w).strip()
        if cur and f.getlength(t.replace("*", "")) > max_w:
            lines.append(cur)
            cur = w
        else:
            cur = t
    lines += [cur] if cur else []
    if len(lines) > 1 and len(lines[-1].split()) == 1 and len(lines[-1].strip("*")) < 6 and len(lines[-2].split()) > 1:
        a = lines[-2].split()                            # don't leave one short word alone on the last line
        lines[-2:] = [" ".join(a[:-1]), a[-1] + " " + lines[-1]]
    return lines


def headline(img, txt, y, t, size=100, max_w=930, color=WHITE, hl=GREEN):
    """Big centred words that pop in one after another; *word* is highlighted."""
    f, sp, i = font("black", size), font("black", size).getlength(" "), 0
    for line in wrap(txt, "black", size, max_w):
        ws = line.split()
        wid = [f.getlength(w.replace("*", "")) for w in ws]
        x = (W - sum(wid) - sp * (len(ws) - 1)) / 2
        for w, ww in zip(ws, wid):
            p = clamp((t - i * 0.045) / 0.18)
            if p > 0:
                text(img, w.replace("*", ""), x - 2, y + (1 - back(p)) * 34, size, color=hl if "*" in w else color,
                     alpha=clamp(p * 1.8), anchor="lt")
            x += ww + sp
            i += 1
        y += int(size * 1.1)
    return y


@lru_cache(128)
def box_sprite(w, h, r, fill, outline=None, ow=0, shadow=0):
    s = shadow
    im = Image.new("RGBA", (w + 2 * s, h + 2 * s), (0, 0, 0, 0))
    if s:
        sh = Image.new("L", im.size, 0)
        ImageDraw.Draw(sh).rounded_rectangle((s, s + s // 3, s + w, s + h + s // 3), r, fill=130)
        im.putalpha(sh.filter(ImageFilter.GaussianBlur(s / 2.4)))
    ImageDraw.Draw(im).rounded_rectangle((s, s, s + w - 1, s + h - 1), r, fill=fill, outline=outline, width=ow)
    return im


def box(img, x, y, w, h, r=36, fill=CARD, outline=None, ow=0, shadow=0, alpha=1.0, scale=1.0):
    sp = box_sprite(int(w), int(h), r, fill, outline, ow, shadow)
    paste(img, sp, x + w / 2, y + h / 2, alpha, scale, "c")


def pill(img, txt, y, t, size=50, fill=GREEN, color=NAVY):
    p = back(t / 0.25)
    if t <= 0:
        return
    w = int(font("black", size).getlength(txt)) + 72
    sp = _pill(txt, size, fill, color, w)
    paste(img, sp, W / 2, y + sp.height / 2, clamp(t / 0.12), 0.6 + 0.4 * p, "c")


@lru_cache(64)
def _pill(txt, size, fill, color, w):
    h = int(size * 1.62)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w - 1, h - 1), h // 2, fill=fill)
    im.alpha_composite(text_sprite(txt, "black", size, color), (34, int(size * 0.24)))
    return im


# ---------- background ----------
@lru_cache(1)
def _bg():
    g = np.zeros((H, W, 3), np.float32) + np.array(NAVY, np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    for cx, cy, r, a in ((120, 120, 760, 0.17), (1000, 1750, 700, 0.10)):
        k = np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * (r / 2) ** 2)))[..., None] * a
        g = g * (1 - k) + np.array(GREEN, np.float32) * k
    return Image.fromarray(g.clip(0, 255).astype(np.uint8))


@lru_cache(1)
def _stripes():
    im = Image.new("RGBA", (W + 1000, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for rep in (-1000, 0, 1000, 2000):
        for i, (a, w) in enumerate([(24, 120), (16, 70), (30, 160), (12, 50), (20, 110)]):
            x = rep + i * 190
            d.polygon([(x, H), (x + w, H), (x + w + 900, 0), (x + 900, 0)], fill=GREEN + (a,))
    return im


def background(t):
    im = _bg().copy()
    s = int(t * 36) % 1000
    st = _stripes().crop((s, 0, s + W, H))
    im.paste(st, (0, 0), st.getchannel("A"))
    return im


# ---------- screenshots ----------
@lru_cache(64)
def phone_sprite(path, crop, width, radius=44):
    src = Image.open(path).convert("RGB")
    if crop:
        src = src.crop(crop)
    s = width / src.width
    inner = src.resize((width, int(src.height * s)), Image.LANCZOS).filter(ImageFilter.UnsharpMask(1.6, 70, 2))
    b, sh = 14, 50
    fw, fh = inner.width + 2 * b, inner.height + 2 * b
    im = box_sprite(fw, fh, radius + b, (30, 38, 54), None, 0, sh).copy()
    m = Image.new("L", inner.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, inner.width - 1, inner.height - 1), radius, fill=255)
    im.paste(inner, (sh + b, sh + b), m)
    return im, s, sh + b


def screen(img, path, crop, cx, top, width, alpha=1.0):
    """Returns a function that maps screenshot pixels to video pixels."""
    sp, s, off = phone_sprite(path, tuple(crop) if crop else None, int(width))
    x = cx - sp.width / 2
    paste(img, sp, x, top - off, alpha)
    ox, oy = (crop[0], crop[1]) if crop else (0, 0)
    return lambda px, py: (x + off + (px - ox) * s, top + (py - oy) * s)


def ring(img, x0, y0, x1, y1, t, color=GREEN, label=None):
    p = ease(t / 0.28)
    if t <= 0:
        return
    g = 12 + (1 - p) * 60 + math.sin(t * 6) * 3
    w, h = int(x1 - x0 + 2 * g), int(y1 - y0 + 2 * g)
    paste(img, box_sprite(w, h, 26, (0, 0, 0, 0), color, 9), (x0 + x1) / 2, (y0 + y1) / 2, p, 1, "c")
    if label:
        pill(img, label, y1 + g + 22, t - 0.18, 44)


def tap(img, x, y, t):
    if 0 <= t <= 0.6:
        p, r = t / 0.6, int(34 + 80 * ease(t / 0.6))
        paste(img, box_sprite(2 * r, 2 * r, r, (0, 0, 0, 0), (255, 255, 255), 8), x, y, 1 - p, 1, "c")
        paste(img, box_sprite(60, 60, 30, (255, 255, 255)), x, y, 0.75 * (1 - p), 1, "c")
