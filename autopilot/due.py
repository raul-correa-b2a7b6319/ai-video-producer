"""Is a new TikTok file due? TikTok is the one platform that can't send its stats by itself, so a person has to.
Only the Content tab's file counts: it lists posts. The Overview tab's file lists days, and can't show which video worked.
"""
import os
import re
from datetime import date

from . import stats

DUE, LATE = 14, 28          # days: ask after two weeks, overdue after four
HOW = "On a computer: TikTok profile picture, View Analytics, the Content tab (not Overview), last 28 days, download. TikTok seems to list only the 15 most viewed, so a short range keeps old hits from hiding new posts. Put the file in data/real/."


def last_file(paths):
    """The newest day covered by any TikTok file that lists posts, or None."""
    best = None
    for p in paths:
        try:
            posts = [x for x in stats.load(p)[0] if x["platform"] == "tiktok"]
        except (ValueError, OSError, UnicodeDecodeError):
            continue
        if not posts:
            continue
        named = re.findall(r"20\d\d-\d\d-\d\d", os.path.basename(p))
        days = [date.fromisoformat(d) for d in named] or [x["posted"].date() for x in posts if x["posted"]]
        if days:
            best = max(days + ([best] if best else []))
    return best


def message(paths, today=None):
    """-> (is one due, one plain sentence)."""
    now = date.fromisoformat(today) if today else date.today()
    d = last_file(paths)
    if not d:
        return True, "TikTok file: DUE NOW. There's no file from the Content tab yet, so nothing is being learned from TikTok. " + HOW
    age = (now - d).days
    if age > DUE:
        return True, f"TikTok file: {'OVERDUE' if age > LATE else 'DUE NOW'}. The newest one covers up to {d:%b} {d.day}, {age} days ago. " + HOW
    return False, f"TikTok file: fine for now. The newest one covers up to {d:%b} {d.day}. The next is due in {DUE - age + 1} days."
