"""DETACHED_PICTURE (read-time only; scan keys and solution_key unchanged): a page whose grid picture read as a half-turn symmetric
crossword whose only fault is lights in more than one patch ("the lights are not one connected patch") was left unfiled, though the
lattice read right: early Times grids (1944-56, 19 pages with a clue list that read well) wall off part of the lights with blocks,
and the picture's light count equalled the clue list's (30 of 30, 32 of 32). ftp.detached_picture keeps such a picture as the grid
when ftp.match lays every clue on a light of its number, direction and count with every light clued, no light in a cell of no
light, and at most ftp.MOST_LOST lights uncounted. No year or paper gate.
Due: a row read before the cutoff, unfiled, whose verdict is pending or refused with the picture unread as "not one connected
patch", no specific fix due."""
from fix_reasons import Reason

TEXT = "page unfiled because its grid picture, read right, has blocks walling off part of the lights, now kept as the grid when every clue lies on it by number, direction and count, for every paper"
REREAD = "2026-12-05T01:40:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not str(row.get("edition") or "") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        if v.get("wrote") or v.get("skip") or v.get("gridFromPicture"):
            continue
        if (v.get("refused") or v.get("pending")) and str(v.get("imageUnread") or "").startswith("the lights are not one connected patch"):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
