"""EDGE_EXTENDED (file_archive_org_puzzles.edge_extended): clues a window cut at its right edge, laid with the longer cached reading.
Cause: a clues-above window ends OVERHANG past the grid, and a clue column that runs further (times-22989: DOWN column 130 px
past the grid) loses the end of every line the window cuts. Every light still counts, so the read is not weak and never tries
another window; 13 of that puzzle's down clues stopped mid-phrase ("Obvious fool, he's a sort"). The page's cached windows of
the same column hold the clue whole; after the window is chosen, a clue whose words a cached reading holds in order and goes on
past is laid with that reading (read-time only, no scan or solution key moves).
Due: a ledger row with a verdict for a puzzle id listed in tools/data/edge_cut_clues.json (three or more clues of the puzzle
that a cached window reads longer and in agreement), read before REREAD."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "clues cut at a clue window's right edge, read again with the longer cached reading of the same clue (edge_extended)"
REREAD = "2026-11-19T23:59:00+00:00"  # the placeholder the lander stamps with the push time
LIST = Path(__file__).resolve().parent.parent / "data" / "edge_cut_clues.json"


def listed():
    return frozenset(json.loads(LIST.read_text(encoding="utf-8"))["ids"])


def due(row):
    import file_archive_org_puzzles as fa
    return (any(v.get("id") in listed() for v in (row or {}).get("verdicts") or ()) and "inputs" in row
            and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and not fa.specific_fix_reason(row))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
