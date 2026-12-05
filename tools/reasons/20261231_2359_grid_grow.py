"""GRID_GROW (tools/grid_grow.py): a grid crop cut a row or column short of its frame is cut again wider.
Cause table (sample of 25 unread picture crops of pages ending "no grid", 12-05): 12 crop cut short on its right/foot (lattice
"the white cells span 14 rows and 14 columns", 15 and 14, 13 and 14: Times 2004-11, Telegraph 2000), 4 barred 12x12 Independent
on Sunday 2014 (bars read 0.4 symmetric), 3 the box on an advertisement or a text block, 2 the printed solution taken (no
lattice split), 4 other (ragged scan, speckle).
Fix (read-time, every paper): a lattice a row or column short of one of trove_grid.SIZES is the crop an edge short; each wider cut
of the page (the missing cells on the low or the high side of each short axis) is read, and the grid stands when every cut that
reads gives the same grid. Simulated on 7 filed crops cut one cell short: 11 of 17 recovered, 0 wrong. Scan keys unchanged.
Due: a row read before the cutoff with a verdict pending for no grid whose imageUnread is a "the white cells span" lattice."""
from fix_reasons import Reason

TEXT = "grid crop cut a cell short of its frame, cut wider and read since"
REREAD = "2026-12-05T16:35:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    import grid_grow as gg
    if not fa.scan_queue.read_before(row or {}, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(str(v.get("pending") or "").startswith("no grid")
               and (str(v.get("imageUnread") or "").startswith("the white cells span")
                    or gg.LARGER.match(str(v.get("imageUnread") or "")))
               for v in (row or {}).get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
