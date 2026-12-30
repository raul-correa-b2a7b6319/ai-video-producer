"""Makes the SAMPLE stats used for testing. Every number in them is invented.

Two files: one with effects hidden inside that the learner must find, one with none, where it must stay quiet.
"""
import csv
import math
import os
import sys
from datetime import datetime, timedelta

import numpy as np

HOOKS = {"mystery_company": "SAMPLE Someone just bought ${} million of this {} company", "names_company": "SAMPLE Someone just bought ${} million of Example {} Co",
         "unfair": "SAMPLE Congress gets 45 days while they trade {} million in {}", "question": "SAMPLE Who buys {} million of a {} maker at once?"}
KINDS = ["toy", "pizza", "boat", "shoe", "candle", "bike", "paint", "tent"]


def rows(effect, n=60, seed=7):
    r = np.random.default_rng(seed)
    out, t = [], datetime(2027, 1, 4, 18)            # dates after the traits were fixed, as real new posts would be
    for i in range(n):
        h = list(HOOKS)[r.integers(4)] if i >= 4 else list(HOOKS)[i]
        up = {"mystery_company": 1.0, "question": -0.6}.get(h, 0) * effect
        dur = int(r.integers(9, 41))
        short = 0.7 * effect if dur <= 15 else 0
        views = int(math.exp(5.6 + 0.4 * math.sin(i / 9) + 0.8 * up + 0.4 * short + r.normal(0, 0.8)))
        watch = float(np.clip(52 + 9 * up + 7 * short + r.normal(0, 9), 12, 98))
        rate = lambda b, k: int(r.poisson(views * b * math.exp(k * up)))
        out.append({"platform": ["youtube", "tiktok", "instagram"][i % 3], "title": HOOKS[h].format(r.integers(2, 60), KINDS[r.integers(8)]),
                    "posted_at": t.isoformat(), "duration_s": dur, "views": views, "likes": rate(.03, .2), "comments": rate(.004, .2),
                    "shares": rate(.006, .5), "saves": rate(.007, .5), "avg_watch_s": round(dur * watch / 100, 1) if i % 3 != 1 else "",
                    "skip_rate_pct": "", "link_clicks": "", "follows": rate(.002, .3), "hook": h})
        t += timedelta(days=1)
    return out


def save(path, rs):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, rs[0])
        w.writeheader()
        w.writerows(rs)


if __name__ == "__main__":
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sample")
    save(os.path.join(d, "SAMPLE_stats_with_effects.csv"), rows(1))
    save(os.path.join(d, "SAMPLE_stats_no_effects.csv"), rows(0))
    sys.exit()
