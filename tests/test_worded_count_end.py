# A count kept in the clue's words, "(6, two words)", is no word after a closing definition (listener-3893).
import _path  # puts tools/ on sys.path

import apply_solution
from _check import want_got_args as check, fails


def at_end(text, d):
    return apply_solution._at_an_end(text, d, [text.index(d)], "SEAAPE")


check("a definition before (6, two words) is at the end", True,
      at_end("Ocean ape swimming a big fish (6, two words)", "a big fish"))
check("and before (11, 2 words)", True, at_end("Gun for an angry dog weapon (11, 2 words)", "weapon"))
check("a mid-clue one is still refused", False,
      at_end("Ocean a big fish swimming madly here (6, two words)", "a big fish"))

raise SystemExit(1 if fails else 0)
