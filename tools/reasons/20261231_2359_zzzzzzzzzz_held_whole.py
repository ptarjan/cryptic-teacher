"""HELD_WHOLE (no code change; read-time rules already on master): 44 unfiled Gale/archive pages (one edition each, tools/data/held_whole_pages.json) whose stored
copy is whole on today's code (fa.whole_now: every clue with text, none suspect or faulted, none a page reader's cached lines show cut), though the page was last
read before the rules that now pass it. 12 are whole judged with their last reading, 41 judged on the copy alone (9 both). The last verdict of 12 of them still names
cutClues; on the one looked at against the print (nation-805 5-down "Supposing nothing losing vigor makes it?") the clue is the whole printed clue, so the old test
had called a whole clue cut. 6 copies were compared clue by clue with the page crops (cryptic-20972, ftcryptic-5465, independent-1727, nation-805, sundaytel-400,
sundaytimes-2102): the checked clue is the print's. Measured 12-20 (heldcut_NOTES.md); the pages are 22 Telegraph, 7 Independent, 4 Sunday Times, 3 FT, 2 Nation,
2 Sunday Telegraph, 2 Times, 1 Cryptic, 1 TLS.
Due: the page's edition is in the list and the row was read before REREAD; no clue text is changed by this reason, the read files what is whole."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Page held for a clue its cached readers once showed cut, whole on today's rules, read again to file it"
REREAD = "2026-12-20T23:59:00+00:00"  # PLACEHOLDER: the coordinator sets the cutoff at landing (UTC)
PAGES = frozenset(json.loads((Path(__file__).resolve().parent.parent / "data" / "held_whole_pages.json").read_text()))


def due(row):
    import file_archive_org_puzzles as fa
    edition = str((row or {}).get("edition") or "")
    return edition in PAGES and "inputs" in row and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
