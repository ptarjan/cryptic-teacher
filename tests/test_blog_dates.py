#!/usr/bin/env python3
import _calls
import _path  # puts tools/ on sys.path


"""One number no day fits costs no other number its date, and no puzzle is dated on a weekday its paper never prints.

    python3 tests/test_blog_dates.py

On 2026-12-25 and 27 a fit moved whole runs back an issue to make room for one number: 992 Toughies for No 1106 (printed
on a Saturday), 134 Financial Times for No 18,568 (Christmas Day), Times 26594 on for No 26,617 (blogged before it was
printed)."""
import datetime
import json
import sys
import tempfile
from pathlib import Path

import file_blog_puzzles as blog
import ft_puzzles
import integrity_dates
import parse_bigdave44
import puzzle_integrity
import puzzle_paths
import series as series_meta
from _check import indented as check, fails

D = datetime.date
DAY = datetime.timedelta(days=1)


def tue_to_fri(day):
    return day.weekday() in (1, 2, 3, 4)


# A run with one free day (1 October) far below, then a number whose only days are taken.
days = [D(2013, 9, 3) + DAY * k for k in range(109)]
days = [d for d in days if tue_to_fri(d) and d != D(2013, 10, 1)]
dates = {("toughie", 2000 + i): d for i, d in enumerate(days)}
odd = ("toughie", 2000 + len(dates))
dates.update({("toughie", odd[1] + 1): D(2013, 12, 24), ("toughie", odd[1] + 2): D(2013, 12, 26)})
claims = {k: [({"post_id": k[1]}, False)] for k in [*dates, odd]}
recs = {k[1]: {"date": str(dates.get(k) or D(2013, 12, 21))} for k in claims}
out = blog.every_day(claims, recs, dates)
check("a number no day fits moves no proven date", all(out[k] == d for k, d in dates.items()))
check("...and is itself left undated", out.get(odd) is None)

# The same among dates that are guesses (the FT's posts): the neighbour each side may give way, nothing past them.
guessed = {k[1]: d for k, d in dates.items()}
fit = blog.fit_undated({**guessed, odd[1]: None}, {odd[1]: D(2013, 12, 20)}, {odd[1]: D(2013, 12, 20)}, tue_to_fri)
check("among guesses, a run further off is not moved", all(fit[n] == d for n, d in guessed.items()))
four = {1: D(2026, 3, 3), 2: D(2026, 3, 6), 3: None, 4: D(2026, 3, 10)}
friday = {3: D(2026, 3, 6)}
check("...and the one neighbour that has a free day gives way",
      blog.fit_undated(four, friday, friday, tue_to_fri) == {**four, 2: D(2026, 3, 5), 3: D(2026, 3, 6)})
check("...unless it is proven", blog.fit_undated(four, friday, friday, tue_to_fri, proven={2}) == four)

# A daily's Sunday post is no print date.
sunday = {("times", 1): [({"post_id": 1}, True)], ("times", 2): [({"post_id": 2}, True)]}
got = blog.every_day(sunday, {1: {"date": "2017-01-13"}, 2: {"date": "2017-01-15"}}, {})
check("a post on a Sunday dates its Times puzzle the Saturday", got[("times", 2)] == D(2017, 1, 14))

# A prize puzzle the source proves nothing for was printed a week before its post at the latest.
prize = {("mephisto", n): [({"post_id": n}, False)] for n in (3459, 3460)}
got = blog.every_day(prize, {3459: {"date": "2026-12-20"}, 3460: {"date": "2026-12-27"}},
                     {("mephisto", 3459): D(2026, 12, 13)}, {"mephisto": datetime.timedelta(days=7)})
check("a prize puzzle is not dated by its post's day", got[("mephisto", 3460)] == D(2026, 12, 20))

# The FT numbers Christmas Day since 2024.
posts = [{"number": n, "date": d} for n, d in ((566, "2026-12-23"), (567, "2026-12-24"), (568, "2026-12-25"))]
check("three days' posts to Christmas Day date three days",
      ft_puzzles.print_dates(posts) == {566: D(2026, 12, 23), 567: D(2026, 12, 24), 568: D(2026, 12, 25)})
check("...and not before 2024", not ft_puzzles.printing_day(D(2020, 12, 25)))

# Two numbers whose reviews state one day: neither is proven by it, and the cadence dates both.
held = {27975: D(2015, 12, 3), 27976: D(2015, 12, 4), 27977: D(2015, 12, 4), 27978: D(2015, 12, 7)}
rows = [{"post_id": n, "series": "telegraph", "number": n, "date": str(d), "slug": "", "link": "", "title": "",
         "entries": [], "unsplit": [], "setter": None, "published": d, "review": False} for n, d in held.items()]
printed = {r["number"]: r["printed"] for r in parse_bigdave44.records(rows)}
check("two numbers stating one day are dated by the cadence",
      (printed[27976], printed[27977]) == ("2015-12-04", "2015-12-05"))

# The weekday rule, at write time and over the corpus.
check("Toughie 1106 is the one Saturday Toughie", series_meta.prints_on("toughie", 1106, D(2013, 12, 21))
      and not series_meta.prints_on("toughie", 1105, D(2013, 12, 21)))
check("a Christmas special may carry any day", series_meta.prints_on("toughie", 100008, D(2016, 12, 25)))
check("a series with no fixed days may carry any day", series_meta.prints_on("cyclops", 407, D(2009, 12, 24)))
puzzle_paths.PUZZLE_DIR = Path(tempfile.mkdtemp())
folder = puzzle_paths.PUZZLE_DIR / "times" / "2017"
folder.mkdir(parents=True)
for n, d in ((26621, "2017-01-13"), (26623, "2017-01-16")):
    (folder / f"times-{n}.json").write_text(json.dumps({"id": f"times-{n}", "number": n, "date": d}))


def refused(day, was=None):
    puzzle = {"id": "times-26622", "number": 26622, "date": day}
    try:
        integrity_dates.refuse_misdated_write(puzzle, was and dict(puzzle, date=was))
    except puzzle_integrity.RefusedWrite as e:
        return str(e)
    return ""


check("a Times is not moved onto a Sunday", "never printed" in refused("2017-01-15", "2017-01-14"))
check("...nor filed on one", "never printed" in refused("2017-01-15"))
check("...and its Saturday is written", refused("2017-01-14") == "")
flags = []
integrity_dates.check_dates([("times", 26622, D(2017, 1, 15), "times-26622"),
                             ("times", 26623, D(2017, 1, 16), "times-26623")], flags)
check("the corpus check names it", [f[:2] for f in flags] == [("DATE", "times-26622")])

folder = puzzle_paths.PUZZLE_DIR / "mephisto" / "2026"
folder.mkdir(parents=True)
(folder / "mephisto-3459.json").write_text(json.dumps({"id": "mephisto-3459", "number": 3459, "date": "2026-12-13"}))


def weekly(day, solved):
    flags = []
    integrity_dates.check_new_date(None, {"id": "mephisto-3460", "number": 3460, "date": day,
                                          "solutions": {"origin": "writeup", "date": solved}}, flags)
    return " ".join(what for _, _, what in flags)


check("a Mephisto dated its solution's day is refused", "solution" in weekly("2026-12-27", "2026-12-27"))
check("...and one a week skipped", "skipping" in weekly("2026-12-27", "2027-01-03"))
check("...and its own Sunday is written", weekly("2026-12-20", "2026-12-27") == "")

# Mephisto began as a fortnightly: 14 days a number, where two puzzles on either side say so from their own pages.
RUN = {4: "1957-03-10", 5: "1957-03-24", 7: "1957-04-21", 8: "1957-05-05"}


def fortnightly(day, filed=RUN, channel="newspaper", number=6):
    """What refuses Mephisto `number` dated `day` beside the `filed` ones ({number: day}), read off `channel`."""
    root, puzzle_paths.PUZZLE_DIR = puzzle_paths.PUZZLE_DIR, Path(tempfile.mkdtemp())
    for n, d in filed.items():
        path = puzzle_paths.PUZZLE_DIR / "mephisto" / d[:4] / f"mephisto-{n}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"id": f"mephisto-{n}", "number": n, "date": d, "source": {"retrievedFrom": channel}}))
    flags = []
    integrity_dates.check_new_date(None, {"id": f"mephisto-{number}", "number": number, "date": day}, flags)
    puzzle_paths.PUZZLE_DIR = root
    return " ".join(what for _, _, what in flags)


check("a Mephisto inside a fortnightly run is written on its own Sunday", fortnightly("1957-04-07") == "")
check("...and refused a week either way, though that is a week from a neighbour",
      all("fortnight" in fortnightly(day) for day in ("1957-03-31", "1957-04-14")))
check("...and with a day no page shows, or a neighbour missing, the weekly rule stands",
      "skipping" in fortnightly("1957-04-07", channel="blog")
      and all("skipping" in fortnightly("1957-04-07", {n: d for n, d in RUN.items() if n != gone}) for gone in (4, 8)))
check("...or with one neighbour a week out", all(
      "skipping" in fortnightly("1957-04-07", {**RUN, n: d}) for n, d in ((4, "1957-03-03"), (8, "1957-04-28"))))
WEEKS = {n: str(D(1961, 3, 5) + 7 * DAY * (n - 107)) for n in (108, 109, 111, 112)}
check("in a weekly run a Mephisto keeps its week", fortnightly("1961-03-26", WEEKS, number=110) == "")
check("...and a fortnight a number is refused there",
      "skipping" in fortnightly("1961-04-02", {n: d for n, d in WEEKS.items() if n != 111}, number=110))
# No 106 (26 February 1961) is the last a fortnight after the one before; No 107 came the week after
EDGE = {104: "1961-01-29", 105: "1961-02-12", 107: "1961-03-05", 108: "1961-03-12"}
check("where a run ends the weekly rule stands", fortnightly("1961-02-26", EDGE, number=106) == ""
      and "skipping" in fortnightly("1961-02-22", EDGE, number=106))
# No 771 opened the fortnights of 1974: its row makes it a fortnight, not free of the rule, and 772 needs none
OPEN = {769: "1973-12-30", 770: "1974-01-06", 773: "1974-02-17", 774: "1974-03-03"}
check("the page-proved first of a run is a fortnight on", fortnightly("1974-01-20", OPEN, number=771) == ""
      and all("fortnight" in fortnightly(day, OPEN, number=771) for day in ("1974-01-13", "1974-01-27")))
check("...and the next has two on either side", fortnightly("1974-02-03", {**OPEN, 771: "1974-01-20"}, number=772) == ""
      and "skipping" in fortnightly("1974-02-03", OPEN, number=772))
D4 = [(4, D(1957, 3, 10), True), (5, D(1957, 3, 24), True), (7, D(1957, 4, 21), True), (8, D(1957, 5, 5), True)]
check("four on one side make no run", integrity_dates.fortnight_run(6, D4) and not integrity_dates.fortnight_run(9, D4))

# An FT jumbo is an extra in the paper of the prize puzzle numbered next (17,505 and 17,506, both 26 August 2023).
folder = puzzle_paths.PUZZLE_DIR / "ftcryptic" / "2023"
folder.mkdir(parents=True)


def ft_day(new, filed):
    """What refuses each ordering of (number, day, rows) puzzles: `new` written beside `filed`, then all in the corpus."""
    def puzzle(n, day, rows):
        return {"id": f"ftcryptic-{n}", "number": n, "date": day, "dimensions": {"rows": rows, "cols": rows}}

    for path in folder.iterdir():
        path.unlink()
    for one in filed:
        (folder / f"ftcryptic-{one[0]}.json").write_text(json.dumps(puzzle(*one)))
    said = []
    try:
        integrity_dates.refuse_misdated_write(puzzle(*new))
    except puzzle_integrity.RefusedWrite as e:
        said.append(str(e))
    (folder / f"ftcryptic-{new[0]}.json").write_text(json.dumps(puzzle(*new)))
    for path in folder.iterdir():
        path.unlink()   # the corpus check judges by its rows alone
    found = []
    integrity_dates.check_dates([integrity_dates.dated_row(puzzle(*one)) for one in (new, *filed)], found)
    return bool(said), bool(found)


SAT, FRI = "2023-08-26", "2023-08-25"
check("a jumbo is filed on the day of the prize numbered next", ft_day((17505, SAT, 23), [(17506, SAT, 15)]) == (False, False))
check("...and the prize beside a jumbo filed first", ft_day((17506, SAT, 15), [(17505, SAT, 23)]) == (False, False))
flags = []
integrity_dates.check_dates([("ftcryptic", n, D(2023, 8, 26), f"ftcryptic-{n}") for n in (17505, 17506)], flags)
check("a row that does not say it is a jumbo's is not one", [f[:2] for f in flags] == [("DATE", "ftcryptic-17506")])
check("two ordinary puzzles share no day", ft_day((17505, SAT, 15), [(17506, SAT, 15)]) == (True, True))
check("nor do two jumbos", ft_day((17505, SAT, 23), [(17506, SAT, 23)]) == (True, True))
check("nor a jumbo and the puzzle before it", ft_day((17505, FRI, 23), [(17504, FRI, 15)]) == (True, True))
check("nor a jumbo and one two numbers on", ft_day((17505, SAT, 23), [(17507, SAT, 15)]) == (True, True))
check("and a jumbo is never dated after it", ft_day((17505, "2023-08-28", 23), [(17506, SAT, 15)]) == (True, True))

# Listeners 2723 and 2724 stand on one page of a Christmas double issue (shared_pages); 2724 and 2725 do not.
DOUBLE = "1983-12-22"
check("the second puzzle of a page has its first one's date", integrity_dates.day_refusal("listener-2724", DOUBLE, "listener-2723") is None)
check("...and no other puzzle has", integrity_dates.day_refusal("listener-2725", DOUBLE, "listener-2724") == "date already filed as listener-2724")
for last, found in ((2724, []), (2725, [("DATE", "listener-2725")])):
    flags = []
    integrity_dates.check_dates([("listener", n, D(1983, 12, 22), f"listener-{n}") for n in (last - 1, last)], flags)
    check(f"the corpus check of {last - 1} and {last} on one day", [f[:2] for f in flags] == found)

sys.exit(1 if fails else 0)


if __name__ == "__main__":
    _calls.run(globals())
