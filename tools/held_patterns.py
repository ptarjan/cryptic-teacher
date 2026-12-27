#!/usr/bin/env python3
"""The block patterns each series' filed puzzles print (HELD_GRID), kept in one small sqlite file so a unit reads them without
parsing a puzzle.

A read is one query (no file is opened or statted). The table is built, and later refreshed, by ONE background process
(`python3 tools/held_patterns.py refresh SERIES`, niced), started by the first unit that finds the table missing or a day old and
guarded by a lock file; every unit meanwhile goes on with the table it has, or none (a page then simply finds no held grid).
The refresh parses only the files whose (mtime_ns, size) moved since their stored row, and replaces the series' patterns in one
transaction. Light imports only (json, sqlite3, os): no letter_facts, blog_facts or indicator_keys.
"""
import json
import os
import sqlite3
import subprocess
import sys
import time

#: A table older than this (seconds) is refreshed in the background.
STALE = 24 * 3600
#: A lock file older than this is a dead refresh's.
LOCK_STALE = 3 * 3600


def _path():
    return os.path.join(os.path.expanduser("~/.cache"), "held_patterns.sqlite")


def _open(create=False):
    p = _path()
    if not create and not os.path.exists(p):
        return None
    os.makedirs(os.path.dirname(p), exist_ok=True)
    conn = sqlite3.connect(p, timeout=30)
    conn.execute("CREATE TABLE IF NOT EXISTS files(series TEXT, path TEXT, mtime_ns INTEGER, size INTEGER, pat TEXT, PRIMARY KEY(series, path))")
    conn.execute("CREATE TABLE IF NOT EXISTS held(series TEXT, pat TEXT, sig TEXT, PRIMARY KEY(series, pat))")
    conn.execute("CREATE TABLE IF NOT EXISTS meta(series TEXT PRIMARY KEY, at REAL)")
    return conn


def read(series):
    """([pattern (tuple of row strings)], {pattern: frozenset of (number, direction, length)}, age in seconds or None):
    what the table holds for `series`, ([], {}, None) when it has none."""
    try:
        conn = _open()
        if conn is None:
            return [], {}, None
        with conn:
            rows = conn.execute("SELECT pat, sig FROM held WHERE series=?", (series,)).fetchall()
            at = conn.execute("SELECT at FROM meta WHERE series=?", (series,)).fetchone()
        conn.close()
    except sqlite3.Error:
        return [], {}, None
    grids, sigs = [], {}
    for pat, sig in rows:
        g = tuple(pat.split("\n"))
        grids.append(g)
        sigs[g] = frozenset((n, d, k) for n, d, k in json.loads(sig))
    return grids, sigs, (time.time() - at[0]) if at else None


def wanted(series):
    """Start the one background refresh of `series` when its table is missing or stale and none runs. Never waits."""
    _, _, age = read(series)
    if age is not None and age < STALE:
        return
    lock = _path() + f".{series}.lock"
    try:
        if os.path.exists(lock) and time.time() - os.stat(lock).st_mtime < LOCK_STALE:
            return
        os.makedirs(os.path.dirname(lock), exist_ok=True)
        fd = os.open(lock, os.O_CREAT | os.O_WRONLY | os.O_TRUNC)
        os.close(fd)
        subprocess.Popen(["nice", "-n", "19", "ionice", "-c3", sys.executable, os.path.abspath(__file__), "refresh", series],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


def _pattern(puzzle):
    import reconstruct_grid as rg
    dims = puzzle.get("dimensions") or {}
    if puzzle.get("bars") or puzzle.get("unnumberedRuns") or not puzzle.get("entries") or dims.get("cols") != dims.get("rows"):
        return None
    try:
        grid = tuple(rg.grid_of(puzzle))
        sig = sorted((n, d, len(c)) for (n, d), c in rg.light_cells(grid).items())
    except Exception:
        return None
    return "\n".join(grid), json.dumps(sig)


def _partial(series):
    """Whether this checkout lacks a tracked puzzle file of the series (a sparse or slimmed worktree: git marks it
    skip-worktree, "S"). False where git cannot say."""
    import puzzle_paths
    root = os.path.dirname(os.fspath(puzzle_paths.PUZZLE_DIR))
    spec = f":(glob){os.path.basename(os.fspath(puzzle_paths.PUZZLE_DIR))}/*/*/{series}-[0-9]*.json"
    try:
        out = subprocess.run(["git", "-C", root, "ls-files", "-v", "-z", "--", spec], capture_output=True, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return any(e[:2] in (b"S ", b"s ") and not os.path.exists(os.path.join(root, os.fsdecode(e[2:])))
               for e in out.split(b"\0"))


def refresh(series):
    """Parse the series' puzzle files whose (mtime_ns, size) moved, then replace its patterns. A checkout with none, or
    only some, of the series' files (a sparse worktree) leaves the shared table as it is."""
    import puzzle_paths
    lock = _path() + f".{series}.lock"
    try:
        paths = list(puzzle_paths.puzzle_files(series))
        if not paths or _partial(series):
            return
        conn = _open(create=True)
        old = {p: (m, s, pat) for p, m, s, pat in conn.execute("SELECT path, mtime_ns, size, pat FROM files WHERE series=?", (series,))}
        pats = {}
        seen = []
        for path in paths:
            key = os.fspath(path)
            try:
                st = os.stat(path)
            except OSError:
                continue
            hit = old.get(key)
            if hit and hit[0] == st.st_mtime_ns and hit[1] == st.st_size:
                pat = hit[2]
                if pat:
                    pats.setdefault(pat, None)
                continue
            try:
                with open(path, "rb") as f:
                    got = _pattern(json.loads(f.read()))
            except (OSError, ValueError):
                continue
            pat = got[0] if got else ""
            if got:
                pats[pat] = got[1]
            seen.append((series, key, st.st_mtime_ns, st.st_size, pat))
        sigs = {p: s for p, s in pats.items() if s}
        with conn:
            conn.executemany("INSERT OR REPLACE INTO files VALUES(?,?,?,?,?)", seen)
            for pat, sig in conn.execute("SELECT pat, sig FROM held WHERE series=?", (series,)).fetchall():
                if pat in pats:   # a pattern no filed puzzle prints any more goes
                    sigs.setdefault(pat, sig)
            conn.execute("DELETE FROM held WHERE series=?", (series,))
            conn.executemany("INSERT INTO held VALUES(?,?,?)", [(series, p, s) for p, s in sigs.items() if s])
            conn.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (series, time.time()))
        conn.close()
    finally:
        try:
            os.remove(lock)
        except OSError:
            pass


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "refresh":
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        refresh(sys.argv[2])
