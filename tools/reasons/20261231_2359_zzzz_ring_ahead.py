"""RING_AHEAD + RING_GUTTER + RING_LAST_REACH + MEASURED_GUTTER + NOT_TEXT_BOX (fa._read_best_windows / ringed_columns / ring_gutter /
gap_rows / across_notices; read-time, no scan key moves).
Follows 20261231_2359_ring_left_cut: Gale Telegraph 1941-44 three-column pages (1942-11-02, 1942-07-17 ...) refused "no reading parses" with only
"lead" in windowsRefused: hang_alts/grow_alts put their windows ahead of the ringed one and the second met optional_spent(), which ends the
window loop, so the ringed window (it lays 31 of 36 on 1942-11-02) was never read; it now comes right after the title-quarters windows.
Ringed pages that were read still left blanks (1942-11-24 24 of 28 lights, 1942-10-26 7 blank): (a) the last column was read only to a fixed
half grid-width past the grid, cutting its line ends and counts; it is read to one column's width from its left edge; (b) the edge between
columns was the middle of the gap between the columns' words, pulled inside a column by one overhanging box; it is the widest ink-free run
of the page's own pixels near the next column's start (a thin rule bridged); (c) the gutter (9-14 px) is under a justified word space, so a
box joined across it showed no white and was taken for a notice; where the edge is the page's gutter any row whose words stop before it and
resume after it has white there; (d) a box whose letters would each be wider than a line is tall (a printed rule read as ".rnoce") is no
notice. Uncached reads, no model: 1942-11-24 0 -> 27 of 28 clues, 1942-11-16 41 -> 44 of 44 laid, 1942-10-26 blanks 7 -> 5, clues kept.
Due: a clues-above row read before the cutoff with no older specific reason, whose verdict is refused "no reading parses" with no ringed window
among its windowsRefused, or read in the ringed window with a blank light left (decided by the row's own verdicts: no year or paper gate; a
page the fix cannot change reads as before and is kept only if it scores better)."""
from fix_reasons import Reason

TEXT = "clues-above page refused without its ringed window tried, or read ringed with blanks left, read since with the ringed window ahead of the hang/grow windows and cut at the page's own gutters"
REREAD = "2026-12-18T19:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row) or not fa.paper_of(row.get("edition", "")).clues_above:
        return False
    for v in row.get("verdicts") or ():
        if v.get("cause") == "no-reading-parses" and fa.RING_ALT not in (v.get("windowsRefused") or {}):
            return True
        if v.get("window") == fa.RING_ALT and v.get("blank"):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
