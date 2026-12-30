"""Compare posts and say what did better, with an honest strength label.

1. Score each post. Every number is compared with the same platform's own typical post, so a TikTok view is never
   weighed against a YouTube view. Views are also compared with the posts published just before and after, because an
   account's reach drifts and a good week would otherwise look like a good hook.
2. For each trait, compare posts that have it with posts that don't.
3. Shuffle the scores thousands of times to see how often luck alone gives a gap that big.
4. Only call something proven when posts published after the traits were chosen show it too.
"""
import math
from datetime import datetime

import numpy as np

from .tags import LABELS, RULES_DATE, tag

WEIGHTS = {"hold": 0.35, "share": 0.20, "click": 0.20, "reach": 0.15, "engage": 0.10}
NAMES = {"hold": "how much of the video people watch", "share": "shares and saves", "click": "link clicks",
         "reach": "views", "engage": "likes and comments"}
MIN_EACH = 5        # fewer posts than this on either side: no conclusion
NEIGHBOURS = 5      # posts before and after used as the "typical at that time" level
SHUFFLES = 5000


def _robust_z(x):
    x = np.asarray(x, float)
    ok = ~np.isnan(x)
    if ok.sum() < 3:
        return np.full(len(x), np.nan)
    med = np.median(x[ok])
    mad = np.median(np.abs(x[ok] - med)) * 1.4826 or x[ok].std() or 1.0
    return np.clip((x - med) / mad, -3, 3)


def _parts(p):
    v = p["views"]
    rate = lambda *ks: (None if all(p[k] is None for k in ks)
                        else math.log((sum(p[k] or 0 for k in ks) + 1) / (v + 100)))
    holds = [x for x in (p["avg_watch_pct"], p["hold_3s_pct"]) if x is not None]
    return {"reach": math.log(v + 10), "hold": sum(holds) / len(holds) if holds else None,
            "share": rate("shares", "saves"), "click": rate("link_clicks"), "engage": rate("likes", "comments")}


def score(posts):
    """Adds 'score' (0 = this account's typical post) and 'local_typical_views' to every post."""
    for plat in {p["platform"] for p in posts}:
        g = [p for p in posts if p["platform"] == plat]
        dated = all(p["posted"] for p in g)
        ordered = all(p["order"] is not None for p in g)
        if dated:
            g.sort(key=lambda p: p["posted"])
        elif ordered:
            g.sort(key=lambda p: -p["order"])
        parts = [_parts(p) for p in g]
        reach = np.array([q["reach"] for q in parts])
        for i, p in enumerate(g):
            if dated or ordered:
                near = [reach[j] for j in range(max(0, i - NEIGHBOURS), min(len(g), i + NEIGHBOURS + 1)) if j != i]
            else:
                near = np.delete(reach, i)
            base = float(np.median(near)) if len(near) else reach[i]
            parts[i]["reach"] = reach[i] - base
            p["local_typical_views"] = max(0, math.exp(base) - 10)
        z = {k: _robust_z([np.nan if q[k] is None else q[k] for q in parts]) for k in WEIGHTS}
        for i, p in enumerate(g):
            have = {k: w for k, w in WEIGHTS.items() if not np.isnan(z[k][i])}
            p["score"] = sum(z[k][i] * w for k, w in have.items()) / sum(have.values()) if have else 0.0
            p["used"] = sorted(have)
    return posts


def _fresh_check(posts, y, fresh, r, rng):
    """Does the same gap show in new posts alone? -> (yes/no, how many new posts have the trait)"""
    x = np.array([bool(p["tags"].get(r["trait"])) for p in posts])[fresh]
    ys = y[fresh]
    na, nb = int(x.sum()), int((~x).sum())
    if min(na, nb) < MIN_EACH:
        return False, na
    gap = ys[x].mean() - ys[~x].mean()
    null = np.array([(lambda s: s[:na].mean() - s[na:].mean())(rng.permutation(ys)) for _ in range(1000)])
    return bool(gap * r["gap"] > 0 and (1 + np.sum(null * np.sign(r["gap"]) >= abs(gap))) / 1001 < 0.05), na


def findings(posts, seed=0):
    """One row per trait, strongest evidence first."""
    for p in posts:
        p["tags"] = tag(p)
    y = np.array([p["score"] for p in posts])
    n = len(posts)
    traits = [k for k in LABELS if any(k in p["tags"] for p in posts)]
    rows = []
    rng = np.random.default_rng(seed)
    perm = np.argsort(rng.random((SHUFFLES, n)), axis=1)
    for k in traits:
        known = np.array([k in p["tags"] for p in posts])
        x = np.array([bool(p["tags"].get(k)) for p in posts]) & known
        a, b = x, known & ~x
        na, nb = int(a.sum()), int(b.sum())
        if na == 0 or nb == 0:
            continue
        gap = y[a].mean() - y[b].mean()
        ys = y[perm]                                   # shuffled scores, SHUFFLES x n
        null = ys[:, a].mean(1) - ys[:, b].mean(1)
        pval = (1 + np.sum(np.abs(null) >= abs(gap) - 1e-12)) / (SHUFFLES + 1)
        se = math.sqrt(y[known].var() * (1 / na + 1 / nb)) or 1.0
        views = np.array([p["views"] for p in posts])
        rows.append({"trait": k, "label": LABELS[k], "n_with": na, "n_without": nb, "gap": float(gap), "se": se,
                     "p": float(pval), "views_with": float(np.median(views[a])), "views_without": float(np.median(views[b]))})
    # Checking many traits at once makes a lucky one likely, so raise the bar (Benjamini-Hochberg).
    enough = [r for r in rows if min(r["n_with"], r["n_without"]) >= MIN_EACH]
    enough.sort(key=lambda r: r["p"])
    q = 1.0
    for i in range(len(enough) - 1, -1, -1):
        q = min(q, enough[i]["p"] * len(enough) / (i + 1))
        enough[i]["q"] = q
    cut = datetime.fromisoformat(RULES_DATE + "T23:59:59")
    fresh = np.array([bool(p["posted"] and p["posted"] > cut) for p in posts])
    for r in rows:
        r["fresh_ok"], r["n_fresh"] = _fresh_check(posts, y, fresh, r, rng)
        if "q" not in r:
            r["q"], r["verdict"] = 1.0, "too few posts"
        elif r["q"] < 0.05 and r["fresh_ok"]:
            r["verdict"] = "holds up"
        elif r["p"] < 0.10:
            r["verdict"] = "early hint"
        else:
            r["verdict"] = "no clear difference"
    order = {"holds up": 0, "early hint": 1, "no clear difference": 2, "too few posts": 3}
    rows.sort(key=lambda r: (order[r["verdict"]], r["p"]))
    return rows
