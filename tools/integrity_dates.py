"""The date rules of puzzle_integrity.py: a series' dates rise with its numbers.

check_dates is the audit's DATE check over the whole corpus, and refuse_misdated_write the same rule at write time,
against the puzzles filed either side. newest_today and date_of say what day it is and what day a puzzle is of.

puzzle_integrity imports this module, so its PUBLISHED_WRONG and RefusedWrite are read from it when asked for."""
import json
import os
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from itertools import pairwise

import provenance
import puzzle_paths
import series as series_meta

ISO_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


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


def check_dates(held, flags):
    """A series' dates rise with its numbers: one puzzle per issue, numbered in
    the order they are printed. A later number dated on or before an earlier
    one is a date read off the wrong day. A series that renumbered
    (series.py renumberedBelow) is checked one numbering at a time. `held` is (series, number, day, id)
    per puzzle, the day a datetime.date or None."""
    import puzzle_integrity  # lazy: it imports this module
    by_series = defaultdict(list)
    for series, number, date, pid in held:
        if not series_meta.is_book(series) and not series_meta.is_special(series, number):
            restart = series_meta.meta(series).get("renumberedBelow")
            run = (series, bool(restart and number < restart))
            by_series[run].append((number, date, pid))
    for (series, _), rows in by_series.items():
        rows.sort()
        dated = [(n, d, pid) for n, d, pid in rows if d is not None]
        for n, day, pid in dated:
            flags.extend(weekday_flags(series, n, day, pid))
        for (a, da, _), (_b, db, pid) in pairwise(dated):
            if db <= da:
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
    below = sorted((n, p) for n, p in paths.items() if n < number and (steady is None or n in steady))
    above = sorted((n, p) for n, p in paths.items() if n > number and (steady is None or n in steady))

    def nearest(candidates):
        for n, path in candidates:
            day = _day_of_file(path)
            if day is not None:
                return n, day, f"{series}-{n}"
        return None
    return nearest(below[::-1]), nearest(above)


def order_flags(day, pid, below, above):
    """[("DATE", pid, finding)] for a puzzle `pid` dated `day` whose nearest filed numbers below and above it
    (each (number, day, id) or None) do not put it after the one and before the other: the rule the DATE check, the
    write gate and a filer's title placement (file_archive_org_puzzles.telegraph_number_off) share."""
    import puzzle_integrity  # lazy: it imports this module
    flags = []
    if below and day <= below[1]:
        finding = f"dated {day}, not after {below[2]}'s {below[1]}"
        if (pid, finding) not in puzzle_integrity.PUBLISHED_WRONG:
            flags.append(("DATE", pid, finding))
    if above and day >= above[1]:
        finding = f"dated {day}, not before {above[2]}'s {above[1]}"
        if (pid, finding) not in puzzle_integrity.PUBLISHED_WRONG:
            flags.append(("DATE", pid, finding))
    return flags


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
    below, above = filed_neighbours(new)
    found = order_flags(day, pid, below, above)
    if found:
        # a lone stray that Held.steady discards (a misnumbered file far off both flanks' offsets) blocks no neighbour;
        # the stray itself is neither rewritten nor removed here
        steady = steady_numbers(new)
        if steady is not None:
            found = order_flags(day, pid, *filed_neighbours(new, steady))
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
