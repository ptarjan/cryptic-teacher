"""UNDER_MIDDLE (fa.under_edges; read-time, any paper that lays its DOWN list in columns under the grid beside the solution box).
Fault (sundaytimes-1640, 1956-07-08: 7 down "Miss Lee in a kingdom by the sea" in no reading's list): under_edges kept a numbered box for the
second column's tops only when its TOP stood under the grid's foot (w[1] > gy1). The column's first clue box stood 6 px over the foot (y 5041,
foot 5047: a box taller than its line, the notice's line beside it merged in), so `tops` began at the next clue (8 down, y 5083), under_overhang's
row y fell there, and columns() took the first column's row over y as its own, to the grid: the clue's row went to no column, in all four
readers' text ("no line", lostWhy) though each cached box held it clean.
Rule: a numbered box stands under the grid when its MIDDLE does (no threshold, no paper or year). 22 held Sunday Times pages of the 148 whose
cached probe/under windows give the edges move `above` (25-95 px up); 13 of them had a "no reading laid" DOWN light whose number line the
cached ch/en5/times boxes held in at least two readers over the old row y: those editions are in tools/data/under_middle_editions.json.
Due: a row whose edition is in that list and that was read before REREAD, no specific fix due."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale Sunday Times page whose DOWN column's first clue stood a few px over the grid's foot and went unread, the column's tops measured by their middle since"
REREAD = "2026-12-15T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
EDITIONS = Path(__file__).resolve().parent.parent / "data" / "under_middle_editions.json"


def editions():
    if not hasattr(editions, "set"):
        editions.set = frozenset(json.loads(EDITIONS.read_text(encoding="utf-8")))
    return editions.set


def due(row):
    import file_archive_org_puzzles as fa
    if not (row or {}).get("edition") or "inputs" not in row or row["edition"] not in editions():
        return False
    if fa.deferring_reason(row):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
