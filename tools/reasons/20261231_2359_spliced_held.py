"""NEIGHBOUR_WORDS (fa.neighbour_words_dropped in keep_held_clues and corrected_clues; merge-time, no scan key moves).
Fault (times-350 542 575 632 796 816 838 976 1185 1569 1752 2111, withdrawn): the four-column rereads are clean, but the held file
kept earlier text with another column's words in it ("Queenly fruit two is crime, words" for the reread's "Queenly fruit two
words", "It's a crime for was 8 wartime well-grown girl, offence." for "It's a crime for well-grown girl."). glue_dropped wants a
run of two words inside one other clue and a file of three such clues, joined_replaced a clue lost its own tail to nobody;
a held clue whose words were spread over two neighbours' lines, or one word of them, was kept.
Rule (any paper, no year gate): a held clue is taken back by the reread's clean clue when the reread's words are the held words
with some taken out (nothing gained or reordered), every content word taken out stands in another clue of the held file or the
reread (there is one; function words, figures and fragments go with their run), and the reread keeps the count the held clue has. An annotated clue, one a
source_clue_wrong / setter_error row names, and a reread that loses words no other clue has, keep the held text.
Due: a row of the 12 editions of tools/data/spliced_held_editions.json (the withdrawn files the rule replaces clues of, found on
the cached readings), read before REREAD."""
import json
from pathlib import Path

from fix_reasons import Reason

TEXT = "Gale Times page whose held clues hold a neighbouring column's words the reread's clean clue lacks, the reread's clue taken over them since"
REREAD = "2026-12-05T02:25:00+00:00"  # 60 minutes past the 01:25 UTC the fix was written
EDITIONS = Path(__file__).resolve().parent.parent / "data" / "spliced_held_editions.json"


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
