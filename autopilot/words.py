"""Numbers as people say them, and back again (the checker needs both directions)."""
import re

ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen "
        "eighteen nineteen").split()
TENS = "zero ten twenty thirty forty fifty sixty seventy eighty ninety".split()
VAL = {w: i for i, w in enumerate(ONES)} | {w: i * 10 for i, w in enumerate(TENS) if i > 1}
SCALE = {"hundred": 100, "thousand": 1000, "million": 1e6, "billion": 1e9}


def say(n):
    n = int(n)
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10])
    if n < 1000:
        return ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + say(n % 100))
    for name, s in (("billion", 10**9), ("million", 10**6), ("thousand", 1000)):
        if n >= s:
            return say(n // s) + " " + name + ("" if n % s == 0 else " " + say(n % s))


def _round(v):
    """Round down to something easy to say: 23,300,000 -> (23, million); 3,402,644 -> (3.4, million)."""
    for name, s in (("billion", 1e9), ("million", 1e6), ("thousand", 1e3)):
        if v >= s:
            x = int(v / s * 10 + 1e-6) / 10
            return (int(x) if x >= 20 or x == int(x) else x), name
    return int(v), ""


def money_words(v):
    x, name = _round(v)
    whole = say(int(x)) + (f" point {ONES[round(x * 10) % 10]}" if x != int(x) else "")
    return f"{whole} {name} dollars".replace("  ", " ")


def money_cap(v):
    x, name = _round(v)
    return f"${x:g} {name}".strip()


def money_short(v):
    x, name = _round(v)
    return f"${x:g}{ {"thousand": "K", "million": "M", "billion": "B"}.get(name, "")}"


def numbers_in(text):
    """Every number in a piece of text, whether written in digits or in words."""
    out, t = [], text.lower().replace(",", "")
    mult = {"k": 1e3, "m": 1e6, "b": 1e9, "thousand": 1e3, "million": 1e6, "billion": 1e9}
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(thousand|million|billion|[kmb]\b)?", t):
        out.append(float(m[1]) * mult.get(m[2], 1))
    toks = re.findall(r"[a-z]+|[\d.$?!;:%]+", re.sub(r"\bno one\b|\bone of\b", " ", t))
    i = 0
    while i < len(toks):
        if toks[i] not in VAL:
            i += 1
            continue
        total, cur = 0.0, 0.0
        while i < len(toks):
            w = toks[i]
            if w in VAL:
                cur += VAL[w]
            elif w == "hundred":
                cur *= 100
            elif w == "point" and i + 1 < len(toks) and toks[i + 1] in VAL:
                cur += VAL[toks[i + 1]] / 10
                i += 1
            elif w == "and" and toks[i + 1:i + 3] == ["a", "half"]:
                cur += 0.5
                i += 2
            elif w in SCALE:
                total += cur * SCALE[w]
                cur = 0
            else:
                break
            i += 1
        out.append(total + cur)
    return out
