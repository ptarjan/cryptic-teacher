#!/usr/bin/env python3
"""The planner's rows and its time: index rows re-read only where files changed, and a section that may run out of time."""
import os
from pathlib import Path
import sys
import time

import _path  # puts tools/ on sys.path
from _check import report, wrong
from _planner import _row
import prereset_plan as pp

def fresh_self_test():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        old, new, added = d / "quiptic-71.json", d / "quiptic-72.json", d / "sundaytough-2.json"
        for f in (old, new, added):
            f.write_text("{}")
        index = d / "index.json"
        index.write_text("{}")
        os.utime(old, (1000, 1000))
        os.utime(index, (2000, 2000))
        os.utime(new, (3000, 3000))
        os.utime(added, (3000, 3000))
        rows = [_row("quiptic-71", "2001-03-26"), _row("quiptic-72", "2001-04-02")]
        reread = []

        def row_of(f):
            reread.append(Path(f).stem)
            return _row(Path(f).stem, "2022-01-01", annotated=Path(f).stem == "quiptic-72")
        got = pp.fresh_rows(rows, index, [old, new, added], row_of)
        want = [("quiptic-71", False), ("quiptic-72", True), ("sundaytough-2", False)]
        if wrong([(r["id"], r["annotated"]) for r in got] != want or sorted(reread) != ["quiptic-72", "sundaytough-2"]):
            print(f"FAIL fresh_rows: {[(r['id'], r['annotated']) for r in got]}, re-read {reread} "
                  f"(want {want}, re-read the two newer than the index)", file=sys.stderr)
        got = pp.fresh_rows(rows, index, [old, added], row_of)
        if wrong("quiptic-72" in [r["id"] for r in got]):
            print("FAIL fresh_rows kept a row whose puzzle file is gone", file=sys.stderr)
        if wrong(pp.fresh_rows(rows, d / "missing.json", [old, new, added], row_of) is not rows):
            print("FAIL fresh_rows without an index should return the rows as they are", file=sys.stderr)


def incremental_self_test():
    """A re-plan after the first reads only what git says changed: no corpus
    walk and no re-read of the rest."""
    import subprocess
    import tempfile
    walks, reread = [], []
    real_walk = vars(pp)["corpus_mtimes"]

    def counting_walk(tree):
        walks.append(tree)
        return real_walk(tree)

    def row_of(f):
        reread.append(Path(f).stem)
        return _row(Path(f).stem, "2022-01-01", annotated=True)

    def git(d, *a):
        subprocess.run(["git", "-C", str(d), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                       check=True, capture_output=True)

    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        tree = d / "puzzles"
        (tree / "quiptic" / "2001").mkdir(parents=True)
        for n in (71, 72, 73):
            (tree / "quiptic" / "2001" / f"quiptic-{n}.json").write_text("{}")
        index = tree / "index.json"
        index.write_text("{}")
        os.utime(index, (1000, 1000))
        git(d, "init", "-q")
        git(d, "add", "-A")
        git(d, "commit", "-q", "-m", "one")
        state = d / "state.json"
        rows = [_row("quiptic-71", "2001-03-26")]
        vars(pp)["corpus_mtimes"] = counting_walk
        try:
            pp.fresh_rows(rows, index, None, row_of, state)
            first = (len(walks), sorted(reread))
            walks.clear(), reread.clear()
            got = pp.fresh_rows(rows, index, None, row_of, state)
            idle = (len(walks), sorted(reread), len(got))
            (tree / "quiptic" / "2001" / "quiptic-72.json").write_text('{"a": 1}')
            git(d, "commit", "-q", "-am", "annotate 72")
            walks.clear(), reread.clear()
            got = pp.fresh_rows(rows, index, None, row_of, state)
            after = (len(walks), sorted(reread), [r["id"] for r in got if r["annotated"]])
            (tree / "quiptic" / "2001" / "quiptic-73.json").unlink()
            git(d, "commit", "-q", "-am", "rename 73 away")
            walks.clear(), reread.clear()
            got = pp.fresh_rows(rows, index, None, row_of, state)
            ids = [r["id"] for r in got]
            git(d, "commit", "-q", "--allow-empty", "-m", "later")
            got2 = pp.fresh_rows(rows, index, None, row_of, state)
            if wrong("quiptic-73" in ids or "quiptic-73" in [r["id"] for r in got2] or walks):
                print(f"FAIL incremental fresh_rows kept a deleted file's row: {ids} "
                      f"{[r['id'] for r in got2]} walks {walks}", file=sys.stderr)
        finally:
            vars(pp)["corpus_mtimes"] = real_walk
    want = [(1, ["quiptic-71", "quiptic-72", "quiptic-73"]), (0, [], 3),
            (0, ["quiptic-72"], ["quiptic-71", "quiptic-72", "quiptic-73"])]
    if wrong([first, idle, after] != want):
        print(f"FAIL incremental fresh_rows: {[first, idle, after]} (want {want}: one walk the "
              "first time, then only the committed change read, no walk)", file=sys.stderr)


def best_effort_self_test():
    """best_effort(): a cold cache's stop gives `empty`, fn runs under its
    share of the time left, and CT_DEADLINE is the caller's again after."""
    import budget
    saved = os.environ.get("CT_DEADLINE")
    os.environ["CT_DEADLINE"] = str(time.time() + 100)
    try:
        def cold():
            raise budget.Stopped(0)
        if wrong(pp.best_effort("t", cold, "empty", 0.5) != "empty"):
            print("FAIL best_effort: a stopped fn did not give `empty`; a cold cache "
                  "would sink the whole re-plan", file=sys.stderr)

        def gone():
            raise FileNotFoundError(2, "No such file or directory", "puzzles/x.json")
        if wrong(pp.best_effort("t", gone, "empty", 0.5) != "empty"):
            print("FAIL best_effort: a puzzle file gone mid-read did not give `empty`", file=sys.stderr)
        whole = os.environ["CT_DEADLINE"]
        got = pp.best_effort("t", budget.left, None, 0.5)
        if wrong(not (got is not None and 40 < got <= 50 and os.environ["CT_DEADLINE"] == whole)):
            print(f"FAIL best_effort: fn saw {got}s left (want ~50 of 100) or CT_DEADLINE "
                  f"was not restored ({os.environ['CT_DEADLINE']} vs {whole})", file=sys.stderr)
    finally:
        if saved is None:
            os.environ.pop("CT_DEADLINE", None)
        else:
            os.environ["CT_DEADLINE"] = saved


def deadline(at):
    """CT_DEADLINE set to `at` (None: none), and what puts it back."""
    was = os.environ.pop("CT_DEADLINE", None)
    if at is not None:
        os.environ["CT_DEADLINE"] = str(at)

    def back():
        os.environ.pop("CT_DEADLINE", None)
        if was is not None:
            os.environ["CT_DEADLINE"] = was
    return back


def out_of_time_self_test():
    """fresh_rows() past its deadline keeps what it read, and says what it did not: the next pass reads those alone. A
    re-plan killed part way used to begin the same 470 files again, each time (12-27)."""
    import subprocess
    import tempfile
    import budget
    real, back = pp.READ_PART, deadline(0)
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "puzzles" / "quiptic" / "2001").mkdir(parents=True)
        for n in range(1, 6):
            (d / "puzzles" / "quiptic" / "2001" / f"quiptic-{n}.json").write_text("{}")
        index, state, read = d / "puzzles" / "index.json", d / "state.json", []
        index.write_text("{}")
        os.utime(index, (1000, 1000))
        for args in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "one"]):
            subprocess.run(["git", "-C", str(d), *args], check=True, capture_output=True)
        rows = [_row(f"quiptic-{n}", "2001-01-01") for n in range(1, 6)]

        def row_of(f):
            read.append(Path(f).stem)
            return _row(Path(f).stem, "2001-01-01", annotated=True)

        def one_pass(**kw):
            read.clear()
            try:
                got = pp.fresh_rows(rows, index, None, row_of, state, **kw)
            except budget.Stopped:
                return "stopped", len(read)
            return sum(r["annotated"] for r in got), len(got), len(read)
        pp.READ_PART = 2
        try:
            unread = set()
            first, on_record = one_pass(unread=unread), pp.rows_on_record(rows, index, state)
            if wrong(first != (2, 5, 2) or unread != {"quiptic-3", "quiptic-4", "quiptic-5"}):
                print(f"FAIL fresh_rows out of time: {first}, unread {sorted(unread)} (want 2 of 5 read, the other 3 named)",
                      file=sys.stderr)
            if wrong(sum(r["annotated"] for r in on_record) != 2 or len(on_record) != 5):
                print(f"FAIL rows_on_record: {on_record} (want the 2 rows read, and the index's 3)", file=sys.stderr)
            if wrong(one_pass() != ("stopped", 2)):
                print("FAIL fresh_rows out of time, its caller not told of unread rows: it must stop", file=sys.stderr)
            if wrong((last := one_pass(unread=set())) != (5, 5, 1)):
                print(f"FAIL fresh_rows' third pass: {last} (want the 1 file left read, all 5 rows new)", file=sys.stderr)
            # Killed in its second part, with time to spare: the first is kept.
            state.unlink()
            os.environ.pop("CT_DEADLINE")
            whole = row_of

            def row_of(f):
                if len(read) == 3:
                    raise KeyboardInterrupt
                return whole(f)
            try:
                one_pass()
            except KeyboardInterrupt:
                pass
            row_of = whole
            if wrong((after := one_pass()) != (5, 5, 3)):
                print(f"FAIL fresh_rows after a pass killed in its second part: {after} (want 3 files read, 5 rows new)", file=sys.stderr)
        finally:
            pp.READ_PART = real
            back()


def read_changed_self_test():
    """A re-plan reads no changed file and names each; read_changed() reads them, and says when one may join the queue."""
    import contextlib
    import io
    import subprocess
    import tempfile
    import index_store
    listed, back = index_store.listed_rows, deadline(time.time() + 100)
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        folder = d / "puzzles" / "quiptic" / "2001"
        folder.mkdir(parents=True)
        for n in range(1, 4):
            (folder / f"quiptic-{n}.json").write_text("{}")
        index, state, joined, read = d / "puzzles" / "index.json", d / "state.json", d / "joined", []
        index.write_text("{}")
        os.utime(index, (1000, 1000))
        git = ["git", "-C", str(d), "-c", "user.name=t", "-c", "user.email=t@t"]
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "one"]):
            subprocess.run([*git, *args], check=True, capture_output=True)
        rows, hinted = [_row(f"quiptic-{n}", "2001-01-01") for n in (1, 2)], True   # 3 was filed since the index

        def row_of(f):
            read.append(Path(f).stem)
            return _row(Path(f).stem, "2001-01-01", annotated=hinted)

        def reads():
            read.clear()
            joined.unlink(missing_ok=True)
            with contextlib.redirect_stderr(io.StringIO()):
                pp.read_changed(joined, index, state, row_of, lambda ids: {})
            return sorted(read), joined.exists()
        try:
            index_store.listed_rows = lambda path: rows
            unread = set()
            got = pp.fresh_rows(rows, index, None, row_of, state, unread=unread, look=False)
            if wrong(read or unread != {"quiptic-1", "quiptic-2", "quiptic-3"} or len(got) != 2):
                print(f"FAIL fresh_rows, look=False: read {read}, unread {sorted(unread)}, {len(got)} rows", file=sys.stderr)
            if wrong((first := reads()) != (["quiptic-1", "quiptic-2", "quiptic-3"], False)):
                print(f"FAIL read_changed: {first} (want all 3 read, none to join: all are hinted)", file=sys.stderr)
            (folder / "quiptic-4.json").write_text("{}")
            for args in (["add", "-A"], ["commit", "-qm", "two"]):
                subprocess.run([*git, *args], check=True, capture_output=True)
            hinted, unread = False, set()
            pp.fresh_rows(rows, index, None, row_of, state, unread=unread, look=False)
            if wrong(unread != {"quiptic-4"}):
                print(f"FAIL fresh_rows, look=False, after a read: unread {sorted(unread)} (want the new one)", file=sys.stderr)
            if wrong((second := reads()) != (["quiptic-4"], True)):
                print(f"FAIL read_changed of a new puzzle: {second} (want it alone read, and a plan made due)", file=sys.stderr)
            ids = {r["id"] for r in pp.rows_on_record(rows, index, state)}
            if wrong("quiptic-4" not in ids or reads() != ([], False)):
                print(f"FAIL read_changed kept {sorted(ids)}, or read one twice", file=sys.stderr)
            # Read at an earlier pass and not queued yet, it joins by the backlog's own judgement, the rest taken as known.
            import failed_inputs
            real, asked = (pp.plan_backlog, failed_inputs.skipped_all, failed_inputs.load), []

            def plan_backlog(annotate, solve, rows, known):
                asked.append((annotate, solve, len(rows), known & {"quiptic-3", "quiptic-4", "quiptic-9"}))
                return ["quiptic-4", "quiptic-9"], []
            queued, joining = d / "queued", d / "joining"

            def joins(have, due="quiptic-4\n"):
                queued.write_text(have)
                joining.unlink(missing_ok=True)
                (d / "joining_due").write_text(due)
                with contextlib.redirect_stderr(io.StringIO()):
                    pp.read_changed(joined, index, state, row_of, lambda ids: {}, queued, joining)
                return joining.read_text().split() if joining.exists() else None
            pp.plan_backlog = plan_backlog
            failed_inputs.load, failed_inputs.skipped_all = dict, lambda ledger: {"annotate": ["a"], "solve": ["s"]}
            try:
                if wrong((got := joins("quiptic-9\n")) != ["quiptic-4"] or asked != [("a", "s", 4, {"quiptic-9"})]):
                    print(f"FAIL read_changed joins {got}, the backlog asked {asked}", file=sys.stderr)
                if wrong(joins("quiptic-4\n") is not None or len(asked) != 1):
                    print("FAIL read_changed: one the queue has was asked about, or joined again", file=sys.stderr)
                if wrong(joins("quiptic-9\n", due="") is not None or len(asked) != 1 or (d / "joining_due").read_text()):
                    print("FAIL read_changed: one judged before was judged again with nothing new", file=sys.stderr)
            finally:
                pp.plan_backlog, failed_inputs.skipped_all, failed_inputs.load = real
            # The runner's file comes while it reads: it stops there, keeps what it read, and makes a plan due.
            (folder / "quiptic-5.json").write_text("{}")
            (folder / "quiptic-6.json").write_text("{}")
            for args in (["add", "-A"], ["commit", "-qm", "three"]):
                subprocess.run([*git, *args], check=True, capture_output=True)

            def came():
                raise pp.FactsCame
            part, pp.READ_PART = pp.READ_PART, 1
            try:
                read.clear()
                joined.unlink(missing_ok=True)
                with contextlib.redirect_stderr(io.StringIO()):
                    rc = pp.read_changed(joined, index, state, row_of, lambda ids: {}, give_way=came)
                if wrong((rc, len(read), joined.exists()) != (0, 1, True)):
                    print(f"FAIL read_changed given way: rc {rc}, read {read}, a plan due {joined.exists()}", file=sys.stderr)
                if wrong(len(reads()[0]) != 1):
                    print(f"FAIL read_changed given way kept nothing: the next read {read}", file=sys.stderr)
            finally:
                pp.READ_PART = part
            # Stopped at any point, by the runner's file or out of time (75), it reads no file twice, and every new puzzle
            # joins the queue: once a stopped pass had kept its row, the next took it for one it had always had.
            import budget

            def stop_rejudging(ids):
                raise budget.Stopped(0)
            real = (pp.plan_backlog, failed_inputs.skipped_all, failed_inputs.load, pp.row_hold, pp.READ_PART)
            pp.plan_backlog = lambda annotate, solve, rows, known: ([r["id"] for r in rows if r["id"] not in known], [])
            failed_inputs.load, failed_inputs.skipped_all, pp.READ_PART = dict, lambda ledger: {"annotate": [], "solve": []}, 1
            try:
                for why, first, stop, rc in (("the runner's file", 10, {"give_way": came}, 0), ("no time to rejudge", 20, {}, 75)):
                    new = {f"quiptic-{n}" for n in range(first, first + 3)}
                    for pid in sorted(new):
                        (folder / f"{pid}.json").write_text("{}")
                    for args in (["add", "-A"], ["commit", "-qm", why]):
                        subprocess.run([*git, *args], check=True, capture_output=True)
                    pp.row_hold = (lambda row: False) if stop else lambda row: row["id"] == "quiptic-4"
                    queued.write_text("".join(f"quiptic-{n}\n" for n in range(1, first)))
                    (d / "joining_due").unlink(missing_ok=True)
                    joining.unlink(missing_ok=True)
                    joined.unlink(missing_ok=True)
                    read.clear()
                    with contextlib.redirect_stderr(io.StringIO()):
                        ended = pp.in_time(lambda: pp.read_changed(joined, index, state, row_of, stop_rejudging, queued, joining, **stop))
                        due = joined.exists()
                        pp.read_changed(joined, index, state, row_of, lambda ids: {}, queued, joining)
                    took = set(joining.read_text().split()) if joining.exists() else set()
                    if wrong((ended, due, sorted(read), new <= took) != (rc, True, sorted(new), True)):
                        print(f"FAIL read_changed stopped by {why}: rc {ended}, a plan due {due}, read {read}, "
                              f"joined {sorted(took)} of {sorted(new)}", file=sys.stderr)
            finally:
                pp.plan_backlog, failed_inputs.skipped_all, failed_inputs.load, pp.row_hold, pp.READ_PART = real
        finally:
            index_store.listed_rows = listed
            back()


def in_time_self_test():
    """A plan that met its deadline is no success with nothing in it: `1,831 ids in went missing` (12-27)."""
    import budget

    def stopped():
        raise budget.Stopped(budget.STOP_RC)
    got = [pp.in_time(stopped), pp.in_time(lambda: 0), pp.in_time(lambda: 4)]
    if wrong(got != [75, 0, 4]):
        print(f"FAIL in_time = {got} (want 75 for one out of time, else the command's own)", file=sys.stderr)


def replan_self_test():
    """replan(): whatever runs out of time or fails, the queue gets an order with each of its ids, and one stopped at any
    step has left one."""
    import contextlib
    import io
    import tempfile
    import budget
    import burn_facts
    import burn_pool
    import failed_inputs
    import index_store
    given = [f"quiptic-{n}" for n in range(1, 7)]
    rows = [_row(i, f"2001-01-0{n}") for n, i in enumerate([*given, "quiptic-8", "quiptic-9"], 1)]

    class Killed(BaseException):
        pass

    def stops(*a, **k):
        raise budget.Stopped(budget.STOP_RC)

    def breaks(*a, **k):
        raise ValueError("a ledger that does not read")

    def killed(*a, **k):
        raise Killed

    def late(rows, unread, look):
        unread.add("quiptic-9")
        return rows
    plain = {"rows_on_record": lambda r: r, "fresh_rows": lambda r, unread, look: r,
             "plan_backlog": lambda a, s, r, known, judged=None: (["quiptic-1", "quiptic-8", "quiptic-9"], []),
             "leaving": lambda ids, pins, r, change=None: ["quiptic-2"], "renamed_away": lambda ids: set(), "prune_redo_list": lambda: None, "reread_pending": set,
             "requested": lambda r: ["quiptic-3"], "small_series": list, "finish_off_series": list}
    ledgers = {"skipped_all": lambda data: {"annotate": [], "solve": []}, "load": dict, "last_skipped": set}
    was = [(m, n, getattr(m, n)) for m, names in ((pp, [*plain, "fresh_rows_of", "index_rows_of"]), (failed_inputs, ledgers), (index_store, ["listed_rows"]),
                                                  (burn_facts, ["at_hand"]))
           for n in names]

    def run(held=True, **stubs):
        """(its status, the reason burn_pool would not take its order, the queue after it)"""
        for m, names in ((pp, plain), (failed_inputs, ledgers), (index_store, {"listed_rows": lambda path: rows}),
                         (burn_facts, {"at_hand": lambda: None})):
            for n, stub in names.items():
                setattr(m, n, stubs.get(n, stub))
        with tempfile.TemporaryDirectory() as d:
            f = {n: Path(d) / f"p.{n}" for n in ("in", "held", "early", "out", "new", "wait")}
            f["in"].write_text("\n".join(given))
            if held:
                f["held"].write_text("\n".join(given))
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    rc = pp.in_time(lambda: pp.replan(f"{d}/p", ["quiptic-5"]))
            except Killed:
                rc = "killed"
            ids = {n: burn_pool.ids(p) for n, p in f.items()}
        out = ids["out"] if rc == 0 else ids["early"]   # as pool_replan takes them
        return rc, burn_pool.mismatch(ids["in"], out, "0"), burn_pool.merge_plan(given, out, ids["wait"], ids["new"])

    def by_the_runner():
        lists = {"priority": [], "oldest": [], "wanted": [], "unlinked": [], "left": {}, "unread": []}
        judged = burn_facts.Judged({"commit": "c", "at": time.time(), "whole": lists},
                                   {r["id"]: {"row": r} for r in rows if r["id"] != "quiptic-4"})
        judged.settle, judged.finished = (lambda known: None), (lambda ids: {"quiptic-4", "quiptic-5"})   # 5 is pinned
        return judged
    all_in, whole = sorted(given), sorted({*given, "quiptic-8", "quiptic-9"} - {"quiptic-2"})
    back = deadline(time.time() + 100)
    pp.fresh_rows_of = pp.index_rows_of = lambda ids: {r["id"]: r for r in rows if r["id"] in ids}
    try:
        for label, stubs, want_rc, want in (
                ("with nothing amiss", {}, 0, whole),
                ("at a start, the backlog just read", {"held": False}, 0, sorted({*given} - {"quiptic-2"})),
                ("by the runner's file, with one finished and no row read here",
                 {"at_hand": by_the_runner, "fresh_rows": killed, "rows_on_record": killed, "listed_rows": killed}, 0, sorted({*whole} - {"quiptic-4"})),
                ("a puzzle renamed since", {"renamed_away": lambda ids: {"quiptic-4"}}, 0, sorted({*whole} - {"quiptic-4"})),
                ("a changed puzzle not read yet", {"fresh_rows": late}, 0, sorted({*whole} - {"quiptic-9"})),
                ("a backlog out of time", {"plan_backlog": stops}, 0, sorted({*given} - {"quiptic-2"})),
                ("a backlog that breaks", {"plan_backlog": breaks}, 0, sorted({*given} - {"quiptic-2"})),
                ("a failure ledger that breaks", {"skipped_all": breaks}, 0, sorted({*given} - {"quiptic-2"})),
                ("changed puzzles that break", {"fresh_rows": breaks}, 0, sorted({*given} - {"quiptic-2"})),
                ("the leavers out of time", {"leaving": stops}, 0, sorted({*whole, "quiptic-2"})),
                ("stopped while it lists the changed puzzles", {"fresh_rows": killed}, "killed", all_in),
                ("stopped in the backlog", {"plan_backlog": killed}, "killed", all_in),
                ("stopped as it looks for the leavers, the backlog read", {"leaving": killed}, "killed", sorted({*whole, "quiptic-2"})),
                ("stopped as it orders", {"reread_pending": killed}, "killed", sorted({*whole, "quiptic-2"}))):
            rc, why, queue = run(**stubs)
            if wrong(rc != want_rc or why or sorted(queue) != want or queue[:2] != ["quiptic-5", "quiptic-3"]):
                print(f"FAIL replan, {label}: status {rc}, not taken for '{why}', queue {queue} (want {want}, the cut-off "
                      "quiptic-5 and the hand request quiptic-3 first)", file=sys.stderr)
    finally:
        back()
        for m, n, real in was:
            setattr(m, n, real)


def corpus_passes_self_test():
    """order_queue() reads the corpus for /showcase/ and the cover only where they change what is next."""
    import contextlib
    import io
    asked, few = [], pp.FEW
    was = {n: getattr(pp, n) for n in ("showcase_wanted", "requested", "small_series", "finish_off_series")}
    rows = [_row(f"quiptic-{n}", f"2001-01-{n:02}") for n in range(1, 13)]
    given = [r["id"] for r in rows]
    import indicator_cover
    plan = indicator_cover.plan
    try:
        pp.showcase_wanted = lambda: asked.append("showcase") or set()
        indicator_cover.plan = lambda queue, pinned: asked.append("cover") or (indicator_cover.order(queue, {}, {}, pinned)[0], [], {})
        pp.small_series = pp.finish_off_series = list
        pp.FEW = 4
        for first, want in ((1, ["showcase", "cover"]), (4, []), (9, [])):
            asked.clear()
            pp.requested = lambda rows, n=first: given[:n]
            with contextlib.redirect_stderr(io.StringIO()):
                got = pp.order_queue(given, [], rows)
            if wrong(asked != want or sorted(got) != sorted(given)):
                print(f"FAIL order_queue with {first} of 12 ahead of the showcase: asked {asked} (want {want}), {got}", file=sys.stderr)
    finally:
        pp.FEW, indicator_cover.plan = few, plan
        for n, real in was.items():
            setattr(pp, n, real)


if __name__ == "__main__":
    sys.exit(report("planner rows", globals()))
