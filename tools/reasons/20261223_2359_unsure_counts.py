"""UNSURE_COUNTS (file_trove_puzzles.rebuild_sides -> rebuild_unsure; read-time only, scan keys and solution_key unchanged): Gale pages
whose clue lists read but whose grid picture was unread pended "no grid: the search found no grid" even after SIDE_LADDER (r358:
GaleTimes 19, 1940-44 x7 and 2005-09 x3; GaleSundayTimes 10, 2000-04 x5; 8 GaleFT "ran out of budget", not touched).
Cause: a search over the printed numbers AND counts that finishes empty proves only that they cannot all be right on any grid; the
pages' picture reads said "the lights are not one connected patch", "only 5/9 white cells found", "too few neighbouring white cells",
so there is no scan to correct the counts, and one misread count (DIGIT_SLIPS) or a lost clue makes every side empty.
Rule (every paper whose grid picture is unread, no paper, year or day gate): after every side's search over the printed counts
finished empty, the search is tried again with the counts of one direction left unknown (downs, then acrosses, then both), on SIDE and
the sides of SIDE_LADDER the list can fill; a stage's search that runs out of budget or finds several grids ends the stage; a unique
grid is kept only when ftp.match lays the clues on it (counts agree but for the digit slips match allows). Pages that file today
never reach it.
Due: a Gale row read before the cutoff, no specific fix due, whose verdict pends "no grid: the search found no grid" with its grid
picture unread (imageUnread) and its puzzle not filed."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale page with its grid picture unread and no grid fitting its clue counts, the grid searched with one direction's counts left to the search since"
REREAD = "2026-12-02T10:52:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("Gale") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    series = fa.filing_series(fa.paper_of(Path(rel)))
    return any(str(v.get("pending") or "") == "no grid: the search found no grid" and v.get("imageUnread")
               and fa.filed_state(series, v.get("number")) is None
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
