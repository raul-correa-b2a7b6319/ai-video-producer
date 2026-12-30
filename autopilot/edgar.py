"""Find this week's stories by itself, from the SEC's own free filings feed (Form 4). No key and no paid data.

For each weekday: read the day's list of Form 4s, open each one, keep purchases and sales made on the open market, drop
small ones and small companies, and hand the biggest to the script writer. Facts come from the filing itself.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date, timedelta

from .words import money_cap, money_short, money_words, say

ARCH = "https://www.sec.gov/Archives/"
MIN_VALUE = 1_000_000
# The SEC groups companies by industry code. Plain words for the ones viewers would recognise; others are "public company".
SIC = [(100, 999, "farming company"), (1000, 1299, "mining company"), (1300, 1399, "oil company"), (1500, 1599, "home builder"), (1600, 1799, "construction company"),
       (2000, 2079, "food company"), (2080, 2089, "drinks company"), (2300, 2399, "clothing company"), (2700, 2799, "publishing company"), (2830, 2836, "drug company"),
       (2840, 2844, "personal care company"), (2900, 2999, "oil company"), (3020, 3021, "shoe company"), (3140, 3149, "shoe company"), (3570, 3579, "computer company"),
       (3660, 3669, "network equipment company"), (3670, 3679, "chip company"), (3711, 3716, "car company"), (3720, 3729, "aircraft company"), (3760, 3769, "space and defense company"),
       (3840, 3851, "medical device company"), (3940, 3949, "toy and sports company"), (4000, 4099, "railroad company"), (4210, 4215, "trucking company"), (4400, 4499, "shipping company"),
       (4510, 4522, "airline"), (4810, 4899, "phone and media company"), (4900, 4999, "power company"), (5200, 5299, "home improvement store"), (5310, 5399, "store chain"),
       (5400, 5499, "grocery company"), (5500, 5599, "car seller"), (5600, 5699, "clothing store chain"), (5810, 5812, "restaurant company"), (6020, 6099, "bank"),
       (6200, 6299, "Wall Street firm"), (6300, 6499, "insurance company"), (6500, 6599, "real estate company"), (6798, 6798, "real estate company"), (7000, 7099, "hotel company"),
       (7370, 7379, "software company"), (7800, 7899, "film company"), (7900, 7999, "entertainment company"), (8000, 8099, "health care company"), (8200, 8299, "education company")]
_last = [0.0]


def fetch(url):
    """At most 8 requests a second; the SEC allows 10. It asks callers to name themselves, so set SEC_CONTACT to your company email."""
    time.sleep(max(0, _last[0] + 0.125 - time.time()))
    _last[0] = time.time()
    who = "AI Video Producer " + os.environ.get("SEC_CONTACT", "")
    req = urllib.request.Request(url, headers={"User-Agent": who.strip()})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def day_list(d, get=fetch):
    """Paths of every Form 4 filed on day d; [] on weekends and holidays."""
    try:
        txt = get(f"{ARCH}edgar/daily-index/{d.year}/QTR{(d.month - 1) // 3 + 1}/form.{d:%Y%m%d}.idx")
    except urllib.error.HTTPError as e:
        if e.code in (403, 404):
            return []
        raise
    out = {}
    for line in txt.splitlines():
        m = re.match(r"4\s{2,}.*?(edgar/data/\d+/([\d-]+)\.txt)\s*$", line)
        if m:
            out[m[2]] = m[1]                        # each filing is listed once per person and company
    return list(out.values())


def parse(txt):
    """One filing -> {company, cik, ticker, owner, role, plan, buys, sells}; None if it isn't a plain Form 4."""
    m = re.search(r"<ownershipDocument>.*?</ownershipDocument>", txt, re.S)
    if not m:
        return None
    x = ET.fromstring(m[0])
    t = lambda e, p: (e.findtext(p) or "").strip()
    if t(x, "documentType") != "4":
        return None
    own = x.find("reportingOwner")
    rel = own.find("reportingOwnerRelationship")
    yes = lambda k: t(rel, k).lower() in ("1", "true")
    f = {"company": t(x, "issuer/issuerName"), "cik": t(x, "issuer/issuerCik"), "ticker": t(x, "issuer/issuerTradingSymbol").upper(),
         "owner": t(own, "reportingOwnerId/rptOwnerName"), "officer": t(rel, "officerTitle") if yes("isOfficer") else "", "director": yes("isDirector"),
         "ten": yes("isTenPercentOwner"), "plan": t(x, "aff10b5One").lower() in ("1", "true"), "P": defaultdict(float), "S": defaultdict(float), "shares": defaultdict(float)}
    for tr in x.findall("nonDerivativeTable/nonDerivativeTransaction"):
        code = t(tr, "transactionCoding/transactionCode")
        if code not in "PS" or not code:
            continue                                # skips grants, gifts, taxes and option exercises
        n, p = (float(t(tr, f"transactionAmounts/{k}/value") or 0) for k in ("transactionShares", "transactionPricePerShare"))
        d = t(tr, "transactionDate/value")[:10]
        f[code][d] += n * p
        f["shares"][code] += n
    return f


def _company(cik, get):
    return json.loads(get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json"))


def _clean(name):
    name = re.sub(r"/.*$", "", name)
    name = re.sub(r"(?i)[,.]?\s*\b(inc|corp|corporation|co|ltd|plc|llc|lp|holdings?|group)\b\.?", "", name).strip(" ,.&")
    return " ".join(w if (len(w) <= 3 and w.isupper() and not re.search("[AEIOU]", w)) else w.capitalize() for w in name.split())


def _who(f):
    o = f["officer"].lower()
    if "chief executive" in o or re.search(r"\bceo\b", o):
        return "the CEO", "CEO"
    if "chief financial" in o or re.search(r"\bcfo\b", o):
        return "the finance chief", "CFO"
    if o:
        return "one of its top executives", "Executive"
    if f["ten"]:
        return "an investor who already owns more than ten percent", "10% owner"
    return "a member of its board", "Board member"


def stories(today=None, days=7, limit=6, get=fetch, log=print):
    today = today or date.today()
    groups = {}
    seen = 0
    for i in range(1, days + 1):
        d = today - timedelta(i)
        if d.weekday() > 4:
            continue
        for path in day_list(d, get):
            seen += 1
            try:
                f = parse(get(ARCH + path))
            except Exception as e:                  # one odd filing shouldn't stop the week
                log(f"  skipped a filing ({type(e).__name__})")
                continue
            for code in "PS" if f else ():
                if f[code]:
                    g = groups.setdefault((f["cik"], f["owner"], code), {**f, "by": defaultdict(float), "n": 0.0, "filed": d})
                    for k, v in f[code].items():
                        g["by"][k] += v
                    g["n"] += f["shares"][code]
    big = sorted(((sum(g["by"].values()), k, g) for k, g in groups.items()), key=lambda t: -t[0])
    out, used = [], set()
    # Buys say more than sales, and planned sales say the least, so buys go first.
    for v, (cik, _, code), g in sorted(big, key=lambda t: (t[1][2] != "P", t[2]["plan"], -t[0])):
        if v < MIN_VALUE or cik in used or len(out) >= limit:
            continue
        c = _company(cik, get)
        if c.get("category", "").replace("<br>", " ").lower().strip()[:23] != "large accelerated filer":
            continue                                # keeps to companies with at least $700 million of stock in public hands
        used.add(cik)
        out.append(_story(v, code, g, c))
    log(f"Read {seen} Form 4 filings from the last {days} days; {len(out)} big enough to use")
    return out


def _story(v, code, g, c):
    sic = int(c.get("sic") or 0)
    cat = next((n for a, b, n in SIC if a <= sic <= b), "public company")
    ds = sorted(date.fromisoformat(d) for d in g["by"])
    a, b = ds[0], ds[-1]
    who, short = _who(g)
    side = "bought" if code == "P" else "sold"
    plan = " It was set up in advance." if g["plan"] else ""
    cap = who.replace("ten percent", "10%")
    up = lambda s: s[0].upper() + s[1:]
    days = ([[f"{d:%b}", d.day, money_short(g["by"][d.isoformat()])] for d in ds] if len(ds) < 3
            else [[f"{a:%b}", a.day, "first"], [f"{b:%b}", b.day, "last"]])
    name = _clean(c.get("name") or g["company"])
    return {"id": f"{g['ticker'].lower()}-{b}-{code.lower()}", "company": name, "category": cat, "ticker": g["ticker"], "side": side, "value": v, "days": days,
            "span": (b - a).days + 1, "price": None,
            "buyer": {"name": short, "initials": short[:1], "say": f"{up(who)}.{plan}", "cap": f"{up(cap)}.{plan}", "short_say": f"It's {who}.{plan}", "short_cap": f"It's {cap}.{plan}",
                      "rows": [["Name on the form", g["owner"].title()], ["Role", short]]},
            "filing": {"say": "That's straight from the filing.", "cap": "That's straight from the filing.",
                       "rows": [["Shares", f"{g['n']:,.0f}"], ["Total", money_short(v)], ["Role", short], ["Form filed", f"{g['filed']:%b} {g['filed'].day}, {g['filed'].year}"]]},
            "screenshot": None, "facts": [v, *g["by"].values(), g["n"], a.day, b.day, a.year, 10, (b - a).days + 1, g["filed"].day, g["filed"].year],
            "checked": None, "good_until": (date.today() + timedelta(8)).isoformat(), "sources": [f"SEC Form 4 for {name}, filed {g['filed']}"]}


if __name__ == "__main__":
    for s in stories():
        print(s["company"], "|", s["category"], "|", s["side"], money_cap(s["value"]), "|", money_words(s["value"]), "|", s["buyer"]["short_cap"], say(s["span"]), "days")
