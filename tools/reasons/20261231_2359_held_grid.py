"""HELD_GRID (read-time only; scan keys and solution_key unchanged): a page whose clue list parses but whose grid was not
rebuilt ("no grid: the search found no grid", a number or count misread, out of budget, several fits) is laid on the grids its
own paper has printed. Setters reuse whole grids, so the list's numbers, directions and counts often lie on exactly one.
Rule (general, every paper, no year or edition gate; after the normal read, the backsolve, GRID_SYMMETRY, SOLUTION_GRID and
PICTURE_NEAR failed, and the scan read no grid): ftp.held_fit lays the page's kept clues (ftp.match: number, direction, count)
on each distinct block pattern the filing series holds; the grid stands only when exactly one pattern takes every kept clue
with at most ftp.MOST_LOST lights clueless, and, where the page has a solution, that picture reads answers on it.
Due: a row read before the cutoff, unfiled, whose verdict is pending with "no grid" and kept clues, no specific fix due."""
from fix_reasons import Reason

TEXT = "page unfiled because its clue list found no grid, the list now laid on the grids its paper has printed and the one it lies on kept, for every paper"
REREAD = "2026-12-04T22:22:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not str(row.get("edition") or "") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        if v.get("wrote") or v.get("skip") or v.get("gridFromHeld"):
            continue
        if str(v.get("pending") or "").startswith("no grid") and v.get("clues"):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
