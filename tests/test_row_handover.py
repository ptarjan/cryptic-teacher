#!/usr/bin/env python3
"""The build's row store and the annotate shards in pages.yml.

    python3 tests/test_row_handover.py

The shards once made a sixteenth of the index rows each and uploaded them, on a cold
row cache; nothing in the build took them (no row_share call), so they were 16 jobs of
work thrown away. The build's reindex makes whatever rows its store lacks. This holds
the workflow to that: no step hands rows over, and the build asks whether its store is
cold before the reindex fills it.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")
fails = []


def check(what, got, want):
    if got != want:
        fails.append(f"{what}: got {got!r}, want {want!r}")


def step(name, job_start=0):
    """The text of the pages.yml step called `name`, its comments before it excluded."""
    at = PAGES.index(f"      - name: {name}\n", job_start)
    nxt = re.search(r"^      (?:- name:|#)", PAGES[at + 10:], re.M)
    return PAGES[at:at + 10 + (nxt.start() if nxt else len(PAGES))]


def cond(text):
    m = re.search(r"^\s+if: (.*)$", text, re.M)
    return m.group(1) if m else None


for dead in ("CT_ROWS_MADE", "--warm-rows", "name: rows-", "row_share", "row_code", ".row-code"):
    check(f"nothing makes or hands over shard rows ({dead})", dead in PAGES, False)

check("the build asks whether the store is cold before the reindex fills it",
      PAGES.index("- name: Ask whether the row store is cold\n") < PAGES.index("- name: Start the reindex\n"), True)
check("a cold store is saved", "steps.rowwarmth.outputs.cold == 'true'" in cond(step("Save the row cache")), True)

for f in fails:
    print("FAIL", f)
print("row hand-over: " + ("FAILED" if fails else "ok"))
sys.exit(bool(fails))
