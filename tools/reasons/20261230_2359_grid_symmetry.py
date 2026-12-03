"""GRID_SYMMETRY (read-time only; scan keys and solution_key unchanged): a grid whose picture was read a row or column short
("the white cells span 14 rows and 15 columns") was refused, its cell pattern thrown away. A printed blocked grid is its own
half-turn, so a missing edge row or column is the rotated opposite one.
Rule (general, every paper, no year or edition gate; runs only where the normal read and the clue-list backsolve both failed, so
a page that files is untouched): trove_grid.read_grid keeps the partial pattern (partial=); tools/grid_symmetry.py places it in
each square of trove_grid.SIZES at most two lines larger on either axis (the missing lines at either edge), completes it by
the symmetry (a cell and mirror both missing is a light), drops a placement where a cell that was read contradicts its mirror or
the blocks are no crossword's, and lays the clue list on each completion as a read grid (ftp.match: every kept clue names a light
with its count; a list short of numbers agrees while no printed clue contradicts the grid). The grid stands only when exactly one
completion agrees. Also: a backsolve that fails records its cause (several-fit, budget, none-fit, lost-numbers) as the verdict's
noGridCause, so a tally can tell them apart.
Due: a row read before the cutoff, unfiled, whose verdict is refused or pending with the picture unread "the white cells span",
no specific fix due."""
from fix_reasons import Reason

TEXT = "page unfiled because its grid picture was read a row or column short, the pattern completed by the print's half-turn symmetry and kept when exactly one completion agrees with the clue list, for every paper"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not str(row.get("edition") or "") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        if v.get("wrote") or v.get("skip") or v.get("gridSymmetry"):
            continue
        if (v.get("refused") or v.get("pending")) \
                and str(v.get("imageUnread") or "").startswith("the white cells span"):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
