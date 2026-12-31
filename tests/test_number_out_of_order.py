"""A number the paper itself says it printed out of order (tools/data/number_out_of_order.json) stands on its one date."""
import datetime
from types import SimpleNamespace
from unittest import mock

import _calls
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa
import integrity_dates


DAY = datetime.date(1949, 7, 30)


def test_it_files_on_its_day_and_no_other():
    paper = SimpleNamespace(key="x", series="nation", expected=lambda day: 321, slack=3)

    def filed(day):
        with mock.patch.multiple(fa, paper_of=lambda d: paper, filing_series=lambda paper: "nation", corrected_date=lambda d: day,
                                 out_of_order=lambda series: {327: DAY}, held_dates=lambda series: fa.Held(), mislabelled_day=lambda *a: None,
                                 issue_day=lambda *a: day, page_url=lambda *a: "u", same_scan=lambda *a: None):
            return fa._filed_number(None, {"date": str(day), "puzzles": [], "solutions": []}, {"number": 327, "leaf": 1})
    assert filed(DAY) == (327, DAY, None)
    assert filed(DAY + datetime.timedelta(7))[2].startswith("No 327 was printed out of order on 1949-07-30")


def test_it_is_no_neighbour_of_another_title():
    held = fa.Held({320: datetime.date(1949, 7, 23), 327: DAY, 322: datetime.date(1949, 8, 13)})
    day = datetime.date(1949, 8, 6)
    assert fa.placed(321, day, held)[0] is None
    with mock.patch.object(fa, "out_of_order", lambda series: {327: DAY}):
        assert fa.placed(321, day, fa.in_order(held, "nation")) == (321, None)


def test_the_date_check_passes_it_on_its_day_and_weighs_no_other_by_it():
    def row(number, *day):
        return "nation", number, datetime.date(*day), f"nation-{number}", False

    def flagged(*rows):
        flags = []
        integrity_dates.check_dates(rows, flags)
        return [pid for _, pid, _ in flags]
    others = row(326, 1949, 9, 10), row(328, 1949, 9, 24)
    after = (326, datetime.date(1949, 9, 10), "nation-326")
    with mock.patch.object(integrity_dates, "numbers_out_of_order", dict):
        assert flagged(*others, row(327, 1949, 7, 30)) == ["nation-327"]
    with mock.patch.object(integrity_dates, "numbers_out_of_order", lambda: {"nation-327": DAY}):
        assert flagged(*others, row(327, 1949, 7, 30)) == []
        assert flagged(*others, row(327, 1949, 8, 6)) == ["nation-327"]
        assert flagged(row(326, 1949, 9, 10), row(327, 1949, 7, 30), row(328, 1949, 9, 3)) == ["nation-328"]
        assert integrity_dates.order_flags(DAY, "nation-327", after, None) == []
        assert integrity_dates.order_flags(datetime.date(1949, 8, 6), "nation-327", after, None)


if __name__ == "__main__":
    _calls.run(globals())
