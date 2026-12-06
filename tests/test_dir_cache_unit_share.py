"""dir_cache's retry of transient errors and the planner's shared listings (save's sqlite, seen's use of it).
A plain script, run by CI: python3 tests/test_dir_cache_unit_share.py"""
import errno
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import dir_cache  # noqa: E402

dir_cache.BACKOFF = (0.0, 0.0, 0.0)

# 1. a transient error is retried, a bounded number of times; another error is not retried.
calls = []


def flaky(n):
    def fn():
        calls.append(1)
        if len(calls) <= n:
            raise BlockingIOError(errno.EAGAIN, "Resource temporarily unavailable")
        return "ok"
    return fn


assert dir_cache.retried(flaky(2)) == "ok" and len(calls) == 3
calls.clear()
try:
    dir_cache.retried(flaky(10))
    raise AssertionError("a persistent EAGAIN must raise")
except BlockingIOError:
    assert len(calls) == len(dir_cache.BACKOFF) + 1
calls.clear()


def missing():
    calls.append(1)
    raise FileNotFoundError(errno.ENOENT, "gone")


try:
    dir_cache.retried(missing)
    raise AssertionError
except FileNotFoundError:
    assert len(calls) == 1

# 2. seen() survives one EAGAIN from os.listdir.
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    item = root / "item"
    item.mkdir()
    for n in ("2000-01-01", "2000-01-02"):
        (item / n).mkdir()
    old = time.time() - 3600
    os.utime(item, (old, old))
    real = os.listdir
    left = [1]

    def listdir(p):
        if left:
            left.pop()
            raise BlockingIOError(errno.EAGAIN, "Resource temporarily unavailable")
        return real(p)
    dir_cache._SEEN.clear()
    os.listdir = listdir
    try:
        assert dir_cache.listed(item) == ["2000-01-01", "2000-01-02"]
    finally:
        os.listdir = real

    # 3. save() writes the sqlite; a fresh process state takes the listing and facts from it with no listdir, only
    # while the dir_key is unmoved.
    dir_cache._SEEN[item][2]["cited"] = (7, True)
    path = root / "dc.pickle"
    dir_cache.save(path)
    assert os.path.exists(f"{path}.sqlite")
    dir_cache.SHARED = f"{path}.sqlite"
    dir_cache._SHARED_CONN.clear()
    dir_cache._SEEN.clear()

    def no_listing(p):
        raise AssertionError("listed a dir the shared file holds")
    os.listdir = no_listing
    try:
        key, names, memo = dir_cache.seen(item)
        assert names == ["2000-01-01", "2000-01-02"] and memo == {"cited": (7, True)}, (names, memo)
    finally:
        os.listdir = real
    # a dir that moved since is listed afresh (a new edition is seen)
    (item / "2000-01-03").mkdir()
    os.utime(item, (old, old))
    dir_cache._SEEN.clear()
    assert dir_cache.listed(item) == ["2000-01-01", "2000-01-02", "2000-01-03"]
    # off with CT_DIR_SHARED=0
    os.environ["CT_DIR_SHARED"] = "0"
    dir_cache._SHARED_CONN.clear()
    assert dir_cache.shared(item, dir_cache.dir_key(item)[0]) is None
    del os.environ["CT_DIR_SHARED"]
    dir_cache._SHARED_CONN.clear()
    dir_cache._SEEN.clear()
print("ok")
