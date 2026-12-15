"""LETTERED_LATTICE (fa.lettered_fit / fa.fitted_stale, called by fa.reframed; outside read_solution's reach: solution_key and the scan keys unchanged):
a solution grid refused "its blocks are not the puzzle's" whose own lattice partial_lattice finds by the puzzle's blocks at SOLUTION_BLOCKS
or more, yet whose cells read short of it under trove_solution_ocr's fixed block cut (BLOCK_PAPER): heavy or speckled letters fill the light
cells and read as blocks (12-15 montage of 12 refused crops: 9 letter-dense solution grids; 32 refused rows searched on the page: 11 hold the
target's blocks under the heading at 0.87-1.0, 6 of them at 1.0).
Rule (general, every paper, no gate): reframed lets the lattice stand by the puzzle's own blocks (partial_lattice, as before) and the letters
of the lights read on it stand where lettered_fit holds them to a grid's standard: each light a word or the words of its enumeration (worded;
a name or phrase is left out as the matched grid's read leaves it), at least NEAR_SHARE of the lights, no word twice, every crossing agreeing;
few_unsure and the filing's cross_validate votes still follow. Stats gain "lettered". The heading's number is the pairing proof, so the
rule stands only where heading_prints_number finds the puzzle's own number (as solution_number reads it) in the cached whole-page reads round the
heading's box; and a reading that stands so is refused against any filed answer it reads as another word (lettered_clash: the answers-only
path before wrong_grid, the full read after foreign_owner).
Measured (no page or OCR read): the recogniser words are not cached for these crops' lattices (156 of 156 replays missed), so the letters
cannot be shown offline. Control on 1,050 puzzles with published answers (350 each FT, Telegraph, Independent): a perfect reader of puzzle P's
picture under neighbour Q's grid (same size, blocks agree at 0.85 or more) is accepted for 6,047 of 68,318 FT pairs with differing blocks (9%),
1,125 of 46,742 Independent (2%), 2,210 of 30,778 Telegraph (7%), and for nearly every pair whose grids are identical: blocks and
enumerations cannot part a neighbour's solution from the puzzle's; only the heading's number does. The list: 538 of the 781 refused rows are
refused by read_solution for blocks under SOLUTION_BLOCKS (the rest are few_unsure's, which reframed never sees), 431 of those have a cached crop
with partial_lattice agreement 0.85 or more (Telegraph 171, Independent 139, FT 98, other 23). That score does not part the puzzle from its
neighbours: the same crops scored against the grids of puzzles 1-2 either side (different grid, same size) pass at 0.85 or more for 83 of 109.
So the rereads are a test of the letters and the heading number, not of the lattice. The first live rereads are the test.
Due: only the 60 puzzles of tools/data/lettered_lattice_ids.json's "due" (a sample first): of its 431 (refused for their blocks, cached crop at
SOLUTION_BLOCKS or more by partial_lattice) 174 pass heading_prints_number (FT 56, Telegraph 109, Times 5, Sunday Times 3, Sunday Telegraph 1;
the Independent's headings are captions, "Yesterday's solution", with no number: 0 of 139); the sample is the 25 with filed answers to check
against, then FT and Telegraph newest first. Read before the cutoff, filed without every answer, no specific fix due."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "solution grid refused for its blocks, its lattice found by the puzzle's blocks, read again with its fitting letters standing"
REREAD = "2026-12-15T10:08:00+00:00"  # placeholder land_batch.sh stamps with the push time

_IDS = []


def ids():
    """{puzzle id} of the first live sample (the data file's "due": 60 of the 431, those passing heading_prints_number), once per process."""
    if not _IDS:
        _IDS.append(set(json.loads((Path(__file__).resolve().parent.parent / "data" / "lettered_lattice_ids.json").read_text())["due"]))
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
