"""Describe each post by simple yes/no traits read from its title (plus length, voice and call to action when given)."""
import re

from . import brand

# These traits were chosen by this date after reading a channel's old titles and lengths next to their views. Posts that
# suggested a pattern can't also prove it, so only posts published after this date can turn a hint into "holds up".
RULES_DATE = "2026-12-30"

BIG_NAMES = ("musk|buffett|berkshire|nvidia|intel|apple|tesla|amazon|meta|google|microsoft|disney|nike")
RULES = {
    # trait: (plain name, pattern)
    "mystery_company": ("Hides the company name (\"this drilling company\")",
                        r"\b(this|the|that)\b[\w\s]{0,25}\b(company|home builder|business|chain|bank|maker)\b"),
    "big_name": ("Names a famous person or brand", rf"\b({BIG_NAMES})\b"),
    "dollar_amount": ("Puts a dollar amount in the title", r"\$\s?\d|\b\d+(\.\d+)?\s?(million|billion|k)\b"),
    "buying": ("Someone is buying", r"\b(buy|buys|buying|bought|bough)\b"),
    "selling": ("Someone is selling", r"\b(sell|sells|selling|sold)\b"),
    "politics": ("Politics or politicians", r"\b(trump|pelosi|politici?ans?|congress|senate|white house)\b"),
    "unfair": ("\"They're getting away with it\" anger",
               r"getting? away|while they|not fair|unfair|rigged"),
    "question": ("Asks a question", r"\?|^(why|how|what|who|is|are|can)\b"),
    "explainer": ("Explains how something works",
                  r"^(how|what is|why is|here'?s why|history)|explained"),
    "meme": ("Meme or bragging", r"to the moon|money glitch|stonks"),
    "names_brand": (f"Says {brand.NAME} in the title", re.escape(brand.NAME.lower())),
}
LABELS = {k: v[0] for k, v in RULES.items()}
LABELS.update({"under_16s": "15 seconds or shorter", "over_45s": "Longer than 45 seconds", "voice_ai": "AI voice", "cta_save": "Asks people to save it"})
# One main hook per post, first match wins. These are the hooks the script writer can produce.
HOOK_ORDER = ["mystery_company", "politics", "unfair", "meme", "names_brand", "explainer", "big_name", "dollar_amount", "question"]


def tag(post):
    t = re.sub(r"#\w+", "", post.get("title") or "").strip().lower()
    out = {k: bool(re.search(rx, t)) for k, (_, rx) in RULES.items()}
    if post.get("hook") in RULES:                # videos made here say which opening they used
        out[post["hook"]] = True
    if post.get("duration_s"):
        out["under_16s"] = post["duration_s"] <= 15.9
        out["over_45s"] = post["duration_s"] > 45
    if post.get("voice"):
        out["voice_ai"] = post["voice"].lower().startswith("ai")
    if post.get("cta"):
        out["cta_save"] = "save" in post["cta"].lower()
    out["hook"] = post.get("hook") or next((h for h in HOOK_ORDER if out.get(h)), "other")
    return out
