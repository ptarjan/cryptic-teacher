"""PICTURE_NEAR (read-time only; scan keys and solution_key unchanged): a page whose grid picture measured a lattice but read cells
that are no crossword's ("the lights are not one connected patch", "the light at rNcN has no neighbouring light") was left
unfiled, the picture thrown away. Its cells are mostly right: a numeral's ink read a light as a block, a mirrored pair at a time,
so the lights fall into two patches. The search of the clue list's numbers, directions and counts then has the picture to weigh.
Rule (general, every paper, no year or edition gate; after the normal read, the backsolve, GRID_SYMMETRY and SOLUTION_GRID failed):
trove_grid.read_grid(refused=) keeps the cells it turned away; file_archive_org_puzzles.picture_grid gives them (and the printed
solution's pattern on the same side, where read) to ftp.rebuild_picture: rebuild_near with the printed counts, and where that finds
no grid, with one direction's counts left to the search as rebuild_unsure does. The grid stands only when exactly one grid
disagrees least by ftp.NEAR_MARGIN cells, keeps reconstruct_grid's conventions, ftp.match lays the kept clues on it with at most
ftp.MOST_LOST lights clueless, and, where the page has a solution, that picture reads answers on it (else pending "grid from the
solution reads no answers").
Due: a row read before the cutoff, unfiled, whose verdict is pending or refused with the picture unread by one of those reasons,
no specific fix due."""
from fix_reasons import Reason

TEXT = "page unfiled because its grid picture read cells that are no crossword's, the picture now weighing a search of the clue list's numbers and counts and the one grid nearest it kept, for every paper"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    import file_trove_puzzles as ftp
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not str(row.get("edition") or "") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        if v.get("wrote") or v.get("skip") or v.get("gridFromPicture"):
            continue
        if (v.get("refused") or v.get("pending")) and ftp.refused_picture(v.get("imageUnread")):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
