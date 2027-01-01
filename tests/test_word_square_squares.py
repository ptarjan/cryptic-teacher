#!/usr/bin/env python3
# The letters in the numbered squares form a word square (Listener 1628): one unclued light over them, row by row.
import _path  # puts tools/ on sys.path
import sys

import ring_lights
from _check import fails, quiet as check

labels = [[""] * 5 for _ in range(5)]
for n, (x, y) in enumerate([(1, 1), (3, 1), (1, 3), (3, 3)], 1):
    labels[y][x] = str(n)
page = {"preamble": "The letters in the squares form a 2 x 2 word square.", "squareLabels": labels}
light = ring_lights.word_square(page)
check("the numbered squares in number order",
      light and [(c["x"], c["y"]) for c in light["cells"]] == [(1, 1), (3, 1), (1, 3), (3, 3)])
for said in ("The letters in the squares form a 6 x 6 word square.", "The four corner letters form a word.",
             "The letters in the squares form a 2 x 3 word rectangle."):
    check(f"none: {said}", ring_lights.word_square({**page, "preamble": said}) is None)

phrase = "The letters in the twenty-four peripheral hexagons can be arranged as RED MASSACRE AT SEATTLE GAOL. Punctuation"
check("the perimeter's phrase", ring_lights.said(phrase, {"sidesSpell": 24}) == {"sidesSpell": "RED MASSACRE AT SEATTLE GAOL"})
check("not for another number of squares", ring_lights.said(phrase, {"sidesSpell": 20}) == {})

sys.exit(1 if fails else 0)
