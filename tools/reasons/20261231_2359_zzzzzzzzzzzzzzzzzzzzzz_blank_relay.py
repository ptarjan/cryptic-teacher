"""BLANK_RELAY (fa.blank_relaid, in _cut_judged; read-time, no scan, solution or key reads it).
Fault (12-23): 1950s Telegraph pages held UNFILED over one to three clues left blank: the line stood in the page's cached windows, but the window the vote took
had lost it, or its list was refused whole. RELAY laid only CUT clues, which have held words to find their line by.
Rule (no paper or year named): a blank light takes the clue both readers' cached lines print under its number between the clues before and after it in its
direction, its count filling the light, every word known, every known word boxed on its rows held, no other light holding the words.
Cached-words replay over the 401 held 1950s Telegraph pages with a blank light: 12 file whole (0 before), 335 lights laid on 148 pages, none worse. Hidden-clue
check on 50 filed pages: 662 of 1626 laid, 626 as filed; of the 36 others most are the filed clue's own fault, about 10 (1.5%) the relay's (a word both
readers boxed nowhere).
Due: the page's edition is in tools/data/blank_relay_pages.json (the 12 whole on replay but telegraph-9442, whose 8-down both readers misread: "for Are fighting?") and the row was read before REREAD."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Page held unfiled over blank clues whose lines its cached windows hold, laid from both readers' lines since"
REREAD = "2026-12-31T23:59:00+00:00"
PAGES = frozenset(json.loads((Path(__file__).resolve().parent.parent / "data" / "blank_relay_pages.json").read_text()))


def due(row):
    import file_archive_org_puzzles as fa
    edition = str((row or {}).get("edition") or "")
    return edition in PAGES and "inputs" in row and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
