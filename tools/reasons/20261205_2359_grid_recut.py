"""GRID_RECUT (fa.recut_grid, trove_grid.read_grid(cuts=); scan boxes and keys unchanged): a Gale page refused "no reading parses"
because every reading was dropped "N of M counted clues lie on the grid" (r339: ~13 Gale Times rows, 1935-2006).
Cause (2005-07-29): the grid's lattice was read right but the split of its cells' scores between lights and blocks was the widest
gap of the pair scores, which sat one cell off (a block with a speck of print scored 0.93 of the top, read as a light's mirror):
1-across read 15 where the clues print 6, so 12 of 28 clues fit. The split one gap higher fits 26 of 27 (en5 27 of 28).
Rule (general, read-time): when screened() keeps no reading and some were dropped for lying off the scanned grid, every other split
of the lattice's scores (each gap between pair scores, passing the grid's own checks) is read against the readings' counts, and
the one on which most readings stay, with most clues on its lights, is the page's grid. A page that screens keeps its grid; a
split no reading fits leaves the page refused as before, so a retry cannot leave a page worse.
Due: a Gale row read before the cutoff with a verdict refused "no reading parses" and a reading dropped for lying off the grid."""
import re

from fix_reasons import Reason

TEXT = "Gale page refused no reading parses, every reading off its grid, the lattice's other light and block splits read against the clue counts since"
REREAD = "2026-12-01T06:01:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not re.match(r"Gale\w+?(19|20)\d\dUKEnglish/", rel) or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    return any(v.get("refused") == "no reading parses"
               and any("lie on the grid" in str(w) for w in (v.get("dropped") or {}).values())
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
