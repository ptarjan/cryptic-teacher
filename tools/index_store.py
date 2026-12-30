"""puzzles/index.json's rows by id, without parsing the whole index for a few of them.

    rows_of(index_path, ids)   # {id: its row}, for the ids the index has
    listed_rows(index_path)    # every listed puzzle's row, in order, less BULK
    all_rows(index_path)       # and the unlisted behind them
    has_rows(index_path)       # whether it has any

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
import time
from pathlib import Path

STORE_DIR = Path.home() / ".cache" / "cryptic-teacher"
#: Ids looked up in one query.
PART = 900
#: What a puzzle page is made from and no queue asks: most of a row's bytes (45 of the index's 60 MB).
BULK = ("difficulty", "famHits", "name", "pageView", "file", "v")
#: The store's tables, by number: one laid out otherwise is made again.
LAYOUT = 3
#: A store unused for this many days is of a tree that is gone.
KEEP_DAYS = 7


def parse(index_path):
    """(the listed rows, the unlisted ones) of the index, in its order."""
    index = json.loads(Path(index_path).read_text(encoding="utf-8"))
    return index.get("puzzles", []), index.get("unlisted", [])


def _rows(index_path):
    """(whether it is listed, row) of each row of the index in turn, a megabyte of the file held at a time: parsed whole,
    its 130,000 rows were most of a plan's 780 MB (2026-12-29), and one plan after each new index does this."""
    decoder, space = json.JSONDecoder(), " \t\r\n"
    with open(index_path, encoding="utf-8") as f:
        text, at, over = "", 0, False

        def more():
            """Another part of the file behind what is not used yet."""
            nonlocal text, at, over
            part = f.read(1 << 20)
            text, at, over = text[at:] + part, 0, not part

        def mark():
            """The next character that is no space, passed."""
            nonlocal at
            while True:
                while at < len(text) and text[at] in space:
                    at += 1
                if at < len(text):
                    at += 1
                    return text[at - 1]
                if over:
                    raise ValueError(f"{index_path} ends in the middle")
                more()

        def value():
            """The value that begins at the next mark. It has ended when a mark or a space is behind it: a number cut by the
            part's end reads as another."""
            nonlocal at
            mark()
            at -= 1
            while True:
                try:
                    got, end = decoder.raw_decode(text, at)
                    if over or (end < len(text) and text[end] in space + ",:]}"):
                        at = end
                        return got
                except ValueError:
                    if over:
                        raise
                more()
        if mark() != "{":
            raise ValueError(f"{index_path} is no object")
        while True:
            key = value()
            if mark() != ":":
                raise ValueError(f"{index_path}: no value for {key!r}")
            if key not in ("puzzles", "unlisted"):
                value()
            elif mark() != "[":
                raise ValueError(f"{index_path}: {key} is no list")
            elif mark() != "]":
                at -= 1
                while True:
                    yield key == "puzzles", value()
                    if (end := mark()) != ",":
                        break
                if end != "]":
                    raise ValueError(f"{index_path}: {key} does not end")
            if mark() == "}":
                return


def _light(row):
    return {k: v for k, v in row.items() if k not in BULK}


def _dump(row):
    return json.dumps(row, ensure_ascii=False, separators=(",", ":"))


def store_path(index_path):
    key = hashlib.sha1(str(Path(index_path).resolve()).encode()).hexdigest()[:12]
    return STORE_DIR / f"index-rows-{key}.sqlite"


def _stamp(index_path):
    st = os.stat(index_path)
    return json.dumps([LAYOUT, st.st_mtime_ns, st.st_size, st.st_ino])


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
        for old in path.parent.glob("index-rows-*.sqlite"):
            if time.time() - old.stat().st_mtime > KEEP_DAYS * 86400:
                old.unlink(missing_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.unlink(missing_ok=True)
        new = sqlite3.connect(tmp)
        try:
            new.execute("PRAGMA journal_mode=OFF")
            new.execute("PRAGMA synchronous=OFF")
            new.execute("CREATE TABLE rows(id TEXT PRIMARY KEY, row TEXT)")
            new.execute("CREATE TABLE light(row TEXT, listed INTEGER)")
            new.execute("CREATE TABLE made(stamp TEXT)")
            with new:
                for listed, r in _rows(index_path):
                    # As {r["id"]: r for r in rows} has it, the last row of an id stands; the listed are written first.
                    new.execute("INSERT OR REPLACE INTO rows VALUES(?,?)", (r["id"], _dump(r)))
                    new.execute("INSERT INTO light VALUES(?,?)", (_dump(_light(r)), listed))
                # An index replaced while it was read has another stamp by now: the next to ask copies it again.
                new.execute("INSERT INTO made VALUES(?)", (stamp,))
        finally:
            new.close()
        tmp.replace(path)
        return sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=60)


def _ask(index_path, read, whole):
    """read(the store's connection), or whole(listed, unlisted) off the index itself when the store cannot be used.
    No index at all raises: that is no fault of the store's, and there is nothing to read whole."""
    path, stamp, conn = store_path(index_path), _stamp(index_path), None
    try:
        conn = _open(path, stamp) or _made(index_path, path)
        return read(conn)
    except (OSError, sqlite3.Error) as err:
        print(f"index store {path}: {err!r}; reading the whole index", file=sys.stderr)
        return whole(*parse(index_path))
    finally:
        if conn is not None:
            conn.close()


def listed_rows(index_path):
    """[row] of every listed puzzle, less BULK, in the index's order: what a picker sorts through, for a fifth of the
    memory of the whole. An index that is missing or does not parse raises."""
    return _ask(index_path, lambda conn: [json.loads(r) for (r,) in conn.execute("SELECT row FROM light WHERE listed ORDER BY rowid")],
                lambda listed, _: [_light(r) for r in listed])


def all_rows(index_path):
    """listed_rows() and the unlisted ones behind them."""
    return _ask(index_path, lambda conn: [json.loads(r) for (r,) in conn.execute("SELECT row FROM light ORDER BY listed DESC, rowid")],
                lambda listed, unlisted: [_light(r) for r in (*listed, *unlisted)])


def has_rows(index_path):
    """Whether the index has a row; not when there is none to read."""
    try:
        return _ask(index_path, lambda conn: conn.execute("SELECT 1 FROM rows LIMIT 1").fetchone() is not None,
                    lambda listed, unlisted: bool(listed or unlisted))
    except (OSError, ValueError):
        return False


def rows_of(index_path, ids):
    """{id: row} for each of `ids` the index at index_path has a row for; {} when there is no index to read."""
    ids = list(dict.fromkeys(ids))
    if not ids:
        return {}

    def read(conn):
        out = {}
        for i in range(0, len(ids), PART):
            part = ids[i:i + PART]
            out.update((k, json.loads(row)) for k, row in conn.execute(
                f"SELECT id, row FROM rows WHERE id IN ({','.join('?' * len(part))})", part))
        return out

    def whole(listed, unlisted):
        want = set(ids)
        return {r["id"]: r for r in (*listed, *unlisted) if r["id"] in want}
    try:
        return _ask(index_path, read, whole)
    except (OSError, ValueError):
        return {}
