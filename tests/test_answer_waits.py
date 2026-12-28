# answer_waits: which puzzles a host's page may answer, and that no page or row is read twice for one puzzle.
#
#     python3 tests/test_answer_waits.py
import datetime
import sys
from pathlib import Path

from _check import fails, plain

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import answer_waits as aw

D = datetime.date


def check(ok, name):
    plain(name, ok)


TEL = aw.LAGS["telegraph"]


def test_puzzle_days():
    # 1975-01-04 and 11 are Saturdays, 13 a Monday.
    check(aw.puzzle_days(D(1975, 1, 14), TEL) == [D(1975, 1, 13)], "a Tuesday host serves Monday alone")
    check(sorted(aw.puzzle_days(D(1975, 1, 13), TEL)) == [D(1975, 1, 4), D(1975, 1, 11), D(1975, 1, 12)],
          "a Monday host serves the two Saturdays before (+9, +2) and Sunday")
    check(sorted(aw.puzzle_days(D(1975, 1, 11), TEL)) == [D(1975, 1, 4), D(1975, 1, 10)],
          "a Saturday host serves Friday and last Saturday (+7)")


def test_short():
    check(aw.short((False, True)), "every clue, not every answer")
    check(not aw.short((True, True)) and not aw.short((False, False)) and not aw.short(None),
          "whole, clue-short and unfiled are not")


def test_unasked():
    check(aw.unasked(None, [1]), "a page never read for its solutions is owed")
    check(aw.unasked({"v": 1}, [1]), "a read from before the record is owed once")
    check(not aw.unasked({"asked": [1, 2]}, [2]), "never twice for one puzzle")
    check(aw.unasked({"asked": [1]}, [1, 3]), "a newly filed puzzle owes it again")
    check(not aw.unasked(None, []), "no puzzle, no read")


def test_owed():
    row = {"solutionsSeen": [5], "verdicts": [{"number": 5, "refused": "no reading parses"}]}
    def short(n):
        return (False, True)
    check(aw.owed(row, short), "read refused with the heading linked, filed with its clues since")
    check(not aw.owed({**row, "answersAsked": [5]}, short), "not read twice once tried with the file held")
    check(not aw.owed({**row, "solutionsSeen": []}, short), "an unlinked heading is the link's to make due")
    check(not aw.owed(row, lambda n: None) and not aw.owed(row, lambda n: (True, True)), "unfiled or whole: nothing owed")
    check(not aw.owed({**row, "verdicts": [{"number": 5, "solutionFrom": "x leaf 0"}]}, short),
          "a grid already read is the short-grid fixes' matter")
    check(aw.owed({**row, "solutionsSeen": []}, short, {5}), "a heading linked since the read, the puzzle filed since")
    check(not aw.owed(row, short, set()), "no new link, nothing owed by the link")


for name, fn in list(globals().items()):
    if name.startswith("test_"):
        fn()
sys.exit(1 if fails else 0)
