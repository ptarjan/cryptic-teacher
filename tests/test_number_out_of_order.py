"""A number the paper itself says it printed out of order (tools/data/number_out_of_order.json) stands on its one date."""
import contextlib
import datetime
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import _calls
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa
import file_held_copies
import file_typed_pages
import integrity_dates
import scan_queue
import typed_dry_run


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


def test_the_filers_let_it_share_its_one_day_and_refuse_every_other_second_number():
    """999327 (never filed) stands on the day 321 was filed for: each of the three filers passes it by its own row alone."""
    def puzzle():
        return {"id": "nation-999327", "number": 999327, "date": str(DAY), "entries": []}

    def typed():
        with mock.patch.object(file_typed_pages, "unintroduced", lambda *a: "past the day"):
            return file_typed_pages.write_checked("test", "nation", puzzle(), False, {str(DAY): 321})[0]

    def held():
        with mock.patch.object(file_held_copies, "refused_write", lambda *a: None), \
                mock.patch.object(file_held_copies, "judge", lambda *a: ({"result": "files"}, None)), \
                mock.patch.object(scan_queue, "source_lock", lambda *a: contextlib.nullcontext(True)):
            return file_held_copies.dated_judge(None, None, None, "nation-999327", puzzle(), ("E", {}, "", None), {},
                                                {"nation": {str(DAY): 321}}, {}, False, {}, True)["result"]

    def merged():
        with tempfile.TemporaryDirectory() as tmp:
            parts, out = Path(tmp) / "parts", Path(tmp) / "out"
            (parts / "show").mkdir(parents=True)
            rows = [{"id": f"nation-{n}", "series": "nation", "date": str(DAY), "result": "files"} for n in (321, 999327)]
            (parts / "verdicts.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
            for row in rows:
                (parts / "show" / f"{row['id']}.json").write_text("{}")
            typed_dry_run.merge(parts, out)
            return [json.loads(line)["result"] for line in (out / "verdicts.jsonl").read_text().splitlines()][1]

    refusal = "date already filed as nation-321"
    for rows in ({}, {"nation-999327": DAY + datetime.timedelta(7)}, {"nation-321": DAY}):  # no row, another date's, the other's
        with mock.patch.object(integrity_dates, "numbers_out_of_order", lambda rows=rows: rows):
            assert [typed(), held(), merged()] == [refusal] * 3, rows
    with mock.patch.object(integrity_dates, "numbers_out_of_order", lambda: {"nation-999327": DAY}):
        assert [typed(), held(), merged()] == ["held: past the day", "files", "files"]


if __name__ == "__main__":
    _calls.run(globals())
