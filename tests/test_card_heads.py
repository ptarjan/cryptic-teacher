#!/usr/bin/env python3
# Does tools/card_heads.py keep of each social card what CI's page checks read, and refuse a bad one?
#
#     python3 tests/test_card_heads.py
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import card_heads


def png(w, h):
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", w, h) + b"x" * 5000


with tempfile.TemporaryDirectory() as tmp:
    og = Path(tmp) / "og"
    (og / "page").mkdir(parents=True)
    good, deep, small, junk = og / "a-1.png", og / "page" / "learn.png", og / "a-2.png", og / "a-3.png"
    good.write_bytes(png(1200, 630))
    deep.write_bytes(png(1200, 630))
    (og / "page" / "cards.json").write_text('{"learn": 1}')
    assert card_heads.cut(og) == (2, [])
    for p in (good, deep):  # tests/test_og_tags.js pngSize() reads these eight bytes
        assert p.stat().st_size == 24 and struct.unpack(">II", p.read_bytes()[16:24]) == (1200, 630), p
    assert (og / "page" / "cards.json").read_text() == '{"learn": 1}'
    # --keep: the same heads in the tar, and the pictures left as they were (cache_tar.sh pack heads).
    good.write_bytes(png(1200, 630))
    tool = Path(card_heads.__file__).resolve()
    subprocess.run([sys.executable, tool, "--keep", "heads.tar"], cwd=tmp, check=True)
    assert good.stat().st_size > 5000, "--keep cut the card itself"
    (Path(tmp) / "x").mkdir()
    subprocess.run(["tar", "-xf", "heads.tar", "-C", "x"], cwd=tmp, check=True)
    kept = {str(p.relative_to(Path(tmp) / "x")): p.stat().st_size for p in (Path(tmp) / "x").rglob("*") if p.is_file()}
    assert kept == {"og/a-1.png": 24, "og/page/learn.png": 24, "og/page/cards.json": 12}, kept
    small.write_bytes(png(600, 315))
    bad = subprocess.run([sys.executable, tool, "--keep", "bad.tar"], cwd=tmp, capture_output=True, text=True)
    assert bad.returncode == 1 and "600x315" in bad.stdout and not os.path.exists(f"{tmp}/bad.tar"), bad
    junk.write_bytes(b"<html>")
    n, wrong = card_heads.cut(og)
    assert n == 4 and len(wrong) == 2, wrong
    assert any("a-2.png is 600x315" in w for w in wrong) and any("a-3.png is not a PNG" in w for w in wrong), wrong
print("ok")
