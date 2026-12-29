#!/usr/bin/env python3
"""The Gale pages that print the answers to puzzles we hold with no answers.

A paper prints a puzzle's solution in a later issue (the next day's; a Saturday prize puzzle's a week or
a fortnight on). When that edition is not on disk the puzzle stays unanswered, whether or not the
edition's own puzzle is filed (gale_inbox.other_wanted skips a date whose puzzle is filed). solution_days
lists those editions' dates, for gale_fetch.plan to fetch ahead of the generic backlog.

    python3 tools/gale_solutions.py     # counts per paper
"""
import datetime
import hashlib
import json
import os
from pathlib import Path

import archive_coverage
import puzzle_paths

#: series -> Gale product. A Sunday date of the Telegraph is the Sunday Telegraph's (gale_inbox.other_of).
PRODUCT = {"telegraph": "TGRH", "ftcryptic": "FTHA", "independent": "INDA", "sundaytel": "TGRH",
           "sundaytimes": "STHA", "times": "TTDA", "beelzebub": "INDA", "indysunday": "INDA",
           "iosconcise": "INDA"}
#: The order the papers are fetched in: the biggest gaps first.
ORDER = ["telegraph", "ftcryptic", "independent", "sundaytel", "sundaytimes", "times", "beelzebub", "indysunday",
         "iosconcise"]
#: The series printed in a Sunday paper whose solution runs the Sunday a week on (the Independent on Sunday's
#: "Diversions" page prints the concise's key as text; the Sunday papers' cryptics likewise).
SUNDAY_PAPERS = ("sundaytel", "sundaytimes", "beelzebub", "indysunday", "iosconcise")
#: Measured from the solutions the readers took (2026-12-06 gap audit): days from a puzzle to its printed solution.
FT_FORTNIGHT_FROM = 1995  # the year of the first FT Monday puzzle whose solution ran a fortnight on (1995-05-08)
SATURDAY_LAGS = {"telegraph": (2, 9, 7), "independent": (7,), "ftcryptic": (7, 14), "times": (2,)}


def lags(series, day):
    """The day offsets at which `series`' puzzle of `day` may have its solution printed: the next day's
    issue; a Saturday's the week or fortnight after (the Monday for the dailies); the Sunday papers' a week
    after; the FT's Monday prize puzzle from 1995 a fortnight on (the first in the 2026-12-06 gap audit is 1995-05-08)."""
    if series in SUNDAY_PAPERS:
        return (7,)
    if day.weekday() == 5:
        return SATURDAY_LAGS[series]
    out = (1,)
    if series == "ftcryptic" and day.year >= FT_FORTNIGHT_FROM:
        out += (14,)
    return out


def unsolved(series):
    """[date] of each filed puzzle of `series` with a light that has no answer. Each file's date and flag
    are kept in STATE against its mtime and size, so a run re-reads only the files that changed."""
    return _scan(series)[0]


def checking(series):
    """[date] of each filed puzzle of `series` whose every light is answered but by our model's solve
    (solutions.origin "model"): the check-only tier, whose printed solution is fetched only after every unsolved
    puzzle's (owner 12-10: solutions for puzzles we have solved too, at lower priority)."""
    return _scan(series)[1]


def _scan(series):
    """([date of each puzzle with a bare light], [date of each fully answered puzzle of model origin]), read once while a
    puzzle_paths snapshot is held."""
    return puzzle_paths.snapshot(("unsolved", series), lambda: _scan_files(series))


def _scan_files(series):
    tree = hashlib.sha1(str(Path(__file__).resolve().parent.parent).encode()).hexdigest()[:8]
    cache_path = archive_coverage.STATE / f"unsolved-{series}-{tree}.json"
    try:
        cache = json.loads(cache_path.read_text())
    except (OSError, ValueError):
        cache = {}
    fresh, out, model = {}, [], []
    for path in puzzle_paths.puzzle_files(series):
        try:
            st = os.stat(path)
        except OSError:
            continue
        rel, stamp = f"{path.parent.name}/{path.name}", [st.st_mtime_ns, st.st_size]
        hit = cache.get(rel)
        if hit and hit[:2] == stamp and len(hit) == 5:
            date, bare, ours = hit[2], hit[3], hit[4]
        else:
            try:
                p = json.loads(path.read_text())
            except (OSError, ValueError):
                continue
            date, bare = p.get("date"), not all(e.get("solution") for e in p.get("entries") or ())
            ours = (p.get("solutions") or {}).get("origin") == "model"
        fresh[rel] = stamp + [date, bare, ours]
        if date and bare:
            out.append(date)
        elif date and ours:
            model.append(date)
    if fresh != cache:
        try:
            archive_coverage.STATE.mkdir(parents=True, exist_ok=True)
            tmp = cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(fresh))
            os.replace(tmp, cache_path)
        except OSError:
            pass
    return sorted(out), sorted(model)


#: A date the paper did not print (a holiday) hands its solution to the next issue, at most this many days on.
ROLL_DAYS = 7


def printed_day(prod, day, no_issue):
    """`day`, or the next day the paper came out when `no_issue(prod, day)` says it did not."""
    return next((d for k in range(ROLL_DAYS + 1) if not no_issue(prod, d := day + datetime.timedelta(days=k))), day)


def solution_days(laid, today=None, item_of=None, years=None, checks=None, no_issue=lambda prod, day: False,
                  prods=None):
    """[(product, date)] of each edition that prints the solution of a filed puzzle with no answers, not
    in `laid` (the EDITIONS manifest's "<item>/<date>" keys), in ORDER and date order, once each.
    `item_of(prod, day)` the edition item the date is laid under (gale_inbox's); `years(prod, day)` the years Gale holds.
    `checks(series)`: the dates of puzzles already answered by our model, whose editions come after every
    unsolved puzzle's (the check-only tier). `no_issue(prod, day)`: the paper did not come out (printed_day).
    `prods`: these products' alone; the other series' puzzle files are not looked at."""
    today = today or datetime.datetime.now().astimezone().date()
    seen, out = set(), []
    for tier in (unsolved,) + ((checks,) if checks else ()):
        out += _days(tier, laid, today, item_of, years, seen, no_issue, prods)
    return out


def _days(tier, laid, today, item_of, years, seen, no_issue, prods):
    out = []
    for series in ORDER:
        prod = PRODUCT[series]
        if prods and prod not in prods:
            continue
        for d in tier(series):
            day = datetime.date.fromisoformat(d)
            for lag in lags(series, day):
                sol = printed_day(prod, day + datetime.timedelta(days=lag), no_issue)
                if sol > today or (prod, sol) in seen or sol.year not in years(prod, sol):
                    continue
                seen.add((prod, sol))
                if f"{item_of(prod, sol)}/{sol.isoformat()}" not in laid:
                    out.append((prod, sol))
    return out


def wanted(today=None, docs=None, prods=None):
    """solution_days against the editions gale_inbox has laid out. `docs`: gale_docs.load(), read already.
    `prods`: these products' alone."""
    import gale_docs
    import gale_inbox
    docs = gale_docs.load() if docs is None else docs

    def no_issue(prod, day):
        return "no issue that day" in ((docs.get(f"{prod}/{day.isoformat()}") or {}).get("why") or "")

    def item(prod, day):
        return (gale_inbox.ITEM if prod == "TTDA" else gale_inbox.other_of(prod, day).item).format(day.year)

    def years(prod, day):
        return gale_inbox.YEARS if prod == "TTDA" else gale_inbox.other_of(prod, day).years

    return solution_days(set(gale_inbox.editions()), today, item, years, checks=checking, no_issue=no_issue, prods=prods)


def main():
    import collections
    rows = wanted()
    print(len(rows), dict(collections.Counter(p for p, _ in rows)))


if __name__ == "__main__":
    main()
