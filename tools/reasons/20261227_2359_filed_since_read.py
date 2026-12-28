"""FILED_SINCE_READ (answer_waits.owed): a read that saw a puzzle's solution heading and filed nothing (refused "no reading
parses") was never made again once the puzzle was filed with its clues by another route (file_typed_pages.py): the links
stand as the row has them, so no reason names it, and answers_only never gets the held file. ~140 Telegraphs (12-27). Read
again once, answers only; the row's "answersAsked" then holds the number. Outside scan() and read_solution: no key moves."""
from answer_waits import FILED_SINCE_READ
from fix_reasons import Reason

# due() asks no date (the row's "answersAsked" makes it once): this is the cutoff a tool adding the reread to a saved
# plan gives its unit (tools_local/due_into_plan.py).
REREAD = "2026-12-27T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)

def due(row):
    import answer_waits
    import file_archive_org_puzzles as fa
    if "inputs" not in (row or {}) or not row.get("solutionsSeen"):
        return False
    series = fa.filing_series(fa.paper_of(fa.CACHE / row["edition"]))
    def state(n):
        if series not in fa._HELD_LISTED:  # a unit's own process: filed_state knows only the listed files
            fa.held_files(series)
        return fa.filed_state(series, n)
    return answer_waits.owed(row, state)


REASON = Reason(FILED_SINCE_READ, rank=2, unfiled_first=True, solution_fix=True, solution=True, kept=True, due=due)
