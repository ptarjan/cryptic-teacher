"""One view per puzzle for a whole cold build: the first map to view a puzzle keeps the view on disk, the others read it.

    view(path, make)   # make(path) the first time, a copy of its answer afterwards

A cold deploy remakes four maps over every puzzle (row_cache.VIEWED and the view digests), and
each one used to run annotation.view_puzzle on every file again: ~170 s of the ~900 s. With
CT_VIEW_SPOOL set (pages.yml and the corpus-index action set it) read_puzzle_view keeps each
view as a zlib-packed pickle under $RUNNER_TEMP/view-spool, named by the file's path, size and
mtime. Reading one back is a fraction of making it.

Only for ONE run on a runner whose files and code stand still: the name does not say which code
made the view, so the folder is never carried between runs (it is not a cache of the deploy's,
and nothing saves it). Unset, the answer is make(path) each time and nothing is written. The
answer is a fresh object each call, so a caller that edits it hurts no other.

It is in code_reach.TRANSPORT: where a view is kept changes how it travels, never what it is,
so an edit here moves no row key.
"""
import hashlib
import os
import pickle
import tempfile
import zlib
from pathlib import Path

ENV = "CT_VIEW_SPOOL"


def folder():
    """The spool's folder, or None when the spool is off."""
    v = os.environ.get(ENV, "")
    if not v:
        return None
    if v != "1":
        return Path(v)
    return Path(os.environ.get("RUNNER_TEMP") or tempfile.gettempdir()) / "view-spool"


def view(path, make):
    root = folder()
    if root is None:
        return make(path)
    try:
        st = os.stat(path)
    except OSError:
        return make(path)
    name = hashlib.sha1(f"{os.fspath(path)}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()
    where = root / name[:2] / name
    try:
        return pickle.loads(zlib.decompress(where.read_bytes()))
    except (OSError, zlib.error, pickle.UnpicklingError, EOFError, ValueError):
        pass
    made = make(path)
    try:
        where.parent.mkdir(parents=True, exist_ok=True)
        tmp = where.with_name(f"{name}.{os.getpid()}.tmp")
        tmp.write_bytes(zlib.compress(pickle.dumps(made, pickle.HIGHEST_PROTOCOL), 1))
        os.replace(tmp, where)
    except OSError:
        pass
    return made
