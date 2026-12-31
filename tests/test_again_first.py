#!/usr/bin/env python3
# Do pages an old read left unsaved go ahead of never-read ones, longest unread first, only while they pay?
#
#     python3 tests/test_again_first.py
import _path  # puts tools/ on sys.path
import edition_queue as Q
from _check import quiet_args as check, fails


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


class Rows:
    """A first_reads.Tally standing on `rows` of {group: (reads, new puzzles, hours)}."""

    def __init__(self, rows):
        self.rows = rows

    def standing(self):
        return {g: [w, n, w, h, n] for g, (n, w, h) in self.rows.items()}


Q.AGAIN_TALLY = Q.FIRST_READS_TALLY = Rows({})
Q.CLASS_YIELD = paying(None, None)
check("unmeasured: oldest read first, ahead of the never-read page", Q.again_forward(reads) == [fix, old, late, new], Q.again_forward(reads))
check("such a read is a class of its own", Q.reads_class(old) == "again" and Q.never_read_unit(old))
check("a page that left nothing unsaved is not", Q.reads_class(new) == "new" and not Q.again_first(fix))
Q.CLASS_YIELD = paying(40, 10)
check("paying better than never-read reads: ahead, the reason that pays first (an unseen one at the never-read rate)", Q.again_forward(reads) == [fix, late, old, new], Q.again_forward(reads))
Q.CLASS_YIELD = paying(5, 30)
check("paying worse: the plan's order", Q.again_forward(reads) == reads)
check("paying worse: an ordinary reread", not Q.never_read_unit(old) and Q.reads_class(old) != "again")

Q.CLASS_YIELD = paying(40, 10)
poor = unit("GaleTimes1934UKEnglish/1934-01-01", "some fix", again="2026-10-01T00:00:00+00:00")
rich = unit("GaleIndependent2004UKEnglish/2004-01-01", "some fix", again="2026-12-10T00:00:00+00:00")
Q.AGAIN_TALLY = Rows({"GaleTimes 1930s": (30, 1, 3.0), "GaleIndependent 2000s": (30, 20, 1.0)})
Q.FIRST_READS_TALLY = Rows({"GaleTelegraph 1960s": (40, 20, 4.0)})
got = Q.again_forward([fix, new, poor, rich])
check("best paper-decade first, one under the never-read rate behind it", got == [fix, rich, new, poor], got)
Q.FIRST_READS_TALLY = Rows({"GaleTelegraph 1960s": (40, 0, 4.0)})
got = Q.again_forward([fix, new, poor, rich])
check("both over the never-read rate: ahead, best first", got == [fix, rich, poor, new], got)

g = Q.gale_mephisto_read.gale_read
g.filed_whole = lambda series, ledger: {"a.pdf"} if series == Q.gale_jumbo_read.SERIES else set()
kept = [{"rel": "jumbo:a.pdf", "reason": "annotation asked"}, {"rel": "jumbo:b.pdf", "reason": g.NEVER_READ},
        {"rel": "tls:a.pdf", "reason": g.NEVER_READ}, {"rel": "Paper1950/1950-01-07", "reason": "never read"}]
gone = [{"rel": "jumbo:a.pdf", "reason": r} for r in (g.NEVER_READ, g.STAMP_REREAD)]
check("a saved plan loses the pages of puzzles filed whole since", Q.without_filed_pdfs(gone + kept) == kept)

g.held_whole = lambda path: "1985-06-22" if path.stem == "telegraph-18484" else None
ask = lambda rel, pid: {"paper": "telegraph", "rel": rel, "reason": "annotation asked", "detail": f"puzzle {pid}: printedClue"}
closed, still = ask("T/1985-06-22", "telegraph-18484"), ask("T/1985-06-25", "telegraph-18484")
short, first = ask("T/1985-06-26", "telegraph-18487"), {"paper": "telegraph", "rel": "T/1985-06-22", "reason": "never read"}
check("a reread whose request closed goes once its puzzle is whole", Q.without_closed_asks([closed, still, short, first],
      {"telegraph": {"T/1985-06-25"}}) == [still, short, first])
check("no open request loaded: none goes", Q.without_closed_asks([closed], {}) == [closed])

print("again first:", "all checks passed" if not fails else f"FAILED {fails}")
raise SystemExit(1 if fails else 0)
