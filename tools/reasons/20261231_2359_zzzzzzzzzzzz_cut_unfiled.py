"""CUT_UNFILED (fa.cut_held_path / cut_closeups / decide(); read-time, no scan, solution or key reads it).
Fault (12-21, cutheld_NOTES.md): a page held UNFILED over clues cut short (the reading's last words lost) was never asked a close-up: CUT_CLOSEUP mended only a
clue of a FILED corpus file. Of 172 held pages whose only fault is a cut clue and which no reread reason covered (91 over a single cut clue), one page reader
(ch or en5) holds the whole line of the cut clue in many (mend_garbled_clues.cut_clues, 179 of 319 cut clues).
Rule (no paper or year named): with no corpus file, CUT_CLOSEUP takes the page's unfiled copy (CROPS/unfiled/<id>.json) as the held file: a clue of it that one
reader's whole clue differs from by lost words (the extra words real, the annotation fitting) gets one close-up of its band, and the copy is mended only where the
close-up equals that reader letter for letter (the two-reader rule, as for a filed clue); decide() mends the copy before the reading is joined with it (join_copy).
A clue RELAY lays whole from both readers' lines at the read is not asked.
Cached-words replay (the close-up taken as equal to the reader's clue; not replayable): of 120 pages whose every cut clue is relay-laid or close-up covered, 59
file whole (0 before) with 67 asks in all (1 ask 37 pages, 2 asks 10, 3 asks 2, 4 asks 1, no ask 9).
Due: the page's edition is in tools/data/cut_unfiled_pages.json (the 59 pages) and the row was read before REREAD."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Page held unfiled over clues cut short, a close-up of each cut band asked as the second reading since"
REREAD = "2026-12-21T06:30:00+00:00"
PAGES = frozenset(json.loads((Path(__file__).resolve().parent.parent / "data" / "cut_unfiled_pages.json").read_text()))


def due(row):
    import file_archive_org_puzzles as fa
    edition = str((row or {}).get("edition") or "")
    return edition in PAGES and "inputs" in row and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
