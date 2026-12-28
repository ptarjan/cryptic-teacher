#!/usr/bin/env python3
# Does the daily burn review read the burn log, rank width loss against retry loss, and trip only on a real change?
#
#     python3 tests/test_burn_review.py
#
# A fake burn log and fake rows in, segments / ranked list / wake reasons out (tools/burn_review.py).
import datetime
import json
import os
import pathlib
import sys
import tempfile
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _path  # puts tools/ on sys.path
os.environ["CT_CLOUD_DIR"] = tempfile.mkdtemp()   # no live batches in the money
import burn_review as B
from _check import label_last as check, fails


LOG = """23:50 ── 1 at once (held by pressure) · 20 done/h · 0 no-change/h (0%) · 100 queued · rushing, 9 of 25 manual resets left
23:51 ✓ x-1 wrote 30 hints
00:10 ── 10 at once (memory: 3 GB free · rushing) · 100 done/h · 0 no-change/h (0%) · 100 queued · rushing, 8 of 25 manual resets left
00:20 ── waiting: nothing may start right now · usage pace
00:30 ── idle: nothing queued
"""
mtime = datetime.datetime(2026, 11, 20, 0, 31, tzinfo=B.ABT)
lines = B.dated_lines(LOG, mtime)
check([ts.date().isoformat() for ts, _ in lines], ["2026-11-19", "2026-11-19", "2026-11-20", "2026-11-20", "2026-11-20"],
      "a clock that wraps past midnight is the next day")
start = datetime.datetime(2026, 11, 19, 12, 0, tzinfo=B.ABT)
end = datetime.datetime(2026, 11, 20, 1, 0, tzinfo=B.ABT)
segs = B.segments(lines, start, end)
check([(s["width"], s["cap"]) for s in segs], [(1, "pressure"), (10, "memory"), (0, "quota"), (0, "idle")], "width and cap per status line")
check(round(segs[0]["hours"], 3), round(20 / 60, 3), "a status line holds until the next one")
check(round(segs[3]["hours"], 3), round(B.GAP_CAP_MIN / 60, 3), "a status line holds at most GAP_CAP_MIN")
check(B.last_resets(lines, start), 8, "resets left from the last status line")
log = B.summarise_log(segs)
check(log["width_hours"]["1"], round(20 / 60, 2), "hours at width 1")
check(log["width1_cap_hours"], {"pressure": round(20 / 60, 2)}, "width-1 hours split by cap")

for paren, want in [("held by overnight cap 1", "overnight"), ("pace unknown: the last width held", "pace unknown"),
                    ("held by pressure", "pressure"), ("memory: 3 GB free · rushing", "memory"),
                    ("usage pace", "quota"), (None, "none")]:
    check(B.cap_of(paren), want, f"cap_of({paren!r})")
LOG2 = """10:00 ── 1 at once (pace unknown: the last width held) · 5 done/h · 0 no-change/h
10:15 ── 1 at once (held by overnight cap 1) · 5 done/h · 0 no-change/h · rushing
10:30 ── idle: nothing queued
"""
segs2 = B.segments(B.dated_lines(LOG2, datetime.datetime(2026, 11, 20, 10, 31, tzinfo=B.ABT)),
                   datetime.datetime(2026, 11, 20, 9, 0, tzinfo=B.ABT), datetime.datetime(2026, 11, 20, 11, 0, tzinfo=B.ABT))
check(B.summarise_log(segs2)["width1_cap_hours"], {"overnight": 0.25, "pace unknown": 0.25},
      "width 1 held by the unknown pace or a rush's overnight cap is attributed, not 'none'")

fake = {"width1_cap_hours": {"memory": 2.0, "pressure": 1.0, "overnight": 3.0}, "free_rate": 100.0, "width1_rate": 20.0}
w = B.width_losses(fake)
check([(i["key"], i["puzzles_lost"]) for i in w], [("width1:memory", 160.0), ("width1:pressure", 80.0)], "width loss = hours x rate gap")
causes = [{"key": "rule:a", "label": "a", "sessions": 5, "post_fail_usd": 8.0},
          {"key": "rule:muted", "label": "m", "sessions": 9, "post_fail_usd": 50.0}]
items, dropped = B.retry_losses(causes, 0.4, {"rule:muted": {}})
check([(i["key"], i["puzzles_lost"]) for i in items], [("rule:a", 20.0)], "retry loss = post-fail $ / $ per puzzle")
check(dropped, ["rule:muted"], "a no-lever cause is dropped from the actionable list")
check([i["key"] for i in B.rank(w + items)], ["width1:memory", "width1:pressure", "rule:a"], "one ranked list")

# A row of unknown cost (a model with no price) leaves the day's dollars unknown and the rates to the priced rows.
import annotate_ledger as led
day = datetime.datetime(2026, 12, 21, tzinfo=datetime.timezone.utc)
paid = {"end": day.isoformat(), "puzzles": 10, "clues": 200, "cost": 4.0}
real_read, led.read_all = led.read_all, lambda: [paid, dict(paid, cost=None)]
m = B.money(day, day)
check((m["usd"], m["usd_per_clue"], m["usd_per_puzzle"], m["clues"]), (None, 0.02, 0.4, 400), "an unpriced row is not $0")
led.read_all = lambda: [paid, paid]
check(B.money(day, day)["usd"], 8.0, "priced rows add up")
led.read_all = real_read

ok = {"status": "ok", "top_key": "width1:memory", "usd_per_clue": 0.010, "width1_hours": 2.0}
check(B.trips(dict(ok), dict(ok)), [], "an unchanged day is quiet")
check(len(B.trips(dict(ok, top_key="rule:a"), ok)), 1, "a new top item trips")
check(len(B.trips(dict(ok, usd_per_clue=0.0126), ok)), 1, "$/clue up over 25% trips")
check(B.trips(dict(ok, usd_per_clue=0.0124), ok), [], "$/clue up 24% does not")
check(len(B.trips(dict(ok, cloud={"like": {"ratio": 1.26, "clues": 9}}), ok)), 1, "the same kinds of puzzle 26% dearer trips")
check(B.trips(dict(ok, cloud={"like": {"ratio": 1.24, "clues": 9}}), ok), [], "24% dearer does not")
check(len(B.trips(dict(ok, width1_hours=6.5), ok)), 1, "over 6h at width 1 trips")

# Like for like: papers a at 1c and b at 3c a clue, in mixed batches.
import burn_cloud as BC
DAY = 86400


def sent(at, dear=1.0, **clues):
    return {"sent": at, "at": at, "usage": [1], "usd": dear * (clues.get("a", 0) * 0.01 + clues.get("b", 0) * 0.03),
            "puzzles": {f"{k}-1": {"outcome": "landed", "clues": n, "at": at} for k, n in clues.items()}}


def like(batch):
    return BC.like_for_like({**week, "new": batch}, 7 * DAY, 8 * DAY)


week = {str(d): sent(d * DAY, a=900 if d % 2 else 300, b=300 if d % 2 else 900) for d in range(1, 7)}
check(like(sent(7 * DAY, a=30, b=900))["ratio"], 1.0, "a day of the dear paper is no rise")
check(like(sent(7 * DAY, dear=1.3, a=900, b=30))["ratio"], 1.3, "a dearer day of the cheap paper is")
check(like(sent(7 * DAY, c=900)), None, "a paper with no usual price says nothing")
check(len(B.trips({"status": "no-work"}, ok)), 1, "no-work trips")
check(len(B.trips({"status": "error", "error": "boom"}, None)), 1, "error trips with no previous row")
check(B.trips(dict(ok, top_key="rule:a"), None), [], "the first row has nothing to diff against")
d = B.digest(dict(ok, date="2026-11-20", puzzles=10, clues=300, usd=3.0, ranked=[{"label": "L", "puzzles_lost": 5}]), ["new top item"])
check("L = 5 puzzles lost/day" in d, True, "the digest names the top ranked item")

# ---- the waste list (tools/burn_waste.py) and the items file ----
import collections
import burn_waste as W

report = ("ERROR: x\n\nwalkthroughs that only re-narrate their own blocks:\n\nannotate_check times-1: "
          "2 ERROR, 3 warn, 2 re-narrated walkthrough(s), 1 answer leak(s)")
check(W.check_issues(report), ["re-narrated walkthrough(s)", "answer leak(s)"], "a check's final line names its non-ERROR sections")
check(W.check_issues("annotate_check times-1: applied, index refreshed, 1 advisory warn — done"), [], "an advisory finish names none")
check(W.check_issues("annotate_check times-1: clean, index refreshed — done"), [], "a clean finish names none")
check(W.check_issues(""), [], "no report names none")

tot = collections.Counter(usd=100.0, wall_s=6000.0, closing_usd=12.0, closing_wall_s=300.0, closing_turns=50,
                          mend_usd=20.0, mend_wall_s=600.0, keys_usd=2.0, keys_n=1000)
res = {"sessions": 50, "sampled": 50, "candidates": 500, "tot": tot, "first_checks": collections.Counter(units=50, failed=30),
       "refused_kinds": collections.Counter(),
       "rules": {"re-narrated walkthrough(s)": collections.Counter(sessions=30, usd=9.0, wall_s=1200.0, turns=40),
                 "check_surface": collections.Counter(sessions=5, usd=1.0, wall_s=100.0, turns=6)}}
wi, ctx = W.items_of(res)
check([(i["key"], i["weight"]) for i in wi],
      [("rule:re-narrated walkthrough(s)", 0.2), ("closing", 0.12), ("keys", 0.02), ("rule:check_surface", 0.0167)],
      "items rank on the larger of spend share and wall share")
check(ctx["mend_spend_share"], 0.2, "mending is context, not an item")
check("mend" in [i["key"] for i in wi], False, "the aggregate is never raised")

check(W.log_items(11.0, 14.0, 500, 100, tot), [], "live over 75% of the plan raises no width item")
li = W.log_items(6.6, 14.0, 500, 100, tot)
check([(i["key"], round(i["weight"], 2)) for i in li], [("width:live", 0.53), ("skips:crowd", 0.44)],
      "low live sessions raise a width item and a skips item weighted by the skip share")
check(W.log_items(None, 14.0, 5, 5, tot), [], "no live estimate, no log items")
check([i["key"] for i in W.log_items(2.0, 7.0, 0, 100, tot, (34.0, 36.0))], [], "a full cloud covers an idle home slot")
check([i["key"] for i in W.log_items(6.0, 7.0, 0, 100, tot, (0.0, 36.0))], ["width:live"], "an idle cloud counts")
check([(i["key"], i["weight"]) for i in W.log_items(0.0, 7.0, 0, 0, tot, (0.0, 36.0))], [("width:live", 1.0)],
      "both idle")
idle = {"sessions": 0, "sampled": 0, "candidates": 0, "spans": []}
seg = {"width": 5, "start": 0.0, "end": 3600.0, "hours": 1.0, "cloud": (0, 6, 0)}
check((W.live_estimate(idle, [seg]), W.cloud_estimate([seg])), (0.0, (0.0, 36.0)), "no session file is nothing live")
check(W.cloud_estimate([dict(seg, cloud=(5, 6, 20))]), (20.0, 36.0), "live is at most the puzzles still there")
check([W.home_planned([dict(seg, own=n)]) for n in (None, 0, 2, 900)], [5.0, 0.0, 2.0, 5.0],
      "home can run what it has queued, when the rest waits for the cloud")
check(W.log_items(0.0, 0.0, 50, 0, tot, (34.0, 36.0)), [], "a home with nothing of its own is no idle capacity")
check([i["key"] for i in W.log_items(0.0, 0.0, 0, 0, tot, (3.0, 36.0))], ["width:live"], "but an idle cloud beside it is")
owned = B.segments(B.dated_lines("10:00 ── 5 at once (memory) · 9 done/h · 50 queued (0 for home) · weekly 1% used\n"
                                 "10:05 ── 5 at once (memory) · 9 done/h · 50 queued · weekly 1% used\n",
                                 datetime.datetime(2026, 12, 24, 10, 6, tzinfo=B.ABT)),
                   datetime.datetime(2026, 12, 24, 10, 0, tzinfo=B.ABT), datetime.datetime(2026, 12, 24, 10, 10, tzinfo=B.ABT))
check([s["own"] for s in owned], [0, None], "home's share of the queue, as the status line says it")
said = B.segments(B.dated_lines("10:00 ── 5 at once (memory) · cloud 3 of 6 batches out, 38 puzzles there, 1 back/h\n10:05 ── 5 at once (memory)\n",
                                datetime.datetime(2026, 11, 20, 10, 6, tzinfo=B.ABT)),
                  datetime.datetime(2026, 11, 20, 9, 0, tzinfo=B.ABT), datetime.datetime(2026, 11, 20, 11, 0, tzinfo=B.ABT))
check([s["cloud"] for s in said], [(3, 6, 38), (3, 6, 38)], "the cloud as last said")
check([(i["key"], i["puzzles_lost"]) for i in B.cloud_losses({"not_landed": {"puzzles": 36, "usd": 15.6},
                                                             "moved": {"puzzles": 0, "usd": 0.0}})],
      [("cloud:not_landed", 36)], "what the cloud lost is ranked")
check([(i["key"], i["puzzles_lost"]) for i in B.cloud_losses({"not_landed": {"puzzles": 3, "usd": 1.5, "causes": {
          "unknown": {"puzzles": 1, "usd": 0.5}, "the run withdrew its own work": {"puzzles": 2, "usd": 1.0}}}})],
      [("cloud:not_landed:unknown", 1), ("cloud:not_landed:the run withdrew its own work", 2)],
      "a refusal with causes is ranked cause by cause")

LOG = ["09:00 ✗ a-1 skipped: no answers yet", "09:01 ▶ started 3: a-2, a-3, a-4", "09:02 ✓ a-2 wrote 3 hints", "09:03 ✗ a-5 skipped: x"]
ts = datetime.datetime(2026, 12, 10, 9, 0, tzinfo=B.ABT)
dl = B.dated_lines("\n".join(LOG) + "\n", datetime.datetime(2026, 12, 10, 9, 5, tzinfo=B.ABT))
check(W.count_log(dl, ts - datetime.timedelta(hours=1), ts + datetime.timedelta(hours=1)), (2, 3), "skips and starts counted from the log")
check(W.count_log(dl, ts + datetime.timedelta(minutes=2), ts + datetime.timedelta(hours=1)), (1, 0), "only lines inside the window")

today = datetime.date(2026, 12, 10)
seed = {"rule:a": {"state": "in-hand", "date": "2026-12-10"}, "rule:wp": {"state": "awaiting-decision", "date": "2026-12-10"},
        "rule:fx": {"state": "fixed", "date": "2026-12-07", "weight": 0.20}, "rule:fresh": {"state": "fixed", "date": "2026-12-09", "weight": 0.2}}
lst = [{"key": "rule:a", "weight": 0.3}, {"key": "rule:wp: wordplayOnly, but x", "weight": 0.25}, {"key": "rule:fresh", "weight": 0.2},
       {"key": "rule:fx", "weight": 0.19}, {"key": "rule:new", "weight": 0.05}]
check(B.item_state(seed, "rule:wp: wordplayOnly, but x")["state"], "awaiting-decision", "a marked head covers its longer keys")
check(B.item_state(seed, "rule:wpx"), None, "a head matches only before a colon")
check(B.pick_raise(lst, seed, today)["key"], "rule:fx", "in-hand and awaiting items are skipped; a fixed one still at 95% after 3 days comes back")
check(B.pick_raise(lst, seed, today)["why"].startswith("marked fixed 2026-12-07"), True, "the wake says it was marked fixed")
check(B.pick_raise(lst[:3], seed, today), None, "a fixed item under 2 days old is left alone")
check(B.pick_raise([dict(lst[3], weight=0.10)] + lst[4:], seed, today)["key"], "rule:new", "a fixed item that has fallen is not raised")
check(B.pick_raise(lst[:2], seed, today), None, "everything in hand: nothing to raise")
check(B.pick_raise(lst[4:], {}, today)["key"], "rule:new", "an unmarked item is raised")
seeded = B.read_items()
check([seeded[k]["state"] for k in ("rule:re-narrated walkthrough(s)", "width:live", "keys", "rule:wordplay_only_errors", "rule:check_surface")],
      ["in-hand", "in-hand", "awaiting-decision", "awaiting-decision", "awaiting-decision"], "the seed file carries the items in hand")

wr = {"status": "ok", "date": "2026-12-10", "puzzles": 10, "clues": 300, "usd": 3.0, "usd_per_clue": 0.01, "width1_hours": 1.0, "ranked": [],
      "waste": {"live": 6.6, "planned": 14.0, "skips": 500, "starts": 100, "context": {"mend_spend_share": 0.17},
                "sample": {"sessions": 300, "files": 4000}}}
txt = B.digest(wr, ["waste not in hand: L"], dict(lst[4], label="L", spend_share=0.05, wall_share=0.04, evidence="E", why=""))
check(all(s in txt for s in ("Top waste not in hand: L", "5.0% of the day", "Evidence: E", "6.6 of a planned width of 14", "--mark 'rule:new'")), True,
      "the digest names the cause, size, evidence, live width and how to mark it")

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
