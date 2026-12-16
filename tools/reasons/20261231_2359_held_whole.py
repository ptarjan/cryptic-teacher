"""HELD_WHOLE (ocr_clues.suspect honours asPrinted for a repeated word; crop_window.clipped_edge finds no clip where the clear gutter starts at the
window's own edge; read-time, no scan, solution or key reads either).
Fault (12-16, the 301 unfiled pages whose every clue has text; 242 of them not in puzzles/): a clue a reading's vote kept a repeated word in
("Island where Persian king invested Persian capital", "Where Sam met Sam in the Borough": the setter's pun, printed so by every reading, recorded in the
clue's asPrinted) still refused the whole page in complete(), because suspect() let asPrinted stand for every flag but the stray-token ones. 17 pages
held by it alone (all 17 clues read, none damaged). And a widened window whose edge lies in the gutter was flagged "clipped" again (the clear run began at
x1: justified lines end at the column's margin), so seven FT 1967-70 pages whose clues are whole filed nothing (verdict["clipped"]).
Rule: a repeated word asPrinted keeps is no flag; a gutter clear from the window's own right edge is no clip. The lone letters stay flagged (two readers
share a worn letter: of 84 vouched lone-letter clues read, about 35 were damaged).
Due: a row whose verdict names a puzzle of tools/data/held_whole_ids.json (stored data only: 24 unfiled pages), read before REREAD. No older specific
reason holds it. The pages read from cached words."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Page left unfiled over a repeated word every reading prints alike or a clip flag where the widened window ends in the gutter, filed on the read since"
REREAD = "2026-12-16T21:30:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
IDS = Path(__file__).resolve().parent.parent / "data" / "held_whole_ids.json"


def ids():
    if not hasattr(ids, "set"):
        ids.set = frozenset(json.loads(IDS.read_text()))
    return ids.set


def due(row):
    import file_archive_org_puzzles as fa
    if "inputs" not in (row or {}) or not any(v.get("id") in ids() for v in row.get("verdicts", ())):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
