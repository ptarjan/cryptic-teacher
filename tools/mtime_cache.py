"""Per-file results that survive between runs, re-read only when a file changed.

`scan(name, paths, fn)` returns {path: fn(path)}. A result is reused while the
file is unchanged: a puzzle file by its git blob sha under its repo-relative
name (the same in every worktree of the checkout, so a run in another tree
than the last reads nothing again: the daily units run in several), any other
file by (mtime_ns, size) under its path. So a run over ~57k puzzle files reads
the few that moved since the last run instead of every one (the whole-corpus
scans of coverage.py and fetch_telegraph.py were 100-200 MB/min of disk reads
each). fn must return something JSON-serialisable and depend on that file only.
The cache lives in ~/.cache/ct-mtime (or $CT_MTIME_CACHE_DIR), best effort.
"""

import json
import os
from pathlib import Path


def _dir():
    return Path(os.environ.get("CT_MTIME_CACHE_DIR") or Path.home() / ".cache" / "ct-mtime")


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
    new, out, changed = {}, {}, False
    for p in paths:
        rel = puzzle_paths.relative(p, root)
        blob = listed.get(rel) if rel else None
        if blob:
            key, stamp = rel, blob
        else:
            key, st = str(p), p.stat()
            stamp = [st.st_mtime_ns, st.st_size]
        hit = old.get(key)
        if hit and hit[0] == stamp:
            new[key] = hit
        else:
            new[key] = [stamp, fn(p)]
            changed = True
        out[p] = new[key][1]
    if changed or len(new) != len(old):
        try:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache_file.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps(new), encoding="utf-8")
            tmp.replace(cache_file)
        except OSError:
            pass
    return out
