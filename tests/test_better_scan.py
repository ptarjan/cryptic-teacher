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
import set_aside



def check(ok, said):
    quiet_args(str(said), ok)


ITEM = "TheGuardian1985UKEnglish"
old = set_aside.Entry("cryptic-17232", "cryptic", "print hidden by show-through", "1985-05-10",
                      frozenset({f"{ITEM}/1985-05-10_594"}))
gale = set_aside.Entry("telegraph-5137", "telegraph", "print cut off the scan", "1942-04-11", frozenset({"IO1"}))

hand = set_aside.Entry("listener-933", "listener", S.BY_HAND, "1948-01-01", frozenset())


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
    check("5 left" in html and "3 set aside" in html, html)
    check("set aside" not in page_progress.paper_bars(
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
    coverage.claim_cut_scans(ledgers, [set_aside.Entry("book-9008", "book", S.BY_HAND, "-", frozenset())])
    check(ledgers["book"].claims == {"9:8": ("none", "by-hand"), "9:9": ("gale", "page-held")}, "its position alone")


def a_canberra_puzzle_is_counted_by_its_id():
    unit = "Trove articles read as a cryptic"
    ledgers = {"canberra": led("canberra", unit, ["canberra-870625", "canberra-870626"])}
    entry = set_aside.Entry("canberra-870625", "canberra", S.BY_HAND, "1987-06-25", frozenset())
    coverage.claim_cut_scans(ledgers, [entry])
    check(ledgers["canberra"].claims == {"canberra-870625": ("none", "by-hand"),
                                          "canberra-870626": ("gale", "page-held")}, f"{ledgers['canberra'].claims}")


def a_clue_list_set_aside_is_not_left():
    sp = progress.split([10, 0, 7, 7, 7], {}, gridless=3, aside=2)
    check(sp.piles == {"grid": 1} and sp.absent == {"by-hand": 2}, f"{sp}")


def by_hand_has_its_own_line():
    sp = progress.split([1210, 0, 2, 2, 2], {"gale/page-held": 5, "none/by-hand": 1201, "none/cut-scan": 2})
    html = page_progress.paper_bars({"listener": sp}, [0] * 6, "2027-01-01")
    check("5 left" in html and "1,203 set aside" in html and html.count("set aside") == 1, html)
    check(page_progress.outside_section({"listener": sp}) == "", "not said a second time")


def by_hand_with_a_scan_ends_on_a_new_one():
    seen = hand._replace(scans=frozenset({"AA1"}))
    rows = [{"number": 933, "file": "GALE_AA1.pdf"}, {"number": 933, "file": "GALE_BB2 (2).pdf"}]
    held = lambda some: S.held_scans(listed(seen), editions={}, pages={}, fetched={}, read=set(), listened=some)
    check(S.waiting(listed(seen), held(rows[:1])) == [seen], "the judged page leaves it set aside")
    check(S.waiting(listed(seen), held(rows)) == [], "another page of its number ends it")


def the_reasons_are_in_one_fold():
    sp = progress.split([10, 0, 2, 2, 2], {"gale/page-held": 5, "none/cut-scan": 3})
    why = set_aside.WHY["grid"]
    rows = listed(gale, old._replace(series="telegraph", id="telegraph-1", why=why),
                  old._replace(series="telegraph", id="telegraph-2", why=why), hand)
    html = page_progress.aside_fold({"telegraph": sp}, set(), rows)
    check(html.count("<details") == 1 and "<details open" not in html, f"one closed fold: {html}")
    check(f"<b>2</b> {why}" in html and set_aside.WHY["cut"] in html, f"each reason with its count: {html}")
    check(set_aside.WHY["by-hand"] not in html, "a paper with none counted says nothing")
    check("<b>1</b> " + why in page_progress.aside_fold({"telegraph": sp}, {"telegraph-1"}, rows), "not a filed one")
    check(page_progress.aside_fold({}, set(), rows) == "", "no fold with none set aside")
    check(set_aside.said(hand) == set_aside.WHY["by-hand"]
          and set_aside.said(gale) == set_aside.WHY["cut"], "a row with no why says its reason")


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
    check(entries and all(e.day and e.reason and (e.scans or e.reason == S.BY_HAND
                                                          or e.reason.endswith(set_aside.ELSEWHERE))
                          for e in entries.values()),
          "every row names its scan, or needs work by hand or another source")
    check(all(len(s.split()) <= 12 for s in set_aside.WHY.values()), "each fixed sentence short")
    check(not [e.why for e in entries.values() if len(e.why.split()) > 20 or ".py" in e.why or ".pdf" in e.why],
          "every why is a short plain sentence")
    raw = [s.split("\t") for s in set_aside.LIST.read_text(encoding="utf-8").splitlines()
           if s and not s.startswith("#")]
    check(all(r[3] for r in raw if r[1] == S.BY_HAND), "a by-hand row names its scans, or says it has none")
    check(S.by_hand("listener", listed(old, hand)) == {933}, "its numbers")
    parked = set(json.loads(scan_queue.FORM_PARKED.read_text(encoding="utf-8")))
    check(not parked & {e.id for e in entries.values() if e.reason == S.BY_HAND}, "one parked for its form is not here")


def a_puzzle_on_the_site_is_set_aside_until_finished():
    on = set_aside.on_site
    listed = {"listener-1": "why"}
    check(on("listener-1", True, False, None, listed) == "why", "a listed puzzle with no hints is set aside")
    check(on("listener-1", True, True, None, listed) is None, "answered and hinted, it no longer is")
    check(on("times-1", False, False, "numbers", {}) == set_aside.ONSITE["numbers"], "a number puzzle with no answers")
    check(on("times-1", True, False, "numbers", {}) is None, "solved, it only waits for hints")
    check(on("times-1", False, False, None, {}) is None, "with no reason it stays in its pile")


def the_on_site_list_loads_and_refuses_a_bad_line():
    check(set_aside.load_later(), "the real list loads")
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "later.tsv"
        for bad in ("listener-1\tno date\n", "listener-999999\tNot a puzzle we hold\t2027-01-01\n",
                    "listener-1079\t" + "word " * 21 + "\t2027-01-01\n"):
            path.write_text(bad)
            try:
                set_aside.load_later(path)
                check(False, f"took {bad!r}")
            except ValueError:
                pass


def the_piles_fall_by_what_is_set_aside():
    def row(n, **more):
        return {"id": f"times-{n}", "series": "times", "hasSolutions": False, "annotated": False, **more}
    rows = [row(1, later="numbers"), row(2, later="withheld", hasSolutions=True), row(3)]
    before = progress.index_counts([{**r, "later": None} for r in rows], {})["times"]
    after = progress.index_counts(rows, {})["times"]
    check(before == [3, 1, 0] and after == [3, 1, 0, 1, 0], f"only the unsolved one is set aside: {after}")
    was, now = (progress.split([10, 10, *c[:3], None, None, None, *c[3:]], {}) for c in (before, after))
    check(now.target == was.target - 1 and now.piles["answers"] == was.piles["answers"] - 1, "left falls by one")
    check(now.absent["by-hand"] == was.absent.get("by-hand", 0) + 1 and now.hinted == was.hinted, "and set aside rises by one")


counted_apart()
returned_on_a_new_scan()
ignored_once_filed()
other_reads_are_untouched()
by_hand_is_counted_apart_until_filed()
a_books_puzzle_is_counted_by_its_position()
a_canberra_puzzle_is_counted_by_its_id()
a_clue_list_set_aside_is_not_left()
by_hand_has_its_own_line()
the_reasons_are_in_one_fold()
by_hand_with_a_scan_ends_on_a_new_one()
by_hand_is_not_read_again_but_still_filed()
the_list_loads()
a_puzzle_on_the_site_is_set_aside_until_finished()
the_on_site_list_loads_and_refuses_a_bad_line()
the_piles_fall_by_what_is_set_aside()
sys.exit(1 if fails else 0)
