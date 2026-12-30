"""Refuse a script that makes a claim a finance video shouldn't make, or that uses a number nobody checked."""
import re

from .words import _round, numbers_in

BANNED = [
    (r"\bwin ?rate|accura(te|cy)|\bpredict(s|ed|ion|ions)?\b", "claims the predictions are accurate"),
    (r"guarantee|risk.?free|can'?t lose|sure thing|free money", "promises a result"),
    (r"(you should|you need to|go|time to|must) (buy|sell|short|load up)|(buy|sell) (it|this|now|today)\b", "tells people to buy or sell"),
    (r"\b(returns?|returned|gains?|profits?|make money|get rich|beat(s|ing)? the market|double your)\b", "talks about returns"),
    (r"to the moon|\bskyrocket|\bexplode|going up\b|about to (pop|run|rip)", "predicts the price"),
    (r"insider trading|illegal|crime|criminal|corrupt|cheat", "accuses someone of something"),
]
SCREEN_KEYS = ("head", "text", "sub", "note", "name", "price", "category", "company")


def _strings(line):
    yield line["say"]
    yield line.get("cap", "")
    p = line.get("params", {})
    for k in SCREEN_KEYS:
        if isinstance(p.get(k), str):
            yield p[k]
    for row in p.get("rows", []) + p.get("days", []):
        yield " ".join(str(c) for c in row if not isinstance(c, float))


def check(script, facts):
    """-> list of problems; empty means the script may be made."""
    bad = []
    ok = [float(f) for f in facts]
    ok += [_round(f)[0] * {"thousand": 1e3, "million": 1e6, "billion": 1e9, "": 1}[_round(f)[1]] for f in ok]    # "$1M" for 1,050,000
    for i, line in enumerate(script["lines"], 1):
        for s in _strings(line):
            for rx, why in BANNED:
                m = re.search(rx, s, re.I)
                if m:
                    bad.append(f"line {i} {why}: \"{m[0]}\"")
            for n in numbers_in(re.sub(r"form (4|four)", "", s, flags=re.I)):
                if n == 1 or any(abs(n - f) <= 0.02 * abs(f) for f in ok):     # 2% covers "23 million" for 23.3 million
                    continue
                bad.append(f"line {i} uses {n:g}, which isn't in the checked facts: \"{s}\"")
    words = sum(len(line["say"].split()) for line in script["lines"])
    if not 22 <= words <= 110:
        bad.append(f"{words} spoken words; 22 to 110 fits 9 to 40 seconds")
    if script.get("length") == "short" and words > 52:
        bad.append(f"{words} spoken words is too long for a short video; keep it to 52")
    if script["lines"][-1]["scene"] != "cta":
        bad.append("the last shot must be the end card with the disclaimer")
    return sorted(set(bad))
