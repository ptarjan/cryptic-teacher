"""reconstruct_grid.reconstruct() with its answers kept between CI runs, for the tests that solve the same grids every push.

    found, info = _solved.reconstruct(spec, cols=15, rows=15, limit=40, max_nodes=1000000)

The search is a function of its code and its arguments, and some of what the tests give it are searches that run to
their node cap: ~300 s of CPU a push, the same answers each time. With CT_SOLVED naming a folder (tests.yml; the
nightly sets none and solves them all), an answer is kept there under a key of
  - the code reconstruct() reaches (code_reach.key: any change to it, not to its comments, solves everything again),
  - the Python running it, and
  - every argument.
The tests judge the answer as they always did, kept or not.
"""
import functools
import hashlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path

import _path  # puts tools/ on sys.path
import code_reach
import reconstruct_grid

KEEP_DAYS = 14
kept = made = 0


@functools.cache
def _code():
    return code_reach.key("reconstruct_grid", {"reconstruct"})


def _key(spec, options):
    return hashlib.sha256(repr((_code(), sys.version, spec, sorted(options.items()))).encode()).hexdigest()


def reconstruct(spec, **options):
    global kept, made
    folder = os.environ.get("CT_SOLVED")
    if not folder:
        return reconstruct_grid.reconstruct(spec, **options)
    at = Path(folder) / f"{_key(spec, options)}.json"
    try:
        held = json.loads(at.read_text())
        if time.time() - at.stat().st_mtime > 86400:
            os.utime(at)
        kept += 1
        return [tuple(g) for g in held["found"]], held["info"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    found, info = reconstruct_grid.reconstruct(spec, **options)
    made += 1
    at.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=at.parent, suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        json.dump({"found": found, "info": info}, f)
    os.replace(tmp, at)
    for old in at.parent.iterdir():
        try:
            if time.time() - old.stat().st_mtime > KEEP_DAYS * 86400:
                old.unlink(missing_ok=True)
        except OSError:
            pass  # another process's, renamed or removed under this loop
    return found, info
