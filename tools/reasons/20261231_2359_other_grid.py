"""OTHER_GRID in the full read (fa._read_window_routed, other_grid_cleared): a full read took the answers off a solution
picture whose blocks read whole as another puzzle's grid (printed_grid) without asking it, as answers-only does: times-1649
filed INSTANT, PASTIME, ICHDIEN (another grid's) under "I rob Ian in Africa", times-1162 GASPARD, SAMIS, GREENED off a page
33 years on. Now the full read refuses such a picture (or takes the page's other heading, swapped_heading), and a refusal
clears the unvouched answers its ledger verdict read off the same page (other_grid_cleared). uncrossed also reads a lone
answer no corpus word as another word by two or more of its lone letters together (joint_rival: SINHA for SUNUP).
General: every paper whose cells are classified, no year or edition gate. Outside scan(), read_solution and solved(): no
scan or solution key moves (code_reach keys compared).
Due: a row read before the fix whose verdict is a full read (no answersOnly) with answers off a solution page whose grid
read below trove_solution_ocr.SURE_BLOCKS, no wrongGrid, no specific fix due."""
from fix_reasons import Reason

TEXT = "answers read off a solution picture that may be another puzzle's grid, which a full read never asked (printed_grid), read again"
REREAD = "2026-12-04T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC); hand-set ~25 min past it


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
            or fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        s = v.get("solution")
        if v.get("solutionFrom") and not v.get("answersOnly") and not v.get("wrongGrid") and v.get("answers") \
                and isinstance(s, dict) and not s.get("refused") and 0 < s.get("blocks", 1) < fa.trove_solution_ocr.SURE_BLOCKS:
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, solution_fix=True, kept=True, due=due)
