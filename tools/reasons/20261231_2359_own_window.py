"""OWN_WINDOW (fa.own_window, fa.reframed's candidate lattices; outside read_solution's reach: solution_key and the scan keys unchanged):
the grid's own lattice looked for on its heading's side of the page only, and a lattice by the grid's own cells below OWN_LATTICE_BLOCKS
standing by its letters.
Cause (12-15, 17 Independent puzzles refused "its blocks are not the puzzle's" after NAMED_DAY paired their captions): reframed()'s window
reached 400 px above, 800 below and 800 right of the heading, so partial_lattice and own_lattice found a lattice of half or twice the pitch
(11-17 px or 48 for the true 22-25) over the clue text and the crossword in 11 of 17; a partial_lattice at 0.85 lying off the heading's
column (2053, 2040) ended the search before own_lattice ran; and own_lattice's true lattices (225 of 225 cells) were thrown away for
agreement 0.938-0.947 against OWN_LATTICE_BLOCKS 0.95 (2048, 2040, 2032, 1999). On the window below the heading (own_window: its column to
200 px either side, 500 px down) own_lattice finds the true lattice on 11 of 16 (cached pages, pure functions; 1489 too, whose grid is another puzzle's): 2053 .996, 2105 .969, 2048 .960,
2040 .982, 2032 .960, 1999 .960, 4849 .964, 2100 .907, 2095 .907, 4526 .876, 2044 .858. Below 0.95 the reading stands only through
lettered_fit (the lights worded, no word twice, every crossing agreeing) on a page that proves the heading the puzzle's own
(heading_pairs): blocks alone never prove a neighbour's grid apart (neighbours N-3..N+3 laid on the same picture agree 0.46-0.93).
Due: rows already reread after NAMED_DAY's landing (FROM) and still refused for their blocks, with no answer filed.
Not helped: 1489 (the printed grid is another puzzle's: a 15-letter light the held clues lack), 4719, 4521, 1924, 1925, 1923 (no lattice
at SOLUTION_BLOCKS on the tight window either)."""
from fix_reasons import Reason

TEXT = "solution grid refused for its blocks, read again on the lattice found by its own cells under its heading"
REREAD = "2026-12-15T23:59:00+00:00"  # placeholder land_batch.sh stamps with the push time
FROM = "2026-12-15T18:48:00+00:00"  # NAMED_DAY's landing: a row read since it was read by the lattice code and is still refused


def due(row):
    import file_archive_org_puzzles as fa
    sq = fa.scan_queue
    if not row or not sq.read_before(row, sq.when(REREAD)) or sq.read_before(row, sq.when(FROM)):
        return False
    paper = fa.paper_of(row.get("edition", ""))
    for v in row.get("verdicts") or ():
        s = v.get("solution")
        if not v.get("solutionFrom") or v.get("answers") or not isinstance(s, dict) or s.get("refused") != fa.BLOCKS_REFUSED:
            continue
        filed = fa.filed_state(fa.filing_series(paper), v.get("number"))
        if filed is not None and not filed[0] and not fa.specific_fix_reason(row):
            return True
    return False


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, solution_fix=True, kept=True, due=due)
