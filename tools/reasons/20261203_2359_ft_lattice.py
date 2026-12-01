"""FT_LATTICE (fa.lattice_blocks, ft_lattice_titled in scan_anywhere, lattice_near_title in _read_window's not-a-grid refusal): Gale FT
pages whose crossword is a small block on a full newspaper page (r337: 62 "no verdict/no puzzle found" 1973-93, 53 "the ink under the
title is NxN, not a grid" 1970-79 and a few later).
Shape tally (cached rows + one ruled-line pass over each page's ink, no image opened by eye): of the 62, 40 are Tuesday-Friday pages
already due FT_SOL_TITLE's rescan (their rows were read before it landed), 10 are Christmas-week pages (unnumbered puzzles: left alone,
no title is read there), 12 are Mondays and Saturdays; a lattice block is found on 6 of those 12. Of the 53 NxN rows 38 hold a lattice
block, 15 none (rules too faint or the grid printed without a frame).
Cause (1984-09-08 No 5,512, 3371x4724): the grid is 724x717 at x 6-28%, y 51-66%, an article over it, TV listings beside and under
it. Its title line "F.T. CROSSWORD PUZZLE No. 5,512" stands over it and is read by both readers, as "PUZZLE.No.S.S12" / "No. S.512", which
no title pattern takes; and where the title is read the ink locate_grid takes under it joins the print round it, a rectangle that is no
grid shape ("the ink under the title is 372x110, not a grid").
Rule (general; read-time, outside scan() so no scan key moves, solution_key 432a5818529a9b11 unchanged): the page's own evidence for a
grid is a block of RULED LINES: the ink opened by a line a cell long (LATTICE_RULE at SCAN_WIDTH, no text survives it), its broken
rules mended by four dilations (LATTICE_JOIN), whose box is square (squared), 0.08-0.4 of the page's width and shows a crossword's
lattice (box_lattice). (1) A Gale FT page scan() and FT_SOL titled none on has the title bands round each such block read through
ft_tolerant_lines as the archive.org FT's tolerant titles are (FT_LATTICE_READ stamp; the number within the paper's slack, half the
readers agreeing). (2) A Gale FT page that would be refused "not a grid" takes the block standing where locate_grid looks for the
title's grid (its centre in the under/over/left/right crop, the nearest first). Only pages that would not read are moved.
Due: a Gale FT row (a) read with no verdict, a scan (not failed) under a current key holding no puzzle and not stamped
FT_LATTICE_READ, read before the cutoff (its scan is stale: scanned once more, then read); (b) read before the cutoff with a verdict
refused "the ink under the title is ..., not a grid"; neither with an older specific reason."""
import re

from fix_reasons import Reason

TEXT = "Gale FT page whose crossword is a small ruled block, its title and grid found by the block's lattice since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def _gale_ft_row(row):
    return bool(re.match(r"GaleFT(19|20)\d\dUKEnglish/", (row or {}).get("edition") or "")) and "inputs" in row


def rescan(row):
    import file_archive_org_puzzles as fa
    scan = (row or {}).get("scan") or {}
    if not (_gale_ft_row(row) and not row.get("verdicts") and not scan.get("failed")
            and not scan.get(fa.FT_LATTICE_READ) and not scan.get("puzzles")):
        return False
    return row.get("scanKey") in fa.current_keys(fa.GALE_FT) and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def due(row):
    import file_archive_org_puzzles as fa
    if not _gale_ft_row(row) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    if rescan(row):
        return True
    return any(v.get("cause") == "not-a-grid" and str(v.get("refused") or "").startswith("the ink under the title is ")
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
