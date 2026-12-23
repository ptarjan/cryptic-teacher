#!/usr/bin/env python3
# tools/row_share.py, the cold rows (view digests, index rows, ratings) the jobs of one CI run make a part of each: is a shared row served only
# where the store would have served that very row (its code, its file, its deps), and made here otherwise? Is a part
# that does not come made here? Does a row that writes a shim bring it along? And do the workflow's jobs carry the names
# the parts are dealt over?
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import code_reach
import puzzle_paths
import row_cache
import row_share

fails = []


def check(what, got, want):
    if got != want:
        fails.append(f"{what}: got {got!r}, want {want!r}")


workflow = (ROOT / ".github/workflows/tests.yml").read_text(encoding="utf-8")
matrix = {k: re.search(rf"\n        {k}: \[([\d, ]+)\]", workflow)[1].split(", ") for k in ("half", "shard")}
late = int(re.search(r"LATE_SHARDS = (\d+)", (ROOT / "tools/ci_shards.js").read_text(encoding="utf-8"))[1])
named = []
for name in re.findall(r"\n      CT_ROWS_JOB: (\S+(?: matrix\.\w+ \}\})?)", workflow):
    m = re.fullmatch(r"(\w+-)\$\{\{ matrix\.(\w+) \}\}", name)
    named += [m[1] + n for n in matrix[m[2]]] if m else [name]
check("the jobs that read the digests make a part each, but tests 0", sorted(row_share.JOBS),
      sorted(n for n in named if n not in {"tests-0", *(f"tests-{i}" for i in range(late, 99))}))
check("each that names itself has the process with the network", workflow.count("tools/row_share.py net"),
      workflow.count("\n      CT_ROWS_JOB: "))
check("which waits for every map that is shared", re.findall(r"for m in ([\w ]+); do \{ until \[ -e ~/rows-share/", workflow),
      [" ".join(m.name for m in row_share.SHARED.values())] * workflow.count("tools/row_share.py net"))
check("the index's rows are made by those that build one, or wait for it", sorted(row_share.INDEX_JOBS),
      sorted(n for n in named if n not in {"generated", *(f"tests-{i}" for i in range(late, 99))}))
for ns, m in row_share.SHARED.items():
    module, fn = ns.split(".")
    check(f"{ns} is a function of its module", callable(getattr(__import__(module), fn, None)), True)

tmp = Path(tempfile.mkdtemp())
puzzle_paths.PUZZLE_DIR = tmp / "puzzles"
row_cache.KEEP_NEWEST = False
M = row_share.Shared("parsed", row_share.JOBS, lambda: mapped())
row_share.SHARED, row_share.TAKE_MIN, row_share.GAP_S = {"row_cache.parse": M}, 6, 0.2
OWN = 0
files = []
n = 0
while len({row_share.part(f, M) for f in files}) < len(row_share.JOBS) or len(files) < 24:
    f = puzzle_paths.PUZZLE_DIR / "2020" / "01" / f"a-{n}.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"id": f.stem, "v": n}))
    files.append(f)
    n += 1
listed = {f.relative_to(tmp).as_posix(): f"blob{f.stem}" for f in files}
row_cache._blob_sha = lambda p: listed[p.relative_to(tmp).as_posix()]
every = [f.stem for f in files]


def of(*jobs):
    return [f.stem for f in files if row_share.part(f, M) in jobs]


CODE, made, extra = ["code one"], [], {}
code_reach.key = lambda *a, **k: CODE[0]


def parse(path):
    made.append(path.stem)
    return {"id": path.stem, "v": json.loads(path.read_text())["v"]}


def deps(path, row):
    return extra.get(row["id"])


def mapped(most=None):
    return row_cache.cached_map("row_cache", parse, files[:most], deps=deps, listed=listed)


def run(store, job, sent=(), most=None):
    """What a job made, in a store of its own, when the parts `sent` have come: {job number: its share}."""
    made.clear()
    shutil.rmtree(tmp / "share", ignore_errors=True)
    row_share.DIR = str(tmp / "share")
    row_share.folder(M).mkdir(parents=True)
    for k, share in dict(sent).items():
        shutil.copy(share, row_share.folder(M) / f"{k}.sqlite")
        (row_share.folder(M) / f"here-{k}").touch()
    os.environ.pop("CT_ROWS_JOB", None)
    if job:
        os.environ["CT_ROWS_JOB"] = job
    row_cache.STORE = tmp / store
    with contextlib.redirect_stderr(io.StringIO()):
        rows = mapped(most)
    check(f"{store}: the rows", [r["v"] for r in rows], list(range(len(files)))[:most])
    return sorted(made)


jobs = range(len(row_share.JOBS))
check("unasked, a map makes every row", run("alone", None), sorted(every))
check("and gives none out", row_share.there(M, "made"), False)

# Each job makes its part and gives out that alone (the others are made here for want of theirs, after it).
shares = {}
for k in jobs:
    real, row_share.write_share = row_share.write_share, lambda conn, prefix, out, shims=None, k=k: (
        real(conn, prefix, tmp / f"share-{k}", shims), real(conn, prefix, out, shims))
    check(f"with no part from another, {row_share.JOBS[k]} makes all", run(f"maker-{k}", row_share.JOBS[k]), sorted(every))
    row_share.write_share = real
    shares[k] = tmp / f"share-{k}"

others = {k: s for k, s in shares.items() if k != OWN}
check("a job makes its own part and takes the rest", run("one", row_share.JOBS[OWN], others), sorted(of(OWN)))
check("and has them stored: the next run makes none", run("one", row_share.JOBS[OWN]), [])
check("a job with no part takes all", run("none", "tests-0", shares), [])
gone = max(others)
check("a part that did not come is made here", run("late", row_share.JOBS[OWN], {k: s for k, s in others.items() if k != gone}),
      sorted(of(OWN, gone)))
check("a map that lacks few makes them itself", run("few", row_share.JOBS[OWN], others, most=5), sorted(every[:5]))

moved = of(1)[0]
extra[moved] = "new facts"
check("a row whose deps differ here is made here", run("deps", row_share.JOBS[OWN], others), sorted([*of(OWN), moved]))
extra.clear()
listed[f"puzzles/2020/01/{moved}.json"] = "another blob"
check("so is one of other content", run("blob", row_share.JOBS[OWN], others), sorted([*of(OWN), moved]))
listed[f"puzzles/2020/01/{moved}.json"] = f"blob{moved}"
CODE[0] = "code two"
check("and every one other code made", run("code", row_share.JOBS[OWN], others), sorted(every))
CODE[0] = "code one"
(tmp / "bad").write_bytes(b"not a database, whatever its name says" * 40)
check("and those of a share that cannot be read", run("bad-share", row_share.JOBS[OWN], {**others, 1: tmp / "bad"}),
      sorted(of(OWN, 1)))

# `part`: this job's alone, whatever has not come; none where the store has the rows.
row_cache.STORE, os.environ["CT_ROWS_JOB"] = tmp / "part", row_share.JOBS[OWN]
for what, want in (("the part of a job that takes another's index", sorted(of(OWN))), ("a part too few rows lack", [])):
    made.clear()
    shutil.rmtree(tmp / "share", ignore_errors=True)
    if not want:
        row_share.TAKE_MIN = len(files)
    with contextlib.redirect_stderr(io.StringIO()):
        row_share.alone()
    check(what, sorted(made), want)
    check(f"{what}: given out", row_share.there(M, f"{OWN}.sqlite"), bool(want))
row_share.TAKE_MIN = 6

# A map that writes the puzzles' shims, as fetch_puzzle.index_row does. Half the shims are what the old code wrote.
M = row_share.Shared("parsed", row_share.JOBS, lambda: mapped(), shims=True)
row_share.SHARED = {"row_cache.parse": M}
word = ["old"]


def odd(stem):
    return int(stem[2:]) % 2


def shim_of(stem):
    return puzzle_paths.PUZZLE_DIR / f"{stem}.js"


def on_disk(stem):
    return hashlib.md5(shim_of(stem).read_bytes()).hexdigest()[:8] if shim_of(stem).exists() else None


def parse(path):
    made.append(path.stem)
    text = f"{path.stem} {word[0] if odd(path.stem) else 'same'}"
    shim_of(path.stem).write_text(text)
    return {"id": path.stem, "v": hashlib.md5(text.encode()).hexdigest()[:8], "file": f"{path.stem}.js"}


def deps(path, row):
    return on_disk(row["id"])


def fresh(store, job, sent=()):
    """The puzzles whose rows a job makes on a disk with the old code's shims, when the parts `sent` have come."""
    word[0] = "old"
    for f in files:
        parse(f)
    word[0] = "new"
    made.clear()
    shutil.rmtree(tmp / "share", ignore_errors=True)
    row_share.folder(M).mkdir(parents=True)
    for k, share in dict(sent).items():
        shutil.copy(share, row_share.folder(M) / f"{k}.sqlite")
        (row_share.folder(M) / f"here-{k}").touch()
    row_cache.STORE, os.environ["CT_ROWS_JOB"] = tmp / store, job
    with contextlib.redirect_stderr(io.StringIO()):
        rows = mapped()
    check(f"{store}: every shim is the new code's", [shim_of(f.stem).read_text() for f in files],
          [f"{f.stem} {'new' if odd(f.stem) else 'same'}" for f in files])
    check(f"{store}: the rows are of the shims on disk", [r["v"] for r in rows], [on_disk(f.stem) for f in files])
    return sorted(made)


shares = {}
for k in jobs:
    real, row_share.write_share = row_share.write_share, lambda conn, prefix, out, shims=None, k=k: (
        real(conn, prefix, tmp / f"shims-{k}", shims), real(conn, prefix, out, shims))
    check(f"shims: {row_share.JOBS[k]} alone makes all", fresh(f"shims-maker-{k}", row_share.JOBS[k]), sorted(every))
    row_share.write_share = real
    shares[k] = tmp / f"shims-{k}"
    with contextlib.closing(sqlite3.connect(shares[k])) as conn:
        check(f"share {k} holds the shims that changed, and only its own", sorted(n for n, in conn.execute("SELECT name FROM shims")),
              sorted(f"{s}.js" for s in of(k) if odd(s)))
        check(f"share {k} holds its own rows", conn.execute("SELECT count(*) FROM rows").fetchone()[0], len(of(k)))
others = {k: s for k, s in shares.items() if k != OWN}
check("a job writes the shims of the rows it takes, and makes none again", fresh("shims-one", row_share.JOBS[OWN], others), sorted(of(OWN)))
wrong = next(s for s in of(1) if odd(s))
with contextlib.closing(sqlite3.connect(shares[1])) as conn, conn:
    conn.execute("UPDATE shims SET text = ? WHERE name = ?", (b"of no code", f"{wrong}.js"))
check("a shim that is not its row's is made here", fresh("shims-bad", row_share.JOBS[OWN], others), sorted([*of(OWN), wrong]))
# Rows of this code, and a disk that has the old code's shims still: the push after, before a deploy has saved the new ones.
check("rows whose shims are not here are shared out as rows not held are", fresh("shims-one", row_share.JOBS[OWN], others),
      sorted([*(s for s in of(OWN) if odd(s)), wrong]))

shutil.rmtree(tmp, ignore_errors=True)
for f in fails:
    print("FAIL", f)
print("ok" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
