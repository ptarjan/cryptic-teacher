"""RAW_FIRST (fa.read_stretched_or_raw, called by read_solution and reframed; faint_stretch): a printed solution grid is read as printed
first, and as faint_stretch makes it only where the first reading leaves a light unaccepted; the better reading stands.
Cause (ftcryptic-12856, 2008-08-27 leaf 0): faint_stretch (11-15, for 2010's light-grey letters) sends every pixel under one global level to
black. A print whose letters sit in tiles of unequal brightness (Gale FT 2000s: each letter in an outlined tile, tile grounds 80-150 of
255, letters 0-60, blocks 0-30) loses the dimmer tiles whole: that page read blocks 0.996 and 23 lights as printed (11-10), 0.898 and 9
refused "its blocks are not the puzzle's" stretched (12-06). The stretch was applied to every Gale FT crop and to no other paper's.
Rule (general, every paper, no gate): the crop as printed is read first (the crop file as before, so every cache of it stands); where
it leaves a light unaccepted the stretched picture is read too, and the reading with the higher block agreement with the puzzle's blocks
(counted up to SURE_BLOCKS, past which the grid is the puzzle's and more agreement says nothing), then more accepted lights, then
more agreement, stands: the two pictures' letters are never mixed, and the two-reader rule is read_framed's own. The blocks are
counted before the recogniser runs (crop_blocks, ~3 s): a picture whose blocks lie under the other's is left unread, and a first
reading that is whole reads no second picture. Each picture is its own file and every crop cache keys it by its bytes.
Keys: read_solution's code moved (solution_key raw 66c1c669c58ac5a2 -> 282105088f7942e0, solved's 116f8ece7ff28861 -> 24ed82616fcdc1bd),
both pinned to the keys they stood at (432a5818529a9b11, a3a5f0012035b095): no row is due by key; scan keys unchanged.
Due (answers only, solution_fix): a row read before the stamp with a linked solution grid refused for its blocks, or read with its blocks
matching (SOLUTION_BLOCKS) and a light unaccepted, for a puzzle filed with answers still blank (filed_state; whole puzzles skipped), no
specific fix due; and either a Gale FT row read since the stretch landed (fa.REREAD_FT_FAINT: the crop as printed is new for it) or one of
the RAW_SAMPLE sample (~110 pages of the other papers, which read the crop as printed before and gain only the stretched attempt).
solved() reads such a kept reading again once (raw_stale); the rest of its kept readings stand."""
from fix_reasons import Reason

TEXT = "solution grid read as printed first and as faint_stretch makes it where lights stay unaccepted, the better reading kept"
REREAD = "2026-12-06T11:50:00+00:00"  # the placeholder land_batch.sh stamps with the push time


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    if not row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    paper = fa.paper_of(row.get("edition", ""))
    full = edition_commit.full_row(row) or row
    for r in (row, full):
        # The verdicts of a read since the stretch landed were read under it alone (a full read's are its own read's).
        stretched = not fa.scan_queue.read_before(r, fa.scan_queue.when(fa.REREAD_FT_FAINT))
        for v in r.get("verdicts") or ():
            s = v.get("solution")
            if not v.get("solutionFrom") or not v.get("id") or v.get("refused") or not isinstance(s, dict) or not fa.raw_short(s):
                continue
            name = str(v["solutionFrom"]).split(" leaf ")[0]
            if not fa.raw_scope(paper.key, name, v.get("number"), stretched):
                continue
            filed = fa.filed_state(fa.filing_series(paper), v.get("number"))
            if filed is not None and not filed[0] and not fa.specific_fix_reason(row):
                return True
    return False


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, solution_fix=True, kept=True, due=due)
