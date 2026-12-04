"""MIXED_CLUES (fa.run_on_replaced takes a held clue the write gate's check flags; fa.glue_dropped sees a cut word's halves;
the final INTERLEAVED_CLUES check in _read_window_routed after the VLM's pick; read-time, no scan key moves).
Fault (the 18 withdrawn early Gale Times puzzles of tools/data/joined_rows_editions.json): the re-reads since JOINED_ROWS read the
four print columns clean (times-2185 9a raw "What one does to make Aunty jaunty"), but the held file kept its old text ("What one
does in this establish to make Aunty ment"; times-1185 2d "A man about town  across the columns"), because glue_mended asked three
clues of the file to pass glue_dropped (1185 had two), glue_dropped asked every run it cut to lie word for word in another clue (a
cut word "establish"/"ment" does not), and a held clue with a stray mark was replaced by nothing. The VLM's pick, laid after the
first INTERLEAVED_CLUES check, could bring a mixed clue back (838 23d), now checked again after tail().
Due: the editions of tools/data/joined_rows_editions.json, read before the cutoff (a row an older specific reason keeps is theirs)."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale Times page whose held clues hold a neighbouring column's words, the clean clue of the reread taken over them since"
REREAD = "2026-12-04T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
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
