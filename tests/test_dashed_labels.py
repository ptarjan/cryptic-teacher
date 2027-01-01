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
    "A 5B road (3)": "A 5 B. road (3)",
    "D 5U Not borne (3)": "D 5 U. Not borne (3)",
}
for line, want in READ.items():
    check(held.apart(line) == want and bool(held.TYPED.match(want)), f"{line!r} read as {held.apart(line)!r}")

# what stays refused: a down clue whose label says "B" or opens on an across letter, and no stop after the label
for line in ("D 4B-3B. Wrap up a backward knot (6)", "D 5-3B. Words (6)", "D 13A-57. Words (6)", "A 36U-39. Words (5)",
             "A 36-39 Words (5)"):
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

def page_of(*lines):
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "listener-1.txt"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return held.typed_clues([path])


# a label of commas that ends on a stop, and words after a comma
check(held.apart("A 27, 30. You get (9)") == "A 27 (27, 30) You get (9)", "27, 30. is no label")
check(held.apart("A 5, 10 words (3)") == "A 5, 10 words (3)", "5, 10 is a label")

# a count that is not the lights' squares links a label only where the page's told row leaves that way's counts free
# and its tail has no line
cells = {"27-across": 4, "30-across": 4}
for lines, free, linked in ((["A 27, 30. You get (9)"], {"across"}, True), (["A 27, 30. You get (9)"], (), False),
                            (["A 27, 30. You get (9)"], {"down"}, False), (["A 27, 30. You get (9)", "A 30 A clue (4)"], {"across"}, False)):
    clues, why = page_of(*lines)
    laid = {light: {"text": text} for light, (text, _) in clues.items()}
    typed.label_tails(laid, {}, clues, cells, free)
    check(why is None and ("group" in laid["27-across"]) == linked, f"{lines} {free}: {laid}")
check(typed.free_ways({"across": {"any"}, "down": {0}}) == {"across"} and typed.free_ways(None) == set(), "free_ways")

# a "B" in a down label is across only where the across list points back at that clue and the down list has no such line
clues, why = page_of("A 37 (See 22D).", "D 22D-37B. Words (6)")
check(why is None and "37B" in clues["22-down"][0], f"{why}: {clues}")
check(typed.resolved_tails("22-down", clues, {"22-down": 3, "37-across": 3, "37-down": 4}) == ["37-across"], "22D-37B names 37 across")
for lines in (("D 22D-37B. Words (6)",), ("A 37 (See 22D).", "D 22D-37B. Words (6)", "D 37 A clue (4)"),
              ("A 37 (See 21D).", "D 22D-37B. Words (6)"), ("A 37 A clue (3)", "D 22D-37B. Words (6)")):
    check(held.apart_all(lines)[-1 if len(lines) < 3 else 1] == "D 22D-37B. Words (6)", f"{lines} was read")

# a list named by its short form in the label
for line, want in {"A 41-58 Dn. Time (6)": "A 41 (41-58D) Time (6)", "D 22-19 Ac. R. Observe (6)": "D 22 (22-19A) R. Observe (6)",
                   "D 57 Dn.-16 Ac. Deserted (5)": "D 57 (57D-16A) Deserted (5)", "D 58 Dn. See 41 Ac.": "D 58 See 41 Ac."}.items():
    check(held.apart(line) == want, f"{line!r} read as {held.apart(line)!r}")
for line in ("D 4 Ac.-3 Dn. Words (6)", "D 5-3 Dn Words (6)", "A 5 Dn. Words (3)"):
    check(held.apart(line) == line, f"{line!r} was changed to {held.apart(line)!r}")

# an "R" says the head's way, or the other where only it has such a light and the light's own line points at the head
cells = {"62-down": 3, "50-across": 3, "18-down": 2}
for back, want in (("A 50R. See 62 Dn.", ["50-across", "18-down"]), ("A 50R. See 61 Dn.", None), ("A 50 A clue (3)", None)):
    clues, why = page_of(back, "D 18 See 62.", "D 62-50R-18. Ice (8)")
    got = typed.resolved_tails("62-down", clues, cells)
    check(why is None and got == want, f"{back}: {why}, {got}")

# nor does the line point back where it names the other of two clues whose labels and counts both end in the light
cells = {"32-down": 2, "56-down": 3, "65-across": 3}
for lines, want in ((("A 65 See 32 Dn.", "D 32-65R. Sweet (5)", "D 56-65R. Sixpence (6)"), ["65-across"]),
                    (("A 65 See 32 Dn.", "D 32-65R. Sweet (5)", "D 56-65R. Sixpence (7)"), None),
                    (("A 65 See 32 Dn.", "D 32-65R. Sweet (4)", "D 56-65R. Sixpence (6)"), None),
                    (("A 65 See 32 Dn.", "D 32 Sweet (2)", "D 56-65R. Sixpence (6)"), None),
                    (("A 65 See 31 Dn.", "D 32-65R. Sweet (5)", "D 56-65R. Sixpence (6)"), None),
                    (("A 65 A clue (3)", "D 32-65R. Sweet (5)", "D 56-65R. Sixpence (6)"), None)):
    clues, why = page_of(*lines)
    got = typed.resolved_tails("56-down", clues, cells)
    check(why is None and got == want, f"{lines}: {why}, {got}")

# a clue that opens by saying it comes after another light's answer takes that light first, where its count is the two
import groups
for line, count, first in (("(After 40U) Over there (6)", 3, "40-down"), ("(After 4OU) Over there (6)", 3, "40-down"),
                           ("Coming after 40 Dn. a row (6)", 3, "40-down"), ("After 40U a row (3)", 3, None),
                           ("(After 40U) Over there (7)", 3, None), ("After 40D, less pungent", 3, None),
                           ("After 40 years a row (6)", 3, None), ("(After 41U) Over there (6)", 3, None),
                           ("Run after 40U a row (6)", 3, None), ("(After 40U) Over there (6)", 6, None)):
    clues, why = page_of(f"A 57 {line}", "D 40 Trouble (3)")
    cells = {"57-across": count, "40-down": 3}
    got = typed.followed_light("57-across", clues, cells)
    laid = {light: {"text": text} for light, (text, _) in clues.items()}
    typed.label_tails(laid, {}, clues, cells)
    check(why is None and got == first and laid["57-across"].get("group") == (first and ["57-across", first]), f"{line}: {why}, {got}, {laid}")
clues, why = page_of("A 57 (After 40U) Over there (6)", "D 40 See 57 Ac.")
check(typed.followed_light("57-across", clues, {"57-across": 3, "40-down": 3}) is None, "a pointer is followed")
for text, marked in (("(After 40U) Over there", {"40-down"}), ("After 40 Dn. a row", set()), ("After 40 years", None)):
    got = groups.marked_in({"group": ["40-down", "57-across"], "clue": {"text": text}})
    check(got == marked, f"{text} marks {got}")
check(groups.marked_in({"group": ["41-down", "57-across"], "clue": {"text": "(After 40U) Over there"}}) is None, "40U marks 41 down")

# an O set for a nought loses no mark of the label, and a label without its letter does
check(typed.marks_said("(After 4OU) Over") == typed.marks_said("(After 40U) Over") != typed.marks_said("(After 40) Over"), "4OU")
check(not typed.marks_said("(After 4O) Over"), "4O is a mark")

sys.exit(1 if fails else 0)
