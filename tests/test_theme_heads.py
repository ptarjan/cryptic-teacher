# tools/theme_heads.py: a heading that names a light with no clue, believed only where the headings name all such lights.
import sys

import _path  # puts tools/ on sys.path
import theme_heads
from _check import plain as check, fails

CELLS = {"1-across": 5, "1-down": 4, "2-down": 3, "4-across": 6, "4-down": 7}
GROUPS = [("THEME-WORD 1: 1 (5)r", ["1-down"]), ("THEME-WORD 2: 4D (7, two words)", ["4-across", "2-down"])]
SPOKEN = {"1-down", "2-down", "4-across"}
named = lambda groups=GROUPS, cells=CELLS, spoken=SPOKEN: theme_heads.named(groups, cells, spoken)

check("the lights the headings name", named() == {"1-across": 0, "4-down": 1})
check("a light with no clue that no heading names", named(spoken=SPOKEN - {"2-down"}) == {})
check("a heading at a light that has its clue", named(spoken=SPOKEN | {"4-down"}) == {})
check("a count that is not the light's", named(cells={**CELLS, "4-down": 8}) == {})
check("a number with both its lights bare wants its way printed", named(spoken=SPOKEN - {"1-down"}) == {})
check("a heading of another form", named([*GROUPS, ("Down", ["2-down"])]) == {})
check("headings out of their order", named(GROUPS[::-1]) == {})
check("plain lists", named([("Across", ["4-across"]), ("Down", ["1-down", "2-down"])]) == {})
check("each light under the heading that names it",
      theme_heads.listed(GROUPS, named()) ==
      [("THEME-WORD 1: 1 (5)r", ["1-across", "1-down"]), ("THEME-WORD 2: 4D (7, two words)", ["4-down", "4-across", "2-down"])])
sys.exit(1 if fails else 0)
