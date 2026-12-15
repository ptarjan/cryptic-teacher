#!/usr/bin/env python3
# ocr_clues.footer_cut ends a clue at its count when only the solution box's footer follows, and refuses a run of
# figures read into the clue at once: the old pattern split each number many ways and held a read for many minutes.
#
#     python3 tests/test_footer_cut_fast.py
import sys
import time

import _path  # puts tools/ on sys.path
import ocr_clues as oc

clue = "Sort of hair (8)"
figures = clue + " " + "1234 " * 40 + "x"
for text, want in ((clue + " WORD 23,105", clue), (clue + " 23,099 Solution to", clue), (clue + " Solutian 23,0 so", clue),
                   (clue + " 12", clue + " 12"), (clue + " and 23,105", clue + " and 23,105"), (figures, figures)):
    start = time.process_time()
    got = oc.footer_cut(text)
    if got != want or time.process_time() - start > 1:
        print(f"FAIL: {text[:60]!r} gave {got[:60]!r}")
        sys.exit(1)
print("PASS")
