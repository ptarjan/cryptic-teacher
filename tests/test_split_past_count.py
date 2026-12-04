#!/usr/bin/env python3
# Two read-side rules:
#
# 1. clue_repair.split_lost places a clue number the list lost by the other reading's letters. Telegraph
#    No 15,058 (1974-05-21), 3 down: one reader gave "3I'll" as "311" (no letters), so the cut fell three letters
#    early, before "VlI" and the count of 2 down, and 3 down was filed "VII (6) 311 stick around ...". The cut now
#    goes past a count that lies just after it, when only the shifted letters stand between.
# 2. file_archive_org_puzzles.regressions: the letters of a dotted abbreviation are no word cut at its edge
#    (Times No 2,396 24 down: "and" to "A.B.", answer ABAFT).
#
#     python3 tests/test_split_past_count.py
import sys

import _path  # puts tools/ on sys.path
import clue_repair
import file_archive_org_puzzles as fa

fails = 0


def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        fails += 1
        print(f"FAIL {what}: expected {want!r}, got {got!r}")


def clue(number, text, enums):
    return {"tokens": [{number}] if number else [set()], "text": text, "enums": enums, "see": None}


down = [clue(1, "American soldier brought up in colourless Lancashire town", {"5"}),
        clue(2, "In going after a fringe benefit he fell foul of Henry VlI (6) 311 stick around for an aromatic confection", {"8"}),
        clue(4, "Very small quantity of coupons", {"7"})]
other = ("1 American soldier brought up in colourless Lancashire town (5)\n"
         "2 In going after a fringe benefit he fell foul of Henry VII (6)\n"
         "3 I'll stick around for an aromatic confection (8)\n4 Very small quantity of coupons (7)")
parsed = {"across": [], "down": down}
out, notes = clue_repair.repaired(parsed, [other])
got = {next(iter(c["tokens"][0])): c for c in out["down"]}
check("3 down opens on its own words", "311 stick around for an aromatic confection", got[3]["text"])
check("2 down keeps its last word", "In going after a fringe benefit he fell foul of Henry VlI", got[2]["text"])
check("2 down takes the count", {"6"}, got[2]["enums"])
check("count_passed leaves a cut with real words before the count", 0,
      clue_repair.count_passed("Sailor boy (5) and then some more words", 0, 2))
check("count_passed on the real text", len("VlI (6)"),
      clue_repair.count_passed("VlI (6) 311 stick around for an aromatic confection", 0, 3))

kinds = lambda was, now: [k for k, _, _ in fa.regressions(was, now)]
check("dotted initials are not a cut", [], kinds("Position of a fat and.", "Position of a fat A.B."))
check("a cut word is still caught", ["edge"], kinds("A kind heart", "A kind hear"))
check("a cut ordinal is still caught", ["edge"], kinds("the 1st man", "the st man"))
check("a lone letter that is no initial is still caught", ["edge"], kinds("Position of a fat and.", "Position of a fat A."))

sys.exit(1 if fails else 0)
