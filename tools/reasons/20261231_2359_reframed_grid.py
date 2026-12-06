"""REFRAMED_GRID (fa.reframed, called by solved(); partial_lattice): a solution grid found and refused "its blocks are not the
puzzle's" (Independent 883, FT 458, Telegraph 385, Sunday Telegraph 22, Times 97 puzzles filed with no answers) is read again on
the puzzle's own lattice, found by its blocks in a window round the heading.
Cause (measured 12-05 on the saved crops of 40 refused grids, independent-8338 and -8073 first): the crop read_solution cuts is the
heading box's width and 140 px by 1.4 widths of the page, and the grid is larger: the Independent's 15x15 grids stand in it as
12-14 cells a side (independent-8338 13.7 columns, -8073 13 rows and columns), cut on the right and at the foot, Telegraph's lack
a column, FT's start some rows in. The crop's cells are the puzzle's block for block (agreement 1.0 over 144-210 cells), but
the reader stretches the puzzle's whole lattice over them and reads 0.65-0.8. Not a misaligned lattice, pale cells, a neighbour's
heading or another puzzle's grid in those; a minority (heavy-print FT, hand-lettered grids read at 0.5-0.6) fit no lattice and stay refused.
Rule (general, every paper, no year or edition gate): when read_solution refuses a grid for its blocks, partial_lattice looks
for the lattice of the puzzle's own blocks in a window grown 800 px round the heading box (its cells' agreement at
SOLUTION_BLOCKS or more over at least half the grid's cells, standing in the heading's column); the grid is cut whole and read as
read_solution reads, and the reading stands only by its own blocks over the whole lattice (SOLUTION_BLOCKS, or near_read) and
few_unsure's share of lights. A picture that is not the puzzle's stays refused.
Outside scan(), read_solution and solved()'s code key (code_reach keys compared before and after: solution_key 432a5818529a9b11,
solved a3a5f0012035b095, scan keys unchanged); the kept readings refused for their blocks are read again once (reframe_stale).
Due: a row read before the fix with a linked solution grid refused for its blocks for a puzzle filed without every answer, no
specific fix due. Answers only (solution_fix): the scan stays."""
from fix_reasons import Reason

TEXT = "solution grid refused for its blocks, read again on the puzzle's own lattice found in a window round its heading"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder land_batch.sh stamps with the push time


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    if not row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    paper = fa.paper_of(row.get("edition", ""))
    full = edition_commit.full_row(row) or row
    for r in (row, full):
        for v in r.get("verdicts") or ():
            s = v.get("solution")
            if not v.get("solutionFrom") or not v.get("id") or not isinstance(s, dict) \
                    or s.get("refused") != fa.BLOCKS_REFUSED:
                continue
            filed = fa.filed_state(fa.filing_series(paper), v.get("number"))
            if filed is not None and not filed[0] and not fa.specific_fix_reason(row):
                return True
    return False


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, solution_fix=True, kept=True, due=due)
