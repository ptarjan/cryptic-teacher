#!/usr/bin/env python3
"""fa.gap_rows / fa.joined_cut / fa.joined_boxes (JOINED_GAPS): a recogniser's box across a gutter where the word-level reading
shows white is cut there, its text at the same share of its width. Pure words (1943-06-11's top lines). Plain script.

    python3 tests/test_joined_gaps.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa

BAD = 0


def check(name, got, want):
    global BAD
    if got != want:
        BAD += 1
        print(f"FAIL {name}: got {got!r}, want {want!r}", file=sys.stderr)


gutter = 4238
box = (3877, 4817, 4593, 4845, "10 Injury that did notgo,like the hay crop (three")
# the word-level reading: words stop at 4232 and the next starts at 4259, 27 px of white against a 20 px line
words = [(3883, 4824, 3909, 4843, "10"), (3918, 4824, 4005, 4844, "Injury"), (4019, 4822, 4076, 4841, "that"),
         (4088, 4821, 4132, 4841, "did"), (4144, 4823, 4192, 4841, "not"), (4218, 4826, 4232, 4841, "go"),
         (4259, 4820, 4276, 4840, "like"), (4290, 4820, 4330, 4840, "the")]
gaps = fa.gap_rows(words, [gutter])
check("gap row found", len(gaps), 1)
check("box shown joined", fa.joined_boxes([box], words), [box])
got = fa.joined_cut([box], gaps, [gutter], 20)
check("two halves", len(got), 2)
check("left half ends at gutter", (got[0][2], got[1][0]), (gutter - 1, gutter))
check("texts cover the box", (got[0][4] + " " + got[1][4]).replace(" ", ""), box[4].replace(" ", ""))
# No white in the word-level row (a notice set across both columns): the box stays whole.
run = words[:6] + [(4236, 4820, 4276, 4840, "like"), (4280, 4820, 4330, 4840, "the")]
check("running words, no gap", fa.gap_rows(run, [gutter]), ())
check("running words, box whole", fa.joined_cut([box], fa.gap_rows(run, [gutter]), [gutter], 20), [box])
# A row with no word-level evidence is left alone.
check("no evidence", fa.joined_cut([box], (), [gutter], 20), [box])
sys.exit(1 if BAD else 0)
