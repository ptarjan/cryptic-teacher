"""PICK_FIX of tools/gale_jumbo_read.py: the cryptic's lists are chosen from a Times Jumbo page that prints the Times2
Concise's as well (plain script, no OCR, pure functions on words and lines). Layout of timesjumbo-530's page: a "Cryptic clues"
title whose ACROSS / DOWN headings the OCR lost, and under a "T2 clues" title the only headings that survived."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import gale_jumbo_read as gj

LONG = "Presentable girl going to clubs picked up and assaulted"
SHORT = "Dusk drink"


def lines(first, last, text, y=0):
    return [(y + i * 40, y + i * 40 + 30, 50, 500, f"{n} {text} ({n % 9 + 3})") for i, n in enumerate(range(first, last + 1))]


def word(x, y, text):
    return (x, y, x + 120, y + 40, text)


# --- cryptic_pair: runs paired A1 D1 A2 D2, the pair with the longer clues is the cryptic's, in whatever order the page sets them
cryptic_a, cryptic_d = lines(1, 56, LONG), lines(1, 51, LONG, 3000)
concise_a, concise_d = lines(1, 56, SHORT, 6000), lines(1, 51, SHORT, 9000)
got = gj.cryptic_pair(cryptic_a, cryptic_d + concise_a + concise_d)
assert got == [cryptic_a, cryptic_d], [len(g) for g in got]
got = gj.cryptic_pair(concise_a, concise_d + cryptic_a + cryptic_d)
assert got == [cryptic_a, cryptic_d], [len(g) for g in got]
# no threshold: the pair is whichever runs longer, however alike the two sets are
longer = lines(1, 30, LONG + " again and again", 5000)
assert gj.cryptic_pair(lines(1, 30, LONG), lines(1, 30, LONG, 2000) + longer + lines(1, 30, LONG + " once more and again", 7000)) \
    == [longer, lines(1, 30, LONG + " once more and again", 7000)]
# one set (an ACROSS and a DOWN), a lone Concise run, or an ACROSS that is itself two runs: left to the per-direction cut
assert gj.cryptic_pair(cryptic_a, cryptic_d) is None
assert gj.cryptic_pair(cryptic_a, cryptic_d + concise_a) is None
assert gj.cryptic_pair(cryptic_a + concise_a, cryptic_d + concise_d + concise_a) is None

# the wrapper uses it, and falls back to cryptic_lines where the runs do not pair
wrapped = gj.cryptic_columns(lambda words: [cryptic_a, cryptic_d + concise_a + concise_d])
assert wrapped(None) == [cryptic_a, cryptic_d]
fallback = gj.cryptic_columns(lambda words: [cryptic_a, cryptic_d + concise_a])
assert fallback(None) == [cryptic_a, cryptic_d]

# --- concise_owned: the headings under a "T2 clues" title are the Concise's; the cryptic title's own are kept
words = [word(79, 3583, "T2"), word(210, 3583, "CLUES"), word(84, 1066, "CRYPTIC"), word(260, 1066, "CLUES")]
across_t2, down_t2 = word(46, 3659, "ACROSS"), word(1512, 3663, "DOWN")
assert gj.concise_owned([across_t2, down_t2], words, 40) == []
under_cryptic = [word(84, 1120, "ACROSS"), word(800, 1120, "DOWN")]
assert gj.concise_owned(under_cryptic + [across_t2, down_t2], words, 40) == under_cryptic
# a page with no Concise title is left as read
assert gj.concise_owned([across_t2, down_t2], words[2:], 40) == [across_t2, down_t2]
# side by side, each title's headings are its own (by the title nearest to their left)
side = [word(79, 1066, "CRYPTIC"), word(260, 1066, "CLUES"), word(1500, 1066, "T2"), word(1620, 1066, "CLUES")]
mine = [word(79, 1120, "ACROSS"), word(800, 1120, "DOWN")]
theirs = [word(1500, 1120, "ACROSS"), word(2200, 1120, "DOWN")]
assert gj.concise_owned(mine + theirs, side, 40) == mine


# --- cryptic_heads: a "Cryptic clues" title with no headings near it gets them supplied, the Concise's far below not counting
class Gale:
    @staticmethod
    def line_height(_words):
        return 40

    @staticmethod
    def times_heading(text):
        return text if text in ("ACROSS", "DOWN") else None


heads = gj.cryptic_heads(lambda _w, _lh: [across_t2, down_t2], Gale)(words, 40)
supplied = [h for h in heads if h[1] < 2000]
assert sorted(h[4] for h in supplied) == ["ACROSS", "DOWN"], heads
assert all(h not in heads for h in (across_t2, down_t2))
# with its own headings present nothing is supplied
own = gj.cryptic_heads(lambda _w, _lh: under_cryptic, Gale)(words, 40)
assert own == under_cryptic, own

# --- the stamp: a listed page without pickFix is due whatever its other stamps, a stamped or unlisted one is not
gj._PICK_NAMES = frozenset({"x.pdf"})
row = {"file": "x.pdf", "lights": 60, "clues": 61, "listFix": gj.LIST_FIX, "maskFix": gj.MASK_FIX, "version": gj.VERSION}
assert gj.pick_due(row)
assert not gj.pick_due({**row, "pickFix": gj.PICK_FIX})
assert not gj.pick_due({**row, "file": "y.pdf"})
assert not gj.pick_due({**row, "failed": "crashed: x"})
gj._PICK_NAMES = None
assert "GALE_IF0502880533.pdf" in gj.pick_names()
print("ok")
