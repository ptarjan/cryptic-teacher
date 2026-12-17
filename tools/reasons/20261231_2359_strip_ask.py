"""STRIP_ASK (fa.placed_strip, read-time, any paper): a blank light no reader holds tiled lines for ("page not asked: no band for this
light", lostWhy's close-up note) whose clue before and clue after are both placed is asked of the VLM from the strip between them
(LOST_LINE's band measure without the lines a reader holds for it, a column break's head band with the tail's words, or the room over
the next column), taken only when one Tesseract variant of the same strip has the reply's words letter for letter (BAND_ASK's exact
rule, garbled_accept unchanged). No scan, solution or key reads it.
12-17 count, last ledger row of every edition (filed.jsonl, filed-gale.jsonl): 149 pages carry the note, 107 with every blank light of
that kind; 44 of those have both neighbours of every blank light placed in the held unfiled puzzle (35 more are a direction's first or
last light, 23 have a blank neighbour, 5 no file). The 44 are listed in tools/data/strip_ask.json (all papers; Times 18, Independent
11, Telegraph 7, Sunday Times 4, FT 3, other 1).
Due: a listed edition read before REREAD."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "blank light with both neighbours placed asked from the strip between them (no reader held lines for it)"
REREAD = "2026-12-17T16:13:00+00:00"  # placeholder: the lander stamps the push minute (UTC)
LISTED = Path(__file__).resolve().parent.parent / "data" / "strip_ask.json"


def listed():
    return frozenset(json.loads(LISTED.read_text(encoding="utf-8"))["editions"])


def due(row):
    import file_archive_org_puzzles as fa
    return (row.get("edition") in listed() and "inputs" in row
            and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, due=due)
