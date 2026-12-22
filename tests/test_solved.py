#!/usr/bin/env python3
"""tests/_solved.py: is a kept answer the solver's own, and is a grid solved again once the code or the question moves?"""
import os
import tempfile
import types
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

    # keeping(): any pure function of a module, asked again when an argument's bytes, shape or type, or its code, moves.
    import numpy as np
    asked = []
    fake = types.SimpleNamespace(__name__="trove_grid", otsu=lambda *a, **k: asked.append(1) or answer)
    _solved._reached = lambda module, name: "code"

    def asks(what, want, *args, **options):
        asked.clear()
        got = _solved.keeping(fake, "otsu")(*args, **options)
        assert repr(got) == repr(answer), f"{what}: {got}"
        assert len(asked) == want, f"{what}: {len(asked)} calls, not {want}"

    grey = np.arange(6, dtype=np.uint8)
    answer = (0.1 + 0.2, None, (1, 2.0), True)
    asks("nothing kept", 1, grey, ["#."])
    asks("kept, a tuple still", 0, grey.copy(), ["#."])
    asks("one pixel", 1, np.array([0, 1, 2, 3, 4, 6], dtype=np.uint8), ["#."])
    asks("another shape", 1, grey.reshape(2, 3), ["#."])
    asks("another type", 1, grey.astype(np.int8), ["#."])
    asks("another grid", 1, grey, [".#"])
    asks("an option", 1, grey, ["#."], keep=2)
    asks("an array in a list", 1, grey, [np.zeros(2000)])
    asks("... is asked for every time", 1, grey, [np.zeros(2000)])
    _solved._reached = lambda module, name: "code, edited"
    asks("its code moved", 1, grey, ["#."])
    answer = np.float64(0.5)
    asks("an answer that does not read back", 1, grey, "np")
    asks("... is asked for every time", 1, grey, "np")
print("ok")
