"""JOINED_ROWS without a share of numbered lines (fa.joined_window; read-time, no scan key moves).
Fault (times-2848 19d "Aim at eminence in taken in by them the Church", 2d "It was certainly a gets change for five very dark horse
shillings (8)"; times-1725 23a): the page's RapidOCR boxes run two print columns together ("]16 The nippers are 19 Aim at eminence in",
one box over two columns) and the column's second line ("taken in by them", under 16) went to the clue it ran beside. The detector
that reads such a page in four columns asked, besides four joined lines in every reader, that they be 0.2 of the lines opening on a
number. A joined row shows a second number only where both columns start a clue on one row, so the share was 0.16-0.23 on these
pages (ch and en5 words with a second number: 2848 10 of 44 and 10 of 52 opens, 1725 27 of 171 and 35 of 186) and the 12-04
19:38 read of 2848 was not recorded as joined. Both readers hold 10 or more such boxes.
Rule (any Gale page, no year gate): the share is dropped; the four joined lines in every reader and the four columns' own numbered
lines stay, and the four-column read is scored against the two-column one as before.
Due: the two editions of tools/data/joined_share_editions.json (times-1725 is in no earlier list; 2848's last read was not joined),
read before REREAD, which must be set about 25 minutes past the push (read-time code: old code keeps reading for minutes)."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale Times page whose RapidOCR boxes run two clue columns together too rarely to pass a share of numbered lines, read in four columns since"
REREAD = "2026-12-05T03:00:00+00:00"  # PLACEHOLDER: about 25 minutes past the push of this commit
EDITIONS = Path(__file__).resolve().parent.parent / "data" / "joined_share_editions.json"


def editions():
    if not hasattr(editions, "set"):
        editions.set = frozenset(json.loads(EDITIONS.read_text(encoding="utf-8")))
    return editions.set


def due(row):
    import file_archive_org_puzzles as fa
    if not (row or {}).get("edition") or "inputs" not in row or row["edition"] not in editions():
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
