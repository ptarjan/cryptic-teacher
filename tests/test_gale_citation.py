#!/usr/bin/env python3
"""Gale citations as puzzle numbers (tools/gale_citation.py): parsing, and vouching by the neighbouring issues. Plain script.

    python3 tests/test_gale_citation.py
"""
import datetime
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa
import gale_citation as g
from _check import quiet_got_want_stderr as check, fails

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

# --- a daily Telegraph citation that is wholly "No. N": its number only when it is the date's (the matcher's own fit) ---
DAY = datetime.date(1954, 1, 4)
check("bare fits", g.parse("No. 8773", DAY), 8773)
check("bare with comma", g.parse("No. 4,428", datetime.date(1939, 12, 28)), 4428)
check("bare misfit", g.parse("No. 10", DAY), None)
check("bare far off", g.parse("No. 8,900", DAY), None)
check("bare with no date", g.parse("No. 8773"), None)
ROW = {"cited": "No. 8773", "grid": True, "prod": "TGRH", "date": "1954-01-04"}
check("bare row", g.of_rows([ROW]), (8773, True))
check("bare row misfit", g.of_rows([{**ROW, "cited": "No. 87"}]), (None, True))
check("bare row of another paper", g.of_rows([{**ROW, "prod": "FTHA"}]), (None, True))
check("bare row of a Sunday", g.of_rows([{**ROW, "date": "1954-01-03"}]), (None, True))
check("bare row names a puzzle", g.names_no_puzzle([{**ROW, "grid": False}]), False)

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
fa.current_keys = lambda paper: ("k",)
fa.cited_paper = lambda paper: True
fa.page_citation = lambda d: (10521, True)
row = {"edition": "GaleTelegraph1959UKEnglish/1959-09-17", "scanKey": "k", "scan": {"puzzles": [], "solutions": [], "wholeUntitled": True}}
check("unread page rescanned first", fa.cited_stale(row), True)
check("read page rescanned", fa.cited_stale({**row, "inputs": "x", "verdicts": []}), True)
check("looked over once", fa.cited_stale({**row, "scan": {**row["scan"], fa.CITED_READ: True}}), False)
check("no scan", fa.cited_stale({k: v for k, v in row.items() if k != "scan"}), False)

# --- bracketed: the filed puzzles either side count an untitled issue exactly (BRACKET_TITLE) ---
D = datetime.date
run = [D(2998, 3, 3) + datetime.timedelta(days=i) for i in range(40) if (D(2998, 3, 3) + datetime.timedelta(days=i)).weekday() != 6]
nums = {d: 7000 + i for i, d in enumerate(run)}          # one number an issue, Monday to Saturday
target = run[17]
rest = sorted((d, n) for d, n in nums.items() if d != target)
check("bracketed", g.bracketed(target, rest, run), nums[target])
check("settled brackets with no citation", g.settled(target, None, [], rest, run), (nums[target], "bracketed"))
check("settled citation agreeing", g.settled(target, nums[target], [], rest, run), (nums[target], "bracketed"))
check("settled citation contradicting", g.settled(target, nums[target] + 1, [], rest, run), (None, "contradicted"))
check("settled without a series", g.settled(target, None, []), (None, "no number"))
# a number skipped between the neighbours (the issues held count one short), or an issue not held: no count
skipped = [(d, n + (1 if d > target else 0)) for d, n in rest]
check("skipped number", g.bracketed(target, skipped, run), None)
check("issue not held among the neighbours", g.bracketed(target, rest, [d for d in run if d != run[19]]), None)
check("page not an issue held", g.bracketed(target, rest, [d for d in run if d != target]), None)
# one misfiled neighbour (a number one off) is a pair that does not count: no number, not a wrong one
misfiled = [(d, n + (1 if d == run[16] else 0)) for d, n in rest]
check("misfiled neighbour", g.bracketed(target, misfiled, run), None)
# one filed puzzle on a side is not a bracket (BRACKET_EACH_SIDE)
check("one each side", g.bracketed(target, [x for x in rest if x[0] in (run[16], run[18])], run), None)
check("day filed already", g.bracketed(target, sorted(nums.items()), run), None)
# a weekly (one issue a week) counts its own days
weeks = [D(2998, 3, 1) + datetime.timedelta(days=7 * i) for i in range(12)]
wk = {d: 500 + i for i, d in enumerate(weeks)}
check("weekly", g.bracketed(weeks[6], sorted((d, n) for d, n in wk.items() if d != weeks[6]), weeks), wk[weeks[6]])
check("rows with a grid", g.grid_rows([{"cited": "Crossword", "grid": True}, {"cited": "Quick Crossword", "grid": True}, {"grid": False}]), 1)

# --- bracket_stale: due once where the count numbers the page, not where it does not or where it was looked over ---
fa.page_citation = lambda d: (None, True)
fa.page_grid_rows = lambda d: 1
fa.cited_paper = lambda paper: False
fa.series_issues = lambda paper: (rest, run)
fa.paper_of = lambda rel: fa.GALE_TELEGRAPH
fa.current_keys = lambda paper: ("k",)
brow = {"edition": f"GaleTelegraph2998UKEnglish/{target.isoformat()}", "scanKey": "k",
        "scan": {"puzzles": [], "solutions": [], "wholeUntitled": True, fa.CITED_READ: True}}
check("bracket due though cited-looked", fa.bracket_stale(brow), True)
check("bracket looked over", fa.bracket_stale({**brow, "scan": {**brow["scan"], fa.BRACKET_READ: True}}), False)
check("bracket page read to a verdict", fa.bracket_stale({**brow, "verdicts": [{"number": 1}]}), False)
check("bracket not an issue", fa.bracket_stale({**brow, "edition": "GaleTelegraph2998UKEnglish/2998-04-30"}), False)
fa.page_grid_rows = lambda d: 2
check("two crosswords on the page", fa.bracket_stale(brow), False)

# --- cited_solutions: a solution heading's number, printed when read clean, else the issue the heading is of ---
one = datetime.timedelta(days=1)
tue = D(2998, 8, 11)
while tue.weekday() != 1:
    tue += one
mon = tue - one
fa.cited_neighbours = lambda d, day, paper: [(mon, 10488), (mon - 9 * one, 10481)]
check("evidence: the issue before", fa.cited_evidence_number(None, tue, None, 10489, False), 10488)
check("evidence: a prize heading's Saturday nine days back", fa.cited_evidence_number(None, mon, None, 10488, True), 10481)
check("evidence: not a lag of the page's number", fa.cited_evidence_number(None, tue, None, 10520, False), None)
check("evidence: pinned by the issues round it", fa.cited_evidence_number(None, tue + 2 * one, None, 10491, False), 10490)
check("heading read clean", fa.cited_heading_number(["SOLUTION No. 10,482"], 10482, 10483), 10482)
check("heading clean beats the issue before", fa.cited_heading_number(["SOLUTION COMPETITION OF AUG. 1-No. 10,481"], 10487, 10488), 10481)
check("heading torn: the issue before", fa.cited_heading_number(["SOLUTION NO. 10.435", "SOLTN0..688"], 10488, 10489), 10488)
check("heading with no figures: the issue before", fa.cited_heading_number(["SOLUTION NO."], 10506, 10507), 10506)
check("two readers read two lags clean", fa.cited_heading_number(["SOLUTION 10,482", "SOLUTION 10,477"], 10482, 10483), None)
check("no evidence, figures torn past repair", fa.cited_heading_number(["SOLUTION 12.935"], None, 10489), None)
check("no evidence, repairable", fa.cited_heading_number(["SOLUTION EO.16.484"], None, 10485), 10484)
check("solution word", [fa.cited_solution_word(w) for w in ("SOLUT10N", "BOlition", "SOLUTIONNo.10.501", "resolution.", "yesterday's")],
      [True, True, True, False, False])
crow = {"edition": "GaleTelegraph2998UKEnglish/2998-08-11", "scanKey": "k", "scan": {
    "puzzles": [{"number": 10489, "titleReadBy": ["cited"]}], "solutions": [], fa.CITED_READ: True}}
check("cited solutions due", fa.cited_sols_stale(crow), True)
check("cited solutions looked over", fa.cited_sols_stale({**crow, "scan": {**crow["scan"], fa.CITED_SOLS_READ: True}}), False)
check("cited solutions held", fa.cited_sols_stale({**crow, "scan": {**crow["scan"], "solutions": [{"number": 10488}]}}), False)
check("cited solutions answers laid", fa.cited_sols_stale({**crow, "verdicts": [{"answers": 18}]}), False)
check("cited solutions read, none laid", fa.cited_sols_stale({**crow, "verdicts": [{"number": 10489}]}), True)
check("cited solutions not cited-titled", fa.cited_sols_stale({**crow, "scan": {"puzzles": [{"number": 1, "titleReadBy": ["ch"]}], "solutions": []}}), False)

# --- the FT Saturday's page prints the Polymath beside the cryptic: its title heads its own block, never the cited number's ---
check("bare title agrees", fa.cited_headings([[(100, 100, 400, 130, "CROSSWORD 13,O31 SET BY MUDD")]], 13031), [((100, 100, 400, 130), "title", True)])
check("bare title, words run together", [a for _, _, a in fa.cited_headings([[(100, 100, 400, 130, "CROSSWORD13,O6O SET BYCINCINNUS")]], 13060)], [True])
check("winners line is no title", [a for _, _, a in fa.cited_headings([[(100, 100, 400, 130, "Crossword 13,019: M Baylor")]], 13031)], [False])
check("prize form line is no title", [a for _, _, a in fa.cited_headings([[(100, 100, 500, 130, "marked Crossword 13,031 on the enve-")]], 13031)], [False])
check("another number's title does not agree", [a for _, _, a in fa.cited_headings([[(100, 100, 400, 130, "CROSSWORD 13,082 SET BY MUDD")]], 13031)], [False])
polymath = [(255, 2695, 910, 2736, "POLYMATH493 SET BY FALCON")]
check("polymath title", fa.other_series_titles([polymath, [(2109, 2687, 2821, 2739, "CROSSWORD 13,O31 SET BY MUDD")]]),
      [((255, 2695, 910, 2736), "polymath")])
check("polymath winners are no title", fa.other_series_titles([[(250, 4936, 780, 4980, "Polymath 491: L. Menzel, Karlsruhe. Germany")]]), [])
page = types.SimpleNamespace(width=3379, height=5217)
mine, theirs = (2524, 2784, 3198, 3450), (613, 2785, 1333, 3505)
check("the block under its title is the polymath's",
      fa.other_headed([theirs, mine], fa.other_series_titles([polymath]), lambda g: fa.title_bands(page, g, True, 1)), {theirs: "polymath"})
check("no block under the title, none is", fa.other_headed([mine], fa.other_series_titles([polymath]), lambda g: fa.title_bands(page, g, True, 1)), {})
import importlib.util
spec = importlib.util.spec_from_file_location("polymath_page", Path(__file__).resolve().parent.parent / "tools" / "reasons" / "20261231_2359_polymath_page.py")
reason = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reason)
prow = {"edition": "GaleFT2009UKEnglish/2009-03-21", "inputs": "x", "readAt": "2000-01-01T00:00:00+00:00", "scanKey": "k",
        "scan": {"puzzles": [{"number": 13031, "titleReadBy": ["cited"]}], "solutions": []}}
check("polymath page due", reason.due(prow), True)
check("polymath page not an edition of the list", reason.due({**prow, "edition": "GaleFT2009UKEnglish/2009-03-28"}), False)
check("polymath page read since", reason.due({**prow, "readAt": "2999-01-01T00:00:00+00:00"}), False)
check("polymath scan stamped", reason.rescan({**prow, "scan": {**prow["scan"], fa.CITED_SERIES: True}}), False)

# --- a page numbered by its date alone: the Saturday "Financial Crossword" (telegraph-14230, 14182) is another puzzle ---
for lines, want in ((["FINANCIAL CROSSWORD", "ACROSS", "DOWN"], True), (["FINANCIAL CROSSW0RD"], True),
                    (["FINANCIAL CROSSWORD", "PRIZE COMPETITION - No. 14,230"], False), (["QUICK CROSSWORD", "ACROSS"], False),
                    (["CHILDREN'S CROSSWORD"], True), (["Telegraph prize crossword."], False),
                    (["He set the Christmas crossword aside and went to see the financial news"], False)):
    check(f"another puzzle's page {lines}", g.another_puzzles_page(lines, {14230}), want)

print(f"gale citation check FAILED: {len(fails)}" if fails else "gale citation check: all cases pass")
# A page cited only as another puzzle's takes no number from its solution heading; the Quick beside the cryptic does not bar.
check("financial page", g.another_puzzles_citation([{"cited": "Financial Crossword"}]), True)
check("quick beside", g.another_puzzles_citation([{"cited": "Quick Crossword"}]), False)
check("cryptic beside", g.another_puzzles_citation([{"cited": "Financial Crossword"}, {"cited": "No. 14,182 across"}]), False)

sys.exit(1 if fails else 0)
