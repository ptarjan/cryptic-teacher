#!/usr/bin/env python3
# A linked pair's number "20, 21" is the clue's own, and its one count is broken where the grid says.
#
#     python3 tests/test_book_linked_counts.py
import _path  # puts tools/ on sys.path
import parse_penguin_book as ppb
import light_spec

failed = []


def check(name, got, want):
    if got != want:
        failed.append(f"{name}: got {got!r}, want {want!r}")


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
check("no break fits: first reading", [lg[1] for lg in across][1], 4)
if failed:
    print("\n".join(failed))
    raise SystemExit(1)
print("ok")
