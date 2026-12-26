#!/usr/bin/env python3
"""The release rule (tools/solutions_wanted.py): the hold list, the mostly answered, the full corpus the state needs."""
import datetime
import json
from pathlib import Path
import sys

import _path  # puts tools/ on sys.path
import _planner  # the hold cases ask the planner: no live list, and no fixture counts as recent
from _check import report, wrong
import solutions_wanted as sw


def no_answers(pid):
    """The tests' answer count: no puzzle file is read (an id like times-1 may well be filed in a full checkout)."""
    return None


def self_test_hold():
    """The failures of the COLD_HOLD checks: each line's own date, a hold whatever the status, the lines refused, the
    mostly-answered release and --tsv being list only, all on temp paths (module attributes are set on the imported
    module, the one prereset_plan.cold_hold calls, and put back). Nothing here reads the live list or the live state."""
    import importlib
    import tempfile
    sw = importlib.import_module("solutions_wanted")
    import prereset_plan
    d = datetime.date
    bad = []
    day = "1950-01-02"
    rows = [{"id": "times-1", "date": day}, {"id": "times-2", "date": day}, {"id": "times-3", "date": day},
            {"id": "book-1"}, {"id": "times-4", "date": day}, {"id": "times-5", "date": day, "hasSolutions": True}]
    cl = [{"id": r["id"], "series": r["id"].split("-")[0], "status": "c", "edition": "e", "how": ""} for r in rows]
    cl[3]["status"] = "n"
    every = {r["id"] for r in rows}
    saved = (sw.COLD_HOLD, sw.state_path, sw.refresh, sw.classify_rows, prereset_plan.held_rows, sys.argv)
    try:
        with tempfile.TemporaryDirectory() as t:
            lst, st, live = Path(t) / "hold.tsv", Path(t) / "s.json", Path(t) / "live.json"
            before, short, end = d(2030, 5, 2), d(2030, 5, 20), d(2030, 6, 1)
            # times-1 and book-1 (status n) listed, times-4 a listed hand request, times-5 listed with answers;
            # times-2 has an earlier date of its own; times-3 is off the list.
            lst.write_text(f"times-1\t{end}\ta\ntimes-2\t{short}\tb\nbook-1\t{end}\tc\ntimes-4\t{end}\td\n"
                           f"times-5\t{end}\te\n", encoding="utf-8")
            sw.COLD_HOLD, sw.state_path = lst, lambda: live
            listed = every - {"times-3"}
            for today, want in ((before, listed), (short, listed - {"times-2"}), (end, set()), (d(2999, 1, 1), set())):
                if wrong(set(sw.held_list(today)) != want):
                    bad.append(("held_list by each line's date", str(today), sorted(sw.held_list(today))))
            # A listed puzzle waits whatever its status, and each line lets go on its date with no new refresh.
            sw.refresh(rows, today=before, state=st, classified=cl, answered=no_answers)
            for today, want in ((before, {"times-3"}), (short, {"times-3", "times-2"}), (end, every)):
                if wrong(sw.released(rows, today, st) != want):
                    bad.append(("released by the list", str(today), sorted(sw.released(rows, today, st))))
            # A recent listed puzzle waits too.
            recent = [{"id": "times-1", "date": d.today().isoformat()}]
            if wrong(sw.released(recent, before, st)):
                bad.append("a recent puzzle slipped through the list")
            # A state that never saw the puzzles (filed since, or missing from the index it was made off), or none at
            # all, holds nothing: only the list does. 386 puzzles filed in a day once waited for a refresh to name them.
            old = Path(t) / "old.json"
            old.write_text(json.dumps({"at": 0, "mostly": {}}))
            for name in (old, Path(t) / "none.json"):
                if wrong(sw.released(rows, before, name) != {"times-3"}):
                    bad.append(("a puzzle the state has not seen waits by the list alone", sorted(sw.released(rows, before, name))))
            # The burn's gate: listed puzzles stay held, the hand request and the puzzle with answers do not.
            cur = Path(t) / "cur.json"   # the state the gate reads: a copy, so refresh(state=st) is no live write
            far = d(9999, 1, 1)
            lst.write_text("".join(f"{i}\t{far}\twhy\n" for i in sorted(listed)), encoding="utf-8")
            sw.refresh(rows, today=before, state=st, classified=cl, answered=no_answers)
            cur.write_text(st.read_text())
            sw.state_path = lambda: cur
            got = prereset_plan.cold_hold(rows, asked=["times-4"])
            if wrong(got != {"times-1", "times-2", "book-1"}):
                bad.append(("cold_hold with the list", got))
            # A line with no valid date is reported and is no hold.
            lst.write_text("times-1\trecover: a\ntimes-2\t2030-13-01\tb\ntimes-3\t\tc\nbook-1\t20300601\td\n"
                           f"times-4\t{end}\t\n\ntimes-5\t{end}\te\ntimes-5\t{end}\tf\n", encoding="utf-8")
            if wrong(len(sw.hold_errors()) != 7 or set(sw.held_list(before)) != {"times-5"}):
                bad.append(("lines without a valid date", sw.hold_errors(), sorted(sw.held_list(before))))
            # A full hold (`all`) stops hints and solves, hand requests too; a line without it stops the cold solve
            # alone; an expired one stops neither; the ledger's cached answer notices an edit at once.
            bad += self_test_full(sw, prereset_plan, lst, Path(t) / "skipped.json")
            # An empty list holds nothing.
            lst.write_text("")
            sw.refresh(rows, today=before, state=st, classified=cl, answered=no_answers)
            if wrong(sw.released(rows, before, st) != every or sw.hold_errors()):
                bad.append("an empty list holds nothing")
            # The rules' signature: stable, and changed by this file's list or the day; refresh records it.
            if wrong(sw.rules_sig(before) != sw.rules_sig(before) or sw.rules_sig(before) == sw.rules_sig(end)):
                bad.append("rules_sig follows the day")
            was = sw.rules_sig(before)
            lst.write_text(f"times-1\t{end}\ta\n")
            if wrong(sw.rules_sig(before) == was):
                bad.append("rules_sig follows the hold list")
            sw.refresh(rows, today=before, state=st, classified=cl, answered=no_answers)
            if wrong(json.loads(st.read_text()).get("sig") != sw.rules_sig(before)):
                bad.append("the state records the rules' signature")
            bad += self_test_mostly(sw, rows, cl, Path(t))
            # --tsv lists and writes no state.
            def boom(*a, **k):
                raise AssertionError("--tsv refreshed the state")
            sw.refresh, prereset_plan.held_rows = boom, lambda: []
            sw.classify_rows = lambda held, *a: cl[:1]
            sys.argv = ["solutions_wanted.py", "--tsv", str(Path(t) / "want.tsv")]
            before_text = cur.read_text()
            try:
                rc = sw.main()
            except AssertionError as err:
                rc = err
            if wrong(rc != 0 or live.exists() or cur.read_text() != before_text or not (Path(t) / "want.tsv").exists()):
                bad.append(("--tsv is list only", rc))
    finally:
        sw.COLD_HOLD, sw.state_path, sw.refresh, sw.classify_rows, prereset_plan.held_rows, sys.argv = saved
    return [("hold",) + (b if isinstance(b, tuple) else (b,)) for b in bad]


def self_test_full(sw, prereset_plan, lst, cache):
    """The failures of the full hold, on the temp list `lst` self_test_hold points sw.COLD_HOLD at."""
    import failed_inputs
    bad = []
    past, far = datetime.date(2000, 1, 1), datetime.date(9999, 1, 1)
    ids = ["times-1", "times-2", "times-3"]
    none = {"annotate": {}, "solve": {}}

    def ask():
        return failed_inputs.skipped_all(none, now=1000, cache=cache)

    def queued(got):
        rows = [{"id": i, "series": "times", "annotated": False, "hasSolutions": True} for i in ids]
        return sorted(p["id"] for p in prereset_plan.backlog(rows, got["annotate"], got["solve"]))

    lst.write_text("")
    if wrong(ask() != {"annotate": [], "solve": []}):
        bad.append("no hold, nothing skipped")
    lst.write_text(f"times-1\t{far}\twhy\tall\ntimes-2\t{far}\twhy\ntimes-3\t{past}\twhy\tall\n", encoding="utf-8")
    got = ask()   # the same ledger, cache and clock: only the list changed
    if wrong(sw.hold_errors() or got != {"annotate": ["times-1"], "solve": ["times-1"]}):
        bad.append(("full hold skipped", got, sw.hold_errors()))
    if wrong(queued(got) != ["times-2", "times-3"]):
        bad.append(("a full hold keeps hints off the queue", queued(got)))
    if wrong(set(sw.held_list()) != {"times-1", "times-2"}):
        bad.append(("cold solve holds", sorted(sw.held_list())))
    if wrong(failed_inputs.skipped(none, "annotate", ["times-2", "times-3"]) or failed_inputs.failed(none, "solve")):
        bad.append("only= and the ledger's own failures")
    drop = prereset_plan.waiting_ids(ids, ("times-2",), ("times-1",), {}, full=failed_inputs.full_held(ids))
    if wrong(drop != ["times-1"]):
        bad.append(("the re-plan drops a full hold, a hand request too", drop))
    if wrong(prereset_plan.waiting_ids(ids, ("times-1",), (), {}, full={"times-1"})):
        bad.append("a run under way is not dropped")
    lst.write_text(f"times-1\t{far}\twhy\tAll\ntimes-2\t{far}\twhy\t\ntimes-3\t{far}\twhy\tall\tx\n", encoding="utf-8")
    if wrong(len(sw.hold_errors()) != 3):
        bad.append(("a fourth column other than `all` is refused", sw.hold_errors()))
    return bad


def self_test_mostly(sw, rows, cl, tmp):
    """The failures of the mostly-answered release: a puzzle with at least 80% of its answers is released though it is
    listed, whatever its status, one below it is not, and the count reads the puzzle file, not the index."""
    bad = []
    st = tmp / "mostly.json"
    lst = tmp / "mostly_hold.tsv"
    today = datetime.date(2030, 5, 2)
    lst.write_text("".join(f"times-{n}\t2030-06-01\twhy\n" for n in (1, 2, 4)), encoding="utf-8")
    saved = sw.COLD_HOLD
    sw.COLD_HOLD = lst
    try:
        counts = {"times-1": (8, 10), "times-2": (7, 10), "times-3": (10, 10), "times-4": (9, 10), "times-5": None}
        cs = [dict(c, status="a" if c["id"] == "times-4" else "c") for c in cl if c["id"] != "book-1"]
        rows = [r for r in rows if r["id"] != "book-1"]
        sw.refresh(rows, today=today, state=st, classified=cs, answered=counts.get)
        got = sw.released(rows, today, st)
        if wrong(got != {"times-1", "times-3", "times-4", "times-5"}):
            bad.append(("mostly answered", sorted(got), "want times-1 (80% and listed), times-3, the listed status a times-4 and unlisted times-5"))
        if wrong(sw.mostly_ids(st) != {"times-1", "times-3", "times-4"}):
            bad.append(("the state records the mostly answered ids", sorted(sw.mostly_ids(st))))
    finally:
        sw.COLD_HOLD = saved
    for pair, want in (((0, 0), False), ((4, 5), True), ((79, 100), False), ((80, 100), True), (None, False)):
        if wrong(sw.mostly_answered(pair) is not want):
            bad.append(("mostly_answered", pair))
    # answered_count reads the puzzle file (a scan-filed puzzle lists no blanks) and counts only the source's answers.
    import puzzle_paths
    import fetch_puzzle
    saved_find, saved_read = puzzle_paths.find, fetch_puzzle.read_puzzle_file
    ent = lambda n, sol: {"number": n, "direction": "across", "solution": sol}
    files = {"a-1": {"id": "a-1", "entries": [ent(1, "ABC"), ent(2, ""), ent(3, "DEF"), ent(4, "GHI")]},
             "a-2": {"id": "a-2", "entries": []}}
    puzzle_paths.find = lambda pid: pid if pid in files else None
    fetch_puzzle.read_puzzle_file = lambda path: files[path]
    try:
        if wrong(sw.answered_count("a-1") != (3, 4) or sw.answered_count("a-2") is not None or sw.answered_count("a-9") is not None):
            bad.append(("answered_count", sw.answered_count("a-1"), sw.answered_count("a-2"), sw.answered_count("a-9")))
    finally:
        puzzle_paths.find, fetch_puzzle.read_puzzle_file = saved_find, saved_read
    return [(b if isinstance(b, tuple) else (b,)) for b in bad]


def self_test():
    bad = []
    for listed, mostly, want in ((False, False, True), (True, False, False), (True, True, True), (False, True, True)):
        if wrong(sw.releasable(listed, mostly) != want):
            bad.append(("releasable", listed, mostly, want))
    errors = sw.hold_errors()
    if wrong(errors):
        bad.append(("cold_hold.tsv", errors))
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        st = Path(t) / "s.json"
        if wrong(sw.released([{"id": "times-9", "date": datetime.date.today().isoformat()}], state=st) != {"times-9"}):
            bad.append("a recent prize puzzle stays cold-solvable")
    import subprocess
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["git", "init", "-q", t], check=True)
        if wrong(not sw.full_corpus(t)):
            bad.append("a plain repo is the full corpus")
        subprocess.run(["git", "config", "core.sparseCheckout", "true"], cwd=t, check=True)
        if wrong(sw.full_corpus(t)):
            bad.append("a sparse checkout is not")
        try:
            sw.require_full_corpus(None, t)
            refused = False
        except RuntimeError:
            refused = True
        if wrong(not refused):
            bad.append("a sparse tree wrote the live state")
        sw.require_full_corpus(Path(t) / "s.json", t)   # a state elsewhere is not the live one
    # The live state is written only from a tree whose puzzles/index.json has rows (the main checkout has none).
    for body, writes in ((None, False), ('{"puzzles": [], "unlisted": []}', False), ("not json", False),
                         ('{"puzzles": [{"id": "times-1"}]}', True)):
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(["git", "init", "-q", t], check=True)
            if body is not None:
                (Path(t) / "puzzles").mkdir()
                (Path(t) / "puzzles" / "index.json").write_text(body)
            try:
                sw.require_full_corpus(None, t)
                wrote = True
            except RuntimeError:
                wrote = False
            if wrong(wrote != writes):
                bad.append(("live state write with the index", body, wrote))
            sw.require_full_corpus(Path(t) / "s.json", t)   # a test's state needs no index
    bad += self_test_hold()
    if wrong(sw.family("GaleFT1972UKEnglish") != "ftcryptic" or sw.family("GaleSundayTimes1990UKEnglish") != "sundaytimes"):
        bad.append("family")
    fx = {"laid": set(), "read": {("times", "1975-01-02")}, "docs": {"TTDA/1975-01-01": "Gale has no issue that day",
                                                                     "TTDA/1976-03-03": "no crossword in the issue's contents"}}
    for day, want in (("1974-12-31", "c"), ("1976-03-02", "u"), ("2019-06-06", "u")):
        if wrong(sw.classify({"id": "times-0", "date": day}, fx)["status"] != want):
            bad.append(("classify", day, want))
    for b in bad:
        print("FAIL solutions_wanted", b, file=sys.stderr)


if __name__ == "__main__":
    sys.exit(report("solutions_wanted", globals()))
