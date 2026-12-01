#!/usr/bin/env python3
# Does a clue laid on two lights go to the one light the readings' list order gives it (ORDER_PLACED)?
#
#     python3 tests/test_order_placed.py
import os
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
import _path  # noqa: F401  puts tools/ on sys.path
import file_archive_org_puzzles as fa
import ocr_clues

TEXT = "Cut the old servant short in the garden"


def parse(t):
    # the fake reading's list: "n text" lines in the down direction
    out = []
    for line in t.splitlines():
        n, _, rest = line.partition(" ")
        out.append({"tokens": [{int(n)}], "text": rest, "see": None, "enums": {"5"}})
    return {"down": out}, None


read = {"ch": f"6 Something else entirely here\n1 {TEXT}\n8 Another clue after it",
        "en5": f"6 Something else entirely here\n7 {TEXT}\n8 Another clue after it"}
laid = {"1-down": (TEXT, "5", None), "7-down": (TEXT, "5", None)}
assert fa.order_placed(read, laid, set(), parse) == {"7-down"}, fa.order_placed(read, laid, set(), parse)
assert fa.order_placed({"ch": read["ch"]}, laid, set(), parse) == set()  # one reader is no vote
assert fa.order_placed(read, laid, {"1-down"}, parse) == set()  # the count fit settles it
_, blank = ocr_clues.one_light_each(laid, {}, {"7-down"})
assert list(blank) == ["1-down"], blank
print("ok")
