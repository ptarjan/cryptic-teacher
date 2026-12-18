"""LEFT_WIDE (fa.left_wide, _read_window_routed; read-time only, scan keys and solution_key 432a5818529a9b11 unchanged): the TLS
1991-97 page prints its ACROSS list in one column left of the grid, level with it, and DOWN on under the grid's foot in the same
column (1997-07-18 No 224: grid x 1791-2511, ACROSS heading x 1422, the column from x 1362; DOWN lines under the foot run to x 2061).
The plain window starts 40 px left of the grid (x 1751): it cut every DOWN line at its first words and held no ACROSS list, so every
reading refused "no ACROSS and DOWN lists under the grid" ("no reading parses"; 177 of the TLS's 215 such rows hold a cached window
with print at its left edge).
Rule (any paper whose page measures it, no year or paper gate): a page whose default window gave no parse with print touching its
left edge (window_touch) is read through the column left_column() measures from the strip left of the grid (an ACROSS or DOWN
heading alone on its line): one window from that column's edge to the default window's right edge, from LEFT_RISE over the grid's
top to its foot, the grid blanked ("leftwide" alt, or the plain window's result); kept only if _read_best scores it better.
One-page reads on the page's own images (RapidOCR, no VLM), clues parsed / lights: 1997-07-18 30/30, 1996-08-09 32/32, 1996-09-13 30/30,
1996-06-28 27/28, 1997-05-30 29/30; before, no parse on all five. Remaining blanks are single garbled lights, not the layout.
Due: the TLS's rows (every one: rank 1, first); the other papers' rows are the sample in left_wide_sample."""
from fix_reasons import Reason

TEXT = "TLS page refused no reading parses with its clue column left of the grid cut by the window's edge, read from that column since"
REREAD = "2026-12-18T12:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    if not fa.scan_queue.read_before(row or {}, fa.scan_queue.when(REREAD)):
        return False
    return fa.left_wide_due(row, True)


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
