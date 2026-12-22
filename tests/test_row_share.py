#!/usr/bin/env python3
# tools/row_share.py, the cold view digests the jobs of one CI run make a part of each: is a shared row served only
# where the store would have served that very row (its code, its file, its deps), and made here otherwise? Is a part
# that does not come made here? And do the workflow's jobs carry the names the parts are dealt over?
import contextlib
import io
import json
import os
import re
import shutil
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

tmp = Path(tempfile.mkdtemp())
puzzle_paths.PUZZLE_DIR = tmp / "puzzles"
row_cache.KEEP_NEWEST = False
row_share.SHARED, row_share.TAKE_MIN, row_share.GAP_S = "row_cache.parse", 6, 0.2
OWN = 0
files = []
n = 0
while len({row_share.part(f) for f in files}) < len(row_share.JOBS) or len(files) < 24:
    f = puzzle_paths.PUZZLE_DIR / "2020" / "01" / f"a-{n}.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"id": f.stem, "v": n}))
    files.append(f)
    n += 1
listed = {f.relative_to(tmp).as_posix(): f"blob{f.stem}" for f in files}
row_cache._blob_sha = lambda p: listed[p.relative_to(tmp).as_posix()]
every = [f.stem for f in files]


def of(*jobs):
    return [f.stem for f in files if row_share.part(f) in jobs]


CODE, made, extra = ["code one"], [], {}
code_reach.key = lambda *a, **k: CODE[0]


def parse(path):
    made.append(path.stem)
    return {"id": path.stem, "v": json.loads(path.read_text())["v"]}


def deps(path, row):
    return extra.get(row["id"])


def run(store, job, sent=(), most=None):
    """What a job made, in a store of its own, when the parts `sent` have come: {job number: its share}."""
    made.clear()
    shutil.rmtree(tmp / "share", ignore_errors=True)
    row_share.DIR = str(tmp / "share")
    row_share.folder().mkdir()
    for k, share in dict(sent).items():
        shutil.copy(share, row_share.folder() / f"{k}.sqlite")
        (row_share.folder() / f"here-{k}").touch()
    os.environ.pop("CT_ROWS_JOB", None)
    if job:
        os.environ["CT_ROWS_JOB"] = job
    row_cache.STORE = tmp / store
    with contextlib.redirect_stderr(io.StringIO()):
        rows = row_cache.cached_map("row_cache", parse, files[:most], deps=deps, listed=listed)
    check(f"{store}: the rows", [r["v"] for r in rows], list(range(len(files)))[:most])
    return sorted(made)


jobs = range(len(row_share.JOBS))
check("unasked, a map makes every row", run("alone", None), sorted(every))
check("and gives none out", row_share.there("made"), False)

# Each job makes its part and gives out that alone (the others are made here for want of theirs, after it).
shares = {}
for k in jobs:
    real, row_share.write_share = row_share.write_share, lambda conn, prefix, out, k=k: (
        real(conn, prefix, tmp / f"share-{k}"), real(conn, prefix, out))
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

shutil.rmtree(tmp, ignore_errors=True)
for f in fails:
    print("FAIL", f)
print("ok" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
