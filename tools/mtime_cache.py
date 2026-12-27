"""Per-file results that survive between runs, re-read only when a file changed.

`scan(name, paths, fn)` returns {path: fn(path)}. A result is reused while the
file is unchanged: a puzzle file by its git blob sha under its repo-relative
name (the same in every worktree of the checkout, so a run in another tree
than the last reads nothing again: the daily units run in several), any other
file by (mtime_ns, size) under its path. So a run over ~57k puzzle files reads
the few that moved since the last run instead of every one (the whole-corpus
scans of coverage.py and fetch_telegraph.py were 100-200 MB/min of disk reads
each). fn must return something JSON-serialisable and depend on that file only.
The cache lives in ~/.cache/ct-mtime (or $CT_MTIME_CACHE_DIR), best effort. Every tree shares it, so a tree that has
only part of the puzzles checked out leaves the other files' results in it, and a long first read saves as it goes.
"""

import json
import os
import time
from pathlib import Path


#: Seconds between saves while files are being read: a run killed for its time starts from the last one.
SAVE_EVERY = 30


def _dir():
    return Path(os.environ.get("CT_MTIME_CACHE_DIR") or Path.home() / ".cache" / "ct-mtime")


def _save(cache_file, rows):
    try:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache_file.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(rows), encoding="utf-8")
        tmp.replace(cache_file)
    except OSError:
        pass


def scan(name, paths, fn):
    import puzzle_integrity  # lazy: it imports modules that import this one's callers
    import puzzle_paths
    listed = puzzle_integrity.listing()
    root = puzzle_paths.PUZZLE_DIR.parent
    cache_file = _dir() / f"{name}.json"
    try:
        old = json.loads(cache_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = {}
    # A result of a file this tree does not have stays: 2026-12-26 a tree with no Times puzzles emptied the cache, and
    # the next tick in a whole tree read all 17k of them, past its time limit, twice.
    rows = {k: v for k, v in old.items() if not os.path.isabs(k) or os.path.exists(k)}
    out, changed, saved = {}, len(rows) != len(old), time.monotonic()
    for p in paths:
        rel = puzzle_paths.relative(p, root)
        blob = listed.get(rel) if rel else None
        if blob:
            key, stamp = rel, blob
        else:
            key, st = str(p), p.stat()
            stamp = [st.st_mtime_ns, st.st_size]
        hit = rows.get(key)
        if not hit or hit[0] != stamp:
            hit = rows[key] = [stamp, fn(p)]
            changed = True
            if time.monotonic() - saved > SAVE_EVERY:
                _save(cache_file, rows)
                saved = time.monotonic()
        out[p] = hit[1]
    if changed:
        _save(cache_file, rows)
    return out
