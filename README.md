# AI Video Producer

It studies how past videos did, picks what to try next, writes the scripts, and edits finished vertical videos with an AI voice, captions, zooms, music and sound effects.

> This is a copy without real data, because the original runs for my company, NuroStock. The brand, companies, people, trades and stats in it are made up. The filings reader gets real public filings from the SEC when you run it with `--sec`.

![Shots from one finished video, one per second](docs/sample.jpg)

*One picture per second, from a video this repository made with its sample data. [Watch it with sound](docs/sample.mp4).*

## What it does

1. **Analyzes past posts.** Reads exports from YouTube, Instagram and TikTok, and scores each post against the posts around it.
2. **Picks what to try next.** Thompson sampling chooses the week's opening from what the numbers show so far.
3. **Finds stories.** Reads the SEC's Form 4 filings feed, or takes stories you've checked yourself.
4. **Writes the scripts.** Then refuses any script that gives advice, promises a result, or uses a number that isn't in the checked facts.
5. **Edits the videos.** Voice, shots, word-by-word captions, zooms, music and sound effects, in 1080x1920.
6. **Checks each file.** Size, length, loudness, black or frozen picture, and silent gaps.
7. **Learns again.** Each video remembers which opening it used, so next week's stats feed the next choice.

It never posts anything. A person watches each video and uploads it.

## Try it

You need Python 3.12 or newer and ffmpeg.

```
bash setup.sh        # once: packages and the free voice
python3 -m autopilot week data/sample/SAMPLE_stats_with_effects.csv
```

The videos, scripts and findings land in `out/<date>/`. To see only the analysis:

```
python3 -m autopilot learn data/sample/SAMPLE_stats_with_effects.csv
```

## The machine learning part

**Scoring (`learn.py`).** A post is compared with the typical post on the same platform, and its views with the five posts before and after it, because an account's reach drifts. Watch time counts most (35%), then shares and saves (20%), link clicks (20%), views (15%), likes and comments (10%). A missing number is never counted as zero.

**Testing for luck (`learn.py`).** For each trait, like "hides the company name", the scores are shuffled 5,000 times to see how often chance gives the same gap. Checking many traits at once makes a lucky one likely, so the results are corrected with Benjamini-Hochberg. A pattern only counts as "holds up" when posts published after the traits were chosen show it too.

**Choosing (`plan.py`).** Each opening has a belief: how much better or worse than usual it does, and how unsure that is. Thompson sampling draws one random value from each belief and films the highest. Openings with little evidence still get turns, and clear losers fade out. Each week also has an A/B pair that differs in one thing.

**Voice (`voice.py`).** The speech comes from Kokoro, an open neural text-to-speech model, running on your own computer.

**Optional rewriting (`writer_ai.py`).** Claude can reword the scripts. The same checks apply to every line it writes. It's off by default.

### What it can and can't show

- The comparison shows what went together with more views. Only the A/B pairs test what causes it.
- About 16 posts of each kind are needed to spot a big difference reliably, and about 63 for a medium one.
- On made-up posts with no pattern at all, "holds up" was wrong in about 1 test run in 20.

## What's in here

| Part | Job |
|---|---|
| `autopilot/stats.py`, `tags.py`, `learn.py` | Read the stats, sort posts by simple traits, compare them, test for luck |
| `autopilot/plan.py` | Pick what to test this week |
| `autopilot/edgar.py`, `facts.py` | Find and hold the week's stories |
| `autopilot/scripts.py`, `guard.py`, `writer_ai.py` | Write the script, then refuse anything unsafe or unchecked |
| `autopilot/voice.py`, `sound.py`, `scenes.py`, `draw.py`, `render.py` | Voice, music and effects, shots, captions, final file |
| `autopilot/human.py` | Put a real person's voice or face in |
| `autopilot/feedback.py`, `report.py` | Advice for the team, and the findings in plain words |
| `autopilot/check.py` | Check the finished file |
| `autopilot/brand.py` | The name and address on the end card |
| `stats-sheet/` | A Google Sheet script that pulls YouTube and Instagram stats every morning |
| `data/sample/` | Invented numbers. One file has patterns hidden in it, the other has none |

## Time complexity, and where each part comes from

P = past posts, T = traits, S = shuffles (5,000), V = videos, F = frames in a video, C = processor cores.

| Step | Time | Why |
|---|---|---|
| Read stats | O(P) | each row is read once |
| Score posts | O(P log P) | posts are sorted by date, and each looks at 10 neighbours |
| Compare traits | O(S x P x (T + log P)) | each shuffle reorders P posts, then every trait is averaged over them |
| Pick openings | O(H) | one random draw for each of H openings, then the highest wins |
| Read SEC filings | O(G) | each of the week's G filings is opened once |
| Draw the videos | O(V x F x pixels / C) | every pixel of every frame is touched once, and the cores share the frames |

Drawing takes almost all of the time.

## Use your own stats

Put exports in `data/real/`, which Git ignores, and pass them in:

```
python3 -m autopilot week data/real/* --sec
```

- **YouTube Studio:** Advanced mode, Export current view.
- **Instagram:** Meta Business Suite, Insights, Content, Export data.
- **TikTok:** View Analytics, the Content tab, download.
- **By itself, every morning:** the Google Sheet in `stats-sheet/` for YouTube and Instagram.

`--sec` finds stories in public filings. Set `SEC_CONTACT` to your email first, because the SEC asks programs to say who they are. Nobody has checked those stories by hand, so read them before posting.

Keys belong in environment variables, repository secrets or the sheet's Script properties. Never in this folder.

## Put a person in it

Record the scripts in `RECORDING-DAY.md`, one file each, named by number (`1.mov`, `2.mov`). Then:

```
python3 -m autopilot film out/<date> my-recordings/
```

The recording replaces the AI voice, and the captions, cuts and sound effects are timed to how the person spoke. A selfie video puts their face in too.

## Not proven yet

- Reading stats straight from Instagram was only tested with made-up replies.
- The face and voice edit was only tested with made-up recordings.
- The Claude rewriter was only tested with a stand-in, not a live call.

## Tests

```
python3 -m unittest discover -s tests
node tests/test_sheet.js
```

Built with Claude. Fonts: Inter, under the SIL Open Font License (`assets/fonts/LICENSE-Inter-OFL.txt`).

Nothing here is financial or investment advice.
