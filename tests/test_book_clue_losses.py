#!/usr/bin/env python3
# The clue losses that left book clue lists no grid can hold, and the
# correction path that replaces them.
#
#     python3 tests/test_book_clue_losses.py
#
# Fixtures are synthetic, written in the layouts rather than copied from scans.
import _path  # puts tools/ on sys.path
import parse_penguin_book as ppb
import clues_only

failed = []


def check(name, got, want):
    if got != want:
        failed.append(f"{name}: got {got!r}, want {want!r}")


# A count that lost its "(" is written back; a "(see 5)" and a whole count are not touched.
check("lost open", ppb.restore_count("Cut banned during outbreak 4,6)"), "Cut banned during outbreak (4,6)")
check("lost open alone", ppb.restore_count("6)"), "(6)")
check("glyph for bracket", ppb.restore_count("Dog turns, and cocks C2)"), "Dog turns, and cocks (2)")
check("whole count", ppb.restore_count("Fine thing (5)"), "Fine thing (5)")
check("open bracket", ppb.restore_count("Fine (see 5)"), "Fine (see 5)")

# Counts set with other marks or spaces are counts, normalised to commas.
check("full stop count", ppb.parse_clue_chunk("Missionary from state capital (5.4)")["enumeration"], "5,4")
check("spaced count", ppb.parse_clue_chunk("Change into a later fashion ( 1 0)")["enumeration"], "10")

check("spaced number", ppb.parse_clue_chunk("1 8  Upstart out of place in group (7)")["number"], "18")

# A clue printed above the Across heading is the list's first.
leaf = "\n".join(["31", "", "Expert with rifle runs sports day event (4,4)", "", "ACROSS", "",
                  "You finally arranged to forsake Northumberland moors? (6)", "",
                  "Discovers railway out of action (6,4)", "", "DOWN", "",
                  "Penny loves to collect navy blue items (5)"])
lines = ppb.tidy_leaf(leaf).split("\n")
start, mode = ppb.find_content_start(lines)
above = ppb.clues_above_heading(lines[:start - 1])
check("above heading", above, ["Expert with rifle runs sports day event (4,4)"])

# A numbered clue that printed no count does not swallow the next numbered one.
chunks = ppb.segment_clues(["21 Approve of what gardeners sometimes do", "",
                            "23 Vehicle in summer in France for a card", "game (6)"])
check("count missing", chunks, ["21 Approve of what gardeners sometimes do",
                                 "23 Vehicle in summer in France for a card game (6)"])


def light(n, length, text):
    return [n, length, "plain", {"clue": text, "enumeration": str(length)}]


# Correction: a held list no grid can hold is corrected by one a grid can hold, and no other.
across_ok = [light(i, n, f"clue {i} across words") for i, n in enumerate([5, 7, 9, 7, 5], 1)]
down_ok = [light(i, n, f"clue {i} down words") for i, n in enumerate([5, 5, 7, 7, 9], 1)]
def held_list(lens, side):
    return [{"clue": {"text": f"clue {i} {side} words"}, "length": n} for i, n in enumerate(lens, 1)]


held_bad = {"id": "book-1", "clues": {"across": held_list((5, 7, 9, 6, 5), "across"),
                                      "down": held_list((5, 5, 7, 7, 9), "down")}}
held_good = {"id": "book-1", "clues": {"across": held_list((5, 7, 9, 7, 5), "across"),
                                       "down": held_list((5, 5, 7, 7, 9), "down")}}
check("corrects", clues_only.corrects(held_bad, across_ok, down_ok), True)
check("held fine is left", clues_only.corrects(held_good, across_ok, down_ok), False)
check("no better reading", clues_only.corrects(held_bad, across_ok[:3] + [light(4, 6, "y"), light(5, 5, "z")], down_ok), False)

# A re-read that is another puzzle's is no correction: the split moved.
other_across = [light(i, n, f"unrelated entry {i} about other things") for i, n in enumerate([5, 7, 9, 7, 5], 1)]
held_bad["clues"]["across"] = [{"clue": {"text": f"clue {i} across words"}, "length": n}
                               for i, n in enumerate((5, 7, 9, 6, 5), 1)]
check("same puzzle", clues_only.same_puzzle(held_bad, clues_only.lights_from_spec(across_ok, down_ok)[0]), True)
check("other puzzle", clues_only.corrects(held_bad, other_across, down_ok), False)

# A clue with no length is a valid clues-only light: a held record minus one length is still accepted.
import json
import puzzle_integrity
rec = clues_only.read("book-10001")
if rec:
    del rec["clues"]["across"][0]["length"]
    try:
        puzzle_integrity.refuse_bad_clues_only(rec)
    except puzzle_integrity.RefusedWrite as err:
        failed.append(f"no length refused: {err}")

# Two clues held as one at a broken count: split at it; real brackets are not hits.
check("broken count", ppb.split_broken("Ready, in many places, to take part in amateur operatics @) 21 Flimsy trap for fairy, in part"),
      ("Ready, in many places, to take part in amateur operatics", "", 21, "Flimsy trap for fairy, in part"))
check("broken count digit", ppb.split_broken("Some clue words here (5S) 7 Another clue here")[1], "5")
check("not a count", ppb.split_broken("They could be loaded (500 diamonds!) 21 Flimsy trap"), None)
check("see reference", ppb.split_broken("Fine thing (see 5) 21 Flimsy trap"), None)
ac = [{"number": "1", "clue": "First clue here @) 3 Second clue words", "enumeration": "6"},
      {"number": "5", "clue": "Third", "enumeration": "9"}, {"number": "6", "clue": "Fourth", "enumeration": "6"},
      {"number": "7", "clue": "Fifth", "enumeration": "5"}]
dn = [{"number": str(i), "clue": "d", "enumeration": str(n)} for i, n in enumerate((5, 5, 7, 7), 1)]
ppb.split_merged(ac, dn)
check("split lengths", [(c["clue"], c["enumeration"]) for c in ac][:2],
      [("First clue here", "5"), ("Second clue words", "6")])

check("broken tail", ppb.broken_tail("Ready, in many places, to take part in amateur operatics @)"),
      ("Ready, in many places, to take part in amateur operatics", ""))
check("see tail", ppb.broken_tail("See 5)"), None)

# A correction that drops a held clue's words is no correction.
check("words lost", clues_only.words_lost(held_good, {"across": [{"clue": {"text": "clue 1 across"}, "length": 5}], "down": []}) > 0, True)
check("no words lost", clues_only.words_lost(held_good, clues_only.lights_from_spec(across_ok, down_ok)[0]), 0)

# A mark of the page's edge before a clue number, and a count whose close was lost.
check("edge mark", ppb.restore_edges("| 12 Retired sailor who deserted ship (3)"), "12 Retired sailor who deserted ship (3)")
check("edge bracket", ppb.restore_edges("(11 Field Marshal able to slip out of tight"), "11 Field Marshal able to slip out of tight")
check("whole bracket kept", ppb.restore_edges("(4,2) Fine words"), "(4,2) Fine words")
check("lost close", ppb.restore_edges("Abundance of ropes for making things fast (8"), "Abundance of ropes for making things fast (8)")
check("linked and", ppb.parse_clue_chunk("14 and 21 Airy chatterer? (6)")["number"], "14,21")
check("count with a gap", ppb.parse_clue_chunk("Freight has a late redistribution of little weight (5,2,,7)")["enumeration"], None)

# Numbers rise down a list: the next expected one after a closed count starts a clue.
check("garbage before next number", ppb.segment_clues(["19 Dance on a razor (5)", "it) 20 Artist who toyed with yoga (4)"]),
      ["19 Dance on a razor (5)", "20 Artist who toyed with yoga (4)"])
check("mid-line run in", ppb.segment_clues(["19 Dance on a razor (5) foe) oa 20 Spring shoot (4)"]),
      ["19 Dance on a razor (5)", "20 Spring shoot (4)"])
check("page digit after count", ppb.segment_clues(["8 Millais (3-10) 1", "9 Abominable footwear? (8)"]),
      ["8 Millais (3-10)", "9 Abominable footwear? (8)"])
check("next number after count", ppb.segment_clues(["8 Millais (3-10) 9", "Abominable footwear? (8)"]),
      ["8 Millais (3-10)", "9 Abominable footwear? (8)"])
check("number inside words kept", ppb.segment_clues(["8 Take 2 and 3 tenors for a song (5)", "9 Next (4)"]),
      ["8 Take 2 and 3 tenors for a song (5)", "9 Next (4)"])
check("not in order", ppb._in_order(7, 9, "it)"), False)

# One digit changed in one count makes the grid: the only edit is the correction; two are none.
def rec(across, down):
    return {"id": "book-1", "clues": {
        "across": [{"clue": {"text": "a", "enumeration": str(n)}, "length": n} for n in across],
        "down": [{"clue": {"text": "d", "enumeration": str(n)}, "length": n} for n in down]}}
check("either side could carry it", clues_only.digit_repair(rec((5, 7, 9, 6, 5), (5, 5, 7, 7, 9))), None)
check("grid already", clues_only.digit_repair(rec((5, 7, 9, 7, 5), (5, 5, 7, 7, 9))), None)
check("two ways", clues_only.digit_repair(rec((5, 7, 9, 8, 5, 9), (5, 5, 7, 7, 9, 9))), None)

if failed:
    print("\n".join(failed))
    raise SystemExit(1)
print("ok")
