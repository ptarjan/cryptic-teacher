#!/usr/bin/env python3
# Does the clue list parser read a head naming several lights, however the print sets it?
#
#     python3 tests/test_linked_head_glue.py
#
# file_trove_puzzles.clues: "18 and 25-No sudden departure (9,5)" (ftcryptic-6924), "5&15Do repeat your visit"
# (independent-3874), "11 & 12Raves", "6and6 downThis" (Times 1941) and "12,3,24ac,24dn", "7, 20A, 29" open on
# every number of the head, with the clue's own words after it. A clue that really begins "and ...", figures
# inside a clue's text and a lone number run into a word are read as before.
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import _path  # puts tools/ on sys.path
os.chdir(REPO)
import file_trove_puzzles as ftp
import file_archive_org_puzzles as fa

fails = 0


def check(what, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + what)
    fails += not ok


def first(text):
    got, _ = ftp.clues(text)
    c = got[0]
    return [sorted(t) for t in c["tokens"]], c["text"], c["ways"], c["enums"]


nums, text, ways, enums = first("18 and 25-No sudden departure (9,5) 14 Possibly not in Adam (9)")
check("a dash after the last number: both numbers, the clue's words", (nums, text) == ([[18], [25]], "No sudden departure"))
check("and its count", enums == {"9,5"})
nums, text, _, enums = first("5&15Do repeat your visit, what? (4,5) 6 A trickle in nasty vile rut (7)")
check("the last number glued to the first word", (nums, text, enums) == ([[5], [15]], "Do repeat your visit, what?", {"4,5"}))
nums, text, _, _ = first("24&25About to mislay state funding? (7,6) 8 What suggests (6)")
check("& glued both sides", (nums, text) == ([[24], [25]], "About to mislay state funding?"))
nums, text, _, _ = first("11 & 12Raves wildly after round (7) 13 Group of (4)")
check("spaced & then a glued word", (nums, text) == ([[11], [12]], "Raves wildly after round"))
nums, text, ways, _ = first("6and6 downThis does not (12) 7 Next (4)")
check("and, a direction word glued to the clue", (nums, text, ways) == ([[6], [6]], "This does not", [None, "down"]))
nums, text, ways, _ = first("12,3,24ac,24dn Children's story (6,6,4,4) 13 Next (4)")
check("each number keeps its own direction", (nums, ways) == ([[12], [3], [24], [24]], [None, None, "across", "down"]))
nums, text, ways, _ = first("7, 20A, 29 Dickens' stridulator (3,7,2,3,6) 8 Next (4)")
check("a direction letter after a number names its way", (nums, ways) == ([[7], [20], [29]], [None, "across", None]))
nums, text, _, _ = first("7 and 9 Venom envelops opening (6) 8 Next (4)")
check("a spaced head stays read", (nums, text) == ([[7], [9]], "Venom envelops opening"))

nums, text, _, _ = first("9 and so on (5) 10 Next (4)")
check("a clue that begins 'and' keeps its words", (nums, text) == ([[9]], "and so on"))
nums, text, _, _ = first("9 Add 5 & 15 Do repeat (4) 10 Next (4)")
check("5 & 15 inside a clue's text stays text", (nums, text) == ([[9]], "Add 5 & 15 Do repeat"))
nums, text, _, _ = first("9 Number 25-No sudden (5) 10 Next (4)")
check("a dash inside the text stays text", (nums, text) == ([[9]], "Number 25-No sudden"))

check("a count with a semicolon is read", ftp.enum_readings("6, 7; 6, 7") == {"6,7;6,7"})

lights = {"13-across": {"number": 13, "direction": "across", "length": 9, "solution": "LINGERING", "clue": {"text": "and 25-No sudden departure"}},
          "25-across": {"number": 25, "direction": "across", "length": 5, "clue": {"text": "See 13"}}}
new = {"number": 13, "direction": "across", "solution": "LINGERING", "group": ["13-across", "25-across"],
       "clue": {"text": "No sudden departure", "enumeration": "9,5"}}
check("a held lead with the head's words and no count takes the linked clue", fa.linked_head_mended(lights["13-across"], new, lights))
lights["13-across"]["clue"] = {"text": "No sudden departure", "enumeration": "9,5"}
check("a held clue with a count is left", not fa.linked_head_mended(lights["13-across"], new, lights))
lights["13-across"]["clue"] = {"text": "Something else entirely"}
check("other words are left", not fa.linked_head_mended(lights["13-across"], new, lights))
lights["13-across"]["clue"] = {"text": "and 25-No sudden departure"}
new["clue"]["enumeration"] = "9,4"
check("a count that does not fill the lights is left", not fa.linked_head_mended(lights["13-across"], new, lights))

# LINK_BACK_POINTER: a tail number both directions carry, and no direction word, is the light the print's own "See N"
# clue points back at the head from (independent-4026's "22 (See 17 down)" over a 22 down with a clue of its own).
length = {"17-down": 6, "22-across": 5, "22-down": 5, "18-across": 3}
head = {"tokens": [{17}, {22}], "ways": [None, None], "text": "Very little interest", "enums": {"6,5"}, "see": None}
pointers = fa.ftp.pointer_lights({"across": [{"tokens": [{22}], "text": "(See 17 down)", "enums": set(), "see": 17}], "down": [head]})
check("a See clue is a pointer to its number", pointers == {"22-across": 17})
check("the tail lies on the light that points back", ftp.linked_group(head, "17-down", "down", length, pointers)[0] == ["17-down", "22-across"])
check("with no pointer the list's direction stands", ftp.linked_group(head, "17-down", "down", length)[0] == ["17-down", "22-down"])
check("a pointer to another head decides nothing", ftp.linked_group(head, "17-down", "down", length, {"22-across": 9})[0] == ["17-down", "22-down"])
check("a direction word still names the light", ftp.linked_group(dict(head, ways=[None, "down"]), "17-down", "down", length, pointers)[0] == ["17-down", "22-down"])

# MISREAD_HEAD: a head whose second number is a misread ("1A fishy end? (5)" read "LA", the A a 4) links no light that has
# its own clue and count, unless the head's own count bears the link out (telegraph-5573; times-3251 and times-3699 for the
# pointer; times-3471 prints a full clue on both lights of a real link).
def down(text):
    return {"across": [], "down": ftp.clues(text)[0]}


def refused(parsed, group, length):
    head = next(c for c in parsed["down"] if len(c["tokens"]) > 1)
    return ftp.misread_head(group, head["enums"], length, parsed, ftp.pointer_lights(parsed))


fishy = down("LA fishy end? (5) 2 In some spots keep out of this (5) 3 Product of oils (4) 4 The pick of the bunch (4)")
check("a head misread as linked is refused", refused(fishy, ["1-down", "4-down"], {"1-down": 5, "4-down": 4}) == "4-down")
grid = ["#.#.#.#........", "........#.#.#.#", "#.#.#.#........", "........#.#.#.#", ".....#.#.......", ".#.#.......#.#.",
        ".....#.#.#.....", ".#.#.......#.#.", ".....#.#.#.....", ".#.#.......#.#.", ".......#.#.....", "#.#.#.#........",
        "........#.#.#.#", "#.#.#.#........", "........#.#.#.#"]
laid, _ = ftp.match(fishy, grid)
check("and its clue is laid alone with the count it prints", laid and laid["1-down"][1:] == ("5", None) and laid["4-down"][1] == "4")
both = down("3, 27 When the — are on winter's traces (6,2,6) 27 One kind of 25 (4)")
check("a real link with a clue on both lights stands", refused(both, ["3-down", "27-down"], {"3-down": 10, "27-down": 4}) is None)
tail = down("1, 6 Dolphins are (8) 6 Just the part for a heavy actor (4) 26 See 1 down")
cells = {"1-down": 4, "6-down": 4, "26-down": 4}
check("a See clue naming the head shows the misread number", refused(tail, ["1-down", "6-down"], cells) == "6-down")
check("the light that points back is a true partner", refused(tail, ["1-down", "26-down"], cells) is None)
slip = down("6, 24 A plant that has no flower (5) 24 Set 6. (3)")
check("a misread pointer is no clue of its own", refused(slip, ["6-down", "24-down"], {"6-down": 3, "24-down": 3}) is None)

print(f"linked head glue: {'all checks passed' if not fails else f'{fails} FAILED'}")
sys.exit(fails > 0)
