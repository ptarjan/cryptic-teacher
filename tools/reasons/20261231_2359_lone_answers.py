"""LONE_ANSWERS (fa.lone_answers in checked_answers/full_read_answers, fa.lone_cleared in decide; read-time only, the scan,
solution and solved() keys compared unchanged).
Cause: a solution picture whose blocks read under trove_solution_ocr.SURE_BLOCKS (no heavy print's every block found) keeps
the lights bounded_light passes (the cells either side read as blocks). Another puzzle's page passes that by chance for a light
or two: sundaytel-29 (1961) took 9-down STOCKING off the 1977-02-13 page (blocks 0.858, 8 of the puzzle's 65 blocks read as
lights, 1 light of 32 accepted). Nothing corroborated it.
Rule: on such a reading an answer stands only when another answer crosses it on the same letter; the rest go (solution.lone),
and a held answer that is that very word, read off the same page, is cleared (lone_cleared).
Due: a row read before the cutoff whose verdict read a sub-sure, not heavy, unrefused solution page and accepted exactly one
answer (certainly uncrossed); readings of several answers that cross nothing are not found from the ledger row."""
from fix_reasons import Reason

TEXT = "answer read off a solution picture whose blocks are not sure and that no other answer corroborates, read again"
REREAD = "2026-12-05T15:25:00+00:00"  # the placeholder land_batch.sh stamps with the push time


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) \
            or fa.specific_fix_reason(row):
        return False
    for v in row.get("verdicts") or ():
        s = v.get("solution")
        if v.get("solutionFrom") and isinstance(s, dict) and not s.get("refused") and not s.get("heavy") \
                and 0 < s.get("blocks", 1) < fa.trove_solution_ocr.SURE_BLOCKS and s.get("accepted") == 1:
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, corrects=True, solution_fix=True, kept=True, due=due)
