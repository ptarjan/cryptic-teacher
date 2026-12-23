"""LIGATURE_READ, WINDOW_STUB, HEAD_DAMAGED, HELD_PIECES, _COUNT_BRACE (all in the relay, fa._cut_judged; read-time, no scan, solution or
key reads them). Fault (12-23): 1950s Telegraph pages held UNFILED over one or two cut or suspect clues whose lines the cached windows
hold: a ligature read as one letter by both readers ("nnally", "omcer"), a held stub of a window-cut word counted as printed ("so ma"),
a held clue damaged inside its first letters matching no line, a fused or broken held word counted as lost, a count closed by a brace.
Cached-words replay over 744 held 1950s Telegraph pages: 68 whole before, 100 after; 33 newly whole and telegraph-9442 held again (it
filed "for Are fighting?" for "fire"). 45 filed pages: judged the same; every clue relaid from lines: 930 as filed before, 952 after.
Due: the page's edition is in tools/data/relay_pieces_pages.json (31 of the 33: telegraph-9404's "A right" and telegraph-9737's stray
"to'" are both readers' misreadings) and the row was read before REREAD."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Page held unfiled over cut or doubted clues its cached lines print, laid since (ligatures, window stubs, damaged heads)"
REREAD = "2026-12-31T23:59:00+00:00"
PAGES = frozenset(json.loads((Path(__file__).resolve().parent.parent / "data" / "relay_pieces_pages.json").read_text()))


def due(row):
    import file_archive_org_puzzles as fa
    edition = str((row or {}).get("edition") or "")
    return edition in PAGES and "inputs" in row and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
