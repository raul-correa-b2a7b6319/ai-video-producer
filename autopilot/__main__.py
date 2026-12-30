"""python3 -m autopilot <command>

  learn  STATS...            compare past posts, write findings.md
  week   STATS... [options]  the whole run: learn, pick openings, write scripts, make and check the videos
  film   SCRIPT RECORDING    remake a video with your own voice, and your face if the recording is a video
  film   WEEK_FOLDER FOLDER  the same for a whole recording session: 1.mov goes with script 1, 2.mov with script 2
  make   FOLDER              make the videos for scripts that are already written, exactly as they are
  due    [STATS...]          is a new TikTok file due?
  pull   youtube|instagram   save your own post stats to a CSV (needs keys, see README)
  login  youtube             one-time Google sign-in on your own computer
  template                   print an empty stats sheet to fill in
"""
import argparse
import csv
import json
import os
import re
import sys
from datetime import date

from . import due, facts, feedback, guard, human, learn, plan, report, scripts, stats

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MADE = os.path.join(ROOT, "data", "made.csv")
_key = lambda s: re.sub(r"[^a-z0-9]", "", re.sub(r"#\w+", "", (s or "").lower()))[:60]


MATURE_DAYS = 3      # younger posts are still collecting views, so they'd look like flops


def read_stats(paths, made=MADE, today=None):
    posts, notes = [], []
    for p in paths:
        a, b = stats.load(p)
        posts += a
        notes += b
    posts = stats.combine(posts)
    blank = [p for p in posts if p["views"] is None]
    if blank:
        notes.append(f"{len(blank)} posts left out: no view count in any file")
        posts = [p for p in posts if p["views"] is not None]
    now = date.fromisoformat(today) if today else date.today()
    young = [p for p in posts if p["posted"] and 0 <= (now - p["posted"].date()).days < MATURE_DAYS]
    if young:
        notes.append(f"{len(young)} posts under {MATURE_DAYS} days old were left out: they are still collecting views")
        posts = [p for p in posts if p not in young]
    if os.path.exists(made):                 # videos made here already know their own opening
        known = {_key(r["title"]): r for r in csv.DictReader(open(made, encoding="utf-8"))}
        for p in posts:
            r = next((r for k, r in known.items() if k and _key(p["title"]).startswith(k)), None)
            if r:
                p["hook"], p["voice"] = r["hook"], r["voice"]
    if not posts:
        raise SystemExit("No posts with views were found in those files.")
    return posts, notes


def do_learn(paths, out, made=MADE, today=None):
    posts, notes = read_stats(paths, made, today)
    best = [p for p in posts if p.get("best_only")]          # a list of winners has nothing to compare them with
    if len(best) < len(posts):
        posts = [p for p in posts if not p.get("best_only")]
    learn.score(posts)
    rows = learn.findings(posts)
    os.makedirs(out, exist_ok=True)
    names = ", ".join(os.path.basename(p) for p in paths)
    label = names + (" (SAMPLE numbers, made up)" if "sample" in " ".join(paths).lower() else "")
    open(os.path.join(out, "findings.md"), "w", encoding="utf-8").write(report.findings_md(posts, rows, notes, label, best))
    with open(os.path.join(out, "team_feedback.md"), "w", encoding="utf-8") as f:
        f.write(feedback.feedback_md(feedback.team_feedback(posts, rows, notes, best)))
    return posts, rows


def do_week(a):
    out = a.out or os.path.join(ROOT, "out", a.date)
    posts, rows = do_learn(a.stats, out, a.made, a.date)
    print(f"Read {len(posts)} posts. Findings: {out}/findings.md")
    stories, notes = facts.load_stories(a.stories, a.trades, a.date, a.sec)
    for n in notes:
        print(" ", n)
    if not stories:
        raise SystemExit("No usable story. Add one to data/stories.json or pass --trades.")
    test = a.test or ("length" if date.fromisoformat(a.date).isocalendar().week % 2 else "opening")      # take turns, one question a week
    plain = [st for st in stories if not st.get("lines")]
    own = [st for st in stories if st.get("lines")]
    picks = pick_stories(plain, own, plan.choose(rows, scripts.HOOKS, test, a.seed) if plain else [], unused(facts.evergreen(), a.made, a.date))
    batch = []
    for st, p in picks:
        if len(batch) == a.count:
            break
        s = None
        if a.writer == "claude" and not st.get("lines"):
            from . import writer_ai
            s = writer_ai.write(st, p["hook"], rows, length=p["length"])
        s = s or scripts.write(st, p["hook"], p["length"])
        bad = guard.check(s, s["facts"])
        if bad:
            print(f"  NOT made, {s['id']}: " + "; ".join(bad))
            continue
        s.update(role=p["role"], why=p["why"], n=len(batch) + 1)
        s["id"] = f"{s['n']}--{s['id']}"               # the number ties a video, its script and its recording together
        with open(os.path.join(out, s["id"] + ".script.json"), "w", encoding="utf-8") as f:
            json.dump(s, f, indent=1, ensure_ascii=False)
        with open(os.path.join(out, s["id"] + ".read-aloud.md"), "w", encoding="utf-8") as f:
            f.write(human.read_aloud(s))
        print(f"  {p['role']}: {s['title']}  [{p['why']}]")
        batch.append(s)
    if len(batch) < a.count:
        print(f"  Only {len(batch)} of {a.count} videos: add checked stories to data/stories.json for more.")
    with open(os.path.join(out, human.RECORDING_DAY), "w", encoding="utf-8") as f:      # one page for one sitting
        f.write(human.recording_day(batch, a.date))
    ready = []
    if not a.scripts_only:
        from . import check, render
        for s in batch:
            f = os.path.join(out, s["id"] + ".mp4")
            render.make(s, f, a.voice)
            info, bad = check.check_file(f)
            print(f"  {os.path.basename(f)}: {info['seconds']}s, {info['MB']} MB, {'OK' if not bad else 'PROBLEMS: ' + '; '.join(bad)}")
            if not bad:
                ready.append(s)
        new = not os.path.exists(a.made)
        had = set() if new else {(r["made"], r["title"]) for r in csv.DictReader(open(a.made, encoding="utf-8"))}
        with open(a.made, "a", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(["made", "title", "hook", "voice", "role", "file", "length"])
            for s in ready:
                if (a.date, s["title"]) in had:
                    continue                                    # the same day was run twice
                w.writerow([a.date, s["title"], s["hook"], "ai " + a.voice, s["role"], s["id"] + ".mp4", s["length"]])
    with open(os.path.join(out, "to_post.md"), "w", encoding="utf-8") as fh:
        fh.write("# Ready for you to look over\n\nNothing has been posted. Keep each title as written: that's how next week's stats find their video.\n")
        fh.write("\nPost one a day, in this order. Videos 1 and 2 are a test pair, so give them the same time of day.\n")
        fh.write("\n" + due.message(a.stats, a.date)[1] + "\n")
        for s in ready or batch:
            fh.write(f"\n## {s['n']}. {s['title']}\n\n- File: {s['id']}.mp4\n- Role: {s['role']}\n- Why: {s['why']}\n- Facts checked: {s['checked'] or 'not by hand, straight from the trade record'}\n"
                     f"- Sources: {'; '.join(s['sources'])}\n- Switch on the AI-generated label (the voice is AI).\n\n```\n{s['post_caption']}\n```\n")
    print(f"Done: {len(ready)} of {len(batch)} videos passed every check. {out}/to_post.md")
    print(f"Scripts for one recording session: {out}/{human.RECORDING_DAY}")
    print(due.message(a.stats, a.date)[1])
    return ready


def unused(explainers, made, today, days=56):
    """Leave out explainers made in the last eight weeks."""
    if not os.path.exists(made):
        return explainers
    with open(made, encoding="utf-8") as f:
        had = {r["title"] for r in csv.DictReader(f) if 0 < (date.fromisoformat(today) - date.fromisoformat(r["made"])).days < days}
    return [e for e in explainers if e["title"] not in had]


def pick_stories(plain, own, pair, explainers=()):
    """The test pair first, then one explainer, then the stories with a twist and the plain ones in turn. Spare explainers fill a thin week.

    The explainer has a fixed place so the week always has one video about the idea, not about one trade.
    """
    out = [(plain[0], p) for p in pair]
    twist = [(st, {"hook": st["hook"], "length": "short", "role": "its own story", "why": "a fresh angle, so the test pair isn't the only idea this week"}) for st in own]
    tries = ["question", "names_company", "unfair", "mystery_company"]
    more = [(st, {"hook": tries[i % 4], "length": "short", "role": "try-out", "why": "gives a less used opening a turn"}) for i, st in enumerate(plain[1:])]
    broad = [(st, {"hook": st["hook"], "length": "short", "role": "explainer", "why": "the big idea, not one trade, so the week isn't all single stories"}) for st in explainers]
    out += broad[:1]
    for i in range(max(len(twist), len(more))):
        out += twist[i:i + 1] + more[i:i + 1]
    out += broad[1:]
    return out


def make_all(folder, out, voice):
    """The same scripts give the same videos, so a second computer never ends up with a different set."""
    from . import check, render
    os.makedirs(out, exist_ok=True)
    failed = 0
    for f in sorted(f for f in os.listdir(folder) if f.endswith(".script.json")):
        with open(os.path.join(folder, f), encoding="utf-8") as fh:
            s = json.load(fh)
        bad = guard.check(s, s["facts"])
        if not bad:
            render.make(s, os.path.join(out, s["id"] + ".mp4"), voice)
            info, bad = check.check_file(os.path.join(out, s["id"] + ".mp4"))
        failed += bool(bad)
        print(f"  {s['id']}: {'OK' if not bad else 'PROBLEMS: ' + '; '.join(bad)}")
    return failed


def film_all(week, folder):
    """Match each numbered recording to its script."""
    todo = {}
    for f in sorted(os.listdir(week)):
        m = re.match(r"(\d+)--.*\.script\.json$", f)
        if m:
            todo[int(m[1])] = os.path.join(week, f)
    recs = {int(m[1]): os.path.join(folder, f) for f in sorted(os.listdir(folder)) if (m := re.match(r"0*(\d+)\D*\.(mov|mp4|m4v|webm|m4a|mp3|wav|aac|ogg)$", f, re.I))}
    if not set(recs) & set(todo):
        raise SystemExit("No recordings matched. Name them by script number, like 1.mov and 2.mov.")
    for n in sorted(todo):
        if n not in recs:
            print(f"  {n}: no recording, so the AI voice version stays")
            continue
        try:
            film(todo[n], recs[n])
        except SystemExit as e:                               # one bad take shouldn't stop the other six
            print(f"  {n}: NOT made. {e}")


def film(script, recording):
    import tempfile
    from . import check, render
    with open(script, encoding="utf-8") as f:
        s = json.load(f)
    s["id"] += "--person"
    out = os.path.join(os.path.dirname(os.path.abspath(script)), s["id"] + ".mp4")
    with tempfile.TemporaryDirectory() as tmp:
        render.make(s, out, speaker=human.speaker(recording, tmp))
    info, bad = check.check_file(out)
    print(f"{out}: {info['seconds']}s, {'OK' if not bad else 'PROBLEMS: ' + '; '.join(bad)}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="autopilot", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("learn")
    p.add_argument("stats", nargs="+")
    p.add_argument("--out", default=os.path.join(ROOT, "out", "findings"))
    p = sub.add_parser("week")
    p.add_argument("stats", nargs="+")
    p.add_argument("--stories")
    p.add_argument("--trades", help="CSV or pasted dashboard text")
    p.add_argument("--sec", action="store_true", help="find fresh stories in the SEC's own filings feed")
    p.add_argument("--test", choices=["opening", "length"], help="what the A/B pair tests; by default they take turns each week")
    p.add_argument("--count", type=int, default=7)
    p.add_argument("--voice", default="af_heart")
    p.add_argument("--writer", choices=["template", "claude"], default="template")
    p.add_argument("--scripts-only", action="store_true")
    p.add_argument("--seed", type=int)
    p.add_argument("--date", default=date.today().isoformat())
    p.add_argument("--made", default=MADE)
    p.add_argument("--out")
    for c in ("pull", "login"):
        p = sub.add_parser(c)
        p.add_argument("platform", choices=["youtube", "instagram"] if c == "pull" else ["youtube"])
        p.add_argument("--out", default=os.path.join(ROOT, "data", "real"))
    p = sub.add_parser("make")
    p.add_argument("folder")
    p.add_argument("--out")
    p.add_argument("--voice", default="af_heart")
    p = sub.add_parser("due")
    p.add_argument("stats", nargs="*")
    p = sub.add_parser("film")
    p.add_argument("script", help="one .script.json, or the week's folder")
    p.add_argument("recording", help="one recording, or a folder of them")
    sub.add_parser("template")
    a = ap.parse_args(argv)
    if a.cmd == "learn":
        _, rows = do_learn(a.stats, a.out)
        for n in ("findings.md", "team_feedback.md"):
            with open(os.path.join(a.out, n), encoding="utf-8") as f:
                print(f.read())
    elif a.cmd == "week":
        do_week(a)
    elif a.cmd == "film":
        film_all(a.script, a.recording) if os.path.isdir(a.script) else film(a.script, a.recording)
    elif a.cmd == "make":
        return make_all(a.folder, a.out or a.folder, a.voice)
    elif a.cmd == "due":
        real = os.path.join(ROOT, "data", "real")
        print(due.message(a.stats or [os.path.join(real, f) for f in sorted(os.listdir(real))] if os.path.isdir(real) else [])[1])
    elif a.cmd == "template":
        print(report.template_csv(), end="")
    else:
        from . import connect
        if a.cmd == "login":
            connect.login_youtube()
        else:
            print("Saved", connect.pull(a.platform, a.out))


if __name__ == "__main__":
    sys.exit(main())
