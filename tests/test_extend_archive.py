#!/usr/bin/env python3
# How deep does tools/extend_archive.py keep the queue? As deep as what the burn
# annotated in the last week, read off "Annotate" commits alone: a bulk sweep
# that rewrote every file is not throughput. Offline: a hand-written git log.
#
#     python3 tests/test_extend_archive.py
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import extend_archive as ea
import gitlog_cache

fails = 0


def same(what, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else f": got {got!r}, want {want!r}"))


DAY = 86400
NOW = 1_800_000_000


def commit(age_days, subject, *changes):
    lines = [f"{status}\tpuzzles/times/2026/{pid}.json" for status, pid in changes]
    return "\n".join([f"\x01{NOW - age_days * DAY}\x02{subject}"] + lines) + "\n"


LOG = (commit(30, "File them", ("A", "times-1"), ("A", "times-2"), ("A", "times-3"))
       + commit(20, "Annotate times-1", ("M", "times-1"))
       + commit(3, "Annotate times-2", ("M", "times-2"))
       + commit(1, "Reflag joke flags", ("M", "times-1"), ("M", "times-2"), ("M", "times-3")))

gitlog_cache.log = lambda *a, **k: LOG
ea.index_rows = lambda: [{"id": f"times-{n}", "annotated": True} for n in (1, 2, 3)]

done = ea.annotated_at()
same("only an Annotate commit dates an annotation", sorted(done), ["times-1", "times-2"])
same("the target counts the last seven days of them", ea.capacity(done, NOW), 1)
same("a week with nothing still asks for a queue that is not empty",
     [ea.floor(0), ea.floor(1), ea.floor(5000)], [1, 1, 5000])

print("FAILED:", fails if fails else "none")
sys.exit(1 if fails else 0)
