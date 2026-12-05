#!/usr/bin/env python3
# Does annotate_check --view still work with the media share down (EHOSTDOWN)?
#
#     python3 tests/test_view_share_down.py
#
# The scan crop of an OCR'd puzzle is reference data read off the share (the filer's
# ledgers). With the share down the view has no crop and says nothing else: it does not
# stop (exit 75 deferred every annotation 12-05), it does not probe the share once per
# read, and it concludes nothing about the puzzle. Monkeypatched; no share, no puzzles.
import errno
import os
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO)
import _path  # puts tools/ on sys.path
os.environ.pop("CT_DOWNLOADS", None)
import annotate_check as AC
import downloads
import scan_crop

fails = 0


def check(name, ok):
    global fails
    print(f"  {'ok' if ok else 'FAIL'}: {name}")
    fails += not ok


stamp_dir = tempfile.TemporaryDirectory()
downloads.SHARE_DOWN = Path(stamp_dir.name) / "share-down"   # this test's own, never the machine's
pid = "azed-9998"
puzzle = {"id": pid, "source": {"retrievedFrom": "newspaper"}}
out = AC.TOOLS / f"_scan_{pid}.png"
out.unlink(missing_ok=True)
down = OSError(errno.EHOSTDOWN, "Host is down", str(downloads.ARCHIVE_ORG / "filed.jsonl"))
check("the error is media_down", downloads.media_down(down))

# 1. The marker's stat answers EHOSTDOWN: probed once, no crop asked for.
stats = []
real_stat = Path.stat


def stat_down(self, *a, **kw):
    if downloads.on_media(self):
        stats.append(str(self))
        raise down
    return real_stat(self, *a, **kw)


def crop_must_not_run(*a, **kw):
    raise AssertionError("scan_crop.crop read the share while it is down")


real_crop = scan_crop.crop
downloads._SHARE_PROBE.clear()
Path.stat = stat_down
scan_crop.crop = crop_must_not_run
try:
    check("no crop while the share is unreachable", AC.scan_path(puzzle) is None)
    check("a second read does not probe again", AC.scan_path(puzzle) is None and len(stats) == 1)
    downloads._SHARE_PROBE.clear()
    check("another process takes this one's word", downloads.share_unreachable() and len(stats) == 1)
    os.utime(downloads.SHARE_DOWN, (0, 0))
    downloads._SHARE_PROBE.clear()
    check("...until it is old, then it probes", downloads.share_unreachable() and len(stats) == 2)
finally:
    Path.stat = real_stat
    scan_crop.crop = real_crop
    downloads._SHARE_PROBE.clear()

# 2. The probe was fine but the share dropped inside the read: still no crop, no error.
def crop_drops(*a, **kw):
    raise down


downloads._SHARE_PROBE[:] = [False]
scan_crop.crop = crop_drops
try:
    check("a share dropping mid-read gives no crop", AC.scan_path(puzzle) is None)
finally:
    scan_crop.crop = real_crop
    downloads._SHARE_PROBE.clear()

# 3. Any other error is still a bug.
def crop_bug(*a, **kw):
    raise OSError(errno.ENOSPC, "No space left", str(Path(tempfile.gettempdir()) / "x"))


downloads._SHARE_PROBE[:] = [False]
scan_crop.crop = crop_bug
try:
    try:
        AC.scan_path(puzzle)
        check("an unrelated OSError still raises", False)
    except OSError:
        check("an unrelated OSError still raises", True)
finally:
    scan_crop.crop = real_crop
    downloads._SHARE_PROBE.clear()

# georgeho's local copy stands while the share is down, probed or dropped mid-read.
with tempfile.TemporaryDirectory() as tmp:
    real_local, real_refresh = downloads.LOCAL_SQLITE, downloads._refreshed
    downloads.LOCAL_SQLITE = Path(tmp)
    src = downloads.ROOT / "georgeho" / "data.db"
    (Path(tmp) / "data.db").write_bytes(b"x")
    try:
        downloads._SHARE_PROBE[:] = [True]
        check("an unreachable share leaves the local database copy", downloads.local_sqlite_copy(src) == Path(tmp) / "data.db")

        def refresh_drops(*a):
            raise down

        downloads._SHARE_PROBE[:] = [False]
        downloads._refreshed = refresh_drops
        real_missing, downloads.disk_missing = downloads.disk_missing, lambda: False
        try:
            check("a share dropping mid-copy leaves it too", downloads.local_sqlite_copy(src) == Path(tmp) / "data.db")
        finally:
            downloads.disk_missing = real_missing
    finally:
        downloads.LOCAL_SQLITE, downloads._refreshed = real_local, real_refresh
        downloads._SHARE_PROBE.clear()

# 4. A test's own CT_DOWNLOADS root is never "unreachable".
os.environ["CT_DOWNLOADS"] = tempfile.gettempdir()
check("CT_DOWNLOADS is never unreachable", downloads.share_unreachable() is False)
del os.environ["CT_DOWNLOADS"]
downloads._SHARE_PROBE.clear()

out.unlink(missing_ok=True)
sys.exit(1 if fails else 0)
