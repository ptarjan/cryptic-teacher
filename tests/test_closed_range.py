#!/usr/bin/env python3
# The count-closed cut (mend_run_on_clues.closed_range): a clue ends at the one count that fills its light, and a
# clue whose count was never read ends before the capital words of a box heading. The three FT clues that held
# "JOTTER PAD", and the shapes it must leave alone.
#
#     python3 tests/test_closed_range.py
import _path  # puts tools/ on sys.path
import mend_run_on_clues as M
from _check import indented as check, fails


def cut(text, enum, cells, count_from=None, others=None):
    got = M.closed_range(text, enum, cells, count_from, others)
    return M.cutter(got[0])(text)[0] if got else text


# ftcryptic-8388 2 down: the count was never read (the grid gave it), a box heading ends the text
check("count lost, box heading", cut("Screw up many a loveless lawyer JOTTER PAD", "7", 7, "grid") == "Screw up many a loveless lawyer")
# the same words with a count that was read are not cut by the caps rule
check("caps rule needs the lost count", cut("Screw up many a loveless lawyer JOTTER PAD", "7", 7) == "Screw up many a loveless lawyer JOTTER PAD")
# ftcryptic-8202 30 across: table figures run on after the count, and stand inside the clue too
check("table after the count", cut("Close to finish, lying one in 169.64 front and one behind (3,2,3) 154.69 181.52 108.71 JOTTER PAD 127.31",
                                   None, 8) == "Close to finish, lying one in front and one behind")
# ftcryptic-8295 30 across
check("table after the count, count 8", cut("It's fresh in the sea at 108.47 Cowes (8) 118.07 169.34 113.27 JOTTER PAD 159.02",
                                            "8", 8) == "It's fresh in the sea at Cowes")
# the count's figures were lost and its brackets kept: a notice under the last clue, a neighbour's line
check("empty count, a notice after it", cut("Odd teapots end in some disarray () with names of winners next", "8", 8, "grid")
      == "Odd teapots end in some disarray")
check("nothing after it", cut("Odd teapots end in some disarray ()", "8", 8, "grid") == "Odd teapots end in some disarray ()")
check("not where the count was read", cut("Odd teapots () end in some disarray", "8", 8) == "Odd teapots () end in some disarray")
check("two empty brackets are the setter's", cut("Odd () teapots end () in some disarray", "8", 8, "grid")
      == "Odd () teapots end () in some disarray")
try:
    M.closed_range("Odd one () to end in some disarray", "8", 8, "grid")
    check("too little before it", False)
except M.Refused:
    check("too little before it", True)
# a neighbour's wrapped line after the count
check("wrapped line", cut("Strong vessel useful at parties? (3-7) for sound", "3-7", 10) == "Strong vessel useful at parties?")
# nothing follows the count: left alone
check("clean clue", M.closed_range("Strong vessel useful at parties? (3-7)", "3-7", 10) is None)
# a count that does not fill the light with text after it is refused, not cut
try:
    M.closed_range("Ten fuddled with (8) drink weave around", "7", 7)
    check("count that does not fill", False)
except M.Refused:
    check("count that does not fill", True)
# a head that stops on a word no clue ends on is refused
try:
    M.closed_range("Not where the (7) conducts its business", "7", 7)
    check("head stops mid-sentence", False)
except M.Refused:
    check("head stops mid-sentence", True)
# two counts that fill the light are a copy of another clue: not this rule's
check("two fitting counts", M.closed_range("Wild party (5) Next clue here (5)", "5", 5) is None)

# times-18456 3 down: the line ended on "arti-" and the word was read whole as well
new, at = M.whole_words("The northern city's 13 is art- artificially produced")
check("half word dropped", new == "The northern city's 13 is artificially produced")
check("half word: what stands after it moves", at[31] == 26 and len(at) == 53)
check("a hyphen that is the clue's own stays", M.whole_words("A well- known win- win for the pro- am")[0]
      == "A well- known win- win for the pro- am")

raise SystemExit(1 if fails else 0)
