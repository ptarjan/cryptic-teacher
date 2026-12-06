"""WRONG_ANSWERS_UNSURE (fa.few_unsure, fa.dated_titles, fa.held_outvoted / clear_outvoted): three ways a filed puzzle took
answers its solution grid does not support.
1. A solution heading misread together with its title passed the telegraph/FT heading window (the window was the titles'
   own numbers): 1999-03-23 printed "No. 22,760" under its own 22,761, the scan read 22,780 and 22,781, so telegraph-22780
   took 22,760's grid; ftcryptic-13263 the same off 2010-01-15's 13,283. The window is now anchored on the number the filed
   neighbours either side of the edition's date imply (dated_titles).
2. A grid read at blocks 0.85-0.97 (not surely the puzzle's) filed whatever few lights it took, near_read's NEAR_SHARE holding
   only under SOLUTION_BLOCKS: 6 of 28 lights at 0.867, 2 of 30 at 0.862, 1 of 32 at 0.858, 10 of 30 at 0.929, 8 of 32 at
   0.858 (times-19179 23-across MELEE for RAJAH). solved() now refuses such a read (few_unsure), as it refuses blocks under 0.85.
3. Those few wrong held answers then stood: a right grid read after them (26 of 28, 29 of 30, 32 of 32) was refused as
   "other words than 6 held answers" (wrong_grid) or skipped as "already held" (the held-whole merge fills blanks only).
   A whole grid the held few cannot outvote (held_outvoted) is no longer refused, and its words replace them.
Due: a row with a verdict of a puzzle in tools/data/wrong_answers_unsure.json (stored data only: 645 filed puzzles whose last
answer-writing read was an unsure few-light grid, or whose latest whole cached read disagrees with the stored answers on a
whole word; ftcryptic-13263 and 13311 left out, their files corrected apart), read before the fix. A hand-read light
(solutions.hand) is never changed. Outside read_solution and scan(): no solution or scan key moves."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "answers filed from an unsure few-light or misnumbered solution grid, read again off the grid that fits"
REREAD = "2026-12-05T20:21:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
IDS = Path(__file__).resolve().parent.parent / "data" / "wrong_answers_unsure.json"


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
