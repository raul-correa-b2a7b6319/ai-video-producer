"""Advice for the people, not the machine: what to film, say or change by hand. Every item says what it rests on."""
import re
import statistics as st
from collections import Counter

from . import brand

SAME_VOICE = "one person films every script on RECORDING-DAY.md in one sitting"


def team_feedback(posts, rows, notes, best=()):
    by = {r["trait"]: r for r in rows}
    out = []

    def add(title, do, why):
        out.append((title, do, why))
    main = Counter(p["platform"] for p in posts).most_common(1)[0][0]
    dated = sorted((p for p in posts if p["posted"] and p["platform"] == main), key=lambda p: p["posted"])
    if len(dated) > 5:
        gaps = [((b["posted"] - a["posted"]).days, a, b) for a, b in zip(dated, dated[1:])]
        g, a, b = max(gaps, key=lambda x: x[0])
        if g >= 10:
            before = st.median(p["views"] for p in dated if p["posted"] <= a["posted"])
            after = st.median(p["views"] for p in dated if p["posted"] >= b["posted"])
            add("Post on a steady rhythm", "Agree who posts each day. Seven new videos every Saturday cover one a day.",
                f"{dict(youtube="YouTube", tiktok="TikTok").get(main, main.title())} went {g} days without a post ({a['posted']:%b} {a['posted'].day} to {b['posted']:%b} {b['posted'].day}). The middle post had {before:,.0f} views before that "
                f"and {after:,.0f} since. The stats can't prove the break caused it.")
    s, o = by.get("under_16s"), by.get("over_45s")
    if s and s["gap"] > 0 and s["n_with"] >= 5:
        add("Cut to 15 seconds or less", "When you edit by hand, keep the opening, one fact, the company and the site. Cut the rest.",
            f"Clips that short had a middle of {s['views_with']:,.0f} views, against {s['views_without']:,.0f} for longer ones ({s['n_with']} and {s['n_without']} posts)."
            + (f" Over 45 seconds: {o['views_with']:,.0f}." if o else ""))
    m = by.get("mystery_company")
    if m and m["gap"] > 0 and m["n_with"] >= 5:
        add("Hold back the company's name", "Say what the company does first (\"this drilling company\") and name it near the end.",
            f"Middle of {m['views_with']:,.0f} views, against {m['views_without']:,.0f} ({m['n_with']} posts, {m['verdict']}).")
    promo = [p for p in posts if re.search(rf"\bfree\b|{brand.NAME.lower()}", p["title"].lower())]
    story = [p for p in posts if re.search(r"\b(ceo|president|executive|director|insiders?|berkshire|bought|sold|sells|buy)", p["title"].lower()) and p not in promo]
    ig = [[p["views"] for p in g if p["platform"] == "instagram"] for g in (promo, story)]
    if all(len(x) >= 2 for x in ig) and st.median(ig[0]) < st.median(ig[1]):
        add("Tell a story about one trade, not about the site", "Let the site appear in the last three seconds only.",
            f"On Instagram, posts about the site being free had a middle of {st.median(ig[0]):,.0f} views; posts about a real trade had {st.median(ig[1]):,.0f}. That's only {len(ig[0])} and {len(ig[1])} posts.")
    d = next((n for n in notes if "profile visits" in n), None)
    if d:
        pct = float(re.search(r"\(([\d.]+)% of views\)", d)[1])
        if pct < 2:
            add("Give people a reason to tap your profile", "Pin a comment on every video with one question and the site's name, answer every comment on the first day, and say what the site does in the bio.",
                f"Only {pct}% of TikTok views led to a profile visit, and the profile is where the link is.")
    big = [p for p in best if p["views"] >= 3 * st.median(q["views"] for q in best)]
    if big:
        liked = max((p for p in best if p["likes"] is not None), key=lambda p: p["likes"] / p["views"], default=None)
        add("Post every video on TikTok too, and answer comments on the big ones", "Don't drop a video because it did badly on YouTube. When one takes off, reply to comments and post a follow-up the same week.",
            f"{len(big)} of TikTok's {len(best)} listed posts made {100 * sum(p['views'] for p in big) / sum(p['views'] for p in best):.0f}% of their views: "
            + "; ".join(f"\"{p['title'][:60].strip()}\" ({p['views']:,.0f})" for p in big) + "."
            + (f" The most liked for its size was \"{liked['title'][:60].strip()}\" ({100 * liked['likes'] / liked['views']:.0f} likes per 100 views)." if liked else ""))
    voices = Counter((p.get("voice") or "").split(" ")[0] for p in posts)
    if voices["human"] < 5:
        add("Try a real voice", f"Once a week, {SAME_VOICE}. A phone memo in a quiet room is enough. Post a few with the AI voice too, or there's nothing to compare.",
            "Nobody can tell from these stats yet, because no post is marked with who spoke. This test would show it.")
        add("Try a face for the first three seconds", "Film the same page as a selfie video, held upright, looking at the lens. The maker cuts your face into the opening and the honest line.",
            "Not tested yet either. It's a common way to stand out from faceless finance clips, but your own numbers should decide.")
    return out


def feedback_md(items):
    out = ["# For the team: what to change by hand", ""]
    for i, (t, do, why) in enumerate(items, 1):
        out += [f"{i}. **{t}.** {do}", f"   Why: {why}", ""]
    return "\n".join(out)
