"""LATTICE_ANY (fa._read_window; read-time only, scan keys and solution_key unchanged): r345 cluster "refused: the ink under the title is NxN,
not a grid", 93 rows across papers (Gale Sunday Times 28, Gale Independent on Sunday 20, archive.org TheDailyTelegraph 20, FT 8, Gale
Independent 7, Gale Times 7, others 3).
Cause (ledger rows + reader code): the lattice rescues for such a refusal were each gated to ONE paper. LATTICE_UNDER / LATTICE_WHOLE /
LATTICE_HOLD (a small square ink showing a crossword's lattice, its cut whole, the lattice square holding a piece of it) tested
`paper.key == "galetelegraph"`, and LATTICE_WIDEST was due only for Gale Telegraph rows, though archive.org's TheDailyTelegraph sets its
clues over the grid exactly as the Gale Telegraph does (its 20 rows were never offered them: 11-17/18 reads, 528x350 / 838x1254 inks, grids
the pixel floor or a stray title box lost). And FT_LATTICE (a ruled lattice block standing where locate_grid looks for the title's grid)
was gated to Gale FT alone, though every paper whose clues stand beside or under its grid (Sunday Times, Independent on Sunday,
Independent, Times, archive.org FT) was refused the same way with an ink 706x755 / 720x676 / 558x640 (a grid's squared shape, under the
pixel floor) or a speck / rule (28x14, 2x688) under a title standing next to the grid.
Rule (general, no paper or year gate): where the page would be refused "not a grid", the page's own measure stands for the grid and is
tried before the refusal: a paper that sets its clues over its grid takes the lattice square holding / completing / widest on the page
(LATTICE_UNDER, WHOLE, HOLD, WIDEST); every other paper takes the ruled lattice block (lattice_blocks, squared, box_lattice) found in
the crops locate_grid reads (below, over, left, right of the title). Only a page refused here is moved; a page that reads keeps its read.
Due: a Gale or archive.org row read before the cutoff whose verdict was refused "not a grid", no specific fix due."""
from fix_reasons import Reason

TEXT = "page of any paper refused not a grid, the lattice square or ruled lattice block its own page measures read as its grid since"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    return any(v.get("cause") == "not-a-grid" or "not a grid" in str(v.get("refused") or "")
               for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
