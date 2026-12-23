#!/usr/bin/env python3
"""Corpus rows a code change left cold, shared out over the jobs of one CI run (tests.yml).

    row_share.py net MAP    # with the cache credentials: saves this job's share of the map's rows and brings the others'
    row_share.py part       # this job's parts alone, where it waits for another's index (tools/ci_corpus_index.sh)

An edit to the code that views a puzzle (tools/wordplay.py) left each of ten jobs to make all ~111,000 digests, 160 s
of all its cores, and one to the code of an index row each of eight to make all the index's (a push that touched
shape_queue.stamp alone took 418 s). Now a job that lacks the rows of a map of SHARED (fill, which row_cache.cached_map
asks where CT_ROWS_JOB, the job's name, is set) makes its own part of the puzzles, and takes the others' parts from a
cache named by the commit, the run and its attempt. A push that leaves them warm makes no share and waits for none.

A shared row is a row of the store and nothing else: its key is the code, the file's path and its content, and it
carries its deps. The shares are copied into the store, and cached_map then reads it as ever: it serves a row it would
have served had an earlier run saved it. A share that is late is made by the jobs that wait for it.

An index row also writes the puzzle's shim, whose hash is in the row's deps. A share holds the text of each shim its
making changed, and the taker writes it; a shim here that is still not the row's fails the deps, and the row is made here.

A job not in a map's jobs makes no part and takes them all. The map has no network, so a process begun beside the
cache restores has (net), and the two speak through files in DIR/MAP: made (this job's share is written, if it has
one), here-N (part N has come), enough (no more is wanted).
"""
import contextlib
import os
import pickle
import sqlite3
import subprocess
import sys
import time
import typing
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

#: The jobs that make a part of the digests each: those that read them, but tests 0 (Chrome's, on a slower core).
#: tests/test_row_share.py holds this to the workflow.
JOBS = ("generated", "pages", *(f"smoke-{n}" for n in range(3)), *(f"tests-{n}" for n in range(1, 4)))
#: Of the index's rows and the ratings': `generated` holds no shims and builds no index of its own when there is no early one.
INDEX_JOBS = ("tests-0", *JOBS[1:])


class Shared(typing.NamedTuple):
    name: str                       # its folder in DIR
    jobs: tuple
    whole: typing.Callable          # the map over the whole corpus
    shims: bool = False             # whether its function writes the puzzles' shims


def _digests():
    import fetch_puzzle
    import view_digest
    view_digest.digests(fetch_puzzle.puzzle_files())


def _index_rows():
    import fetch_puzzle
    if wait := os.environ.get(fetch_puzzle.SHIMS_WAIT):
        subprocess.run(wait, shell=True, check=True, stdout=sys.stderr)
    fetch_puzzle.index_rows(fetch_puzzle.puzzle_files())


def _ratings():
    import difficulty
    difficulty.difficulty_rows()


#: The maps shared, as row_cache names each, in the order `part` makes them: the rest start from the digests.
SHARED = {"view_digest.digest_row": Shared("views", JOBS, _digests),
          "fetch_puzzle.index_row": Shared("index", INDEX_JOBS, _index_rows, shims=True),
          "difficulty.difficulty_row": Shared("ratings", INDEX_JOBS, _ratings)}
DIR = "~/rows-share"
#: A map that lacks fewer rows than this makes them itself: a store a day old lacks thousands, and no job shares those.
TAKE_MIN = 20000
#: How long the others' shares are asked for, and how long none may come before a map makes one itself.
POLL_S, GAP_S = 120, 8


class PartMade(Exception):
    """Raised out of the map `part` is asked for, once this job's part of it is given out (its argument) or none is wanted."""


#: The map whose part alone is wanted (alone).
_alone = [None]


def folder(m):
    return Path(DIR).expanduser() / m.name


def part(path, m):
    """The number of the job of m.jobs the puzzle file falls to, the same in every job."""
    return zlib.crc32(path.name.encode("utf-8", "surrogateescape")) % len(m.jobs)


def there(m, name):
    return (folder(m) / name).exists()


def write_share(conn, prefix, out, shims=None):
    """The store's rows of the code `prefix` whose paths fall to this job, as the sqlite file `out`, whole or not at
    all. `shims`: {shim name: its hash before the rows were made} of the part; the text of each that is another now goes too."""
    import puzzle_paths
    import row_cache
    tmp = out.with_name(f".{out.name}")
    tmp.unlink(missing_ok=True)
    with sqlite3.connect(tmp) as share:
        share.execute(row_cache.ROWS_TABLE)
        share.execute("CREATE TABLE shims(name TEXT PRIMARY KEY, text BLOB)")
        for row in conn.execute("SELECT key, val, deps, used FROM rows WHERE key >= ? AND key < ?", (prefix + ":", prefix + ";")):
            if shims is not None:
                made = pickle.loads(row[1])
                if made["file"] not in shims:
                    continue
                if shims[made["file"]] != made["v"]:
                    share.execute("INSERT INTO shims VALUES(?,?)",
                                  (made["file"], (puzzle_paths.PUZZLE_DIR / made["file"]).read_bytes()))
            share.execute("INSERT INTO rows VALUES(?,?,?,?)", row)
    share.close()
    os.replace(tmp, out)


def copied(conn, prefix, share):
    """How many rows of the code `prefix` the file `share` holds, put in the store as they are, and its shims on disk."""
    import puzzle_paths
    try:
        with contextlib.closing(sqlite3.connect(f"file:{share}?mode=ro", uri=True)) as held:
            rows = held.execute("SELECT key, val, deps, used FROM rows WHERE key >= ? AND key < ?",
                                (prefix + ":", prefix + ";")).fetchall()
            shims = held.execute("SELECT name, text FROM shims").fetchall()
        for name, text in shims:
            (puzzle_paths.PUZZLE_DIR / name).write_bytes(text)
        with conn:
            conn.executemany("INSERT OR REPLACE INTO rows VALUES(?,?,?,?)", rows)
        return len(rows)
    except sqlite3.Error as err:
        print(f"row share: {share.name} is unreadable: {err!r}", file=sys.stderr)
        return 0


def fill(conn, ns, prefix, lack, make):
    """Bring the store `conn` the rows of the map `ns` (of the code `prefix`) that it lacks, those of the paths
    `lack`: this job's part made by `make(paths)`, the others' as their jobs send them, and one that keeps the rest
    waiting (its job waits for a runner) made here too. How many rows that was; 0 for a map that is not shared
    or lacks few."""
    m = SHARED.get(ns)
    if m is None or len(lack) < TAKE_MIN:
        if m and _alone[0] == ns:
            raise PartMade(False)
        return 0
    began, parts = time.monotonic(), [[] for _ in m.jobs]
    for path in lack:
        parts[part(path, m)].append(path)
    folder(m).mkdir(parents=True, exist_ok=True)
    job, left = os.environ.get("CT_ROWS_JOB"), list(range(len(m.jobs)))
    if job in m.jobs:
        left.remove(own := m.jobs.index(job))
        if parts[own]:
            before = None
            if m.shims:
                import puzzle_paths
                import shim_record
                before = {f"{p.stem}.js": shim_record.md5(puzzle_paths.shim_path(p)) for p in parts[own]}
            make(parts[own])
            write_share(conn, prefix, folder(m) / f"{own}.sqlite", before)
    (folder(m) / "made").touch()
    mine, last = time.monotonic() - began, time.monotonic()
    if _alone[0] == ns:
        print(f"row share: {ns}: this job's part in {mine:.1f}s", file=sys.stderr, flush=True)
        raise PartMade(True)
    n, late = 0, []
    while left:
        if came := [k for k in left if there(m, f"here-{k}")]:
            n += sum(copied(conn, prefix, folder(m) / f"{k}.sqlite") for k in came)
            left, last = [k for k in left if k not in came], time.monotonic()
        elif time.monotonic() - last > GAP_S:
            late.append(left.pop((m.jobs.index(job) if job in m.jobs else 0) % len(left)))   # not the same one in each job
            make(parts[late[-1]])
        else:
            time.sleep(0.1)
    (folder(m) / "enough").touch()
    print(f"row share: {ns}: {len(lack)} rows in {time.monotonic() - began:.1f}s: this job's part in {mine:.1f}s, {n} rows "
          f"from other jobs, and {len(late)} late part(s) made here{': ' if late else ''}"
          f"{', '.join(m.jobs[k] for k in late)}", file=sys.stderr, flush=True)
    return len(lack)


def alone():
    """This job's part of each map, made and given out, where the store lacks the rows. When it lacks the digests, those
    alone: the other maps ask for the whole corpus's first."""
    import puzzle_paths
    with puzzle_paths.holding():
        for ns, m in SHARED.items():
            if os.environ.get("CT_ROWS_JOB") not in m.jobs:
                continue
            _alone[0] = ns
            try:
                m.whole()
            except PartMade as done:
                if ns == "view_digest.digest_row" and done.args[0]:
                    break
            finally:
                _alone[0] = None


def cache(mode, m, k):
    """tools/cache_bg.sh's `mode` of part `k` of the map."""
    run = "-".join(os.environ[v] for v in ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"))
    done = subprocess.run(["bash", "tools/cache_bg.sh", "run", mode, f"share-{m.name}{k}"], capture_output=True, text=True,
                          env={**os.environ, "CB_KEY": f"rows-share-{run}-{m.name}{k}",
                               "CB_PATH": f"{DIR}/{m.name}/{k}.sqlite", "CB_RESTORE_KEYS": ""})
    if done.returncode:
        print((done.stdout + done.stderr)[-1500:])


def bring(m, k):
    cache("restore", m, k)
    if there(m, f"{k}.sqlite"):
        (folder(m) / f"here-{k}").touch()


def net(name):
    """Begun once `made` is there."""
    m = next(m for m in SHARED.values() if m.name == name)
    began, job, left = time.monotonic(), os.environ.get("CT_ROWS_JOB"), list(range(len(m.jobs)))
    if job in m.jobs:
        left.remove(own := m.jobs.index(job))
        if there(m, f"{own}.sqlite"):
            cache("save", m, own)
    while left and time.monotonic() - began < POLL_S and not there(m, "enough"):
        with ThreadPoolExecutor(3) as pool:   # each ask is a node process: one to a share took two of the cores
            list(pool.map(lambda k: bring(m, k), left))
        left = [k for k in left if not there(m, f"here-{k}")]
        time.sleep(0.5)


if __name__ == "__main__":
    if sys.argv[1:2] == ["net"] and sys.argv[2:] and sys.argv[2] in {m.name for m in SHARED.values()}:
        net(sys.argv[2])
    elif sys.argv[1:] == ["part"]:
        # row_cache.cached_map asks the module it imports, not this one.
        import row_share
        row_share.alone()
    else:
        sys.exit(__doc__.split("\n\n")[1])
