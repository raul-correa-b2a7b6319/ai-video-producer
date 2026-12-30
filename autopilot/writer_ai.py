"""Optional: have Claude reword the template script so videos don't all sound the same. Costs money per run; off by default.

Claude only rewrites words. The shots, the figures and the end card stay fixed, and the same guard checks every line.
"""
import copy
import os

from . import brand, guard, scripts

MODEL = os.environ.get("CLAUDE_MODEL", "")        # a model id from Anthropic's documentation
RULES = f"""You rewrite short vertical video scripts for {brand.NAME}, a free site that ranks public insider-trade filings.
Rewrite each spoken line so it sounds like a person talking fast to a friend. Keep the order, the meaning and the number of lines.
Rules:
- Use only the figures already in that line. Spell numbers out in "say"; write them as digits in "cap". Both must have the same words otherwise.
- Never tell anyone to buy or sell, predict a price, mention returns or accuracy, or accuse anyone of wrongdoing.
- If the company's name is hidden in the first lines, keep it hidden until the line that reveals it.
- Keep the warning line's meaning and the last line exactly as they are.
- Don't make it longer than it is now."""


def _schema():
    from pydantic import BaseModel

    class Line(BaseModel):
        say: str
        cap: str

    class Script(BaseModel):
        lines: list[Line]
    return Script


def _ask(client, prompt):
    r = client.beta.messages.parse(
        model=MODEL, max_tokens=16000, system=RULES, messages=[{"role": "user", "content": prompt}],
        output_config={"effort": "medium"}, output_format=_schema(),
        betas=["server-side-fallback-2026-07-01"], fallbacks="default")     # a declined request is retried on another model
    return r.parsed_output if r.stop_reason == "end_turn" else None


def write(story, hook, findings, client=None, length="long"):
    """-> a script, or None to use the template."""
    base = scripts.write(story, hook, length)
    if client is None:
        if not MODEL:
            print("  Claude writer not used (set CLAUDE_MODEL first); using the template")
            return None
        import anthropic
        client = anthropic.Anthropic()
    hints = "; ".join(f"{f['label']} ({f['verdict']}, {'better' if f['gap'] > 0 else 'worse'})" for f in findings
                      if f["verdict"] in ("holds up", "early hint")) or "nothing clear yet"
    prompt = f"What past posts suggest: {hints}\n\nScript:\n" + "\n".join(
        f"{i}. say: {x['say']} | cap: {x['cap']}" for i, x in enumerate(base["lines"], 1))
    for _ in range(2):
        try:
            out = _ask(client, prompt)
        except Exception as e:                    # no key, no network, or an answer that doesn't fit the form
            print(f"  Claude writer not used ({type(e).__name__}); using the template")
            return None
        if out is None or len(out.lines) != len(base["lines"]):
            bad = ["wrong number of lines or an unfinished answer"]
        else:
            s = copy.deepcopy(base)
            for a, b in zip(s["lines"], out.lines):
                a["say"], a["cap"] = b.say.strip(), b.cap.strip()
            s["lines"][-1] = copy.deepcopy(base["lines"][-1])
            bad = guard.check(s, s["facts"])
            before = next((i for i, x in enumerate(s["lines"]) if x["scene"] == "reveal"), 0)
            if any(story["company"].lower() in (x["say"] + x["cap"]).lower() for x in s["lines"][:before]):
                bad.append("the company's name came out before the reveal")
            if not bad:
                return s
        prompt += "\n\nThat version was refused: " + "; ".join(bad) + ". Fix it."
    print("  Claude's version broke a rule twice; using the template")
    return None
