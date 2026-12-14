"""CLOSED_BLOCKS (fa.closed_lattice_blocks in fa.cited_box, fa.cited_titled's stamp closedBlocks; scan_anywhere, outside scan(): scan keys and solution_key unchanged).
Fault (Gale Telegraph 1950s, the pages whose scan finds no puzzle: 27 of 105 are fully hunted and still untitled, 14 of them with their number pinned by
the neighbouring issues; 1930-49 the same for 10 + 1): cited_box finds the page's heading only in bands round a ruled lattice block, and failing
that puts a title box over the largest block; lattice_blocks opens the page's ink by a rule a cell long, and a faint print breaks the rules (1958
Telegraph: no block on 4 of 4 pages checked), so the cited number titles nothing. With the gaps of CLOSED_GAP pixels closed (grids_on's `close`, as
closed_grid and closed_under_clues do), the grid-shaped ink that shows a crossword's lattice (box_lattice) is found again on some of them: 1958-06-25's
858x880 grid (the Quick's stippled grid and the solution's are not lattices or are smaller); 1958-11-14 and 1958-12-05 still show none.
Rule (any Gale paper whose citations carry puzzle numbers, decided by the page's own ink): where lattice_blocks shows no block, closed_lattice_blocks's are the
page's blocks. Only a page with no block reaches it, so no page that titles is moved; cited_titled keeps only a box it finds.
Due: a Gale row of a CITED paper scanned under a current key, looked over by cited_titled (citedRead) before this stamp, no title, no verdict, whose number
the neighbouring issues settle (cited_settled): scanned again once, then read. No cutoff: the scan's closedBlocks stamp ends it."""
from fix_reasons import Reason

TEXT = "Gale page whose cited number is settled but whose ruled lines showed no lattice block, its grid found since as the ink with its broken frame closed"


def rescan(row):
    import file_archive_org_puzzles as fa
    return fa.closed_blocks_stale(row)


def due(row):
    import file_archive_org_puzzles as fa
    if fa.specific_fix_reason(row):
        return False
    return "inputs" in row and rescan(row)


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due, rescan=rescan)
