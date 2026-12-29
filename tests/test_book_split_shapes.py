"""parse_penguin_book: the page shapes that lost whole puzzles or a setter (plain script, no pytest)."""
import sys

import _path  # puts tools/ on sys.path
import parse_penguin_book as pp
from _check import quiet_want_got_args as check, fails

CLUES = "\n".join(f"{n} A clue that runs to its count (5)" for n in range(1, 10))
PREAMBLE = ("The completed diagram will comprise nine letters and two of another; solutions must be placed\n"
            "on the indicated line, wherever they will fit, and where one line has two solutions they are\n"
            "in the order given. The use of a letter tile set is recommended to every solver of this one.\n")

check("a special's preamble and clues with no Across heading is its own puzzle", False,
      pp.is_continuation_leaf("4\n" + PREAMBLE + CLUES))
check("a page opening on a clue is the Down list run over", True, pp.is_continuation_leaf("12\n" + CLUES))

counted = "10\nPIECES OF EIGHT BY SMOKEY\n" + CLUES
uncounted = "29\nERRANTFUL DUO BY MIGUEL\nEach clue leads to two answers\n"
heading_only = "52\nWHODUNNIT BY MONK\nSolvers have to discover the sender\n"
leaves = [counted, "1\n", uncounted, "29\n", heading_only, CLUES, counted, "7\n"]
check("a title page with no counted clue is a puzzle, one whose clues follow is not counted twice",
      [2], pp.titled_puzzle_pages(leaves, [0, 5, 6], 0, len(leaves)))
check("a title page before the next titled clue page stays a puzzle", [1],
      pp.titled_puzzle_pages([counted, uncounted, counted], [0, 2], 0, 3))
check("a book that titles no puzzle gains none", [],
      pp.titled_puzzle_pages([CLUES, uncounted, CLUES], [0, 2], 0, 3))

PROSE = "\n".join(["A librarian who lives in the town, he has", "been responsible for every quick puzzle",
                   "in the paper since they were introduced,", "and has since passed a great many of them,",
                   "with his own trademark in each of them."])
codes = {}
check("a speck above the profile", "Locum", pp.section_byline("139: ae\nLocum: Geoff Adams\n" + PROSE, codes))
check("a byline on two lines", "Myops", pp.section_byline("The Wee Stinker by\nMyops\n" + PROSE, codes))

# The Herald books' Locum section page says its puzzles are quirky quicks, the line broken mid-phrase or not.
LOCUM = "Locum: Geoff Adams\n" + PROSE + "\nresponsible for every quirky quick\ncrossword in The Herald since"
check("a quick section's page is known", True, bool(pp.QUICK_SECTION_RE.search(LOCUM)))
check("broken between the two words", True, bool(pp.QUICK_SECTION_RE.search("every quirky\nquick crossword")))
check("another section's page is not", False, bool(pp.QUICK_SECTION_RE.search("Myops: John McKie\n" + PROSE)))

PAGE = "1\nACROSS\n" + CLUES + "\nDOWN\n" + CLUES
pages = ["Myops: John McKie\n" + PROSE, PAGE, "g\n", LOCUM, PAGE, "g\n", "Myops: John McKie\n" + PROSE, PAGE, "g\n"]
saved = pp.load_leaves, pp.find_puzzle_range
pp.load_leaves, pp.find_puzzle_range = lambda path: pages, lambda leaves: (0, len(leaves))
try:
    got = [(p["setter"], p.get("quick", False)) for p in pp.parse_book(None)]
finally:
    pp.load_leaves, pp.find_puzzle_range = saved
check("only the quick section's puzzles are marked", [("Myops", False), ("Locum", True), ("Myops", False)], got)

sys.exit(1 if fails else 0)
