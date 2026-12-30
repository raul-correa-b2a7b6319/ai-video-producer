"""python3 -m unittest discover -s tests     (no accounts, keys or network needed)"""
import json
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace as NS
from unittest import mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path[:0] = [ROOT, os.path.join(ROOT, "data")]
import make_sample  # noqa: E402
from autopilot import __main__ as cli, connect, due, edgar, facts, human, guard, learn, plan, scripts, stats, words, writer_ai  # noqa: E402

learn.SHUFFLES = 1000
STORY = next(s for s in facts.load_stories(today="2026-12-30")[0] if s["id"] == "sample-sportswear")
P = lambda n: os.path.join(ROOT, "data", n)


def tmp(text, suffix=".csv"):
    f = tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False, encoding="utf-8")
    f.write(text)
    f.close()
    return f.name


def verdicts(path):
    posts = learn.score(stats.load(path)[0])
    return {r["trait"]: r for r in learn.findings(posts)}


class Stats(unittest.TestCase):
    def test_numbers(self):
        for s, v in {"1.2K": 1200, "3M": 3e6, "45%": 45, "0:23": 23, "1:02:03": 3723, "1,234": 1234, "": None, "--": None}.items():
            self.assertEqual(stats.number(s), v)

    def test_three_platform_headers(self):
        yt = "Content,Video title,Video publish time,Duration,Views,Average percentage viewed (%)\nTotal,,,,99,\nab,Hello,\"Dec 3, 2026\",25,300,71.5\n"
        tt = "Video title,Post time,Total likes,Total comments,Total shares,Total views,Mystery\nHi,2026-12-01,5,1,2,1.5K,9\n"
        ig = "Post ID,Description,Duration (sec),Publish time,Views,Reach,Likes,Shares,Comments,Saves\n1,Yo,20,12/05/2026 18:00,80,70,3,1,0,2\n"
        a, _ = stats.load(tmp(yt), "youtube")
        b, notes = stats.load(tmp(tt), "tiktok")
        c, _ = stats.load(tmp(ig), "instagram")
        self.assertEqual((len(a), a[0]["avg_watch_pct"], a[0]["posted"].day), (1, 71.5, 3))
        self.assertEqual((b[0]["views"], b[0]["shares"]), (1500, 2))
        self.assertIn("Mystery", notes[0])
        self.assertEqual((c[0]["saves"], c[0]["posted"].hour), (2, 18))

    def test_no_views_column(self):
        with self.assertRaises(ValueError):
            stats.load(tmp("Title,Likes\na,1\n"))


class Learn(unittest.TestCase):
    def test_finds_planted_effect(self):
        r = verdicts(P("sample/SAMPLE_stats_with_effects.csv"))["mystery_company"]
        self.assertEqual(r["verdict"], "holds up")
        self.assertGreater(r["gap"], 0)

    def test_rarely_fooled_by_noise(self):
        wrong = 0
        for s in range(40):
            p = tempfile.mktemp(".csv")
            make_sample.save(p, make_sample.rows(0, seed=500 + s))
            wrong += any(r["verdict"] == "holds up" for r in verdicts(p).values())
            os.remove(p)
        self.assertLessEqual(wrong, 6)

    def test_old_posts_alone_never_hold_up(self):
        rows = make_sample.rows(2)
        for r in rows:
            r["posted_at"] = r["posted_at"].replace("2027", "2025")
        p = tempfile.mktemp(".csv")
        make_sample.save(p, rows)
        self.assertNotIn("holds up", {r["verdict"] for r in verdicts(p).values()})

    def test_few_posts(self):
        self.assertEqual({r["verdict"] for r in verdicts(tmp("title,views\nthis toy company,9\nWhy?,8\nhello,5\nyo,3\n")).values()}, {"too few posts"})


class Plan(unittest.TestCase):
    def test_leans_to_winner_but_explores(self):
        f = list(verdicts(P("sample/SAMPLE_stats_with_effects.csv")).values())
        picks = [plan.choose(f, scripts.HOOKS, "opening", seed=s) for s in range(100)]
        first = [x[0]["hook"] for x in picks]
        self.assertGreater(first.count("mystery_company"), 80)
        self.assertTrue(all(x[1]["hook"] == plan.PLAIN for x in picks))

    def test_length_pair_changes_only_length(self):
        a, b = plan.choose([], scripts.HOOKS, "length", seed=1)
        self.assertEqual((a["hook"], a["length"], b["length"]), (b["hook"], "short", "long"))


class Files(unittest.TestCase):
    def test_same_post_in_two_files_is_one_post(self):
        a = "post_id,platform,title,views\nx1,youtube,Hello,1200\n"
        b = "Content,Video title,Video publish time,Duration,Views,Watch time (hours)\nTotal,,,,3,1\n x1,Hello #tag,\"Oct 7, 2026\",12,3,0.01\n"
        p = stats.combine(stats.load(tmp(a))[0] + stats.load(tmp(b))[0])
        self.assertEqual((len(p), p[0]["views"], p[0]["duration_s"], p[0]["posted"].day), (1, 1200, 12, 7))

    def test_daily_totals_are_not_posts(self):
        p, notes = stats.load(tmp('"Date","Video Views","Profile Views","Likes","Comments","Shares"\n"October 5","5000","20","100","5","10"\n'))
        self.assertEqual(p, [])
        self.assertIn("5,000 views", notes[0])


FORM4 = """<SEC-DOCUMENT><ownershipDocument><documentType>4</documentType><issuer><issuerCik>0000001</issuerCik><issuerName>EXAMPLE SHOES INC</issuerName>
<issuerTradingSymbol>EXS</issuerTradingSymbol></issuer><reportingOwner><reportingOwnerId><rptOwnerName>DOE JANE</rptOwnerName></reportingOwnerId>
<reportingOwnerRelationship><isDirector>1</isDirector><isOfficer>true</isOfficer><officerTitle>Chief Executive Officer</officerTitle></reportingOwnerRelationship></reportingOwner>
<aff10b5One>0</aff10b5One><nonDerivativeTable>%s</nonDerivativeTable></ownershipDocument></SEC-DOCUMENT>"""
TX = """<nonDerivativeTransaction><transactionDate><value>%s</value></transactionDate><transactionCoding><transactionCode>%s</transactionCode></transactionCoding>
<transactionAmounts><transactionShares><value>%s</value></transactionShares><transactionPricePerShare><value>%s</value></transactionPricePerShare></transactionAmounts></nonDerivativeTransaction>"""


class Edgar(unittest.TestCase):
    """Made-up filings in the shape of the SEC's Form 4 files."""

    def test_finds_the_big_buy(self):
        from datetime import date
        filing = FORM4 % (TX % ("2026-12-28", "P", 100000, 20) + TX % ("2026-12-29", "P", 50000, 21) + TX % ("2026-12-29", "A", 999999, 0))

        def get(url):
            if url.endswith("form.20261229.idx"):
                return "4      EXAMPLE SHOES INC   1  20261229  edgar/data/1/0000000001-26-000001.txt\n4      DOE JANE   2  20261229  edgar/data/2/0000000001-26-000001.txt\n4/A    X  3  20261229  edgar/data/3/0000000001-26-000002.txt\n"
            if "daily-index" in url:
                return ""
            if "submissions" in url:
                return '{"name": "EXAMPLE SHOES INC", "sic": "3021", "category": "Large accelerated filer"}'
            return filing
        s, = edgar.stories(date(2026, 12, 30), get=get, log=lambda *_: None)
        self.assertEqual((s["company"], s["category"], s["value"], s["span"], s["buyer"]["name"]), ("Example Shoes", "shoe company", 3_050_000, 2, "CEO"))
        for h in scripts.HOOKS:
            for n in ("short", "long"):
                k = scripts.write(s, h, n)
                self.assertEqual(guard.check(k, k["facts"]), [], (h, n))


class Person(unittest.TestCase):
    def test_cuts_a_recording_at_the_pauses(self):
        import numpy as np
        r = np.random.default_rng(0)
        word = lambda d: np.sin(np.arange(int(24000 * d)) * 0.05) * 0.3
        y = np.concatenate([np.zeros(12000), word(1), np.zeros(5000), word(.5), np.zeros(24000), word(2), np.zeros(26000), word(1), np.zeros(9000)])
        cuts = human.split_lines((y + r.normal(0, .002, len(y))).astype("float32"), 3)
        for (a, _), want in zip(cuts, [0.45, 3.16, 6.2]):
            self.assertAlmostEqual(a, want, delta=0.06)
        with self.assertRaises(SystemExit):
            human.split_lines(y.astype("float32"), 6)


class Scripts(unittest.TestCase):
    def test_every_opening_passes_guard(self):
        for h in scripts.HOOKS:
            for n in ("short", "long"):
                s = scripts.write(STORY, h, n)
                self.assertEqual(guard.check(s, s["facts"]), [], h)

    def test_name_stays_hidden(self):
        s = scripts.write(STORY, "mystery_company")
        k = next(i for i, x in enumerate(s["lines"]) if x["scene"] == "reveal")
        self.assertNotIn("Example Sportswear", str(s["lines"][:k]))

    def test_ab_pair_differs_only_in_opening_and_reveal(self):
        a, b = (scripts.write(STORY, h)["lines"][1:] for h in ("mystery_company", "names_company"))
        self.assertEqual([x for x in a if x["scene"] != "reveal"], b)

    def test_guard_refuses(self):
        for text in ("You should buy this now.", "It has an eighty percent win rate.", "Forty million dollars.", "This will skyrocket.", "Guaranteed."):
            s = scripts.write(STORY, "mystery_company")
            s["lines"][2]["say"] = text
            self.assertTrue(guard.check(s, s["facts"]), text)

    def test_numbers_both_ways(self):
        for v in (85_000, 950_000, 3_400_000, 23_000_000, 1_200_000_000):
            self.assertAlmostEqual(words.numbers_in(words.money_words(v))[0], v)
            self.assertAlmostEqual(words.numbers_in(words.money_cap(v))[0], v)

    def test_trades(self):
        t = facts.read_trades(P("sample/SAMPLE_dashboard.txt"))
        self.assertEqual(len(t), 4)                                       # one purchase listed under two share classes
        csv_ = "ticker,type,owner,role,value,first_date,last_date\nEXSE,Sale,Someone,Chief Executive Officer,\"5,500,000\",2026-12-22,2026-12-23\nZZZ,Buy,X,CEO,900000,2026-12-22,\n"
        st, notes = facts.load_stories(P("stories.json"), tmp(csv_), "2026-12-30")
        self.assertIn("Example Sportswear", [s["company"] for s in st])
        self.assertEqual(sum(s["company"] == "Example Security" for s in st), 1)        # the hand-checked one wins
        self.assertIn("ZZZ", notes[0])
        t = facts.story_from_trade(facts.read_trades(tmp(csv_))[0], {"EXSE": ["Example Security", "cybersecurity company"]})
        for h in scripts.HOOKS:
            s = scripts.write(t, h)
            self.assertEqual(guard.check(s, s["facts"]), [], h)

    def test_every_story_on_file_passes_guard(self):
        for st in facts.load_stories(today="2026-12-30")[0] + facts.evergreen():
            s = scripts.write(st, st.get("hook", "question"), "short")
            self.assertEqual(guard.check(s, s["facts"]), [], st["id"])

    def test_stale_story_dropped(self):
        self.assertEqual(facts.load_stories(today="2100-01-01")[0], [])


class Week(unittest.TestCase):
    def run_week(self, *more):
        out = tempfile.mkdtemp()
        cli.main(["week", P("sample/SAMPLE_stats_with_effects.csv"), "--date", "2026-12-30",
                  "--scripts-only", "--made", os.path.join(out, "made.csv"), "--out", out, *more])
        with open(os.path.join(out, "RECORDING-DAY.md"), encoding="utf-8") as f:
            return out, f.read()

    def test_seven_scripts_on_one_page(self):
        out, page = self.run_week()
        self.assertEqual(sum(f.endswith(".script.json") for f in os.listdir(out)), 7)
        for n in range(1, 8):
            self.assertIn(f"\n## {n}. ", page)

    def test_thin_week_uses_explainers(self):
        one = tmp(json.dumps([STORY]), ".json")
        _, page = self.run_week("--stories", one)
        self.assertIn("Congress gets up to 45 days", page)

    def test_recordings_match_by_number(self):
        out, _ = self.run_week()
        rec = tempfile.mkdtemp()
        for n in ("2.mov", "05.m4a", "notes.txt"):
            open(os.path.join(rec, n), "w").close()
        with mock.patch.object(cli, "film") as f:
            cli.film_all(out, rec)
        self.assertEqual([(os.path.basename(a[0][0])[0], os.path.basename(a[0][1])) for a in f.call_args_list], [("2", "2.mov"), ("5", "05.m4a")])


class Drama(unittest.TestCase):
    def test_name_lands_when_it_is_said(self):
        from autopilot import render
        s = {"scene": "reveal", "start": 5.0, "end": 8.0, "params": {"company": "X"}, "words": [("The", 5.0, 5.2), ("company?", 5.2, 5.8), ("Example", 6.1, 6.7)]}
        n = {"scene": "hidden_buy", "start": 0.0, "end": 5.0, "params": {}, "words": [("Someone", 0.1, 0.5), ("$2", 1.0, 1.4)]}
        n, s = render.drama([n, s])
        self.assertAlmostEqual(s["params"]["at"], 0.98)
        self.assertEqual(n["hits"], [1.0])
        self.assertGreater(render.zoom(s, s["hits"][0], 3, False), render.zoom(s, s["hits"][0] - 0.1, 3, False))
        self.assertEqual(render.shake(n, 1.0), (0, 0))


class TikTokContent(unittest.TestCase):
    """The shape of TikTok's own Content file: no year in the dates, a link instead of an id, best posts only."""
    ROWS = ["8200,7693198678189670407,October 5", "4100,7688003485748428807,September 21", "800,7703589063072153607,November 2",
            "600,7706186659292774407,November 9", "400,7695796274410291207,October 12"]

    def load(self, rows):
        p = os.path.join(tempfile.mkdtemp(), "Content.csv")
        with open(p, "w", encoding="utf-8") as f:
            f.write("Time,Video title,Video link,Post time,Total likes,Total comments,Total shares,Total views\n")
            for r in rows:
                v, i, d = r.split(",")
                f.write(f"December 30,Post {i},https://www.tiktok.com/@example/video/{i},{d},5,0,1,{v}\n")
        return stats.load(p)

    def test_reads_it(self):
        posts, notes = self.load(self.ROWS)
        self.assertEqual({p["platform"] for p in posts}, {"tiktok"})
        self.assertEqual(posts[0]["post_id"], "7693198678189670407")
        self.assertEqual(str(posts[0]["posted"].date()), "2026-10-05")        # the year comes from the id
        self.assertTrue(all(p["best_only"] for p in posts))
        self.assertTrue(any("most viewed" in n for n in notes))
        self.assertFalse(any(p.get("best_only") for p in self.load(self.ROWS[::-1])[0]))

    def test_winners_stay_out_of_the_comparison(self):
        from autopilot import __main__ as m
        real, out = stats.load, tempfile.mkdtemp()
        tt = self.load(self.ROWS)[0]
        yt = [dict(tt[0], platform="youtube", post_id=str(i), title=f"Clip {i}", views=100.0 + i, best_only=None) for i in range(12)]
        stats.load = lambda p: (tt + yt, [])
        try:
            posts, _ = m.do_learn(["x"], out, made="none", today="2026-12-30")
        finally:
            stats.load = real
        self.assertEqual({p["platform"] for p in posts}, {"youtube"})
        with open(os.path.join(out, "findings.md"), encoding="utf-8") as f:
            self.assertIn("TikTok's most viewed posts", f.read())

    def test_one_explainer_a_week(self):
        from autopilot import __main__ as m
        ex = [{"title": "Idea A", "hook": "question"}, {"title": "Idea B", "hook": "question"}]
        made = os.path.join(tempfile.mkdtemp(), "made.csv")
        with open(made, "w", encoding="utf-8") as f:
            f.write("made,title\n2026-12-26,Idea A\n")
        self.assertEqual([e["title"] for e in m.unused(ex, made, "2027-01-02")], ["Idea B"])
        self.assertEqual(len(m.unused(ex, made, "2027-03-01")), 2)
        plain = [{"id": str(i)} for i in range(6)]
        roles = [p["role"] for _, p in m.pick_stories(plain, [], [{"role": "A"}, {"role": "B"}], ex)]
        self.assertEqual(roles[:4], ["A", "B", "explainer", "try-out"])
        self.assertEqual(roles[-1], "explainer")


class TikTokDue(unittest.TestCase):
    def file(self, name, text):
        p = os.path.join(tempfile.mkdtemp(), name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return p

    def test_due(self):
        posts = "Video title,Video link,Post time,Total views\nA,https://x/1,2026-12-20,10\n"
        days = self.file("tiktok_overview_2026-12-29.csv", "Date,Video Views,Profile Views,Likes,Comments,Shares\n2026-12-29,5,1,1,0,0\n")
        good = self.file("tiktok_content_2026-11-01_2026-12-29.csv", posts)
        self.assertTrue(due.message([days], "2026-12-30")[0])                  # daily totals don't count
        self.assertFalse(due.message([days, good], "2027-01-12")[0])           # 14 days
        self.assertTrue(due.message([good], "2027-01-13")[0])
        self.assertIn("OVERDUE", due.message([good], "2027-02-01")[1])
        self.assertTrue(due.message([self.file("tiktok.csv", posts)], "2027-01-13")[0])      # no date in the name: newest post


try:
    import pydantic  # noqa: F401
except ImportError:
    pydantic = None


@unittest.skipIf(pydantic is None, "the optional Claude writer isn't installed")
class ClaudeWriter(unittest.TestCase):
    def client(self, change):
        def parse(**k):
            b = scripts.write(STORY, "mystery_company")["lines"]
            ls = [NS(say=x["say"], cap=x["cap"]) for x in b]
            change(ls)
            return NS(stop_reason="end_turn", parsed_output=NS(lines=ls))
        return NS(beta=NS(messages=NS(parse=parse)))

    def test_good_and_bad(self):
        def good(x): x[3].say = x[3].cap = "Okay, who's buying?"
        def bad(x): x[3].say = "You should buy it."
        def leak(x): x[1].say = "Two days of Example Sportswear."
        self.assertEqual(writer_ai.write(STORY, "mystery_company", [], self.client(good))["lines"][3]["say"], "Okay, who's buying?")
        self.assertIsNone(writer_ai.write(STORY, "mystery_company", [], self.client(bad)))
        self.assertIsNone(writer_ai.write(STORY, "mystery_company", [], self.client(leak)))


class Connect(unittest.TestCase):
    """Made-up replies in the shape the platforms' own docs show. Not a test against the live services."""

    def test_youtube(self):
        def get(url, params, headers, timeout):
            j = {"channels": {"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "U"}}}]},
                 "playlistItems": {"items": [{"contentDetails": {"videoId": "v1"}}]},
                 "videos": {"items": [{"id": "v1", "snippet": {"title": "T", "publishedAt": "2026-12-01T00:00:00Z"},
                                       "contentDetails": {"duration": "PT1M5S"}, "statistics": {"viewCount": "100"}}]},
                 "reports": {"rows": [["v1", 10, 20, 30.7, 2, 1]]}}[url.split("/")[-1]]
            return NS(status_code=200, json=lambda: j)
        env = {"YOUTUBE_CLIENT_ID": "a", "YOUTUBE_CLIENT_SECRET": "b", "YOUTUBE_REFRESH_TOKEN": "c"}
        with mock.patch.dict(os.environ, env), mock.patch("requests.get", get), \
                mock.patch("requests.post", return_value=NS(status_code=200, json=lambda: {"access_token": "t"})):
            p, _ = stats.load(connect.pull("youtube", tempfile.mkdtemp()))
        self.assertEqual((p[0]["views"], p[0]["duration_s"], p[0]["avg_watch_pct"], p[0]["shares"]), (100, 65, 30.7, 2))

    def test_instagram(self):
        for token, host in (("IGabc", "graph.instagram.com"), ("EAAabc", "graph.facebook.com")):
            with self.subTest(host):
                self.instagram(token, host)

    def instagram(self, token, host):
        seen = set()

        def get(url, params, headers, timeout):
            seen.add(url.split("/")[2])
            if url.endswith("assigned_instagram_accounts"):
                j = {"data": [{"id": "77", "username": "someone"}, {"id": "88", "username": "example"}]}
            elif url.endswith("insights"):
                j = {"data": [{"name": n, "values": [{"value": v}]} for n, v in (("views", 50), ("saved", 3), ("ig_reels_avg_watch_time", 9000))]}
            else:
                j = {"data": [{"id": "1", "caption": "Cap\nmore", "media_product_type": "REELS", "timestamp": "2026-12-01T10:00:00+0000", "like_count": 4}]}
            return NS(status_code=200, json=lambda: j)
        with mock.patch.dict(os.environ, {"INSTAGRAM_TOKEN": token, "INSTAGRAM_USERNAME": "example"}), mock.patch("requests.get", get):
            p, _ = stats.load(connect.pull("instagram", tempfile.mkdtemp()))
        self.assertEqual((p[0]["views"], p[0]["saves"], p[0]["avg_watch_s"], p[0]["shares"]), (50, 3, 9, None))
        self.assertIsNotNone(p[0]["posted"])
        self.assertEqual(seen, {host})

    def test_errors_hide_the_token(self):
        with mock.patch("requests.get", return_value=NS(status_code=401, json=lambda: {"error": {"message": "bad"}})):
            with self.assertRaises(RuntimeError) as e:
                connect._get("https://graph.instagram.com/me", {}, "SECRET")
        self.assertNotIn("SECRET", str(e.exception))


if __name__ == "__main__":
    unittest.main()
