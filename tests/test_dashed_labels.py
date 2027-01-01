#!/usr/bin/env python3
"""A typed clue line whose label dashes its numbers, or has a "B" or "U" glued to its number, is read with the label kept as
printed (file_held_copies.apart); a label whose letters cannot be placed, and figures that are no label, are not."""
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import file_held_copies as held
import file_typed_pages as typed
from _check import quiet_args, fails

def check(ok, said):
    quiet_args(said, ok)


READ = {
    "A 36-39. Quadruped that finished Eire (5)": "A 36 (36-39) Quadruped that finished Eire (5)",
    "D 26-7. Bowler's man usually (5)": "D 26 (26-7) Bowler's man usually (5)",
    "A 13A-57U. Gentlemen (4)": "A 13 (13A-57U) Gentlemen (4)",
    "D 26U-27. Words (6)": "D 26 (26U-27) Words (6)",
    "A 15B. Six-toed daughter of Ge (4)": "A 15 B. Six-toed daughter of Ge (4)",
    "A 3U. Words (4)": "A 3 U. Words (4)",
    "A 12R Subversion (4)": "A 12 R. Subversion (4)",
}
for line, want in READ.items():
    check(held.apart(line) == want and bool(held.TYPED.match(want)), f"{line!r} read as {held.apart(line)!r}")

# what stays refused: a down clue whose label says "B" or opens on an across letter, no stop after the label, and "B" or
# "U" with no stop
for line in ("D 4B-3B. Wrap up a backward knot (6)", "D 5-3B. Words (6)", "D 13A-57. Words (6)", "A 36U-39. Words (5)",
             "A 36-39 Words (5)", "A 5B road (3)", "A 5U turn (3)"):
    check(held.apart(line) == line and not held.TYPED.match(line), f"{line!r} was read as {held.apart(line)!r}")
# figures and words after a clue's number are no label
for line in ("A 5 10-12 year olds (3)", "A 5 Black (3)", "A 5 Up (2)", "A 5 B. Jonson (3)"):
    check(held.apart(line) == line, f"{line!r} was changed to {held.apart(line)!r}")

with tempfile.TemporaryDirectory() as tmp:
    path = pathlib.Path(tmp) / "listener-1.txt"
    path.write_text("A 13A-57U. Gentlemen (4)\nD 57 (See 13A)\n", encoding="utf-8")
    clues, why = held.typed_clues([path])
    check(why is None and clues["13-across"] == ("(13A-57U) Gentlemen", "4"), f"{why}: {clues}")
    check(held.vanishing(path) is None, str(held.vanishing(path)))

# the label names its lights, and one with a "U" stays in the clue's words once they are linked
clues = {"13-across": ("(13A-57U) Gentlemen", "4"), "57-down": ("(See 13A)", None)}
cells = {"13-across": 2, "57-down": 2}
check(typed.resolved_tails("13-across", clues, cells) == ["57-down"], "13A-57U names 57 down")
laid = {light: {"text": text} for light, (text, _) in clues.items()}
typed.label_tails(laid, {}, clues, cells)
check(laid["13-across"] == {"text": "(13A-57U) Gentlemen", "group": ["13-across", "57-down"]}, str(laid["13-across"]))

sys.exit(1 if fails else 0)
