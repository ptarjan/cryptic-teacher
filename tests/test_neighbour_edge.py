#!/usr/bin/env python3
"""crop_window.neighbour_edge: a window whose right edge cuts lines of another print (the Sunday Telegraph's prize-puzzle
list beside DOWN, 1998-10-11) ends at the gutter before them, where cut_edge would widen it over their far edge and read
them into the clues. A window cutting its own clue column (numbers opening in it), slivers, or lines ending on a clue's
count are left to cut_edge."""
import _path  # puts tools/ on sys.path

import crop_window as cw


def page(cut_x1, neighbour_lines, neighbour_start=1764):
    """Words (x0, y0, x1, y1, text) of an ACROSS column (985-1350) and a DOWN column (1381-1734) of numbered clues, and
    a column of other print from `neighbour_start` whose lines end at `cut_x1` (the window's edge)."""
    words = []
    for i in range(8):
        y = 4060 + 60 * i
        words.append((985, y, 1350, y + 30, f"{7 + i} When maid cut into a"))
        words.append((1020, y + 30, 1340, y + 58, "roll, out came creature"))
        words.append((1381, y, 1734, y + 30, f"{i + 1} Numb right through"))
        words.append((1412, y + 30, 1600, y + 58, "with fear"))
    for i, text in enumerate(neighbour_lines):
        y = 4065 + 55 * i
        words.append((neighbour_start, y, cut_x1, y + 28, text))
    return words


prize = ["Sailor's golden opportunity", "Two suits", "It's the gateau to beat!", "Two are hard-hearted",
         "Dotty Swiss timepiece", "Conceal oneself at refuge"]
# the page's own print: every line of the neighbour column ends exactly at the window's edge, x 2050
box = (962, 3857, 2050, 5276)
words = page(2050, prize)
edge = cw.neighbour_edge(words, box)
assert edge is not None and 1735 < edge < 1764, edge

# a window that cuts nothing
assert cw.neighbour_edge(page(2000, prize), box) is None

# the cut column's own clue numbers open in it: the Times' down column cut at its line ends (cut_edge's case)
own = [(1381, 4060 + 60 * i, 1740, 4090 + 60 * i, f"{i + 1} Numb right through") for i in range(6)]
assert cw.neighbour_edge(own + page(1740, [])[:16], (962, 3857, 1740, 5276)) is None

# lines that end on a clue's count are a clue column's
counted = [t + " (6)" for t in prize]
assert cw.neighbour_edge(page(2050, counted), box) is None

# slivers: a column's first letters at the edge
slivers = [(2030, 4065 + 55 * i, 2050, 4093 + 55 * i, "ye") for i in range(6)]
assert cw.neighbour_edge(page(2050, [])[:32] + slivers, box) is None

# no clue column left of the cut column: nothing to take the cut lines apart from
assert cw.neighbour_edge([w for w in words if w[0] >= 1764], box) is None
print("ok")
