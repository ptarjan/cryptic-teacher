"""MARKER_HELD / NOTICE_ROW (merge_rows, interleaved_lights; no scan key moves).
Fault (times-909 19d "The south -pastis gests a breezy girl, unable. The nine hundred and tenth \\u0000across the columns"): columns() lays
NOTICE ("\\x00across the columns") for a line printed across both columns, and merge_rows joined it with the page text beside it in one row,
a line columns() no longer knew as the notice, so the marker went into the clue. 122 puzzles on master hold the marker (a NUL or the note)
in a clue; for 111 of them the saved reading holds it too (or there is none), so the refile (tools/refile_saved_readings.py) cannot mend them.
Rule (any paper, no year gate): merge_rows lays a row with a notice piece as the notice alone; a held clue carrying the marker is damaged
(interleaved_lights, so faults(), improves() and mend_held() take the reread's clue for it and no reread without the marker loses to it).
Due: a row read before the cutoff, one of whose verdicts is a puzzle in tools/data/marker_puzzles.json; no specific fix due."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "page whose held clue carries the notice marker (a NUL, 'across the columns'), read again with the notice row cut whole"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder land_batch.sh stamps with the push time
PUZZLES = Path(__file__).resolve().parent.parent / "data" / "marker_puzzles.json"


def puzzles():
    if not hasattr(puzzles, "set"):
        puzzles.set = frozenset(json.loads(PUZZLES.read_text(encoding="utf-8")))
    return puzzles.set


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not str(row.get("edition") or "") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(v.get("id") in puzzles() for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
