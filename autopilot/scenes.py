"""One function per kind of shot. Each gets (img, t = seconds into the shot, d = shot length, params)."""
import os

from . import brand
from .draw import *  # noqa: F401,F403

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")


def money(v):
    return f"${v:,.0f}"


def s_hidden_buy(img, t, d, p):
    """Opening shot: money counts up over a card whose company name is blacked out."""
    headline(img, p["head"], 190, t + 0.5, 92)
    k = 0.35 + 0.65 * ease(t / min(1.5, d * 0.6))        # not from $0: the first frame is often the thumbnail
    y0 = 640
    box(img, 90, y0, 900, 520, 48, PAPER, shadow=50)
    text(img, "SEC FORM 4", 140, y0 + 40, 38, "black", MUTED, anchor="lt")
    sold = p.get("side") == "sold"
    _buy_tag(img, 800, y0 + 34, "SALE" if sold else "BUY", sold)
    text(img, "COMPANY", 140, y0 + 124, 30, "bold", MUTED, anchor="lt")
    if p.get("company"):
        text(img, p["company"], 138, y0 + 162, 72, "black", INK, anchor="lt")
    else:                                             # name blacked out, only the kind of company shows
        w = int(font("bold", 36).getlength(p["category"])) + 50
        box(img, 140, y0 + 166, max(560, w), 72, 12, INK)
        text(img, p["category"], 165, y0 + 180, 36, "bold", (203, 213, 225), anchor="lt", alpha=clamp((t - 0.35) / 0.3))
    text(img, "AMOUNT", 140, y0 + 282, 30, "bold", MUTED, anchor="lt")
    amt = money(p["value"] * k)
    size = fit(money(p["value"]), "black", 128, 780)
    text(img, amt, W / 2, y0 + 320, size, "black", (220, 38, 38) if sold else GREEN_D, scale=1 + 0.05 * max(0, 1 - abs(t - 1.5) * 5))


def _buy_tag(img, x, y, label, sold):
    box(img, x, y, 142, 60, 30, (254, 226, 226) if sold else (209, 250, 229))
    text(img, label, x + 71, y + 8, 36, "black", (220, 38, 38) if sold else GREEN_D)


def s_days(img, t, d, p):
    """Calendar tiles, one per purchase day."""
    headline(img, p["head"], 200, t + 0.3, 100)
    days = p["days"]
    n = len(days)
    for i, (mon, day, amt) in enumerate(days):
        tt = t - 0.12 - i * min(0.5, d * 0.25)
        q = back(tt / 0.28)
        if tt <= 0:
            continue
        w, gap = 420, 60
        x = W / 2 + (i - (n - 1) / 2) * (w + gap)
        y = 860
        box(img, x - w / 2, y - 270, w, 540, 44, PAPER, shadow=50, scale=0.7 + 0.3 * q, alpha=clamp(tt / 0.1))
        if q > 0.3:
            box(img, x - w / 2, y - 270, w, 120, 44, RED)
            box(img, x - w / 2, y - 200, w, 50, 0, RED)
            text(img, mon.upper(), x, y - 252, 60, "black", WHITE)
            text(img, str(day), x, y - 160, 200, "black", INK)
            text(img, amt, x, y + 120, 76, "black", GREEN_D)


def s_price(img, t, d, p):
    headline(img, p["head"], 220, t + 0.3, 92)
    q = back(t / 0.3)
    box(img, 190, 640, 700, 420, 60, PAPER, shadow=50, scale=0.7 + 0.3 * q)
    if q > 0.3:
        text(img, p["price"], W / 2, 690, 210, "black", INK)
        text(img, p["sub"], W / 2, 940, 46, "bold", (100, 116, 139))


def s_big(img, t, d, p):
    """One line, huge."""
    n = len(wrap(p["text"], "black", p.get("size", 150), 950))
    headline(img, p["text"], 720 - n * 82, t + 0.05, p.get("size", 150), 950)
    if p.get("sub"):
        pill(img, p["sub"], 1010, t - 0.35, 50)


def s_buyer(img, t, d, p):
    """Name card for whoever filed."""
    q = ease(t / 0.3)
    x = 90 - (1 - q) * 900
    box(img, x, 420, 900, 640, 52, PAPER, shadow=50)
    box(img, x + 60, 480, 180, 180, 90, NAVY)
    text(img, p["initials"], x + 150, 522, 80, "black", GREEN)
    text(img, "WHO FILED", x + 280, 494, 34, "bold", MUTED, anchor="lt")
    text(img, p["name"], x + 278, 540, fit(p["name"], "black", 78, 580), "black", INK, anchor="lt")
    for i, (k, v) in enumerate(p["rows"]):
        a = clamp((t - 0.45 - i * 0.35) / 0.25)
        y = 740 + i * 150
        text(img, k.upper(), x + 60, y, 32, "bold", MUTED, anchor="lt", alpha=a)
        text(img, v, x + 60 + (1 - a) * 40, y + 38, fit(v, "black", 60, 790), "black", INK, anchor="lt", alpha=a)


def s_reveal(img, t, d, p):
    """The blacked-out name flips to the real one, at the moment the voice says it."""
    at = p.get("at", 0.12)
    flip = clamp((t - at) / 0.3)
    headline(img, p["head"], 260, t + 0.5, 96)
    sq = abs(1 - 2 * flip)
    w, h = 900, max(8, int(380 * max(0.03, sq)))
    front = flip < 0.5
    box(img, 90, 800 - h / 2, w, h, 44 if h > 90 else h // 2, INK if front else GREEN, (51, 65, 85) if front else None, 4 if front else 0)
    if sq > 0.6:
        if front:
            text(img, "?", W / 2, 690, 190, "black", MUTED)
        else:
            n = p["company"]
            text(img, n, W / 2, 690, fit(n, "black", 130, 820), "black", NAVY)
            text(img, p["ticker"], W / 2, 860, 60, "black", (6, 78, 59))
    f = t - at - 0.15
    if 0 < f < 0.15:
        img.paste(WHITE, (0, 0, W, H), Image.new("L", (W, H), int(150 * (1 - f / 0.15))))


def s_filing(img, t, d, p):
    """The filing itself, one row lighting up at a time."""
    headline(img, p["head"], 190, t + 0.4, 88)
    box(img, 90, 460, 900, 700, 40, PAPER, shadow=50)
    text(img, "FORM 4", 140, 500, 60, "black", INK, anchor="lt")
    text(img, "Statement of changes in ownership", 140, 576, 32, "bold", (100, 116, 139), anchor="lt")
    step = max(0.3, (d - 0.5) / len(p["rows"]))
    for i, (k, v) in enumerate(p["rows"]):
        y = 650 + i * 122
        on = t > 0.15 + i * step
        box(img, 130, y, 820, 104, 20, (209, 250, 229) if on else (232, 238, 245))
        text(img, k, 160, y + 32, 34, "bold", (71, 85, 105), anchor="lt")
        s = fit(v, "black", 50, 470)
        w = font("black", s).getlength(v)
        text(img, v, 925 - w, y + 24, s, "black", GREEN_D if on else (148, 163, 184), anchor="lt")


def s_versus(img, t, d, p):
    """Two counters racing: e.g. 45 days vs 2 days."""
    headline(img, p["head"], 190, t + 0.4, 92)
    top = max(r[1] for r in p["rows"])
    for i, (name, val, unit, col) in enumerate(p["rows"]):
        st = p.get("at", [0, 0.45])[i] * d
        q = ease((t - st) / 0.7)
        y = 540 + i * 320
        c = {"red": RED, "green": GREEN}[col]
        text(img, name, 100, y, 54, "black", WHITE, anchor="lt", alpha=clamp((t - st + 0.15) / 0.15))
        box(img, 100, y + 80, 880, 110, 55, (30, 41, 59))
        if q > 0:
            box(img, 100, y + 80, max(110, 880 * val / top * q), 110, 55, c)
            text(img, f"{round(val * q) if val > 9 else val} {unit}", 100, y + 200, 76, "black", c, anchor="lt")


def _img(name):
    return name if os.path.isabs(name) else os.path.join(ASSETS, name)


def s_search(img, t, d, p):
    """A real screen from the site: the search result for this trade, zoomed in."""
    headline(img, p["head"], 190, t + 0.4, 84)
    y = 480 + (1 - ease(t / 0.35)) * 900
    at = screen(img, _img(p["image"]), p.get("crop", [0, 64, 540, 322]), W / 2, y, 960)
    for i, (x0, y0, x1, y1, lab, when) in enumerate(p.get("rings", [])):
        ring(img, *at(x0, y0), *at(x1, y1), t - when * d, label=lab)
    text(img, p.get("note", ""), W / 2, 1080, 38, "bold", MUTED, alpha=clamp((t - 0.35) / 0.2))


def s_split(img, t, d, p):
    """Two people doing opposite things. "show" says how many of the two cards are on screen yet."""
    headline(img, p["head"], 180, t + (0.5 if p.get("part", 1) > 1 else 0.3), 92)
    for i, c in enumerate(p["cards"][:p.get("show", 2)]):
        new = i == p.get("show", 2) - 1
        q = ease(t / 0.3) if new else 1
        col, soft = {"green": (GREEN_D, (209, 250, 229)), "red": ((220, 38, 38), (254, 226, 226)), "blank": ((71, 85, 105), (226, 232, 240))}[c["color"]]
        y = 470 + i * 370 + (1 - q) * 500
        box(img, 90, y, 900, 330, 44, PAPER, shadow=40)
        text(img, c["who"].upper(), 140, y + 40, 36, "bold", (100, 116, 139), anchor="lt")
        text(img, c["name"], 138, y + 84, fit(c["name"], "black", 72, 800), "black", INK, anchor="lt")
        if c.get("does"):
            w = int(font("black", 58).getlength(c["does"])) + 60
            box(img, 140, y + 196, w, 92, 26, soft)
            text(img, c["does"], 170, y + 206, 58, "black", col, anchor="lt")


def s_streak(img, t, d, p):
    """One tile per day in a row, filling up fast."""
    headline(img, p["head"], 180, t + 0.4, 92)
    n, per = p["n"], 8
    done = n * ease(t / max(0.6, d * 0.7))
    for i in range(n):
        x, y = 118 + (i % per) * 107, 640 + (i // per) * 107
        on = i < done
        box(img, x, y, 95, 95, 20, GREEN if on else (30, 41, 59))
        if on:
            text(img, p.get("mark", "BUY"), x + 47, y + 30, 28, "black", NAVY)
    text(img, p["label"].format(n=round(done)), W / 2, 520, 76, "black", GREEN)


def s_caution(img, t, d, p):
    y = headline(img, p["head"], 480, t + 0.25, 128, color=WHITE, hl=AMBER)
    text(img, p["sub"], W / 2, y + 90, fit(p["sub"], "bold", 48, 920), "bold", MUTED, alpha=clamp((t - 0.3) / 0.3))


def s_cta(img, t, d, p):
    f = font("black", 72)
    x = (W - f.getlength(brand.NAME)) / 2
    text(img, brand.PARTS[0], x, 330, 72, "black", WHITE, anchor="lt")
    text(img, brand.PARTS[1], x + f.getlength(brand.PARTS[0]), 330, 72, "black", GREEN, anchor="lt")
    headline(img, p["head"], 480, t + 0.3, 96)
    q = back((t - 0.1) / 0.3)
    if t > 0.1:
        sp = _pill_url()
        paste(img, sp, W / 2, 880, 1, (0.6 + 0.4 * q) * (1 + 0.012 * math.sin(t * 5)), "c")
    text(img, p.get("sub", "Built on public SEC filings"), W / 2, 1000, 46, "bold", MUTED)
    for i, line in enumerate(["Research tool built on public SEC filings.", "Not financial or investment advice."]):
        text(img, line, W / 2, 1500 + i * 44, 32, "semi", MUTED)


@lru_cache(1)
def _pill_url():
    w = int(font("black", 88).getlength(brand.SITE)) + 120
    im = Image.new("RGBA", (w, 152), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle((0, 0, w - 1, 151), 76, fill=GREEN)
    im.alpha_composite(text_sprite(brand.SITE, "black", 88, NAVY), (58, 24))
    return im


SCENES = {k[2:]: v for k, v in list(globals().items()) if k.startswith("s_") and callable(v)}
