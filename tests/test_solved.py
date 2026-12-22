#!/usr/bin/env python3
"""tests/_solved.py: is a kept answer the solver's own, and is a grid solved again once the code or the question moves?"""
import os
import tempfile
from pathlib import Path

import _solved
import reconstruct_grid

SPEC = [(1, "across", 5), (4, "across", 5), (5, "across", 5), (1, "down", 5), (2, "down", 5), (3, "down", 5)]
OPTIONS = {"cols": 5, "rows": 5, "strict": False}
solver = reconstruct_grid.reconstruct
real = solver(SPEC, **OPTIONS)
assert len(real[0]) == 1, real
calls = []


def counted(spec, **options):
    calls.append(1)
    return solver(spec, **options)


reconstruct_grid.reconstruct = counted


def solves(what, want, spec=SPEC, **options):
    calls.clear()
    got = _solved.reconstruct(spec, **{**OPTIONS, **options})
    assert len(calls) == want, f"{what}: {len(calls)} searches, not {want}"
    return got


os.environ.pop("CT_SOLVED", None)
for _ in range(2):
    assert solves("no folder named", 1) == real
with tempfile.TemporaryDirectory() as tmp:
    os.environ["CT_SOLVED"] = tmp + "/solved"
    assert solves("nothing kept", 1) == real
    assert solves("kept", 0) == real
    solves("another cap", 1, max_nodes=3)
    solves("another grid", 1, spec=SPEC[:-1])
    for f in Path(tmp, "solved").glob("*.json"):
        f.write_bytes(f.read_bytes()[:-9])
    assert solves("a cut-off file", 1) == real
    _solved._code = lambda: "the solver, edited"
    assert solves("the solver's code moved", 1) == real
    assert not list(Path(tmp, "solved").glob("*.tmp"))
print("ok")
