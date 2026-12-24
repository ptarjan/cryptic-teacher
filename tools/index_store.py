"""puzzles/index.json's rows by id, without parsing the whole index for a few of them.

    rows_of(index_path, ids)   # {id: its row}, for the ids the index has

The index is one 60 MB JSON file: a process that asked it about a few hundred queued puzzles spent
seconds and ~500 MB on the other 110,000, and several asked at once (a cloud pick, the burn's
re-plan and its launch gate, 2026-12-24). Here the first to ask after the index moved copies its rows
into a small sqlite file, under a lock, and everyone else looks up the ids it wants.

The copy is of one index file, named by its path, and holds the (mtime, size, inode) it was made from: an
index written since is copied again before anything is answered, so the rows are always those of the file as
it is. A store that cannot be used costs the whole parse, never a wrong answer.
"""
import fcntl
import hashlib
import json
import os
import sqlite3
import sys
from pathlib import Path

STORE_DIR = Path.home() / ".cache" / "cryptic-teacher"
#: Ids looked up in one query.
PART = 900


def parse(index_path):
    """Every row of the index, listed and unlisted, in its order; [] when there is none to read."""
    try:
        index = json.loads(Path(index_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return index.get("puzzles", []) + index.get("unlisted", [])


def store_path(index_path):
    key = hashlib.sha1(str(Path(index_path).resolve()).encode()).hexdigest()[:12]
    return STORE_DIR / f"index-rows-{key}.sqlite"


def _stamp(index_path):
    st = os.stat(index_path)
    return json.dumps([st.st_mtime_ns, st.st_size, st.st_ino])


def _open(path, stamp):
    """The store at `path` when it is a copy of the index of `stamp`, else None."""
    if not path.exists():
        return None
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=60)
    try:
        if conn.execute("SELECT stamp FROM made").fetchone() == (stamp,):
            return conn
    except sqlite3.Error as err:
        print(f"index store {path}: {err!r}; making it again", file=sys.stderr)
    conn.close()
    return None


def _made(index_path, path):
    """The store at `path`, made anew off the index unless another process has by the time the lock is ours: a second
    one waits for the first. Written beside it and moved into place, so a reader never meets half of one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path.with_name(path.name + ".lock"), "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        stamp = _stamp(index_path)
        conn = _open(path, stamp)
        if conn is not None:
            return conn
        tmp = path.with_name(path.name + ".tmp")
        tmp.unlink(missing_ok=True)
        new = sqlite3.connect(tmp)
        try:
            new.execute("PRAGMA journal_mode=OFF")
            new.execute("PRAGMA synchronous=OFF")
            new.execute("CREATE TABLE rows(id TEXT PRIMARY KEY, row TEXT)")
            new.execute("CREATE TABLE made(stamp TEXT)")
            with new:
                # As {r["id"]: r for r in rows} has it, the last row of an id stands.
                new.executemany("INSERT OR REPLACE INTO rows VALUES(?,?)",
                                ((r["id"], json.dumps(r, ensure_ascii=False, separators=(",", ":")))
                                 for r in parse(index_path)))
                # An index replaced while it was read has another stamp by now: the next to ask copies it again.
                new.execute("INSERT INTO made VALUES(?)", (stamp,))
        finally:
            new.close()
        tmp.replace(path)
        return sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=60)


def rows_of(index_path, ids):
    """{id: row} for each of `ids` the index at index_path has a row for; {} when there is no index."""
    ids = list(dict.fromkeys(ids))
    try:
        stamp = _stamp(index_path)
    except OSError:
        return {}
    if not ids:
        return {}
    path, conn = store_path(index_path), None
    try:
        conn = _open(path, stamp) or _made(index_path, path)
        out = {}
        for i in range(0, len(ids), PART):
            part = ids[i:i + PART]
            out.update((k, json.loads(row)) for k, row in conn.execute(
                f"SELECT id, row FROM rows WHERE id IN ({','.join('?' * len(part))})", part))
        return out
    except (OSError, sqlite3.Error) as err:
        print(f"index store {path}: {err!r}; reading the whole index", file=sys.stderr)
        want = set(ids)
        return {r["id"]: r for r in parse(index_path) if r["id"] in want}
    finally:
        if conn is not None:
            conn.close()
