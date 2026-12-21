"""NUMBER_GRID of tools/gale_jumbo_read.py (gale_listener.mend_grid_numbers): a clue number the OCR garbled is put back where the
grid's numbering and the clue's printed count allow one reading (plain script, no OCR, pure functions on words)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import gale_jumbo_read as gj
import gale_listener as gl

H = 40
LENGTHS = {"1-across": 5, "4-across": 6, "11-across": 4, "13-across": 7, "51-across": 3, "49-across": 5, "53-across": 8,
           "1-down": 9, "2-down": 4}


def row(y, number, *text, x=20):
    """The words of one list line: its number's box at x, then the text's, one box each."""
    out = [(x, y, x + 12 * len(number), y + H, number)] if number else []
    left = 96
    for t in text:
        out.append((left, y, left + 14 * len(t), y + H, t))
        left += 14 * len(t) + 14
    return out


def heading(y=0, text="ACROSS"):
    return [(20, y, 200, y + H, text)]


def mend(words, lengths=LENGTHS):
    return gl.mend_grid_numbers(words, lengths)


def numbers(words):
    return sorted((w[1], w[4]) for w in words if len(w[4]) <= 3 and (w[4][:1].isdigit() or w[4] in ("I", "l")))


# --- number_misread: letters read as the digits they look like, or a digit lost; never another number
assert gl.number_misread("I", 11) and gl.number_misread("1", 11) and gl.number_misread("5", 51) and gl.number_misread("[7", 17)
assert gl.number_misread("II", 11) and gl.number_misread("S1", 51)
assert not gl.number_misread("5", 11) and not gl.number_misread("4", 51) and not gl.number_misread("W", 11) and not gl.number_misread("123", 11)
# --- printed_count: the last count of the lines, parts added
assert gl.printed_count(["Dish I rejected (3)"]) == 3
assert gl.printed_count(["Sound (5-4)"]) == 9 and gl.printed_count(["Sound (4,4)", "more (2,3)"]) == 5
assert gl.printed_count(["no count here"]) is None

# --- a number read as a letter, in a column, between the numbers the grid has either side
base = heading() + row(60, "1", "Cooked", "pasta", "(5)") + row(116, "4", "Expert", "help", "(6)") + row(172, "I", "Dog", "food", "(4)") + row(228, "13", "Strong", "(7)")
got = mend(base)
assert ("I" not in [w[4] for w in got if w[0] == 20]) and (172, "11") in numbers(got), numbers(got)
# the count must be the light's: a count of 5 under the number of a light of 4 leaves the token
wrong = heading() + row(60, "1", "Cooked", "(5)") + row(116, "4", "Expert", "(6)") + row(172, "I", "Dog", "(5)") + row(228, "13", "Strong", "(7)")
assert (172, "I") in numbers(mend(wrong)), numbers(mend(wrong))
# a digit lost: "5" between 49 and 53, the grid's one number there 51, whose light has 3 cells
lost = heading() + row(60, "49", "Fish", "(5)") + row(116, "5", "Prevent", "others", "(3)") + row(172, "53", "Girl", "(8)")
assert (116, "51") in numbers(mend(lost)), numbers(mend(lost))
# two numbers the grid has between its neighbours: no one reading, the token stays
two = {**LENGTHS, "50-across": 3}
assert (116, "5") in numbers(mend(lost, two)), numbers(mend(lost, two))
# the stop the number was read with stays
stopped = heading() + row(60, "49.", "Fish", "(5)") + row(116, "5.", "Prevent", "others", "(3)") + row(172, "53.", "Girl", "(8)")
assert (116, "51.") in numbers(mend(stopped)), numbers(mend(stopped))

# --- not a number: a word of the clue ("13 I engineer"), though "I" reads as the digit 1 and the numbers about it fit
words = heading() + row(60, "4", "Expert", "(6)") + row(116, "13", "I", "engineer", "angle", "(7)") + row(172, "49", "Fish", "(5)")
got = mend(words, {**LENGTHS, "13-across": 7, "12-across": 7})
assert [w[4] for w in got] == [w[4] for w in words], [w[4] for w in got]
# a figure of a column of its own, a word's width from the numbers' right edge, is no number of theirs
side = heading() + row(60, "4", "Expert", "(6)") + row(172, "13", "Strong", "(7)") + [(300, 116, 312, 116 + H, "I"), (330, 116, 400, 116 + H, "Dog"), (410, 116, 450, 116 + H, "(4)")]
assert (116, "11") not in numbers(mend(side)), numbers(mend(side))

# --- a box of a pixel or two is no number: it is neither mended nor a neighbour, and no first clue is put before it
speck = heading() + row(60, "I", "Laurel", "died", "(5)") + [(50, 114, 51, 115, "4")] + row(116, "", "Study", "at", "home", "(6)") + row(172, "11", "Dog", "(4)") + row(228, "13", "Strong", "(7)")
got = mend(speck)
assert got == speck, [w for w in got if w not in speck]

# --- stray marks after a number read right go; a lone capital is a word's initial and stays
marks = heading() + row(60, "1", "Cooked", "(5)") + row(116, "4", "b", "t", "Expert", "help", "(6)") + row(172, "11", "Dog", "(4)")
got = mend(marks)
assert [w[4] for w in got if 100 < w[1] < 160] == ["4", "Expert", "help", "(6)"], [w[4] for w in got if 100 < w[1] < 160]
initial = heading() + row(60, "1", "Cooked", "(5)") + row(116, "4", "W", "Churchill's", "help", "(6)") + row(172, "11", "Dog", "(4)")
got = mend(initial)
assert [w[4] for w in got if 100 < w[1] < 160] == ["4", "W", "Churchill's", "help", "(6)"], [w[4] for w in got if 100 < w[1] < 160]

# --- a first clue: its number put right, or put in before its words, where the grid's first number has one between it and the first read
first_read = heading() + row(60, "I", "Cooked", "pasta", "(5)") + row(116, "4", "Expert", "help", "(6)") + row(172, "11", "Dog", "(4)")
got = mend(first_read)
assert (60, "1") in numbers(got) and (60, "I") not in numbers(got), numbers(got)
missing = heading() + row(60, "", "Cooked", "pasta", "(5)") + row(116, "4", "Expert", "help", "(6)") + row(172, "11", "Dog", "(4)")
got = mend(missing)
assert [w[4] for w in got[:4]] == ["ACROSS", "1", "Cooked", "pasta"], [w[4] for w in got[:4]]  # in reading order
# a count that is not the first light's: nothing is put in
other = heading() + row(60, "", "Cooked", "pasta", "(7)") + row(116, "4", "Expert", "help", "(6)") + row(172, "11", "Dog", "(4)")
assert [w[4] for w in mend(other)] == [w[4] for w in other]
# a first number read under the heading is not put in again
read = heading() + row(60, "1", "Cooked", "pasta", "(5)") + row(116, "4", "Expert", "help", "(6)") + row(172, "11", "Dog", "(4)")
assert mend(read) == read

# --- the second attempt: its clues only for the lights the first reading left blank, never worse than the first
def puzzle(*lights):
    return {"entries": [{"number": n, "direction": d, "clue": {"text": t, "enumeration": "4"}} for n, d, t in lights]}


first = ({"blank": ["2-down", "3-down"], "whole": False}, puzzle((1, "across", "Sound clue"), (2, "down", ""), (3, "down", "")))
second = ({"blank": [], "whole": True}, puzzle((1, "across", "Run on Sound clue"), (2, "down", "Filled two"), (3, "down", "Filled three")))
v, p = gj.merge_second_attempt(first, second)
assert v["whole"] and v["numberAttempt"] == ["2-down", "3-down"], v
assert [e["clue"]["text"] for e in p["entries"]] == ["Sound clue", "Filled two", "Filled three"], p
# a second reading that leaves as many lights blank, or is refused, or has no puzzle, is not taken
for bad in (({"blank": ["2-down", "3-down"]}, second[1]), ({"blank": [], "refused": "x"}, second[1]), ({"blank": []}, None)):
    assert gj.merge_second_attempt(first, bad) == first
assert gj.merge_second_attempt(({"blank": []}, first[1]), second) == ({"blank": []}, first[1])

# --- the stamp: a listed page without numberGrid is due whatever its other stamps, a stamped or unlisted one is not
gj._NUMBER_NAMES = frozenset({"x.pdf"})
page = {"file": "x.pdf", "lights": 60, "clues": 61, "version": gj.VERSION}
assert gj.number_due(page)
assert not gj.number_due({**page, "numberGrid": gj.NUMBER_GRID})
assert not gj.number_due({**page, "file": "y.pdf"})
assert not gj.number_due({**page, "failed": "crashed: x"})
gj._NUMBER_NAMES = None
print("ok")
