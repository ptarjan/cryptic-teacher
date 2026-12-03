#!/usr/bin/env python3
# A Nation page that serves another puzzle's clues is refused (1615 prints
# 1616's list, 3365 prints 3364's), unless the right list is held elsewhere
# (3365's, from the PDF its page links).
#
#     python3 tests/test_nation_serves_another.py
import io
import sys

import _path  # puts tools/ on sys.path
_real_stdout, sys.stdout = sys.stdout, io.StringIO()
import fetch_nation as F
sys.stdout = _real_stdout

fails = []


def page(number, issue):  # issue: the whole sentence naming it
    return (f'<meta property="og:title" content="Puzzle No. {number}">'
            f"<article><p>{issue}\n<p>ACROSS\n"
            "<p>1 Wrong clue (3)\n<p>2 Another wrong clue (4)\n<p>DOWN\n<p>1 Down clue (3)\n"
            "<p>3 More (4)\n<p>Submit a correction")


read, why = F.read_page(page(1615, "From the January 17, 1976, issue"))
if read is not None or "serves nation-1616's clues" not in str(why):
    fails.append(f"1615 read as {read!r}, why {why!r}")
read, why = F.read_page(page(3365, "This article appears in the June 15, 2015 issue"))
if read is None:
    fails.append(f"3365 refused though its own clue list is held: {why}")
else:
    across = [lg[0] for lg in read[2]]
    down = [lg[0] for lg in read[3]]
    if across[:3] != [1, 9, 10] or down[:3] != [1, 2, 3] or "Spot vehicle" not in read[2][0][3]["clue"]:
        fails.append(f"3365 read with across {across}, down {down}, not the PDF's list")
read, why = F.read_page(page(3364, "This article appears in the June 8, 2015 issue"))
if read is None or [lg[0] for lg in read[2]] != [1, 2]:
    fails.append(f"3364 read from its page: {why}")
if fails:
    print("FAIL test_nation_serves_another:\n  " + "\n  ".join(fails))
    sys.exit(1)
print("ok test_nation_serves_another")
