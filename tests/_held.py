"""What each filed puzzle says of itself to the archive.org filer's listing (its date and page), kept between CI runs.

    import _held; _held.keep(f)     # f: file_archive_org_puzzles

The listing (file_archive_org_puzzles._held_list) parses every file of a series at a process's first question: ~14k Times
files, 10 s of CPU in each test that asks. Its own snapshot goes by a file's time and size, and a CI checkout's files are
new each run. With CT_SOLVED naming a folder (tests.yml), the parses are kept there by each file's git blob instead, under
the code the listing reaches: the listing itself runs as ever, over every file there is, and parses those whose bytes no run
has seen. Without it, or under another root or snapshot folder (the cases that set their own), nothing is changed.
"""
import functools
import os
import pickle
import subprocess
import sys
import tempfile
from pathlib import Path

import code_reach


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout.split("\0")


def keep(f):
    folder, root, snapshots = os.environ.get("CT_SOLVED"), f.ROOT, f.HELD_SERIES_CACHE
    if not folder:
        return
    load, save = f._load_series_snapshot, f._save_series_snapshot
    held = {}   # {series: {blob: entry}} as the store holds them

    @functools.cache
    def blobs(series):
        """{file: its blob}, less the files whose bytes are not the index's."""
        under = f"puzzles/{series}"
        edited = set(_git(root, "diff-files", "--name-only", "-z", "--", under))
        rows = (row.split("\t", 1) for row in _git(root, "ls-files", "-s", "-z", "--", under) if row)
        return {os.fspath(root / name): meta.split()[1] for meta, name in rows if name.endswith(".json") and name not in edited}

    @functools.cache
    def at(series):
        code = code_reach.key("file_archive_org_puzzles", {"_held_list"})
        return Path(folder) / f"held-{series}-{code}-{sys.version_info[0]}.{sys.version_info[1]}.pickle"

    def own():
        return f.ROOT == root and f.HELD_SERIES_CACHE == snapshots

    def load_kept(series):
        if not own():
            return load(series)
        try:
            held[series] = pickle.loads(at(series).read_bytes())
        except (OSError, EOFError, pickle.UnpicklingError, ValueError):
            held[series] = {}
        for path, blob in blobs(series).items():
            if blob in held[series] and path not in f._HELD:
                st = os.stat(path)
                f._HELD[path] = ((st.st_mtime_ns, st.st_size), held[series][blob])

    def save_kept(series, force=False):
        if not own():
            return save(series, force)
        now = {blob: f._HELD[path][1] for path, blob in blobs(series).items() if path in f._HELD}
        if now.items() <= held.get(series, {}).items():
            return
        held[series] = now
        at(series).parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=folder, suffix=".tmp")
        with os.fdopen(fd, "wb") as out:
            pickle.dump(now, out, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, at(series))

    f._load_series_snapshot, f._save_series_snapshot = load_kept, save_kept

    # The same of the question which filed puzzles lack answers, which parses every file of a series again: what
    # filed_state makes of each file's bytes, under the code it reaches. One it has not kept it parses, as ever.
    state, answerless, stated = f.filed_state, f.answerless_puzzles, {}

    @functools.cache
    def states_at(series):
        code = code_reach.key("file_archive_org_puzzles", {"filed_state"}, opaque=())
        return Path(folder) / f"states-{series}-{code}-{sys.version_info[0]}.{sys.version_info[1]}.pickle"

    def answerless_kept(series, held, solutions=()):
        if not own() or f.filed_state is not state:
            return answerless(series, held, solutions)
        if series not in stated:
            try:
                stated[series] = pickle.loads(states_at(series).read_bytes())
            except (OSError, EOFError, pickle.UnpicklingError, ValueError):
                stated[series] = {}
        mine = {p: blobs(series).get(os.fspath(p)) for (s, _), p in f._HELD_PATH.items() if s == series}
        for p, blob in mine.items():
            if blob in stated[series] and p not in f._WHOLE:
                st = os.stat(p)
                whole, f._MODEL_FILED[p] = stated[series][blob]
                f._WHOLE[p] = ((st.st_mtime_ns, st.st_size), whole)
                f._LIKELY_MOVED.append(True)   # as filed_state does when it reads one
        out = answerless(series, held, solutions)
        now = {blob: (f._WHOLE[p][1], f._MODEL_FILED[p]) for p, blob in mine.items()
               if blob and p in f._WHOLE and p in f._MODEL_FILED}
        if not now.items() <= stated[series].items():
            stated[series] = now
            Path(folder).mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=folder, suffix=".tmp")
            with os.fdopen(fd, "wb") as out_file:
                pickle.dump(now, out_file, protocol=pickle.HIGHEST_PROTOCOL)
            os.replace(tmp, states_at(series))
        return out

    f.answerless_puzzles = answerless_kept
