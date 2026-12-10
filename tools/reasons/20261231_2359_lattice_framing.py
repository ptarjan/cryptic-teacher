"""LATTICE_FRAMING (fa.reframed, called by solved(); solution_key unchanged by it, no pin): a solution grid refused "its blocks are not
the puzzle's" whose puzzle lattice partial_lattice finds in the page (agreement 0.85-1.0 over the whole grid) is read with that lattice as
one more framing.
12-10 audit of the Telegraph's and Sunday Telegraph's 401 puzzles filed with no answers and refused so (1960s-70s mostly), 75 of them read
after REFRAMED_GRID landed (12-06): partial_lattice finds the puzzle's own 15x15 lattice, agreement 0.85-1.0 over all 225 cells, for 14 of the
75 (19%, 1964-83), yet the reader read the cut at 0.73-0.75 for 12 of them (crop_blocks): framings() finds a frame's outer rules, and the
1960s-70s print's frame is broken or touches a neighbour's ink, so the lattice partial_lattice laid on the grid is not among them. Of the
other 61: 22 blocks 0.85-0.97 with fewer than NEAR_SHARE of the lights accepted (few_unsure: letters, not blocks), 37 with no lattice of the
puzzle's blocks in the window (another grid printed, or the held grid wrong; not mended here). Pre-12-06 reads (326): of 30 measured, 10 had the
whole lattice (agreement 0.85-1.0, 225 cells, 20-25 px pitch): the crop's ink box had lost a strip of the grid's frame (telegraph-14159 274 px of
its 324 px width), squares() cut that width off the top and the foot was cut.
Rule (every paper, no year gate; refused grids only, so no filed answer can move): reframed() passes partial_lattice's lattice, in the cut's
pixels (CROP_SCALE), as read_framed's `framing`; the reading stands only by its own blocks (SOLUTION_BLOCKS or near_read) and few_unsure's
share of lights, as before. Kept readings refused for their blocks are read again once (latticed_stale, "latticed" mark).
Due: a row read before the cutoff with a linked solution grid refused for its blocks (not few_unsure's: blocks under SOLUTION_BLOCKS) for a
puzzle filed without every answer, no specific fix due. Answers only (solution_fix): the scan stays."""
from fix_reasons import Reason

TEXT = "solution grid refused for its blocks, read again with the puzzle's own lattice (found by its blocks) as a framing"
REREAD = "2026-12-10T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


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
                    or s.get("refused") != fa.BLOCKS_REFUSED or s.get("fewUnsure") is not None \
                    or float(s.get("blocks") or 0) >= fa.SOLUTION_BLOCKS:
                continue
            filed = fa.filed_state(fa.filing_series(paper), v.get("number"))
            if filed is not None and not filed[0] and not fa.specific_fix_reason(row):
                return True
    return False


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, solution_fix=True, kept=True, due=due)
