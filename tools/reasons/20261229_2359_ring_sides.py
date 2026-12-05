"""RING_SIDES (fa.read_page: the "ringed" window offered after the sides window too; read-time, no scan key moves).
Cause: Gale Telegraph 1941-43 pages (1941-03-12, -13, -17 read 12-04, window "lead"/"titleover") set the cryptic's clue block over and right of the
grid, headed "No. N ACROSS", with the title just over the grid. sides_columns takes any page whose title stands within SIDES_BAND of its grid for
clue columns either side of the grid and ends the window at its own edge, which here runs through the right-hand print column; the "ringed"
window was offered only when no sides window was taken (`not sides`), so these pages ended incomplete (lights blank "no reading laid a clue on it",
"1-across: the enumeration reads as ['4'], the grid holds 14 letters").
Rule (any clues-above paper, decided by the page's own words): a default window that is sides_columns' and whose right edge cuts print
(window_cut on the cached and read words: crop_window.CUT or more boxes ending at the edge) is followed by the ringed window, first of the other
windows, kept only if crop_window.score reads better, so a page that reads cannot read worse. Same measure as the over-the-grid window's.
Due: a clues-above row read before the cutoff whose verdict is incomplete (not refused, not complete) with lights no reading laid a clue on, whose best
read came from the "lead" or "titleover" window, the pages this was seen on (other rows wait on those rereads' yield).
Not measured offline (no OCR, Paul 12-01): live rereads are the A/B."""
from fix_reasons import Reason

TEXT = "clues-above page whose sides window ended inside a print column, the clue block over and right of the grid read as the window after it, since"
REREAD = "2026-12-05T03:18:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    rel = (row or {}).get("edition") or ""
    if not rel.startswith("Gale") or fa.specific_fix_reason(row) or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if not fa.paper_of(rel).clues_above:
        return False
    for v in row.get("verdicts") or ():
        if isinstance(v, dict) and not v.get("refused") and v.get("complete") is False and v.get("window") in ("lead", "titleover") \
                and any("no reading laid a clue" in str(t) for t in (v.get("blank") or {}).values()):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
