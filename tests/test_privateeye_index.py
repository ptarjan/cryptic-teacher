#!/usr/bin/env python3
# Does a killed tools/privateeye_wayback.index() keep what it read, does a run naming numbers read only
# their issues' scans without dropping the rest, and is the one pairing by length found without walking
# every permutation?
#
#     python3 tests/test_privateeye_index.py
#
# Offline.
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import privateeye_wayback as pw
from _check import detailed_repr as check, fails

tmp = Path(tempfile.mkdtemp())
pw.DIR = tmp
(tmp / "ia").mkdir()
for issue in (900, 901, 1100):
    (tmp / "ia" / f"{issue}_page.txt").write_text(str(issue))
pw.readings_path = lambda: tmp / "readings.pickle"
pw.readings_version = lambda: "v"
pw.SAVE_EVERY = 0
read = []


def reading(raw, encoding="cp1252", plain=False, issue=None):
    if issue == stop:
        raise KeyboardInterrupt
    read.append(issue)
    return None


pw.read_capture = reading
stop = 901  # the last read: "1100_page" sorts before "900_page"
try:
    pw.index()
except KeyboardInterrupt:
    pass
read.clear()
stop = None
pw.index()
check("a killed run resumes at the capture it had not read", read == [901], read)
(tmp / "ia" / "900_page.txt").write_text("900 again")
(tmp / "ia" / "1100_page.txt").write_text("1100 again")
read.clear()
pw.index([1100 - pw.ISSUE_OFFSET])
check("a named number reads only the scans around its issue", read == [1100], read)
check("and keeps the readings it did not look at",
      {"900_page.txt", "901_page.txt", "1100_page.txt"} <= {k[0] for k in pw.load_readings()},
      sorted(pw.load_readings()))

check("one pairing by length", pw.only_pairing([{1, 2}, {2}]) == [1, 2], pw.only_pairing([{1, 2}, {2}]))
check("two pairings are none", pw.only_pairing([{1, 2}, {1, 2}]) is None, "")
many = [set(range(200))] * 200
check("hundreds of free numbers are refused at once", pw.only_pairing(many) is None, "")
sys.exit(1 if fails else 0)
