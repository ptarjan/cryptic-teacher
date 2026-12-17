"""Memory a queue process holds without needing it (sizings: no words, files or scan keys depend on them;
no module a key reaches imports this one).

give_back_every(): a unit's glibc heap keeps what it freed. A profiled scan (12-05, 1959 Telegraph page)
read RssAnon 622 MB with a malloc_trim(0) taking it to 365 MB at once: the OCR's feature maps and crops
leave holes below live blocks, which M_TRIM_THRESHOLD (top of the heap only) never returns, and a unit
had no trim at all (only the queue's parent did). A daemon thread trims every few seconds, so a unit
holds about what it uses, and the VM (so Windows) gets the rest back.

drop_read_cache(): the plan's child reads every puzzle file (138k files, ~24 KB each: ~3.3 GB a pass) and the
cached word files of each edition (CROPS/rapid, on the local disk too) through Path.read_text; each read leaves its pages in the VM's page cache, which WSL2 never hands back
to Windows by itself (the ceiling controller drops it, "dropped cache", and the units step down).
Inside the child that exits when the plan is done, a read file's pages are dropped (posix_fadvise DONTNEED; clean
pages only, so nothing is lost but a later re-read), but not at once: a file is dropped when it falls out of a small
window of the files read last (KEEP_READ_MB). 12-16: a registered reason that parses a 75 KB data file in its due() for
each verdict of each row (cut_pool: `listed()`) had it read ~160 times in 200 rows, and with every read dropping the
file's pages each of those was read from the disk: a plan after a code landing read 11 GB, 8 of it the same few small
files again. A file read again within the window is a cache hit; the window holds the cache at KEEP_READ_MB a process."""
import collections
import ctypes
import os
import threading
import time
from pathlib import Path

#: Seconds between a unit's trims (CT_TRIM_EVERY; 0 or less: off).
TRIM_EVERY = 10.0

_STARTED = []

#: The puzzle tree this code stands in: its files are the 138k the plan reads.
_TREE = str(Path(os.path.abspath(__file__)).parent.parent) + os.sep


def trim():
    """Hand the heaps' free pages back to the OS (glibc malloc_trim); True when it ran."""
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
        return True
    except (OSError, AttributeError):
        return False


#: Bytes a file held open read-only must be for the sweep (drop_open_reads) to drop its cached pages: a whole Gale PDF
#: (hundreds of MB, read through by pypdf for the length of a unit) is, a ledger tail or a log is not.
OPEN_DROP_MIN = 8 << 20


def drop_open_reads():
    """posix_fadvise(DONTNEED) on every big file this process holds open read-only (clean pages only; pages
    a mapping holds stay): a unit reading a 300 MB Gale PDF through a file object moved ~330 MB a minute through the
    VM's page cache (12-05 /proc/<pid>/io), which WSL2 never hands back to Windows by itself, so Windows free memory
    fell by GBs a minute until the ceiling controller dropped the cache. What pypdf reads again is read again."""
    import stat
    try:
        fds = os.listdir("/proc/self/fd")
    except OSError:
        return
    for name in fds:
        try:
            fd = int(name)
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_size < OPEN_DROP_MIN:
                continue
            with open(f"/proc/self/fdinfo/{fd}") as f:
                flags = int(next(l for l in f if l.startswith("flags:")).split()[1], 8)
            if flags & os.O_ACCMODE == os.O_RDONLY:
                os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        except (OSError, ValueError, StopIteration, AttributeError):
            continue


def give_back_every(seconds=None):
    """Start (once per process) the daemon thread that trims every `seconds`; None without glibc or when off."""
    try:
        every = float(os.environ.get("CT_TRIM_EVERY") or TRIM_EVERY) if seconds is None else seconds
    except ValueError:
        every = TRIM_EVERY
    if every <= 0 or _STARTED or not hasattr(ctypes, "CDLL"):
        return None

    def loop():
        while True:
            time.sleep(every)
            trim()
            drop_open_reads()
    t = threading.Thread(target=loop, name="malloc-trim", daemon=True)
    t.start()
    _STARTED.append(t)
    return t


#: Mount types whose files a second open costs a round trip on (network and host-drive mounts): a read there is
#: dropped through its own descriptor or not at all.
_REMOTE_FS = ("cifs", "smb3", "smbfs", "nfs", "nfs4", "9p", "drvfs", "fuse", "fuseblk", "virtiofs")
_REMOTE = []


def remote_prefixes():
    """The mount points of /proc/mounts whose type is in _REMOTE_FS, as 'dir/' prefixes (read once a process)."""
    if not _REMOTE:
        found = []
        try:
            with open("/proc/mounts") as f:
                for line in f:
                    parts = line.split()
                    if len(parts) > 2 and (parts[2] in _REMOTE_FS or parts[2].startswith("fuse")) and parts[1] != "/":
                        found.append(parts[1].replace("\\040", " ").rstrip("/") + "/")
        except OSError:
            pass
        _REMOTE.append(tuple(found))
    return _REMOTE[0]


def local_file(path):
    """Whether `path` is on a local disk (not under a network or host-drive mount)."""
    return not os.path.abspath(path).startswith(remote_prefixes())


def drop_path(path):
    """posix_fadvise(DONTNEED) the cached pages of the file at `path` (clean pages only; False when it could not)."""
    try:
        fd = os.open(path, os.O_RDONLY)
        try:
            os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        finally:
            os.close(fd)
        return True
    except (OSError, AttributeError):
        return False


def drop_files(*patterns):
    """drop_path of every file matching each glob pattern (a plan child's pickles and ledgers, once read in)."""
    import glob
    n = 0
    for pat in patterns:
        for path in glob.glob(os.path.expanduser(str(pat))):
            n += drop_path(path)
    return n


#: Megabytes of the files read last that drop_read_cache leaves in the page cache (CT_KEEP_READ_MB; 0: each file is dropped
#: as soon as it is read, as it was before 12-16), and how many files at most.
KEEP_READ_MB = 32
KEEP_READ_FILES = 4096

#: {path: bytes} of the files read last, oldest first (a read again moves its file to the end); the lock is made again in a
#: forked child (below), which may be forked while another thread holds it.
_RECENT = collections.OrderedDict()
_RECENT_BYTES = [0]
_RECENT_LOCK = [threading.Lock()]


def keep_bytes():
    try:
        return max(0, int(float(os.environ.get("CT_KEEP_READ_MB") or KEEP_READ_MB) * (1 << 20)))
    except ValueError:
        return KEEP_READ_MB << 20


def _forget_recent():
    """In a forked child: its window starts empty (the pages of its parent's are the parent's to drop) and unlocked."""
    _RECENT.clear()
    _RECENT_BYTES[0] = 0
    _RECENT_LOCK[0] = threading.Lock()


if hasattr(os, "register_at_fork"):
    os.register_at_fork(after_in_child=_forget_recent)


def keep_recent(path, size):
    """Note that `path` (`size` bytes) was read: its pages stay cached while it is among the files read last, and the
    files that fall out of the window (more than keep_bytes() or KEEP_READ_FILES of them) are dropped. A file over the
    window by itself is dropped at once."""
    limit = keep_bytes()
    if size > limit:
        with _RECENT_LOCK[0]:
            old = _RECENT.pop(path, None)
            if old is not None:
                _RECENT_BYTES[0] -= old
        drop_path(path)
        return
    out = []
    with _RECENT_LOCK[0]:
        old = _RECENT.pop(path, None)
        if old is not None:
            _RECENT_BYTES[0] -= old
        _RECENT[path] = size
        _RECENT_BYTES[0] += size
        while _RECENT and (_RECENT_BYTES[0] > limit or len(_RECENT) > KEEP_READ_FILES):
            gone, n = _RECENT.popitem(last=False)
            _RECENT_BYTES[0] -= n
            out.append(gone)
    for gone in out:
        drop_path(gone)


def drop_recent():
    """Drop the pages of every file still in the window (a plan child's end); how many."""
    with _RECENT_LOCK[0]:
        gone = list(_RECENT)
        _RECENT.clear()
        _RECENT_BYTES[0] = 0
    return sum(drop_path(p) for p in gone)


def read_dropping(path_read):
    """`path_read` (Path.read_text or read_bytes) wrapped to drop the file's cached pages once it leaves the window of
    the files read last (keep_recent): a local file by a second open of it, a network drive's by none (a second open there
    is a round trip each)."""
    def wrapped(self, *args, **kw):
        out = path_read(self, *args, **kw)
        try:
            path = os.path.abspath(self)
            if path.startswith(_TREE) or local_file(path):
                keep_recent(path, len(out))
        except (OSError, AttributeError, TypeError):
            pass
        return out
    wrapped.__wrapped__ = path_read
    return wrapped


def drop_read_cache():
    """Make every Path.read_text / read_bytes of this process drop the pages it cached (once); for a process
    that reads each file once and exits (the plan's forked child)."""
    if getattr(Path.read_text, "__wrapped__", None) is None:
        Path.read_text = read_dropping(Path.read_text)
        Path.read_bytes = read_dropping(Path.read_bytes)
