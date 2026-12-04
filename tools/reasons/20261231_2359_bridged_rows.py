"""BRIDGED_ROWS (fa.bridged_split in merge_rows) and SPLIT_PAST_COUNT (clue_repair.split_lost); read-time, no scan key moves.
Fault (FT 1985-11-12 No 5,871 10a "Pancake. (8) perhaps, put into shape", 1985-06-26 No 5,753 25a "One who deals from the remedy (7)
pack?"): merge_rows widens a row's band with every piece, so a tall box (or one whose middle sits on the band's edge) drew the
line above into the row, and the count ending the clue above stood inside this one. Telegraph 1974-05-21 No 15,058 3d took 2d's
"VII (6)" because split_lost cut a lost clue number before the count just after it.
Rule (any page, no year gate): a row holding two pieces that share a column (more than half the narrower one's width) is split
into the printed rows, each piece joining the piece nearest to its left; split_lost goes past a count lying just after the cut.
Due: the editions of tools/data/bridged_rows_editions.json (the pages of 14 listed FT puzzles whose cached words now give different
rows, plus Telegraph 15,058), read before the fix."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "page whose clue rows bridged two printed rows (a count of the clue above inside the clue), read with the rows split since"
REREAD = "2026-12-04T19:30:00+00:00"  # read before the held file could take the reread's clean clues
EDITIONS = Path(__file__).resolve().parent.parent / "data" / "bridged_rows_editions.json"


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
