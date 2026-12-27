#!/usr/bin/env python3
# tools/burn_pool.py: a re-plan merged into the pool's queue. tests/test_prereset_pool.sh runs the shell around it.
#
#     python3 tests/test_burn_pool.py
import subprocess
import sys
import tempfile
from pathlib import Path

from _check import fails
from _check import plain as check

TOOL = Path(__file__).resolve().parent.parent / "tools" / "burn_pool.py"
sys.path.insert(0, str(TOOL.parent))
import burn_pool as P

#: the case; what is queued now, the planner's order, those waiting on a reread, those newly due, those in flight or
#: lent; whether the order is taken; the queue after.
MERGES = [
    ("the planner's order is taken", "a b c", "c a b", "", "", "", True, "c a b"),
    ("runs started since came off the front", "b c", "c a b", "", "", "a", True, "c b"),
    ("an id queued twice is listed once", "a b a", "b a", "", "", "", True, "b a"),
    ("and once when the planner lists it twice", "a b", "b a b", "", "", "", True, "b a"),
    ("one queued since keeps its place after the order", "z a b", "b a", "", "", "", True, "b a z"),
    ("one that waits for its reread leaves", "a w b", "b a", "w", "", "", True, "b a"),
    ("but not if the planner listed it", "a w", "w a", "w", "", "", True, "w a"),
    ("a new one joins, where the planner put it", "a b", "n b a", "", "n", "", True, "n b a"),
    ("once", "a", "n a", "", "n n", "", True, "n a"),
    ("not when it is queued", "a b", "b a", "", "a", "", True, "b a"),
    ("nor when it runs, is in a bag or is lent", "a", "n a", "", "n", "n", True, "a"),
    ("an order not taken leaves the queue as it was", "a b a", "b a", "", "", "", False, "a b a"),
    ("but for the new ones, at its end", "a b", "", "a", "n m", "m", False, "a b n"),
    ("everything was launched meanwhile", "", "b a", "", "", "a b", True, ""),
    ("nothing was queued, and one is due", "", "n", "", "n", "", True, "n"),
]
for label, queue, planned, waiting, new, going, taken, want in MERGES:
    got = " ".join(P.merge_plan(queue.split(), planned.split(), waiting.split(), new.split(), going.split(), taken))
    check(f"{label}: [{want}] (got [{got}])", got == want)

for label, given, planned, status, want in [
    ("the same ids", "a b", "b a", "0", ""),
    ("each counted once", "a b a", "b a", "0", ""),
    ("none", "", "", "0", ""),
    ("one lost", "a b", "b", "0", "1 ids in went missing (a), 0 not queued came out ()"),
    ("one from nowhere", "a", "x a y", "0", "0 ids in went missing (), 2 not queued came out (x y)"),
    ("a planner that failed", "a b", "b a", "124", "the planner exited 124"),
    ("or left no word", "a b", "b a", "", "the planner left no exit status"),
]:
    got = P.mismatch(given.split(), planned.split(), status)
    check(f"{label}: [{want}] (got [{got}])", got == want)
check("the ids are named, up to a line of them",
      P.mismatch([f"puzzle-{i}" for i in range(500)], [], "0").startswith("500 ids in went missing (puzzle-0 ")
      and len(P.mismatch([f"puzzle-{i}" for i in range(500)], [], "0")) < 300)


def merged(**files):
    """What the shell reads: line 1 why the order was not taken, then the queue."""
    with tempfile.TemporaryDirectory() as d:
        for name, text in files.items():
            Path(d, f"plan.{name}").write_text(text, encoding="utf-8")
        got = subprocess.run([sys.executable, str(TOOL), "merge", f"{d}/plan"], capture_output=True, text=True, check=False)
        return got.returncode, got.stdout


check("as the shell calls it: an order taken",
      merged(queue="a\nb\n", going="\n", **{"in": "a\nw\nb\n"}, out="b\na\nw\n", rc="0\n", wait="", new="") == (0, "\nb\na\n"))
check("one that is not",
      merged(queue="a\nb\n", going="\n", **{"in": "a\nb\n"}, out="", rc="1\n", wait="", new="n\n") == (0, "the planner exited 1\na\nb\nn\n"))
check("files the planner never wrote are empty", merged(queue="a\n") == (0, "the planner left no exit status\na\n"))
sys.exit(1 if fails else 0)
