#!/usr/bin/env python3
# A linked pair's number "20, 21" is the clue's own, and its one count is broken where the grid says.
#
#     python3 tests/test_book_linked_counts.py
import _path  # puts tools/ on sys.path
import parse_penguin_book as ppb
import light_spec
from _check import silent_noted_got_want as check, fails as failed


chunks = ppb.segment_clues(["18 One in possession, the Commander upset copper (8)",
                            "20, 21 Yield before attack, and hand over to the police (4,2,6)",
                            "22 Prison's stews (4)"])
check("linked number kept", [ppb.parse_clue_chunk(c)["number"] for c in chunks], ["18", "20,21", "22"])

puzzle = {"across": [{"number": "1", "clue": "First clue words here", "enumeration": "6"},
                     {"number": "8,13", "clue": "Linked pair of clue words", "enumeration": "4,3,2,5"},
                     {"number": "15", "clue": "Last clue words here", "enumeration": "6"}],
          "down": []}
across, down, notes, damage = light_spec.build_spec(puzzle)
check("break from the grid", [(lg[0], lg[1]) for lg in across], [(1, 6), (8, 7), (13, 7), (15, 6)])

puzzle["across"][1]["enumeration"] = "4,3,2,5,6"
across, _, _, _ = light_spec.build_spec(puzzle)
check("no break fits and the first makes a light of 16: unknown", [lg[1] for lg in across], [6, None, None, 6])
puzzle["across"][1]["enumeration"] = "4,30"
check("a count no two lights hold is left to the screen", [lg[1] for lg in light_spec.build_spec(puzzle)[0]], [6, 4, 30, 6])
puzzle["across"][1]["enumeration"] = "1"
check("a count too short for its lights is damage", len(light_spec.build_spec(puzzle)[3]), 1)
puzzle["across"][1].update(enumeration="3,7,2,3,3,5,2,4", countMended=True)
check("a count put back together is not trusted", [lg[1] for lg in light_spec.build_spec(puzzle)[0]], [6, 3, 26, 6])

# A tail's own "See N" with the number misread, and two heads that name each other.
across, _, _, damage = light_spec.build_spec({
    "across": [{"number": "9,24", "clue": "Ice with orange, OK?", "enumeration": "5,3,3,3,6,8"},
               {"number": "24", "clue": "see Yac", "enumeration": None}], "down": []})
check("garbled See", ([(lg[0], lg[3]["clue"]) for lg in across], damage),
      ([(9, "Ice with orange, OK?"), (24, "See 9")], []))
across, down, _, damage = light_spec.build_spec({
    "across": [{"number": "1", "clue": "Short coat going up", "enumeration": "4,3"},
               {"number": "18,1", "clue": "Kick boy in stockinged feet", "enumeration": "4-4"}],
    "down": [{"number": "1,18", "clue": "Tyranny goes above the knee", "enumeration": "8"}]})
check("heads naming each other", ([lg[0] for lg in across], [lg[0] for lg in down], damage), ([1, 18], [1], []))
# A linked tail that has a clue of its own is one light: its count ends the head's (book-9029 "2,31 (3,2,4)").
puzzle = {"across": [{"number": "1", "clue": "First clue words here", "enumeration": "4"}],
          "down": [{"number": "2,31", "clue": "Head of the linked pair", "enumeration": "3,2,4"},
                   {"number": "31", "clue": "A clue of its own here", "enumeration": "4"}]}
across, down, _, damage = light_spec.build_spec(puzzle)
check("shared tail", ([lg[0] for lg in across], [(lg[0], lg[1], lg[3]["clue"]) for lg in down], damage),
      ([1], [(2, 5, "Head of the linked pair"), (31, 4, "A clue of its own here")], []))
# A count of two words is not enough to tell it from a lost "See" across.
puzzle["down"][0]["enumeration"] = "5,4"
check("two words: the other direction's", [lg[0] for lg in light_spec.build_spec(puzzle)[0]], [1, 31])
# A number among a clue's own words is not the next clue's: clue 16 keeps its number after clue 9 (book-9029).
lines = ["9 One in possession of words (8)", "16* The 18 House? (5)"]
check("a number in the words", ppb.order_lines(lines), lines)
if failed:
    print("\n".join(failed))
    raise SystemExit(1)
print("ok")
