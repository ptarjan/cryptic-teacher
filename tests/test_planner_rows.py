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


if __name__ == "__main__":
    sys.exit(report("planner rows", globals()))
