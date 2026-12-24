#!/usr/bin/env python3
# Is a media share whose root went stale (or came back empty) the disk being away, and does
# the run that meets it stop deferred instead of failing?
#
#     python3 tests/test_share_stale.py
#
# 12-14: the Mac's media disk dropped off its USB port while its SMB server kept answering.
# The mount's root gave ESTALE, the marker and every file under it ENOENT. disk_missing() read
# the listing's ESTALE as "a share too busy to list", share_unreachable() read the marker's
# ENOENT as "absent", so media_down() never counted the FileNotFoundError: four annotate runs
# crashed in the blog cross-check, their sessions polled the share for up to 14 minutes, and
# the puzzles were parked as failed. Monkeypatched; no share, no puzzles.
import errno
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
import _path  # puts tools/ on sys.path

tmp = tempfile.mkdtemp()
os.environ["CT_DOWNLOADS"] = os.path.join(tmp, "dl")
Path(os.environ["CT_DOWNLOADS"]).mkdir()
import annotate_check as AC
import downloads

fails = 0


def check(name, ok):
    global fails
    print(f"  {'ok' if ok else 'FAIL'}: {name}")
    fails += not ok


ROOT = str(downloads.ROOT)
post = OSError(errno.ENOENT, "No such file or directory", f"{ROOT}/fifteensquared/posts/15145.json")
real = {n: getattr(os, n) for n in ("listdir", "stat", "statvfs")}


def under_root(path):
    return os.fspath(path).rstrip("/") == ROOT


def stale(code, only=("listdir", "stat", "statvfs"), marker=None):
    """os.listdir/stat/statvfs of ROOT raise `code`; the marker's stat raises `marker`."""
    def make(name):
        def f(path, *a, **kw):
            if name in only and under_root(path):
                raise OSError(code, os.strerror(code), os.fspath(path))
            if marker and os.fspath(path) == ROOT + "/.on-media-disk":
                raise OSError(marker, os.strerror(marker), os.fspath(path))
            return real[name](path, *a, **kw)
        return f
    for n in real:
        setattr(os, n, make(n))


def restore():
    for n, fn in real.items():
        setattr(os, n, fn)


downloads._share_mount = lambda: ["rw"]   # CT_DOWNLOADS is on a network mount: the disk can be missing
downloads._share_server_silent = lambda: False   # the SMB server answers (it did)

# 1. A stale root is the disk away, and a file "absent" under it is the outage.
try:
    stale(errno.ESTALE)
    check("a root listing ESTALE is the disk being away", downloads.disk_missing() is True)
    check("a missing file under it is an outage (media_down)", downloads.media_down(post))
    wrapped = RuntimeError("check")
    wrapped.__cause__ = post
    check("the same, wrapped as a cause", downloads.media_down(wrapped))
    try:
        downloads.require_disk()
        check("a write under it is refused", False)
    except downloads.MediaMissing as e:
        check("a write under it is refused", downloads.media_down(e))
    check("away() says so", downloads.away() is True)
finally:
    restore()

# 2. The same through the probe: root stat ESTALE, marker stat ENOENT (what the share answered).
try:
    stale(errno.ESTALE, only=("stat",), marker=errno.ENOENT)
    os.environ.pop("CT_DOWNLOADS")
    downloads._SHARE_PROBE.clear()
    check("share_unreachable: a stale root is down although the marker reads absent",
          downloads.share_unreachable() is True)
finally:
    restore()
    os.environ["CT_DOWNLOADS"] = os.path.join(tmp, "dl")
    downloads._SHARE_PROBE.clear()

# 3. The share back serving an empty folder (disk still unmounted on the Mac): still away, no writes.
empty = Path(tmp) / "dl"
check("an empty folder is the disk away", downloads.disk_missing() is True)
try:
    downloads.require_disk()
    check("and a write under it is refused", False)
except downloads.MediaMissing as e:
    check("and a write under it is refused", downloads.media_down(e))
try:
    (empty / "newdir").mkdir()
    check("no folder can be made under it", False)
except downloads.MediaMissing:
    check("no folder can be made under it", not (empty / "newdir").exists())
check("an empty folder's missing file is an outage too", downloads.media_down(post))

# 4. A disk that is there is not away.
(empty / ".on-media-disk").touch()
check("a folder listing the marker is the disk there", downloads.disk_missing() is False)
check("and a missing file under it is just missing", downloads.media_down(post) is False)
(empty / ".on-media-disk").unlink()

# 5. A busy share (EAGAIN) is still not "away".
try:
    def busy(path, *a, **kw):
        if under_root(path):
            raise BlockingIOError(errno.EAGAIN, "busy", os.fspath(path))
        return real["listdir"](path, *a, **kw)
    os.listdir = busy
    check("a share too busy to list is not the disk away", downloads.disk_missing() is False)
finally:
    restore()

# 6. An uncaught outage ends exit 75 with the one stop-now line, for the session to obey.
code = ("import sys; sys.path.insert(0, 'tools'); import downloads, errno; "
        "raise OSError(errno.ESTALE, 'Stale file handle', str(downloads.ROOT / 'fifteensquared' / '1.json'))")
p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=REPO, env=dict(os.environ))
check("an uncaught outage exits 75 (deferred)", p.returncode == downloads.DEFERRED_RC)
check("with the line telling the session to stop, no traceback",
      "STOP NOW" in p.stderr and "do not wait" in p.stderr and "Traceback" not in p.stderr)
check("keeping the prefix the alerts and the ledger recognise", p.stderr.startswith("deferred: media disk not mounted"))

# 7. annotate_check on a blog-series puzzle with the share away stops before applying anything.
import io
from contextlib import redirect_stdout
real_resolve, real_away = AC.resolve_puzzle, downloads.away
AC.resolve_puzzle = lambda pid: REPO / "puzzles" / "independent" / "2024" / f"{pid}.json"
downloads.away = lambda: True
out = io.StringIO()
try:
    with redirect_stdout(out):
        rc = AC.main(["independent-7284"])


    # Home lent it having found no post (corroborate.NO_POST_ENV): the check goes on to its first step.
    class Went(Exception):
        pass

    def went(path):
        raise Went

    real_cut, AC.cut_run_on_clues = AC.cut_run_on_clues, went
    gone = []
    for named in ("independent-1,independent-7284", "independent-1"):
        os.environ["CT_NO_BLOG_POST"] = named
        try:
            with redirect_stdout(io.StringIO()):
                gone.append(AC.main(["independent-7284"]))
        except Went:
            gone.append("on")
finally:
    AC.resolve_puzzle, downloads.away = real_resolve, real_away
    os.environ.pop("CT_NO_BLOG_POST", None)
check("annotate_check ends deferred (75), applying nothing", rc == downloads.DEFERRED_RC)
check("one lent with no post is checked all the same, and no other is", gone == ["on", downloads.DEFERRED_RC])
AC.cut_run_on_clues = real_cut
check("with one line saying to stop now", out.getvalue().count("\n") == 1 and "STOP NOW" in out.getvalue())

sys.exit(1 if fails else 0)
