"""CUT_SHORT (fa.edge_lines, so edge_extended and edge_reach; read-time, cached words only, no scan, solution or key reads it).
Fault (12-21, cutline_NOTES.md): of 87 Gale Telegraph 1940s/50s pages read since 11:00Z with a clue on every light but unfiled, 54 were held only for cutClues
(78 clues, 38 pages over a single clue): "Fruit to give inform commonly", "A mischievous child feature of an ancient city", "Not the water the beer". Both
readers print each cut clue's whole first line in a wider cached window (shown for 77 of the 78): the lost words were read, then lost. The first read lays
the clue from the narrow window, whose right edge cuts the clue column's lines (61 of the 70 lines that have a short reading end within 30 px of a window's
edge, the whole line 100-400 px longer). EDGE_EXTENDED paired a cut line with its longer reading only where the cut line's box touched the window's edge
(3 px); where the cut word was a stub the reader never boxed (telegraph-9372: "A mischievous child" ends 22 px inside the edge, the wider window reads
"A mischievous child reveals one") no pair was made, and CUT_MEND's gates (readers differing on a last word, a laid word one letter from the clue's next) held the rest.
Rule (no paper or year named): a line that ends short of its window's right edge is a cut line too where the longer reading of the same line (same place, same
words, in a wider window no edge cut) runs past that window's right edge: nothing but the window can have kept the words. The words are laid as for a line that
touches the edge (edge_laid) and the VLM crop (edge_reach) reaches to the longer line's end.
Replay on cached words (VLM dry-run, 14 of the 54 pages and 13 whole control pages): 2 of the 14 pages come whole (0 before; 1947-04-25 6 down "its victim,", 1955-08-12), the other 12 stay held for other
causes (a cut clue the pairs do not lay, blanks the dry-run VLM does not fill). Control pages: the clues changed are holes mended ("a one-time tax-gatherer", "the sand-hills in New Zealand",
"Modern times have arrived, so don't let go"); the rest read as before. Not run: the live VLM crop (edge_reach reaches to the longer line, so the page's VLM crops move).
Due: the page's puzzle id is in tools/data/cut_short_pages.json (pages whose cached-words replay is mended) and the row was read before REREAD."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "page held over clues cut short at a clue window's right edge, read again with the longer cached reading of each short line (CUT_SHORT)"
REREAD = "2026-12-21T20:29:00+00:00"  # the placeholder the lander stamps with the push time
LIST = Path(__file__).resolve().parent.parent / "data" / "cut_short_pages.json"


def listed():
    return frozenset(json.loads(LIST.read_text(encoding="utf-8"))["ids"])


def due(row):
    import file_archive_org_puzzles as fa
    return (any(v.get("id") in listed() for v in (row or {}).get("verdicts") or ()) and "inputs" in row
            and fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)) and not fa.specific_fix_reason(row))


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
