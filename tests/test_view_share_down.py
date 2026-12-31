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
import edition_commit
import scan_crop
from _check import indented as check, fails


real_silent, downloads._share_server_silent = downloads._share_server_silent, lambda: None   # no server asked
downloads._share_mount = lambda: None   # on no share: no memo of the disk seen there stands in for the stat
pid = "azed-9998"
puzzle = {"id": pid, "source": {"retrievedFrom": "newspaper", "acquiredBy": edition_commit.TOOL}}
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
    downloads._share_server_silent = lambda: True
    check("a silent server is down without a stat of the mount", downloads.share_unreachable() and len(stats) == 1)
    downloads._share_server_silent = lambda: None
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

# 2b. What the view says of the page image: "none" only when scan_crop certainly finds no crop.
def says(p, crop):
    scan_crop.crop = crop
    try:
        return AC.scan_state(p)
    finally:
        scan_crop.crop = real_crop


def no_crop(*a, **kw):
    raise scan_crop.NoCrop("no verdict")


downloads._SHARE_PROBE[:] = [False]
check("NoCrop is a certain none", says(puzzle, no_crop) == (None, True))
check("a share dropping mid-read is not", says(puzzle, crop_drops) == (None, False))
other = {"id": pid, "source": {"retrievedFrom": "web", "acquiredBy": "tools/fetch_x.py"}}
check("a puzzle not filed off a scan is a certain none", says(other, crop_must_not_run) == (None, True))
odd = {"id": pid, "source": {"retrievedFrom": "web", "acquiredBy": edition_commit.TOOL}}
check("outside OCR_CHANNELS but filed off a scan: not claimed", says(odd, crop_must_not_run) == (None, False))
downloads._SHARE_PROBE.clear()
downloads._SHARE_PROBE[:] = [True]
check("share down: not claimed", AC.scan_state(puzzle) == (None, False))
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
