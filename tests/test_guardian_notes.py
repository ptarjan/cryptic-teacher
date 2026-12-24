#!/usr/bin/env python3
# Does tools/guardian_notes.py find the note a Guardian issue prints under a puzzle's heading, in the OCR text of
# the two issues it was first missed in, and hold a newly filed puzzle carrying one, but no other?
#
#     python3 tests/test_guardian_notes.py
import sys

import _path  # puts tools/ on sys.path
import guardian_notes as g

fails = 0


def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        fails += 1
        print(f"FAIL {what}: expected {want!r}, got {got!r}")


# TheGuardian1985UKEnglish, May 11 1985 and Jun 01 1985, _djvu.txt around each heading.
CUSTOS = """miles  south  of  Stafford.


THE  GUARDIAN  PRIZE
PUZZLE  17,233


GUSTOS

\u201cNOTICE  TO  QUIT"

EVERY  across  answer  must  lose  the  same  pair  of  Jetters  before
entry  in  the  diagram.  Each  across  clue  comprises  a definition  of
the  answer  (with  the  number  of  letters  in  brackets)  and  an
indication  of  the  zmiltilatedTorm  to  be  entered.  Down  clues  and
answers  are  normal


\u25a0A  \u00a320  cash  prize  will  be  awarded  to  the  sender  oflhe  first  correct
solution  opened,  and  three  book  tokens,  each  of  \u00a310.  for  the  next
"""
ARAUCARIA = """sea.  I


THE  GUARDIAN  PRIZE
PUZZLE  17,251


ARAUCARIA


R.\\CH  down  solution  contains  a  different  little  something  taken
firom  a  rose,  which  is  ignored  in  the  subordinate  part  ofthe  clue.


A  \u00a320  cash  prize  will  be  awarded  to  the  sender  ofthe  first  correct
solution  opened.
"""
PLAIN = """GUARDIAN CROSSWORD 12,958


AUDREUS


ACROSS
1. A clue (5).
"""

custos = g.note_block(CUSTOS, 17233)
check("17233's note is found under its title, short of the prize notice", (1, True, True),
      (len(custos), custos[0].startswith("EVERY across answer must lose"), custos[0].endswith("answers are normal")))
check("17251's note is found, the setter and prize notice left out",
      ["R.\\CH down solution contains a different little something taken firom a rose, which is ignored in the "
       "subordinate part ofthe clue."], g.note_block(ARAUCARIA, 17251))
check("a puzzle with no note", [], g.note_block(PLAIN, 12958))
check("a number the issue does not head", None, g.note_block(PLAIN, 12959))
check("the prize notice's mention of a number is not its heading", None,
      g.note_block("Send your entry to Guardian Crossword No 17,233. The", 17233))

URL = "https://archive.org/details/TheGuardian1985UKEnglish/May%2011%201985%2C%20UK/page/n29/mode/1up"
g.issue_text = lambda url, **kw: CUSTOS
puzzle = {"id": "cryptic-17233", "number": 17233, "source": {"url": URL}}
g.hold(puzzle)
check("a filed puzzle carrying a note waits for it", True, puzzle.get("awaitsPreamble"))
g.issue_text = lambda url, **kw: PLAIN
puzzle = {"id": "cryptic-12958", "number": 12958, "source": {"url": URL}}
g.hold(puzzle)
check("one with no note does not", None, puzzle.get("awaitsPreamble"))

sys.exit(1 if fails else 0)
