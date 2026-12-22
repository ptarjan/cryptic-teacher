"""LATTICE_STEP (fa.lattice_step in under_edges(lattice=True); read-time, any page whose lattice window is tried; scan keys unchanged).
Cause: UNDER_LATTICE counted the columns' numbers at whole multiples of the pitch from the first column's edge to the second's, within one
10 px bin. The first edge comes from another window and another column's numbers, so the pitch is a few px out and the third column is
missed: Gale Sunday Times 1931-07-19's numbers stand at 1793, 2043, 2285 and 2539, the pitch from 1780 to 2040 sought the third at 2300,
three lines counted where four are wanted, and 11 to 22 down went unread ("no reading laid a clue on it"). Each column is now sought a
pitch on from the last column's own numbers, with the tolerance the column's edge already used.
Replay on the cached words (columns() of the old and new edges): 1931-07-19 lays no DOWN line before, 12 of its 13 blank lights after
(7 down's number is in en5's reading, not ch's); 1931-07-26 lays all 8 blank lights in ch and en5; 1937-10-10 4 of 6 blank DOWN.
Due: the listed pages, where the cached windows gave no edges before and give them now, read before REREAD with a light still unfiled."""
from fix_reasons import Reason

TEXT = "Gale Sunday Times page whose DOWN columns under the grid went unfound as their pitch drifted, each sought from the one before since"
REREAD = "2026-12-22T16:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
PAGES = frozenset("GaleSundayTimes" + d[:4] + "UKEnglish/" + d for d in ("1931-07-19", "1931-07-26", "1937-10-10"))


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or row.get("edition") not in PAGES or fa.specific_fix_reason(row):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
        and any(isinstance(v, dict) and not v.get("complete") for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
