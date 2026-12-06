#!/usr/bin/env python3
# A Down list carried on to the page after the clue page: a spaced number, a clue whose number
# the OCR lost between two numbered ones, and a "See N" clue with no count.
#
#     python3 tests/test_book_continued_down.py
import _path  # puts tools/ on sys.path
import parse_penguin_book as ppb

failed = []


def check(name, got, want):
    if got != want:
        failed.append(f"{name}: got {got!r}, want {want!r}")


def down(*lines):
    return [ppb.parse_clue_chunk(c) for c in ppb.segment_clues(list(lines))]


head = down("1 First down clue here (5)", "2 Second down clue here (6)", "3 Third down clue here (7)")
page = "\n".join(["53", "", "12  Belief  of  left-winger  in  firm  (5)", "",
                 "1 3  Southern dwelling isn't 5 across (4)", "",
                 "14 Rig with hat - arrange correctly (6)"])
got = ppb.continued_down(head, [1], ["", page])
check("spaced number", [c["number"] for c in got], ["12", "13", "14"])

page = "\n".join(["139", "", "21 On either side of a long step (7)", "",
                 "De, Unimpaired in diplomacy (6)", "24 An exact transcript of unwritten origin (5)"])
got = ppb.continued_down(down("19 Reckoned to be represented (7)"), [1], ["", page])
check("lost number between", [(c["number"], c["clue"][:8]) for c in got],
      [("21", "On eithe"), (None, "De, Unim"), ("24", "An exact")])

page = "\n".join(["11", "", "What could make a fine actor? (6)", "See 7dn",
                 "Drink always cropping up in Morse sabbaticals (7)"])
got = ppb.continued_down(down("1 Those arriving after closing-time (5)", "Sadly he is missing turn (7)",
                              "Extraordinary Chief Super (6)"),
                         [1], ["", page])
check("see without count", [c["clue"][:8] for c in got], ["What cou", "See 7dn", "Drink al"])
if failed:
    print("\n".join(failed))
    raise SystemExit(1)
print("ok")
