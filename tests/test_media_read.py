#!/usr/bin/env python3
# Does a bulk read of the media disk go one reader at a time, paced, once, off a capped local copy?
#
#     python3 tests/test_media_read.py
#
# tools/downloads.py's read_bytes, read_text and local_copy. The media disk here is a temp folder
# (CT_DOWNLOADS), the copies another (CT_MEDIA_COPIES). Nothing waits on a timer: the pacing
# sleeps are counted, and the lock's waiters are watched by the locks they hold.
import fcntl
import os
import subprocess
import sys
import tempfile
import time
import types
from pathlib import Path

import _path  # puts tools/ on sys.path
from _check import indented as check, fails
import downloads

REPO = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp())
# This process by its names, the ones it starts by the environment.
os.environ["CT_DOWNLOADS"] = str(TMP / "media")
os.environ["CT_MEDIA_COPIES"] = str(TMP / "local" / "copies")
downloads.ROOT = downloads.MEDIA_ROOT = TMP / "media"
downloads.GALE_CROSSWORDS = TMP / "Gale crosswords"
downloads.COPIES = TMP / "local" / "copies"

slept = []
downloads.time = types.SimpleNamespace(monotonic=lambda: 0.0, sleep=slept.append,
                                       time=time.time, time_ns=time.time_ns)
downloads.COPY_FLOOR = 0
LOCK = downloads.COPIES.with_name("media-read.lock")
TURN = downloads.COPIES.with_name("media-read.turn")


def free(path):
    """Whether nobody holds the flock on `path`."""
    with open(path, "a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        return True


def put(name, data):
    path = downloads.ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def copy_of(path):
    return downloads.COPIES / str(path).lstrip("/")


# ---- copied once, and again when the source changes
src = put("a/one.txt", b"first\r\nline\n")
check("read_bytes gives the source's bytes", downloads.read_bytes(src) == b"first\r\nline\n")
check("read_text reads as Path.read_text does", downloads.read_text(src) == src.read_text())
was = src.stat()
src.write_bytes(b"FIRST\r\nLINE\n")
os.utime(src, ns=(was.st_atime_ns, was.st_mtime_ns))
check("same size and mtime: the copy is read, not the disk", downloads.read_bytes(src) == b"first\r\nline\n")
os.utime(src, ns=(was.st_atime_ns, was.st_mtime_ns + 10 ** 9))
check("a moved mtime is read again", downloads.read_bytes(src) == b"FIRST\r\nLINE\n")
src.write_bytes(b"longer than before\n")
os.utime(src, ns=(was.st_atime_ns, was.st_mtime_ns + 10 ** 9))
check("a changed size is read again", downloads.read_bytes(src) == b"longer than before\n")
check("local_copy is a path under the copies with the source's name",
      downloads.local_copy(src) == copy_of(src) and copy_of(src).name == "one.txt")
outside = TMP / "elsewhere.txt"
outside.write_bytes(b"x")
check("a file off the media disk is read where it is", downloads.local_copy(outside) == outside)
try:
    downloads.read_bytes(downloads.ROOT / "a" / "absent")
    check("a missing source raises as a direct read does", False)
except FileNotFoundError:
    check("a missing source raises as a direct read does", True)

# ---- paced
del slept[:]
big = put("big.bin", os.urandom(3 * downloads.TURN_BYTES + 5))
check("a long file is copied whole", downloads.read_bytes(big) == big.read_bytes())
check("it is paced at READ_RATE", abs(sum(slept) - big.stat().st_size / downloads.READ_RATE) < 0.01)
del slept[:]
downloads.read_bytes(put("tiny", b"t"))
check("a small file costs FILE_BYTES", slept == [downloads.FILE_BYTES / downloads.READ_RATE])
del slept[:]
downloads.read_bytes(big)
check("a file already copied costs the disk no read", not slept)

# ---- the lock is held while reading only
held, between = [], []
downloads.time.sleep = lambda s: held.append(not free(LOCK))
for _ in downloads._paced_chunks(big):
    between.append(free(LOCK))
downloads.time.sleep = slept.append
check("the lock is held while the disk is read", held and all(held))
check("and not while the caller has the bytes", between and all(between))

# ---- capped
downloads.clear_copies()
downloads.COPIES_CAP = 250
old, mid, new = (put(f"cap/{n}", bytes(100)) for n in ("old", "mid", "new"))
downloads.read_bytes(old)
downloads.read_bytes(mid)
now = time.time()
for path, age in ((old, 3600), (mid, 1800)):
    os.utime(copy_of(path), ns=(int((now - age) * 1e9), copy_of(path).stat().st_mtime_ns))
downloads.read_bytes(new)
check("over the cap, the longest unused copy goes",
      not copy_of(old).exists() and copy_of(mid).exists() and copy_of(new).exists())
os.utime(copy_of(mid), ns=(time.time_ns(), copy_of(mid).stat().st_mtime_ns))
check("a copy just used is never dropped: the file is read without one",
      downloads.read_bytes(old) == bytes(100) and not copy_of(old).exists()
      and copy_of(mid).exists() and copy_of(new).exists())
try:
    downloads.local_copy(old)
    check("local_copy says there is no room", False)
except OSError:
    check("local_copy says there is no room", True)
os.utime(copy_of(mid), ns=(int((now - downloads.COPY_UNUSED - 60) * 1e9), copy_of(mid).stat().st_mtime_ns))
downloads.read_bytes(old)
check("a copy long unused is deleted", not copy_of(mid).exists() and copy_of(old).exists())
downloads.COPIES_CAP = 10 ** 9
downloads.COPY_FLOOR = 10 ** 18
full = put("cap/full", bytes(10))
check("a nearly full disk gets no copy", downloads.read_bytes(full) == bytes(10) and not copy_of(full).exists())
downloads.COPY_FLOOR = 0
check("the source is never touched", all(p.read_bytes() == bytes(100) for p in (old, mid, new)))

# ---- one reader at a time, freed by death, and no starving
HOLD = ("import sys; sys.path.insert(0, sys.argv[1]); import downloads\n"
        "with downloads._drive_turn():\n"
        "    print('held', flush=True); sys.stdin.readline()\n")


def holder():
    p = subprocess.Popen([sys.executable, "-c", HOLD, str(REPO / "tools")], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline() == "held\n"
    return p


p = holder()
check("another process holding the lock keeps it from us", not free(LOCK))
p.kill()
p.wait()
check("a holder that dies lets go", free(LOCK) and free(TURN))

WAIT = ("import sys; sys.path.insert(0, sys.argv[1]); import downloads\n"
        "with downloads._drive_turn():\n"
        "    open(sys.argv[2], 'w').write('read')\n")
mark = TMP / "waiter"
with downloads._drive_turn():
    waiter = subprocess.Popen([sys.executable, "-c", WAIT, str(REPO / "tools"), str(mark)])
    while free(TURN) and waiter.poll() is None:    # until it queues
        time.sleep(0.01)
    check("a second reader waits", not mark.exists() and waiter.poll() is None)
with downloads._drive_turn():                      # asked again at once, as a long copy does
    check("the waiting reader goes first", mark.exists())
waiter.wait()

# ---- the command a scratch script uses
out = subprocess.run([sys.executable, str(REPO / "tools" / "downloads.py"), "local", str(outside)],
                     capture_output=True, text=True)
check("`downloads.py local FILE` prints a path", out.stdout.strip() == str(outside) and out.returncode == 0)

sys.exit(1 if fails else 0)
