"""RING_LEFT_CUT + TELE_RULE_GUTTER + RING_EVEN_COLUMN (fa.tele_left_edge / ringed_columns / ring_start_columns; read-time, no scan key moves).
Follows 20261231_2359_ring_starts: the Gale Telegraph 1941-44 pages it left refused (1942-11-24, 1942-11-02, -16, 1943-05-11 ...) are three
clue columns over a grid whose lattice the scan found under them ("under its clues, a small square lattice"), every reader "no ACROSS and DOWN
lists under the grid". Causes measured on the page and its cached words (1942-11-24): (a) the window's left edge (the lattice's less the
margin) ran through the first column's print, 82 px inside its numbers, so no number "1 A", "5 A", "9" ... was read; tele_left_edge's walk
to the gutter failed because a 3 px rule inside the 28 px gutter left two blank runs under TELE_CUT_GAP; ringed_columns never moved its edge;
(b) the middle column held two clean clue starts (its other lines joined to the column before's by the reader), under RING_MIN_STARTS, so two
columns were found, not the three.
Rule (any clues-above paper, decided by the page's ink and words): a thin rule between blank runs is no print in the gutter walk; the ringed block
starts at that measured edge; a two-start cluster midway between two kept columns is a column. Measured on one page, uncached read: 0 lights
laid, now 23-24 of 28; the page does not file yet (merged lines at the right column).
Due: a clues-above row read before the cutoff, refused "no reading parses" with every reader's text "no ACROSS and DOWN lists" (the refusal is the
measure: no year gate; the pages the fix cannot change read as before and are kept only if crop_window.score reads better), no older specific reason."""
from fix_reasons import Reason

TEXT = "clues-above page whose first column's clue numbers lay outside the window (a rule in the gutter) and whose middle column was missed, read since from the measured edge"
REREAD = "2026-12-18T12:00:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row) or not fa.paper_of(row.get("edition", "")).clues_above:
        return False
    for v in row.get("verdicts") or ():
        texts = list(v.get("unparsed").values()) if isinstance(v.get("unparsed"), dict) else []
        if v.get("cause") == "no-reading-parses" and texts and all("no ACROSS and DOWN lists" in str(t) for t in texts):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
