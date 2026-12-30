"""Decide which openings to film next: mostly what looks strong, with one slot always kept for trying something else.

This is Thompson sampling. For each opening we keep a guess of how much better or worse than usual it does and how
unsure that guess is, draw one random value from each guess, and film the highest. Openings with little evidence have a
wide guess, so they still get turns; clear losers fade out.
"""
import numpy as np

PRIOR_SD = 0.5      # before any evidence, an opening is assumed to be within about half a point of typical
PLAIN = "names_company"


def beliefs(findings, hooks):
    by = {f["trait"]: f for f in findings}
    out = {}
    for h in hooks:
        f = by.get(h)
        if f is None:
            out[h] = (0.0, PRIOR_SD)
        else:
            prec = 1 / PRIOR_SD ** 2 + 1 / f["se"] ** 2
            out[h] = ((f["gap"] / f["se"] ** 2) / prec, prec ** -0.5)
    return out


def choose(findings, hooks, test="opening", seed=None):
    """The week's test pair -> two of {hook, length, role, why}. Everything but one thing is the same in both.

    test="opening": the best-bet opening against a plain one, both short.
    test="length":  the best-bet opening in a short and a longer version.
    """
    rng = np.random.default_rng(seed)
    b = beliefs(findings, hooks)
    by = {f["trait"]: f for f in findings}
    draw = {h: rng.normal(*b[h]) for h in hooks}
    best = max((h for h in hooks if h != PLAIN), key=lambda h: draw[h])

    def why(k, none):
        f = by.get(k)
        return none if not f else (f"{f['label']}: {f['verdict']}. Middle post {f['views_with']:,.0f} views with it ({f['n_with']} posts), "
                                   f"{f['views_without']:,.0f} without ({f['n_without']} posts)")
    a = {"hook": best, "length": "short", "role": "A: best bet", "why": why(best, "no past posts with this opening, so this is a try-out")}
    if test == "length":
        return [a, {"hook": best, "length": "long", "role": "B: same story and opening, longer", "why": why("under_16s", "no lengths in the stats yet")}]
    return [a, {"hook": PLAIN, "length": "short", "role": "B: same video, plain opening", "why": "shows whether opening A is really what helps"}]
