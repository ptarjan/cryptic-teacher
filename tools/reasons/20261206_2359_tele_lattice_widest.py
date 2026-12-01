"""LATTICE_WIDEST (fa._read_window, fa.lattice_widest; read-time, scan boxes and keys unchanged): r340 cluster "GaleTelegraph | refused:
the ink under the title is NxN, not a grid", 49 rows 1970-2000.
Cause: the scan's title box is the Quick crossword's ACROSS (or a stray box), so the ink under it is no grid, and neither LATTICE_HOLD
(a lattice square HOLDING that ink) nor LATTICE_WHOLE finds the cryptic's grid, which lies elsewhere on the page (left of the title,
or well under it: 33 of 49 pages show a lattice square 0.14-0.22 of the page's width, the Quick's the narrower one).
Rule (general, any clues-above Gale daily paper, not gated to the Telegraph): where a page would be refused "not a grid" under its title box, its grid is the page's widest square
ink showing a crossword's lattice (box_lattice), alone at that width (no other within LATTICE_WIDEST_ALONE of it); the clue window
is then the layout's own, and the alternates (TELE_ABOVE_LISTS: the cryptic's heading over the lists) are tried when it is poor and
kept only if they score better. Only a page refused here is moved; a page that reads keeps its read.
Due: a Gale Telegraph row read before the cutoff, refused "not a grid" (no specific reason)."""
from fix_reasons import Reason

TEXT = "Gale Telegraph page refused not a grid under a stray title box, the page's widest lattice square read as its grid since"
REREAD = "2026-12-01T07:03:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not rel.startswith("GaleTelegraph") or "inputs" not in row \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    return any(v.get("cause") == "not-a-grid" or "not a grid" in str(v.get("refused") or "")
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
