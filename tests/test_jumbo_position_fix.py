"""POSITION_FIX of tools/gale_jumbo_read.py: where a Times Jumbo page's "Cryptic clues" and "times2 clues" titles are lost to the OCR
(timesjumbo-891's grey typewriter titles) the cryptic's ACROSS heading is told from the Concise's by its place on the page: the first
in reading order (the top one; at one height the left one) is the cryptic's, every other untitled ACROSS heading and the DOWN heading
nearest it head the Concise's. A heading with no clue-numbered lines under it heads no list. Plain script, no OCR, pure functions on
made-up words."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import gale_jumbo_read as gj
import gale_listener as gl

LH = 40


def head(x, y, text):
    return (x, y, x + 120, y + 40, text)


def list_under(h, n=14):
    """The words of a list's numbered lines under the heading `h`: a clue number and two clue words per line."""
    x, y = h[0], h[3] + 20
    out = []
    for i in range(n):
        top = y + i * 50
        out += [(x, top, x + 30, top + 40, str(i + 1)), (x + 60, top, x + 200, top + 40, "clue"), (x + 220, top, x + 360, top + 40, "words")]
    return out


def page(*heads):
    return [w for h in heads for w in list_under(h)]


def owned(heads, lists=None):
    """The headings position_owned leaves as headings (the Concise's stay as boxes, their text CONCISE_HEADING)."""
    words = page(*(lists if lists is not None else heads))
    return [w for w in gj.position_owned(heads, words, LH, gl) if gl.times_heading(w[4])]


# --- 891's layout: the cryptic's lists at the left, the Concise's at the same height at the right, the cryptic's DOWN far under
# its ACROSS and the Concise's DOWN a little under its own; nothing is titled
ca, cd = head(110, 3730, "Across"), head(112, 5434, "Down")
ka, kd = head(3358, 3730, "Across"), head(3389, 4947, "Down")
assert owned([ka, ca, kd, cd]) == [ca, cd], "side by side: the left pair is the cryptic's, whatever order the OCR listed them in"
assert owned([ca, cd, ka, kd]) == [ca, cd]
# one height means within SAME_HEIGHT line heights: a heading a little lower at the right is still beside it
assert owned([ca, cd, head(3358, 3730 + LH, "Across"), kd]) == [ca, cd]

# --- 928's layout: the Concise's lists under the cryptic's, in the same column; its DOWN heading in the next column
ca, cd = head(120, 960, "Across"), head(127, 4504, "Down")
ka, kd = head(127, 4896, "Across"), head(1096, 5315, "Down")
assert owned([ca, cd, ka, kd]) == [ca, cd], "stacked: the upper pair is the cryptic's"
assert owned([kd, ka, cd, ca]) == [cd, ca], "the order the headings are listed in does not matter"

# --- 891 as the OCR read it: the cryptic's ACROSS heading lost (read as a word of the clue line beside it), its DOWN heading left of
# the Concise's ACROSS: the DOWN standing left of every ACROSS with no ACROSS of its own puts the standing pair after it
ca, cd = head(110, 3730, "Across"), head(112, 5434, "Down")
ka, kd = head(3358, 3730, "Across"), head(3389, 4947, "Down")
def numbers_above(d, n=14):
    """A list's clue numbers running down to the DOWN heading `d` (the lost ACROSS list)."""
    return [(d[0], d[1] - (n - i) * 50, d[0] + 30, d[1] - (n - i) * 50 + 40, str(i + 1)) for i in range(n)]


words = page(cd, ka, kd) + numbers_above(cd)
got = gj.position_owned([ka, kd, cd], words, LH, gl)
assert [w[4] for w in got[:3]] == [gj.CONCISE_HEADING, gj.CONCISE_HEADING, "Down"], got
# ...and the lost ACROSS heading is supplied over the first clue number of the DOWN heading's column, at its left edge
assert len(got) == 4 and got[3][4] == "ACROSS" and got[3][0] == cd[0] and got[3][3] < cd[1] - 13 * 50, got
# a DOWN heading with no run of clue numbers over it supplies nothing and takes no pair from the standing ACROSS
assert gj.position_owned([ka, kd, cd], page(cd, ka, kd), LH, gl) == [ka, kd, cd]
# a lone pair with its DOWN under or right of its ACROSS is left alone
assert gj.position_owned([ka, kd], page(ka, kd), LH, gl) == [ka, kd]

# --- one pair is left as read, whatever the heading words are
assert owned([ca, cd]) == [ca, cd]
assert owned([]) == []

# --- a heading with no numbered lines under it heads no list: a preamble word read as ACROSS ("AROSE") above the real pair, another
# puzzle's "(CROSS", does not make the real pair the later one
junk = head(1344, 325, "ACROSS")
real_a, real_d = head(2196, 4358, "ACROSS"), head(2801, 4357, "DOWN")
words = page(real_a, real_d)
assert gj.position_owned([junk, real_a, real_d], words, LH, gl) == [junk, real_a, real_d]
# and a junk heading below the lists does not take the real pair's place either
assert gj.position_owned([real_a, real_d, head(2196, 9000, "ACROSS")], words, LH, gl)[:2] == [real_a, real_d]

# --- the Concise's headings stay as boxes, so a cut's right edge still stops at their column, but they head no list
both = gj.position_owned([ka, ca, kd, cd], page(ca, cd, ka, kd), LH, gl)
assert [w[:4] for w in both] == [w[:4] for w in (ka, ca, kd, cd)] and [w[4] for w in both] == [gj.CONCISE_HEADING, "Across", gj.CONCISE_HEADING, "Down"]

# --- cryptic_heads: a page with a "Cryptic clues" title is told by it alone, the layout not asked; without one it is
class Gale:
    times_heading = staticmethod(gl.times_heading)
    numbered_share = staticmethod(gl.numbered_share)
    TIMES_NUMBERED = gl.TIMES_NUMBERED

    @staticmethod
    def line_height(_words):
        return LH


ca, cd = head(110, 3730, "Across"), head(112, 5434, "Down")
ka, kd = head(3358, 3730, "Across"), head(3389, 4947, "Down")
lists = page(ca, cd, ka, kd)
untitled = gj.cryptic_heads(lambda _w, _lh: [ka, ca, kd, cd], Gale)(lists, LH)
assert [w for w in untitled if gl.times_heading(w[4])] == [ca, cd], untitled
# a Concise first on the page, the cryptic's lists after it under their own title: the title wins, nothing is dropped by position
title = [(3358 - 400, 3600, 3358 - 100, 3640, "CRYPTIC"), (3358 - 90, 3600, 3358 + 60, 3640, "CLUES")]
titled = gj.cryptic_heads(lambda _w, _lh: [ca, ka, kd, cd], Gale)(lists + title, LH)
assert set(titled) >= {ca, ka, kd, cd}, titled

# --- the stamp: a listed page without positionFix is due whatever its other stamps; a stamped, unlisted or failed one is not
gj._POSITION_NAMES = frozenset({"x.pdf"})
row = {"file": "x.pdf", "lights": 60, "clues": 60, "whole": True, "version": gj.VERSION}
assert gj.position_due(row) and not gj.read_done({**row, "maskFix": 1, "listFix": 1, "pickFix": 1, "printFix": 1})
assert not gj.position_due({**row, "positionFix": gj.POSITION_FIX})
assert not gj.position_due({**row, "file": "y.pdf"})
assert not gj.position_due({**row, "failed": "crashed: x"})
assert not gj.position_due(None)
gj._POSITION_NAMES = None
assert gj.position_names() and all(re.fullmatch(r"GALE_\w+\.pdf", n) for n in gj.position_names())  # the committed list
print("ok")
