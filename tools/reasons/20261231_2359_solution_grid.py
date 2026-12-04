"""SOLUTION_GRID (read-time only; scan keys and solution_key unchanged): a page whose grid picture was unread and whose clue list
the backsolve found no unique grid for ("no grid: the search found no grid / ran out of budget / numbers lost / several fit")
was left unfiled although the printed solution's picture shows the blocks.
Rule (general, every paper, no year or edition gate; runs only after the normal read, the backsolve and GRID_SYMMETRY failed):
file_archive_org_puzzles.solution_grid reads the block pattern of the puzzle's linked solution picture on each side the clue
list can fill (two cuts of the cells' paper share), keeps a pattern that is a crossword's grid (reconstruct_grid conventions)
and on which ftp.match lays every kept clue by number and count with at most ftp.MOST_LOST lights left clueless, and stands
only when all such patterns are one grid. The grid is then filed only if the solution reads answers on it (else pending
"grid from the solution reads no answers").
Due: a row read before the cutoff, unfiled, whose verdict is pending "no grid" with the picture unread, no specific fix due."""
from fix_reasons import Reason

TEXT = "page unfiled because no grid could be rebuilt from its clue list, the block pattern now read off the printed solution's picture and kept when the clue list lies on it, for every paper"
REREAD = "2026-12-04T18:45:00+00:00"  # hand-set past the push: old code reads on until the queue reloads


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not str(row.get("edition") or "") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        if v.get("wrote") or v.get("skip") or v.get("gridFromSolution"):
            continue
        if str(v.get("pending") or "").startswith("no grid") and v.get("imageUnread") \
                and v.get("number") in (row.get("solutionsSeen") or ()):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
