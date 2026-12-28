#!/usr/bin/env python3
"""The other puzzles of a series, as the write gate weighs a puzzle against them: from a store, not from their files.

A write that changes an answer or a clue's words is judged against the puzzles numbered around it and those a digit away
(puzzle_integrity.check_new_foreign_answers: about 60 files; check_new_misfit). The hint burn's bags are of neighbouring
puzzles, so on the home server each corrected clue read much the same 60 files again.

`get(pid)` is the puzzle without its annotations, which no such check reads, None where none is held or it does not
parse. One row a file, by its path, good while the file's stat is the one it was read under: a file written since is
read again, so what is judged is what the disk holds. A store that cannot be used is passed over and the file read."""
import contextlib
import json
import os
import sqlite3
import sys
from pathlib import Path

import puzzle_paths

STORE = Path.home() / ".cache" / "cryptic-teacher" / "peer-puzzles-1.sqlite"
#: A store grown past this is begun anew: rows of trees that are gone stay in it. (~7 kB a puzzle.)
MOST_BYTES = 300_000_000
WAIT_S = 2


def _sig(path):
    st = os.stat(path)
    return f"{st.st_mtime_ns}-{st.st_size}-{st.st_ino}"


def slim(puzzle):
    """`puzzle` without its annotations."""
    return {**puzzle, "entries": [{k: v for k, v in e.items() if k != "annotation"} for e in puzzle.get("entries") or []]}


class Peers:
    """get(), over one connection to the store."""

    def __init__(self, store=None):
        self.conn = None
        self.path = path = Path(store or STORE)
        with self._passing():
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists() and path.stat().st_size > MOST_BYTES:
                self._drop(path)
            self.conn = sqlite3.connect(path, timeout=WAIT_S, isolation_level=None)
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("PRAGMA synchronous=OFF")   # all of it can be read off the puzzle files again
            self.conn.execute("CREATE TABLE IF NOT EXISTS peers(root TEXT, pid TEXT, path TEXT, sig TEXT,"
                              " puzzle TEXT, PRIMARY KEY(root, pid)) WITHOUT ROWID")

    @contextlib.contextmanager
    def _passing(self):
        """The store is a help and no more: what goes wrong in it is said, and the files are read."""
        try:
            yield
        except (sqlite3.Error, OSError) as err:
            print(f"peer puzzles {self.path}: {err!r}; reading the puzzle files", file=sys.stderr)
            self.conn = None
            if isinstance(err, sqlite3.DatabaseError) and not isinstance(err, sqlite3.OperationalError):
                self._drop(self.path)   # broken, not busy

    @staticmethod
    def _drop(path):
        for end in ("", "-wal", "-shm"):
            Path(f"{path}{end}").unlink(missing_ok=True)

    def _held(self, root, pid):
        """(path, puzzle) of a row whose file is as it was read, else None."""
        row = None
        if self.conn:
            with self._passing():
                row = self.conn.execute("SELECT path, sig, puzzle FROM peers WHERE root=? AND pid=?", (root, pid)).fetchone()
        if row:
            with contextlib.suppress(OSError, ValueError):   # moved, or gone: looked for below
                if _sig(row[0]) == row[1]:
                    return json.loads(row[2])
        return None

    def get(self, pid):
        root = str(puzzle_paths.PUZZLE_DIR)
        if (held := self._held(root, pid)) is not None:
            return held
        path = puzzle_paths.find_listed(pid) or puzzle_paths.find(pid)
        try:
            if not path:
                return None
            sig = _sig(path)   # before the read: one written in between is read again next time
            puzzle = slim(json.loads(Path(path).read_text(encoding="utf-8")))
        except (OSError, ValueError, AttributeError):
            return None
        if self.conn:
            with self._passing():
                self.conn.execute("INSERT OR REPLACE INTO peers VALUES(?,?,?,?,?)",
                                  (root, pid, str(path), sig, json.dumps(puzzle)))
        return puzzle

    def close(self):
        if self.conn:
            self.conn.close()


@contextlib.contextmanager
def peers(store=None):
    held = Peers(store)
    try:
        with puzzle_paths.listed_once():
            yield held.get
    finally:
        held.close()
