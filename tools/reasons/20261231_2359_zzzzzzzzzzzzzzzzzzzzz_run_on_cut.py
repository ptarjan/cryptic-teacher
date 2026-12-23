"""RUN_ON_CUT (fa.run_on_heads, fa.run_on_cut; read-time only, no scan or solution key moves).
Fault: a clue number misread ("8." set as "S.") or lost, so one reading laid two clues on the first light and the page was held.
Rule: a clue that ends on the whole of the next light's own clue keeps only its own words.
Due: a row, read before REREAD, with a verdict for one of IDS: the held puzzles a cached-words replay completes (12-22)."""
from fix_reasons import Reason

TEXT = "Clue that runs on into the next light's own clue, cut back to its own words"
REREAD = "2026-12-31T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
IDS = frozenset(("sundaytimes-458", "sundaytimes-496"))


def due(row):
    import file_archive_org_puzzles as fa
    if not row or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any(v.get("id") in IDS for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
