"""RING_TOP_RISE (fa.ring_top_rise, ringed_columns(rise=True), the window "ringedtop"; read-time only, scan keys and solution_key unchanged): the
ringed window's top is the scan's title top less 10 px, which can run through the first line of the clue columns that start level with the
heading row (Gale Telegraph 1946-05-09 No 6400: "13 It may be built | on many of itself (4)" and "24 Cut off its head ..." read as "(4)" under 12
across, two lights "no reading laid a clue on it"; of 112 such lights on 1-3-blank 1940s pages 71 stand where a column breaks). Rule, measured
from the page, no year, paper or count named: the window's top rises to the row under the first white gap over it (within RING_LIFT_ROWS lines)
that is taller than any white run inside the block's first lines, when print stands between that gap and the top; the raised window is read after
the ringed one and kept only if it scores better (a block whose top stands has no second window).
Replay on CPU readers (ch, en5), 15 near-miss pages and 10 whole ones (tel40_NOTES.md): 4 of 11 pages whose top moves keep the raised window and recover every blank light; the 102 pages whose top moves are in tools/data/ring_top_pages.json (1-3 blanks first).
Due: a Telegraph page in that list, read before the fix, whose latest verdict is ringed with 1-9 blank lights and not complete. Never a whole page."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Ringed Gale Telegraph page whose window top ran through the first lines of its clue columns, read from the white gap over them since"
REREAD = "2026-12-21T00:30:00+00:00"  # fixed: after the push, about 90 minutes from 22:57 UTC on 12-20
PAGES = frozenset(json.loads((Path(__file__).resolve().parent.parent / "data" / "ring_top_pages.json").read_text()))


def due(row):
    import file_archive_org_puzzles as fa
    if str((row or {}).get("edition") or "") not in PAGES or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    verdicts = [v for v in row.get("verdicts") or () if v.get("number") is not None and not v.get("refused")]
    return len(verdicts) == 1 and verdicts[0].get("window") == "ringed" and not verdicts[0].get("complete") \
        and isinstance(verdicts[0].get("blank"), dict) and 1 <= len(verdicts[0]["blank"]) <= 9


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
