"""Puzzles whose only scan cannot be read whole are counted apart until a better one turns up
(tools/better_scan.py)."""
import sys

import _path  # puts tools/ on sys.path
from _check import quiet_args, fails

import better_scan as S
import coverage
import coverage_plans
import page_progress
import progress



def check(ok, said):
    quiet_args(str(said), ok)


ITEM = "TheGuardian1985UKEnglish"
old = S.Entry("cryptic-17232", "cryptic", "print hidden by show-through", "1985-05-10", frozenset({f"{ITEM}/1985-05-10_594"}))
gale = S.Entry("telegraph-5137", "telegraph", "print cut off the scan", "1942-04-11", frozenset({"IO1"}))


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


def the_list_loads():
    entries = S.load()
    check(entries and all(e.scans and e.day and e.reason for e in entries.values()), "every row names its scan")


counted_apart()
returned_on_a_new_scan()
ignored_once_filed()
other_reads_are_untouched()
the_list_loads()
sys.exit(1 if fails else 0)
