"""INDY_SIDE_HEAD (fa.indy_side_right, fa.indy_head_left): Gale Independent pages refused "no reading parses" whose readers all
said "no ACROSS and DOWN lists under the grid", two shapes the default window never looked at.
Shape 1 (2000-07, 2002-05/06, 2006-10 double-page spreads, ~4,400 px wide for 2006+): the grid stands left of a title that is
narrower than 0.6 of the grid, the clue columns right beside the grid (2006-03-17: grid x 2341-3063, title x 3988-4358, the
ACROSS heading at x 3113). indy_side_right() wanted a title 0.6 grids wide, so the columns were read from a crop left of the
grid (no clues). The "sideright" window (columns right of the grid) is now also tried after a poor default read, whatever the
title's width (the alt branch for the other years' pages in _read_window was dead code: kind None and kind "sideright" at once).
Shape 2 (1994-11-26, 1994-12-10): ACROSS and DOWN headings left of the grid (x 341 / 736, grid x 982 the title's left edge), so
indented_column() found no lead column. The new "headleft" window (two columns left of the grid, left_columns) is tried after a
poor default read when a RapidOCR strip left of the grid reads both headings alone on their lines level with the grid's top.
Both are alternates kept only if _read_best scores them better: a page that files is untouched.
Due: a Gale Independent daily row refused "no reading parses" with a reader's "no ACROSS and DOWN lists" among its unparsed
values, read before the cutoff."""
from fix_reasons import Reason, registered

TEXT = "Independent page whose clue columns stood right of its grid or under headings left of it, read from those windows since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("GaleIndependent") or rel.startswith("GaleIndependentSunday") or "inputs" not in row:
        return False
    if not any(v.get("refused") == "no reading parses"
               and any(str(u).startswith("no ACROSS and DOWN lists") for u in (v.get("unparsed") or {}).values())
               for v in row.get("verdicts") or ()):
        return False
    if registered()["20261128_2359_indy_stray_starts"].due(row):
        return False  # the stray-starts split rereads it first; a page it leaves refused comes here after
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and not fa.specific_fix_reason(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
