#!/usr/bin/env python3
# A page whose two-part answers trade their second parts before entry (book-9045): the two steps of each entry, the parts cut off
# being the parts put on, and counts that are the answers' and not the lights' (tools/entry_method.py, clues_only._altered_counts).
#
#     python3 tests/test_book_traded_parts.py
import _path  # puts tools/ on sys.path
import copy
import sys

import apply_solution
import clues_only
import entry_method
import preamble_rows
import puzzle_integrity
from _check import detailed_got as check, fails

SAYS = ("Across solutions marked * are in two parts; the first part belongs in its indicated place, but the second must be inserted "
        "elsewhere, to form the second part of another solution.")
CUT = lambda first: [{"op": "deletion", "gives": first}, {"op": "insertion"}]


def entry(number, answer, entered, steps):
    return {"number": number, "direction": "across", "position": {"x": 0, "y": number}, "length": len(entered), "solution": entered,
            "clue": {"text": "A clue", "enumeration": str(len(answer))}, "alteration": {"from": answer, "steps": steps}}


PAGE = {"id": "x-1", "preamble": SAYS, "entries": [entry(1, "TOMBOY", "TOMCAT", CUT("TOM")), entry(2, "COCKBOAT", "COCKTAIL", CUT("COCK")),
                                                   entry(3, "BLACKCAT", "BLACKBOY", CUT("BLACK")), entry(4, "FANTAIL", "FANBOAT", CUT("FAN"))]}


def flags(puzzle):
    out = []
    puzzle_integrity.check_alterations(puzzle, out)
    return [why for _, _, why in out]


check("a traded entry takes two steps", entry_method.trade_steps(PAGE, "COCKBOAT", "COCKTAIL") == CUT("COCK"))
check("... and none on a page that says nothing of it", entry_method.trade_steps({**PAGE, "preamble": "Some answers are in two parts."}, "COCKBOAT", "COCKTAIL") is None)
check("... nor where the two words share no first part", entry_method.trade_steps(PAGE, "COCKBOAT", "FANTAIL") is None)
check("parts that all trade places pass", flags(PAGE) == [], flags(PAGE))
wrong = copy.deepcopy(PAGE)
for e in wrong["entries"][:3]:
    e["clue"]["text"] = "*A clue"
check("an entry altered at a clue with no star is refused", any("['4-across'] are one and not the other" in why for why in flags(wrong)), flags(wrong))
wrong = copy.deepcopy(PAGE)
wrong["entries"][3] = entry(4, "FANTAIL", "FANCLUB", CUT("FAN"))
check("a part no answer gave up is refused", any("['BOAT'], are not the ones put on, ['CLUB']" in why for why in flags(wrong)), flags(wrong))
wrong["entries"][3]["solution"] = None
check("a page not solved yet is left alone", entry_method.trade_faults(wrong) == [], entry_method.trade_faults(wrong))

SAID = ("the first part belongs in its indicated place, but the second must be inserted elsewhere, to form the second part of another solution")
lights = [{"number": n, "direction": "across", "enumeration": count, "length": squares}
          for n, count, squares in ((1, "5,3", 9), (2, "8", 7), (3, "4-4", 7), (4, "8", 9), (5, "6", 6))]
record = {"id": "book-9045", "preamble": SAYS}
assert SAID in SAYS
got = clues_only._altered_counts(record, lights)
check("four counts are the answers', not the lights'", got == (("1-across", "2-across", "3-across", "4-across"), None), got)
got = clues_only._altered_counts(record, lights[:3])
check("a page with another number of them is refused", bool(got[1]), got)
got = clues_only._altered_counts({**record, "id": "book-9046"}, lights)
check("a book with no such row alters none", got == ((), None), got)

# A held page with its grid on it: the altered counts answer to their row alone, any other page's to the squares (book-9005).
light = lambda text, count: {"length": count, "clue": {"text": text, "enumeration": str(count)}}
small = {"id": "book-9005", "preamble": "Most of the solutions appear to be too long for their allotted spaces.", "grid": ["...", ".#.", "..."],
         "clues": {"across": [light("Pet", 5), light("Dish", 3)], "down": [light("Prize", 3), light("Number", 3)]}}
words = {"across": ["CAT", "PAN"], "down": ["CUP", "TEN"]}
got = clues_only._book_grid(small, words, 1000, {})[2]
check("a page with a row is held to the row", got == ["1 lights differ from their counts, not the 21 the page has"], got)
got = clues_only._book_grid({**small, "id": "book-9046"}, words, 1000, {})[2]
check("a page with none is held to its squares", got == ["1-across is 3 cells in the grid but its enumeration reads 5"], got)

# A held page's altered entries are read by the grants of its row in tools/data/preambles.json, which its puzzle takes on filing (book-9084).
SEX = "In each across solution a sex change must take place before entry in diagram."
GRANT = {"grants": ["replacedPart"], "clues": ["1-across"], "words": "a sex change must take place before entry"}
built = {"id": "x-2", "preamble": SEX, "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 7,
                                                    "clue": {"text": "Show off", "enumeration": "6"}}]}
page = {"id": "x-2", "preamble": SEX, "clues": {"across": [{"number": 1, "clue": built["entries"][0]["clue"]}], "down": []}}
fill = {"across": [{"answer": "FLUNCLE", "from": "FLAUNT"}], "down": []}
clues_only.promote_with_parts = lambda record, answers, **bounds: (copy.deepcopy(built), {}, [])
preamble_rows.held = lambda: {"x-2": {"preamble": SEX, "preambleGrants": [GRANT]}}
got, _, why = apply_solution.promote_clues_only(page, fill)
check("a granted change of part is two steps", not why and got["entries"][0]["alteration"] == {"from": "FLAUNT", "steps": CUT("FL")}, why)
preamble_rows.held = lambda: {}
got, _, why = apply_solution.promote_clues_only(page, fill)
check("... and with no row it is refused", got is None and "no alteration turns FLAUNT into FLUNCLE" in why[0], why)

sys.exit(fails and 1 or 0)
