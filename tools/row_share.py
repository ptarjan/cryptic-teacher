#!/usr/bin/env python3
"""View digests a code change left cold, shared out over the jobs of one CI run (tests.yml).

    row_share.py net    # with the cache credentials: saves this job's share and brings the others'
    row_share.py part   # this job's part alone, where it waits for another's index (tools/ci_corpus_index.sh)

An edit to the code that views a puzzle (tools/wordplay.py) left each of ten jobs to make all ~111,000 digests, 160 s
of all its cores. Now a job of JOBS that lacks them (fill, which row_cache.cached_map asks where CT_ROWS_JOB, the job's
name, is set) makes its own part of the puzzles, and takes the others' parts from a cache named by the commit, the run
and its attempt. A push that leaves them warm makes no share and waits for none.

A shared row is a row of the store and nothing else: its key is the code, the file's path and its content, and it
carries its deps. The shares are copied into the store, and cached_map then reads it as ever: it serves a row it would
have served had an earlier run saved it. A share that is late is made by the jobs that wait for it.

A job not in JOBS makes no part and takes them all. The map has no network, so a process begun
beside the cache restores has (net), and the two speak through files in DIR: made (this job's share is written, if it
has one), here-N (job N's has come), enough (no more is wanted).
"""
import os
import sqlite3
import subprocess
import sys
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

#: The jobs that make a part each: those that read the digests, but tests 0 (Chrome's, on a slower core).
#: tests/test_row_share.py holds this to the workflow.
JOBS = ("generated", "pages", *(f"smoke-{n}" for n in range(3)), *(f"tests-{n}" for n in range(1, 4)))
#: The map whose rows are shared, as row_cache names it.
SHARED = "view_digest.digest_row"
DIR = "~/rows-share"
#: A map that lacks fewer rows than this makes them itself: a store a day old lacks thousands, and no job shares those.
TAKE_MIN = 50000
#: How long the others' shares are asked for, and how long none may come before a map makes one itself.
POLL_S, GAP_S = 120, 8


def folder():
    return Path(DIR).expanduser()


def part(path):
    """The number of the job of JOBS the puzzle file falls to, the same in every job."""
    return zlib.crc32(path.name.encode("utf-8", "surrogateescape")) % len(JOBS)


def there(name):
    return (folder() / name).exists()


def write_share(conn, prefix, out):
    """The store's rows of the code `prefix`, as the sqlite file `out`, whole or not at all."""
    import row_cache
    tmp = out.with_name(f".{out.name}")
    tmp.unlink(missing_ok=True)
    with sqlite3.connect(tmp) as share:
        share.execute(row_cache.ROWS_TABLE)
        share.executemany("INSERT INTO rows VALUES(?,?,?,?)", conn.execute(
            "SELECT key, val, deps, used FROM rows WHERE key >= ? AND key < ?", (prefix + ":", prefix + ";")))
    share.close()
    os.replace(tmp, out)


def copied(conn, prefix, share):
    """How many rows of the code `prefix` the file `share` put in the store: as they are."""
    try:
        conn.execute("ATTACH ? AS share", (str(share),))
        try:
            with conn:
                return conn.execute("INSERT OR IGNORE INTO main.rows SELECT key, val, deps, used FROM share.rows"
                                    " WHERE key >= ? AND key < ?", (prefix + ":", prefix + ";")).rowcount
        finally:
            conn.execute("DETACH share")
    except sqlite3.Error as err:
        print(f"row share: {share.name} is unreadable: {err!r}", file=sys.stderr)
        return 0


def fill(conn, ns, prefix, lack, make):
    """Bring the store `conn` the rows of the map `ns` (of the code `prefix`) that it lacks, those of the paths
    `lack`: this job's part made by `make(paths)`, the others' as their jobs send them, and one that keeps the rest
    waiting (its job waits for a runner) made here too. How many rows that was; 0 for a map that is not shared
    or lacks few."""
    if ns != SHARED or len(lack) < TAKE_MIN:
        return 0
    began, parts = time.monotonic(), [[] for _ in JOBS]
    for path in lack:
        parts[part(path)].append(path)
    folder().mkdir(parents=True, exist_ok=True)
    job, left = os.environ.get("CT_ROWS_JOB"), list(range(len(JOBS)))
    if job in JOBS:
        left.remove(JOBS.index(job))
        if parts[JOBS.index(job)]:
            make(parts[JOBS.index(job)])
            write_share(conn, prefix, folder() / f"{JOBS.index(job)}.sqlite")
    (folder() / "made").touch()
    mine, last = time.monotonic() - began, time.monotonic()
    n, late = 0, []
    while left:
        if came := [k for k in left if there(f"here-{k}")]:
            n += sum(copied(conn, prefix, folder() / f"{k}.sqlite") for k in came)
            left, last = [k for k in left if k not in came], time.monotonic()
        elif time.monotonic() - last > GAP_S:
            late.append(left.pop())
            make(parts[late[-1]])
        else:
            time.sleep(0.1)
    (folder() / "enough").touch()
    print(f"row share: {ns}: {len(lack)} rows in {time.monotonic() - began:.1f}s: this job's part in {mine:.1f}s, {n} rows "
          f"from other jobs, and {len(late)} late part(s) made here{': ' if late else ''}"
          f"{', '.join(JOBS[k] for k in late)}", file=sys.stderr, flush=True)
    return len(lack)


def alone():
    """This job's part, made and given out, when the store lacks the digests."""
    import puzzle_integrity
    import puzzle_paths
    import row_cache
    import view_digest
    job, prefix = os.environ.get("CT_ROWS_JOB"), row_cache._prefix(row_cache.code_for(*SHARED.split(".")))
    conn = row_cache._open()
    listed = puzzle_integrity.listing()
    paths = [puzzle_paths.PUZZLE_DIR.parent / n for n in puzzle_integrity.published(listed)]
    held = conn.execute("SELECT count(*) FROM rows WHERE key >= ? AND key < ?", (prefix + ":", prefix + ";")).fetchone()[0]
    if job not in JOBS or len(paths) - held < TAKE_MIN:
        return
    view_digest.digests([p for p in paths if part(p) == JOBS.index(job)], listed)
    folder().mkdir(parents=True, exist_ok=True)
    write_share(conn, prefix, folder() / f"{JOBS.index(job)}.sqlite")
    (folder() / "made").touch()


def cache(mode, k):
    """tools/cache_bg.sh's `mode` of job `k`'s share."""
    run = "-".join(os.environ[v] for v in ("GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"))
    done = subprocess.run(["bash", "tools/cache_bg.sh", "run", mode, f"share{k}"], capture_output=True, text=True,
                          env={**os.environ, "CB_KEY": f"rows-share-{run}-{k}", "CB_PATH": f"{DIR}/{k}.sqlite",
                               "CB_RESTORE_KEYS": ""})
    if done.returncode:
        print((done.stdout + done.stderr)[-1500:])


def bring(k):
    cache("restore", k)
    if there(f"{k}.sqlite"):
        (folder() / f"here-{k}").touch()


def net():
    """Begun once `made` is there."""
    began, job, left = time.monotonic(), os.environ.get("CT_ROWS_JOB"), list(range(len(JOBS)))
    if job in JOBS:
        left.remove(JOBS.index(job))
        cache("save", JOBS.index(job))
    while left and time.monotonic() - began < POLL_S and not there("enough"):
        with ThreadPoolExecutor(3) as pool:   # each ask is a node process: one to a share took two of the cores
            list(pool.map(bring, left))
        left = [k for k in left if not there(f"here-{k}")]
        time.sleep(0.5)


if __name__ == "__main__":
    if sys.argv[1:] not in (["net"], ["part"]):
        sys.exit(__doc__.split("\n\n")[1])
    {"net": net, "part": alone}[sys.argv[1]]()
