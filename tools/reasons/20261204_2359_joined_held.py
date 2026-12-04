"""JOINED_HELD (fa.joined_replaced via glue_mended; the verdict's "joinedRows"; read-time, no scan key moves).
Fault (the 18 withdrawn Gale Times puzzles 350 542 575 632 796 816 838 976 1185 1569 1752 1756 2111 2160 2185 2396 2736 2848, whose
editions are exactly tools/data/joined_rows_editions.json): the re-reads since JOINED_ROWS read the four print columns clean
(times-2185 9a raw "What one does to make Aunty jaunty"), but the held file kept the text of the earlier read that joined the
columns' rows ("What one does in this establish to make Aunty ment"; 1185 2d "A man about town  across the columns"): word-for-word
glue matching missed its shapes. Rule: a read that cuts the four columns because the two-column window joined rows (JOINED_ROWS)
records joinedRows on its verdict; merged into a held file, every held clue takes the reread's text when that passes the write
gate's checks (reread_clean: count fits its light, not bled, no unknown word, not interleaved, brackets and quotes paired, no
dangling dash or comma); a clue with an annotation or a source_clue_wrong / setter_error row, and one whose reread fails, keeps its
held text. Also: the interleaved check runs again after the VLM's pick, and the VLM's "across the columns" note is cut from its
answer.
Due: a row of those 18 editions read before the cutoff."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale Times page whose held clues came from a read that joined its print columns, the four-column reread's clues taken over them since"
REREAD = "2026-12-04T15:10:00+00:00"  # about 25 min past the push, so reads by the old code stay due
EDITIONS = Path(__file__).resolve().parent.parent / "data" / "joined_rows_editions.json"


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
