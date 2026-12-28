"""EDITION_DAY: a title and the solution heading under it that both slip one digit (the 10 December 1952 Telegraph's
No 8,444 over 8,443, read 8414 over 8413) do not move the page to the day 8414 would have had: the day is the edition's."""
import datetime
from pathlib import Path

import _calls
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

D = datetime.date
DAY = D(1952, 12, 10)


def number(monkeypatch, held, title=8414, folder="1952-12-10", scan="1952-12-10", paper="Telegraph"):
    monkeypatch.setattr(fa, "held_dates", lambda series: fa.Held(held))
    monkeypatch.setattr(fa, "held_scans", lambda series: {})
    monkeypatch.setattr(fa, "held_gale_docs", lambda series: {})
    monkeypatch.setattr(fa, "page_url", lambda d, found, leaf: f"page/{found['date']}")
    hit = {"number": title, "leaf": 0, "box": [0, 0, 1, 1]}
    item = f"Gale{paper}{folder[:4]}UKEnglish"
    found = {"date": scan, "item": item, "puzzles": [hit], "solutions": [{"number": title - 1, "leaf": 0}]}
    return fa.filed_number(Path("/nonexistent") / item / folder, found, hit)


def test_the_neighbours_settle_the_number_on_the_edition_day(monkeypatch):
    held = {8443: D(1952, 12, 9), 8445: D(1952, 12, 11), 8413: D(1952, 11, 4), 8415: D(1952, 11, 6)}
    assert number(monkeypatch, held) == (8444, DAY, None)


def test_a_number_out_of_its_days_order_is_refused(monkeypatch):
    got, day, why = number(monkeypatch, {8413: D(1952, 11, 4), 8415: D(1952, 11, 6)})
    assert got is None and day == DAY and "out of date order" in why, (got, day, why)


def test_a_page_filed_under_another_day_takes_the_day_it_prints(monkeypatch):
    held = {1647: D(1935, 5, 24), 1650: D(1935, 5, 28)}
    got = number(monkeypatch, held, title=1648, folder="1935-05-14", scan="1935-05-14", paper="Times")
    assert got == (1648, D(1935, 5, 25), None), got


if __name__ == "__main__":
    _calls.run(globals())
