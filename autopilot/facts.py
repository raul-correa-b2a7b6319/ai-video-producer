"""Turn trades into story facts. Two ways in:
  1. data/stories.json: stories with checked, sourced facts (best quality).
  2. A trades file: a CSV, or the text of a trades dashboard pasted into a .txt file.
"""
import csv
import json
import os
import re
from datetime import date, datetime

from .words import money_short

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ROLES = r"(?:\d+% Owner|Director|Chief [A-Z]\w+(?: [A-Z]\w+)* Officer|CEO|CFO|COO|CIO|CTO|President|Officer|General Counsel)"
CARD = re.compile(rf"([A-Z]{{1,5}}) (Proposed Sale|Option Exercise|Buy|Sale) (.+?) ({ROLES}.*?) (\d+)% Confidence "
                  r"\$([\d,]+) (\w+ \d+, \d{4})(?: – (\w+ \d+, \d{4}))?")


def read_trades(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if path.lower().endswith(".csv"):
        rows = list(csv.DictReader(text.splitlines()))
        need = {"ticker", "type", "owner", "role", "value", "first_date"}
        if rows and not need <= set(rows[0]):
            raise ValueError(f"{path} needs these columns: {sorted(need)}")
        out = [{**r, "value": float(str(r["value"]).replace(",", "").replace("$", ""))} for r in rows]
        for r in out:
            r["last_date"] = r.get("last_date") or r["first_date"]
    else:
        iso = lambda s: datetime.strptime(s, "%B %d, %Y").date().isoformat()
        out = [{"ticker": m[1], "type": m[2], "owner": m[3], "role": m[4], "value": float(m[6].replace(",", "")),
                "first_date": iso(m[7]), "last_date": iso(m[8] or m[7])} for m in CARD.finditer(text)]
    seen, uniq = set(), []
    for t in out:                       # the same purchase can be listed under two share classes
        k = (t["owner"], t["value"], t["first_date"])
        if k not in seen:
            seen.add(k)
            uniq.append(t)
    return uniq


def _role(r):
    m = re.search(r"(\d+)% Owner", r)
    if m:
        return "an investor who already owned at least ten percent", f"{m[1]}% owner"
    if re.search(r"Chief Executive|CEO", r):
        return "the CEO", "CEO"
    if "Director" in r:
        return "a member of the company's own board", "Board director"
    return "a top executive at the company", "Executive"


def story_from_trade(t, companies):
    """A plainer story that uses only what the trade record says. None when it shouldn't be featured."""
    if t["type"] not in ("Buy", "Sale") or t["ticker"] not in companies or t["value"] < 100_000:
        return None
    name, cat = companies[t["ticker"]]
    a, b = date.fromisoformat(t["first_date"]), date.fromisoformat(t["last_date"])
    who, short = _role(t["role"])
    side = "bought" if t["type"] == "Buy" else "sold"
    cap = who.replace("ten percent", "10%")
    days = [[a.strftime("%b"), a.day, money_short(t["value"]) if a == b else ""]] + ([[b.strftime("%b"), b.day, ""]] if b != a else [])
    return {"id": f"{t['ticker'].lower()}-{t['first_date']}", "company": name, "category": cat, "ticker": t["ticker"], "side": side,
            "value": t["value"], "days": days, "price": None, "span": (b - a).days + 1,
            "buyer": {"name": short, "initials": short[:1], "say": f"{who[0].upper()}{who[1:]}.", "cap": f"{cap[0].upper()}{cap[1:]}.",
                      "rows": [["Name on the form", t["owner"]], ["Role on the form", short]]},
            "filing": {"say": "That's straight from a public filing.", "cap": "That's straight from a public filing.",
                       "rows": [["Role on the form", short], ["Total", money_short(t["value"])], ["Dates", " to ".join(dict.fromkeys(f"{d:%b} {d.day}" for d in (a, b)))]]},
            "screenshot": None, "facts": [t["value"], a.day, b.day, a.year, b.year, 10, (b - a).days + 1], "checked": None, "sources": ["Trade record"]}


def _json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def evergreen():
    """Explainers about the rules themselves. They fill a thin week."""
    return _json(os.path.join(ROOT, "data", "evergreen.json"))


def load_stories(stories=None, trades=None, today=None, sec=False):
    """-> (stories, notes). Out-of-date and repeated stories are dropped and named in the notes."""
    today = today or date.today().isoformat()
    out, notes = [], []
    for s in _json(stories or os.path.join(ROOT, "data", "stories.json")):
        if s.get("good_until", "9999") < today:
            notes.append(f"Skipped {s['id']}: its facts were good until {s['good_until']}, check them again")
        else:
            out.append(s)
    if sec:
        from . import edgar
        try:
            out += [s for s in edgar.stories(date.fromisoformat(today), log=notes.append) if all(s["company"] != o["company"] for o in out)]
        except OSError as e:
            notes.append(f"The SEC's filings feed couldn't be read ({e}), so only the stories on file were used")
    if trades:
        companies = _json(os.path.join(ROOT, "data", "companies.json"))
        for t in sorted(read_trades(trades), key=lambda t: -t["value"]):
            s = story_from_trade(t, companies)
            if not s:
                notes.append(f"Skipped {t['ticker']} ({t['type']}, {money_short(t['value'])}): "
                             + ("not in data/companies.json" if t["ticker"] not in companies else "type or size not used"))
            elif all(s["company"] != o["company"] for o in out):
                out.append(s)
    return out, notes
