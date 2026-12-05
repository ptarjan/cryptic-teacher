#!/usr/bin/env python3
# Does tools/mem_frugal.py leave a read's words alone while it drops its cached pages, and start one trim
# thread only?
#     python3 tests/test_mem_frugal.py
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import mem_frugal as M

assert M.trim() in (True, False)

orig_text, orig_bytes = Path.read_text, Path.read_bytes
with tempfile.TemporaryDirectory() as tmp:
    f = Path(tmp) / "a.json"
    f.write_text('{"a": "é"}', encoding="utf-8")
    M.drop_read_cache()
    M.drop_read_cache()  # twice wraps once
    assert Path.read_text.__wrapped__ is orig_text
    assert f.read_text(encoding="utf-8") == '{"a": "é"}'
    assert f.read_bytes() == '{"a": "é"}'.encode()
    try:
        (Path(tmp) / "missing").read_text()
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("a missing file must still raise")
Path.read_text, Path.read_bytes = orig_text, orig_bytes

before = threading.active_count()
t = M.give_back_every(0.05)
assert t is not None and t.daemon
assert M.give_back_every(0.05) is None
assert threading.active_count() == before + 1
print("ok")
