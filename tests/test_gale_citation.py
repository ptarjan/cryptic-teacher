#!/usr/bin/env python3
"""Gale citations as puzzle numbers (tools/gale_citation.py): parsing, and vouching by the neighbouring issues. Plain script.

    python3 tests/test_gale_citation.py
"""
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import gale_citation as g

BAD = 0


def check(name, got, want):
    global BAD
    if got != want:
        BAD += 1
        print(f"FAIL {name}: got {got!r}, want {want!r}", file=sys.stderr)


# --- parsing, the forms the 1925-69 Telegraph and the FT cite ---
for text, want in (
        ("No. 10,386 across", 10386), ("No. 7559 across", 7559), ("Prize Crossword No. 4,912", 4912),
        ("Crossword Puzzle No. 2,341", 2341), ("Daily Telegraph Crossword Puzzle No. 3,616", 3616),
        ("Today's Crossword Puzzle. No. 1,022", 1022), ("Today's Crossword Puzzle No. 716", 716),
        ("F. T. Crossword Puzzle No. 1,206", 1206), ("F. T. Crossword Puzzle No. 61", 61),
        ("F. T. Crossword Puzzie No. 1.351", 1351),            # a comma read as a point, a letter misread
        # no number, or no crossword page, or another puzzle
        ("Today's Crossword Puzzle", None), ("The Independent Crossword", None), ("The First Crossword", None),
        ("F. T. Crossword Puzzle No. 1,71", None),             # a digit lost: no thousands group
        ("Financial Crossword", None), ("Quick Crossword No. 4,100", None), ("No. 10 Downing Street", None),
        ("Crossword Puzzle No. 1,000 and Crossword Puzzle No. 1,001", None), ("", None), (None, None)):
    check(f"parse {text!r}", g.parse(text), want)

# --- of_rows: the number of a page with a grid; a page with none cites no puzzle ---
check("rows", g.of_rows([{"cited": "No. 5,478 across", "grid": True}]), (5478, True))
check("rows of another puzzle", g.of_rows([{"cited": "Financial Crossword", "grid": True}]), (None, False))
check("rows no grid", g.of_rows([{"cited": "The First Crossword", "grid": False}]), (None, False))
check("rows grid false number", g.of_rows([{"cited": "No. 5,478 across", "grid": False}]), (None, False))
check("rows disagree", g.of_rows([{"cited": "No. 5,478 across", "grid": True}, {"cited": "No. 5,479 across", "grid": True}]),
      (None, True))

# --- vouching: a run of issues, one number an issue, Monday to Saturday ---
MON = datetime.date(1937, 5, 17)  # a Monday


def run(first_day, first_number, days):
    """[(day, number)] of `days` issues from `first_day` (Monday to Saturday), numbered on from `first_number`."""
    out, day, n = [], first_day, first_number
    while len(out) < days:
        if day.weekday() != 6:
            out.append((day, n))
            n += 1
        day += datetime.timedelta(days=1)
    return out


issues = run(MON, 3616, 12)
day, number = issues[5]  # Saturday 1937-05-22, No 3,621
near = [x for x in issues if x[0] != day]
check("pinned", g.pinned(day, near), number)
check("vouched", g.vouched(number, day, near), True)
check("misread digit not vouched", g.vouched(number + 200, day, near), False)
check("friday prize number not vouched", g.vouched(number - 5, day, near), False)
check("settled pins over a misread citation", g.settled(day, number + 200, near), (number, "pinned"))
check("settled with no citation", g.settled(day, None, near), (number, "pinned"))
# neighbours on one side only: vouched, not pinned
before = [x for x in issues if x[0] < day]
check("one side pinned", g.pinned(day, before), None)
check("one side vouched", g.settled(day, number, before), (number, "vouched"))
check("one side no citation", g.settled(day, None, before), (None, "no number"))
check("too few neighbours", g.settled(day, number, before[-1:]), (None, "unvouched"))
# a closed day (Christmas Day, no issue) between the neighbours and the page: the citation is one under the count, still vouched
gap = [(d, n - (1 if d > issues[3][0] else 0)) for d, n in issues]
day2, number2 = gap[5]
near2 = [x for x in gap if x[0] != day2]
check("closed day vouched", g.vouched(number2, day2, near2), True)
# the trust table: only papers whose citations measured at least TRUST_MIN
for key, (agree, of) in g.TRUST.items():
    check(f"trust {key}", agree >= g.TRUST_MIN * of, True)
check("independent untrusted", "galeindependent" in g.TRUST, False)

# --- cited_stale: a scan that titled nothing and was not looked over is due once, its page read yet or not ---
import file_archive_org_puzzles as fa  # noqa: E402

fa.current_keys = lambda paper: ("k",)
fa.cited_paper = lambda paper: True
fa.page_citation = lambda d: (10521, True)
row = {"edition": "GaleTelegraph1959UKEnglish/1959-09-17", "scanKey": "k", "scan": {"puzzles": [], "solutions": [], "wholeUntitled": True}}
check("unread page rescanned first", fa.cited_stale(row), True)
check("read page rescanned", fa.cited_stale({**row, "inputs": "x", "verdicts": []}), True)
check("looked over once", fa.cited_stale({**row, "scan": {**row["scan"], fa.CITED_READ: True}}), False)
check("no scan", fa.cited_stale({k: v for k, v in row.items() if k != "scan"}), False)

print(f"gale citation check FAILED: {BAD}" if BAD else "gale citation check: all cases pass")
sys.exit(1 if BAD else 0)
