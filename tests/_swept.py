"""What a sweep over many puzzles found right, kept between CI runs, so that a push judges what it could have changed.

    kept = _swept.Kept("shim_format", {"fetch_puzzle": {"shim_text", "browser_puzzle"}}, __file__)
    for path in files:
        key = kept.key(path, *fetch_puzzle.index_row_deps(path, {"id": path.stem}))
        if key not in kept:
            ...judge it...; kept.put(key, answer)
    kept.save()          # only when nothing was wrong

A verdict is kept under a key of everything that can move it:
  - the code the named definitions reach, with the data files they read (row_cache.code_for, which keys the index's rows),
  - the bytes of the test file and of this one, and the Python (and what else `more` names) that ran them,
  - the puzzle file's bytes, and what the caller says the puzzle draws on besides (its sidecar, its rows of a table).
So a puzzle is judged again exactly when one of them moved; only a right one is kept. With no CT_SOLVED (the nightly, a
run by hand) nothing is kept and every puzzle is judged. The files lie beside _solved's answers and go as they do.
"""
import hashlib
import json
import os
import sys
from pathlib import Path

import _path  # puts tools/ on sys.path
import _solved
import row_cache

#: Verdicts of puzzles this run did not ask of are kept too (another puzzle filed shifts which ones a sample takes), up to this many.
MOST = 150_000


class Kept:
    def __init__(self, name, code, *files, more=()):
        folder = os.environ.get("CT_SOLVED")
        self.at = Path(folder) / f"swept-{name}.json" if folder else None
        self.rows, self.asked, self.new = {}, {}, 0
        if not self.at:
            return
        h = hashlib.sha256(repr((sys.version, more)).encode())
        for module, names in sorted(code.items()):
            for one in sorted(names):
                h.update(row_cache.code_for(module, one).encode() + b"\n")
        for file in (__file__, *files):
            h.update(hashlib.sha256(Path(file).read_bytes()).digest())
        self.code = h.hexdigest()
        try:
            held = _solved._held(self.at)
            if held["code"] == self.code:
                self.rows = held["rows"]
        except (OSError, ValueError, KeyError, TypeError):
            pass  # none kept yet, or by other code

    def key(self, path, *besides):
        """The key of the puzzle file `path`; None where nothing is kept."""
        if not self.at:
            return None
        return hashlib.sha256(Path(path).read_bytes() + repr((Path(path).name, besides)).encode()).hexdigest()[:20]

    def __contains__(self, key):
        return key in self.rows

    def get(self, key):
        self.asked[key] = self.rows[key]
        return self.rows[key]

    def put(self, key, answer=1):
        if key is not None:
            self.asked[key] = answer
            self.new += 1

    def save(self):
        if self.new:
            others = [kv for kv in self.rows.items() if kv[0] not in self.asked]
            _solved._keep(self.at, {"code": self.code, "rows": dict([*others, *self.asked.items()][-MOST:])})
