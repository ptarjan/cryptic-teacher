"""TITLE_QUARTERS_FIRST (_read_best_windows' window order; read-time, outside scan(): scan keys and solution_key unchanged).
Fault (Gale Telegraph 1930-37, about 30 pages measured, "no reading parses"): the clue lists stand in four columns under the grid (ACROSS over
the first two, DOWN under it and on in the third and fourth, no counts), the title right over the grid. _read_page_routed queues the windows
"titlequarters" and "titlequartersheads" for such a page (title_heads_grid, and quarter_gutters: the ink under the grid holds the three gutters of
four columns) and puts them at the front, but the ringed, numbered, overhang, hang and grow windows were inserted in front of them afterwards:
each reads print over and beside the grid, costs a page of OCR reads, and the optional share (optional_spent) or the VLM_WINDOWS cap ended the pass
before the four-column window was reached: most of the pages have no cached window under their grid at all.
Rule (any paper, decided by the page's own measure, the evidence already required to queue the windows): the four-column windows are read ahead of
every other alternate window. Kept only if crop_window.score reads better, so a page that files is untouched.
Due: a row of a clues-above paper read before the cutoff whose last verdict is refused "no reading parses" and whose refused windows do not hold
"titlequartersheads" (both four-column windows already read and refused). 66 of the 120 sampled Gale Telegraph rows (26 of the 32 1930-37 rows
with a verdict)."""
from fix_reasons import Reason

TEXT = "clues-above page refused no ACROSS and DOWN lists, its title-over-grid four-column windows (ink gutters under the grid) read since ahead of the ringed, numbered, hang and grow windows"
REREAD = "2026-12-14T13:54:00+00:00"  # land_batch stamps the push time


def due(row):
    import file_archive_org_puzzles as fa
    from pathlib import Path
    rel = (row or {}).get("edition") or ""
    if not rel or not fa.paper_of(Path(rel)).clues_above or fa.specific_fix_reason(row) \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    for v in row.get("verdicts") or ():
        if not isinstance(v, dict) or v.get("refused") != "no reading parses":
            continue
        # The verdicts keep no layout measure (the ink gutters are read on the page), so the evidence here is the refusal itself; a page
        # whose four-column windows were both read and refused (windowsRefused) is not read for them again.
        if "titlequartersheads" not in (v.get("windowsRefused") or {}):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
