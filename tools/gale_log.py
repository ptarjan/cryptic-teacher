"""The rows of a Gale log (gale_docs.CACHE, gale_fetch.FETCHED) by key, without reading the whole log for a few of them.

    rows(path)                 # a read-only mapping {key: entry} of the log as it is now
    under(rows, "TTDA/")       # [(key, entry)] of the keys that start so
    briefs(path)               # {key: brief(entry)} of the entries with a document

A log is one JSON object (the snapshot) followed by a line a change ({"_key", "_val"}), and is the only record: its
format and its writers (gale_docs.keep, gale_docs.compact) are as they were. Each reader parsed it whole, 49 MB of
lookups and 10 MB of downloads: a sync tick the lookups twice, a start of the downloader both logs three times (2026-12-28).
Here a log over SMALL has a copy beside it, `<log>.sqlite`, with the entries by key, how far into the log it goes (`done`)
and the log's 64 bytes before that. A reader asks the copy for what it wants, and reads of the log only what was
added since. The copy is made of the whole log once, and again when those 64 bytes moved: the log was rewritten, by
a checkout that does not know of the copy too. gale_docs.compact, which rewrites it, says so itself (moved).

A copy that cannot be made or read costs the whole parse, never a wrong answer; nothing is ever written back from it.
"""
import collections.abc
import json
import os
import sqlite3
import sys
import weakref
from pathlib import Path

import json_merge

#: A log up to this many bytes is parsed whole: there is little to save.
SMALL = 1 << 20
#: Bytes added to the log that a reader holds beside the copy; past them it moves the copy on, so few readers write.
BEHIND = 1 << 20
#: Entries read from the copy at a time when all are asked for: no reader keeps a writer waiting.
PART = 2000
#: KiB of the copy a reader may keep in memory, so that a plan asking for most of the entries reads each page once.
CACHE_KIB = 65536
#: The copy's tables, by number: one laid out otherwise is made again.
#: What a lookup reads of other dates' entries (briefs): a quarter of their size, so the copy has them apart.
PLACED = ("doc", "page", "title", "how", "gridless", "alone", "others")
LAYOUT = f"1 {' '.join(PLACED)}"
#: Bytes of a page of the copy: a reader of most of it asks the disk a few thousand times, not a hundred thousand.
PAGE = 16384
RECORD = {"_key", "_val"}


def read_log(path):
    """({key: entry}, number of record lines) of a snapshot + record-lines file.
    A torn last line (a crash mid-append) is skipped."""
    try:
        text = Path(path).read_text()
    except OSError:
        return {}, 0
    return parse(text)


def parse(text):
    """read_log of the text of a log, or of the lines at its end."""
    dec, i, out, n = json.JSONDecoder(), 0, {}, 0
    while True:
        while i < len(text) and text[i].isspace():
            i += 1
        if i >= len(text):
            return out, n
        try:
            v, i = dec.raw_decode(text, i)
        except ValueError:
            j = text.find("\n", i)
            if j < 0:
                return out, n
            i = j
            continue
        if isinstance(v, dict) and set(v) == RECORD:
            out[v["_key"]] = v["_val"]
            n += 1
        elif isinstance(v, dict):
            out.update(v)


def brief(e):
    """The PLACED of the entry `e` that say anything."""
    return {sys.intern(k): [brief(o) for o in v] if k == "others" else v for k, v in e.items() if k in PLACED and v}


def copy_path(path):
    return Path(path).with_name(Path(path).name + ".sqlite")


def _dump(e):
    return json.dumps(e, separators=(",", ":"))


def _tail(f, done):
    return os.pread(f.fileno(), min(64, done), done - min(64, done))


def _connect(copy, mode):
    conn = sqlite3.connect(f"file:{copy}?mode={mode}", uri=True, timeout=5, check_same_thread=False)
    conn.execute(f"PRAGMA cache_size=-{CACHE_KIB}")
    return conn


def _mark(conn, f):
    """(bytes of the log `f` the copy holds, record lines among them), or None when it is a copy of another log."""
    layout, done, tail, lines = conn.execute("SELECT layout, done, tail, lines FROM made").fetchone()
    if layout != LAYOUT or done > os.fstat(f.fileno()).st_size or _tail(f, done) != tail:
        return None
    return done, lines


def _added(f, done):
    """({key: entry}, record lines, bytes) of the whole lines of `f` past `done`."""
    f.seek(done)
    data = f.read()
    data = data[:data.rfind(b"\n") + 1]
    return *parse(data.decode("utf-8", "replace")), len(data)


def _put(conn, entries, f, done, lines):
    conn.executemany("INSERT INTO rows(key, val) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET val=excluded.val",
                     ((k, _dump(e)) for k, e in entries.items()))
    conn.executemany("DELETE FROM briefs WHERE key=?", ((k,) for k, e in entries.items() if "doc" not in e))
    conn.executemany("INSERT INTO briefs VALUES(?,?) ON CONFLICT(key) DO UPDATE SET val=excluded.val",
                     ((k, _dump(brief(e))) for k, e in entries.items() if "doc" in e))
    conn.execute("DELETE FROM made")
    conn.execute("INSERT INTO made VALUES(?,?,?,?)", (LAYOUT, done, _tail(f, done), lines))


def _make(path):
    """Copy the log at `path` whole, written aside and moved into place, so no reader meets half of one."""
    with open(path, "rb") as f:
        data = f.read()
        done = len(data) if data.rstrip().endswith(b"}") else data.rfind(b"\n") + 1
        entries, lines = parse(data[:done].decode("utf-8", "replace"))
        del data
        with json_merge.atomic(copy_path(path), "wb") as out:
            conn = sqlite3.connect(out.name)
            try:
                conn.execute(f"PRAGMA page_size={PAGE}")
                conn.execute("PRAGMA journal_mode=OFF")
                conn.execute("PRAGMA synchronous=OFF")   # json_merge.atomic flushes the file whole
                conn.execute("CREATE TABLE rows(id INTEGER PRIMARY KEY, key TEXT UNIQUE, val TEXT)")
                conn.execute("CREATE TABLE briefs(key TEXT PRIMARY KEY, val TEXT) WITHOUT ROWID")
                conn.execute("CREATE TABLE made(layout TEXT, done INTEGER, tail BLOB, lines INTEGER)")
                with conn:
                    # In key order, so that the entries of one paper lie together.
                    _put(conn, dict(sorted(entries.items())), f, done, lines)
            finally:
                conn.close()


def _opened(path):
    """(a connection to the copy of the log at `path`, {key: entry} added to the log since, all record lines), the copy made or
    moved on first where it must be."""
    copy = copy_path(path)
    for made in (False, True):
        conn = None
        with open(path, "rb") as f:
            try:
                conn = _connect(copy, "ro")
                at = _mark(conn, f)
                if at and (made or os.fstat(f.fileno()).st_size - at[0] <= BEHIND):
                    new, more, _ = _added(f, at[0])
                    return conn, new, at[1] + more
            except (sqlite3.Error, TypeError):   # none there, or none to read
                pass
        if conn is not None:
            conn.close()
        if not made:
            with json_merge.locked(copy):
                _move_on(path, copy)
    raise sqlite3.OperationalError("the copy does not follow its log")


def _move_on(path, copy):
    """Bring the copy up to the log's end, made anew where it is of another log. The caller holds its lock."""
    with open(path, "rb") as f:
        try:
            conn = _connect(copy, "rw")
        except sqlite3.Error:
            return _make(path)
        at = None
        try:
            at = _mark(conn, f)
            if at:
                new, lines, size = _added(f, at[0])
                if size:
                    with conn:
                        _put(conn, new, f, at[0] + size, at[1] + lines)
                return None
        except (sqlite3.DatabaseError, TypeError) as err:
            if at:   # a reader holds it up: it stands as it is, and the lines added are read beside it
                print(f"gale_log: {copy} not moved on yet ({err!r})", file=sys.stderr)
                return None
        finally:
            conn.close()
    return _make(path)


class Rows(collections.abc.Mapping):
    """{key: entry} of a log, off its copy and what was added since: a snapshot, as a parse of the log was."""

    def __init__(self, conn, new, lines):
        self.conn, self.new, self.lines = conn, new, lines
        weakref.finalize(self, conn.close)

    def __getitem__(self, key):
        if key in self.new:
            return self.new[key]
        row = self.conn.execute("SELECT val FROM rows WHERE key=?", (key,)).fetchone()
        if row is None:
            raise KeyError(key)
        return json.loads(row[0])

    def __contains__(self, key):
        return key in self.new or self.conn.execute("SELECT 1 FROM rows WHERE key=?", (key,)).fetchone() is not None

    def __iter__(self):
        """Every key, off the copy's index of them alone."""
        old = [k for (k,) in self.conn.execute("SELECT key FROM rows ORDER BY key")]
        yield from old
        yield from self.new.keys() - set(old)

    def __len__(self):
        return sum(1 for _ in self)

    def __bool__(self):
        return bool(self.new) or self.conn.execute("SELECT 1 FROM rows LIMIT 1").fetchone() is not None

    def items(self):
        at, seen = 0, set()
        while part := self.conn.execute("SELECT id, key, val FROM rows WHERE id>? ORDER BY id LIMIT ?", (at, PART)).fetchall():
            at = part[-1][0]
            for _, k, val in part:
                if k in self.new:
                    seen.add(k)
                    yield k, self.new[k]
                else:
                    yield k, json.loads(val)
        yield from ((k, e) for k, e in self.new.items() if k not in seen)

    def values(self):
        return (e for _, e in self.items())

    def under(self, prefix):
        found = {k: json.loads(v) for k, v in self.conn.execute("SELECT key, val FROM rows WHERE key>=? AND key<?",
                                                               (prefix, prefix + "\U0010ffff"))}
        return list((found | {k: e for k, e in self.new.items() if k.startswith(prefix)}).items())


def rows(path):
    """{key: entry} of the log at `path` as it is now, read-only; {} when there is none."""
    try:
        if os.stat(path).st_size > SMALL:
            return Rows(*_opened(path))
    except FileNotFoundError:
        return {}
    except (OSError, sqlite3.Error) as err:
        print(f"gale_log: no copy of {path} to ask ({err!r}); reading it whole", file=sys.stderr)
    return read_log(path)[0]


def under(held, prefix):
    """[(key, entry)] of the mapping `held` whose key starts with `prefix`: only they are read of a Rows."""
    return held.under(prefix) if isinstance(held, Rows) else [(k, e) for k, e in held.items() if k.startswith(prefix)]


def briefs(path):
    """{key: brief(entry)} of the entries of the log at `path` with a document: a dict of the caller's own."""
    held = rows(path)
    if not isinstance(held, Rows):
        return {k: brief(e) for k, e in held.items() if "doc" in e}
    old = {k: brief(json.loads(v)) for k, v in held.conn.execute("SELECT key, val FROM briefs")}
    for k, e in held.new.items():
        old.pop(k, None)
        if "doc" in e:
            old[k] = brief(e)
    return old


def lines(path):
    """The record lines of the log at `path`, off its copy where it has one."""
    held = rows(path)
    if isinstance(held, Rows):
        return held.lines
    try:
        return Path(path).read_bytes().count(b'\n{"_key": ')
    except OSError:
        return 0


def moved(path, old):
    """gale_docs.compact, holding the log's lock, folded `old` (the log as it was, open) into the snapshot now at `path`: a
    copy that follows `old` takes the lines it lacks from there and is marked as one of the new file, which says the same.
    Any other is made again by its next reader."""
    copy = copy_path(path)
    if not copy.exists():
        return
    try:
        with json_merge.locked(copy), open(path, "rb") as f:
            conn = _connect(copy, "rw")
            try:
                at = _mark(conn, old)
                if at:
                    new, _, size = _added(old, at[0])
                    if at[0] + size == os.fstat(old.fileno()).st_size:
                        with conn:
                            _put(conn, new, f, os.fstat(f.fileno()).st_size, 0)
            finally:
                conn.close()
    except (OSError, sqlite3.Error, TypeError) as err:
        print(f"gale_log: {copy} not moved on ({err!r}); its next reader makes it again", file=sys.stderr)
