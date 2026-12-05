"""RING_COLUMNS (fa.down_unread, fa.ringed_columns' start clusters; Gale Telegraph 1941-43 pages).
Cause, measured on the cached words of the 1941-03-11 (No. 4,801), 1941-03-14, 1941-11-07 and 1942-01-09 pages: ACROSS runs in four
justified columns over the grid, its end (30, 31 across) and the whole DOWN list stand in a column right of the grid, beside it. Every
reader refused "no ACROSS and DOWN lists under the grid": the default window ended 40 px past the grid, a few px into that column.
1) The window's cut is a sliver the reader sees as no word (the 1941-11-07 and 1942-01-09 readers all found "ACROSS", none "DOWN"),
   so window_cut stayed false and the ringed window (the block over and right of the grid) was never tried. 1941-03-11 got it only
   because one reader's four boxes happened to end at the edge.
2) Where it was tried, one box joined across a gutter ("1 With thissupport13Material") hid it from the ink runs: four columns made
   three windows, the first holding two columns (edges 3268, 3779, 4029, 4280 on 1941-03-11; 3027, 3519, 3757, 3998 on 1941-03-14).
Rule (any clues-above paper, measured on the page's words): a window whose words hold an ACROSS heading and no DOWN heading is read
again as the ringed window, like a window cut by its edge; the ringed window takes the clusters of the lines' left edges as its
columns where they find more than the ink runs do (the last column one column's width wide). Kept only if _read_best scores it better.
Due: a ledger row of a clues-above paper whose last verdict is refused "no reading parses" with a reader reporting "no ACROSS and
DOWN lists", read before the cutoff."""
from fix_reasons import Reason

TEXT = "clues-above page refused no ACROSS and DOWN lists, its columns over and right of the grid, ringed with each column's gutter, read since"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    from pathlib import Path
    rel = (row or {}).get("edition") or ""
    if not rel or not fa.paper_of(Path(rel)).clues_above or fa.specific_fix_reason(row) \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any(isinstance(v, dict) and v.get("refused") == "no reading parses"
               and any("no ACROSS and DOWN lists" in str(r) for r in (v.get("unparsed") or {}).values())
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
