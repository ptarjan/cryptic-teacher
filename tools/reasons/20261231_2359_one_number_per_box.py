"""ONE_NUMBER_PER_BOX (fa.one_number_per_box, in linked_solutions): one solution heading box read as two numbers is one
heading and one puzzle's. The FT's 2006-03-16 page read 12098 and 12096 at one box and ft_vetted passed both, so
ftcryptic-12096 took 12,098's answers. The number kept is the one the edition's date sequence has (hosted), else neither.
375 editions' last ledger rows have such a box (of every paper); 457 filed puzzles took answers off those editions
(tools/data/box_conflict_ids.json: a verdict's solutionFrom date is one of them, its number one of the box's). Due: a row
with a verdict so listed, read before the fix: its answers are read again off the heading the date sequence names, and the
answers another held puzzle owns at the same lights are blanked when it is read (foreign_cleared).
Outside scan(), read_solution and solved(): no scan key or kept reading moves."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "answers read off a solution heading box that two numbers were read at (one is wrong), read again off the heading its date sequence names"
REREAD = "2026-12-06T22:15:00+00:00"  # the code landed 21:49Z (61e034b09d0): 25 min on, for the reload
IDS = Path(__file__).resolve().parent.parent / "data" / "box_conflict_ids.json"


def ids():
    if not hasattr(ids, "set"):
        ids.set = frozenset(json.loads(IDS.read_text()))
    return ids.set


def due(row):
    import file_archive_org_puzzles as fa
    if "inputs" not in (row or {}) or not any(v.get("id") in ids() and v.get("solutionFrom") for v in row.get("verdicts", ())):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def waits(pid, row):
    """Listed, and its edition not read since REREAD (a slim ledger row: readAt only)."""
    import scan_queue
    return pid in ids() and scan_queue.read_before(row, scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, corrects=True, solution_fix=True, kept=True, due=due,
                waits=waits)
