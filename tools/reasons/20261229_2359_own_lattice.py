"""OWN_LATTICE (fa.own_lattice, called by fa.reframed where partial_lattice finds no lattice at SOLUTION_BLOCKS; outside read_solution's
reach: solution_key and the scan keys unchanged; kept refusals are read again once, fa.owned_stale).
Cause (12-15, cached page windows, no OCR): partial_lattice cuts light from block by Otsu over EVERY cell its lattice lays on the window,
the clue text round the grid included. ftcryptic-9182 and telegraph-14301: the grid's own window (352 / 334 px) scores 0.938 / 0.879, the
same grid in reframed's reach 0.80 / 0.84 (a pitch-13 lattice over text columns wins). The same frame scores 0.30-0.45 under the
every-cell cut and 0.96-1.0 under the cut of its own cells (5 of 5 grids found so; a tight window cut at the frame confirms 0.99-1.0).
In a sample of 36 of the 431 the window search misses 17 (47%) though the crop scores 0.85 or more.
Rule: own_lattice ranks candidate lattices by contrast (mean paper of the cells the grid leaves light less its blocks') and takes the cut from
the cells under the grid alone. reframed asks it only where partial_lattice found nothing (no lattice partial_lattice finds is lost), accepts
only a WHOLE grid in the window (not a half running off it) at OWN_LATTICE_BLOCKS (0.95), and only where heading_pairs proves the heading
the puzzle's own (a number printed or a caption's day), whatever the blocks the re-read gives.
Control (cached windows, base misses only, neighbours N-2..N+2 whose grid differs by 10 cells or more laid on the same picture): of 26 base
misses, 13 gain a whole-grid lattice at 0.95 or more (telegraph 8, independent 3, ftcryptic 2) and 0 of the 35 second-sample neighbour trials do
(the first sample's neighbours read 0.86-0.91). The neighbours that score 1.0 (telegraph-10412, 10456, 10473, 10631, 10896, 15318; 10495,
12012 and independent-7004 on base-hit ids) all do so at an overlap of
120 of 225 cells: a lattice laid half off the window, whose own-cell cut is fitted on half the cells and fits anything. A whole grid has no such slack: its
best neighbour reads 0.65-0.91. One counterexample remains and is not covered: ftcryptic-4922 (a neighbour) scores 1.0 over its whole
grid on the picture of ftcryptic-4921 whose own grid partial_lattice finds at 0.858: lattice agreement cannot part FT neighbours that
share most of their blocks, so the heading proof stays the pairing's only proof (blocks and letters cannot part them either).
Due: the 263 ids of tools/data/own_lattice_ids.json (heading proved by number or caption), refused for their blocks; each is read again once."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "solution grid refused for its blocks, its lattice found by the cut of the grid's own cells, read again with its fitting letters standing"
REREAD = "2026-12-15T19:55:00+00:00"  # placeholder land_batch.sh stamps with the push time

_IDS = []


def ids():
    """{puzzle id} of the data file's "ids" (263), once per process."""
    if not _IDS:
        _IDS.append(set(json.loads((Path(__file__).resolve().parent.parent / "data" / "own_lattice_ids.json").read_text())["ids"]))
    return _IDS[0]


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
            if not v.get("solutionFrom") or v.get("id") not in ids() or not isinstance(s, dict) \
                    or s.get("refused") != fa.BLOCKS_REFUSED:
                continue
            filed = fa.filed_state(fa.filing_series(paper), v.get("number"))
            if filed is not None and not filed[0] and not fa.specific_fix_reason(row):
                return True
    return False


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, solution_fix=True, kept=True, due=due)
