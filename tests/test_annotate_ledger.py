#!/usr/bin/env python3
# Does the cost ledger wake the room only when $/clue drifts or a new cause leads?
#
#     python3 tests/test_annotate_ledger.py
#
# Fake ledger rows in, wake / no-wake decisions out (tools/annotate_ledger.py).
import datetime
import json
import os
import pathlib
import sys
import tempfile
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _path  # puts tools/ on sys.path
import annotate_audit as A
import annotate_ledger as L
import burn_cloud as B
from _check import label_last_indented as check, fails

# Hermetic: the live /progress/ backlog must not decide these checks. 1,000 clues left makes
# a $0.01/clue cause save $5 (< the $6 fix cost) and a $0.025/clue one $12.50.
CLUES_LEFT = 1000
L.clues_left = lambda mean_clues, days=None: CLUES_LEFT  # set via left(n) below
L.NO_LEVER = pathlib.Path("/nonexistent/annotate_no_lever.json")
L.PENDING_NO_LEVER = pathlib.Path("/nonexistent/annotate_no_lever_pending.json")
L.in_main_checkout = lambda repo=None: False   # CI runs in a main checkout; each check below sets its own

T0 = datetime.datetime(2026, 10, 20, 0, 0, tzinfo=datetime.timezone.utc)
def row(i, per_clue, top="rule:a"):
    end = T0 + datetime.timedelta(hours=i)
    return {"start": (end - datetime.timedelta(hours=1)).isoformat(), "end": end.isoformat(),
            "sessions": 10, "clues": 100, "cost": per_clue * 100, "cost_per_clue": per_clue,
            "top_causes": [{"key": top, "label": top, "sessions": 5, "cost_after_check": 1.0}]}
now = T0 + datetime.timedelta(hours=20)
quiet = {"woken": (T0 - datetime.timedelta(hours=30)).isoformat(), "top": "rule:a"}

flat = [row(i, 0.040) for i in range(1, 7)]
check(L.should_wake(flat, None, quiet, now)[0], None, "flat $/clue, same cause: quiet")
fix2 = (T0 + datetime.timedelta(hours=5.5)).isoformat()
check(L.should_wake(flat, fix2, quiet, now)[0], None, "1 row after a code commit: not yet")
def left(n):
    global CLUES_LEFT
    CLUES_LEFT = n
left(10000)  # $0.01/clue x 10,000 clues x 0.5 = $50 > the $6 fix: the payback wakes
check(L.should_wake(flat, (T0 + datetime.timedelta(hours=4.5)).isoformat(), quiet, now)[0] is not None,
      True, "2 rows after a code commit, big payback: wake")
left(1000)
bad = flat[:5] + [row(6, 0.157)]
check(L.should_wake(bad, None, quiet, now)[0] is not None, True, "one bad row is not averaged away")
thin = dict(row(6, 0.157), clues=20, cost=3.14)
check(L.should_wake(flat[:5] + [thin], None, quiet, now)[0] is not None, True,
      "a thin bad row merges with the row before and still wakes")
check(L.should_wake([dict(thin, clues=10), dict(thin, clues=10)], None, quiet, now)[0], None,
      "under 50 clues even merged: noise, quiet")
redo = dict(bad[-1], sessions=25)
check(L.should_wake(flat[:5] + [redo], None, quiet, now)[0], None,
      "a run of small redo sessions (4 clues each against 10) is not a slowdown")

# ...but many sessions of a clue or two each are tails running unbagged (12-21), whatever the baseline
solo = dict(row(6, 0.057), sessions=322, clues=365)
check("not bagging" in (L.unbagged(flat + [solo], {}, now) or ""), True, "322 sessions, 365 clues: wake")
check(L.unbagged(flat + [dict(solo, clues=9000)], {}, now), None, "28 clues a session: quiet")
check(L.unbagged(flat + [dict(solo, sessions=5, clues=6)], {}, now), None, "five small sessions: quiet")
check(L.unbagged([], {}, now), None, "no rows: quiet")
hours_ago = lambda h: {"unbagged": (now - datetime.timedelta(hours=h)).isoformat()}
check((L.unbagged([solo], hours_ago(1), now) is None, L.unbagged([solo], hours_ago(4), now) is None),
      (True, False), "told an hour ago: quiet; still going four hours on: wake again")

# 33% over best; the 0.010 rise is over 2 sigma (0.0094) of the six rolling levels
worse = [row(i, 0.030) for i in range(1, 3)] + [row(i, 0.040) for i in range(3, 7)]
check(L.should_wake(worse, None, quiet, now)[0] is not None, True, "rolling 33% over best: wake")
fix = (T0 + datetime.timedelta(hours=3.5)).isoformat()
check(L.should_wake(worse, fix, dict(quiet, commit=fix), now)[0], None,
      "rows before the last annotate-code commit do not set the best level")
left(10000)
check(L.should_wake(worse, fix, quiet, now)[0] is not None, True,
      "big payback 3 rows after a new annotate-code commit: wake for the next cause")
left(1000)

mild = [row(i, 0.040) for i in range(1, 4)] + [row(i, 0.043) for i in range(4, 7)]
check(L.should_wake(mild, None, quiet, now)[0], None, "7.5% over best: quiet")

# run-to-run noise: a rise over the best that the rolling levels' own spread explains stays quiet
noisy = [row(i, c) for i, c in enumerate([0.040, 0.050, 0.036, 0.052, 0.038, 0.047], 1)]
w = L.should_wake(noisy, None, quiet, now)
check(w[0], None, "noisy rows: rise within 2 sigma of the rolling levels does not wake")
check("run-to-run noise" in w[1], True, "the no-wake message names the noise gate")
step = [row(i, 0.030) for i in range(1, 6)] + [row(i, 0.050) for i in range(6, 9)]
check("noise" in (L.should_wake(step, None, quiet, now)[0] or ""), True, "clear step up wakes and states the noise band")

left(10000)
check(L.should_wake(flat, None, quiet, now)[0] is not None, True, "big payback, flat $/clue: wake")
# no-lever: the room investigated the cause and found nothing to fix.
today = now.date().isoformat()
nl = {"rule:a": {"per_clue": 0.01, "date": today, "count": 3}}
check(L.should_wake(flat, None, quiet, now, nl)[0], None, "no-lever cause, same $/clue: quiet")
check("investigated 3 times, last " + today in L.should_wake(flat, None, quiet, now, nl)[1], True,
      "a muted cause is mentioned as investigated N times, last <date>")
check(L.should_wake(worse, fix, quiet, now, nl)[0], None,
      "no-lever holds across a new annotate-code commit (11-19: no lapse on commits)")
check(L.should_wake(flat, None, quiet, now, {"rule:a": {"per_clue": 0.0066, "date": today}})[0] is not None,
      True, "no-lever cause whose $/clue rose past 1.5x the recorded: wakes again")
check(L.should_wake(flat, None, quiet, now, {"rule:a": {"per_clue": 0.0070, "date": today}})[0], None,
      "no-lever cause under 1.5x the recorded $/clue: quiet")
check(L.should_wake(flat, None, quiet, now, {"rule:b": {"per_clue": 0.01, "date": today}})[0] is not None,
      True, "no-lever on a different cause does not mute this one")
rec = {"per_clue": 0.01, "date": "2026-11-01"}
d14, d15 = datetime.datetime(2026, 11, 15, 12, tzinfo=datetime.timezone.utc), datetime.datetime(2026, 11, 16, 12, tzinfo=datetime.timezone.utc)
check((L.muted(rec, 0.01, d14), L.muted(rec, 0.01, d15)), (True, False), "muted for 14 days, then lapses")
check(L.muted(rec, 0.0149, d14), True, "under 1.5x: muted")
check(L.muted(rec, 0.015, d14), False, "at 1.5x: lifted")
check(L.muted(None, 0.01, d14), False, "no record: not muted")
check(L.investigated({"date": "2026-11-01"}), "investigated 1 time, last 2026-11-01", "an old record counts once")
# each prior investigation adds $6 to the assumed fix cost: $0.01 x 1,000 x 0.5 = $5 here
left(2400)   # saving $12: worth the $6 fix, not worth $12 (count 1) or $18
check(L.should_wake(flat, None, quiet, now)[0] is not None, True, "no record: $12 saving beats the $6 fix")
check(L.should_wake(flat, None, quiet, now, {"rule:a": {"per_clue": 0.001, "date": "2026-01-01", "count": 1}})[0],
      None, "after one investigation the fix costs $12: $12 saving is not worth it")
left(10 ** 9)   # a big backlog, so the saving beats any fix cost and facts is the dict
check(L.should_wake(flat, None, quiet, now)[1]["fix_cost"], 6.0, "no record: the base fix cost")
check(L.should_wake(flat, None, quiet, now, {"rule:a": {"per_clue": 0.001, "date": "2026-01-01", "count": 2}})[1]["fix_cost"],
      18.0, "two investigations: the base plus $12")
# the horizon is the clues the burn does in 30 days: flat rows do 100 clues an hour
check(L.burn_clues_per_day(flat), 2400.0, "burn pace from the recent rows' clues/hour")
left(10 ** 9)
_, facts = L.should_wake(flat, None, quiet, now)
check(facts["left"], 2400.0 * 30, "payback horizon capped at 30 days of burn")
left(1000)   # saving $5 is under the $6 fix, so no wake and facts is the reason string: cheapen the fix to see the facts
fix_cost, L.FIX_COST = L.FIX_COST, 1.0
_, facts = L.should_wake(flat, None, quiet, now)
L.FIX_COST = fix_cost
check(facts["left"], 1000, "a smaller backlog still bounds it")
# a not-worth-fixing wake drops the instruction to spawn a fixer
cheap_facts = {"cur": 0.04, "best": 0.03, "saving": 1.0, "left": 100, "per_clue": 0.01, "fix_cost": 12.0,
               "rate": 0.5, "investigated": "investigated 2 times, last 2026-11-01"}
t = L.work_order("why", cheap_facts, worse, ("abc123", "x", "Annotate fix"))
check(("Sonnet worker" in t, "not worth a fix" in t, "investigated 2 times" in t), (False, True, True),
      "not worth fixing: no 'have one Sonnet worker fix it', and the investigation count shows")
with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    saved = L.NO_LEVER
    L.NO_LEVER = d / "data" / "nl.json"
    check(L.read_no_lever(), {}, "no repo file: empty book")
    rows5 = [row(i, 0.04) for i in range(1, 4)]
    r1 = L.mark_no_lever("rule:a", rows5, (None, None, None), now)
    r2 = L.mark_no_lever("rule:a", rows5, (None, None, None), now)
    check((r1["count"], r2["count"]), (1, 2), "re-marking the same key counts the investigation")
    # The burn's worktree has only the pushed repo book: a record from another checkout reaches it
    # through the pending book outside every checkout.
    saved_p = L.PENDING_NO_LEVER
    L.PENDING_NO_LEVER = d / "pending.json"
    L.mark_no_lever("rule:a", rows5, (None, None, None), now)
    L.NO_LEVER = d / "burn" / "nl.json"
    L.NO_LEVER.parent.mkdir()
    L.NO_LEVER.write_text(json.dumps({"rule:a": {"date": "2000-01-01", "count": 1}}))
    check(L.read_no_lever()["rule:a"]["count"], 3, "a pending record newer than the repo book's wins")
    L.NO_LEVER.write_text(json.dumps({"rule:a": {"date": "2999-01-01", "count": 9}}))
    check(L.read_no_lever()["rule:a"]["count"], 9, "an older pending record never undoes a newer pushed one")
    # In the main checkout the tracked file stays untouched; only the pending cache is written.
    L.NO_LEVER = d / "main" / "nl.json"
    L.PENDING_NO_LEVER = d / "pending2.json"
    L.in_main_checkout = lambda repo=None: True
    L.mark_no_lever("rule:a", rows5, (None, None, None), now)
    check((L.NO_LEVER.exists(), "rule:a" in json.loads(L.PENDING_NO_LEVER.read_text())), (False, True),
          "main checkout: pending cache only, tracked file not written")
    L.in_main_checkout = lambda repo=None: False
    L.mark_no_lever("rule:a", rows5, (None, None, None), now)
    check(json.loads(L.NO_LEVER.read_text())["rule:a"]["count"], 2, "worktree: tracked file written with pending folded in")
    L.PENDING_NO_LEVER = saved_p
    L.NO_LEVER = saved
left(1000)

recent = {"woken": (now - datetime.timedelta(minutes=30)).isoformat(), "top": "rule:a"}
check(L.should_wake(worse, None, recent, now)[0], None, "woken 30 min ago: 1h cooldown holds")

cheap = [row(i, 0.020) for i in range(1, 4)] + [row(i, 0.021) for i in range(4, 7)]
check(L.should_wake(cheap, None, quiet, now)[0], None, "at the $0.022 target: quiet")

def hot(r, spend):
    return dict(r, top_causes=[dict(r["top_causes"][0], cost_after_check=spend)])
burning = cheap[:5] + [hot(cheap[5], 2.5)]
check("$0.0125/clue" in (L.should_wake(burning, None, quiet, now)[0] or ""), True,
      "under target but the top cause saves $6.25 > the $6 fix (1,000 clues left): wake")
check(L.should_wake(burning, None, recent, now)[0], None, "under target, burning, but inside the 1h cooldown: quiet")
check(L.should_wake(cheap[:5] + [hot(cheap[5], 1.9)], None, quiet, now)[0], None,
      "under target and the saving $5.75 is under the $6 fix: quiet")

text = L.work_order("why", {"cur": 0.04, "best": 0.03}, worse, ("abc123", "x", "Annotate fix"))
check(all(s in text for s in ("$0.040", "rule:a", "abc123", "ONE Sonnet worker")), True,
      "the work order carries the rows, top cause, last commit and the instruction")

# 10-24: the alert named 93e60a8b958 as the last annotate-code commit while two fixes to
# the refusal in tools/wordplay.py had landed: the evaluator and the check modules count.
check([p for p in ("tools/wordplay.py", "tools/wordplay_parse.py", "tools/wordplay_values.py",
                   "tools/wordplay_check.py", "tools/apply_annotations.py", "tools/annotate_check.py",
                   "tools/find_answer_leaks.py") if p not in L.CODE_PATHS and not p.startswith("tools/annotate")],
      [], "the evaluator and the modules the checks import are annotate code")

# 10-24: the payback said ~7.8M clues left: backlog + filing inflow x horizon (290k puzzles)
# exceeded the 153k puzzles known but not hinted. Filing cannot outrun the corpus.
import progress
_nt, _fs, _rt = progress.nested_totals, progress.funnel_series, progress.rate
progress.nested_totals = lambda d: (175657, 79515, 62662, 47558, 22379)
progress.funnel_series = lambda days, i: i
progress.rate = lambda s, n: 585.0 if s == 4 else 952.0
back, inflow, hor = L.backlog_counts({"2026-10-23": {}})
progress.nested_totals, progress.funnel_series, progress.rate = _nt, _fs, _rt
check(round(back + inflow * hor), 175657 - 22379, "backlog + inflow never exceeds known less hinted")

# 12-10: progress.py's chain grew a sixth link and the alert, unpacking five, never ran.
check(L.backlog_counts({"2026-12-09": {"a": [100, 90, 40, 30, 20, 50, 10, 25]}})[0], 20,
      "the backlog reads progress.py's own totals, whatever links they have")

# Hint-backfill rows (kind "hint") are their own line in the ledger: the review reports their
# $/clue apart, and no wake rule or window ever counts them with annotation's.
check(A.session_kind("Annotate these crosswords in this one session: a-1 a-2. Read"), "annotate", "a bag is annotation")
check(A.session_kind("These crosswords are already annotated, and their hints are fine"), "hint", "a shape/blog bag is hint backfill")
check(A.session_kind("In this repo, add the missing features to every annotated clue in @PATH@"), "hint", "a field backfill is hint backfill")
check(A.session_kind("Fix the validator"), None, "other runs are neither")
res = {"since": "a", "until": "b", "sessions": 3, "puzzles": 4, "clues": 40, "cost": 2.0,
       "cost_per_clue": 0.05, "turns_per_clue": 1.0, "first_fail": None, "causes": []}
hrow = L.make_row(res, "abc", L.HINT)
check(hrow["kind"], "hint", "a hint row carries kind=hint")
check("kind" in L.make_row(res, "abc"), False, "an annotation row has no kind field, as before")
mixed = flat + [hrow, dict(hrow, cost=100.0, end=(T0 + datetime.timedelta(hours=9)).isoformat())]
with tempfile.TemporaryDirectory() as d:
    path = pathlib.Path(d) / "ledger.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in mixed))
    check(len(L.read_ledger(path)), len(flat), "read_ledger returns annotation rows only")
    check(len(L.read_ledger(path, kind=L.HINT)), 2, "hint rows are read on request")
rep = L.report(mixed)
check(round(rep["annotate"]["cost_per_clue"], 4), 0.04, "annotate $/clue ignores hint rows")
check(round(rep["hint"]["cost_per_clue"], 4), round(102.0 / 80, 4), "hint $/clue is its own")

# 11-21 (Paul: "Price isn't the thing to optimized. It is wall time"): rows with wall time are
# judged in wall s/clue, the top cause is the one adding the most wall minutes, the payback
# counts burn hours against agent-minutes, and an acknowledged cause stays quiet.
def wrow(i, wall_min, top="rule:a", cause_min=6.0, sessions=5):
    r = row(i, 0.040, top)
    r["wall_min"] = wall_min
    r["top_causes"] = [{"key": top, "label": top, "sessions": sessions, "cost_after_check": 1.0,
                        "wall_after_check_min": cause_min}]
    return r
left(10 ** 6)
wflat = [wrow(i, 100.0) for i in range(1, 7)]   # 100 min over 100 clues = 60 s/clue
check(L.wall_level(wflat[:1]), 60.0, "wall s/clue is session wall over clues")
check(L.wall_level([wflat[0], row(9, 0.04)]), None, "a window with a row lacking wall time is judged in dollars")
check(L.cause_wall(wflat, "rule:a"), (3.6, 6.0, 0.5), "cause: 6 min over 100 clues = 3.6 s/clue, 6 min/h, 5/10 sessions")
reason, facts = L.should_wake(wflat, None, quiet, now)
check((facts["timed"], round(facts["saving_h"], 2), facts["fix_min"]), (True, round(3.6 * min(1e6, L.burn_clues_per_day(wflat) * L.PAYBACK_DAYS) * 0.5 / 3600, 2), 30.0),
      "payback counted in burn hours over a 30 agent-min fix")
check(("s/clue after check" in reason, "agent-min fix" in reason, "$" in reason.split("fix")[0]), (True, True, True),
      "reason speaks wall time with dollars as a side column")
wbad = wflat[:5] + [wrow(6, 200.0)]
left(100)   # payback too small to wake on its own, so the wall regression decides
check(L.should_wake(wflat, None, quiet, now)[0], None, "flat wall time, small backlog: quiet")
told = L.should_wake(wbad, None, quiet, now)[1]["slow"].ratio
check(round(told, 2), 2.0, "200 min for what the runs before took 100 for: 2x")
check(L.should_wake(wbad, None, dict(quiet, commit=None, slow=told), now)[0], None, "same slow level already told: quiet")
check(L.should_wake(wbad, None, dict(quiet, commit=None, slow=told / 1.2), now)[0] is not None, True, "20% slower than told: wake")
check((L.should_wake(wbad, None, quiet, now)[0] or "").startswith("slow: 120.0 s/clue, 2.00x"), True,
      "a run slower than its like wakes even with $/clue flat")
# Real rows (end, sessions, puzzles, clues, wall minutes). Whole puzzles take 3-4 s a clue, bags of a clue a
# puzzle 11-20, and s/clue alone woke the room on 12-21 23:20 and 12-22 00:34 for being bags.
REAL = [
    ("12-20T19:31", 34, 34, 995, 55.82), ("12-20T20:33", 40, 40, 1295, 70.28), ("12-20T21:38", 156, 159, 4832, 230.8),
    ("12-20T21:52", 18, 18, 630, 27.58), ("12-20T22:12", 12, 12, 376, 19.8), ("12-20T22:23", 16, 16, 462, 28.68),
    ("12-20T23:12", 25, 25, 656, 44.57), ("12-20T23:39", 100, 100, 3114, 205.11), ("12-21T00:39", 278, 280, 8152, 558.54),
    ("12-21T00:58", 87, 89, 1549, 100.08), ("12-21T01:38", 289, 309, 6293, 374.89), ("12-21T02:42", 256, 258, 7650, 509.51),
    ("12-21T03:13", 136, 136, 4060, 276.12), ("12-21T03:29", 59, 59, 1796, 132.18), ("12-21T04:07", 31, 31, 908, 60.38),
    ("12-21T04:42", 33, 33, 988, 65.0), ("12-21T05:55", 226, 237, 430, 107.43), ("12-21T06:43", 128, 128, 74, 51.32),
    ("12-21T07:39", 297, 308, 428, 132.19), ("12-21T08:11", 143, 143, 151, 57.68), ("12-21T08:28", 60, 60, 57, 20.55),
    ("12-21T09:28", 322, 341, 365, 124.94), ("12-21T10:24", 142, 159, 250, 61.14), ("12-21T10:42", 90, 90, 114, 33.68),
    ("12-21T15:41", 85, 99, 123, 31.47), ("12-21T17:43", 21, 236, 389, 455.88), ("12-21T18:23", 11, 187, 121, 36.66),
    ("12-21T18:38", 24, 221, 264, 49.35), ("12-21T19:20", 5, 133, 38, 22.69), ("12-21T19:45", 5, 104, 19, 17.58),
    ("12-21T20:05", 11, 170, 201, 39.49), ("12-21T20:17", 10, 215, 223, 55.0), ("12-21T21:29", 9, 201, 143, 52.86),
    ("12-21T22:01", 20, 63, 432, 50.7), ("12-21T22:18", 14, 14, 306, 40.7), ("12-21T23:02", 20, 100, 567, 68.02),
    ("12-21T23:20", 8, 150, 224, 42.4), ("12-21T23:45", 11, 206, 287, 54.88), ("12-21T23:56", 8, 154, 200, 38.46),
    ("12-22T00:05", 6, 113, 126, 28.3), ("12-22T00:22", 7, 113, 160, 33.08), ("12-22T00:34", 5, 123, 91, 30.43),
    ("12-22T00:53", 10, 213, 197, 57.75), ("12-22T02:11", 9, 137, 255, 34.77), ("12-22T02:29", 6, 113, 150, 27.61),
    ("12-22T03:31", 23, 396, 566, 93.63), ("12-22T04:26", 16, 214, 525, 114.85), ("12-22T05:37", 23, 336, 626, 172.25),
    ("12-22T06:07", 8, 138, 265, 80.52), ("12-22T07:21", 29, 297, 857, 100.77), ("12-22T08:06", 21, 181, 592, 62.13),
    ("12-22T08:25", 6, 46, 150, 19.76), ("12-22T09:26", 22, 208, 576, 76.21), ("12-22T10:27", 21, 377, 549, 98.09),
]
def real(last, cost=1.0, **more):
    """The rows up to the one that ends at `last`, the last two of them since the newest code commit:
    should_wake's (reason, facts), judged as that row was written."""
    out = []
    for end, sessions, puzzles, clues, wall in REAL:
        day = f"2026-{end}:00+00:00"
        out.append({"start": out[-1]["end"] if out else "2026-12-20T18:32:00+00:00", "end": day, "sessions": sessions,
                    "puzzles": puzzles, "clues": clues, "cost": cost, "cost_per_clue": cost and cost / clues, "wall_min": wall,
                    "top_causes": [], **more})
        if end == last:
            return L.should_wake(out, out[-2]["end"], {}, L.parse(day))
    raise KeyError(last)
for end, what in [("12-21T23:20", "8 sessions, 150 puzzles, 224 clues at 11.4 s/clue"),
                  ("12-22T00:34", "5 sessions, 123 puzzles, 91 clues at 20.1 s/clue"),
                  ("12-22T10:27", "21 sessions, 377 puzzles, 549 clues at 10.7 s/clue"),
                  ("12-21T06:43", "128 one-clue sessions at 41.6 s/clue")]:
    said = real(end)
    check((said[0], "what earlier runs say" in said[1]), (None, True), f"{what} is what such a run takes: quiet")
for end, ratio, what in [("12-21T17:43", 10, "456 min for 389 clues"), ("12-22T05:37", 1.5, "172 min for 626 clues")]:
    said = real(end)
    check((said[0] or "").startswith("slow: ") and said[1]["slow"].ratio > ratio, True, f"{what}: over {ratio}x its like, wakes")
said = L.should_wake(wbad[-3:], None, quiet, now)
check((said[0], "under 5 earlier runs" in said[1]), (None, True), "too few earlier runs to say: held")
coef, scatter = L.expected_wall([{"wall_min": 2 * s + 0.1 * p + 0.05 * c, "sessions": s, "puzzles": p, "clues": c}
                                 for s, p, c in [(10, 10, 300), (5, 100, 90), (20, 60, 400), (100, 100, 100), (8, 150, 220), (30, 30, 900)]])
check(([round(x, 3) for x in coef], scatter), ([2.0, 0.1, 0.05], L.FIT_FLOOR), "the fit finds what a session, a puzzle and a clue take")

# A model with no price (12-21: Opus 5.6 ran nine rows at "$0"): the cost is unknown, said so, and alarmed once.
said = real("12-22T00:34", cost=None)
check((said[0], "$0" in said[1]), (None, False), "unknown cost: judged in wall time all the same, and never written as $0")
check(L.pooled([{"clues": 10, "cost": 1.0}, {"clues": 10, "cost": None}]), None, "one unknown cost makes the pooled $/clue unknown")
no_price = dict(row(6, 0.04), cost=None, cost_per_clue=None, unpriced=["claude-opus-9-9"])
no_price["top_causes"] = [dict(no_price["top_causes"][0], cost_after_check=None)]
said = L.should_wake([no_price] * 3, None, quiet, now)
check((said[0], "unknown" in said[1]), (None, True), "neither cost nor wall time known: quiet, and says so")
woke = list(L.alarms(flat + [no_price], {}, now))
check((len(woke), "claude-opus-9-9" in woke[0][0], woke[0][1]), (1, True, {"unpriced": ["claude-opus-9-9"]}), "a model with no price wakes, by its id")
check(list(L.alarms(flat + [no_price], woke[0][1], now)), [], "once")
check(list(L.alarms(flat, {}, now)), [], "priced rows: quiet")
rep = L.report(flat + [no_price])["annotate"]
check((round(rep["cost_per_clue"], 4), rep["clues"] - rep["priced_clues"]), (0.04, 100), "the report's $/clue is of the priced clues")
left(10 ** 6)
# a cause's rank is by wall minutes, not dollars or sessions
rank = sorted([{"key": "x", "wall_after_check_min": 1.0, "sessions": 9, "cost_after_check": 5.0},
               {"key": "y", "wall_after_check_min": 4.0, "sessions": 1, "cost_after_check": 0.1}],
              key=lambda c: (-c["wall_after_check_min"], -c["sessions"], -c["cost_after_check"], c["key"]))
check(rank[0]["key"], "y", "most wall time first")
mr = L.make_row({"since": "a", "until": "b", "sessions": 3, "puzzles": 4, "clues": 40, "cost": 2.0,
                 "cost_per_clue": 0.05, "turns_per_clue": 1.0, "first_fail": None, "wall_min": 30.0,
                 "wall_s_per_clue": 45.0, "causes": [{"key": "k", "label": "k", "sessions": 1, "share": 0.3,
                                                      "cost_after_check": 0.1, "wall_after_check_min": 2.5}]}, "abc")
check((mr["wall_min"], mr["top_causes"][0]["wall_after_check_min"]), (30.0, 2.5), "the row records wall time")
# acknowledged cause: quiet until its wall s/clue rises 1.5x or 14 days pass
ack = {"rule:a": {"per_clue": 0.0001, "wall_s_per_clue": 3.6, "date": today, "count": 1}}
check(L.should_wake(wflat, None, quiet, now, ack)[0], None, "acknowledged cause, same wall share: quiet")
check("marked no-lever" in L.should_wake(wflat, None, quiet, now, ack)[1], True, "...and says why")
check(L.should_wake(wflat, None, quiet, now, {"rule:a": dict(ack["rule:a"], wall_s_per_clue=2.0)})[0] is not None,
      True, "wall share 1.8x the acknowledged: re-alerts")
wf = L.should_wake(wflat, None, quiet, now, ack)
text = L.work_order("why", L.should_wake(wflat, None, quiet, now)[1], wflat, ("abc123", "x", "Annotate fix"))
check(all(s in text for s in ("Annotate wall time: 60.0 s/clue", "burn hours", "agent-min to fix",
                              "Optimise WALL TIME", "--no-lever", "ONE Sonnet worker")), True,
      "the work order headlines wall time, pays back in time, and tells the agent to acknowledge")
check("$81" in text or "vs ~$6" in text, False, "the dollar payback framing is gone")

# a cause seen in one session is not named or projected; a named one states its window
one = [dict(r, top_causes=[dict(r["top_causes"][0], key="rule:b", label="rule:b", sessions=1)]) if i == 5 else r
       for i, r in enumerate(wflat)]
one[5]["wall_min"] = 200.0   # a thin cause never wakes on its own payback: the wall regression does
_, f1 = L.should_wake(one, None, quiet, now)
check((f1["thin"], f1["seen"]), (True, 1), "a cause in 1 session is thin")
t1 = L.work_order("why", f1, one, ("abc123", "x", "Annotate fix"))
check(("No recurring cause" in t1, "1 of" in t1, "Payback:" in t1, "Top cause:" in t1), (True, True, False, False),
      "thin cause: no Top cause, no Payback line, counts stated")
check("of sessions (" in text and "runs)" in text, True, "a named cause states its window and counts")

# A row counts each session once, when it has finished (partitioned by END). Fake transcripts in a
# temp CLAUDE dir: a running session is left out and then counted in full by the next row; a killed
# one (no idle marker) is counted once it has been silent long enough; the first row after rows
# written by START does not recount the sessions that started before the last old row's end.
def sess_time(h, m, sec=0):
    return datetime.datetime(2026, 12, 15, h, m, sec, tzinfo=datetime.timezone.utc)

def stamp(t):
    return t.strftime("%Y-%m-%dT%H:%M:%S.000Z")

def msg(t, mid, clues=0, pid="x-1"):
    content = [{"type": "text", "text": "ok"}]
    if clues:
        body = "{\n" + ",\n".join(f'  "{i}-across": {{}}' for i in range(1, clues + 1)) + "\n}"
        content = [{"type": "tool_use", "id": "tu" + mid, "name": "Write",
                    "input": {"file_path": f"/w/tools/_ann_{pid}.json", "content": body}}]
    return {"type": "assistant", "timestamp": stamp(t), "uuid": "u" + mid + stamp(t),
            "message": {"id": mid + stamp(t), "model": "claude-sonnet-4-5", "content": content,
                        "usage": {"input_tokens": 100, "output_tokens": 50}}}

def write_session(path, pid, t0, t1, clues, done, prompt="Annotate the crossword {} in this repo", append=False):
    """A transcript from t0 to t1 (one record each end, one in the middle); the Write of `clues`
    annotations sits at the middle. done: ends with the CLI's undated idle marker."""
    recs = [] if append else [{"type": "user", "timestamp": stamp(t0), "message": {"role": "user", "content": prompt.format(pid)}}]
    recs += [msg(t0 + (t1 - t0) / 2, pid + "m", clues, pid), msg(t1, pid + "e")]
    if done:
        recs.append({"type": "cost-state", "sessionId": pid})
    with open(path, "a" if append else "w") as fh:
        for r in recs:
            fh.write(json.dumps(r) + "\n")
    os.utime(path, (t1.timestamp(), t1.timestamp()))

A.CLAUDE_DIR = pathlib.Path(tempfile.mkdtemp())
tdir = A.CLAUDE_DIR / "projects" / "-t-cryptic-x"
tdir.mkdir(parents=True)
A._SESSION_CACHE_FILE = A.CLAUDE_DIR / "audit-sessions.pickle"
A._LOCK_FILE = A.CLAUDE_DIR / "audit.lock"
A._CACHE_DIR = A.CLAUDE_DIR
A.validator_source = lambda: ""
A.retired_templates = lambda since, templates: {}
L.LEDGER = A.CLAUDE_DIR / "ledger.jsonl"
L.MIN_SESSIONS = 2

a = lambda n: str(tdir / (n + ".jsonl"))
# the last old row (no `basis`) ended 04:00; "old" started before that and was counted there
L.LEDGER.write_text(json.dumps({"start": "2026-12-15T03:00:00+00:00", "end": sess_time(4, 0).isoformat(),
                                "sessions": 5, "clues": 28, "cost": 1.0}) + "\n")
write_session(a("old"), "old-1", sess_time(3, 50), sess_time(4, 10), 30, True)
write_session(a("s1"), "s1-1", sess_time(4, 5), sess_time(4, 15), 10, True)
write_session(a("s2"), "s2-1", sess_time(4, 6), sess_time(4, 20), 12, True)
write_session(a("k"), "k-1", sess_time(4, 0, 30), sess_time(4, 1, 30), 5, False)      # killed: no marker
write_session(a("r"), "r-1", sess_time(4, 10), sess_time(4, 28), 0, False)            # still running
write_session(a("h"), "h-1", sess_time(4, 8), sess_time(4, 12), 7, True,
              prompt="In this repo, add the missing hints of {}")
clock1 = sess_time(4, 40)
with A._exclusive():
    row1 = L._record(clock1, None, None, False, clock=clock1)
check((row1["sessions"], row1["clues"], row1["wall_min"]), (3, 27, 25.0),
      "row 1 holds the finished sessions only: not the old row's, not the running one")
check(row1["end"], sess_time(4, 28).isoformat(), "row 1 ends where the running session's last record is")
check(row1.get("basis"), "end", "new rows say they are partitioned by end")
hint1 = [r for r in L.read_ledger(kind="hint")]
check([(r["sessions"], r["clues"]) for r in hint1], [(1, 7)], "the hint row counts its finished session")

# the running session finishes (and a new one runs and finishes): row 2 takes them whole
write_session(a("r"), "r-1", sess_time(4, 28), sess_time(4, 50), 20, True, append=True)
write_session(a("n"), "n-1", sess_time(4, 35), sess_time(4, 45), 6, True)
clock2 = sess_time(5, 0)
with A._exclusive():
    row2 = L._record(clock2, None, None, False, clock=clock2)
check((row2["sessions"], row2["clues"], row2["wall_min"]), (2, 26, 50.0),
      "row 2 counts the session that was running, in full, and the new one")
check((row2["start"], row1["sessions"] + row2["sessions"], row1["clues"] + row2["clues"]),
      (row1["end"], 5, 53), "every session counted once across the two rows")
check(len(L.read_ledger(kind="hint")), 1, "no hint session, no second hint row")

# reprice: a row of unknown cost is filled from its transcripts; one with a cost, or too old, is left
rows_now = [json.loads(x) for x in L.LEDGER.read_text().splitlines()]
was = next(r for r in rows_now if r["end"] == row2["end"] and "kind" not in r)
check(was["cost"] > 0, True, "a priced model's row has its cost")
L.LEDGER.write_text("".join(json.dumps(dict(r, cost=None, cost_per_clue=None) if r == was else r) + "\n" for r in rows_now))
check(L.reprice(now=clock2 + datetime.timedelta(days=L.REPRICE_DAYS + 1)), 0, "a row older than REPRICE_DAYS is not looked at")
check((L.reprice(now=clock2, dry_run=True), json.loads(L.LEDGER.read_text().splitlines()[rows_now.index(was)])["cost"]), (1, None),
      "a dry run writes nothing")
check((L.reprice(now=clock2), [json.loads(x) for x in L.LEDGER.read_text().splitlines()]), (1, rows_now), "the row gets its cost back, the others stand")

# finished(): the idle marker plus a grace, else half an hour of silence
fin = lambda done, idle_min: A.finished({"end": sess_time(4, 0), "done": done}, sess_time(4, 0) + datetime.timedelta(minutes=idle_min))
check((fin(True, 1), fin(True, 6), fin(False, 20), fin(False, 31)), (False, True, False, True),
      "finished: marker + grace, or a long silence")

# cloud batches: one reported total is split over cold solves and answered puzzles at what each costs, waste included
when = int(clock2.timestamp())
def cloud_batch(usd, *puzzles):
    return {"sent": when - 3600, "at": when - 600, "usd": usd, "usage": [{"model": "claude-opus-5-6"}],
            "puzzles": {pid: {"outcome": outcome, "clues": n} for pid, outcome, n in puzzles}}
batches = {"cold": cloud_batch(2.0, ("times-1", "landed", 100)), "held": cloud_batch(1.0, ("times-2", "landed", 100)),
           "mixed": cloud_batch(1.5, ("times-3", "not_landed", 50), ("times-4", "landed", 50))}
kinds = {n: B.cloud_kinds(n, b, {"ids": list(b["puzzles"]), "jobs": [
    {"ids": [p], "solve": p in ("times-1", "times-3")} for p in b["puzzles"]]}) for n, b in batches.items()}
got = {(r["batch"], r["kind"]): (r["cost"], r["clues"], r["clues_without"], r["lost"])
       for r in L.cloud_rows(batches, kinds, {"mixed": {"times-4": 2}}, "sha", set(), clock2)}
check((got[("mixed", "cloud-cold")], got[("mixed", "cloud")]), ((1.0, 0, 50, 1), (0.5, 48, 2, 0)),
      "a mixed batch: cold and answered apart, a refused puzzle's cost kept and its clues without a hint")
check([r["batch"] for r in L.cloud_rows(batches, kinds, {}, "sha", {"cold", "held"}, clock2)], ["mixed", "mixed"],
      "a batch is added once")
check(B.cloud_kinds("old", batches["cold"], None), None, "no record of which were cold solves: no row")

# decide_cloud: a dearer batch wakes the room only when the same kinds of puzzle got dearer, not when the papers changed
def cloud_wakes(usual):
    rows = [{"kind": "cloud-cold", "batch": f"b{i}", "sessions": 40, "puzzles": 40, "clues": 1300, "cost": 1300 * c,
             "cost_per_clue": c, "start": (clock2 - datetime.timedelta(hours=9 - i)).isoformat(), "top_causes": [],
             "end": (clock2 - datetime.timedelta(hours=8 - i)).isoformat()} for i, c in enumerate([.013, .013, .013, .013, .013, .02, .02, .02])]
    told, was = [], (L.read_ledger, L.code_commit, L.wake_room.wake, L.STATE)
    L.read_ledger, L.code_commit = lambda kind: rows, lambda: (None, None, None)
    L.wake_room.wake, L.STATE = lambda text, *a, **k: told.append(text) or 0, L.STATE.with_name("cloud_wake_test.json")
    L.STATE.unlink(missing_ok=True)
    try:
        L.decide_cloud({"cloud-cold"}, False, clock2, usual)
    finally:
        L.STATE.unlink(missing_ok=True)
        L.read_ledger, L.code_commit, L.wake_room.wake, L.STATE = was
    return told
check([len(cloud_wakes(u)) for u in (None, {"ratio": 0.9, "clues": 20024}, {"ratio": 1.3, "clues": 20024})], [1, 0, 1],
      "cloud cost: another mix of papers wakes nobody; a real rise, or nothing to compare with, does")

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
