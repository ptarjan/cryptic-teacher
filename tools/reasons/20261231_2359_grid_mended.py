"""GRID_MENDED (fa.grid_mended, decide; read-time only, no scan or solution key moves).
Cause: a full read whose picture grid differs from the held file's was skipped "already held: the reading votes in
cross_validate.py": improves(), keep_held_clues and mend_held all compare puzzle_grid and treat a different grid as another
puzzle's, so a held grid read by an older reader (a white cell filed as a block, a light 1-3 cells short, off the print's
half-turn symmetry) was never replaced by the right reading of the same crop (times-252 ledger 12-04: grid "image",
solution blocks 1.0 on the new grid; times-164/165/166/183/192, ftcryptic-4061/5216).
Rule: a held file of this tool with a published (picture) grid, off half-turn symmetry, is replaced by a full reading of the
same size whose picture grid is symmetric, when no held clue goes blank by it; answers of unchanged lights are kept.
Due: a row read before the cutoff whose full-read verdict has an image grid, is not refused, wrote nothing and was skipped
as already held, no specific fix due."""
from fix_reasons import Reason

TEXT = "page whose picture grid was never allowed to replace a held grid off half-turn symmetry (a cell read as a block), read again"
REREAD = "2026-12-05T15:25:00+00:00"  # the placeholder land_batch.sh stamps with the push time


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
            or fa.specific_fix_reason(row):
        return False
    return any(v.get("grid") == "image" and not v.get("refused") and not v.get("answersOnly") and not v.get("wrote")
               and str(v.get("skip") or "").startswith("already held") for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
