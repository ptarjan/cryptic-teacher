"""The date rules of puzzle_integrity.py: a series' dates rise with its numbers.

check_dates is the audit's DATE check over the whole corpus, and refuse_misdated_write the same rule at write time,
against the puzzles filed either side. newest_today and date_of say what day it is and what day a puzzle is of.

puzzle_integrity imports this module, so its PUBLISHED_WRONG and RefusedWrite are read from it when asked for."""
import json
import os
import re
from collections import defaultdict
from datetime import date as Day, datetime, timedelta, timezone
from functools import lru_cache
from itertools import pairwise
from pathlib import Path

import gitio
import provenance
import puzzle_paths
import series as series_meta
import shared_pages

ISO_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")

#: {id: {"date", "said", "saidIn"}}: the puzzles whose own paper says it printed the number out of order.
NUMBER_OUT_OF_ORDER = Path(__file__).resolve().parent / "data" / "number_out_of_order.json"


@lru_cache(maxsize=None)
def numbers_out_of_order():
    """{id: date} of the puzzles the paper says it printed out of their number's order (NUMBER_OUT_OF_ORDER)."""
    rows = json.loads(NUMBER_OUT_OF_ORDER.read_text(encoding="utf-8"))
    return {pid: Day.fromisoformat(row["date"]) for pid, row in rows.items()}


def is_out_of_order(pid, day):
    """Is `day` the one date on which the paper says it printed `pid` out of order? The date check passes such a puzzle,
    and weighs no other by it."""
    return day is not None and numbers_out_of_order().get(pid) == day


def day_refusal(pid, day, first):
    """Why `pid` may not be filed on `day` (YYYY-MM-DD): "date already filed as <first>", when another puzzle of its
    series, `first`, holds that day. None when it may: a paper prints one puzzle a day, so a second
    number is a misread one, but for a puzzle whose own paper says it printed it out of order on that very day,
    and one printed on `first`'s own page or in its double issue (shared_pages.together)."""
    if first == pid or shared_pages.together(first, pid, Day.fromisoformat(day)) or is_out_of_order(pid, Day.fromisoformat(day)):
        return None
    return f"date already filed as {first}"


def newest_today():
    """The latest calendar day anywhere on Earth (UTC+14). A paper prints its
    own local day, so a UK Sunday puzzle is out while UTC is still Saturday.
    Seen 2026-10-24 23:32 UTC: everyman-4175, dated 10-25, refused as future."""
    return (datetime.now(timezone.utc) + timedelta(hours=14)).date()


def date_of(puzzle):
    """series.puzzle_day() of a paper puzzle whose `date` is a real calendar
    day written YYYY-MM-DD; None for anything else (an int, "2024-02-30",
    "20240101"), which check_puzzle flags."""
    date = puzzle.get("date")
    if not isinstance(date, str) or not ISO_DAY.fullmatch(date):
        return None
    try:
        return series_meta.puzzle_day(puzzle)
    except ValueError:
        return None


#: The most rows of an ordinary puzzle in a series whose paper prints a jumbo as an extra on a prize puzzle's day.
#: The FT's 17,505 (a jumbo) and 17,506 were both printed on 26 August 2023, 18,251 and 18,252 on 27 December 2025.
ORDINARY_ROWS = {"ftcryptic": 15}


def is_jumbo(puzzle):
    """Is `puzzle`'s grid bigger than its series' ordinary one (ORDINARY_ROWS)?"""
    most = ORDINARY_ROWS.get(series_meta.of(puzzle))
    return most is not None and ((puzzle.get("dimensions") or {}).get("rows") or 0) > most


def dated_row(puzzle):
    """What check_dates weighs a puzzle by, and the audit caches: (series, number, day, id, is_jumbo)."""
    return series_meta.of(puzzle) or "cryptic", puzzle["number"], date_of(puzzle), puzzle["id"], is_jumbo(puzzle)


def filed_jumbo(pid, day):
    """is_jumbo of the filed puzzle `pid`, dated `day`; read from HEAD where a sparse checkout leaves it out."""
    path = puzzle_paths.find(pid)
    if path:
        return is_jumbo(json.loads(path.read_text(encoding="utf-8")))
    source = gitio.blobs([f"HEAD:puzzles/{series_meta.parse_id(pid)[0]}/{day.year}/{pid}.json"])[0]
    return bool(source) and is_jumbo(json.loads(source))


def shares_day(below, above, jumbo):
    """May `below` and `above`, each (number, day, id), have one date? Only a jumbo and the ordinary puzzle numbered
    next after it, or the two numbered puzzles of one page or double issue (shared_pages.together). `jumbo(id, day)` says whether a puzzle is one, asked only of a pair that could."""
    (a, da, first), (b, db, second) = below, above
    if da == db and b == a + 1 and shared_pages.together(first, second, da):
        return True
    if da != db or b != a + 1 or series_meta.parse_id(first)[0] not in ORDINARY_ROWS:
        return False
    return jumbo(first, da) and not jumbo(second, db)


def check_dates(held, flags):
    """A series' dates rise with its numbers: one puzzle per issue, numbered in
    the order they are printed. A later number dated on or before an earlier
    one is a date read off the wrong day, but for a jumbo's (shares_day). A series that renumbered
    (series.py renumberedBelow) is checked one numbering at a time. `held` is a dated_row
    per puzzle, the day a datetime.date or None; one without its last field is no jumbo. No puzzle is read here: the
    audit runs where the others are not on disk and git has no network to fetch them."""
    import puzzle_integrity  # lazy: it imports this module
    by_series, jumbos = defaultdict(list), set()
    for series, number, date, pid, *jumbo in held:
        if any(jumbo):
            jumbos.add(pid)
        if not series_meta.is_book(series) and not series_meta.is_special(series, number):
            restart = series_meta.meta(series).get("renumberedBelow")
            run = (series, bool(restart and number < restart))
            by_series[run].append((number, date, pid))
    for (series, _), rows in by_series.items():
        rows.sort(key=lambda row: (series_meta.place(series, row[0]), row[2]))
        dated = [(n, d, pid) for n, d, pid in rows if d is not None]
        for n, day, pid in dated:
            flags.extend(weekday_flags(series, n, day, pid))
        for before, after in pairwise(row for row in dated if not is_out_of_order(row[2], row[1])):
            (a, da, _), (_b, db, pid) = before, after
            twins = db == da and series_meta.place(series, a)[0] == series_meta.place(series, _b)[0]
            if db <= da and not twins and not shares_day(before, after, lambda who, _day: who in jumbos):
                finding = f"dated {db}, not after {series}-{a}'s {da}"
                if (pid, finding) not in puzzle_integrity.PUBLISHED_WRONG:
                    flags.append(("DATE", pid, finding))


def weekday_flags(series, number, day, pid):
    """[("DATE", pid, finding)] for a puzzle dated on a weekday its paper never prints it (series.printDays)."""
    if series_meta.prints_on(series, number, day):
        return []
    import puzzle_integrity  # lazy: it imports this module
    finding = f"dated {day}, a {day:%A}: {series} is never printed on one"
    return [] if (pid, finding) in puzzle_integrity.PUBLISHED_WRONG else [("DATE", pid, finding)]


def _numbering(series, number):
    """Which numbering run of `series` `number` is in (check_dates' split)."""
    restart = series_meta.meta(series).get("renumberedBelow")
    return bool(restart and number < restart)


def _filed_numbers(puzzle):
    """(series, number, {n: path} of the series' files in `puzzle`'s numbering run), or None."""
    try:
        series, number = series_meta.parse_id(puzzle.get("id"))
    except (AssertionError, ValueError):
        return None
    folder = puzzle_paths.PUZZLE_DIR / str(series)
    if (not series or series_meta.is_book(series) or series_meta.is_special(series, number)
            or not folder.is_dir()):
        return None
    run, prefix = _numbering(series, number), f"{series}-"
    paths = {}
    for year in folder.iterdir():
        if not year.is_dir():
            continue
        for name in os.listdir(year):
            tail = name[len(prefix):-5] if name.startswith(prefix) and name.endswith(".json") else ""
            if (tail.isdigit() and (n := int(tail)) != number and _numbering(series, n) == run
                    and not series_meta.is_special(series, n)):
                paths[n] = year / name
    return series, number, paths


def _day_of_file(path):
    try:
        return date_of(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return None


def steady_numbers(puzzle, paths=None):
    """The filed numbers of `puzzle`'s series that Held.steady keeps (the set write-time order is judged against, the
    same function filed_number orders titles against: file_archive_org_puzzles.steady_held), or None for a series
    with no count to judge by. Reads the dates of the files within 2*STEADY_REACH numbers of `puzzle`'s (the
    medians of every neighbour nearer than that see their whole window); only worked out when an order check would
    refuse."""
    found = _filed_numbers(puzzle) if paths is None else paths
    if not found:
        return None
    series, number, paths = found
    import file_archive_org_puzzles as fa
    paper = fa.paper_of_series(series)
    if paper is None:
        return None
    reach = 2 * fa.STEADY_REACH
    held = {}
    for n, path in paths.items():
        if abs(n - number) <= reach and (day := _day_of_file(path)) is not None:
            held[n] = day
    return set(fa.steady_held(fa.Held(held), paper))


def filed_neighbours(puzzle, steady=None):
    """((number, day, id) or None, same): the nearest puzzles filed under
    puzzle_paths.PUZZLE_DIR below and above `puzzle`'s number, in its
    numbering run, that carry a date. Names only are listed; two files read.
    `steady` (steady_numbers): only those numbers count; a stray the series'
    own order check discards is not a neighbour."""
    found = _filed_numbers(puzzle)
    if not found:
        return None, None
    series, number, paths = found
    def at(n):
        return series_meta.place(series, n)

    ordered = sorted((at(n), n, p) for n, p in paths.items() if steady is None or n in steady)
    below = [(n, p) for place, n, p in ordered if place < at(number)]
    above = [(n, p) for place, n, p in ordered if place > at(number)]

    def nearest(candidates):
        for n, path in candidates:
            day = _day_of_file(path)
            if day is not None and not is_out_of_order(f"{series}-{n}", day):
                return n, day, f"{series}-{n}"
        return None
    return nearest(below[::-1]), nearest(above)


def order_flags(day, pid, below, above, jumbo=filed_jumbo):
    """[("DATE", pid, finding)] for a puzzle `pid` dated `day` whose nearest filed numbers below and above it
    (each (number, day, id) or None) do not put it after the one and before the other: the rule the DATE check, the
    write gate and a filer's title placement (file_archive_org_puzzles.telegraph_number_off) share. A jumbo may have
    its neighbour's day (shares_day, which `jumbo` is for), and one its paper says it printed out of order passes on that
    day (is_out_of_order)."""
    import puzzle_integrity  # lazy: it imports this module
    if is_out_of_order(pid, day):
        return []
    flags = []

    def shared(first, second):
        other = (first or second)[2]
        if "numberIsDate" in series_meta.meta(series_meta.parse_id(pid)[0]):  # a date's two puzzles share it
            here, there = (series_meta.place(*series_meta.parse_id(who))[0] for who in (pid, other))
            return here == there
        if f"{day}" == f"{(first or second)[1]}" and shared_pages.together(pid, other, day):
            return True  # the two Listeners of one page or double issue, seen so
        if series_meta.parse_id((first or second)[2])[0] not in ORDINARY_ROWS:
            return False
        here = (series_meta.parse_id(pid)[1], day, pid)
        return shares_day(first or here, second or here, jumbo)

    if below and day <= below[1] and not (day == below[1] and shared(below, None)):
        finding = f"dated {day}, not after {below[2]}'s {below[1]}"
        if (pid, finding) not in puzzle_integrity.PUBLISHED_WRONG:
            flags.append(("DATE", pid, finding))
    if above and day >= above[1] and not (day == above[1] and shared(None, above)):
        finding = f"dated {day}, not before {above[2]}'s {above[1]}"
        if (pid, finding) not in puzzle_integrity.PUBLISHED_WRONG:
            flags.append(("DATE", pid, finding))
    return flags


#: Series of one prize puzzle a week, every week, on one day: two numbers are
#: that many weeks apart.
STRICT_WEEKLY = ("sundaytimes", "mephisto")
#: How near in number a filed puzzle is to say which week another is.
CADENCE_REACH = 3
#: Of those, the one that began as a fortnightly.
ONCE_FORTNIGHTLY = ("mephisto",)


#: The first of a later fortnightly run, which has the last weekly one below it: {id: what the pages print of the
#: fortnight}. It is judged a fortnight a number too.
FORTNIGHT_OPENS = {
    "mephisto-771": "the pages of 770, 771 and 772 close on January 10, January 24 and February 7 1974, each four days after "
                    "its Sunday; 771's prints 770's solution and says its next are on February 3, and 772's says February 17",
}


def filed_beside(puzzle):
    """[(number, day, whether its own page dates it)] of the two filed puzzles next below `puzzle`'s number and the two
    next above: only a scan of the newspaper page (provenance's "newspaper") shows the day it was printed."""
    found = _filed_numbers(puzzle)
    if not found:
        return []
    _, number, paths = found
    out = []
    for n in sorted(n for n in paths if n < number)[-2:] + sorted(n for n in paths if n > number)[:2]:
        filed = json.loads(paths[n].read_text(encoding="utf-8"))
        out.append((n, date_of(filed), (filed.get("source") or {}).get("retrievedFrom") == "newspaper"))
    return out


def fortnight_run(number, beside):
    """Whether puzzle `number` stands inside a fortnightly run: `beside` (filed_beside's) has two puzzles on either side,
    each dated by its own page, and every one is 14 days a number from the next. One side alone does not say where a run
    ends, and a puzzle a week out, or dated by a list, leaves the weekly rule standing."""
    return ([n < number for n, _, _ in beside] == [True, True, False, False]
            and all(day and paged for _, day, paged in beside)
            and all((later - day).days == 14 * (m - n) for (n, day, _), (m, later, _) in zip(beside, beside[1:])))


def prize_flags(puzzle, day, below, above, beside=()):
    """[("DATE", pid, finding)] for a weekly prize puzzle dated as no print day is: on or after the day its
    solution was written up (the post's day taken for the paper's), or a number of weeks from the filed puzzles
    beside it that is not their difference in number;
    a number of fortnights in a fortnight_run (`beside`: filed_beside's) or at one of FORTNIGHT_OPENS.
    `below` and `above` are filed_neighbours'."""
    try:
        series, number = series_meta.parse_id(puzzle.get("id"))
    except (AssertionError, ValueError):
        return []
    if series_meta.is_special(series, number):
        return []
    findings = []
    solutions = puzzle.get("solutions") or {}
    solved = solutions.get("date") if solutions.get("origin") == "writeup" else None
    prize = series in (*STRICT_WEEKLY, "timesjumbo") or (series == "times" and day.weekday() == 5)
    if prize and solved and solved <= day.isoformat():
        findings.append(f"dated {day}, not before its solution's {solved}")
    if series in STRICT_WEEKLY:
        near = [(series_meta.parse_id(other)[1], other_day, other)
                for _, other_day, other in filter(None, (below, above))
                if abs(series_meta.parse_id(other)[1] - number) <= CADENCE_REACH]
        fortnightly = series in ONCE_FORTNIGHTLY and (fortnight_run(number, beside) or puzzle["id"] in FORTNIGHT_OPENS)
        if near and not is_out_of_order(puzzle["id"], day) and all((day - d).days != (14 if fortnightly else 7) * (number - n) for n, d, _ in near):
            findings.append(f"dated {day}, " + ("not a fortnight a number from " if fortnightly else
                                                "skipping or doubling a week from ")
                            + " and ".join(f"{other}'s {d}" for _, d, other in near))
    import puzzle_integrity  # lazy: it imports this module
    return [("DATE", puzzle["id"], f) for f in findings
            if (puzzle["id"], f) not in puzzle_integrity.PUBLISHED_WRONG]


def check_new_date(old, new, flags):
    """DATE at write time, so no writer can file what check_dates reports.
    A puzzle whose date it brings (new, or moved) must fall after the filed
    puzzle numbered below it and before the one numbered above, on a weekday
    the paper prints (weekday_flags). And a reading
    off a scan may not move a filed puzzle to a later issue's date: a later
    issue carrying the same puzzle (a prize reprinted with its solution, or
    another day's pages bound into the scan, as archive.org's Financial Times
    items are) is not when it was printed. Seen 2026-10-11: ftcryptic-8021
    re-filed off the 12 December 1992 scan, 8425/8427/8948/9304/9306 filed
    under the dates of scans that also hold their real day's puzzle."""
    day = date_of(new)
    if day is None:
        return
    pid = new.get("id")
    was = date_of(old) if old is not None else None
    if was == day:
        return
    url = (new.get("source") or {}).get("url")
    if (was is not None and day > was and url != ((old or {}).get("source") or {}).get("url")
            and (new.get("source") or {}).get("retrievedFrom") in provenance.OCR_CHANNELS):
        flags.append(("DATE", pid, f"would move {pid} from {was} to {day}: a later issue "
                      "printing it again is not its date"))
    try:
        flags.extend(weekday_flags(*series_meta.parse_id(pid), day, pid))
    except (AssertionError, ValueError):
        pass  # no id of a series: check_puzzle's finding
    def jumbo(who, when):
        return is_jumbo(new) if who == pid else filed_jumbo(who, when)

    below, above = filed_neighbours(new)
    beside = filed_beside(new) if series_meta.of(new) in ONCE_FORTNIGHTLY else ()
    flags.extend(prize_flags(new, day, below, above, beside))
    found = order_flags(day, pid, below, above, jumbo)
    if found:
        # a lone stray that Held.steady discards (a misnumbered file far off both flanks' offsets) blocks no neighbour;
        # the stray itself is neither rewritten nor removed here
        steady = steady_numbers(new)
        if steady is not None:
            found = order_flags(day, pid, *filed_neighbours(new, steady), jumbo)
    flags.extend(found)


def refuse_misdated_write(puzzle, old=None):
    """Raise RefusedWrite when writing `puzzle` into the corpus would break its
    series' number/date order (check_new_date). Only for the real corpus: it
    reads the neighbours filed beside it."""
    flags = []
    check_new_date(old, puzzle, flags)
    if flags:
        import puzzle_integrity  # lazy: it imports this module
        raise puzzle_integrity.RefusedWrite(f"refusing to write {puzzle['id']}: "
                           + "; ".join(f"{flag} {what}" for flag, _, what in flags), flags)
