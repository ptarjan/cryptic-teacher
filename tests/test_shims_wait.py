#!/usr/bin/env python3
# Does a reindex told to wait for the browser's puzzle files (fetch_puzzle.SHIMS_WAIT) start only what needs none
# of them first, and make or reuse no index row until they are there?
#
#     python3 tests/test_shims_wait.py
#
# Nothing of the corpus is read: the steps are stubbed, and what each saw is held against the order they need.
import os
import tempfile
from pathlib import Path

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _path  # puts tools/ on sys.path
import fetch_puzzle as F

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f"\n    want {want}\n    got  {got}"))
    fails += not ok


class Rows(Exception):
    """The index's rows were asked for: the run is stopped there."""


arrived = Path(tempfile.mkdtemp()) / "shims"
# A file, not a list: the scores are made in a process of their own.
seen = arrived.with_name("seen")
# Each command waits for the scores to have begun, so what they saw does not hang on which process runs first.
BEGUN = f"until grep -q scores '{seen}'; do sleep 0.02; done; "


def note(what):
    with open(seen, "a") as f:
        f.write(f"{what} {arrived.exists()}\n")


def scores(scoped=False):
    note("scores")
    return {}, {}


def rows(*a, **k):
    note("rows")
    raise Rows


F._scores, F.index_rows, F.puzzle_files = scores, rows, lambda: []
F._views_first = lambda: note("views")
os.environ["CT_JOBS"] = "2"   # a process of their own on a one-core machine too


def run(command):
    seen.write_text("")
    arrived.unlink(missing_ok=True)
    os.environ.pop(F.SHIMS_WAIT, None)
    if command:
        os.environ[F.SHIMS_WAIT] = command
    try:
        F._reindex()
    except Exception as err:
        return [(w, there == "True") for w, there in (x.split() for x in seen.read_text().splitlines())] + [
            type(err).__name__]
    finally:
        os.environ.pop(F.SHIMS_WAIT, None)


check("the views and scores before the shims are there, the rows after",
      [("views", False), ("scores", False), ("rows", True), "Rows"], run(f"{BEGUN}touch '{arrived}'"))
check("a wait that fails stops the run: no row is made without the shims",
      [("views", False), ("scores", False), "CalledProcessError"], run(f"{BEGUN}exit 3"))
check("(mirror) nothing to wait for: the rows come first, as the miss guard needs", [("rows", False), "Rows"], run(None))
os.environ["CT_REINDEX_IDS"] = "cryptic-1"
F.index_row = lambda path: rows()
F.puzzle_files = lambda: [Path("cryptic-1.json")]
check("a scoped index scores nothing and waits for nothing", [("rows", False), "Rows"], run(f"touch '{arrived}'"))

print("shims wait: " + ("FAILED" if fails else "all checks passed"))
raise SystemExit(bool(fails))
