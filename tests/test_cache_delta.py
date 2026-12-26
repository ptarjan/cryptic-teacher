#!/usr/bin/env python3
# tools/cache_delta.py: what a fetch added to its cache folder or rewrote is what goes up,
# and with --names only what it added.
#
#     python3 tests/test_cache_delta.py
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import cache_delta
from _check import detailed_got as check, fails


def held(folder):
    return sorted(p.relative_to(folder).as_posix() for p in Path(folder).rglob("*") if p.is_file())


with tempfile.TemporaryDirectory() as tmp:
    at = Path(tmp)
    note = at / "note.json"
    for names, wanted in ((False, ["posts/changed.json", "posts/new.json"]), (True, ["posts/new.json"])):
        cache, out = at / f"cache-{names}", at / f"out-{names}"
        check(f"a folder not there yet holds nothing (names={names})", cache_delta.before(cache, names, note) == 0)
        (cache / "posts").mkdir()
        (cache / "posts" / "same.json").write_text("1")
        (cache / "posts" / "changed.json").write_text("1")
        check(f"before counts the files held (names={names})", cache_delta.before(cache, names, note) == 2)
        (cache / "posts" / "changed.json").write_text("2")
        (cache / "posts" / "new.json").write_text("3")
        (cache / "posts" / "same.json").write_text("1")
        got = cache_delta.new(cache, out, note)
        check(f"new says how many, and how it judged (names={names})", got == (len(wanted), names), got)
        check(f"and copies those, under the same paths (names={names})", held(out) == wanted, held(out))
    empty = at / "none"
    cache_delta.before(at / "idle", note=note)
    check("an idle fetch still leaves the folder to upload from", cache_delta.new(at / "idle", empty, note)[0] == 0 and empty.is_dir())

sys.exit(1 if fails else 0)
