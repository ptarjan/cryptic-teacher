"""A Times list's "See N" clue with its own words and count, specks after a See clue, and a clue tail heading a list parse
(file_trove_puzzles.clues): each shape stopped "cannot find a clue number" (Gale Times 1938-2008 refusals, r330).

    python3 tests/test_see_own_text.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import file_trove_puzzles as f


def numbers(text):
    got, why = f.clues(text, see=True, tails=True)
    assert got is not None, why
    return [(sorted(c["tokens"][0]), c["text"].split("\n")[0][:24], sorted(c["enums"])) for c in got]


# A stray bracket after a bare See clue, the next clue's number behind it.
assert [n[0] for n in numbers("1 Mixed pride (5)\n2 See 24). 3 One has to make provision\nfor them (7)\n4 Quips (7)")] \
    == [[1], [2], [3], [4]]
# Stray specks and a stop.
assert [n[0] for n in numbers("28 Season of (5)\n29 See 6: : 30 Fresh enthusiasm (3, 7)")] == [[28], [29], [30]]
# A See clue with its own words and count.
got = numbers("14 He might have been warned (6)\n15 See 1 across (two words) (4, 3)\n18 Hotly examined (7)")
assert got[1] == ([15], "See 1 across (two words)", ["4,3"]), got
got = numbers("1 Mixed pride (5)\n2 See 9; not any more, apparently (7)\n3 Chief means (8)")
assert [n[0] for n in got] == [[1], [2], [3]] and got[1][2] == ["7"], got
# A clue tail heading a list (its count's opening bracket lost, or no count) is dropped.
assert [n[0] for n in numbers("7) 2 Make extravagant bonus (6,5)\n3 Foo bar (4)")] == [[2], [3]]
assert [n[0] for n in numbers("6). 7 One of the things (4, 4)\n8 They can (8)")] == [[7], [8]]
assert [n[0] for n in numbers("memory of Major- 11 Apathetic, no less (4)\n12 A vague (10)")] == [[11], [12]]
# Lists that parsed before parse as they did: a bare See, a See with a count, a See before a number.
got = numbers("1 Mixed pride (5)\n2 See 9 (4)\n3 See 4\n4 Chief means (8)")
assert [n[0] for n in got] == [[1], [2], [3], [4]] and got[1][2] == [] and got[2][2] == [], got
# A list that still has no number stops as before.
assert f.clues("20 A form (7)\n26 See 1 down. words required.", see=True, tails=True)[0] is None
print("ok   see_own_text")
