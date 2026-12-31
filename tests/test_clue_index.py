#!/usr/bin/env python3
# Does StoredClueIndex answer exactly what ClueIndex.build() answers, as files
# are added, edited and deleted, and when its store is corrupt?
#
#     python3 tests/test_clue_index.py
#
# A scratch git checkout holds a few real puzzles plus a copy of one filed
# under another id. After each change to the tree (an untracked copy, an
# edited file, a deleted file) a fresh StoredClueIndex.open() on a scratch
# store must give build()'s ids, sizes, matches() for every puzzle and pairs(),
# and only the changed files may be parsed again. A store overwritten with
# garbage is rebuilt, several processes may meet at the store, one may stop midway,
# a file may change between the listing and its read, and add()/discard() change one
# process's view as they do on a ClueIndex. Never reads ~/.cache: the store is in the scratch dir.
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import clue_index
import integrity_audit
import puzzle_paths
from clue_index import ClueIndex, StoredClueIndex

fails = []
real = [puzzle_paths.find(p) for p in ("times-27331", "times-29539", "cryptic-25328",
                                       "everyman-4165", "book-8001")]
scratch = Path(tempfile.mkdtemp())
store = scratch / "store"
root = scratch / "repo"
puzzle_paths.PUZZLE_DIR = root / "puzzles"
for path in real:
    dest = puzzle_paths.PUZZLE_DIR / path.relative_to(path.parents[2])
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(path, dest)


def git(*args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


git("init", "-q")
git("add", "puzzles")
git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "fixture")

parsed = []
real_parse = clue_index._parse
clue_index._parse = lambda data: parsed.append(json.loads(data).get("id")) or real_parse(data)


def same(tag, reparsed):
    parsed.clear()
    old, new = ClueIndex.build(), StoredClueIndex.open(store)
    sizes = {pid: n for pid, (_, n) in new.by_pid.items()}
    if sizes != old.size:
        fails.append(f"{tag}: ids/sizes {sizes} != {old.size}")
    for pid, keys in old.keys.items():
        if sorted(old.matches(pid, keys)) != sorted(new.matches(pid, keys)):
            fails.append(f"{tag}: matches({pid}) {new.matches(pid, keys)} != {old.matches(pid, keys)}")
    if old.pairs() != new.pairs():
        fails.append(f"{tag}: pairs {new.pairs()} != {old.pairs()}")
    if sorted(parsed) != sorted(reparsed):
        fails.append(f"{tag}: parsed {sorted(parsed)}, wanted only {sorted(reparsed)}")
    print(f"  {tag}: {len(old.size)} ids, {len(old.pairs())} pair(s), parsed {len(parsed)}")
    return old, new


ids = [p.stem for p in real]
same("fresh store", ids)
same("unchanged tree", [])

copy = json.loads(real[0].read_text())
copy["id"] = "times-1"
copy_path = puzzle_paths.find("times-27331").with_name("times-1.json")
copy_path.write_text(json.dumps(copy))
old, _ = same("untracked copy", ["times-1"])
if not any("times-1" in pair for pair in old.pairs()):
    fails.append("the fixture copy is no near-duplicate: the test proves nothing")

# Without the look for edited files (edits=False) git is not asked to stat the corpus, and the new file is found.
asked, real_records = [], integrity_audit._git_records
integrity_audit._git_records = lambda *a: asked.append(a) or real_records(*a)
few = StoredClueIndex.open(store, edits=False)
integrity_audit._git_records = real_records
if [a for a in asked if "-m" in a] or not asked:
    fails.append(f"edits=False asked git {asked}")
keys = clue_index.clue_keys(copy)
if sorted(few.matches("times-0", keys)) != sorted(old.matches("times-0", keys)) or "times-1" not in [m[0] for m in few.matches("times-0", keys)]:
    fails.append(f"edits=False: {few.matches('times-0', keys)} != {old.matches('times-0', keys)}")

edited = json.loads(real[0].read_text())
for e in edited["entries"][:12]:
    e["clue"]["text"] += " reworded"
real_path = puzzle_paths.find("times-27331")
real_path.write_text(json.dumps(edited))
same("edited tracked file", ["times-27331"])

copy_path.unlink()
same("deleted copy", [])

(store / next(p.name for p in store.glob("clue-keys-*.sqlite"))).write_bytes(b"not a database" * 100)
for f in store.glob("clue-keys-*.sqlite-*"):
    f.unlink()
same("corrupt store", ids)

old, new = same("again", [])
a = "cryptic-25328"
for idx in (old, new):
    idx.discard(a)
    idx.add("times-2", json.loads((puzzle_paths.find("everyman-4165")).read_text()))
for pid, keys in old.keys.items():
    if sorted(old.matches(pid, keys)) != sorted(new.matches(pid, keys)):
        fails.append(f"after add/discard: matches({pid}) {new.matches(pid, keys)} != {old.matches(pid, keys)}")
if old.pairs() != new.pairs():
    fails.append(f"after add/discard: pairs {new.pairs()} != {old.pairs()}")

[path] = store.glob("clue-keys-*.sqlite")


def ask(sql):
    conn = clue_index._connect(path)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


# What is met is appended, and answers from there; folded into the tables, the answers are the same, also for a process
# that opened before the fold.
if ask("SELECT count(*) FROM rows") != [(0,)] or ask("SELECT count(*) FROM fresh")[0][0] < len(ids):
    fails.append(f"nothing was appended: {ask('SELECT count(*) FROM fresh')}")
before = StoredClueIndex.open(store)
moved = ask("SELECT count(*) FROM fresh")[0][0]
clue_index.FOLD_ROWS = 2
if clue_index.fold(store) != (moved, 0) or ask("SELECT count(*) FROM fresh") != [(0,)]:
    fails.append("a fold did not move every row of fresh")
old, new = same("folded", [])
for pid, keys in old.keys.items():
    if sorted(before.matches(pid, keys)) != sorted(old.matches(pid, keys)):
        fails.append(f"opened before the fold: matches({pid}) {before.matches(pid, keys)}")
if before.pairs() != old.pairs():
    fails.append(f"opened before the fold: pairs {before.pairs()}")

# One content both appended and folded (stored by a process that opened before the fold) counts once.
conn = clue_index._connect(path)
conn.execute("INSERT INTO fresh SELECT blob, pid, nkeys, keys FROM rows JOIN keys USING(id)")
conn.close()
same("stored twice", [])
clue_index.fold(store)
if ask("SELECT count(*), count(DISTINCT blob) FROM rows")[0] != (moved, moved):
    fails.append("a content folded twice has two rows")

# Another process that writes the store, or stopped while it did, holds up no one: what is lacking is read here, the
# new copy is found, and the next process stores it.
copy_path.write_text(json.dumps(copy))
clue_index.STORE_WAIT_S = 0.05
writer = subprocess.Popen(
    [sys.executable, "-c", "import sys, sqlite3, time; c = sqlite3.connect(sys.argv[1], isolation_level=None);"
     " c.execute('BEGIN IMMEDIATE'); c.execute('DELETE FROM rows'); c.execute('DELETE FROM clues');"
     " print('in', flush=True); time.sleep(600)", str(path)], stdout=subprocess.PIPE, text=True)
writer.stdout.readline()
old, _ = same("while another writes", ["times-1"])
if not any("times-1" in pair for pair in old.pairs()):
    fails.append("the copy was not found while another process writes")
writer.kill()   # midway: nothing of what it did stays
writer.wait()
writer.stdout.close()
same("the writer stopped midway", ["times-1"])
same("stored by then", [])

# A fold stopped midway leaves the store as it was.
real_take = clue_index._take_in


def stopped(conn, rows):
    real_take(conn, rows)
    raise KeyboardInterrupt


clue_index._take_in = stopped
try:
    clue_index.fold(store)
    fails.append("the fold was not stopped")
except KeyboardInterrupt:
    pass
clue_index._take_in = real_take
same("a fold stopped midway", [])

# A puzzle written between the listing and the read is indexed as it was read; one gone by then is left out.
changed = json.loads(json.dumps(copy))
for e in changed["entries"]:
    e["clue"]["text"] += " once"
copy_path.write_text(json.dumps(changed))
second = json.loads(json.dumps(changed))
for e in second["entries"][:3]:
    e["clue"]["text"] += " more"
gone = copy_path.with_name("times-3.json")
gone.write_text(json.dumps({**changed, "id": "times-3"}))
real_read = clue_index._read


def late(*a):
    copy_path.write_text(json.dumps(second))
    gone.unlink(missing_ok=True)
    return real_read(*a)


clue_index._read = late
same_now = StoredClueIndex.open(store)
clue_index._read = real_read
want = ClueIndex.build()
if {pid: n for pid, (_, n) in same_now.by_pid.items()} != want.size or same_now.pairs() != want.pairs():
    fails.append("a puzzle written after the listing is not indexed as it was read")
if [m[0] for m in same_now.matches("times-0", clue_index.clue_keys(second))] != ["times-1"]:
    fails.append("a puzzle written after the listing is not found by its new clues")
same("after it", [])

# Several processes at once on no store at all, as the burn's are: each comes to the whole corpus's answers.
code = ("import sys; sys.path.insert(0, sys.argv[1]); from pathlib import Path; import puzzle_paths, clue_index;"
        " puzzle_paths.PUZZLE_DIR = Path(sys.argv[2]); clue_index.WHOLE = int(sys.argv[4]);"
        " i = clue_index.StoredClueIndex.open(Path(sys.argv[3])); assert i.fallback is None;"
        " print(sorted((p, n) for p, (_, n) in i.by_pid.items()), i.pairs())")
want = f"{sorted(want.size.items())} {want.pairs()}\n"
for whole in (20000, 1):   # each reading for itself, and one filling the store for all
    fresh_store = scratch / f"store-{whole}"
    runs = [subprocess.Popen([sys.executable, "-c", code, str(Path(clue_index.__file__).parent), str(puzzle_paths.PUZZLE_DIR),
                              str(fresh_store), str(whole)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            for _ in range(3)]
    for run in runs:
        out, err = run.communicate(timeout=120)
        if (out, err) != (want, ""):
            fails.append(f"at once, WHOLE {whole}: {out!r} {err!r}, wanted {want!r}")

# Contents no file has any more are dropped once they are a third of the store.
conn = clue_index._connect(path)
conn.execute("BEGIN")
clue_index._take_in(conn, ((n.to_bytes(20, "big"), "times-1", 1, '["dead"]') for n in range(1100)))
conn.execute("COMMIT")
conn.close()
if clue_index.fold(store)[1] < 1100 or ask("SELECT count(*) FROM clues WHERE id NOT IN (SELECT id FROM rows)") != [(0,)]:
    fails.append("dead rows were not dropped whole")
same("dead rows dropped", [])

# The store of the older layout is taken over: no file is read again.
older = scratch / "older"
older.mkdir()
conn = sqlite3.connect(clue_index._store_path(older, ""))
conn.executescript("CREATE TABLE rows(id INTEGER PRIMARY KEY, blob TEXT UNIQUE, pid TEXT, nkeys INTEGER);"
                   "CREATE TABLE clues(key TEXT, id INTEGER, PRIMARY KEY(key, id)) WITHOUT ROWID;")
for rid, blob, pid, n, keys in ask("SELECT rows.id, lower(hex(blob)), pid, nkeys, keys FROM rows JOIN keys USING(id)"):
    conn.execute("INSERT INTO rows VALUES(?,?,?,?)", (rid, blob, pid, n))
    conn.executemany("INSERT INTO clues VALUES(?,?)", ((k, rid) for k in json.loads(keys)))
conn.commit()
conn.close()
store = older
same("older layout", [])

# One printing of a jigsaw puts the answer's first letter before each clue, another prints the clue alone.
if clue_index.clue_keys({"entries": [{"clue": "(K) Well-disposed, sort of?"}]}) \
        != clue_index.clue_keys({"entries": [{"clue": "Well-disposed, sort of?"}]}):
    fails.append("a jigsaw clue's letter hides that it is another printing's clue")

shutil.rmtree(scratch)
for f in fails:
    print("  FAIL:", f)
print("ok" if not fails else f"{len(fails)} failure(s)")
sys.exit(1 if fails else 0)
