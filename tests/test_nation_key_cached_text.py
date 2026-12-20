#!/usr/bin/env python3
# nation_key.bounded_text returns a volume text already on the disk without making the cache directory (a refused mkdir ended the check).
#
#     python3 tests/test_nation_key_cached_text.py
import os
import pathlib
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import nation_key

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("  ok: " + name) if ok else f"  FAIL: {name} (want {want!r:.200}, got {got!r:.200})")
    fails += not ok


with tempfile.TemporaryDirectory() as tmp:
    cache = pathlib.Path(tmp) / "key-text"
    cache.mkdir()
    (cache / "nation999jannewy.txt").write_text("Puzzle No. 5")
    saved, mkdir = nation_key.CACHE, pathlib.Path.mkdir

    def refused(self, *a, **k):
        raise PermissionError("mkdir refused")
    nation_key.CACHE = cache
    pathlib.Path.mkdir = refused
    try:
        check("a text on the disk is read though mkdir is refused", "Puzzle No. 5", nation_key.bounded_text("nation999jannewy"))
    finally:
        pathlib.Path.mkdir, nation_key.CACHE = mkdir, saved
sys.exit(1 if fails else 0)
