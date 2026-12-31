#!/usr/bin/env python3
# Does row_cache.cached_map() parse again exactly the files whose row could
# have changed, and is every data file a cached row reads in its key?
#
#     python3 tests/test_row_cache.py
#
# A scratch corpus of three files is mapped with a parser that counts what it
# reads. A second map parses nothing; an edited file is parsed again and its
# row changes; a changed deps() value re-parses that row alone; a changed code
# key re-parses every file. Then the definitions index_row() and
# difficulty_row() reach may name only the tools/data files their keys cover
# (blog facts, ninas, lexicon, wordnet): a new data input fails here until it
# is keyed. Never reads ~/.cache or the checkout's store: the store is scratch.
import atexit
import contextlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

os.environ["CT_JOBS"] = "1"
os.chdir(Path(__file__).resolve().parent.parent)
import _path  # puts tools/ on sys.path
import code_reach
import puzzle_paths
import row_cache
from _check import silent_noted_what_got_want as check, fails

tmp = Path(tempfile.mkdtemp())
atexit.register(shutil.rmtree, tmp, True)
puzzle_paths.PUZZLE_DIR = tmp / "puzzles"
row_cache.STORE = tmp / "rows.sqlite"
row_cache.KEEP_NEWEST = False  # CI sets it; the older codes' rows are reused below
files = []
for i, name in enumerate(["a-1", "b-2", "c-3"]):
    f = puzzle_paths.PUZZLE_DIR / "2020" / "01" / f"{name}.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"id": name, "v": i}))
    files.append(f)

parsed, extra = [], {}


def parse(path):
    parsed.append(path.stem)
    return json.loads(path.read_text())


def deps(path, row):
    return extra.get(row["id"])


def run():
    parsed.clear()
    rows = row_cache.cached_map("row_cache", parse, files, deps=deps)
    return [r["v"] for r in rows], sorted(parsed)


check("a cold map parses every file", run(), ([0, 1, 2], ["a-1", "b-2", "c-3"]))
check("a warm map parses none", run(), ([0, 1, 2], []))
files[1].write_text(json.dumps({"id": "b-2", "v": 9}))
check("an edited file alone is parsed, and its row changes", run(), ([0, 9, 2], ["b-2"]))
extra["c-3"] = "new blog facts"
check("a changed deps() value re-parses that row alone", run(), ([0, 9, 2], ["c-3"]))
key = code_reach.text_key
code_reach.text_key = lambda *a, **k: "other code"
check("a changed code key re-parses every file", run(), ([0, 9, 2], ["a-1", "b-2", "c-3"]))
# A store of CI's own names its rows' code beside itself, for the key the workflow saves it under.
scratch, row_cache.STORE = row_cache.STORE, None
os.environ[row_cache.STORE_ENV] = str(tmp / "ci" / "judged.sqlite")
noted = []
for code_reach.text_key in (lambda *a, **k: "one code", lambda *a, **k: "other code", lambda *a, **k: "one code"):
    run()
    noted.append((tmp / "ci" / "judged.sqlite.key").read_text())
check("the store's .key is 40 hex digits", [len(k) for k in noted if int(k, 16)], [40, 40, 40])
check("the .key moves with the code and comes back with it", (noted[0] == noted[2], noted[0] == noted[1]), (True, False))
del os.environ[row_cache.STORE_ENV]
row_cache.STORE = scratch
code_reach.text_key = lambda *a, **k: "other code"
code_reach.text_key = key
check("back on the first code, its rows are still stored", run(), ([0, 9, 2], []))

# KEEP_NEWEST (on under CI; off above, where older codes' rows are reused): a map that makes rows
# under a new code deletes those of the code its marker names, and no other map's.
import pickle
import sqlite3
row_cache.KEEP_NEWEST = True
code_reach.text_key = lambda *a, **k: "newest A"
check("a first code under KEEP_NEWEST makes its rows", run(), ([0, 9, 2], ["a-1", "b-2", "c-3"]))
check("and keeps them", run(), ([0, 9, 2], []))
code_reach.text_key = lambda *a, **k: "newest B"
check("a newer code makes its own", run(), ([0, 9, 2], ["a-1", "b-2", "c-3"]))
code_reach.text_key = lambda *a, **k: "newest A"
check("the code it replaced has lost its rows", run(), ([0, 9, 2], ["a-1", "b-2", "c-3"]))
with sqlite3.connect(row_cache.STORE) as db:
    code_reach.text_key = lambda *a, **k: "newest A"
    code = row_cache.code_for("row_cache", "parse")
    mark = db.execute("SELECT val FROM rows WHERE key LIKE 'C:row_cache.parse:%'").fetchone()
    check("one marker names the newest", mark and pickle.loads(mark[0]), row_cache._prefix(code))
    lo = row_cache._prefix(code) + ":"
    check("with its rows beside it", db.execute("SELECT count(*) FROM rows WHERE key >= ? AND key < ?",
                                                (lo, lo[:-1] + ";")).fetchone()[0], 3)
    other = row_cache._prefix(row_cache.code_for("row_cache", "parse").replace("newest A", "newest B"))
    check("and none under the one it replaced", db.execute("SELECT count(*) FROM rows WHERE key >= ? AND key < ?",
                                                           (other + ":", other + ";")).fetchone()[0], 0)

# A transaction whose first statement reads cannot wait for another process's write: sqlite fails its
# first write at once. So every transaction of a map starts with a write, also when its rows were
# stored in batches and only the marker is left to write (a cold index build beside the tests, 12-04).
opened, cold_missing, sql = row_cache._open, row_cache.COLD_MISSING, []


def traced():
    conn = opened()
    conn.set_trace_callback(sql.append)
    return conn


row_cache._open, row_cache.COLD_MISSING = traced, 0
code_reach.text_key = lambda *a, **k: "newest C"
check("a cold map stored in batches makes its rows", run(), ([0, 9, 2], ["a-1", "b-2", "c-3"]))
row_cache._open, row_cache.COLD_MISSING = opened, cold_missing
begun = [after.split()[0] for before, after in zip(sql, sql[1:]) if before.startswith("BEGIN")]
check("its marker is written in a transaction", any("INSERT" in s and "'C:row_cache.parse:" in s for s in sql), True)
check("no transaction starts with a read", [s for s in begun if s == "SELECT"], [])
with sqlite3.connect(row_cache.STORE) as db:
    db.execute("DELETE FROM rows WHERE key LIKE 'C:%'")  # the legacy-key test below counts keys with a colon
row_cache.KEEP_NEWEST = False
code_reach.text_key = key

# A shared checkout's store (not KEEP_NEWEST) keeps each map's KEEP_CODES last used codes, holds its
# rows under MAX_BYTES by dropping the least recently used code first, and the file shrinks. Each
# code below is a process of its own (_asked holds what one process asked for, which stays).
bounds = row_cache.STORE, row_cache.KEEP_CODES, row_cache.MAX_BYTES, row_cache.SLACK_BYTES
row_cache.STORE, row_cache.KEEP_CODES, row_cache.SLACK_BYTES = tmp / "bound.sqlite", 3, 0


def big(path):
    parsed.append(path.stem)
    return {**json.loads(path.read_text()), "pad": "x" * 100_000}


def under(n, fn=parse):
    """The files parsed by a run of the code `n`, and the store's codes after it."""
    code_reach.text_key = lambda *a, **k: f"bound {n}"
    row_cache._asked.clear()
    parsed.clear()
    row_cache.cached_map("row_cache", fn, files)
    # Closed, not left to `with`: a connection sits in a reference cycle, so it stays open until the collector
    # happens to run, and while one is open cached_map's close leaves rows in the WAL, out of the file's size.
    with contextlib.closing(sqlite3.connect(row_cache.STORE)) as db:
        return sorted(parsed), set(row_cache._stored_prefixes(db))


def of(n, fn="parse"):
    code_reach.text_key = lambda *a, **k: f"bound {n}"
    return row_cache._prefix(row_cache.code_for("row_cache", fn))


for n in (1, 2, 3, 1):
    under(n)
check("a map keeps its last used codes", under(4)[1], {of(3), of(1), of(4)})
check("and the current one's rows", under(4)[0], [])
under(5, big)
under(6, big)
with sqlite3.connect(row_cache.STORE) as db:  # a store made before auto_vacuum: _shrink converts it
    db.execute("PRAGMA auto_vacuum=NONE")
    db.execute("VACUUM")
db.close()  # `with` only ends the transaction: left open, the file keeps its size while rows wait in the WAL
row_cache.MAX_BYTES = 500_000  # one code of `big` rows (~330 kB), not two
left = under(7, big)[1]
check("over the cap the least recently used codes go first", left, {of(7, "big")})
check("the file shrinks", row_cache.STORE.stat().st_size < row_cache.MAX_BYTES, True)
check("the current code's rows survive the bound", under(7, big)[0], [])
row_cache.MAX_BYTES = 10**9
under(8, big)
size = row_cache.STORE.stat().st_size
row_cache.MAX_BYTES = 500_000
under(9, big)
check("and shrinks a few pages at a time once converted", row_cache.STORE.stat().st_size < size, True)
row_cache.STORE, row_cache.KEEP_CODES, row_cache.MAX_BYTES, row_cache.SLACK_BYTES = bounds
code_reach.text_key = key

# Under a unit's deadline (tools/budget.py), a cold map makes a batch, stores
# it and stops cleanly (budget.Stopped, the unit marked "backlog left"); the
# next run reuses that batch and makes the rest. Nothing is killed.
import os as _os
import budget
code_reach.text_key = lambda *a, **k: "deadline code"
row_cache.BATCH, _os.environ["CT_DEADLINE"] = 2, "0"
more = tmp / "more"
_os.environ["UNIT_MORE"] = str(more)
parsed.clear()
try:
    row_cache.cached_map("row_cache", parse, files, deps=deps)
    stopped = None
except budget.Stopped as e:
    stopped = e.code
check("past the deadline a cold map stops after a batch, rc 0, backlog left",
      (stopped, sorted(parsed), more.exists()), (0, ["a-1", "b-2"], True))
del _os.environ["CT_DEADLINE"]
check("and the next run makes only the rest", run(), ([0, 9, 2], ["c-3"]))
# The batches are paced to the deadline: at 0.5s a row with 0.8s left, the
# first row's pace sizes the next batch to one row, and the map stops after
# two, not after the whole batch (1024 cold views ran ~2 minutes past the
# burn re-plan's deadline, and it was killed). By a clock only the rows move: on
# a loaded runner the first row's 0.5s took all 0.8 (lab run 51148979879).
import time as _time
import types
now = [_time.time()]
clock = types.SimpleNamespace(**{**vars(_time), "time": lambda: now[0]})
row_cache.time = budget.time = clock
code_reach.text_key = lambda *a, **k: "paced code"
row_cache.BATCH, row_cache.FIRST_BATCH = 1024, 1
_os.environ["CT_DEADLINE"] = str(now[0] + 0.8)
parsed.clear()
nearly, row_cache.NEARLY_DONE_S = row_cache.NEARLY_DONE_S, 0


def slow(p):
    now[0] += 0.5
    return parse(p)


try:
    row_cache.cached_map("row_cache", slow, files, deps=deps)
    stopped = None
except budget.Stopped as e:
    stopped = e.code
check("under a deadline the batches are cut to the time left at the pace measured",
      (stopped, len(parsed)), (0, 2))
# With only seconds of work left the map ends it, though the deadline has passed.
row_cache.NEARLY_DONE_S = nearly
code_reach.text_key = lambda *a, **k: "nearly done code"
_os.environ["CT_DEADLINE"] = str(now[0] - 5)
parsed.clear()
check("past the deadline a map seconds from its last row makes it",
      (row_cache.cached_map("row_cache", slow, files, deps=deps), len(parsed)), ([parse(p) for p in files], 3))
check("batch_size: the rows the time left holds, at least one, at most BATCH",
      [row_cache.batch_size(10, 0.5), row_cache.batch_size(-3, 0.5), row_cache.batch_size(1e9, 0.001),
       row_cache.batch_size(5, 0)], [20, 1, 1024, 1024])
del _os.environ["CT_DEADLINE"]
code_reach.text_key, row_cache.BATCH, row_cache.FIRST_BATCH = key, 1024, 64
row_cache.time = budget.time = _time

# Keys sort by their code, so a map reads its rows in one range scan; a row
# stored under the bare sha1 key of before 2026-10-15 is still reused, and
# written under its new key.
import sqlite3 as _sq
with _sq.connect(row_cache.STORE) as db:
    db.execute("UPDATE rows SET key = substr(key, instr(key, ':') + 1) WHERE key LIKE '%:%'")
check("rows under legacy keys are reused, not parsed", run(), ([0, 9, 2], []))
with _sq.connect(row_cache.STORE) as db:
    prefixed = db.execute("SELECT count(*) FROM rows WHERE key LIKE '%:%'").fetchone()[0]
check("and are written under their new keys", prefixed, 3)
check("which the next map reads by range", run(), ([0, 9, 2], []))

# A caller holding puzzle_integrity.listing() (its own whole-corpus run) hands
# it in, and the map keys its rows off it without listing the corpus again.
import puzzle_integrity
listing = puzzle_integrity.listing
held = listing()
calls = []
puzzle_integrity.listing = lambda: calls.append(1) or listing()
parsed.clear()
got = [r["v"] for r in row_cache.cached_map("row_cache", parse, files, deps=deps, listed=held)]
check("a map handed the listing reads its rows without listing again", (got, sorted(parsed), calls), ([0, 9, 2], [], []))
puzzle_integrity.listing = listing

# The prune (a full scan of a gigabytes store) runs once a day: a row unused
# for PRUNE_DAYS survives a map on a day the prune already ran, and the first
# map of a new day drops it and marks the day.
import sqlite3
import time
today = int(time.time() // 86400)


# stale_s: rows that have an older one are made afresh for so long, and the older ones stand after it.
def aged(code, **how):
    """The rows and what was parsed under `code`, a file a batch."""
    code_reach.text_key = lambda *a, **k: code
    parsed.clear()
    rows = row_cache.cached_map("row_cache", parse, files, stale_ok=True, **how)
    return [r["v"] for r in rows], sorted(parsed)


kept = row_cache.STORE, row_cache.COLD_MISSING, row_cache.FIRST_BATCH, code_reach.text_key, files[1].read_text()
row_cache.STORE, row_cache.COLD_MISSING, row_cache.FIRST_BATCH = tmp / "aged.sqlite", 0, 1
check("with no older rows all are made, whatever the time", aged("one", stale_s=0), ([0, 9, 2], ["a-1", "b-2", "c-3"]))
files[1].write_text(json.dumps({"id": "b-2", "v": 7}))
check("out of time, another code makes the changed file's row alone", aged("two", stale_s=0), ([0, 7, 2], ["b-2"]))
check("with time it makes the rest", aged("two", stale_s=60), ([0, 7, 2], ["a-1", "c-3"]))
files[1].write_text(kept[4])
row_cache.STORE, row_cache.COLD_MISSING, row_cache.FIRST_BATCH, code_reach.text_key = kept[:4]


def stale_rows(mark):
    with sqlite3.connect(row_cache.STORE) as db:
        db.execute("INSERT OR REPLACE INTO rows VALUES('stale', x'', x'', 0)")
        db.execute(f"PRAGMA user_version={mark}")
    run()
    with sqlite3.connect(row_cache.STORE) as db:
        return (db.execute("SELECT count(*) FROM rows WHERE key='stale'").fetchone()[0],
                db.execute("PRAGMA user_version").fetchone()[0])


check("a map on a day already pruned leaves the stale row", stale_rows(today), (1, today))
check("the first map of a day prunes it and marks the day", stale_rows(today - 1), (0, today))

# A row's key names its file as Path.resolve() would, though the names are
# built from each folder resolved once: through a linked folder, a linked
# file, a missing file, a `..`, and a file outside the root.
import os
linked = tmp / "linked"
os.symlink(puzzle_paths.PUZZLE_DIR / "2020", linked)
os.symlink(files[0], files[0].with_name("z-9.json"))
for p in [files[0], linked / "01" / "a-1.json", files[0].with_name("z-9.json"), linked / "01" / "missing-1.json",
          linked / "01" / ".." / "01" / "b-2.json", Path("tools/row_cache.py"), tmp]:
    check(f"real({p})", puzzle_paths.real(p), str(p.resolve()))
    for root in (puzzle_paths.PUZZLE_DIR, tmp / "linked", Path("/")):
        try:
            want = p.resolve().relative_to(root).as_posix()
        except ValueError:
            want = None
        check(f"relative({p}, {root})", puzzle_paths.relative(p, root), want)
check("a file through a linked folder is in the corpus", puzzle_paths.in_corpus(linked / "01" / "a-1.json"), True)
check("a file beside the corpus is not", puzzle_paths.in_corpus(tmp / "rows.sqlite"), False)

# difficulty.puzzle_blog_definitions reads only the puzzle's series' file of
# blog facts, so every id in a file must be of that file's series.
import difficulty
import series as series_meta
import blog_store
strays = [pid for pid, f in blog_store.files().items()
          if series_meta.parse_id(pid)[0] != f.parent.parent.name]
check("sidecars in another series' folder", sorted(strays)[:3], [])

# Every tools/data path the cached functions reach must be in their keys:
# blog facts and ninas (folders) through deps(); every file (books, lexicon,
# wordnet...) is hashed into the key by row_cache.data_files() itself. The repair
# queue is a folder of shards read through shape_queue.hidden: the row's deps
# carry the puzzle's own rows (shape_queue.listed_ids). So is source_answer_wrong
# (sharded_table.DATA, read through provenance.key_corrected): the deps carry the
# puzzle's own rows of it (index_build.answer_rows), checked below.
KEYED = {("puzzle_tags", "NINAS"), ("shape_queue", "PATH"), ("shape_queue", "DATA"), ("shape_queue", "FOLDER"),
         ("sharded_table", "DATA")}
import index_build
import source_rows
source_rows.SOURCE_ANSWER_WRONG[("zz-1", "3-across")] = ("BYE", "BEE", "a misprint")
check("a puzzle's rows of source_answer_wrong are in its index row's deps",
      index_build.answer_rows("zz-1"), [("3-across", ("BYE", "BEE", "a misprint"))])
del source_rows.SOURCE_ANSWER_WRONG[("zz-1", "3-across")]
check("and another puzzle has none", index_build.answer_rows("zz-1"), [])
for module, roots in [("fetch_puzzle", {"index_row", "index_row_deps"}),
                      ("view_digest", {"digest_row"}),
                      ("difficulty", {"difficulty_row", "difficulty_row_deps", "_load_clue_inputs"}),
                      ("difficulty", {"check_row", "check_row_deps", "_load_clue_inputs"})]:
    past, _ = row_cache.reach_past_derived(module, roots)
    for mod, name in code_reach.reach(module, roots):
        if (mod, name) not in past:  # read only through a DERIVED definition, whose output is keyed
            continue
        obj = getattr(__import__(mod), name, None)
        if isinstance(obj, Path) and obj.is_relative_to(Path("tools/data").resolve()) and (mod, name) not in KEYED \
                and obj not in row_cache.data_files(module, roots):
            fails.append(f"{module} {sorted(roots)} reads {mod}.{name} ({obj}), which no row key covers")

LEX = difficulty.LEXICON.name
check("books.json is keyed for the view digests the index rows carry",
      any(p.name == "books.json" for p in row_cache.data_files("view_digest", {"digest_row"})), True)
check("lexicon is keyed for clue rows",
      any(p.name == LEX for p in row_cache.data_files("difficulty", {"difficulty_row", "_load_clue_inputs"})), True)

# blocks.json, which every blog-facts run rewrites, reaches these rows only
# through build_abbreviations.table(): the table they read keys them, not the
# file's bytes, so new clue counts that leave the table alone re-key nothing.
import build_abbreviations
IDX = ("fetch_puzzle", {"index_row", "index_row_deps"})
VIEW = ("view_digest", {"digest_row"})
files, derived = row_cache.keyed_inputs(*VIEW)
check("view digests are keyed on the abbreviation table", derived, ["build_abbreviations.table"])
check("and not on blocks.json's bytes", [p.name for p in files if p.name == "blocks.json"], [])
row_cache._DATA_FILES.clear()
salt = row_cache._data_salt(*VIEW)
real_lexicon, real_table = build_abbreviations.LEXICON, build_abbreviations.table
counts = json.loads(real_lexicon.read_text())
word = next(iter(counts))
counts[word] = {k: n + 1 for k, n in counts[word].items()}
bumped = tmp / "blocks.json"
bumped.write_text(json.dumps(counts))
build_abbreviations.TABLE_CACHE = tmp / "abbreviations-table.json"  # never the user's cache
build_abbreviations.LEXICON, build_abbreviations._USAGE, build_abbreviations._TABLE = bumped, None, None
check("a blocks.json with new counts but the same table keeps the key", row_cache._data_salt(*VIEW), salt)
check("(the table was built again from it)", build_abbreviations._TABLE is not None and
      build_abbreviations._inputs_key() == json.loads(build_abbreviations.TABLE_CACHE.read_text())["key"], True)
build_abbreviations.LEXICON, build_abbreviations._USAGE, build_abbreviations._TABLE = real_lexicon, None, None
built = real_table()
build_abbreviations.table = lambda: {**built, "zzzq": ["new sense"]}
check("a changed table changes the key", row_cache._data_salt(*VIEW) != salt, True)
build_abbreviations.table = real_table
check("the real table again, the key again", row_cache._data_salt(*VIEW), salt)

# Rows through the cache are the rows the functions make, cold and warm.
import index_build
import source_rows
import blog_facts
real_all = sorted(Path("puzzles").resolve().glob("*/*/*-[0-9]*.json"))
few = real_all[::max(1, len(real_all) // 40)]
for module, fn, kw in [("fetch_puzzle", index_build.index_row, {"roots": {"index_row_deps"}, "deps": index_build.index_row_deps}),
                       ("blog_facts", blog_facts.puzzle_row, {})]:
    want = [fn(p) for p in few]
    for when in ("cold", "warm"):
        check(f"{module}.{fn.__name__} rows through the cache, {when}", row_cache.cached_map(module, fn, few, **kw), want)

# A whole-corpus pass checks its stored rows with index_deps_now(), which reads the sidecars' folders, the queue
# and the answer table once: it has to answer what index_row_deps() answers, for every kind of puzzle there is.
import blog_store
import shape_queue as _sq_now
_odd = {pid for pid, _ in list(source_rows.SOURCE_ANSWER_WRONG)[:20]} | set(list(blog_store.files())[:20]) | set(list(_sq_now._listed_by_puzzle())[:20])
_mixed = few + [p for p in real_all if p.stem in _odd]
with puzzle_paths.holding(), _sq_now.steady():
    puzzle_paths.relatives(real_all, puzzle_paths.PUZZLE_DIR.parent)
    _now = index_build.index_deps_now()
    check("index_deps_now() answers as index_row_deps() does", [_now(p, {"id": p.stem}) for p in _mixed],
          [index_build.index_row_deps(p, {"id": p.stem}) for p in _mixed])
check("(on puzzles with a sidecar, a queue row and a corrected answer among them)",
      [any(index_build.index_row_deps(p, {"id": p.stem})[i] for p in _mixed) for i in (0, 3, 4)], [True, True, True])
check("a pass's keys are the keys asked one at a time",
      row_cache._keys("some code", {p: "b10b" for p in few}), {p: row_cache._key("some code", p, "b10b") for p in few})
check("the listings held for a pass are let go after it", puzzle_paths._SNAPSHOT, None)

# The shape detectors (about 400 definitions: shape_queue.verdict and what it runs) are not in an index
# row's code key: only a puzzle the repair queue lists can have a verdict, and its row carries their
# key in its deps. So a rule edit moves the verdict's key and the listed rows' deps, never the row key.
import shape_queue
sq_text = Path("tools/shape_queue.py").read_text(encoding="utf-8")
sig = "def exempt_reason(pid, reason, puzzle=None):"
check("shape_queue.exempt_reason is where this test edits it", sq_text.count(sig), 1)


def code_key(module, roots, texts=None, opaque=code_reach.TRANSPORT):
    return code_reach.text_key_of(code_reach.reach(module, roots, texts, opaque=opaque))


edited = {"shape_queue": sq_text.replace(sig, "def exempt_reason(pid, reason, puzzle=None, unused=None):")}
idx_roots = IDX[1]
opaque = row_cache.opaque_for(*IDX)
check("an edit to a shape rule leaves the index row's code key",
      code_key("fetch_puzzle", idx_roots, edited, opaque=opaque), code_key("fetch_puzzle", idx_roots, opaque=opaque))
check("it moves the verdict's key",
      code_key("shape_queue", {"verdict"}, edited) != code_key("shape_queue", {"verdict"}), True)
check("(and would have moved the row key before: the edit is reached through the verdict)",
      code_key("fetch_puzzle", idx_roots, edited) != code_key("fetch_puzzle", idx_roots), True)
check("an edit to the index row's own code still moves its key",
      code_key("fetch_puzzle", idx_roots, {"index_build": Path("tools/index_build.py").read_text(encoding="utf-8").replace(
          'def view_hash(view):', 'def view_hash(view, unused=None):')}, opaque=opaque)
      != code_key("fetch_puzzle", idx_roots, opaque=opaque), True)
check("the verdict's data files are keyed through verdict_code, not the row key",
      {p.name for p in row_cache.keyed_inputs("shape_queue", {"verdict"})[0]} - {p.name for p in row_cache.keyed_inputs(*IDX)[0]} != set(), True)
# How the queue's files are listed, read and held is no part of the row key: a row takes its own puzzle's entry, which is
# in its deps. (An edit to shape_queue.stamp made all ~111k rows again, 418 s, 2026-12-23.)
for name in ("stamp", "rows", "files", "load_all", "read", "_listed_by_puzzle"):
    head = next(line for line in sq_text.splitlines() if line.startswith(f"def {name}("))
    loader = {"shape_queue": sq_text.replace(head, head + "\n    unused = None", 1)}
    check(f"an edit to shape_queue.{name} leaves the index row's code key",
          code_key("fetch_puzzle", idx_roots, loader, opaque=opaque), code_key("fetch_puzzle", idx_roots, opaque=opaque))
    check(f"(it is reached, but for that: {name})", ("shape_queue", name) in code_reach.reach(
        "fetch_puzzle", idx_roots, opaque=[d for d in opaque if d != "shape_queue._listed_by_puzzle"]), True)
check("and the row reads the queue by no other way",
      sorted(n for m, n in code_reach.reach("fetch_puzzle", idx_roots, opaque=opaque) if m == "shape_queue"),
      ["_by_entry", "_with_kept", "clue_key", "hidden", "listed", "listed_ids"])
row_reads = code_reach.reach("fetch_puzzle", {"index_row"}, opaque=row_cache.opaque_for("fetch_puzzle", {"index_row"}))
deps_read = code_reach.reach("fetch_puzzle", {"index_row_deps"}, opaque=())
for name in ("shim_record.md5", "index_build.sidecar_blob", "index_build.answer_rows"):
    check(f"{name} is left out of the key, and asked by the deps, not by the row",
          (name in opaque, tuple(name.split(".")) in deps_read, tuple(name.split(".")) in row_reads), (True, True, False))
check("nor the list's one-file form", [p.name for p in row_cache.keyed_inputs(*IDX)[0] if "shape_reannotate" in p.name], [])
real_by = shape_queue._listed_by_puzzle
try:
    entry = {"number": 1, "direction": "across"}
    shape_queue._listed_by_puzzle = lambda: {"p-1": {"1a": "why"}, "p-2": {"2d": "no such clue"}}
    check("what a row takes of the queue is what its deps say of it",
          [(sorted(shape_queue.listed({"id": p, "entries": [entry]}).values()), shape_queue.listed_ids(p)) for p in ("p-1", "p-2", "p-3")],
          [(["why"], (("1a", "why"),)), ([], (("2d", "no such clue"),)), ([], ())])
finally:
    shape_queue._listed_by_puzzle = real_by
real_listed = shape_queue.listed_ids
try:
    shape_queue.listed_ids = lambda _pid: ()
    check("a puzzle the queue does not list carries no verdict code in its deps",
          index_build.index_row_deps(few[0], {"id": few[0].stem})[-1], None)
    shape_queue.listed_ids = lambda _pid: (("1a", "reason"),)
    check("a listed puzzle carries it",
          index_build.index_row_deps(few[0], {"id": few[0].stem})[-1], row_cache.verdict_code())
finally:
    shape_queue.listed_ids = real_listed

# The solvers' picks get new puzzles every day: a row carries its own puzzle's in its deps, and the table is no part
# of the key (all ~111k index rows were made again after each daily ratings commit).
import solver_pick
check("the picks are not in the index row's key", [p.name for p in row_cache.keyed_inputs(*IDX)[0] if p == solver_pick.DATA], [])
check("(they were, but for the deps)", ("solver_pick", "DATA") in code_reach.reach(
    "fetch_puzzle", idx_roots, opaque=[d for d in opaque if d != "solver_pick.load"]), True)
real_flat = solver_pick._FLAT.get("flat")
try:
    pid, other = few[0].stem, few[1].stem
    was = [index_build.index_row_deps(p, {"id": p.stem}) for p in few[:2]]
    solver_pick._FLAT["flat"] = {**solver_pick.flatten(solver_pick.load()), pid: {"99-across"}}
    now = [index_build.index_row_deps(p, {"id": p.stem}) for p in few[:2]]
    check("a new pick re-makes its own puzzle's row and no other", [a != b for a, b in zip(was, now)], [True, False])
finally:
    solver_pick._FLAT.clear()
    solver_pick._FLAT.update({"flat": real_flat} if real_flat is not None else {})

# difficulty.checked(), the rows tools/difficulty_check.py and
# tools/snitch_report.py read, rates a file as score() and raw() rate it,
# cold and warm, and carries the fields those reports read off the file.
from types import SimpleNamespace
from puzzle_io import puzzle_is_annotated, read_puzzle_view
real = sorted(Path("puzzles").resolve().glob("*/*/*-[0-9]*.json"))
sample = real[::max(1, len(real) // 60)]
ctx = SimpleNamespace(rank=difficulty.ranks(), base=difficulty.load_baseline(),
                      history={f.stem: {"answer_novelty": 1.5, "pairing_novelty": 0.25} for f in sample[::2]})
want = []
for f in sample:
    puz = read_puzzle_view(f)
    want.append((puz["id"], puz.get("series"), series_meta.puzzle_day(puz), puzzle_is_annotated(puz),
                 difficulty.score(puz, ctx), difficulty.raw(puz, ctx)))
check("the sample holds a rated puzzle", any(w[4] for w in want), True)
for when in ("cold", "warm"):
    got = [(r["pid"], r["series"], r["date"], r["annotated"], difficulty.checked_score(r, ctx),
            difficulty.checked_raw(r, ctx)) for r in difficulty.checked(sample)]
    check(f"checked() rows rate as score() and raw(), {when}", got, want)

for f in fails:
    print("FAIL", f)
print("ok" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
