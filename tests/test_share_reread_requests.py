#!/usr/bin/env python3
# The shared re-read list is updated in place, grows only, and is never created.
import _path  # puts tools/ on sys.path
import pathlib
import sys
import tempfile

from share_reread_requests import share

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else f"want {want!r}, got {got!r}")


with tempfile.TemporaryDirectory() as d:
    local, shared = pathlib.Path(d, "local"), pathlib.Path(d, "shared")
    local.write_text('{"a":1}\n{"b":2}\n{"c')
    shared.write_text('{"a":1}\n')
    ino = shared.stat().st_ino
    check("a new line is added", 8, share(local, shared))
    check("the half-written last line is left for next time", '{"a":1}\n{"b":2}\n', shared.read_text())
    check("the same file is written in place", ino, shared.stat().st_ino)
    check("a second run adds nothing", 0, share(local, shared))
    local.write_text('{"a":1}\n')
    try:
        share(local, shared)
        check("a shorter local list is refused", True, False)
    except ValueError:
        check("a shorter local list is refused", '{"a":1}\n{"b":2}\n', shared.read_text())
    missing = pathlib.Path(d, "missing")
    try:
        share(local, missing)
        check("a missing shared file is not created", True, False)
    except OSError:
        check("a missing shared file is not created", False, missing.exists())

sys.exit(1 if fails else 0)
