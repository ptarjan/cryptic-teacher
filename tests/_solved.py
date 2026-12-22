"""reconstruct_grid.reconstruct() with its answers kept between CI runs, for the tests that solve the same grids every push.

    found, info = _solved.reconstruct(spec, cols=15, rows=15, limit=40, max_nodes=1000000)

The search is a function of its code and its arguments, and some of what the tests give it are searches that run to
their node cap: ~300 s of CPU a push, the same answers each time. With CT_SOLVED naming a folder (tests.yml; the
nightly sets none and solves them all), an answer is kept there under a key of
  - the code reconstruct() reaches (code_reach.key: any change to it, not to its comments, solves everything again),
  - the Python running it, and
  - every argument.
The tests judge the answer as they always did, kept or not.

    fa.partial_lattice = _solved.keeping(fa, "partial_lattice")

is the same for another pure function of a tools/ module, numpy arrays among its arguments: its key names every
definition it reaches (none left out), Python, numpy and the machine.
"""
import ast
import functools
import hashlib
import json
import os
import platform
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
        held = _held(at)
        kept += 1
        return [tuple(g) for g in held["found"]], held["info"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    found, info = reconstruct_grid.reconstruct(spec, **options)
    made += 1
    _keep(at, {"found": found, "info": info})
    return found, info


@functools.cache
def _reached(module, name):
    import numpy
    return code_reach.key(module, {name}, opaque=()), sys.version, numpy.__version__, platform.machine()


def _named(value):
    """What tells `value` from any other argument: an array's shape, type and bytes, else its repr. ValueError for a
    value whose repr may leave something out (a list holding an array)."""
    if hasattr(value, "tobytes"):
        return value.shape, str(value.dtype), hashlib.sha256(value.tobytes()).hexdigest()
    if not _whole(value):
        raise ValueError(value)
    return repr(value)


def _whole(value):
    """Whether `value` is what its repr reads back as."""
    try:
        return repr(ast.literal_eval(repr(value))) == repr(value)
    except (ValueError, SyntaxError):
        return False


def keeping(module, name):
    """`module`.`name`, its answers kept as reconstruct()'s are. An answer that does not read back equal to itself,
    types and all, is not kept, nor one to an argument that does not."""
    real = getattr(module, name)

    def call(*args, **options):
        global kept, made
        folder = os.environ.get("CT_SOLVED")
        if not folder:
            return real(*args, **options)
        try:
            asked = (name, _reached(module.__name__, name), [_named(a) for a in args],
                     sorted((k, _named(v)) for k, v in options.items()))
        except ValueError:
            return real(*args, **options)
        at = Path(folder) / f"{hashlib.sha256(repr(asked).encode()).hexdigest()}.json"
        try:
            answer = ast.literal_eval(_held(at)["answer"])
            kept += 1
            return answer
        except (OSError, ValueError, KeyError, TypeError, SyntaxError):
            pass
        answer = real(*args, **options)
        made += 1
        if _whole(answer):
            _keep(at, {"answer": repr(answer)})
        return answer
    return call


def _held(at):
    held = json.loads(at.read_text())
    if time.time() - at.stat().st_mtime > 86400:
        os.utime(at)
    return held


def _keep(at, answer):
    at.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=at.parent, suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        json.dump(answer, f)
    os.replace(tmp, at)
    for old in at.parent.iterdir():
        try:
            if time.time() - old.stat().st_mtime > KEEP_DAYS * 86400:
                old.unlink(missing_ok=True)
        except OSError:
            pass  # another process's, renamed or removed under this loop
