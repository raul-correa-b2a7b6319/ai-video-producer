"""Write a script: pick an opening, then fill the same proven body with checked facts.

A script is a list of lines. Each line has what the voice says, what the caption shows, and which shot is on screen.
"""
from . import brand
from .words import money_cap, money_words, say

# Opening -> the matching trait in tags.py, so results on new posts feed straight back into the comparison.
HOOKS = ["mystery_company", "names_company", "unfair", "question"]


def L(say_, scene, cap=None, pause=0.16, **params):
    return {"say": say_, "cap": cap or say_, "scene": scene, "pause": pause, "params": params}


def _opening(hook, s):
    v, c, m, side, co = money_words(s["value"]), s["category"], money_cap(s["value"]), s["side"], s["company"]
    card = dict(category=c, value=s["value"], side=side)
    if hook == "mystery_company":
        return [L(f"Someone just {side} {v} of this {c}.", "hidden_buy", f"Someone just {side} {m} of this {c}.",
                  head=f"Someone just {side} *{m}* of *this* *company*", **card)]
    if hook == "names_company":
        return [L(f"Someone just {side} {v} of {co}.", "hidden_buy", f"Someone just {side} {m} of {co}.",
                  head=f"Someone just {side} *{m}* of *{co.replace(' ', '* *')}*", company=co, **card)]
    if hook == "unfair":
        return [L("Congress gets up to forty five days to report a stock trade.", "versus", "Congress gets up to 45 days to report a stock trade.",
                  pause=0.05, head="Time to report a *stock* *trade*", part=1,
                  rows=[["Congress", 45, "days", "red"], ["Company insiders", 2, "business days", "green"]]),
                L("Company insiders get two.", "versus", "Company insiders get 2.", head="Time to report a *stock* *trade*", part=2,
                  rows=[["Congress", 45, "days", "red"], ["Company insiders", 2, "business days", "green"]]),
                L(f"So look at this one. {v[0].upper() + v[1:]} of one {c}.", "hidden_buy", f"So look at this one. {m} of one {c}.",
                  head=f"*{m}* of one {c}", **card)]
    if hook == "question":
        verb = "buys" if side == "bought" else "sells"
        once = " at once" if s.get("span", len(s["days"])) == 1 else ""
        return [L(f"Who {verb} {v} of this {c}{once}?", "hidden_buy", f"Who {verb} {m} of this {c}{once}?",
                  head=f"Who {verb} *{m}* of this company?", **card)]
    raise ValueError(f"No opening called {hook}")


TITLES = {"mystery_company": "Someone just {side} {m} of this {c}", "names_company": "Someone just {side} {m} of {co}",
          "unfair": "Congress gets up to 45 days to report a trade. Insiders get 2", "question": "Who {verb} {m} of this {c}?"}


def write_custom(story):
    """A story whose shots were written for it (data/stories.json, "lines"). The checker still reads every word."""
    lines = [L(x["say"], x["scene"], x.get("cap"), x.get("pause", 0.12), **x.get("params", {})) for x in story["lines"]]
    lines.append(_end_card())
    return _pack(story, story["hook"], story["title"], lines, "short")


def _end_card(pause=0.7):
    return L(f"{brand.SPOKEN}. It's free.", "cta", f"{brand.SITE}. It's free.", head="See who's *buying* and *selling*", pause=pause)


def write_short(s, hook):
    """About 12 to 16 seconds: the fact, who, the company, one honest line, the site."""
    lines = _opening(hook, s)[-1:] if hook != "unfair" else _opening(hook, s)
    b = s["buyer"]
    who = b.get("short_say") or b["say"]
    if hook != "unfair":                            # that opening is long already
        lines.append(L(who, "buyer", b.get("short_cap") or b.get("cap") or who, 0.12, name=b["name"], initials=b["initials"], rows=b["rows"]))
    if hook != "names_company":
        lines.append(L(f"The company? {s['company']}.", "reveal", head="The company?", company=s["company"], ticker=s["ticker"], pause=0.2))
    if s["side"] == "bought":
        lines.append(L("Don't just copy it. Big investors get it wrong too.", "caution", head="Don't just *copy* *it*", sub="Big investors get it wrong too"))
    else:
        lines.append(L("That alone doesn't mean trouble. People sell for all kinds of reasons.", "caution", head="Doesn't always mean *trouble*",
                       sub="People sell for all kinds of reasons"))
    lines.append(_end_card())
    return _pack(s, hook, _title(s, hook), lines, "short")


def _title(s, hook):
    return TITLES[hook].format(side=s["side"], m=money_cap(s["value"]), c=s["category"], co=s["company"], verb="buys" if s["side"] == "bought" else "sells")


def _pack(s, hook, title, lines, length):
    caption = (f"{title}{'' if title[-1] in '.?!' else '.'}\n\n{s.get('caption', 'From public SEC filings.')} See who's buying and selling, free: {brand.SITE}\n"
               "Not financial or investment advice.\n\n#stocks #insidertrades #investing")
    return {"id": f"{s['id']}--{hook}--{length}", "story": s["id"], "hook": hook, "length": length, "title": title, "post_caption": caption,
            "lines": lines, "facts": s["facts"] + ([45, 2] if hook == "unfair" else []), "sources": s["sources"], "checked": s.get("checked")}


def write(story, hook, length="long"):
    if story.get("lines"):
        return write_custom(story)
    if length == "short":
        return write_short(story, hook)
    s, lines = story, _opening(hook, story)
    hidden = hook != "names_company"
    n = s.get("span", len(s["days"]))
    if n > 1:
        lines.append(L(f"In {say(n)} days.", "days", f"In {n} days.", head=f"In just *{say(n)}* *days*",
                       days=s["days"], pause=0.7))
    if s.get("price"):
        p = s["price"]
        lines.append(L(p["say"], "price", p["cap"], head="The stock trades *around*", price=p["show"], sub=p["sub"]))
    lines.append(L("So who's buying?" if s["side"] == "bought" else "So who's selling?", "big", pause=0.3,
                   text="So who's *buying?*" if s["side"] == "bought" else "So who's *selling?*"))
    b = s["buyer"]
    lines.append(L(b["say"], "buyer", b.get("cap"), name=b["name"], initials=b["initials"], rows=b["rows"]))
    if hidden:
        lines.append(L(f"And the company? {s['company']}.", "reveal", head="And the company?", company=s["company"], ticker=s["ticker"], pause=0.3))
    f = s["filing"]
    lines.append(L(f["say"], "filing", f["cap"], head="Straight from the *filing*", rows=f["rows"]))
    if s["side"] == "bought":
        lines.append(L("That's not a reason to copy it. Big investors get it wrong too.", "caution", head="Not a reason to *copy* *it*",
                       sub="Big investors get it wrong too"))
    else:
        lines.append(L("That doesn't mean something's wrong. People sell for all kinds of reasons.", "caution", head="Doesn't mean something's *wrong*",
                       sub="People sell for all kinds of reasons"))
    if s.get("screenshot"):
        lines.append(L(f"Filings like this are public. {brand.NAME} ranks them for free.", "search", head="Public filings, *ranked* *for* *free*",
                       image=s["screenshot"], note=f"Real screen from {brand.SITE}"))
    else:
        lines.append(L(f"Filings like this are public. {brand.NAME} ranks them for free.", "big", text=f"Filings are public. *{brand.NAME}* ranks them *free*", size=112))
    lines.append(L(f"{brand.SPOKEN}. No account needed.", "cta", f"{brand.SITE}. No account needed.", head="See who's *buying* and *selling*", pause=0.9))
    return _pack(s, hook, _title(s, hook) + " (the full story)", lines, "long")      # titles differ so stats can tell the pair apart
