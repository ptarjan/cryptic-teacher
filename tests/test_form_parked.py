#!/usr/bin/env python3
"""tools/data/form_parked.json, the puzzles parked because the site cannot show their form: none is filed, their pages
are neither fetched nor read or joined again (a page printing another puzzle's solution still is), and /progress/
counts them apart from the puzzles still to come.

    python3 tests/test_form_parked.py
"""
import datetime
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import coverage
import file_gale_listener as f
import gale_listener as g
import page_progress
import progress
import puzzle_write
import scan_queue


def parked_as(numbers):
    """gale_listener.parked_numbers answering `numbers`, with no puzzle set aside by hand; returns the real one."""
    g.better_scan.by_hand = lambda series: set()
    real = g.parked_numbers
    g.parked_numbers = lambda: set(numbers)
    return real


def test_no_parked_puzzle_is_filed():
    listed = json.loads(scan_queue.FORM_PARKED.read_text(encoding="utf-8"))
    assert listed and all(why.strip() for why in listed.values())
    tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--", "puzzles/"], capture_output=True, text=True,
                             check=True).stdout.split()
    filed = {Path(p).stem for p in tracked} | {p.stem for p in (ROOT / "puzzles").glob("*/*/*.json")}
    assert not sorted(set(listed) & filed), "filed, so no longer parked: delete from tools/data/form_parked.json"


def test_filing_a_puzzle_drops_its_row():
    assert puzzle_write.FORM_PARKED == scan_queue.FORM_PARKED
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "form_parked.json"
        path.write_text(json.dumps({"listener-1": "a round grid", "listener-12": "sums"}, indent=1) + "\n")
        assert puzzle_write.unpark("listener-1", path) and not puzzle_write.unpark("listener-1", path)
        assert path.read_text() == '{\n "listener-12": "sums"\n}\n', path.read_text()


def test_a_parked_page_is_not_read_again_unless_it_reports_on_another():
    with tempfile.TemporaryDirectory() as tmp:
        inbox, store = Path(tmp) / "in", Path(tmp) / "store"
        inbox.mkdir()
        store.mkdir()
        rows = {"GALE_AA1111111111.pdf": (7, []), "GALE_AA2222222222.pdf": (7, [8]),
                "GALE_AA3333333333.pdf": (7, [5]), "GALE_AA4444444444.pdf": (5, [])}
        lines = []
        for i, (name, (number, reports)) in enumerate(rows.items()):
            (inbox / name).write_bytes(name.encode())
            lines.append(json.dumps({"sha": g.hash_of(inbox / name), "file": name, "number": number,
                                     "reports": reports, "version": g.VERSION - 1}))
        (store / g.LEDGER).write_text("\n".join(lines) + "\n")
        (inbox / "GALE_AA5555555555.pdf").write_bytes(b"never read")
        real = parked_as({7, 8})
        try:
            planned = {u["rel"] for u in g.plan(inbox, store)}
        finally:
            g.parked_numbers = real
        assert planned == {"GALE_AA3333333333.pdf", "GALE_AA4444444444.pdf", "GALE_AA5555555555.pdf"}, planned


def test_no_page_of_a_parked_puzzle_is_fetched():
    idx = [{"number": n, "title": "A", "setter": "B", "date": datetime.date(1950, 1, n)} for n in (5, 7)]
    with tempfile.TemporaryDirectory() as tmp:
        real = parked_as({7})
        try:
            assert [(n, report) for _, n, report in g.wanted(idx, Path(tmp), Path(tmp))] == [(5, False), (5, True)]
        finally:
            g.parked_numbers = real


def test_a_parked_refusal_is_not_joined_again():
    with tempfile.TemporaryDirectory() as tmp:
        store, inbox = Path(tmp) / "store", Path(tmp) / "in"
        inbox.mkdir()
        store.mkdir()
        (store / f.LEDGER).write_text(json.dumps({n: {"lacks": ["grid"], "joinKey": "old"} for n in ("5", "7")}))
        for n in (5, 7):
            (store / f"listener-{n}.json").write_text("{}")
        real = parked_as({7})
        try:
            due = f.refused_now(store, inbox)
        finally:
            g.parked_numbers = real
        assert sorted(n for ns in due.values() for n in ns) == [5], due


def parked_ledger():
    led = coverage.Ledger("listener", "numbers")
    led.exists, led.filed = {1, 2, 3, 4}, {1}
    led.claim(2, "gale", "page-held")
    led.claim(3, "gale", "page-held")
    return led


def test_the_ledger_claims_a_parked_puzzle_apart_and_never_a_filed_one():
    real = scan_queue.by_hand
    scan_queue.by_hand = lambda path: frozenset({"listener-1", "listener-2", "listener-4", "listener-99"})
    try:
        led = parked_ledger()
        coverage.claim_parked({"listener": led})
    finally:
        scan_queue.by_hand = real
    assert led.claims == {2: ("none", "no-form"), 3: ("gale", "page-held"), 4: ("none", "no-form")}, led.claims
    assert not coverage.no_source({"listener": led}), "no search for a new source files a form"


def test_progress_says_parked_puzzles_apart():
    row = [1000, None, 100, 100, 100, None, None, None]
    split = progress.split(row, {"none/no-form": 634, "none/no-source": 10, "gale/page-held": 256})
    assert split.outside == 644 and split.target == 356, split
    html = page_progress.outside_section({"listener": split})
    assert "<h2>Not in our target</h2><p><b>10</b> more puzzles were printed, but we know of no free copy" in html, html
    assert "<b>634</b> more wait for a new puzzle form on this site (number puzzles, round grids and so on)." in html, html
    assert "900 of all 1,000 puzzles" in html and html.count("new puzzle form on this site") == 1, html
    alone = page_progress.outside_section({"listener": progress.split(row, {"none/no-form": 634})})
    assert "no free copy" not in alone and "<b>634</b> wait for a new puzzle form" in alone, alone


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")
