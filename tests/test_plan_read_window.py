#!/usr/bin/env python3
# Does the plan child leave a file it reads again and again (a reason's data file parsed in due() for each verdict of
# each row) in the page cache while it is among the files read last, and drop the cache of the rest as they fall out of
# that window? 12-16: every read dropped its file's pages at once, so 161 reads of a 75 KB file in 200 rows were 161
# reads from the disk, and a plan after a code landing read 11 GB (8 of it the same few small files).
#     python3 tests/test_plan_read_window.py
import os
import sys
import tempfile
import threading
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))
import mem_frugal as M

dropped = []
M.drop_path = lambda path: dropped.append(path) or True  # what the window asks the kernel to drop

orig_text, orig_bytes = Path.read_text, Path.read_bytes
with tempfile.TemporaryDirectory() as tmp:
    tmp = os.path.realpath(tmp)
    hot = Path(tmp) / "hot.json"
    hot.write_text("x" * 10_000)
    others = []
    for i in range(40):
        f = Path(tmp) / f"once{i}.json"
        f.write_text("y" * 10_000)
        others.append(f)
    M.drop_read_cache()

    # A file read 200 times is dropped no time while it stays in the window (before: 200 drops, each a disk read after).
    os.environ["CT_KEEP_READ_MB"] = "1"  # 1 MB window: room for 100 of these files
    assert M.keep_bytes() == 1 << 20
    for _ in range(200):
        assert hot.read_text() == "x" * 10_000
    assert dropped == [], dropped
    assert hot.read_bytes() == b"x" * 10_000 and dropped == []

    # Files read once pass through the window and are dropped (oldest first) when it is over its size; the hot file, read
    # again as they go by, is never the oldest and keeps its pages.
    os.environ["CT_KEEP_READ_MB"] = "0.05"  # 50 KB: five files
    for f in others[:20]:
        f.read_text()
        hot.read_text()
    assert str(hot) not in dropped, "a file read again within the window must stay cached"
    assert dropped, "files that left the window must be dropped"
    assert dropped == [str(f) for f in others[:len(dropped)]], "dropped oldest first"
    assert len(dropped) == 20 - 4, (len(dropped), "five slots: the hot file's and four of the others'")
    assert M._RECENT_BYTES[0] == sum(M._RECENT.values()) <= 50_000 + 1

    # What is left in the window goes when the plan child ends.
    before = len(dropped)
    n = M.drop_recent()
    assert n == len(dropped) - before == 5 and not M._RECENT and M._RECENT_BYTES[0] == 0
    assert str(hot) in dropped

    # A file larger than the whole window is dropped at once; a window of 0 is the old drop-at-once.
    big = Path(tmp) / "big.json"
    big.write_text("z" * 100_000)
    del dropped[:]
    big.read_text()
    assert dropped == [str(big)] and not M._RECENT
    os.environ["CT_KEEP_READ_MB"] = "0"
    del dropped[:]
    hot.read_text()
    hot.read_text()
    assert dropped == [str(hot)] * 2

    # The count of files in the window is bounded too.
    os.environ["CT_KEEP_READ_MB"] = "64"
    del dropped[:]
    M.KEEP_READ_FILES = 3
    for f in others[:10]:
        f.read_text()
    assert len(M._RECENT) == 3 and len(dropped) == 7
    M.KEEP_READ_FILES = 4096
    M.drop_recent()

    # A missing file still raises, and a read's words are what the file holds.
    try:
        (Path(tmp) / "missing").read_text()
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("a missing file must still raise")
    u = Path(tmp) / "u.txt"
    u.write_text("é", encoding="utf-8")
    assert u.read_text(encoding="utf-8") == "é" and u.read_bytes() == "é".encode()

    # A child forked while another thread holds the window's lock starts with an empty, free window (a plan child forks a
    # child for each paper while its other threads read).
    os.environ["CT_KEEP_READ_MB"] = "1"
    hot.read_text()
    assert M._RECENT
    held, release = threading.Event(), threading.Event()

    def hold():
        with M._RECENT_LOCK[0]:
            held.set()
            release.wait(20)
    t = threading.Thread(target=hold)
    t.start()
    held.wait(5)
    pid = os.fork()
    if pid == 0:
        code = 1
        try:
            assert not M._RECENT and M._RECENT_BYTES[0] == 0
            hot.read_text()  # would hang on the parent's held lock
            code = 0 if len(M._RECENT) == 1 else 2
        finally:
            os._exit(code)
    release.set()
    t.join()
    _, status = os.waitpid(pid, 0)
    assert os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, status
    M.drop_recent()

    # The plan's code identity (what a saved plan stands on) must not reach this module: a change here replans nothing.
    import plan_saved
    reach = {f.stem for f in plan_saved.code_files(TOOLS)}
    assert "mem_frugal" not in reach and "plan_fork" not in reach, reach & {"mem_frugal", "plan_fork"}

Path.read_text, Path.read_bytes = orig_text, orig_bytes
print("ok")
