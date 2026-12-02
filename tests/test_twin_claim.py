"""TWIN_CLAIM: a number filed for a later day belongs to the earlier page when the count of the filed neighbours gives it there."""
import datetime

import _path  # puzzles tools/ on sys.path
import file_archive_org_puzzles as fa


def run(start, days, skip=(), step=1):
    """{number: date} of six issues a week from `start`, numbered 3500 on, without the days in `skip`."""
    held, n, day = {}, 3500, start
    for _ in range(days):
        while day.weekday() == 6:
            day += datetime.timedelta(days=1)
        if day not in skip:
            held[n] = day
        n += step
        day += datetime.timedelta(days=1)
        while day.weekday() == 6:
            day += datetime.timedelta(days=1)
            n += 0
    return held


def test_earlier_page_claims_a_number_filed_a_day_late():
    start = datetime.date(1998, 2, 16)
    held = run(start, 14)
    day = datetime.date(1998, 2, 24)
    number = next(n for n, d in held.items() if d == day)
    later = day + datetime.timedelta(days=1)
    held = {n: d for n, d in held.items() if d not in (day, later)}
    held[number] = later  # the page of 02-25 filed with the number of 02-24's
    assert fa.twin_claim(number, day, held) == number


def test_later_page_is_the_repeat_and_claims_nothing():
    start = datetime.date(1998, 2, 16)
    held = run(start, 14)
    day = datetime.date(1998, 2, 25)
    number = next(n for n, d in held.items() if d == day - datetime.timedelta(days=1))
    held = {n: d for n, d in held.items() if d != day - datetime.timedelta(days=1)}
    held[number] = day - datetime.timedelta(days=1)
    assert fa.twin_claim(number, day, held) is None  # filed for an earlier day


def test_broken_run_claims_nothing():
    start = datetime.date(1998, 2, 16)
    held = run(start, 14)
    day = datetime.date(1998, 2, 24)
    number = next(n for n, d in held.items() if d == day)
    later = day + datetime.timedelta(days=1)
    held = {n: d for n, d in held.items() if d not in (day, later)}
    held[number] = later
    after = next(n for n, d in held.items() if d == datetime.date(1998, 2, 26))
    held = {n + (n >= after): d for n, d in held.items()}  # a number skipped from 02-26 on: the count does not run unbroken
    assert fa.twin_claim(number, day, held) is None


def test_reason_registered():
    from fix_reasons import registered
    assert "20261222_2359_twin_claim" in registered()


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")
