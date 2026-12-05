"""ios_barred.confirmed_bars: a bar-less mirror pair is a bar when the clues at both its sides print the cut lengths (865, 135)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import ios_barred as ib

# Beelzebub 865's bars with the pair (3, 5, "r") / (8, 5, "r") left out: 13 across runs 7 cells, 27 across 7.
ROWS = ["..b...br..b.", "..brrr....b.", "..b.......b.", "..b...r++rr.", "+rr+rr..b...", "...b..rrb...",
        "...+r...b..b", "...bbrrrr+r.", "r+rrr....b..", ".b.......b..", ".b...+rr.b..", "...r........"]
found = {"rows": ROWS, "thin": 1.0, "sides": {}}
bars = {min(s, ib.mirror_of(s)) for s in ib.sides_of(ROWS)}


def lay(chosen):
    return ib.rows_of({s for p in chosen for s in (p, ib.mirror_of(p))})


def check(counts, want):
    wanted = [(frozenset([n]), d, ln) for (n, d), ln in counts.items()]
    got = ib.confirmed_bars(found, bars, wanted, lay, ib.agreement(lay(bars), wanted))
    assert (min((3, 5, "r"), ib.mirror_of((3, 5, "r"))) in got) == want, (counts, sorted(got - bars))


check({(13, "across"): 6, (27, "across"): 6}, True)    # both mirror clues print the cut: a bar
check({(13, "across"): 6, (27, "across"): 7}, False)   # one clue alone (a misread count): none
check({(13, "across"): 7, (27, "across"): 7}, False)   # the print agrees with the grid: none
print("ok")
