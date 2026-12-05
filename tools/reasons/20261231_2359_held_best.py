"""HELD_BEST (read-time only; scan keys and solution_key unchanged): a clue list that lies on no held grid exactly (HELD_GRID's
ftp.held_fit: one misread number, direction or count rejects the true grid whole, or several grids fit) is laid on the grid of its
own paper that misses fewest of its clues (ftp.held_best), standing when it misses at most MOST_DIGIT_SLIPS + MOST_LOST and every
other grid misses more than twice as many; several exact fits are parted by the printed solution's picture. The clues that miss
are left blank, never forced onto a light. The verdict's heldMisses holds the best grid's misses and the runner-up's.
Due: a row read before the cutoff, unfiled, whose verdict is pending with "no grid" and kept clues, no specific fix due."""
from fix_reasons import Reason

TEXT = "page unfiled because its clue list found no grid, the list now laid on the held grid of its paper that misses fewest of its clues, for every paper"
REREAD = "2026-12-05T08:25:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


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
