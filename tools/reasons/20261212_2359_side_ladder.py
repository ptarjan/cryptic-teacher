"""SIDE_LADDER (fa read_page's backsolve -> file_trove_puzzles.rebuild_sides; read-time only, scan keys and solution_key unchanged):
a Gale page whose grid picture could not be read (the lattice unmeasurable: "too few neighbouring white cells", "only N white
cells found", "the white cells span 11 rows and 10 columns", "every cell reads alike", ...) while its clue list read pended
"no grid: the search found no grid". r345 clusters (GaleIndependentSunday 28 rows, GaleSundayTimes 22, GaleFT 17; 67 rows over
1965-2014, e.g. GaleIndependentSunday 2002-12-29 and 2003-04-06, GaleFT 2004-10-21 and 2004-09-14, GaleSundayTimes 2004-09-05).
Cause: with no picture to give its side, ftp.rebuild searched a 15x15 only (SIDE). The picture-unread pages' grid crops run from
730x695 (a 13x13 or 15x15 cell pitch of ~50px) to 1,800px, so no side is known; a 15x15 search finishing empty ("the search found no
grid", not out of budget) says only that the lengths cannot fill that side.
Rule (every paper whose grid picture is unread, no paper, year or day gate): when the picture is unread and the 15x15 search
finished empty, the other odd sides (SIDE_LADDER: 13, 17, 11, 19, 21, 9, all in trove_grid.SIZES) are searched in turn, each only
when its cells can hold the list (the longest light fits a row, each direction's known lengths sum to at most side squared); the
first side with exactly one grid is the grid, and then it must still lay the clues (ftp.match) as any rebuilt grid. A side whose
search runs out of budget or finds several ends the ladder with the first refusal. A page that files today never reaches it.
Due: a Gale row read before the cutoff, no specific fix due, whose verdict pends "no grid: the search found no grid" with its
grid picture unread (imageUnread) and its puzzle not filed."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale page with its grid picture unread and its clue list found no 15x15 grid, the other odd sides searched since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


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
