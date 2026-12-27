#!/usr/bin/env python3
# Which withheld reasons blame the clue's text (withheld_scan_list.blames_text), so that a look at the page may
# settle it, and which find fault with a clue that is as printed. All were written by runs.
#
#     python3 tests/test_withheld_blames_text.py
import _path  # puts tools/ on sys.path
from _check import plain as check, fails
from withheld_scan_list import blames_text

DAMAGED = (
    ("N a sine.", "Clue as held: 'N a sine.' It has only six letters for the seven of ASININE and looks cut short"),
    ("Part of the motion before the committee", "nothing in the clue as held defines it, so a word may be missing or misread"),
    ("Pass and catch lady's all", "Held as 'Pass and catch lady's all': HAND + BAG is clear, but the definition is cut, probably "
     "'lady's hold-all' with 'hold-' lost at a line end"),
    (".", "The clue as held is only '.', the words being lost from the scan; nothing remains to annotate for PITY."),
    ("lard work getting Virginia to diu: along outside", "restoring 'Hard' and 'drag' changes more than three letters and "
     "no page image exists to confirm them."),
    ("At one end only", "the lines are out of order with 11-across's, so the definition ends on a dangling 'of'."),
    ("Naturally", "The letters of 'a trace' rearranged lack the B of CABARET, and no clue word plainly gives it; a word may be lost."),
    ("Shes in a partisan", "'Shes in a' gives no wordplay for it; perhaps 'Sticking' was printed, too many letters away to restore."),
    ("Here's quality", "no word in the clue as held gives BUT; words appear to be missing"),
    ("Revised point", "'willingly' is the last word of the clue before it, printed over this clue's real ending: words are lost"),
    ("Kid", "the final word 'Kid' has no job: it is a stray word or an OCR misreading"),
)
AS_PRINTED = (
    ("Mixed tail of 18 down", "Mixed tail of 18 down: the clue only says to rearrange OER, the end of WRONGDOER, and no word defines the answer"),
    ("This hall has upset fragments in it", "This hall has upset fragments in it: 'upset fragments' gives BITS reversed, STIB, inside "
     "VESTIBULE, but no clue word gives the surrounding VE and ULE."),
    ("House with unfortunate interior", "'House with unfortunate interior' (VILLA): ILL is the interior, but no clue word gives the "
     "outer letters V and A, so the wordplay is incomplete."),
    ("This blow might raise itself beheaded", "'raise itself' gives HUMP, what is left once the answer is beheaded, but no clue word "
     "gives the T that is cut off"),
    ('"Result" (anag.)', '"Result" (anag.): the clue is only the anagram fodder and its label, and no word defines the answer'),
    ("Settler who helps to support the Board.", "SETTLER is an anagram of TRESTLE and the rest is the definition, but no word of the "
     "clue signals the anagram."),
    ("Down drain.", "'Down' is the only other word and would have to be both the definition and the anagram indicator"),
)
for clue, why in DAMAGED:
    check(f"blames the text: {why[:60]}", blames_text(why, clue))
for clue, why in AS_PRINTED:
    check(f"does not: {why[:60]}", not blames_text(why, clue))
raise SystemExit(1 if fails else 0)
