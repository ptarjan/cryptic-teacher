"""tools/fetch_nation_scans.py and the scan_fetch pieces it uses: what the queue's "nation" source plans (no network)."""
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import fetch_nation_scans as fns
import scan_fetch as sf


def item(day, tail="170_1", zero=False):
    return f"sim_nation_{day}_{tail}" + ("_0" if zero else "")


def test_issue_date_reads_the_identifier():
    assert sf.issue_date("sim_nation_1949-12-10_169_24_0") == "1949-12-10"
    assert sf.issue_date("sim_nation_july-december-1961_193_index") is None


def test_best_per_date_keeps_one_item_a_date():
    plain, zero = item("1949-02-12", "168_7"), item("1949-02-12", "168_7", zero=True)
    got = sf.best_per_date([{"item": zero, "pages": [3]}, {"item": plain, "pages": [3, 4]}])
    assert got["1949-02-12"]["item"] == plain
    got = sf.best_per_date([{"item": zero, "pages": [3]}, {"item": plain, "pages": [3]}])
    assert got["1949-02-12"]["item"] == plain, "a tie goes to the plain identifier"
    got = sf.best_per_date([{"item": plain, "pages": []}, {"item": zero, "pages": [5]}])
    assert got["1949-02-12"]["item"] == zero


def test_plan_lists_the_collection_first_when_it_has_no_listing():
    with tempfile.TemporaryDirectory() as t:
        assert [u["rel"] for u in fns.plan(t)] == ["_listing"]


def test_plan_fetches_the_unfetched_oldest_first_and_files_a_day_once_its_next_issue_is_in():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        first, second, third, later = (item("1950-01-07"), item("1950-01-14"), item("1950-01-21"), item("1950-06-03"))
        (root / "ids.json").write_text(json.dumps({"at": time.time(), "ids": [later, third, second, first]}))
        (root / "index.json").write_text(json.dumps({item("1949-12-31"): {"item": item("1949-12-31"), "pages": []}}))
        assert [u["rel"] for u in fns.plan(root)] == [f"item/{i}" for i in (first, second, third, later)]
        # first fetched with a puzzle page: its next issue is not in yet
        sf.append_row(str(root), {"item": first, "date": "1950-01-07", "public": True, "pages": [9]})
        assert [u["rel"] for u in fns.plan(root)][0] == f"item/{second}"
        sf.append_row(str(root), {"item": second, "date": "1950-01-14", "public": True, "pages": []})
        got = [u["rel"] for u in fns.plan(root)]
        assert got[0] == "file/1950-01-07" and got[1:] == [f"item/{third}", f"item/{later}"], got
        # read once at this VERSION, never again
        (root / "filed.tsv").write_text(f"1950-01-07\t{fns.VERSION}\trefused: no grid\n")
        assert [u["rel"] for u in fns.plan(root)] == [f"item/{third}", f"item/{later}"]
        # a day with no later issue within a week is filed at once
        sf.append_row(str(root), {"item": later, "date": "1950-06-03", "public": True, "pages": [2]})
        assert "file/1950-06-03" in [u["rel"] for u in fns.plan(root)]


def test_plan_reads_the_first_pass_issues_again_and_once_a_version():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        old = item("1948-03-20")
        (root / "ids.json").write_text(json.dumps({"at": time.time(), "ids": [old]}))
        (root / "index.json").write_text(json.dumps({old: {"item": old, "date": "1948-03-20", "pages": [5]}}))
        assert [u["rel"] for u in fns.plan(root)] == ["file/1948-03-20"]
        (root / "filed.tsv").write_text(f"1948-03-20\t{fns.VERSION}\tfiled\n")
        assert fns.plan(root) == []
        (root / "filed.tsv").write_text("1948-03-20\t0\trefused\n")
        assert [u["rel"] for u in fns.plan(root)] == ["file/1948-03-20"], "an older VERSION's row does not count"


def test_plan_makes_the_listing_again_when_it_is_old():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        (root / "ids.json").write_text(json.dumps({"at": time.time() - fns.LISTING_SECONDS - 5, "ids": [item("1950-01-07")]}))
        assert [u["rel"] for u in fns.plan(root)] == ["_listing", f"item/{item('1950-01-07')}"]


if __name__ == "__main__":
    for _name, _test in sorted(globals().items()):
        if _name.startswith("test_"):
            _test()
            print("ok  ", _name)
    print("all ok")
