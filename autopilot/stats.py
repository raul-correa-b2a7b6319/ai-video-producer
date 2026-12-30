"""Read post stats from any CSV: the simple template, or an export from TikTok, Instagram or YouTube.

Column names differ per platform and change over time, so each field has a list of names it may go by.
A column that isn't recognised is reported, never silently dropped.
"""
import csv
import io
import re
import zipfile
from datetime import date, datetime, timezone

ALIASES = {
    "post_id": ["post_id", "id", "video id", "content", "post id", "media id", "item id"],
    "platform": ["platform"],
    "title": ["title", "video title", "caption", "description", "post", "video description"],
    "posted_at": ["posted_at", "publish time", "video publish time", "post time", "date posted", "date", "create time", "published"],
    "order": ["order_newest_first"],
    "duration_s": ["duration_s", "duration", "duration (sec)", "video length", "length"],
    "views": ["views", "video views", "total views", "view count", "plays"],
    "reach": ["reach", "accounts reached", "unique viewers", "reached audience"],
    "likes": ["likes", "like count", "total likes"],
    "comments": ["comments", "comment count", "comments added", "total comments"],
    "shares": ["shares", "share count", "total shares", "sends"],
    "saves": ["saves", "saved", "favorites", "total favorites"],
    "avg_watch_s": ["avg_watch_s", "average watch time", "average view duration", "avg watch time", "average time watched"],
    "avg_watch_pct": ["avg_watch_pct", "average percentage viewed (%)", "average percentage viewed", "average view percentage"],
    "hold_3s_pct": ["hold_3s_pct", "3 second hold", "stayed to watch (%)", "viewed (vs. swiped away) (%)", "viewed (vs swiped away)"],
    "skip_rate_pct": ["skip_rate_pct", "skip rate", "reels skip rate"],
    "watch_hours": ["watch time (hours)"],
    "link_clicks": ["link_clicks", "link clicks", "website clicks", "bio link clicks"],
    "follows": ["follows", "subscribers", "new followers", "followers gained", "subscribers gained"],
    "hook": ["hook"], "voice": ["voice"], "cta": ["cta"], "format": ["format"],
}
TEXT = {"post_id", "platform", "title", "posted_at", "hook", "voice", "cta", "format"}
COUNTS = {"views", "reach", "likes", "comments", "shares", "saves", "link_clicks", "follows"}
_LOOKUP = {a: k for k, names in ALIASES.items() for a in names}


def number(s):
    """'1.2K' -> 1200, '45%' -> 45, '0:23' -> 23, '' -> None (missing is never counted as zero)."""
    if s is None:
        return None
    s = str(s).strip().replace(",", "").replace("$", "")
    if s in ("", "-", "--", "N/A", "n/a", "null", "None"):
        return None
    m = re.fullmatch(r"(?:(\d+):)?(\d+):(\d+(?:\.\d+)?)", s)
    if m:
        return int(m[1] or 0) * 3600 + int(m[2]) * 60 + float(m[3])
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*([KkMmBb%s]?)", s)
    if not m:
        return None
    return float(m[1]) * {"k": 1e3, "m": 1e6, "b": 1e9}.get(m[2].lower(), 1)


def when(s):
    s = (s or "").strip()
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        pass
    for f in ("%b %d, %Y", "%B %d, %Y", "%m/%d/%Y %H:%M", "%m/%d/%Y", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(s, f)
        except ValueError:
            continue
    try:                                                 # TikTok writes "October 7" with no year: take the latest one that has happened
        d, now = datetime.strptime(s + " 2024", "%B %d %Y"), date.today()
        for y in range(now.year, now.year - 8, -1):
            if (x := _day(y, d)) and x <= now:
                return datetime(y, d.month, d.day)
    except ValueError:
        pass
    return None


def _day(y, d):
    try:
        return date(y, d.month, d.day)
    except ValueError:                                   # Feb 29
        return None


def tiktok_id(link):
    """A TikTok link ends in the video's id, and the id's upper half is the second it was posted -> (id, time) or (None, None)."""
    m = re.search(r"/video/(\d{15,20})", link or "")
    return (m[1], datetime.fromtimestamp(int(m[1]) >> 32, timezone.utc).replace(tzinfo=None)) if m else (None, None)


NOT_POSTS = "daily totals"


def _tables(path):
    """Yield (name, text) for a CSV, or for every CSV inside a platform's zip."""
    low = path.lower()
    if low.endswith((".xlsx", ".xls")):
        raise ValueError(f"{path}: open it and save it as CSV first")
    if low.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.lower().endswith(".csv") and z.getinfo(n).file_size < 50_000_000:
                    yield n, z.read(n).decode("utf-8-sig")
    else:
        with open(path, newline="", encoding="utf-8-sig") as f:
            yield path, f.read()


def platform_of(cols, path=""):
    """Tell which platform a file came from by its column names, then by its file name."""
    c = {(x or "").strip().lower() for x in cols}
    if {"account username", "post type"} & c or "permalink" in c:
        return "instagram"
    if "video publish time" in c or "watch time (hours)" in c:
        return "youtube"
    if "profile views" in c or "video link" in c:
        return "tiktok"
    return next((x for x in ("youtube", "tiktok", "instagram") if x in path.lower()), None)


def load(path, platform=None):
    """-> (posts, notes). Each post is a dict; missing numbers stay None."""
    posts, notes = [], []
    tables = list(_tables(path))
    used = 0
    for name, text in tables:
        rd = csv.DictReader(io.StringIO(text))
        head = [(c or "").strip() for c in rd.fieldnames or []]
        low = {c.lower() for c in head}
        if "date" in low and not low & {"title", "video title", "description", "caption", "post_id", "content"}:
            if "profile views" in low:
                notes.append(_daily(rd, platform_of(head, path)))
                used += 1
            continue                                    # account totals by day: useful, but there are no posts in it
        if len(tables) > 1 and {"date", "content"} <= low:
            continue                                    # YouTube's chart file repeats the table day by day
        a, b = _posts(rd, platform_of(head, path) or platform or "unknown", name)
        posts += a
        notes += b
        used += 1
    if not used:
        raise ValueError(f"{path}: nothing in it looks like a list of posts")
    return posts, notes


def _daily(rd, plat):
    rows = [{(k or "").strip().lower(): v for k, v in r.items()} for r in rd]
    tot = lambda k: sum(number(r.get(k)) or 0 for r in rows)
    v = tot("video views")
    best = sorted(rows, key=lambda r: -(number(r.get("video views")) or 0))[:3]
    return (f"{(plat or 'account').title()} {NOT_POSTS}, not posts, so no opening or length can be judged from them: {v:,.0f} views, "
            f"{tot('likes'):,.0f} likes, {tot('comments'):,.0f} comments, {tot('shares'):,.0f} shares, {tot('profile views'):,.0f} profile visits "
            f"({100 * tot('profile views') / max(v, 1):.1f}% of views). Best days: "
            + ", ".join(f"{r['date']} ({number(r['video views']):,.0f})" for r in best))


def _posts(rd, platform, path):
    posts, notes = [], []
    cols = {c: _LOOKUP.get((c or "").strip().lower()) for c in rd.fieldnames or []}
    link = next((c for c in cols if (c or "").strip().lower() == "video link"), None) if platform == "tiktok" else None
    unknown = [c for c, k in cols.items() if not k and c != link]
    if unknown:
        notes.append(f"{platform}: columns not used: {', '.join(unknown)}")
    if "views" not in cols.values():
        raise ValueError(f"{path}: no views column found. Columns were: {list(cols)}")
    for row in rd:
        p = {k: None for k in ALIASES}
        for c, k in cols.items():
            if k and p[k] is None:
                p[k] = (row[c] or "").strip() if k in TEXT else number(row[c])
        if (p["title"] or "").lower() in ("total", "totals") or (p["post_id"] or "").lower() == "total":
            continue
        p["title"] = (p["title"] or "").split("\n")[0].strip()       # Instagram puts the whole caption in one cell
        p["platform"] = (p["platform"] or platform).lower()
        p["posted"] = when(p["posted_at"])
        if link:
            vid, t = tiktok_id(row[link])
            p["post_id"], p["posted"] = p["post_id"] or vid, t or p["posted"]
        if p["watch_hours"] and p["views"] and p["avg_watch_s"] is None:
            p["avg_watch_s"] = p["watch_hours"] * 3600 / p["views"]
        if p["skip_rate_pct"] is not None and p["hold_3s_pct"] is None:
            p["hold_3s_pct"] = 100 - p["skip_rate_pct"]
        if p["avg_watch_pct"] is None and p["avg_watch_s"] and p["duration_s"]:
            p["avg_watch_pct"] = 100 * p["avg_watch_s"] / p["duration_s"]
        if p["avg_watch_pct"] is not None and (p["views"] or 0) < 30:
            p["avg_watch_pct"] = None                    # an average over a handful of views says nothing
        posts.append(p)
    v = [p["views"] for p in posts]
    if link and len(v) >= 5 and None not in v and v == sorted(v, reverse=True):
        for p in posts:
            p["best_only"] = True
        notes.append(f"TikTok's file lists only its {len(v)} most viewed posts, not the ones that did badly, so they are shown on their own and kept out of the comparison")
    return posts, notes


def combine(posts):
    """The same post can be in several files (a public view count, an export of the last 28 days, last month's export).
    Keep one row: the highest count seen, because counts only grow, and any detail that some file has."""
    out = {}
    for p in posts:
        k = (p["platform"], p["post_id"].strip()) if p["post_id"] else (p["platform"], re.sub(r"\W", "", p["title"].lower())[:50], str(p["posted"])[:10])
        if k not in out:
            out[k] = p
            continue
        o = out[k]
        for f, v in p.items():
            if v is None or v == "":
                continue
            if f in COUNTS and o[f] is not None:
                o[f] = max(o[f], v)
            elif f == "duration_s" or o.get(f) in (None, ""):
                o[f] = v
    return list(out.values())
