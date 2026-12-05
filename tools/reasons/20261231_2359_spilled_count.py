"""SPILLED_COUNT (fa.neighbour_words_dropped, already in the merge; no scan key moves).
Fault: the left-count mend (b1f94e99892) took a letter count out of the middle of these filed clues and showed the neighbouring
clue's words run on behind it. The merge takes a reread's clean clue over such text.
Due: a row with a verdict of one of IDS, read before REREAD: one reread each."""
from fix_reasons import Reason

TEXT = "a filed clue with the next clue's words run on behind its letter count, read again"
REREAD = "2026-12-05T22:40:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
IDS = frozenset(("times-1396", "times-24751", "times-24847", "times-12433", "ftcryptic-4062", "ftcryptic-3626",
                 "sundaytimes-3032"))


def due(row):
    import file_archive_org_puzzles as fa
    if "inputs" not in (row or {}) or not any(v.get("id") in IDS for v in row.get("verdicts", ())):
        return False
    return fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
