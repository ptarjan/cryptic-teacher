"""ios_heading_kind for the daily Independent: the Concise's caption heads the filed column from far over a cited
title's box (26 February 1991, independent-1362), and a cryptic's own heading between them ends the search
(plain script, no pytest)."""
import json
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa
from _check import quiet_want_got_args as check, fails


def line(text, x, y):
    return [(x + 110 * i, y, x + 110 * i + 100, y + 50, w) for i, w in enumerate(text.split())]


def kind(words, box, over=True):
    fa.sunday_page_reads = lambda d, leaf: [words, words]
    return fa.ios_heading_kind(None, {"leaf": 0, "box": box}, over=over)


ACROSS = [3470, 5599, 3595, 5626]
page = line("CONCISE Crossword", 3497, 4699) + line("No. 1362", 3421, 4778) + line("ACROSS:", 3462, 5587)
page += line("Crosswords 'Newspaper Publishing plc'", 252, 5903)
check("the Concise's caption over the ACROSS heading", "concise", kind(page, ACROSS))
check("not on the box itself, as the Sunday paper asks", None, kind(page, ACROSS, over=False))
check("a cryptic's heading between them ends the search", None,
      kind(page + line("CROSSWORD No. 1365", 3440, 5300), ACROSS))
check("a Concise in the next column is not over it", None,
      kind(line("CONCISE Crossword", 900, 4699) + line("ACROSS:", 3462, 5587), ACROSS))
check("a Concise printed under the cryptic is not over it", None,
      kind(line("CONCISE Crossword", 3497, 6400) + line("ACROSS:", 3462, 5587), ACROSS))

# A page read grid first has only its windows' words.
with tempfile.TemporaryDirectory() as tmp:
    fa.CROPS = Path(tmp)
    (fa.CROPS / "titles").mkdir()
    for w in fa.PAGE_READERS:
        (fa.CROPS / "titles" / f"Item_1991-02-26_0_page.{w}.gf.json").write_text(json.dumps({"words": page}))
    fa.sunday_page_reads = lambda d, leaf: None
    hit = {"leaf": 0, "box": ACROSS}
    check("the grid-first windows' words", "concise", fa.ios_heading_kind(Path("Item/1991-02-26"), hit, over=True))
    check("the Sunday paper keeps to whole pages", None, fa.ios_heading_kind(Path("Item/1991-02-26"), hit))

print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
