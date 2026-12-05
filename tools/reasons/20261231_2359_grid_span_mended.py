"""GRID_SPAN (trove_grid.read_grid, stray_patch; read-time only: scan, solution and solved() keys compared unchanged).
Cause: read_grid refused "the white cells span N rows and M columns" for two general reasons. (1) A paper patch of the heading
under the grid (the Q of QUICK CROSSWORD, joined to the frame) stood alone on a 16th row: no crossword row holds one white
cell, so stray_patch drops it when the lattice is then a square of a usual size (telegraph-16845). (2) Faint or dashed cell rules
let neighbouring lights merge into patches too big to count, leaving a row short (ftcryptic-4083's 1979 crop, 71 patches of
~109): a grid refused so is read again with the rules mended (white_cells mend), and only then.
Due: a row read before the cutoff whose verdict was refused or pending with imageUnread or reason "the white cells span", not
filed, no specific fix due."""
from fix_reasons import Reason

TEXT = "page whose grid picture was refused as 'the white cells span N rows and M columns' (a stray patch, dashed rules), read again"
REREAD = "2026-12-31T23:59:00+00:00"  # the placeholder land_batch.sh stamps with the push time


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
            or fa.specific_fix_reason(row):
        return False
    return any("the white cells span" in str(v.get(k) or "") and not v.get("wrote")
               for v in row.get("verdicts") or () for k in ("imageUnread", "refused", "pending"))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
