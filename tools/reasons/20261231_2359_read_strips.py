"""READ_STRIPS (trove_solution_ocr.read_framed's "readStrips"; file_archive_org_puzzles.read_agreed, agreed_lights): a solution grid
read but for 1-2 lights whose strip the VLM never read, the grid having no classifier probabilities.
Cause: the VLM's strip reader (vlm_lights) judges a word by the classifier's probabilities (VLM_FLOOR), which a print the classifier is not
trusted on (FT, Telegraph, Independent: trusted() fails) never has, so the last 1-2 lights of 916 published puzzles with every clue
stayed blank though the recogniser had read them whole (BRINGINGTOLIGHT, THEBLACKDWARF, BRABANTIO, TSVANGIRAI, ENOUNCES: no list holds them).
Rule (general, every paper, no year or paper gate, no new threshold): the strip of each such light is asked of the VLM with no clue, no
known letter and no candidate; its letters stand where they are exactly one of the recogniser's own whole reads of the light and agree
with every accepted and held crossing (read_agreed): two readers of the picture, no list. Measured 12-11, 40 asks: 20 blank lights (13
taken, none wrong, 7 no agreement) and 20 known lights hidden (19 taken, none wrong, 1 no agreement).
Keys: read_solution's code moved (solution_key and solved's pinned to the keys they stood at, _SOLUTION_PINS, _SOLVED_PINS): no row is due
by key. Due (every paper and year, no sample): a row read before the stamp with a linked grid whose blocks are the puzzle's (SURE_BLOCKS), 1
to STRIP_MAX lights short and no strip kept (strip_short), for a puzzle filed with answers still blank (filed_state), no specific fix
due, whose kept reading has no "stripped" mark (strip_scope). solved() reads such a kept reading again once (strip_stale)."""
from fix_reasons import Reason

TEXT = "solution grid read 1-2 lights short with no classifier probabilities, the last lights read where the VLM reading of their strip is a whole read of the recogniser agreeing with the crossings"
REREAD = "2026-12-10T15:26:00+00:00"  # the placeholder land_batch.sh stamps with the push time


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
            if not v.get("solutionFrom") or not v.get("id") or v.get("refused") or not isinstance(s, dict) \
                    or not fa.strip_short(s):
                continue
            name = str(v["solutionFrom"]).split(" leaf ")[0]
            filed = fa.filed_state(fa.filing_series(paper), v.get("number"))
            if filed is not None and not filed[0] and not fa.specific_fix_reason(row) \
                    and fa.strip_scope(name, v.get("number")):
                return True
    return False


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, solution_fix=True, kept=True, due=due)
