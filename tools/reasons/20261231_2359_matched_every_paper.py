"""MATCHED_EVERY_PAPER (fa.read_solution's matched_box fallback, open to every paper; solution_key and solved()'s key pinned, scan keys
unchanged): a solution grid whose ink box is not the grid, or whose blocks read below SOLUTION_BLOCKS though the picture holds the
puzzle's own lattice, is read on the lattice matched_box finds by the puzzle's blocks, as the Times' and Gale Times' grids have been
(CELLS_CLASSIFIED papers only).
12-11 sample of the last 160 solution reads (full_pass.log, ledger filed.jsonl): 22 reads of 3,714 s filed no answer and were refused
"its blocks are not the puzzle's", 7 of them Gale Telegraph 1976-77 (blocks 0.63-0.87 as read). Measured on the page the solution picture
(the crop read_solution cuts, a heading box's width and 1.4 widths down) with matched_box and the held puzzle's blocks: agreement 1.0 on
the six Telegraph grids tried (telegraph-15979, 15955, 15941, 15929, 15925, 15921; the held grid's blocks agree cell for cell, the
neighbours' at 0.70-0.95), the lattice 343 px wide at pitch 22.8. reframed()'s partial_lattice put the frame at 0.80-0.98 (0.84 for
15925, under SOLUTION_BLOCKS, so it was left refused; 0.80 and a 14 px pitch for 15921, off the grid) where matched_box finds it exactly;
the read took matched_box only for a CELLS_CLASSIFIED paper (classify), so no Telegraph, Independent or FT grid used it.
Rule (every paper, no year gate, no new threshold): the fallback read_solution already has runs for every paper; its reading stands only as
any reading does, by its own blocks (SOLUTION_BLOCKS, or near_read), and its answers only as words (worded).
Due: a row (the edition's last full read) read before the cutoff with a linked solution grid refused for its blocks or for the ink under
its heading (fa.GRID_REFUSALS), not few_unsure's (its blocks read at SOLUTION_BLOCKS or more), for a puzzle filed without every answer, no
specific fix due, whose kept reading (CROPS/solution_reads) has no "gridMatched" mark. solved() reads such a kept reading again once
(matched_stale). Answers only (solution_fix): the scan stays."""
from fix_reasons import Reason

TEXT = "solution grid refused for its blocks or its ink, read again on the lattice matched by the puzzle's blocks, as for every paper"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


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
                    or not str(s.get("refused") or "").startswith(fa.GRID_REFUSALS) or s.get("fewUnsure") is not None \
                    or float(s.get("blocks") or 0) >= fa.SOLUTION_BLOCKS:
                continue
            name = str(v["solutionFrom"]).split(" leaf ")[0]
            filed = fa.filed_state(fa.filing_series(paper), v.get("number"))
            if filed is not None and not filed[0] and not fa.specific_fix_reason(row) and fa.matched_scope(name, v.get("number")):
                return True
    return False


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, solution_fix=True, kept=True, due=due)
