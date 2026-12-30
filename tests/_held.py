"""What each filed puzzle says of itself to the archive.org filer's listing (its date and page), kept between CI runs.

    import _held; _held.keep(f)     # f: file_archive_org_puzzles

The listing (file_archive_org_puzzles._held_list) parses every file of a series at a process's first question: ~14k Times
files, 10 s of CPU in each test that asks. It keeps each parse as a row_cache row by the file's git blob, in the store under
the git dir, which a CI checkout starts without. With CT_SOLVED naming a folder (tests.yml), those rows are kept there
instead, as are the answers to which filed puzzles lack theirs. Without it, or under another root or snapshot setting (the
cases that set their own), nothing is changed.
"""
import functools
import os
import pickle
import subprocess
import sys
import tempfile
from pathlib import Path

import code_reach
import row_cache


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout.split("\0")


def keep(f):
    folder, root, snapshots = os.environ.get("CT_SOLVED"), f.ROOT, f.HELD_SERIES_CACHE
    if not folder:
        return
    @functools.cache
    def blobs(series):
        """{file: its blob}, less the files whose bytes are not the index's."""
        under = f"puzzles/{series}"
        edited = set(_git(root, "diff-files", "--name-only", "-z", "--", under))
        rows = (row.split("\t", 1) for row in _git(root, "ls-files", "-s", "-z", "--", under) if row)
        return {os.fspath(root / name): meta.split()[1] for meta, name in rows if name.endswith(".json") and name not in edited}

    def own():
        return f.ROOT == root and f.HELD_SERIES_CACHE == snapshots

    # The listing's own rows (row_cache, by git blob) are kept in the folder the CI run saves.
    rows = f.held_rows

    def held_rows(paths):
        if not own() or len(paths) <= f.HELD_STORE_MIN:
            return rows(paths)
        was, row_cache.STORE = row_cache.STORE, Path(folder) / "held-rows.sqlite"
        try:
            Path(folder).mkdir(parents=True, exist_ok=True)
            return f.held_stored(paths)
        finally:
            row_cache.STORE = was

    f.held_rows = held_rows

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
