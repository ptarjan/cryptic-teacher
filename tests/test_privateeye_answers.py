#!/usr/bin/env python3
# Does tools/privateeye_wayback.answer_rows read a scan's printed solution whole: the last answer with
# the page's next item run on after it, and a link's tail that names its direction?
#
#     python3 tests/test_privateeye_answers.py
#
# Offline.
import sys

import _path  # puts tools/ on sys.path
import privateeye_wayback as pw
from _check import detailed_repr as check, fails


def got(part, direction="down"):
    return [(k, w) for k, _d, w in pw.answer_rows(part, direction)]


rows = got("22 Atomic 24 Hacks 26 Mimic. ur) .1S Enis HUSBAND Ov 5 0 I os")
check("the last answer ends at its full stop (No 271)", {("24", "HACKS"), ("26", "MIMIC")} <= set(rows), rows)
rows = got("23 Kylie 26 Dick STOP THIS INHUMAN | TRADE NOW Waldegrave row 9 feb")
check("the list ends before the next headline's capitals (No 18)", rows[-1] == ("26", "DICK"), rows)
rows = got("5/7 ac. Jim Crow 7 (see 5 ac.) 9 Swill 15/52 dn. Nazi Party 16 Susan", "across")
check("a tail's direction is no part of the answer (No 147)",
      rows == [("5/7ac", "JIMCROW"), ("9", "SWILL"), ("15/52dn", "NAZIPARTY"), ("16", "SUSAN")], rows)
rows = got("39 Apt 41 Susan 82 Swill. MONDAY, MARCH 3, 44 BC", "across")
check("a jumbo's numbers over 40 are read", rows == [("39", "APT"), ("41", "SUSAN"), ("82", "SWILL")], rows)
grid = {"entries": [{"number": n} for n in (39, 41, 82)]}
kept = pw.grid_rows(grid, [("39", "across", "APT"), ("82", "across", "SWILL"), ("98", "across", "STRAY")])
check("a number over 40 that names no light of the grid is dropped",
      [k for k, _d, _w in kept] == ["39", "82"], kept)
a = pw.clue_rows("6 Posh associate of Burns (no count) 9 Bloke (7)", True)
check("a page seen to print no count is read as none (No 253)",
      [(r["number"], r["enumeration"]) for r in a] == [("6", None), ("9", "7")], a)
kept = pw.paper_printed_counts(253, {"across": a, "down": []})
check("and takes its count from the recorded row, which keeps the printed none",
      kept[0]["across"][0]["enumeration"] == "5" and kept[1] == {"6-across": None}, kept)
sys.exit(1 if fails else 0)
