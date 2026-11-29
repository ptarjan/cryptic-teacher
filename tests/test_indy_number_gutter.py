"""INDY_NUMBER_GUTTER: the first gutter of three print columns under a grid is cut just left of the second column's number boxes
when over_gutters() put it right of them (2004-12-21 No 5672's 5 down), and a Gale Independent 2000-05 row blank for it is due."""
import sys

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
import fix_reasons

fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += 0 if ok else 1


def lines(second, third=2158, stray=()):
    """One-word lines: number boxes at x 1418, `second`, `third` on 12 rows, then a few stray digits at x 1831."""
    out = []
    for i in range(12):
        y = 2630 + 40 * i
        out += [[(1418, y, 1440, y + 20, str(9 + i))], [(second, y, second + 15, y + 20, str(1 + i))],
                [(third, y, third + 20, y + 20, str(10 + i))]]
    out += [[(1831, 3000 + 40 * i, 1860, 3020 + 40 * i, "2%?")] for i in stray]
    return out


grid = (1418, 1902, 2138, 2577)
split = (1822, 2150, 2563)
cut = fa.indy_under_numbers(lines(1787), grid, split, 40)
check("gutter cut left of the second column's numbers", cut == (1787 - fa.INDY_UNDER_GAP, 2150, 2563))
check("a stray group of digits at the text column is ignored", fa.indy_under_numbers(lines(1787, stray=range(4)), grid, split, 40) == cut)
check("a gutter already left of the numbers is kept", fa.indy_under_numbers(lines(1830), grid, split, 40) == split)
check("unevenly pitched columns are kept", fa.indy_under_numbers(lines(1650), grid, split, 40) == split)
check("a plain two-column split is kept", fa.indy_under_numbers(lines(1787), grid, 1780, 40) == 1780)
check("no number starts keeps the split", fa.indy_under_numbers([], grid, split, 40) == split)

reason = fix_reasons.registered()["20261128_2359_indy_number_gutter"]
row = {"edition": "GaleIndependent2004UKEnglish/2004-12-21", "readAt": "2999-01-01T00:00:00+00:00", "inputs": {},
       "verdicts": [{"number": 5672, "id": "independent-5672", "lights": 29,
                     "blank": {"5-down": "no reading laid a clue on it", "19-across": "holds a clue number and text: '5 English coasta'"}}]}
real = fa.indy_three_read
fa.indy_three_read = lambda key, *a, **k: True
try:
    check("a row read after the push is not due", not reason.due(row))
    old = dict(row, readAt="2026-11-01T00:00:00+00:00")
    check("a row read before, blank down light, three columns, is due", bool(reason.due(old)) or bool(fa.specific_fix_reason(old)))
    check("a 2008 row is not due", not reason.due(dict(old, edition="GaleIndependent2008UKEnglish/2008-12-21")))
    check("a refused row is not due", not reason.due(dict(old, verdicts=[dict(old["verdicts"][0], refused="no reading parses")])))
    check("an across-only blank is not due",
          not reason.due(dict(old, verdicts=[dict(old["verdicts"][0], blank={"19-across": "no reading laid a clue on it"})])))
    fa.indy_three_read = lambda key, *a, **k: False
    check("a row whose window is not three columns is not due", not reason.due(old))
finally:
    fa.indy_three_read = real
check("reason ranked", reason.text in fa.RANKS)

if fails:
    print("test_indy_number_gutter: failed")
    sys.exit(1)
print("test_indy_number_gutter: all passed")
