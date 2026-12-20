"""quarter_reading_order's band layouts (1933-07-14): the ACROSS list's end over the DOWN heading in the first column and over the
second column's own cut, the DOWN list starting again under it. printed_heading: a lower-case "down" ending a clue's line, and
letters spaced apart, are no heading (they stopped the headless order). Plain asserts; no OCR, no images."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa


def line(y, text, x=0):
    return (y, y + 18, x, x + 200, text)


def leads(cols):
    text = fa.column_text(cols)
    return [int(m.group(1)) for ln in text.splitlines() if (m := re.match(r"\s*(\d{1,2})(?!\d)", ln))]


# printed_heading
assert fa.printed_heading("down") is None and fa.printed_heading("across") is None
assert fa.printed_heading("A R E S S") is None and fa.printed_heading("") is None
assert fa.printed_heading("DOWN") == "DOWN" and fa.printed_heading("ACROSS") == "ACROSS"
assert fa.printed_heading("DOWN: 1") == "DOWN"

GAP = 40
col0 = [line(0, "ACROSS"), line(20, "5 a"), line(40, "10 b"), line(60, "22 c"), line(80 + GAP, "DOWN"), line(100 + GAP, "1 d"),
        line(120 + GAP, "2 e"), line(140 + GAP, "3 f")]
col1 = [line(20, "23 g", 300), line(40, "25 h", 300), line(60, "36 i", 300), line(100 + GAP, "6 j", 300), line(120 + GAP, "7 k", 300)]
col2 = [line(20, "12 l", 600), line(40, "13 m", 600)]
col3 = [line(20, "26 n", 900), line(40, "ment about 28", 900), line(60, "down", 900)]

# heading in the first column, second column cut at its height: ACROSS runs through both columns, then DOWN
assert leads([col0, col1, col2, col3]) == [5, 10, 22, 23, 25, 36, 1, 2, 3, 6, 7, 12, 13, 26]
fa.QUARTER_FIRST_DOWN = False
try:
    assert leads([col0, col1, col2, col3]) == [5, 10, 22, 1, 2, 3, 23, 25, 36, 6, 7, 12, 13, 26]  # the column order, as before
finally:
    fa.QUARTER_FIRST_DOWN = True

# a heading in the first column with the second column all DOWN (numbers carry on, no restart) stays as printed
col1_down = [line(20, "4 g", 300), line(40, "5 h", 300), line(100 + GAP, "6 j", 300), line(120 + GAP, "7 k", 300)]
plain = [col0, col1_down, col2, col3]
assert fa.quarter_reading_order(plain) is plain

# the stray lower-case "down" no longer hides the headless order
headless = [[ln for ln in col0 if ln[4] not in ("ACROSS", "DOWN")], col1, col2, col3]
assert fa.quarter_reading_order(headless) is not headless
assert leads(headless)[:6] == [5, 10, 22, 23, 25, 36]

# B: the cut is the widest white space a heading's row can be, not a notice's gap at the column's foot (1933-03-31)
foot0 = [*col0[:4], line(60 + GAP, "1 d"), line(80 + GAP, "2 e"), line(100 + GAP, "3 f"), line(260, "notice 1")]
foot0 = [ln for ln in foot0 if ln[4] != "DOWN"]
foot1 = [*col1[:3], line(60 + GAP, "6 j", 300), line(80 + GAP, "7 k", 300), line(260, "notice 3", 300)]
body = [line(20, "12 l", 600), line(40, "13 m", 600)]
page = [foot0, foot1, body, col3]
fa.QUARTER_HEADING_GAP = False
try:
    assert fa.quarter_headless_order(page) is page  # the old cut: the notice's gap, one line under it, no cut
finally:
    fa.QUARTER_HEADING_GAP = True
assert len(fa.quarter_headless_order(page)) == 6

# the reread reason: a listed edition read before the fix, its verdicts blank and incomplete; never a whole or unlisted page
import importlib.util
spec = importlib.util.spec_from_file_location("qb", Path(__file__).resolve().parent.parent / "tools" / "reasons" / "20261231_2359_zzzzzzz_quarter_bands.py")
qb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qb)
listed = sorted(qb.PAGES)[0]
row = {"edition": listed, "readAt": "2026-12-01T00:00:00+00:00", "verdicts": [{"number": 1, "complete": False, "blank": {"3-down": "no reading laid a clue on it"}}]}
assert qb.due(row)
assert not qb.due({**row, "edition": "GaleTelegraph1933UKEnglish/1900-01-01"})
assert not qb.due({**row, "verdicts": [{"number": 1, "complete": True, "blank": {}}]})
assert not qb.due({**row, "readAt": "2026-12-21T00:00:00+00:00"})
assert not qb.due({"edition": listed})
print("ok")
