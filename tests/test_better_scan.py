"""Puzzles whose only scan cannot be read whole are counted apart until a better one turns up, and those that need work
by hand until they are filed (tools/better_scan.py)."""
import json
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
from _check import quiet_args, fails

import better_scan as S
import coverage
import coverage_plans
import file_gale_listener
import gale_listener
import page_progress
import progress
import scan_queue



def check(ok, said):
    quiet_args(str(said), ok)


ITEM = "TheGuardian1985UKEnglish"
old = S.Entry("cryptic-17232", "cryptic", "print hidden by show-through", "1985-05-10", frozenset({f"{ITEM}/1985-05-10_594"}))
gale = S.Entry("telegraph-5137", "telegraph", "print cut off the scan", "1942-04-11", frozenset({"IO1"}))

hand = S.Entry("listener-933", "listener", S.BY_HAND, "1948-01-01", frozenset())


def listed(*entries):
    return {e.id: e for e in entries}


def led(series, unit, keys, filed=()):
    out = coverage.Ledger(series, unit)
    out.exists, out.filed = set(keys), set(filed)
    for k in keys:
        out.claims[k] = ("gale", "page-held")
    return out


def counted_apart():
    ledgers = {"cryptic": led("cryptic", "numbers", [17232, 17233]),
               "telegraph": led("telegraph", "print dates", ["1942-04-11"])}
    coverage.claim_cut_scans(ledgers, [old, gale])
    check(ledgers["cryptic"].claims[17232] == ("none", "cut-scan"), "numbered puzzle set aside")
    check(ledgers["cryptic"].claims[17233] == ("gale", "page-held"), "its neighbour is not")
    check(ledgers["telegraph"].claims["1942-04-11"] == ("none", "cut-scan"), "dated puzzle set aside")
    check(coverage_plans.outside("none", "cut-scan"), "outside the target")
    sp = progress.split([10, 0, 2, 2, 2],
                        {"gale/page-held": 5, "none/cut-scan": 3})
    check(sp.absent.get("cut-scan") == 3 and sum(sp.piles.values()) == 5, f"not in left: {sp}")
    html = page_progress.paper_bars({"cryptic": sp}, [0] * 6, "2027-01-01")
    check("5 left" in html and "3 need a better scan" in html, html)
    check("better scan" not in page_progress.paper_bars(
        {"cryptic": progress.Split(1, {"read": 2}, {})}, [0] * 6, "2027-01-01"), "nothing for a paper with none")
    outside = page_progress.outside_section({"cryptic": sp})
    check(outside == "", f"not said a second time: {outside}")


def returned_on_a_new_scan():
    held = {old.id: {f"{ITEM}/1985-05-10_594"}, gale.id: {"IO1", "IO2"}}
    check(S.waiting(listed(old, gale), held) == [old], "a scan beyond those judged ends the setting aside")
    names = {ITEM: "cryptic", "GaleX": "telegraph"}
    left = S.leaves_alone(listed(old, gale), held, lambda e: False, series_of=names.get)
    check(left(f"{ITEM}/1985-05-10_594"), "the judged scan is not read again")
    check(not left("TheGuardian1984UKEnglish/1985-05-10"), "a new archive.org edition is read")
    check(not left("GaleX/1942-04-11"), "the day with a new Gale scan is read")
    read = {f"{ITEM}/1985-05-10_594", "TheGuardian1984UKEnglish/1985-05-10"}
    check("TheGuardian1984UKEnglish/1985-05-10" in
          S.held_scans(listed(old), editions={}, pages={}, fetched={}, read=read)[old.id], "editions held")


def ignored_once_filed():
    ledgers = {"cryptic": led("cryptic", "numbers", [17232], filed=[17232])}
    coverage.claim_cut_scans(ledgers, [old])
    check(ledgers["cryptic"].claims[17232] == ("gale", "page-held"), "a filed puzzle is not set aside")
    left = S.leaves_alone(listed(old), {old.id: set(old.scans)}, lambda e: True, series_of=lambda item: "cryptic")
    check(not left(f"{ITEM}/1985-05-10_594"), "nor is its page left unread")


def other_reads_are_untouched():
    reads = [{"rel": "TheGuardian1984UKEnglish/1800-01-01"}]
    check(S.reads_wanted(reads) == reads, "a plan with none of their pages lists no scans")


def by_hand_is_counted_apart_until_filed():
    ledgers = {"listener": led("listener", "numbers", [933, 934])}
    coverage.claim_cut_scans(ledgers, [hand])
    check(ledgers["listener"].claims == {933: ("none", "by-hand"), 934: ("gale", "page-held")}, "only its own puzzle")
    check(coverage_plans.outside("none", "by-hand"), "outside the target")
    check("listener" not in coverage.no_source(ledgers), "no new source is looked for")
    ledgers["listener"].filed.add(933)
    ledgers["listener"].claims[933] = ("gale", "page-held")
    coverage.claim_cut_scans(ledgers, [hand])
    check(ledgers["listener"].claims[933] == ("gale", "page-held"), "one filed is not set aside")
    check(S.waiting(listed(hand), {hand.id: {"IO9"}}) == [hand], "another scan does not file it")
    check(not S.leaves_alone(listed(hand), {}, lambda e: False, series_of=lambda item: "listener")("GaleX/1948-01-01"),
          "an edition of its day is read for its other puzzles")


def a_books_puzzle_is_counted_by_its_position():
    ledgers = {"book": led("book", "book positions", ["9:8", "9:9"])}
    coverage.claim_cut_scans(ledgers, [S.Entry("book-9008", "book", S.BY_HAND, "-", frozenset())])
    check(ledgers["book"].claims == {"9:8": ("none", "by-hand"), "9:9": ("gale", "page-held")}, "its position alone")


def by_hand_has_its_own_line():
    sp = progress.split([1210, 0, 2, 2, 2], {"gale/page-held": 5, "none/by-hand": 1201, "none/cut-scan": 2})
    html = page_progress.paper_bars({"listener": sp}, [0] * 6, "2027-01-01")
    check("5 left" in html and "1,201 set aside" in html and "2 need a better scan" in html, html)
    check(page_progress.outside_section({"listener": sp}) == "", "not said a second time")


def by_hand_is_not_read_again_but_still_filed():
    with tempfile.TemporaryDirectory() as tmp:
        inbox, store = Path(tmp) / "in", Path(tmp) / "store"
        inbox.mkdir()
        store.mkdir()
        rows = []
        for name, number in (("GALE_AA1111111111.pdf", 933), ("GALE_AA2222222222.pdf", 934)):
            (inbox / name).write_bytes(name.encode())
            rows.append(json.dumps({"sha": gale_listener.hash_of(inbox / name), "file": name, "number": number,
                                    "reports": [], "version": gale_listener.VERSION - 1}))
        (store / gale_listener.LEDGER).write_text("\n".join(rows) + "\n")
        (store / file_gale_listener.LEDGER).write_text(json.dumps({"933": {"lacks": ["grid"], "joinKey": "old"}}))
        (store / "listener-933.json").write_text("{}")
        real, S.by_hand = S.by_hand, lambda series: {933}
        try:
            planned = {u["rel"] for u in gale_listener.plan(inbox, store)}
            due = file_gale_listener.refused_now(store, inbox)
        finally:
            S.by_hand = real
    check(planned == {"GALE_AA2222222222.pdf"}, f"its page is not read again: {planned}")
    check([n for ns in due.values() for n in ns] == [933], f"the filer tries it again: {due}")


def the_list_loads():
    entries = S.load()
    check(entries and all(e.day and e.reason and (e.scans or e.reason == S.BY_HAND or e.reason.endswith(S.ELSEWHERE))
                          for e in entries.values()),
          "every row names its scan, or needs work by hand or another source")
    check(S.by_hand("listener", listed(old, hand)) == {933}, "its numbers")
    parked = set(json.loads(scan_queue.FORM_PARKED.read_text(encoding="utf-8")))
    check(not parked & {e.id for e in entries.values() if e.reason == S.BY_HAND}, "one parked for its form is not here")


counted_apart()
returned_on_a_new_scan()
ignored_once_filed()
other_reads_are_untouched()
by_hand_is_counted_apart_until_filed()
a_books_puzzle_is_counted_by_its_position()
by_hand_has_its_own_line()
by_hand_is_not_read_again_but_still_filed()
the_list_loads()
sys.exit(1 if fails else 0)
