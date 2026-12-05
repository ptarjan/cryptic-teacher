"""Memory a queue process holds without needing it (sizings: no words, files or scan keys depend on them;
no module a key reaches imports this one).

give_back_every(): a unit's glibc heap keeps what it freed. A profiled scan (12-05, 1959 Telegraph page)
read RssAnon 622 MB with a malloc_trim(0) taking it to 365 MB at once: the OCR's feature maps and crops
leave holes below live blocks, which M_TRIM_THRESHOLD (top of the heap only) never returns, and a unit
had no trim at all (only the queue's parent did). A daemon thread trims every few seconds, so a unit
holds about what it uses, and the VM (so Windows) gets the rest back.

drop_read_cache(): the plan's child reads every puzzle file (138k files, ~24 KB each: ~3.3 GB a pass)
through Path.read_text; each read leaves its pages in the VM's page cache, which WSL2 never hands back
to Windows by itself (the ceiling controller drops it, "dropped cache", and the units step down).
Inside the child that exits when the plan is done, a read file's pages are dropped at once
(posix_fadvise DONTNEED; clean pages only, so nothing is lost but a later re-read)."""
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
    t = threading.Thread(target=loop, name="malloc-trim", daemon=True)
    t.start()
    _STARTED.append(t)
    return t


def read_dropping(path_read):
    """`path_read` (Path.read_text or read_bytes) wrapped to drop the file's cached pages after the read."""
    def wrapped(self, *args, **kw):
        out = path_read(self, *args, **kw)
        if not os.path.abspath(self).startswith(_TREE):
            return out  # the network drive's files: a second open there is a round trip each
        try:
            fd = os.open(self, os.O_RDONLY)
            try:
                os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
            finally:
                os.close(fd)
        except (OSError, AttributeError):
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
