#!/usr/bin/env python3
"""A cold build's rows are made by the annotate shards, not by 12 serial slices.

    python3 tests/test_row_handover.py

tools/row_share.py's `wait-checks` (the build waits for the shards that have
not yet handed over their rows), tools/row_code.py (does the saved row store
hold this code's rows) and the shape of the pages.yml steps that use them: the
shard's steps cannot fail the shard, the marker the build saves is the one a
shard restores, and the build takes the rows before its first slice.
"""
import os
import re
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import row_code
import row_share

ROOT = Path(__file__).resolve().parent.parent
PAGES = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")
fails = []


def check(what, got, want):
    if got != want:
        fails.append(f"{what}: got {got!r}, want {want!r}")


def job(name, status, upload=None):
    return {"name": name, "status": status,
            "steps": [] if upload is None else [{"name": row_share.UPLOAD, "status": upload}]}


ANNOTATE = PAGES.index("\n  annotate:\n")


def step(name, job_start=0):
    """The text of the pages.yml step called `name` (searched from `job_start`:
    the build and the shards both have a glossary step), its comments before it excluded."""
    at = PAGES.index(f"      - name: {name}\n", job_start)
    nxt = re.search(r"^      (?:- name:|#)", PAGES[at + 10:], re.M)
    return PAGES[at:at + 10 + (nxt.start() if nxt else len(PAGES))]


def cond(text):
    m = re.search(r"^\s+if: (.*)$", text, re.M)
    return m.group(1) if m else None


# --- what the build waits for
validate_running = [job("build", "in_progress"), job("validate", "in_progress")]
check("validate not over: wait for it", row_share.awaited_checks(validate_running), (["validate"], False))
shards = [job("validate", "completed"),
          job("annotate (0)", "in_progress", "in_progress"),   # uploading
          job("annotate (1)", "in_progress", "queued"),        # still checking
          job("annotate (2)", "in_progress"),                  # just started: no steps listed
          job("annotate (3)", "queued"),                       # no runner yet
          job("annotate (4)", "in_progress", "completed"),     # handed over, or warm
          job("annotate (5)", "completed", "queued"),          # its check failed
          job("requeue", "queued"), job("deploy", "queued")]
check("only shards that have not handed over, queued ones too",
      row_share.awaited_checks(shards), (["annotate (0)", "annotate (1)", "annotate (2)", "annotate (3)"], True))
check("a pages job of tests.yml is not a shard", row_share.awaited_checks([job("pages 1", "in_progress")]), ([], False))


def waiting(listings, now_step=1.0, max_wait=None):
    """Run wait_checks over successive job listings; (polls made, output)."""
    polls, sleeps, clock = [], [], [0.0]

    def read(*_):
        polls.append(1)
        i = min(len(polls), len(listings)) - 1
        if isinstance(listings[i], Exception):
            raise listings[i]
        return listings[i]

    def sleep(s):
        sleeps.append(s)
        clock[0] += now_step

    old = row_share.MAX_WAIT
    row_share.MAX_WAIT = max_wait if max_wait is not None else old
    try:
        row_share.wait_checks("r", "1", "1", read=read, sleep=sleep, clock=lambda: clock[0])
    finally:
        row_share.MAX_WAIT = old
    return len(polls)


done = [job("validate", "completed"), job("annotate (0)", "completed"), job("annotate (1)", "in_progress", "completed")]
check("nothing left: one look", waiting([done]), 1)
check("validate then shards then done", waiting([validate_running, shards, done]), 3)
skipped = [job("validate", "completed"), job("annotate (0)", "completed")]  # an incremental check skips them
check("skipped shards: no wait", waiting([skipped]), 1)
check("no shard listed after validate: a short grace, then go on",
      waiting([[job("validate", "completed")]]), row_share.LISTING_GRACE + 1)
check("the shards appear within the grace", waiting([[job("validate", "completed")], shards, done]), 3)
check("an unreadable listing: go on at once", waiting([OSError("no")]), 1)
forever = [job("validate", "completed"), job("annotate (0)", "in_progress", "in_progress")]
check("a shard that never hands over: stop at MAX_WAIT", waiting([forever], now_step=100.0, max_wait=450), 6)

# --- what the saved code answers
tmp = Path(tempfile.mkdtemp())
(tmp / "saved").write_text("abc123\n")
check("the same code is warm", row_code.code_is(str(tmp / "saved"), now="abc123"), "warm")
check("another code is cold", row_code.code_is(str(tmp / "saved"), now="def456").split()[0], "cold")
check("no file is cold", row_code.code_is(str(tmp / "none"), now="abc123").split()[0], "cold")
check("a row code is deterministic", row_code.row_code(), row_code.row_code())

# --- pages.yml
matrix = re.search(r"shard: \[([\d, ]+)\]", PAGES[ANNOTATE:]).group(1)
check("the shard makes 1/<job-total>, and the matrix is 16", len(matrix.split(",")), 16)
make = step("Make this shard's rows")
check("the shard's slice is its matrix number of the job total",
      "--warm-rows ${{ matrix.shard }}/${{ strategy.job-total }}" in make, True)
check("the shard's rows are made only when the build lacks them", cond(make), "${{ steps.rowstate.outputs.cold == 'true' }}")
upload = step(row_share.UPLOAD)
check("the upload is of the file the shard made", re.search(r"CT_ROWS_MADE: (.*)", make).group(1),
      re.search(r"path: (.*)", upload).group(1).strip())
check("and named for the build's pattern", "name: rows-${{ matrix.shard }}" in upload, True)
for name in ["Restore the row cache's code", "Build the glossary table", "Ask whether the build has these rows",
             "Make this shard's rows", row_share.UPLOAD]:
    check(f"{name}: cannot fail the shard", "continue-on-error: true" in step(name, ANNOTATE), True)
check("making the rows is bounded", "timeout-minutes:" in make, True)
check("the shard makes rows after its check, which a failed check skips",
      PAGES.index("- name: Make this shard's rows") > PAGES.index("- name: Check a sixteenth of the annotations"), True)
check("the glossary is built before the shard hashes the code",
      PAGES.index("- name: Build the glossary table\n        continue-on-error", ANNOTATE)
      < PAGES.index("- name: Ask whether the build has these rows"), True)

restore = step("Restore the row cache's code")
save = step("Save the row cache's code")
check("the marker path is the one saved", re.search(r"path: (.*)", restore).group(1), re.search(r"CB_PATH: (.*)", save).group(1))
check("the marker's key prefix is the one saved", re.search(r"restore-keys: (.*)", restore).group(1),
      re.search(r"CB_KEY: (row-code-)", save).group(1))
check("the marker is saved exactly when the row store is", cond(save), cond(step("Save the row cache")))
check("the marker is written by row_code.py", "tools/row_code.py --write .row-code" in save, True)
check("the shard reads it with row_code.py", "tools/row_code.py --is .row-code" in step("Ask whether the build has these rows"), True)

first = PAGES.index("- name: Warm the row cache, slice 1 of 12")
order = [PAGES.index(f"- name: {n}\n") for n in ["Ask whether the row store is cold", "Wait for the annotate shards' rows",
                                                  "Download the annotate shards' rows", "Take the annotate shards' rows"]]
check("the build takes the shards' rows before its first slice", order == sorted(order) and order[-1] < first, True)
check("they are skipped on the puzzle fast path, which has no slices", cond(step("Ask whether the row store is cold")),
      "steps.scope.outputs.fast != 'true'")
for name in ["Wait for the annotate shards' rows", "Download the annotate shards' rows", "Take the annotate shards' rows"]:
    check(f"{name}: only when the row store is cold", cond(step(name)), "${{ steps.rowwarmth.outputs.cold == 'true' }}")
for name in ["Download the annotate shards' rows", "Take the annotate shards' rows"]:
    check(f"{name}: a row that does not arrive is made by the slices", "continue-on-error: true" in step(name), True)
check("the build's wait reads the jobs with the run's token", "GH_TOKEN: ${{ github.token }}" in step("Wait for the annotate shards' rows"), True)
check("the slices are still there for what did not arrive", PAGES.count("--warm-rows") >= 13, True)
check("the pages group is never cancelled", PAGES.count("cancel-in-progress: true"), 0)
check("and says so", "group: pages\n      cancel-in-progress: false" in PAGES, True)

for f in fails:
    print("FAIL", f)
print("row hand-over: " + ("FAILED" if fails else "ok"))
sys.exit(bool(fails))
