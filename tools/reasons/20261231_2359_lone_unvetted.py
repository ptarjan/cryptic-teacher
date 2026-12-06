"""LONE_UNVETTED (fa.lone_answers on every reading the cell classifier did not vet; fa.lone_cleared in decide).
Cause: a solution grid with sure blocks whose letters only the recogniser read filed answers nothing crossed: 10 of the 12 such
answers in five Sunday Times were wrong (sundaytimes-3406 and others).
Due: a row with a verdict of a puzzle in tools/data/lone_unvetted.json (stored data only: the filed puzzles whose last solution
read had no classifier pass and whose file holds an answer no other filed answer crosses; those corrected by hand 12-05 left
out), read before the fix. waits() has the hint planner put each off until then. A hand-read light is never changed."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "answers no other answer crosses, off a solution grid no cell classifier checked, read again"
REREAD = "2026-12-05T22:12:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
IDS = Path(__file__).resolve().parent.parent / "data" / "lone_unvetted.json"


def ids():
    if not hasattr(ids, "set"):
        ids.set = frozenset(json.loads(IDS.read_text()))
    return ids.set


def due(row):
    import file_archive_org_puzzles as fa
    if "inputs" not in (row or {}) or not any(v.get("id") in ids() for v in row.get("verdicts", ())):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


def waits(pid, row):
    """Listed, and its edition not read since REREAD (a slim ledger row: readAt only)."""
    import scan_queue
    return pid in ids() and scan_queue.read_before(row, scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, corrects=True, solution_fix=True, kept=True, due=due,
                waits=waits)
