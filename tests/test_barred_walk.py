#!/usr/bin/env python3
# Does a clue list with no clue numbers find the barred grid its answers hold?
#
#     python3 tests/test_barred_walk.py
#
# The 12x10 barred grid of book-9040 filled with random letters, its lights given as two lists in printed order and
# no numbers, no size. tools/barred_walk.py must find that grid and no other; one wrong letter, or a lost clue, must
# leave none. tools/clues_only.py must build the barred puzzle from it when no blocked grid holds the answers.
import _path  # puts tools/ on sys.path
import random

import barred_walk
import clues_only
import jigsaw_fit

BARS = [".b...+.b..b.", ".b...b.b..b.", ".....+.b....", "+rr..b.b..r.", "...b.b+.b...",
        "....+.b....b", "r...b.b.rrr.", ".b..brb...b.", ".b..b.b...b.", ".....r......"]
rng = random.Random(9040)
letters = ["".join(rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in BARS[0]) for _ in BARS]


def read(x, y, run, d):
    return "".join(letters[y + (d == "down") * k][x + (d == "across") * k] for k in range(run))


lights = clues_only.numbered_slots(BARS)
assert [s[1:] for s in lights] == jigsaw_fit.slots(BARS)
words = {d: [read(x, y, run, at) for _, x, y, run, at in lights if at == d] for d in ("across", "down")}

got, why = barred_walk.numbered(words["across"], words["down"])
assert why is None and got["bars"] == BARS and got["letters"] == letters, (why, got)

# The fifth across answer with its first letter wrong: a down answer crosses it there (none crosses its second).
wrong = list(words["across"])
wrong[4] = ("Q" if wrong[4][0] != "Q" else "Z") + wrong[4][1:]
assert barred_walk.numbered(wrong, words["down"]) == (None, barred_walk.NONE_HOLDS)
assert barred_walk.numbered(words["across"][:-1], words["down"])[0] is None
assert barred_walk.numbered([*words["across"][:-1], None], words["down"]) == (None, "an answer is missing")
assert barred_walk.numbered(words["across"], words["down"], max_nodes=20)[1].startswith("the search of barred grids ran out")

# The builder: no blocked grid holds them (its search stubbed, being another test's), the barred one is built.
clues_only.derive_grid = lambda *a, **k: (None, clues_only.NO_GRID)
record = {"number": 9040, "dimensions": {"cols": 15, "rows": 15}, "preamble": "Solve it.",
          "clues": {d: [{"length": len(w), "clue": {"text": f"Clue for {d} {i}", "enumeration": str(len(w))}}
                        for i, w in enumerate(words[d])] for d in words}}
puzzle, problems = clues_only._book_build(record, words)
assert not problems and puzzle["bars"] == BARS and puzzle["dimensions"] == {"cols": 12, "rows": 10}, problems
assert [(e["number"], e["position"]["x"], e["position"]["y"], e["length"], e["direction"]) for e in puzzle["entries"]] == \
    sorted(lights, key=lambda s: (s[0], s[4] != "across"))
assert clues_only._book_build(record, {**words, "across": wrong})[1][0].startswith(
    "no single grid holds these answers: the search found no grid, and no barred grid")

# A record's own grid is used only when every answer crosses in it, and is never searched past.
BLOCKED = ["...", ".#.", "..."]
own = {**record, "dimensions": {"cols": 3, "rows": 3}, "grid": BLOCKED,
       "clues": {d: [{"length": 3, "clue": {"text": f"Clue for {d} {i}", "enumeration": "3"}} for i in range(2)]
                 for d in words}}
puzzle, problems = clues_only._book_build(own, {"across": ["CAT", "TEN"], "down": ["COT", "TIN"]})
assert not problems and [e["number"] for e in puzzle["entries"]] == [1, 1, 2, 3], problems
assert clues_only._book_build(own, {"across": ["CAT", "TEN"], "down": ["COT", "TIP"]})[1] == [
    "no single grid holds these answers: the record's own grid does not hold them"]
print("ok")
