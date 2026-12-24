#!/usr/bin/env python3
# Are cloud batches in the burn's cost and in its "changed nothing" share, each puzzle at its share of its batch,
# and is a home repeat of a cloud puzzle counted as waste and not as a second puzzle?
#
#     python3 tests/test_burn_cloud.py
#
# A made-up batch log in (tools/burn_cloud.py, burn_nothing.py, burn_review.py).
import datetime
import os
import sys
import tempfile
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _path  # puts tools/ on sys.path
os.environ["CT_CLOUD_DIR"] = tempfile.mkdtemp()
import annotate_ledger as led
import burn_cloud as C
import burn_nothing as N
import burn_review as B
import cloud_burn as cb

fails = 0


def check(got, want, what):
    global fails
    if got != want:
        fails += 1
        print(f"FAIL {what}: got {got!r}, want {want!r}")


T = 1_800_000_000
# A million output tokens of Opus 5.6: $20.
usage = [{"model": "claude-opus-5-6", "input": 0, "cache_read": 0, "cache_5m": 0, "cache_1h": 0, "output": 1_000_000}]
rows = [{"at": T, "event": "sent", "batch": "a", "id": p} for p in ("x-1", "x-2", "x-3", "x-4", "x-5")]
rows += [{"at": T + 100, "event": "usage", "batch": "a", "id": "", "usage": usage, "clues": {"x-1": 30, "x-2": 20, "x-3": 10}}]
rows += [{"at": T + 110, "event": "home", "batch": "a", "id": p} for p in ("x-1", "x-2", "x-3")]
rows += [{"at": T + 120, "event": "landed", "batch": "a", "id": "x-1"}, {"at": T + 120, "event": "not-landed", "batch": "", "id": "x-3",
                                                                        "why": "x-3: only 1 of 28 clues hinted"},
         {"at": T + 100, "event": "freed", "batch": "a", "id": "x-4"}, {"at": T + 100, "event": "freed", "batch": "a", "id": "x-5"},
         {"at": T, "event": "sent", "batch": "dead", "id": "y-1"}, {"at": T, "event": "sent", "batch": "out", "id": "y-2"}]

got = C.batches(rows)
check([p["outcome"] for p in got["a"]["puzzles"].values()], ["landed", "pending", "not_landed", "not_back", "not_back"],
      "each puzzle's last word in the log, one with no batch named included")
check(got["a"]["usd"], 20.0, "the batch's total at list price")
end = T + 4 * 3600
m = C.money(got, T - 1, end)
check((m["puzzles"], m["clues"], m["usd"], m["batches"], m["silent_batches"], m["silent_puzzles"]), (2, 50, 20.0, 1, 2, 2),
      "puzzles the money bought; batches with no usage are apart, not $0")
check(m["lost"]["not_landed"],
      {"puzzles": 1, "usd": 4.0, "causes": {"only N of N clues hinted": {"puzzles": 1, "usd": 4.0}}},
      "what home refused is counted by cause, the puzzle and numbers taken out")
check(C.money(got, T - 1, T + 600)["silent_batches"], 0, "a batch still out is not silent")
check(C.classified(got, T - 1, end),
      [("first_hints", 4.0), ("pending", 4.0), ("not_landed", 4.0), ("not_back", 4.0), ("not_back", 4.0)],
      "a refused puzzle costs its share of the batch")
late = C.batches(rows[:5], lambda batch: {"at": T + 50, "usage": usage, "clues": {}})
check((late["a"]["at"], late["a"]["usd"]), (T + 50, 20.0), "a batch with no usage row is read from its branch")
check(C.price([dict(usage[0], model="claude-new-9")]), None, "a model with no price is unknown")

both = N.combine([("first_hints", 16.0)], C.classified(got, T - 1, end))
check((both["usd"], both["nothing_usd"], both["home"]["nothing_usd"], both["cloud"]["nothing_usd"], both["cloud"]["usd"]),
      (32.0, 12.0, 0.0, 12.0, 16.0), "together, home and cloud; a pending puzzle is in neither side of the share")
item = N.item(N.combine([("first_hints", 9.0), ("repeat", 1.0)], [("first_hints", 990.0)]))
check(item and item["weight"], 0.1, "cloud spend does not water home's share down under the limit")


def at(seconds):
    return datetime.datetime.fromtimestamp(T + seconds, datetime.timezone.utc)


def run(seconds):
    return {"start": at(seconds), "end": at(seconds + 60), "usd": 1.0, "wrote": True, "checked": True,
            "last_check_failed": False, "ended": True, "clues": 3,
            "first_user": "Annotate the crossword x-1 in this repo. Its view holds the clues."}


cloud = C.landed(got, T)
check(cloud, [("x-1", T, T + 120)], "what the cloud landed")
repeats = []
# The one commit is the cloud's landing: the home run after it landed nothing of its own.
check(N.classify([run(200)], {"x-1": [(T + 115, "Annotate x-1")]}, cloud, repeats), [("repeat", 1.0)],
      "a home run of a puzzle the cloud landed is a repeat")
check(repeats, [3], "and is told of, with the clues it did again")
repeats = []
check(N.classify([run(10)], {}, cloud, repeats), [("first_hints", 1.0)], "a run before the cloud landed it is not")
check(repeats, [], "nor told of")

day = at(end - T)
real = led.read_all, C.load
led.read_all = lambda: [{"end": day.isoformat(), "puzzles": 10, "clues": 100, "cost": 4.0}]
C.load = lambda: got
row = B.money(at(-1), day)
check((row["home"]["usd_per_puzzle"], row["cloud"]["usd_per_puzzle"], row["cloud"]["usd_per_clue"]), (0.4, 10.0, 0.4),
      "each side's rates")
check((row["puzzles"], row["clues"], row["usd"], row["usd_per_puzzle"]), (12, 150, 24.0, 2.0), "and both together")
B.drop_repeats(row, {"puzzles": 1, "clues": 30})
check((row["puzzles"], row["clues"], row["usd"], row["usd_per_puzzle"], "priced" in row), (11, 120, 24.0, round(24 / 11, 4), False),
      "a home repeat's money stays and its puzzle counts once")
led.read_all, C.load = real

old = {"status": "ok", "usd_per_clue": 0.01}
new = {"status": "ok", "usd_per_clue": 0.04, "home": {"usd_per_clue": 0.01}, "cloud": {"usd_per_clue": 0.05}}
check(B.trips(new, old), [], "against a row from before, home is compared with home")
check(len(B.trips(dict(new, home={"usd_per_clue": 0.02}), old)), 1, "home's rise still trips")
check(len(B.trips(dict(new, cloud={"usd_per_clue": 0.07}), new)), 1, "cloud's rise trips too")

# What poll keeps of a report once its branch is gone.
real = cb.git, cb.results, cb.subprocess.run
cb.git = lambda *a, **k: f"{T}\nHint batch a\n\nCloud-Usage: claude-opus-5-6 input=1 cache_read=2 cache_5m=3 cache_1h=4 output=5\nCloud-Report: cw-1\n"
cb.results = lambda ref: {"x-1": {"ann.json": ("100644", "b1")}, "x-2": {"ann/x-2.json": ("100644", "b2"), "log": ("100644", "b3")}}
blobs = [b'{"1-across": {}, "2-down": {}}', b'{"3-down": {}}']
cb.subprocess.run = lambda *a, **k: cb.subprocess.CompletedProcess(a, 0, b"".join(
    b"b blob %d\n%s\n" % (len(d), d) for d in blobs))
check(cb.record_usage("batch-a"), True, "a report is recorded")
kept = cb.log_rows()[-1]
check((kept["at"], kept["clues"], kept["usage"]),
      (T, {"x-1": 2, "x-2": 1}, [{"model": "claude-opus-5-6", "input": 1, "cache_read": 2, "cache_5m": 3, "cache_1h": 4, "output": 5}]),
      "its usage, its time and each puzzle's clues")
cb.git, cb.results, cb.subprocess.run = real

sys.exit(1 if fails else (print("BURN CLOUD PASSED") or 0))
