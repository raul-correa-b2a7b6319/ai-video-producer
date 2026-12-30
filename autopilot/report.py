"""Write the findings in plain words."""
from .learn import NAMES
from .stats import ALIASES

SAY = {"holds up": "Holds up: new posts show it too", "early hint": "Early hint, not proven",
       "no clear difference": "No clear difference", "too few posts": "Too few posts to say"}


def best_md(best):
    """The most viewed posts of a platform that only lists those."""
    import statistics as st
    mid = st.median(p["views"] for p in best)
    out = ["", "## TikTok's most viewed posts", "", f"Middle of these {len(best)}: {mid:,.0f} views. No losers are listed, so this shows what can work, not what works better.", "",
           "| Views | Likes per 100 views | Posted | Title |", "|---|---|---|---|"]
    for p in sorted(best, key=lambda p: -p["views"]):
        likes = f"{100 * p['likes'] / p['views']:.1f}" if p["likes"] is not None and p["views"] else "?"
        out.append(f"| {p['views']:,.0f}{' (stands out)' if p['views'] >= 3 * mid else ''} | {likes} | {p['posted']:%b %d, %Y} | {p['title'][:90]} |" if p["posted"] else f"| {p['views']:,.0f} | {likes} | ? | {p['title'][:90]} |")
    return out


def findings_md(posts, rows, notes, source, best=()):
    n = len(posts)
    used = sorted({u for p in posts for u in p["used"]}, key=list(NAMES).index)
    missing = [NAMES[k] for k in NAMES if k not in used]
    out = [f"# What {source} shows", "", f"{n} posts read. Compared on: {', '.join(NAMES[k] for k in used)}."]
    if missing:
        out.append(f"Not in this file, so not judged: {', '.join(missing)}.")
    out += ["", "| Trait | Posts with it | Middle views with | Middle views without | Chance luck alone does this | Verdict |", "|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['label']} | {r['n_with']} | {r['views_with']:,.0f} | {r['views_without']:,.0f} | {r['p'] * 100:.0f}% | {SAY[r['verdict']]} |")
    out += ["", "## Best and worst for their time", ""]
    s = sorted(posts, key=lambda p: -p["score"])
    line = lambda p: f"- {p['views']:,.0f} views (posts around it: about {p['local_typical_views']:,.0f}): {p['title']}"
    out += ["**Did better than the posts around them**", ""] + [line(p) for p in s[:5]] + ["", "**Did worse**", ""] + [line(p) for p in s[-5:][::-1]]
    if best:
        out += best_md(best)
    out += ["", "## What these numbers can't show", "",
            "- They show what went together with more views, not what caused it. Only the A/B pairs test a cause.",
            "- Checking many traits at once makes a lucky one likely, so the bar is raised for that.",
            "- The traits were picked after reading the old posts, so an old post can suggest a pattern but only new posts can confirm it.",
            f"- With a trait on only 5 or 6 posts, one hit can move everything. Around {need_per_side(1.0)} posts on each side are needed to reliably spot a big difference, "
            f"and around {need_per_side(0.5)} for a medium one."]
    out.append("- An \"early hint\" is weak: in 200 test runs on made-up posts with no real pattern, at least one hint still showed up in about 1 run in 4. "
               "A \"holds up\" showed up falsely in about 1 run in 20.")
    if notes:
        out += ["", "## Notes on the file", ""] + [f"- {x}" for x in notes]
    return "\n".join(out) + "\n"


def need_per_side(effect):
    """Posts on each side to spot a gap of `effect` standard deviations 8 times out of 10 (standard sample-size formula)."""
    return round(2 * (1.96 + 0.84) ** 2 / effect ** 2)


def template_csv():
    cols = ["platform", "title", "posted_at", "duration_s", "views", "likes", "comments", "shares", "saves", "avg_watch_s", "skip_rate_pct", "link_clicks", "follows"]
    assert all(c in ALIASES for c in cols)
    return ",".join(cols) + "\n"
