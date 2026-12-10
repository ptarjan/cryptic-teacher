"""SUB_POOLED (columns(); no scan key moves): the sub-column cuts of one reader's window (SUB_NUMBERED) are the page's, applied to every reader.
Fault (times-940, 1933-02-10, log 12-09 with SUB_NUMBERED live): the word-level "times" reader gives the outdented first-column numbers as no
box ("Not a bearded", "Come along, the"), so its window held no number cluster and was not cut where ch and en5 were cut: rows joined
("Sent free. nation.", "China town. 1to find bred in the", "City famed for its dogs are in the war-"), and one of the three voters laid the
neighbouring column's words in the clue; the held text kept them (the reread's cleaner clue lost words the voters then lacked).
Rule (any paper, no year gate): the cuts window_cuts finds in any reader's window inside a main window (pooled_sub_cuts, set once before the page's
columns() calls) cut every reader's window that holds boxes on both sides of them.
Due: a row read before the cutoff, one of whose verdicts is a puzzle in tools/data/spliced_pieces_puzzles.json or times-940/1720/909/852;
no specific fix due."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "page whose clue window holds narrow print sub-columns that one reader's rows joined, read again with the cuts every reader's number clusters make"
REREAD = "2026-12-09T21:29:00+00:00"  # placeholder land_batch.sh stamps with the push time
PUZZLES = Path(__file__).resolve().parent.parent / "data" / "spliced_pieces_puzzles.json"
NAMED = frozenset({"times-940", "times-1720", "times-909", "times-852"})


def puzzles():
    if not hasattr(puzzles, "set"):
        puzzles.set = frozenset(json.loads(PUZZLES.read_text(encoding="utf-8"))) | NAMED
    return puzzles.set


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    row = edition_commit.full_row(row) if row else row
    if not row or "inputs" not in row or not str(row.get("edition") or "") \
            or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) or fa.specific_fix_reason(row):
        return False
    return any(v.get("id") in puzzles() for v in row.get("verdicts") or () if isinstance(v, dict))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, corrects=True, due=due)
