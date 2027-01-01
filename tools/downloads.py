"""Where every fetcher keeps what it downloads: ROOT/<source>/.

One root, outside the repo and never under /tmp (a reboot wipes /tmp, and
getting a scan or a borrowed book back costs hours of crawling or another
loan). Every folder a fetcher fills is named here and nowhere else;
tests/test_downloads.py fails on a path spelled anywhere else in tools/.
Derived caches a tool can rebuild from these (crops, OCR and VLM readings,
the integrity index) stay in ~/.cache. A script that reads many files of the media disk reads them
through read_bytes, read_text or local_copy (below). Gale's pages are the one exception:
they stay on the media disk, under its "Gale crosswords" folder
(tools/gale_inbox.py).

    python3 tools/downloads.py                 # print ROOT, for shell scripts
    python3 tools/downloads.py local FILE...   # print a local copy of each file of the media disk
    python3 tools/downloads.py local --clear   # delete the copies
"""
import contextlib
import errno
import io
import os
import re
import shutil
import socket
import stat
import subprocess
import sys
import threading
import time
from pathlib import Path

import dir_cache
import local_config

# The media disk (the local config's media_root), at the same path on the
# host that owns it and in the bridge container (a bind mount). On the boot
# disk the downloads filled the host.
# CT_DOWNLOADS moves the whole root, for a test that must not touch the real one.
ROOT = Path(os.environ.get("CT_DOWNLOADS") or local_config.path("media_root") + "/cryptic-setter-data")
#: The whole media disk (Gale's "Gale crosswords" folder is on it, beside ROOT); ROOT itself under CT_DOWNLOADS.
MEDIA_ROOT = (ROOT if os.environ.get("CT_DOWNLOADS") or not local_config.path("media_root").strip()
              else Path(local_config.path("media_root")))
#: Where the recurring jobs' caches are (blog posts, the cross-check's sources, their reports and
#: replaced versions): the local config's jobs_root, on the local disk, so those jobs do not read the
#: media disk. ROOT where that is empty, and under CT_DOWNLOADS (the desktop, CI, a test). The media
#: disk's copies of these folders stop growing once jobs_root is set.
JOBS_ROOT = (ROOT if os.environ.get("CT_DOWNLOADS") or not local_config.get("jobs_root").strip()
             else Path(local_config.path("jobs_root")))
#: The media disk's "Gale crosswords" folder, beside ROOT (on the Mac, and over its share on the
#: desktop, where the local config's media_root is not the share's mount but CT_DOWNLOADS is):
#: each Gale paper's pages, <paper>/ and <paper>/Fetched/ (tools/gale_fetch.py, tools/gale_listener.py).
GALE_CROSSWORDS = ROOT.parent / "Gale crosswords"
#: Where the Gale jobs' own small state is written and read back (the checklist page, the Mephisto docs.json):
#: the local disk where jobs_root is set, so a job run every minute leaves the media drive alone.
GALE_STATE = GALE_CROSSWORDS if JOBS_ROOT == ROOT or local_config.get("mac_host") else JOBS_ROOT / "gale"
#: local_config page_folders: folders of the media disk kept on this machine, each a local directory
#: whose path ends with the folder's own from the media disk's root. A folder this module or its
#: reader names through page_folder is read and written there; a page file under any of them is read
#: from there, else from the cache, else from the desktop's copy, and never from the media disk.
PAGE_FOLDERS = [] if os.environ.get("CT_DOWNLOADS") else local_config.get("page_folders")


def _in_page_folders(path):
    """(the page_folders entry holding the media disk's `path`, `path` under it), else None."""
    media, path = Path(os.path.abspath(ROOT.parent)), Path(os.path.abspath(path))
    for entry in PAGE_FOLDERS:
        parts = Path(entry).parts
        starts = [i for i, part in enumerate(parts) if part in (ROOT.name, GALE_CROSSWORDS.name)]
        if starts and path.is_relative_to(at := media.joinpath(*parts[starts[-1]:])):
            return Path(entry), path.relative_to(at)
    return None


def page_folder(folder):
    """Where the media folder `folder` is read and written: its own page_folders entry, else `folder`."""
    at = _in_page_folders(folder) if PAGE_FOLDERS else None
    return at[0] if at and not at[1].parts else folder
#: The Gale docId in a puzzle's source.url: "docId=GALE%7CCS52504471" (a Times page) or ".../apps/doc/FQ4202731560/INDA"
#: (the other archives' permalink); the page is GALE_<docId>.pdf in its paper's Fetched folder.
GALE_DOC_ID = re.compile(r"(?:docId=GALE(?:%7C|\|)|/apps/doc/)([A-Z]{2}(?:[A-Z]{4})?\d{8,12})", re.IGNORECASE)
#: The Times Jumbo puzzle pages (GALE_<docId>.pdf, tools/gale_fetch.py) and, apart, the solutions
#: the Times printed a week or two later (the same naming).
TIMES_JUMBO_FETCHED = page_folder(GALE_CROSSWORDS / "TimesJumbo" / "Fetched")
TIMES_JUMBO_SOLUTIONS = page_folder(GALE_CROSSWORDS / "TimesJumbo" / "Solutions")
#: What an outage of the media share raises on a path under it (the Mac's SMB server refusing the
#: session for a minute, 10-20 and 10-23: EHOSTDOWN; a dropped or stale mount: ENOTCONN, ESTALE,
#: EIO, EBADF; a session the server restricts: EACCES, EPERM). media_down. The last two
#: (REFUSED_ERRNOS) say that only of a network share or of a missing disk: on a disk this machine
#: holds itself they are a file this account may not touch, which no waiting mends (12-23:
#: another account's files deferred the same units for days as "not mounted"). _outage_errno.
MEDIA_DOWN_ERRNOS = frozenset({errno.EHOSTDOWN, errno.ENOTCONN, errno.ESTALE, errno.EIO, errno.EBADF, errno.EACCES,
                               errno.EPERM})
REFUSED_ERRNOS = frozenset({errno.EACCES, errno.EPERM})
#: The subset of those a mount answers when the folder behind it is gone while the mount stays
#: (12-14: the Mac's media disk dropped off its USB port, its SMB server still answered, and the
#: mount's root gave ESTALE, then ENOENT under it): the disk is away, whatever the server says.
STALE_ERRNOS = frozenset({errno.ESTALE, errno.ENOTCONN, errno.EIO, errno.EBADF})
#: The one line every tool that stops on the share being away ends with, for a model session to obey.
STOP_NOW = ("STOP NOW: the media share is away, so this run cannot be finished; end your turn, "
            "do not wait, poll or retry, the puzzle is retried later")


def on_media(path):
    """Whether `path` (a str, bytes or Path) is under ROOT, MEDIA_ROOT or GALE_CROSSWORDS (beside
    ROOT: under CT_DOWNLOADS MEDIA_ROOT is ROOT alone, and an outage met on a Jumbo page ended the
    queue). Spelled, not resolved: resolving would ask the share that is down."""
    if path is None:
        return False
    p = os.path.abspath(os.fsdecode(path))
    for root in {os.path.abspath(ROOT), os.path.abspath(MEDIA_ROOT), os.path.abspath(GALE_CROSSWORDS)}:
        if root != os.sep and (p == root or p.startswith(root.rstrip(os.sep) + os.sep)):
            return True
    return False


def _outage_errno(code):
    """Whether errno `code`, met on the media root, says by itself that the share is not answering:
    one of MEDIA_DOWN_ERRNOS, a refusal (REFUSED_ERRNOS) only while ROOT is on a network share.
    It asks nothing of disk_missing(), which calls it."""
    return code in MEDIA_DOWN_ERRNOS and (code not in REFUSED_ERRNOS or _share_mount() is not None)


def _on_media_errno(e, test):
    """The OSError on a path under the media root whose errno passes `test`: `e` or what it was
    raised from (__cause__); None when there is none."""
    seen = set()
    while e is not None and id(e) not in seen:
        seen.add(id(e))
        if isinstance(e, OSError) and (on_media(e.filename) or on_media(e.filename2)) and test(e.errno):
            return e
        e = e.__cause__
    return None


def media_down(e):
    """Whether exception `e` (or what it was raised from, its __cause__) is the media share
    not answering: an OSError on a path under the media root whose errno says so
    (_outage_errno). Such a unit is deferred and the edition queue waits for the share
    (edition_queue.MediaGate); any other error, or one of these errnos elsewhere, stays the bug
    it is. A missing file (ENOENT) or a refusal (REFUSED_ERRNOS) under the media root counts
    too while disk_missing(): nothing may conclude "the file is not there" from a disk that is
    not."""
    found = _on_media_errno(e, lambda code: _outage_errno(code) or (
        # A file "absent" from a disk that is not there (the mount point left empty
        # when Media dropped off, 12-05) is the outage, not a verdict on the file.
        (code == errno.ENOENT or code in REFUSED_ERRNOS) and disk_missing_now())) is not None
    if found:
        _forget_there()
    return found


def media_failure(e):
    """Whether `e` is the media's error and never the item's: an outage (media_down), or this
    account refused a path under the media root. A reader that keeps a verdict for a source that
    raises lets this one through: an outage then defers, a refusal fails in sight."""
    return media_down(e) or media_refused(e) is not None


def media_refused(e):
    """The refusal behind `e` when this account may not touch a path under the media root and
    that is no outage (the disk is there, on no share); else None. _say_refused reports it."""
    return None if media_down(e) else _on_media_errno(e, lambda code: code in REFUSED_ERRNOS)


#: How a run a refusal ends says so (media_refused). tools/puzzle_worker.sh and
#: tools/failed_inputs.py read it: it is never the puzzle's verdict.
REFUSED_LINE = "deferred: permission denied on the media disk"
STOP_REFUSED = ("STOP NOW: this account may not touch that file, so this run cannot be finished; end your turn, "
                "do not retry, change permissions or work round it")


def _say_refused(e):
    """Report the refusal `e` (media_refused): its line on stderr, the same line appended to
    CT_MEDIA_REFUSED_LOG (a worker's session, whose tool output the worker never sees), and an
    alert, since no waiting mends it and the caller exits DEFERRED_RC, which nobody reads. One
    alert per ALERT_REPEAT_HOURS over every file, job and tree (tools/alert.sh, ALERT_KEY)."""
    path = os.fsdecode(e.filename if on_media(e.filename) else e.filename2)
    line = f"{REFUSED_LINE} ({path}) -- {STOP_REFUSED}"
    print(line, file=sys.stderr, flush=True)
    log = os.environ.get("CT_MEDIA_REFUSED_LOG")
    if log:
        with open(log, "a") as f:
            f.write(line + "\n")
    message = (f"a file on the media disk refuses this account ({path}), so the work that needs it is deferred "
               "until its owner or mode is put right; waiting will not mend it")
    # The stamp lives in the main checkout: a unit's own tree would repeat the alert per tree.
    subprocess.run(["bash", "-c", ': "${ALERT_STATE_DIR:=$(dirname "$(git -C "$1" rev-parse --path-format=absolute '
                    '--git-common-dir)")/.alert-state}"; . "$1/alert.sh" && ALERT_KEY=media-refused alert "$2"',
                    "alert", str(Path(__file__).resolve().parent), message], stdout=2, check=False)


class MediaMissing(OSError):
    """A write under the media root while the media disk is not mounted. An EHOSTDOWN on
    a path under ROOT, so media_down() defers the unit like an outage of the share."""

    def __init__(self, path):
        super().__init__(errno.EHOSTDOWN, f"{ROOT}/.on-media-disk is missing: the media disk is not mounted", os.fspath(path))


class PageWaiting(MediaMissing):
    """A page file of a page_folders folder that neither this machine nor the desktop's copy can give now. A
    MediaMissing, so its unit is deferred and tried again; the media disk is not read in its place."""

    def __init__(self, path, why):
        OSError.__init__(self, errno.EHOSTDOWN, f"page waiting: {why}", os.fspath(path))


def lists_marker(root):
    """Whether the folder `root` lists `.on-media-disk`. Listed, not stat'ed: when the disk
    dropped off the host behind the share (12-05), a stat of the marker still answered from
    what the server remembered, over a folder that listed empty."""
    try:
        return ".on-media-disk" in dir_cache.retried(os.listdir, root)
    except FileNotFoundError:
        return False


#: Seconds one sight of the disk on its share stands for every process of this machine (_seen_there).
THERE_SECONDS = 600


def _there_memo():
    """The file beside the copies saying when ROOT was last seen there; None where no memo is
    kept: off a CIFS mount (an unmounted folder is never called "there"), and under CT_DOWNLOADS."""
    if os.environ.get("CT_DOWNLOADS") or _share_mount() is None:
        return None
    return COPIES.with_name("media-there")


def _seen_there():
    """Whether a process saw ROOT there within THERE_SECONDS, on a share still mounted."""
    memo = _there_memo()
    try:
        return memo is not None and 0 <= time.time() - memo.stat().st_mtime < THERE_SECONDS and memo.read_text() == str(ROOT)
    except OSError:
        return False


def _saw_there():
    """Remember that ROOT was just seen there. Only that: "not there" is never remembered."""
    if (memo := _there_memo()) is not None:
        import json_merge
        with contextlib.suppress(OSError):
            memo.parent.mkdir(parents=True, exist_ok=True)
            json_merge.write_atomic(memo, str(ROOT), sync=False)


def _forget_there():
    with contextlib.suppress(OSError):
        COPIES.with_name("media-there").unlink()


def disk_missing_now():
    """disk_missing(), asked of the share and not of the memo: for a write, or a verdict on a file."""
    _forget_there()
    return disk_missing()


def disk_missing():
    """Whether the media disk is not there: ROOT lists no `.on-media-disk` (Media unmounted, or a
    box with no media disk at all, where the path is an empty folder Docker made or absent).
    A root that answers MEDIA_DOWN_ERRNOS to a listing is no boot-disk folder: nothing can be
    written there either (and a refusal off a share surfaces at the read or write itself); one too
    busy to list (EAGAIN) is there. CT_DOWNLOADS on a local disk (a test's own root) is never
    missing; on a network mount it is the desktop's way to the same disk (274 units failed on "no such
    file" when it dropped off, 12-09).

    A "there" from a CIFS mount stands THERE_SECONDS for every process (_seen_there): the listing
    is not asked of the share at each start. A write or a verdict on a file asks disk_missing_now()."""
    if os.environ.get("CT_DOWNLOADS") and not _share_mount():
        return False
    if _seen_there():
        return False
    try:
        if not lists_marker(ROOT):
            _forget_there()
            return True
    except OSError as e:
        if e.errno in STALE_ERRNOS:
            _forget_there()
            return True     # the mount is there and what it showed is gone: the disk is away
        if e.errno in MEDIA_DOWN_ERRNOS or e.errno in dir_cache.TRANSIENT:
            return False
        raise
    # A disk gone from under the share can leave the root's listing behind, marker and all, over
    # folders that are "not there" (12-09); asking the file system its size still fails.
    try:
        os.statvfs(ROOT)
    except OSError as e:
        _forget_there()
        return _outage_errno(e.errno) or e.errno == errno.ENOENT
    _saw_there()
    return False


def away():
    """Whether the media share cannot serve this run: the disk is away (disk_missing: an empty
    folder, a stale mount) or the share does not answer (share_unreachable). What a run that
    needs the share asks before it starts, and the worker asks after one that changed nothing."""
    return disk_missing() or share_unreachable()


_SHARE_PROBE = []


def _share_mount():
    """The mount options of the CIFS share ROOT is on; None when it is on none."""
    try:
        with open("/proc/mounts") as f:
            mounts = [line.split() for line in f]
    except OSError:
        return None
    root, best = os.fspath(ROOT), None
    for _, point, kind, options, *_ in mounts:
        point = point.replace("\\040", " ")
        if (root + "/").startswith(point.rstrip("/") + "/") and (best is None or len(point) >= len(best[0])):
            best = point, kind, options
    return best[2].split(",") if best and best[1] in ("cifs", "smb3") else None


def _share_server_silent():
    """Whether the SMB server behind ROOT's mount refuses or ignores a connection: None when
    ROOT is on no CIFS mount. Asked of the server, not the mount: a stat of a dead share waits
    minutes, uninterruptible, and every other process's stat queues behind it (12-05)."""
    addr = next((o[5:] for o in _share_mount() or () if o.startswith("addr=")), None)
    if not addr:
        return None
    try:
        socket.create_connection((addr, 445), timeout=3).close()
        return False
    except OSError:
        return True


def share_unreachable():
    """Whether the media share does not answer (_outage_errno on a stat of ROOT's
    marker), probed once per process: a read of reference data that has a fallback asks this
    first and degrades, instead of waiting out the share's multi-second timeout on each path.
    False for a share that answers, a missing disk (disk_missing says that) or a test's own
    CT_DOWNLOADS. "Unreachable" is not "absent": a reader that would write a verdict from what
    it finds on the share must defer, never conclude the file is not there."""
    if os.environ.get("CT_DOWNLOADS"):
        return False
    if not _SHARE_PROBE:
        if _share_server_silent():
            _forget_there()
            _SHARE_PROBE.append(True)
            return True
        if _seen_there():
            _SHARE_PROBE.append(False)
            return False
        try:    # a stale root: the marker under it reads "absent", not "down" (12-14)
            os.stat(ROOT)
        except OSError as e:
            if _outage_errno(e.errno):
                _forget_there()
                _SHARE_PROBE.append(True)
                return True
        try:
            (ROOT / ".on-media-disk").stat()
            _SHARE_PROBE.append(False)
        except OSError as e:
            _SHARE_PROBE.append(_outage_errno(e.errno))
    return _SHARE_PROBE[0]


def require_disk(path=None):
    """Raise MediaMissing before a write under ROOT/MEDIA_ROOT (`path`, or ROOT) while the
    disk is missing. Only writes are guarded, never the import: a tool that reads the
    manifest or does not touch the disk runs on a box with no media disk, and what it reads
    off a stray folder fills nothing. The guard's purpose stands: a missing disk must never
    fill the boot disk, so no folder under it is created (os.mkdir below) and a writer
    writing into one that already exists calls this first."""
    if (path is None or on_media(path)) and disk_missing_now():
        raise MediaMissing(ROOT if path is None else path)


LOCAL_SQLITE = Path.home() / ".cache" / "cryptic-teacher" / "share-sqlite"


def local_sqlite_copy(src, name=None):
    """A local-disk copy of a SQLite file kept on the media share, for SQLite to open.
    SQLite is never opened on the share (its locking is unsafe over SMB); the share holds
    the file as plain bytes only. The copy is refreshed (tmp file, atomic rename) when the
    share's is newer. Returns None when `src` does not exist; a media disk that is not
    there leaves the last local copy standing (or None before there was one): readers of a
    reference database degrade, they do not stop -- annotate_check reads georgeho through this,
    and raising here deferred every annotation run on a machine without the share."""
    src = Path(src)
    dst = LOCAL_SQLITE / (name or src.name)
    if on_media(src) and (share_unreachable() or disk_missing()):
        return dst if dst.exists() else None
    try:
        return _refreshed(src, dst)
    except OSError as e:    # the share dropped after the probe
        if not media_down(e):
            raise
        return dst if dst.exists() else None


def _refreshed(src, dst):
    """local_sqlite_copy's refresh: `dst` brought up to `src`, None when `src` is absent."""
    try:
        want = src.stat()
    except FileNotFoundError:
        return None
    try:
        have = dst.stat()
        if have.st_mtime >= want.st_mtime and have.st_size == want.st_size:
            return dst
    except FileNotFoundError:
        pass
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + f".{os.getpid()}.tmp")
    try:
        shutil.copyfile(src, tmp)
        os.utime(tmp, (want.st_atime, want.st_mtime))
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)
    return dst


# The media disk spins and has had bad sectors, so a script that reads many of its files loads it
# as little as it can: one reader on this machine at a time, at READ_RATE at most, and each file
# once, its copy on the machine's own disk read from then on while the file's size and mtime stand.
# read_bytes, read_text and local_copy are the way in. A job reading the one file it is processing
# may open it, and a write never waits here.

#: The copies, each at its file's full path under this folder. The reading lock stands beside it.
#: A machine that keeps them (local_config media_copies_gb) has its own folder, which a process of
#: an older tree, pruning by COPIES_CAP and COPY_UNUSED, does not touch.
COPIES = Path(os.environ.get("CT_MEDIA_COPIES") or Path.home() / ".cache" / "cryptic-teacher" /
              ("media-kept" if local_config.get("media_copies_gb") else "media-copies"))
#: Bytes a second read off the media disk, at most.
READ_RATE = 2_000_000
#: A file counts as at least this many bytes, so many small ones are paced by their number (20 a second).
FILE_BYTES = 100_000
#: Bytes read in one turn of the lock: a long copy lets the next reader in every half second.
TURN_BYTES = 1 << 20
#: The copies hold no more than this.
COPIES_CAP = 2 * 10 ** 9
#: A copy unused this long is deleted.
COPY_UNUSED = 12 * 3600
#: A copy used this recently is never dropped to make room: a script may be about to open it.
COPY_IN_USE = 15 * 60
#: No copy is made that would leave the machine's disk (footprint.free_bytes) less free than this.
COPY_FLOOR = 30 * 10 ** 9
#: Page files. With a Trove article's text they are written once on the media disk (_write_once).
PAGE_SUFFIXES = (".pdf", ".jp2", ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".gif", ".webp")
#: A write-once file copied this long after its last write is whole, and its copy is never asked of the disk again.
SETTLED = 600
#: The mode of such a copy.
SETTLED_MODE = 0o444
#: Seconds the desktop's copy has to send what one ask wants, and how long it is not asked again after a failure.
DESKTOP_SECONDS = 30
DESKTOP_RETRY = 600
#: Files asked of the desktop's copy in one go.
DESKTOP_BATCH = 500
#: This process's memory of the desktop's copy: when it last failed, and the names it did not have.
_DESKTOP = {"failed": None, "lacks": set()}


@contextlib.contextmanager
def _drive_turn():
    """The right to read the media disk, one reader on this machine at a time. An flock, so a holder
    that dies lets go. A reader holds `.turn` while it waits for `.lock`, so the one that just let
    go queues behind it: a long copy cannot keep a short read out. Never nest it."""
    try:
        import fcntl
    except ImportError:     # Windows (the desktop): its reads of the share wait on nothing here
        yield
        return
    COPIES.parent.mkdir(parents=True, exist_ok=True)
    with open(COPIES.with_name("media-read.lock"), "a") as lock:
        with open(COPIES.with_name("media-read.turn"), "a") as turn:
            fcntl.flock(turn, fcntl.LOCK_EX)
            fcntl.flock(lock, fcntl.LOCK_EX)
            fcntl.flock(turn, fcntl.LOCK_UN)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def _paced_chunks(src):
    """`src`'s bytes, TURN_BYTES at a time, each read in its own turn at no more than READ_RATE.
    The lock is not held while the caller works on a chunk."""
    f = None
    try:
        while True:
            with _drive_turn():
                start, floor = time.monotonic(), 0
                if f is None:
                    f, floor = open(src, "rb"), FILE_BYTES
                chunk = f.read(TURN_BYTES)
                time.sleep(max(0.0, max(len(chunk), floor) / READ_RATE - (time.monotonic() - start)))
            if chunk:
                yield chunk
            if len(chunk) < TURN_BYTES:
                return
    finally:
        if f is not None:
            f.close()


def paced_bytes(src):
    """`src`'s bytes, read off the media disk in turn and paced, and not kept: for a caller that
    keeps its own copy. Elsewhere, a plain read."""
    return b"".join(_paced_chunks(src)) if on_media(src) else Path(src).read_bytes()


def _put(dst, chunks, mtime_ns):
    """Write `dst` whole from `chunks`, stamped `mtime_ns`."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f".{dst.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        with open(tmp, "wb") as out:
            for chunk in chunks:
                out.write(chunk)
        os.utime(tmp, ns=(time.time_ns(), mtime_ns))
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)


def _copy(src, dst, mtime_ns):
    """Write `dst` whole from `src`, stamped `mtime_ns` (the source's, taken before the read, so a
    file written meanwhile is read again)."""
    _put(dst, _paced_chunks(src) if on_media(src) else [Path(src).read_bytes()], mtime_ns)


def _write_once(src):
    """Whether the media file `src` is one written once: a page image, or a Trove article's text."""
    path = Path(os.path.abspath(src))
    return path.suffix.lower() in PAGE_SUFFIXES or (
        path.name in ("meta.json", "ocr.txt") and path.parent.name.isdigit()
        and path.parent.parent == Path(os.path.abspath(TROVE)))


def _from_desktop(wanted):
    """The dst of each (src, dst, src's stat) of `wanted` served by the desktop's copy of the media
    disk (local_config desktop_media_copy) instead of the disk: a file of src's size there, written to
    dst with src's mtime. A desktop that fails is not asked again for DESKTOP_RETRY seconds."""
    failed = _DESKTOP["failed"]
    if not local_config.get("desktop_media_copy") or failed is not None and time.monotonic() - failed < DESKTOP_RETRY:
        return set()
    media, asked, got = Path(os.path.abspath(ROOT.parent)), {}, set()
    for src, dst, want in wanted:
        path = Path(os.path.abspath(src))
        if path.is_relative_to(media) and (name := path.relative_to(media).as_posix()) not in _DESKTOP["lacks"]:
            asked[name] = dst, want
    if not asked:
        return got
    import tarfile

    import saved_scans      # here: it imports this module
    names = list(asked)
    for start in range(0, len(names), DESKTOP_BATCH):
        batch = names[start:start + DESKTOP_BATCH]
        try:
            data = saved_scans.from_desktop(batch, seconds=DESKTOP_SECONDS)
        except (OSError, tarfile.TarError):
            _DESKTOP["failed"] = time.monotonic()
            break
        for name in batch:
            dst, want = asked[name]
            if name in data and len(data[name]) == want.st_size:
                _put(dst, [data[name]], want.st_mtime_ns)
                got.add(dst)
            else:
                _DESKTOP["lacks"].add(name)
    return got


@contextlib.contextmanager
def _size_file():
    """The open file beside the kept copies holding the bytes they take, locked."""
    COPIES.parent.mkdir(parents=True, exist_ok=True)
    with open(COPIES.with_name(COPIES.name + ".size"), "a+") as f:
        with contextlib.suppress(ImportError):
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX)
        yield f


def _held_bytes(add=0, walked=None):
    """The bytes the kept copies take: as last walked, plus what was kept since (`add` more now);
    None when no walk has said. `walked` is a walk's count."""
    with _size_file() as f:
        f.seek(0)
        text = f.read().strip()
        total = walked if walked is not None else int(text) + add if text.isdigit() else None
        if total is not None and text != str(total):
            f.seek(0)
            f.truncate()
            f.write(str(total))
    return total


def _make_room(size):
    """Whether a copy of `size` bytes more may be kept. With local_config media_copies_gb that is the
    cap, and a copy goes only to make room: the folder is walked only when the running count says
    it is due. Without it, the cap is COPIES_CAP and a copy unused for COPY_UNUSED goes too. Then,
    while there is no room, the longest unused go, never one used in the last COPY_IN_USE."""
    import footprint
    keep = local_config.get("media_copies_gb")
    cap = keep * 10 ** 9 if keep else COPIES_CAP
    COPIES.mkdir(parents=True, exist_ok=True)
    if keep:
        total = _held_bytes()
        if total is not None and total + size <= cap and footprint.free_bytes(COPIES) - size >= COPY_FLOOR:
            return True
    now, held = time.time(), []
    for folder, _, names in os.walk(COPIES):
        for name in names:
            path = Path(folder, name)
            try:
                st = path.stat()
                if name.endswith(".tmp"):       # a copy being written, or one a killed run left
                    if now - st.st_mtime > COPY_IN_USE:
                        path.unlink()
                elif not keep and now - st.st_atime > COPY_UNUSED:
                    path.unlink()
                else:
                    held.append((st.st_atime, st.st_size, path))
            except FileNotFoundError:
                pass                            # another reader's prune
    total = sum(n for _, n, _ in held)
    free = footprint.free_bytes(COPIES)
    # A full kept folder is emptied by a tenth, so the next copies walk nothing.
    most = cap * 9 // 10 if keep and total + size > cap else cap
    for used, n, path in sorted(held):
        short = total + size > most or free - size < COPY_FLOOR
        if not short or now - used < COPY_IN_USE:
            break
        path.unlink(missing_ok=True)
        total, free = total - n, free + n
    if keep:
        _held_bytes(walked=total)
    return total + size <= cap and free - size >= COPY_FLOOR


def _copy_path(src):
    return COPIES / os.path.splitdrive(os.path.abspath(src))[1].lstrip(os.sep)


def _keeping(size):
    """Count a copy just written, on a machine that keeps them."""
    if local_config.get("media_copies_gb"):
        _held_bytes(add=size)


def _settle(src, dst, want):
    """Mark the kept copy `dst` as one the disk is never asked about again, when `src` is written
    once and has stood long enough to be whole (a PDF also ends as one)."""
    if not local_config.get("media_copies_gb") or not _write_once(src) or time.time_ns() - want.st_mtime_ns < SETTLED * 10 ** 9:
        return
    if dst.suffix.lower() == ".pdf":
        with open(dst, "rb") as f:
            f.seek(max(0, want.st_size - 1024))
            if b"%%EOF" not in f.read():
                return
    os.chmod(dst, SETTLED_MODE)


def _page_file(src, here, dst):
    """The page file `src` of a page_folders folder: `here` (its file in that folder), else its cached copy `dst`,
    else the desktop's copy, cached. Never read off the media disk: PageWaiting where none of them can give it."""
    for have in (here, dst):
        try:
            if have.stat().st_size:
                if have == dst:
                    os.utime(dst, ns=(time.time_ns(), dst.stat().st_mtime_ns))    # used now (_make_room)
                return have
        except FileNotFoundError:
            pass
    import tarfile

    import saved_scans      # here: it imports this module
    name = Path(os.path.abspath(src)).relative_to(os.path.abspath(ROOT.parent)).as_posix()
    failed = _DESKTOP["failed"]
    if failed is not None and time.monotonic() - failed < DESKTOP_RETRY:
        raise PageWaiting(src, "the desktop could not be asked a moment ago")
    try:
        data = saved_scans.from_desktop([name], seconds=DESKTOP_SECONDS).get(name)
    except (OSError, tarfile.TarError) as e:
        _DESKTOP["failed"] = time.monotonic()
        raise PageWaiting(src, f"the desktop can't be asked ({e})") from e
    if not data:
        os.stat(src)    # FileNotFoundError: there is no such page, rather than one to wait for
        raise PageWaiting(src, "the desktop's copy has no such file")
    if not _make_room(len(data)):
        raise PageWaiting(src, "no room to keep it")
    _put(dst, [data], time.time_ns())
    os.chmod(dst, SETTLED_MODE)
    _keeping(len(data))
    return dst


def _kept(src):
    """The current local copy of the media file `src`, made if need be; None when there is no room
    to keep one. FileNotFoundError when `src` is not there. A settled copy (_settle) is returned
    with nothing asked of the media disk; a new copy of a write-once file comes from the desktop's
    copy where it has it (_from_desktop)."""
    dst = _copy_path(src)
    if PAGE_FOLDERS and Path(src).suffix.lower() in PAGE_SUFFIXES and (at := _in_page_folders(src)):
        return _page_file(src, at[0] / at[1], dst)
    try:
        have = dst.stat()
    except FileNotFoundError:
        have = None
    if have and stat.S_IMODE(have.st_mode) == SETTLED_MODE and local_config.get("media_copies_gb"):
        try:
            os.utime(dst, ns=(time.time_ns(), have.st_mtime_ns))    # used now (_make_room)
            return dst
        except FileNotFoundError:
            have = None     # another process made room
    want = os.stat(src)
    if have and (have.st_size, have.st_mtime_ns) == (want.st_size, want.st_mtime_ns):
        os.utime(dst, ns=(time.time_ns(), want.st_mtime_ns))
    else:
        if not _make_room(want.st_size):
            return None
        if not (_write_once(src) and _from_desktop([(src, dst, want)])):
            _copy(src, dst, want.st_mtime_ns)
        _keeping(want.st_size)
    _settle(src, dst, want)
    return dst


def prefetch(srcs):
    """Keep copies of those of the write-once media files `srcs` that the desktop's copy has and
    this machine does not, in as few asks as may be: for a reader of many small files, before it
    reads them one at a time (local_copy, read_bytes), which gets the rest from the media disk."""
    if not local_config.get("desktop_media_copy"):
        return
    wanted = []
    for src in srcs:
        dst = _copy_path(src)
        if not on_media(src) or not _write_once(src) or dst.exists() or PAGE_FOLDERS and _in_page_folders(src):
            continue
        try:
            wanted.append((src, dst, os.stat(src)))
        except FileNotFoundError:
            pass
    if not wanted or not _make_room(sum(want.st_size for _, _, want in wanted)):
        return
    got = _from_desktop(wanted)
    for src, dst, want in wanted:
        if dst in got:
            _keeping(want.st_size)
            _settle(src, dst, want)


def _missing_here(path):
    """The media disk's copy of the page file `path` when `path` is in a page_folders folder and is not there,
    else None."""
    if not PAGE_FOLDERS or Path(path).suffix.lower() not in PAGE_SUFFIXES or os.path.exists(path):
        return None
    path = Path(os.path.abspath(path))
    for entry in PAGE_FOLDERS:
        parts = Path(entry).parts
        starts = [i for i, part in enumerate(parts) if part in (ROOT.name, GALE_CROSSWORDS.name)]
        if starts and path.is_relative_to(entry):
            return ROOT.parent.joinpath(*parts[starts[-1]:], path.relative_to(entry))
    return None


def _one_page(src):
    """A cached copy of the one media page `src`, which its page_folders folder lacks: that file alone is asked
    of the media disk, never a listing. FileNotFoundError when it is not there either."""
    dst = _copy_path(src)
    if dst.exists():
        return dst
    want = os.stat(src)
    if not _make_room(want.st_size):
        raise OSError(errno.ENOSPC, "no room to keep a copy", str(src))
    _copy(src, dst, want.st_mtime_ns)
    _keeping(want.st_size)
    return dst


def local_copy(src):
    """A path on the machine's own disk holding `src`'s bytes: `src` itself off the media disk,
    else its copy. For a reader that needs a path; one that wants the bytes calls read_bytes,
    which also serves a file there is no room to keep."""
    if not on_media(src):
        twin = _missing_here(src)
        return Path(src) if twin is None else _one_page(twin)
    dst = _kept(src)
    if dst is None:
        raise OSError(errno.ENOSPC, "no room to keep a copy (downloads.read_bytes reads it without one)", str(src))
    return dst


def read_bytes(src):
    """Path(src).read_bytes(), off the local copy when `src` is on the media disk."""
    if not on_media(src):
        return local_copy(src).read_bytes()
    dst = _kept(src)
    return paced_bytes(src) if dst is None else dst.read_bytes()


def read_text(src, encoding="utf-8", errors=None):
    """read_bytes, decoded as Path(src).read_text does it."""
    return io.TextIOWrapper(io.BytesIO(read_bytes(src)), encoding=encoding, errors=errors).read()


def clear_copies():
    shutil.rmtree(COPIES, ignore_errors=True)
    COPIES.with_name(COPIES.name + ".size").unlink(missing_ok=True)


class SourceUnavailable(Exception):
    """A site we read from did not answer properly after every retry: unreachable, a 5xx or 429
    that outlasted the backoff, or a body that was not the JSON asked for (an empty or challenge
    page). The site's fault, not ours, so a unit defers on it (deferrable, the excepthook below).
    Raised only where the failure is known to be the site's: a malformed URL, a JSON shape that
    changed or a bug in our own parse is never this."""


def deferrable(main, *args):
    """Run a filer's main(): the media disk or share not answering (media_down), or a source
    site not answering (SourceUnavailable), is not a bug but a deferral. Say so in one quiet
    line and return 75, which daily_update.sh's units take as "never began": no alert, nothing
    to commit, retried at the next tick (and the workflows print a ::warning for it). A refused
    file (media_refused) returns 75 too, and is alerted (_say_refused)."""
    try:
        return main(*args)
    except SourceUnavailable as e:
        print(f"deferred, the source is not answering ({e})", file=sys.stderr, flush=True)
        return DEFERRED_RC
    except OSError as e:
        refused = media_refused(e)
        if refused:
            _say_refused(refused)
            return DEFERRED_RC
        if not media_down(e):
            raise
        print(f"deferred, the media disk is not there ({type(e).__name__}: {e})", file=sys.stderr, flush=True)
        return DEFERRED_RC


DEFERRED_RC = 75


def _defer_on_media_missing(prev):
    """A sys.excepthook that ends an uncaught MediaMissing (or media_down), or SourceUnavailable,
    as one quiet line and exit 75, the "never began" of daily_update.sh: no traceback for its
    alert scan to find. A refused file (media_refused) exits 75 too, said as that and alerted.
    Any other exception goes to the hook it replaced."""
    def hook(etype, value, tb):
        if isinstance(value, SourceUnavailable):
            print(f"deferred, the source is not answering ({value})", file=sys.stderr, flush=True)
            try:
                sys.stdout.flush()
            except Exception:
                pass
            os._exit(DEFERRED_RC)
        if isinstance(value, PageWaiting):
            print(f"deferred: {value.strerror} ({value.filename})", file=sys.stderr, flush=True)
            try:
                sys.stdout.flush()
            except Exception:
                pass
            os._exit(DEFERRED_RC)
        if isinstance(value, MediaMissing) or (isinstance(value, OSError) and media_down(value)):
            where = getattr(value, "filename", None) or ROOT
            print(f"deferred: media disk not mounted ({where}) -- {STOP_NOW}", file=sys.stderr, flush=True)
            try:
                sys.stdout.flush()
            except Exception:
                pass
            os._exit(DEFERRED_RC)
        refused = media_refused(value)
        if refused:
            _say_refused(refused)
            try:
                sys.stdout.flush()
            except Exception:
                pass
            os._exit(DEFERRED_RC)
        prev(etype, value, tb)
    hook._media_hook = True
    return hook


if not getattr(sys.excepthook, "_media_hook", False):
    sys.excepthook = _defer_on_media_missing(sys.excepthook)


_os_mkdir = os.mkdir


def _guarded_mkdir(path, *args, **kw):
    # os.makedirs and Path.mkdir both land here: no writer can create a folder under the
    # media root, the root itself included, while the disk is missing.
    if on_media(path):
        require_disk(path)
    return _os_mkdir(path, *args, **kw)


if os.mkdir is not _guarded_mkdir and not getattr(os.mkdir, "_media_guard", False):
    _guarded_mkdir._media_guard = True
    os.mkdir = _guarded_mkdir

# archive.org newspaper scans, <item>/<date>_<issue>/, and the filer's ledger
# (tools/fetch_archive_org_editions.py, tools/file_archive_org_puzzles.py).
ARCHIVE_ORG = page_folder(ROOT / "archive_org_editions")
#: Where the archive ledgers are kept when not beside the scans: this machine's disk (the local config's ledger_root;
#: tools/pc_ledgers.py carries their rows to and from the desktop). None: beside the scans.
LEDGER_DIR = (Path(local_config.path("ledger_root")) / ARCHIVE_ORG.name
              if local_config.get("ledger_root") and not os.environ.get("CT_DOWNLOADS") else None)


#: Under the share's root and the PC's mirror: the desktop's published live Trove filer ledger, and where
#: tools/pc_ledgers.py keeps the mirror's copy here (None without LEDGER_DIR).
TROVE_LIVE = "_manifests/trove-filed.live.jsonl"
TROVE_LIVE_HERE = LEDGER_DIR.parent / TROVE_LIVE if LEDGER_DIR else None


def ledger(name, cache=None):
    """The path of archive ledger (or file kept with them) `name` for a run whose scans are under `cache` (None:
    ARCHIVE_ORG): in LEDGER_DIR for the real archive, else in `cache`."""
    cache = ARCHIVE_ORG if cache is None else Path(cache)
    return (LEDGER_DIR if LEDGER_DIR and cache == ARCHIVE_ORG else _linked_ledgers(cache / name) or cache) / name


def _linked_ledgers(path):
    """This machine's ledger folder when `path` (or its folder) is a link to the media disk's archive, as an overlay under
    CT_DOWNLOADS makes it: 200 MB a pass over the share otherwise, of a copy a day behind. None for any other path. Only
    the links are read, never what they name."""
    if not local_config.get("ledger_root") or not local_config.path("media_root").strip():
        return None
    real = Path(local_config.path("media_root")) / "cryptic-setter-data" / ARCHIVE_ORG.name
    if (path.is_symlink() and path.readlink() == real / path.name
            or path.parent.is_symlink() and path.parent.readlink() == real):
        return Path(local_config.path("ledger_root")) / ARCHIVE_ORG.name
    return None


#: The ledger of the Gale Times pages tools/gale_fetch.py lays out there
#: (file_archive_org_puzzles.GALE): its own, so reading them never waits on
#: the full pass's hold on <ARCHIVE_ORG>/filed.jsonl.
GALE_LEDGER = ledger("filed-gale.jsonl")
# The archive.org filer's reading of each puzzle, for tools/cross_validate.py.
ARCHIVE_ORG_SOURCE = JOBS_ROOT / "archiveorg-source"
# Trove (National Library of Australia) articles, <article id>/, and the
# clue-column crops of each scan (tools/fetch_trove.py).
TROVE = page_folder(ROOT / "trove")
TROVE_CLUES = page_folder(ROOT / "trove-clues")
# Borrowed and public archive.org book text, <identifier>.txt
# (tools/borrow_book_texts.py, tools/acquire_book.py).
IA_BOOKS = page_folder(ROOT / "ia-books")
# A book leaf that reprints a held puzzle: <held id>/<identifier>-<position>.txt.
BOOK_REPRINTS = page_folder(ROOT / "book-reprints")
# tools/acquire_book.py's per-book report and public text layer.
IA_ACQUIRE = page_folder(ROOT / "ia-acquire")
# The standing source-discovery job's ledger (probes.jsonl), found.json, leads.jsonl and saved
# pages (tools/source_discovery.py, tools/source_probes.py). About 16 MB, locked and appended to all
# through a run, so it stays on the local disk and off the media share.
SOURCE_DISCOVERY = Path.home() / ".cache" / "source-discovery"
# YouTube solve-along subtitles, <channel>/subs/*.vtt (tools/ctc_transcripts.py).
YOUTUBE = page_folder(ROOT / "youtube")
FT_PDF = JOBS_ROOT / "ft-pdf"
GENIUS = page_folder(ROOT / "genius")
#: anagrammer.com's dated clue/answer pages, gzipped, <id>/<date>.html.gz, with manifest.jsonl and lists/
#: (tools/fetch_anagrammer.py).
ANAGRAMMER = page_folder(ROOT / "anagrammer")
#: The Cryptonite clue dataset, cryptonite.zip, its jsonl files and the parse of them (tools/file_cryptonite.py).
CRYPTONITE = page_folder(ROOT / "cryptonite")
LISTENER = page_folder(ROOT / "listener")
ANDLIT_AZED = page_folder(ROOT / "andlit-azed")
TELEGRAPH = JOBS_ROOT / "telegraph-source"
TIMES_FEED = JOBS_ROOT / "times-feed"
TIMES_LISTING = JOBS_ROOT / "times-listing"
FIFTEENSQUARED = JOBS_ROOT / "fifteensquared"
TIMESFORTHETIMES = JOBS_ROOT / "timesforthetimes"
GEORGEHO = JOBS_ROOT / "georgeho"
# times-for-the-times' old LiveJournal posts the WordPress blog never got,
# html/<post id>.html, and their parsed.jsonl/grids.jsonl
# (tools/file_livejournal_puzzles.py).
LIVEJOURNAL = page_folder(ROOT / "livejournal")
# The Nation's puzzle pages, html/<slug>.html, and the sitemap's list of them
# (tools/fetch_nation.py).
NATION = page_folder(ROOT / "nation")
# archive.org scans of The Nation 1943-2011 (collection pub_nation) and of the Azed
# reprints in SUNDAY (Digital Library of India): <item>/leaf_NNNN.jpg + djvu.txt, for
# image reading (tools/scan_fetch.py).
NATION_SCANS = page_folder(ROOT / "nation-scans")
AZED_SCANS = page_folder(ROOT / "azed-scans")
# Wayback snapshots of private-eye.co.uk's crossword page, <timestamp>.html,
# and the CDX listing of them (tools/privateeye_wayback.py).
PRIVATE_EYE_WAYBACK = page_folder(ROOT / "privateeye-wayback")
# tools/cross_validate.py's per-source report, <source>.jsonl.
CROSS_VALIDATE = JOBS_ROOT / "cross-validate"
# Blog posts fetched ahead of an annotate run, in blog_post.py's shape
# (tools/blog_prefetch.py).
BLOG_PREFETCH = page_folder(ROOT / "blog-prefetch")

# Paths these folders were downloaded to before ROOT held them, each left a
# symlink to its folder here for a job started on code that still names it.
# migrate() unlinks those symlinks and moves in any real folder found there.
OLD_PATHS = {
    Path.home() / ".cache" / "archive_org_editions": ARCHIVE_ORG,
    Path.home() / ".cache" / "trove": TROVE,
    Path.home() / ".cache" / "trove-clues": TROVE_CLUES,
}


def migrate():
    """Retire OLD_PATHS. Run only with no corpus job alive: tools/corpus_queue.py
    calls it as it launches the pass. Returns what it did, one line each."""
    done = []
    for old, new in OLD_PATHS.items():
        if old.is_symlink():
            old.unlink()
            done.append(f"unlinked {old}")
        elif old.is_dir() and not new.exists():
            new.parent.mkdir(parents=True, exist_ok=True)
            old.rename(new)
            done.append(f"moved {old} to {new}")
        elif old.exists():
            raise SystemExit(f"downloads: both {old} and {new} exist; merge them by hand")
    return done


if __name__ == "__main__":
    if sys.argv[1:] == ["--away"]:     # exit 0 when the share is away (puzzle_worker.sh), 1 when it serves
        sys.exit(0 if away() else 1)
    if sys.argv[1:2] == ["local"]:
        if sys.argv[2:] == ["--clear"]:
            clear_copies()
        else:
            for name in sys.argv[2:]:
                print(local_copy(name), flush=True)
        sys.exit(0)
    print(os.fspath(ROOT))
