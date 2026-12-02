"""LATTICE_GRID (fa._read_window_routed alternate window "latticegrid", read-time; no scan key moves; r359 clusters "refused: no reading
parses", Gale Times 21, Guardian 10).
Shape tally (ledger rows + cached reader lines, no page read): of the 21 Gale Times rows 8 have imageUnread ("too few neighbouring
white cells", "only 12-15 white cells found": 1940-04-29, 1941-02-12, 1955-03-15, 2006-07-01, 2007-01-31, 2007-04-20, 2009-10-21,
2013-12-05) with 1-2 cached windows, cut from a box that is no lattice; 8 have a grid read and windows holding both headings (1961-06-12,
1961-07-05, 1962-08-24, 1986-03-06, 1986-03-28, 1987-09-26, 2006-06-03, 2010-09-25) but no list parsing: not mended here; 4 hold no
heading in any window (1940-10-22, 1949-02-09, 1954-10-08, 1961-08-31). Guardian 1995-98: 5 of 10 have imageUnread. The 12 Gale Times
"starts mid-clue" rows are one light each, a separate cause, not mended here.
Cause: located_grid's ink under the title read no lattice and every window was cut from it; the grid-moving alternates
(INDY_ABOVE, INDY_WIDE, INDY_NEAR_GRID) are offered to the Independent only.
Rule (general, any paper whose page measures it): after a poor default read whose grid read no lattice, the lattice block
(lattice_blocks) where locate_grid looks for the title's grid (lattice_near_title), when it is another box, is read as the grid
(window "latticegrid"), kept only if crop_window.score reads better, so a filed page cannot get worse.
Due: a row read before the cutoff, with a verdict refused "no reading parses" or left blank whose imageUnread names white cells, no
older specific reason."""
from fix_reasons import Reason

TEXT = "page whose located grid read no lattice (too few white cells), the lattice block near its title read as the grid since, any paper"
REREAD = "2026-12-02T15:47:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    if not (row or {}).get("edition") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    for v in row.get("verdicts") or ():
        if v.get("complete") or not (v.get("refused") == "no reading parses" or v.get("blank")):
            continue
        if "white cells" in str(v.get("imageUnread") or ""):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
