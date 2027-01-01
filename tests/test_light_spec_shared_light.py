#!/usr/bin/env python3
# A light two linked groups share is one light, not two.
#
#     python3 tests/test_light_spec_shared_light.py
#
# Cyclops 147: across "15/52dn" (4,5), down "45/52" (6,3,5) and down
# "52 See 15". Both groups name 52 down; build_spec must give one 52 down.
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _path  # puts tools/ on sys.path
import clues_only
import file_penguin_puzzle
import light_spec

rows = {
    "across": [
        {"number": "1", "clue": "One", "enumeration": "5"},
        {"number": "15,52", "clue": "Shared head", "enumeration": "4,5"},
        {"number": "60", "clue": "Last", "enumeration": "5"},
    ],
    "down": [
        {"number": "1", "clue": "One down", "enumeration": "5"},
        {"number": "45,52", "clue": "Other head", "enumeration": "6,3,5"},
        {"number": "52", "clue": "See 15", "enumeration": None},
        {"number": "54", "clue": "After", "enumeration": "4"},
    ],
}
across, down, notes, damage = light_spec.build_spec(rows)
assert not damage, damage
assert [lg[0] for lg in down] == [1, 45, 52, 54], [lg[0] for lg in down]
assert [lg[0] for lg in across] == [1, 15, 60], [lg[0] for lg in across]
assert any("shared" in n for n in notes), notes

# book-26100: "19 & 21" FRAME OF MIND is across, "11 & 21" MARK MY WORDS down, where "21 See 11" is printed. Each list
# has a 21 of its own, and the across one is not printed.
rows = {"across": [{"number": "19,21", "clue": "Condition", "enumeration": "5,2,4"},
                   {"number": "25", "clue": "After", "enumeration": "9"}],
        "down": [{"number": "11,21", "clue": "Autobiography", "enumeration": "4,2,5"},
                 {"number": "21", "clue": "See 11", "enumeration": None}]}
across, down, notes, damage = light_spec.build_spec(rows)
assert not damage, damage
assert ([lg[0] for lg in across], [lg[0] for lg in down]) == ([19, 21, 25], [11, 21]), (across, down)
assert across[1][3]["clue"] == "See 19" and down[1][3]["clue"] == "See 11", (across, down)

# The Herald Crossword Book: "4, 16dn" is a down clue, and 16's own row lost its number: "see 4dn", or "see I3ac"
# for 13 across. That row is the linked light's; a second one is not made.
for head, row in (("4,16", "see 4dn"), ("13,6", "see I3dn")):
    lead, tail = (int(n) for n in head.split(","))
    row = {"number": None, "clue": row, "enumeration": None}
    head = {"number": head, "clue": "Grand conk!", "enumeration": "5,4"}
    rows = {"across": [{"number": "1", "clue": "One", "enumeration": "5"}],
            "down": [head, row] if lead < tail else [row, head]}
    across, down, notes, damage = light_spec.build_spec(rows)
    assert not damage, damage
    assert [(lg[0], lg[1]) for lg in down] == [(n, 5 if n == lead else 4) for n in sorted((lead, tail))], down

# book-2055: "1,18" JACKBOOT and "18, 1 dn" BOOTJACK are two answers in one pair of lights, each light printed at its head.
rows = {"across": [{"number": "9", "clue": "One", "enumeration": "5"},
                   {"number": "18,1", "clue": "Boy after kick", "enumeration": "4-4", "linkSides": {"1": "down"}}],
        "down": [{"number": "1,18", "clue": "Tyranny", "enumeration": "8"}, {"number": "2", "clue": "Two", "enumeration": "5"}]}
across, down, notes, damage = light_spec.build_spec(rows)
assert not damage, damage
assert ([lg[0] for lg in across], [lg[0] for lg in down]) == ([9, 18], [1, 2]), (across, down)
assert across[1][3]["group"] == ["18-across", "1-down"] and down[0][3]["group"] == ["1-down", "18-across"], (across, down)
assert "group" not in across[0][3], across

entries = [{"number": n, "direction": d, "position": {"x": 0, "y": 0}, "length": 4, "clue": clue, "enumeration": count}
           for n, d, clue, count in ((1, "down", "Tyranny", "8"), (18, "across", "Boy after kick", "4-4"))]
linked, problems = clues_only._own_tails({"clues": {"across": [across[1][3]], "down": [down[0][3]]}}, entries)
assert not problems, problems
built = file_penguin_puzzle.build({"book_number": 55, "puzzle": {"dimensions": {"cols": 15, "rows": 15}, "entries": entries,
                                                                 "linked": linked}}, "isbn_9780140176445", "unsolved", unsolved=True)
assert [(e["group"], e["selfClued"]) for e in built["entries"]] == [
    (["1-down", "18-across"], ["18-across"]), (["18-across", "1-down"], ["1-down"])], built["entries"]
print("ok")
