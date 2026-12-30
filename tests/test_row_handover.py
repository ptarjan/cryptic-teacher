#!/usr/bin/env python3
"""The build's row store and the annotate shards in pages.yml.

    python3 tests/test_row_handover.py

The shards once made a sixteenth of the index rows each and uploaded them, on a cold
row cache; nothing in the build took them (no row_share call), so they were 16 jobs of
work thrown away. The build's reindex makes whatever rows its store lacks, but those it
can take from the test run of the same push (tools/row_share.py). This holds the
workflow to that: no job of it makes rows to hand over, the reindex takes the parts of
each map it reads and makes none of its own, and the build asks whether its store is
cold before the reindex fills it.
"""
import re
import sys
from pathlib import Path
from _check import silent_noted_what_got_want as check, fails

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import row_share
PAGES = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")


def step(name, job_start=0):
    """The text of the pages.yml step called `name`, its comments before it excluded."""
    at = PAGES.index(f"      - name: {name}\n", job_start)
    nxt = re.search(r"^      (?:- name:|#)", PAGES[at + 10:], re.M)
    return PAGES[at:at + 10 + (nxt.start() if nxt else len(PAGES))]


def cond(text):
    m = re.search(r"^\s+if: (.*)$", text, re.M)
    return m.group(1) if m else None


for dead in ("CT_ROWS_MADE", "--warm-rows", "name: rows-", "row_code", ".row-code"):
    check(f"nothing makes or hands over shard rows ({dead})", dead in PAGES, False)

start = step("Start the reindex")
job = re.search(r"CT_ROWS_JOB=(\S+)", start)[1]
check("the reindex makes no part for others", [m.name for m in row_share.SHARED.values() if job in m.jobs], [])
check("and brings those of each map but the integrity check's", re.search(r"for m in ([\w ]+); do", start)[1].split(),
      [m.name for m in row_share.SHARED.values() if not m.asked])
check("both are told of before the reindex starts", start.index("CT_ROWS_FROM=") < start.index("start row-share") < start.index("start reindex"), True)


def run(n, status, conclusion=None, sha="other"):
    return {"id": n, "status": status, "conclusion": conclusion, "head_sha": sha, "run_attempt": 1}


for what, runs, want in (
        ("the commit's own run", [run(3, "in_progress"), run(2, "queued", sha="this")], "this-2-1"),
        ("one that failed made its rows too", [run(3, "in_progress"), run(2, "completed", "failure", "this")], "this-2-1"),
        ("else the newest begun", [run(4, "pending", sha="this"), run(3, "completed", "cancelled"), run(2, "in_progress")], "other-2-1"),
        ("none has begun", [run(4, "pending", sha="this")], None)):
    check(f"rows are taken from: {what}", row_share.run_to_take(runs, "this"), want)

check("the build asks whether the store is cold before the reindex fills it",
      PAGES.index("- name: Ask whether the row store is cold\n") < PAGES.index("- name: Start the reindex\n"), True)
check("a cold store is saved", "steps.rowwarmth.outputs.cold == 'true'" in cond(step("Save the row cache")), True)

for f in fails:
    print("FAIL", f)
print("row hand-over: " + ("FAILED" if fails else "ok"))
sys.exit(bool(fails))
