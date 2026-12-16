#!/usr/bin/env python3
# Do pages an old read left unsaved go ahead of never-read ones, longest unread first, only while they pay?
#
#     python3 tests/test_again_first.py
import _path  # puts tools/ on sys.path
import edition_queue as Q

fails = []


def check(name, ok, *detail):
    if not ok:
        fails.append(name)
        print("FAIL", name, *detail)


def unit(rel, reason, **more):
    return {"kind": "read", "paper": "telegraph", "rel": rel, "reason": reason, "rank": 2, **more}


fix = unit("a/1950-01-01", "some fix")
new = unit("a/1950-01-02", "never read")
late = unit("a/1950-01-03", "some fix", again="2026-12-10T00:00:00+00:00")
old = unit("a/1950-01-04", "another fix", again="2026-11-01T00:00:00+00:00")
reads = [fix, new, late, old]


def paying(again, never):
    """A ClassYield holding `again` and `never` new puzzles from four hours of each class's reads."""
    y = Q.ClassYield(clock=lambda: 1000.0)
    y.loaded = True
    y.rows = [[900.0, "again", "some fix", again, 14400.0], [900.0, "new", "never read", never, 14400.0]] if again is not None else []
    return y


Q.CLASS_YIELD = paying(None, None)
check("unmeasured: oldest read first, ahead of the never-read page", Q.again_forward(reads) == [fix, old, late, new], Q.again_forward(reads))
check("such a read is a class of its own", Q.reads_class(old) == "again" and Q.never_read_unit(old))
check("a page that left nothing unsaved is not", Q.reads_class(new) == "new" and not Q.again_first(fix))
Q.CLASS_YIELD = paying(40, 10)
check("paying better than never-read reads: ahead", Q.again_forward(reads) == [fix, old, late, new])
Q.CLASS_YIELD = paying(5, 30)
check("paying worse: the plan's order", Q.again_forward(reads) == reads)
check("paying worse: an ordinary reread", not Q.never_read_unit(old) and Q.reads_class(old) != "again")

print("again first:", "all checks passed" if not fails else f"FAILED {fails}")
raise SystemExit(1 if fails else 0)
