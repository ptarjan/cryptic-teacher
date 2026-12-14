"""CLOSED_UNDER_CLUES (_read_window's "not a grid" fallbacks; read-time, outside scan(): scan keys and solution_key unchanged).
Fault (Gale Telegraph 1958, 15 of 20 sampled rows refused "the ink under the title is WxH, not a grid", 1958-05-19..06-20): the print is faint, so the
grid's frame and rules break into pieces and no one patch of ink is grid-shaped; grid_under_clues' crop (CLUES_ABOVE_SPAN, unscaled) takes a corner of
the grid or the clue column (498x546, 248x310, 294x202), and the lattice fallbacks (LATTICE_WHOLE/HOLD/WIDEST) find no whole square either.
Rule (any clues-above paper, decided by the page's own ink): after every other fallback has failed, the page's grid-shaped ink with gaps of CLOSED_GAP
pixels closed (the closing closed_grid uses for a Times page's broken frame), taken as grid_under_clues' reach takes a grid (under the title within
CLUES_ABOVE_SPAN, the one under its left edge first), is the grid. Only a page refused "not a grid" reaches it, so no page that reads is moved.
Sample on the page images (closed_under_clues only, no read): 4 of 8 refused pages get an 862x894 / 728x750 / 874x922-style grid (1958-06-17, -19, -20,
05-27); 4 (1958-06-11, 1959-06-09, 1959-09-15, 1950-12-15) still find none; no filed page can change.
Due: a row of a clues-above paper read before the cutoff whose last verdict is refused "the ink under the title is WxH, not a grid"."""
from fix_reasons import Reason

TEXT = "clues-above page refused 'the ink under the title is WxH, not a grid', its grid found since as the page's grid-shaped ink with the broken frame's gaps closed"
REREAD = "2026-11-19T23:59:00+00:00"  # land_batch stamps the push time


def due(row):
    import file_archive_org_puzzles as fa
    from pathlib import Path
    rel = (row or {}).get("edition") or ""
    if not rel or not fa.paper_of(Path(rel)).clues_above or fa.specific_fix_reason(row) \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any(isinstance(v, dict) and str(v.get("refused") or "").startswith("the ink under the title is")
               and str(v.get("refused")).endswith(", not a grid") for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
