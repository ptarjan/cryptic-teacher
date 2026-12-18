#!/usr/bin/env python3
"""The archive.org and Gale editions' read queue: one small unit per edition.

    python3 tools/edition_queue.py run [--paper P ...] [--reread BEFORE] [--seconds N] [--workers N] [--fetch SRC]
    python3 tools/edition_queue.py plan [--paper P ...] [--reread BEFORE] [--fetch SRC]  # what is due; reads nothing
    python3 tools/edition_queue.py unit KIND PAPER REL  # one unit; the queue starts these (CT_EDITION_UNIT)

Each unit is one edition's scan (file_archive_org_puzzles.scan_unit) or one
edition's read and filing (read_unit), run in a process of its own, started
as `python3 tools/edition_queue.py unit ...` (never forked from this one), so
it runs the code its tree holds when it starts, with its own time limit (SCAN_SECONDS, READ_SECONDS) and its
own lock on the edition (scan_queue.source_lock), adding its own ledger row
(scan_queue.append). So one slow edition holds up only its own slot, and no
two units read one edition at once.

What is due comes from file_archive_org_puzzles.plan(), every paper's, made
again every REPLAN seconds on a thread. A paper whose inputs did not move is
its last plan again; one whose ledger a unit's row landed in is its last plan
brought up to date (file_archive_org_puzzles.PaperPlan: only the editions
that row touches are worked out again), and planned whole only at a
process's start and every PLAN_FULL seconds. An edition just laid out (a Gale page Paul saved, an
archive.org fetch: fresh) is found apart from it, every FRESH_POLL seconds
on the dispatch loop, and its scan and read start ahead of everything
planned, so it is read within minutes whatever the planner is doing. Then
the most urgent first (plan's RANKS): Gale pages the fetcher downloaded, then never-read
editions and the re-reads annotation asked for (tools/scan_queue.py), then
the re-reads that can change what was filed (inputs moved, a fix for a
refusal cause), then the whole-corpus ones (a scan-code change, --reread
BEFORE), which start only once nothing more urgent waits in any pool; each
rank the reads predicted to file the most puzzles whole first (fa.likely:
a fix since their last read mends what held them), then the newest edition.
A read waits until the scans it needs (its own, and the SOLUTION_DAYS after
it, where its solution prints) are made; those scans take the read's rank.
A read never starts before its own planned scan has ended done: a read
unit making that scan itself does it at the reads' idle desktop priority
and then reads the whole edition here, not prepared, past READ_SECONDS.
Scans run whole on the desktop (ocr_remote.scan, its CPU) in SCAN_WORKERS
slots, reads in --workers slots (mostly the desktop's CPU: its VLM is idle
most of the time). A scan holds while the next --workers ready reads of
its rank or more urgent are there and none of them needs it: scans run
above the reads there and finish ten times as fast, so unchecked they keep
most of the desktop's cores while the scanned editions' reads queue behind them.

--fetch SOURCE adds a fetcher's units (FETCHERS: archive.org, one edition
each, fetch_archive_org_editions.fetch_unit) in a pool of their own, its
plan() made with the rest every FETCH_REPLAN seconds; what a fetch lands is scanned and read from the
next plan on. A unit is tried once a run: one that runs out of time or fails is left for
the next run. --seconds stops starting units after N seconds and lets those
running finish, then prints "left for the next run" when anything due was
not started, as the batch filers do, so tools/ocr_full_pass.sh runs it in
slices and moves its tree to origin/master between them. With --handoff
FILE a slice does not wait for its units: at --seconds it writes those still
running to FILE and ends, and the next slice, started from the moved tree,
takes them on (counts them in its pools, kills them at their limits, TERMs
them on a stop) while it starts new units at once. --beside runs a
batch filer (the Trove filer) beside the units, again while it says "left
for the next run", each run under its own time limit, so it never waits on
the editions nor they on it. SIGTERM stops starting units, passes the
TERM to each one running and waits up to STOP_GRACE seconds for them.

The queue follows its tree too: when a tools/ module it loaded changes on
disk (tools/durable.sh's DURABLE_RESYNC moves the tree to origin/master while
it runs), it hands its running units to its own new image (--resume, or
--handoff when it has one) and re-execs itself, same pid, same --seconds
end, so no run outlives the code it started on by more than a REPLAN.

SIGHUP reloads the queue (tools/hot_reload.py): no unit starts, the units
running are handed over to the next image (--handoff; without it they get
CT_RELOAD_GRACE seconds, then are TERMed and left deferred) and the run exits
75, which tools/ocr_full_pass.sh takes as "move the tree to origin/master and
start again at once". The queue asks for that itself when a fetch of
origin/master (every CT_RELOAD_POLL, 180s) shows tools/ code changed, not
puzzles, and only in the queue's own code (hot_reload.queue_code: what it
imports at module level, transitively, the scripts it starts and its wrappers;
a change elsewhere in tools/ logs "reload: ignoring N changed files" and
waits for the next relevant one). CT_AUTO_RELOAD=0 opts out.

With CT_YIELD_HOSTS set (space-separated ssh hosts, e.g. "user@host.example";
unset by default) the queue yields to those hosts too, even with OCR_REMOTE
empty (scans and reads OCR here, on a machine Paul also games on): while
desktop_busy.busy says one is busy, nothing but fetches starts, exactly as
with a busy OCR_REMOTE desktop; units already running are left alone, as there.
CT_SCAN_WORKERS (default 1, SCAN_WORKERS) raises the most scans at once; with
it above 1 each scan pins to a core no other scan holds (spread_cpu),
unless OCR_SCAN_CPU names one.
Each process loads all its code as it starts (code_reach.modules: lazy
imports too), under a shared lock on the tree's code (snapshot) that
tools/durable.sh's tree move takes whole, so none pairs modules of two
versions of the tree. A scan or read unit loads only its paper's module
(UNIT_MODULES) and what that may load (load_unit), not the queue's.

With a desktop set (OCR_REMOTE) and not busy, an archive.org or Gale read's
request is made here as its unit starts (prepare: file_archive_org_puzzles.brief,
this process's ledger, scans and corpus already loaded), and its unit is
tools/edition_commit.py's: it loads only its MODULES (under the same lock),
sends the request, waits and commits what the desktop decided; any other
outcome runs the whole unit in its place.
A fetch unit loads only its source's module and that module's MODULES
(FETCH_UNITS; under the same lock), what its fetch_unit reaches.
"""
import argparse
import collections
import contextlib
import ctypes
import datetime
import errno
import faulthandler
import functools
import hashlib
import itertools
import importlib
import importlib.util
import json
import math
import os
import re
import shlex
import signal
import subprocess
import sys
import threading
import concurrent.futures
from concurrent.futures import ThreadPoolExecutor
import time
from pathlib import Path

if sys.argv[1:2] == ["unit"]:
    # A unit's numpy runs one BLAS thread, set before anything imports it: OpenBLAS otherwise
    # spins a thread per core on tiny batches (the per-cell classifier's ~16 cells cost 5-7 s
    # CPU for 0.3 s wall), on a box whose 24 units already fill every core. Results move only at
    # float rounding (~3e-7). RapidOCR's onnxruntime and cv2 are sized apart (ocr_clues.engine_threads).
    for _var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ.setdefault(_var, "1")

TOOLS = Path(__file__).resolve().parent


def snapshot():
    """Hold the tree's code still (a shared flock on <git dir>/code.lock,
    which durable_resync takes alone to move the tree) and return the lock's
    fd, or None outside a git tree. Found held, the tree is moving: wait it
    out and re-exec, since what this process read already may be the old."""
    import fcntl
    try:
        path = subprocess.run(["git", "-C", str(TOOLS), "rev-parse", "--path-format=absolute", "--git-path",
                               "code.lock"], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except BlockingIOError:
        fcntl.flock(fd, fcntl.LOCK_SH)
        os.execv(sys.executable, [sys.executable, *sys.argv])
    return fd


def unit_title(unit):
    """A unit's command line in ps: its kind, paper (or fetch source) and
    edition, article or file, not the queue's."""
    return f"edition_queue.py unit {unit['kind']} {unit['paper']} {unit['rel']}"


#: The address space (MB) each unit may hold (RLIMIT_AS, inherited by its
#: tesseract and other children): a unit at ~360 MB, a runaway one (the
#: 363 MP Gale page of 2013-12-17, 11.8 GB) fails itself with a MemoryError
#: (unit_status: a failure naming the ceiling) instead of starving the host.
UNIT_MEMORY_MB = int(os.environ.get("CT_UNIT_MEMORY_MB") or 6144)

#: The memory (MB) each unit may really take (RLIMIT_DATA: its private writable memory). Address space counts what
#: onnxruntime only reserves, so the launcher had to raise that cap to 16 GB, and 12-15 a Sunday Times read grew to
#: 6.5-10 GB under it and was killed by the kernel three times with no word of where. Units hold 0.6-1.1 GB of it.
UNIT_DATA_MB = int(os.environ.get("CT_UNIT_DATA_MB") or 6144)


def cap_memory(mb=None):
    """In the unit's own process: hold it to `mb` MB of address space (UNIT_MEMORY_MB) and of private memory
    (UNIT_DATA_MB), hard, so it cannot raise them again."""
    import resource
    for limit, most in ((resource.RLIMIT_AS, UNIT_MEMORY_MB), (resource.RLIMIT_DATA, UNIT_DATA_MB)):
        n = (mb or most) << 20
        _, hard = resource.getrlimit(limit)
        n = n if hard == resource.RLIM_INFINITY else min(n, hard)
        resource.setrlimit(limit, (n, n))


def memory_failure(unit, e):
    """The failure a unit's MemoryError is logged as: the ceiling named."""
    import scan_queue
    why = MemoryError(f"{unit['kind']} {unit['rel']} hit its memory ceiling "
                      f"({UNIT_MEMORY_MB} MB address space, RLIMIT_AS; {UNIT_DATA_MB} MB its own, RLIMIT_DATA): {e}")
    why.__cause__ = e
    return scan_queue.failure((unit["rel"],), why)


def titled():
    """Whether units can name themselves (setproctitle is installed)."""
    return importlib.util.find_spec("setproctitle") is not None


def vlm_deferral(e):
    """The log words for a unit deferred by VLM error `e`: its asks spooled, or the VLM down."""
    import vlm_reader
    if vlm_reader.cause() == "spooled":
        return f"deferred, {len(vlm_reader.spooled_by(os.getpid()))} VLM asks spooled"
    if vlm_reader.cause() == "spool full":
        return "deferred: VLM spool full"
    return f"deferred, the VLM is down ({e})"


def unit_status(unit, run):
    """In the unit's own process: name it after `unit`, run() it and return
    its exit status (EXITS; 1 for an error, logged; "deferred" when its
    desktop reads met a busy desktop and it defers, ocr_remote.DEFER; "lost"
    when the desktop stopped answering them, ocr_remote.DesktopLost)."""
    import edition_commit
    import ocr_remote
    import scan_queue
    if titled():
        import setproctitle
        setproctitle.setproctitle(unit_title(unit))
    # SIGUSR2 prints every thread's stack to the unit's log: a unit grown past its memory says where
    # it is (py-spy may not attach here).
    faulthandler.register(signal.SIGUSR2, file=2, all_threads=True)
    try:
        return edition_commit.EXITS.get(run(), 1)
    except ocr_remote.DesktopLost as e:
        print(f"{unit['kind']} {unit['rel']}: deferred, the desktop was lost ({e})", file=sys.stderr, flush=True)
        return edition_commit.EXITS["lost"]
    except ocr_remote.DesktopBusy as e:
        print(f"{unit['kind']} {unit['rel']}: deferred, the desktop is busy ({e})", file=sys.stderr, flush=True)
        return edition_commit.EXITS["deferred"]
    except MemoryError as e:  # past UNIT_MEMORY_MB: a failure, its cause named
        memory_failure(unit, e)
        return 1
    except Exception as e:  # any raise: the unit's end is its exit status, logged
        if scan_queue.vlm_down(e):
            print(f"{unit['kind']} {unit['rel']}: {vlm_deferral(e)}", file=sys.stderr, flush=True)
            return edition_commit.EXITS["vlm"]
        if media_deferral(unit, e):
            return edition_commit.EXITS["media"]
        scan_queue.failure((unit["rel"],), e)
        return 1


def yield_dir():
    """Where a unit process leaves what it found for the queue (one JSON file per pid), under HOME."""
    return Path(os.environ.get("HOME") or "/tmp") / ".cache" / "corpus_queue" / "unit_yield"


_YIELD_LINE = re.compile(r"^\d\d:\d\d:\d\d (scanned|read) (.+?): (.*)$")


class YieldTee:
    """In the unit's own process: stderr passed through as it was, its "scanned REL: N puzzle(s)" and
    "read REL: ..." lines also tallied (puzzles found, pages that filed), and left in yield_dir() at exit
    for the queue's band tracker (BandYield). A line it cannot read counts as nothing."""

    def __init__(self, inner):
        self.inner, self.buf = inner, ""
        self.puzzles = self.filed = self.seen = self.whole = self.new = 0

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def write(self, s):
        n = self.inner.write(s)
        self.buf += s
        *lines, self.buf = self.buf.split("\n")
        for line in lines:
            self.tally(line)
        return n

    def tally(self, line):
        m = _YIELD_LINE.match(line)
        if not m:
            self.tally_verdict(line)
            return
        kind, _, rest = m.groups()
        if kind == "scanned":
            k = re.match(r"(\d+) puzzle\(s\)", rest)
            if k:
                self.seen += 1
                self.puzzles += int(k.group(1))
        else:
            self.seen += 1
            if not rest.startswith("nothing filed"):
                self.puzzles += 1  # a verdict per puzzle found, filed or refused
            if " wrote " in rest:
                self.filed += 1
                if "unfiled" not in rest:
                    self.whole += 1
                self.new += rest.count(" (new)")  # puzzles answered whole for the first time

    def tally_verdict(self, line):
        """A page verdict printed as one JSON row (the Gale side readers: Jumbo, TLS, Mephisto). Uncounted, the
        hours those reads took never reached ClassYield (12-03: 4 rows of ~160 Jumbo reads in 6 h)."""
        if not line.startswith('{"file"'):
            return
        try:
            row = json.loads(line)
        except ValueError:
            return
        self.seen += 1
        self.puzzles += not (row.get("refused") or row.get("failed"))
        if row.get("wrote"):
            self.filed += 1
            self.whole += bool(row.get("whole"))
            # newWhole: no file before (scan_queue.file_puzzle); a verdict without it (a reader that does not file
            # through there) stands as whole.
            self.new += bool(row.get("newWhole", row.get("whole")))

    def save(self):
        if not self.seen:
            return
        try:
            d = yield_dir()
            d.mkdir(parents=True, exist_ok=True)
            tmp = d / f"{os.getpid()}.part"
            tmp.write_text(json.dumps({"puzzles": self.puzzles, "filed": self.filed, "whole": self.whole, "new": self.new}))
            tmp.replace(d / f"{os.getpid()}.json")
        except OSError:
            pass


def watch_yield():
    """In the unit's own process: tally its stderr and stdout (YieldTee) and leave the tally at exit."""
    import atexit
    tee = YieldTee(sys.stderr)
    sys.stderr = tee
    out = YieldTee(sys.stdout)  # the side readers print their verdicts on stdout: one tally for both
    out.tally = tee.tally
    sys.stdout = out
    atexit.register(tee.save)


def media_deferral(unit, e):
    """In the unit's own process: whether error `e` is the media share not answering
    (downloads.media_down); then say the unit ends deferred, retried once it answers."""
    import downloads
    if not downloads.media_down(e):
        return False
    print(f"{unit['kind']} {unit['rel']}: deferred, the media share is down ({type(e).__name__}: {e})",
          file=sys.stderr, flush=True)
    return True


#: Each fetch source's module and how its unit runs there. A fetch unit
#: loads only that module and its MODULES (what its fetch_unit reaches), not
#: the queue's filers: it is network work, started 30-70 times a minute.
FETCH_UNITS = {"archive.org": ("fetch_archive_org_editions", lambda m, u: m.fetch_unit(m.downloads.ARCHIVE_ORG, u)),
               "trove": ("fetch_trove", lambda m, u: m.fetch_unit(u)),
               "nation": ("fetch_nation_scans", lambda m, u: m.fetch_unit(u))}


def load_fetcher(source):
    """Import fetch `source`'s module, its MODULES and what unit_status
    uses (a fetch unit's start, under the code lock); return the module."""
    module = importlib.import_module(FETCH_UNITS[source][0])
    for name in (*module.MODULES, "downloads", "edition_commit", "scan_queue"):
        importlib.import_module(name)
    return module


#: Each paper's module, whose read_unit (and scan_unit) its units run;
#: any other paper's is UNIT_MODULES[None], the archive.org and Gale filer.
UNIT_MODULES = {"trove": "file_trove_puzzles", "listener": "gale_listener", None: "file_archive_org_puzzles"}


def unit_module(paper):
    return importlib.import_module(UNIT_MODULES.get(paper, UNIT_MODULES[None]))


#: Scans at once: exactly one. A scan is CPU-bound OCR (on this host when the
#: desktop is off, and Gale pages always), and OCR runs as ONE process pinned
#: to one core at nice 19 (env OCR_SCAN_CPU, pin_scan); ten at once held this host's
#: load at 30+ on 6 cores. dispatch() caps any --scan-workers at this, or at
#: env CT_SCAN_WORKERS (scan_cap) when that is higher. (Above pin_scan: a unit
#: process runs it before the rest of this module is defined.)
SCAN_WORKERS = 1


def scan_cap():
    """The most scans at once: SCAN_WORKERS, or env CT_SCAN_WORKERS when it is a
    whole number above that (anything else is ignored)."""
    try:
        return max(SCAN_WORKERS, int(os.environ.get("CT_SCAN_WORKERS", "")))
    except ValueError:
        return SCAN_WORKERS


SCAN_CPU_LOCKS = []  # open lock files of the cores this process holds (kept for its life)


def spread_cpu(cpus):
    """The core for a scan when CT_SCAN_WORKERS allows several at once: the
    last one no other scan holds (an flock on a file per core in the temp
    dir, held while this process lives), else one by pid."""
    import fcntl
    import tempfile
    for cpu in reversed(cpus):
        fd = os.open(os.path.join(tempfile.gettempdir(), f"ct_scan_cpu_{cpu}.lock"), os.O_CREAT | os.O_RDWR, 0o666)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            continue
        SCAN_CPU_LOCKS.append(fd)
        return cpu
    return cpus[os.getpid() % len(cpus)]


def pin_scan():
    """The standing OCR rule in the scan's own process: one core (SCAN_CPU,
    the last by default; with CT_SCAN_WORKERS above 1 and no OCR_SCAN_CPU, a
    core of its own, spread_cpu), nice 19, one thread (OMP_NUM_THREADS, OCR_THREADS)."""
    os.environ["OMP_NUM_THREADS"] = os.environ["OCR_THREADS"] = "1"
    try:
        cpus = sorted(os.sched_getaffinity(0))
        # The pinned scan's extra recogniser threads (ocr_parallel tokens) run off its core: the box's cores are counted
        # as before the pin, and a thread holding a token takes a core no scan is pinned to (ocr_parallel.wide).
        import ocr_parallel
        ocr_parallel.set_cpus(cpus)
        if scan_cap() > 1 and "OCR_SCAN_CPU" not in os.environ:
            cpu = spread_cpu(cpus)
        else:
            cpu = cpus[int(os.environ.get("OCR_SCAN_CPU", "-1"))]
        os.sched_setaffinity(0, {cpu})
        os.nice(19)
    except (AttributeError, IndexError, OSError):
        pass  # no affinity here (macOS): nice and one thread still hold


def shed_ledgers():
    """In a read unit's own process, once it has worked out what it reads (fa.read_unit's `shed`): drop the
    folds of the paper's and its sister's ledgers and of the edition manifest (dir_cache.appended's, loaded
    again by whoever asks next) and the memo that pins their rows, and hand the freed pages back to the OS.
    12-02: a Gale read unit held 658 MB at its first page, ~590 MB of it this, for the whole of a 20-30 min
    read; eight units at the ceiling. CT_UNIT_SHED=0 keeps them."""
    if os.environ.get("CT_UNIT_SHED", "1") in ("", "0"):
        return
    import gc
    import dir_cache
    m = sys.modules.get("file_archive_org_puzzles")
    dir_cache._READ.clear()
    # _SISTER_DIRS and _PAPER_OF: their Path keys hold each sister row's edition name, one string on every page.
    for name in ("_SISTER_ROWS", "_SISTER_LINKS", "_LINKED", "_SISTER_DIRS", "_PAPER_OF"):
        memo = getattr(m, name, None)
        if isinstance(memo, dict):
            memo.clear()
    gc.collect()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass


def shed_parent(freeze=False):
    """In the queue's parent around a plan fork: drop dir_cache's folded ledger accs (_READ: one acc per
    ledger per brief-pool thread, ~360 MB resident, refolded from the kept folds by the next brief or read)
    and the sister-row memos, trim the heap, and with `freeze` gc.freeze() so the plan child's collections
    do not touch the inherited heap's pages (its copy-on-write copy stays shared); the call after the plan lands
    unfreezes. CT_PARENT_SHED=0 keeps all."""
    if _PLAN_CHILD[0] or os.environ.get("CT_PARENT_SHED", "1") in ("", "0"):
        return
    import gc
    dir_cache._READ.clear()
    m = sys.modules.get("file_archive_org_puzzles")
    for name in ("_SISTER_ROWS", "_SISTER_LINKS", "_LINKED", "_SISTER_DIRS", "_PAPER_OF"):
        memo = getattr(m, name, None)
        if isinstance(memo, dict):
            memo.clear()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass
    if freeze:
        gc.freeze()
    else:
        gc.unfreeze()  # the parent's frozen heap rejoins collection once the child has it (no leak per plan)


#: Resident MB of the parent above which a brief thread drops the folds it made (prepare_shed).
BRIEF_SHED_MB = int(os.environ.get("CT_BRIEF_SHED_MB", "400"))


def rss_mb():
    try:
        with open("/proc/self/statm") as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") // (1 << 20)
    except (OSError, ValueError, IndexError):
        return 0


def prepare_shed(unit, cache, puzzles, reread):
    """prepare(), then on this brief-pool thread drop the ledger folds it left (dir_cache._READ, one acc per
    ledger per thread: ~360 MB across the three threads) and the sister memos once the parent is past
    BRIEF_SHED_MB resident. shed_parent clears them at a plan fork, but the briefs made during the plan (and
    the dispatch loop's, until the plan lands) refolded them: the parent sat at ~900 MB for the whole plan
    against ~220 MB right after the shed. The next brief of the thread folds again from the kept folds.
    CT_PARENT_SHED=0 keeps all."""
    try:
        return prepare(unit, cache, puzzles, reread)
    finally:
        if os.environ.get("CT_PARENT_SHED", "1") not in ("", "0") and rss_mb() > BRIEF_SHED_MB:
            dir_cache.drop_thread()
            m = sys.modules.get("file_archive_org_puzzles")
            for name in ("_SISTER_ROWS", "_SISTER_LINKS", "_LINKED", "_SISTER_DIRS", "_PAPER_OF"):
                memo = getattr(m, name, None)
                if isinstance(memo, dict):
                    memo.clear()
            try:
                ctypes.CDLL("libc.so.6").malloc_trim(0)
            except (OSError, AttributeError):
                pass


def run_unit(unit, cache, puzzles, reread):
    """In the unit's process: its outcome (EXITS). A scan's desktop
    sessions run above the reads' (ocr_remote.PRIORITIES): a read waits on
    the scans its solution needs, so a starved scan holds up reads too."""
    if unit["kind"] == "scan":
        os.environ["OCR_REMOTE_PRIORITY"] = "scan"
        pin_scan()
    m = unit_module(unit["paper"])
    if unit["paper"] == "trove":
        return m.read_unit(unit["rel"], puzzles=None, reread=reread, force=unit.get("force"))
    if unit["paper"] == "listener":
        import gale_jumbo_read as jumbo  # a unit process exits before the queue's own imports
        import gale_tls_read as tls
        import gale_mephisto_read as mephisto
        if unit["rel"].startswith("rejoin:"):  # file_gale_listener.REJOIN_PREFIX
            import file_gale_listener
            return file_gale_listener.rejoin_unit(unit["rel"])
        if unit["rel"].startswith(mephisto.PREFIX):
            return mephisto.read_unit(unit["rel"])
        if unit["rel"].startswith(jumbo.PREFIX):
            return jumbo.read_unit(unit["rel"])
        if unit["rel"].startswith(tls.BACK_PREFIX):
            return tls.read_back_unit(unit["rel"])
        if unit["rel"].startswith(tls.PREFIX):
            return tls.read_unit(unit["rel"])
        return m.read_unit(unit["rel"])
    paper = m.FILERS[unit["paper"]]
    if unit["kind"] == "scan":
        # A solution host is wanted for the solutions it prints: its solution bands alone are read.
        # (A unit process never imports fa: it exits before the queue's own imports.)
        return m.scan_unit(paper, unit["rel"], cache, host=unit.get("reason") in getattr(m, "HOST_REASONS", ()),
                           shed=shed_ledgers)
    return m.read_unit(paper, unit["rel"], cache, puzzles=puzzles, reread=reread, force=unit.get("force"),
                       also=unit.get("batch") or (), shed=shed_ledgers)


#: A unit ends itself at SELF_KILL_FACTOR x the limit its queue kills it at (spec["limit"]), the queue's own
#: kill coming first: the queue is busy planning, or gone (12-01: seven units ran 1h45-2h30 unsupervised).
SELF_KILL_FACTOR = 1.25


def self_deadline(limit):
    """In a unit's process: end it with SIGXCPU (the queue's reap notes that as an overrun) once it has run
    SELF_KILL_FACTOR x `limit` s of wall time (a watchdog thread; no CPU limit: OCR threads burn CPU several
    times faster than the wall clock). No parent-death
    signal: units outlive a queue's re-exec and are adopted by the next."""
    if not limit:
        return
    end = math.ceil(limit * SELF_KILL_FACTOR)

    def watch():
        time.sleep(end)
        os.kill(os.getpid(), signal.SIGXCPU)
        time.sleep(30)
        os.kill(os.getpid(), signal.SIGKILL)
    threading.Thread(target=watch, daemon=True).start()


def unit_main(spec):
    """In the unit's own process: run `spec` (CT_EDITION_UNIT: the unit and
    the queue's cache, puzzles and reread) and return its exit status
    (EXITS; 1 for an error, logged)."""
    import scan_queue
    self_deadline(spec.get("limit"))
    unit = spec["unit"]
    return unit_status(unit, lambda: run_unit(unit, Path(spec["cache"]), spec["puzzles"] and Path(spec["puzzles"]),
                                              scan_queue.when(spec["reread"])))


def load_reach(names, reach):
    """Import `names`, tools/ modules. One whose third-party package is not
    installed here (fetch_ia_book's requests) is skipped: the path that
    needs it fails when taken, not every start. A missing module of
    `reach` (the tree's) raises."""
    for name in sorted(names):
        try:
            importlib.import_module(name)
        except ModuleNotFoundError as err:
            if (err.name or "").partition(".")[0] in reach:
                raise


def load_unit(paper):
    """Import a scan or read unit of `paper`'s module, every tools/ module
    it may load (code_reach.modules: lazy imports too) and what unit_main
    uses: the unit's start, under the code lock. Not the queue's own
    modules (the other papers' filers, the fetchers)."""
    import code_reach
    reach = code_reach.modules(UNIT_MODULES.get(paper, UNIT_MODULES[None]))
    load_reach(reach | {"downloads", "edition_commit", "ocr_remote", "scan_queue"}, reach)


_snapshot = snapshot() if __name__ == "__main__" else None
_spec = json.loads(os.environ.get("CT_EDITION_UNIT") or "{}") if sys.argv[1:2] == ["unit"] else {}
if _spec.get("unit"):
    cap_memory()
    import mem_frugal
    mem_frugal.give_back_every()  # a unit's freed heap went back to the OS only when it ended
    # The recogniser's batches side by side on idle cores (a sizing, left out of the code keys: only a unit calls it).
    import ocr_parallel
    ocr_parallel.hook()
    if _spec["unit"].get("kind") in ("scan", "read"):
        watch_yield()
if _spec.get("unit", {}).get("kind") == "fetch":
    _fetcher = load_fetcher(_spec["unit"]["paper"])
    if _snapshot is not None:
        os.close(_snapshot)
    sys.exit(unit_status(_spec["unit"], lambda: FETCH_UNITS[_spec["unit"]["paper"]][1](_fetcher, _spec["unit"])))
if _snapshot is not None and _spec.get("brief"):
    # A read the queue prepared: its unit loads only what it commits with.
    import edition_commit
    edition_commit.load()
    os.close(_snapshot)
    try:
        import setproctitle
        setproctitle.setproctitle(f"edition_queue.py unit read {_spec['unit']['paper']} {_spec['unit']['rel']} (desktop)")
    except ImportError:
        pass
    import ocr_remote
    try:
        sys.exit(edition_commit.main(_spec))
    except ocr_remote.DesktopLost:
        sys.exit(edition_commit.EXITS["lost"])
    except ocr_remote.DesktopBusy:
        sys.exit(edition_commit.EXITS["deferred"])
    except MemoryError as e:
        memory_failure(_spec["unit"], e)
        sys.exit(1)
    except Exception as e:  # any raise: the unit's end is its exit status, logged
        import scan_queue
        if scan_queue.vlm_down(e):
            print(f"read {_spec['unit']['rel']}: {vlm_deferral(e)}", file=sys.stderr, flush=True)
            sys.exit(edition_commit.EXITS["vlm"])
        if media_deferral(_spec["unit"], e):
            sys.exit(edition_commit.EXITS["media"])
        scan_queue.failure((_spec["unit"]["rel"],), e)
        sys.exit(1)
if _spec.get("unit", {}).get("kind") in ("scan", "read"):
    load_unit(_spec["unit"]["paper"])
    # trove_solution_ocr.framings() kept by its picture (a sizing: no key moves, the answers are the same).
    import framing_memo
    framing_memo.install()
    # RapidOCR's detectors' answers kept by their input (a sizing: the same input, the same answer).
    import ort_memo
    ort_memo.install()
    # The solution grid's recogniser reads made side by side on idle cores (a sizing: each read is the same function of the
    # same input, so the same words; ocr_parallel's tokens, CT_OCR_PARALLEL=0 off).
    import grid_parallel
    grid_parallel.install()
    # trove_solution_ocr.straightened()'s 82 shear scores made side by side on idle cores (a sizing: each score is a function of
    # the picture and one step, the first maximum wins as in the serial loop, so the same shears; ocr_parallel's tokens).
    import shear_parallel
    shear_parallel.install()
    if _snapshot is not None:
        os.close(_snapshot)
    # Where the unit's main thread spends its wall time, one line to corpus_queue/unit_profile.jsonl when it ends (a sampler
    # thread; errors swallowed; CT_UNIT_PROFILE=0 off). A zygote-forked unit leaves by os._exit, which skips atexit: finish()
    # is called here, on every way out (returns, defers, errors, sys.exit).
    import unit_profile
    unit_profile.start(_spec["unit"])
    _status = None
    try:
        _status = unit_main(_spec)
    except SystemExit as _e:
        _status = _e.code
        raise
    finally:
        unit_profile.finish(_status)
    sys.exit(_status)
# The queue's own modules: imported only past the unit dispatch above, so a
# unit's process never loads them.
import ask_log_fold
import unit_value
import code_reach
import cryptic_epoch
import dir_cache
import edition_commit
import fetch_archive_org_editions as fetch_ao
import fetch_nation_scans
import fetch_trove
import fix_reasons
import laptop_hold
import file_archive_org_puzzles as fa


def _memo_text(fn):
    """`fn` with its str arguments' answers kept. fa.paper_of(row["edition"]) re-parses a Path per call: hundreds of
    registered reasons ask it of every ledger row, tens of millions of Path parses a Gale plan (10efdec221a's
    profile: ~half the plan). Rebound here, not edited in fa, so no scan key (code_reach) moves; a Path or other
    argument goes to `fn` as before and the answers are the same."""
    kept = {}

    def memoed(d):
        if type(d) is str:
            hit = kept.get(d)
            if hit is None:
                hit = kept[d] = fn(d)
            return hit
        return fn(d)
    memoed.__doc__ = fn.__doc__
    return memoed


if not getattr(fa.paper_of, "memoed_text", False):
    fa.paper_of = _memo_text(fa.paper_of)
    fa.paper_of.memoed_text = True
import file_trove_puzzles as ftp
import gale_jumbo_read
import gale_mephisto_read
import gale_tls_read
import first_reads
import reason_changes
import reason_trials
import gale_listener
import hot_reload
import media_manifest
import mem_gate
import ocr_remote
import plan_fast
import plan_fork
import plan_listing
import plan_parallel
import plan_saved
import plan_stages
import plan_verdicts
import refetch_purge
import scan_queue
import solution_serving
import vlm_reader

# vlm_asks.log read once, then by its appended lines (a plan pass parsed it whole ~45 times, ~900 MB).
ask_log_fold.install(fa)
# The planner's code identity (plan_saved.reach_identity: what fa.plan reaches and the reasons) and the files' one the first-read
# tallies are kept under (plan_saved.code_files), as this process loaded them, before a later pull moves the files.
plan_saved.identity()
plan_saved.tally_identity()
plan_verdicts.identity()  # the verdicts' code, as this process loaded it: each paper's plan child inherits the answer
print(f"plan code identity: {plan_saved.mode() or 'not worked out'}", flush=True)

#: Modules the queue process reaches only through lazy imports of the blog filers' paths (clues_only's
#: _blog_build, ft_puzzles, ...) and never runs: it starts units, it reads no blog post. Loaded, they were in
#: queue_closure, so each push touching them reloaded the queue (a replan, 55-175 s) for nothing. The units
#: that do use them are their own processes, which load their own reach (load_unit).
#: (Named inside never_loaded, not in a module-level constant: hot_reload._needs reads a module-level
#: string as a module the file loads, which would put them in the static closure.)
def never_loaded(reach, tools=None):
    """The modules of `reach` the queue process does not load: file_blog_puzzles, parse_timesforthetimes
    and each module outside the queue's own static closure (hot_reload.queue_code) that imports one at
    module level, so loading it would load them again."""
    tools = TOOLS if tools is None else Path(tools)
    names = {p.name for p in tools.iterdir() if p.suffix == ".py"}
    static = {Path(p).stem for p in hot_reload.queue_code(tools)}
    skip = {"file_blog_puzzles", "parse_timesforthetimes"}
    while True:
        more = {m for m in reach if m not in skip and m not in static
                and {Path(n).stem for n in hot_reload._needs(tools, f"{m}.py", names)} & skip}
        if not more:
            return skip & set(reach)
        skip |= more


if _snapshot is not None:
    _reach = code_reach.modules("edition_queue")
    load_reach(_reach - {"edition_queue"} - never_loaded(_reach), _reach)
    os.close(_snapshot)

#: The papers in the order a rank's units are taken; "trove" is the
#: Canberra Times articles (tools/file_trove_puzzles.py), read in a pool of
#: their own (TROVE_WORKERS) beside the editions', and "listener" the
#: Listener pages tools/gale_fetch.py downloads (tools/gale_listener.py), LISTENER_WORKERS
#: at once (this host's Tesseract, no VLM) within LISTENER_SECONDS.
PAPERS = ["gale", "listener", "times", "telegraph", "guardian", "ft",
          "galeindependent", "galesundaytimes", "galetls", "galesundaytelegraph", "galeindysunday", "trove",
          "nationmag"]
#: The papers whose units run behind every other paper's, scans and reads alike (behind_last): the Nation's page
#: scans, laid out by the "nation" fetch source, are read in what the front of the plan cannot use. Their never-read
#: pages are scouted like any paper's (first_reads: behind_last runs first, so the scouts stand ahead of the rest).
LAST_PAPERS = ("nationmag",)
#: Reads at once: mostly waits on the desktop (mem_gate and desktop_room
#: hold the rest back when either host is short of memory).
WORKERS = 25
TROVE_WORKERS = 6
#: Paul 10-23: the Listener ahead of FT's never-read pages. ~2,950 unread pages (Gale 1930-91, on the
#: media disk since 10-20); each unit is one page's local OCR, no VLM, so they share the unit ceiling
#: (mem_gate's controller: Windows' free RAM) with the reads but take no GPU turn. Measured on the
#: desktop 10-23 (4 at once): 0.3-0.75 GB RSS and ~1 core each, 17-19 min a page (half its read, half
#: filing: its neighbours' grids, each page's found once). 8 is a bound: the idle-core gate
#: (local_cpu) and the unit ceiling hold them back first.
LISTENER_WORKERS = int(os.environ.get("CT_LISTENER_WORKERS") or 8)
#: Paul 10-24: "Remember times is the most important". While a CT_NEWEST_FIRST paper's (the Times')
#: read or scan is due or running, the Listener pool shrinks to this many units, so its ~17-min
#: local-OCR pages (8 of a 16 ceiling) don't hold the slots Times reads and scans want.
LISTENER_BESIDE_TIMES = int(os.environ.get("CT_LISTENER_BESIDE_TIMES") or 2)
LISTENER_SECONDS = 1800
#: The core a scan unit pins itself to (-1: the host's last), OCR's one core.
SCAN_CPU = "OCR_SCAN_CPU"
#: A unit still running this long is killed and left for the next run.
def seconds_from_env(name, default):
    """Seconds from the environment variable `name`, or `default` when unset, not a number, or not above 0."""
    try:
        got = float(os.environ.get(name) or default)
    except ValueError:
        return default
    return got if got > 0 else default


#: CT_SCAN_SECONDS / CT_READ_SECONDS raise them: a read waits its turn on the one-slot VLM
#: (~7.6 requests a minute across every unit), so with many reads at once 1200s kills
#: reads that are only waiting; their cached replies (vlm_reader.ask_png) survive the kill.
SCAN_SECONDS = seconds_from_env("CT_SCAN_SECONDS", 1200)
READ_SECONDS = seconds_from_env("CT_READ_SECONDS", 1200)
#: Reads allowed to wait for the VLM at once (env CT_VLM_WAITING, default 4: the
#: slot, its pipeline and one more): at ~7 asks a puzzle the one-slot VLM finishes
#: ~1 read a minute, so ~30 started reads sat ~30 min each in its lock holding
#: ~0.5 GB apiece, past the read limit, and lost on every restart. While this many
#: processes have an ask under way (vlm_reader.waiting_now, not the queue's own drainer) no read starts
#: (spool off; spool on: see vlm_spool_max); reads OCR
#: settles without an ask never wait, so they still flow at CPU speed.
def vlm_waiting_cap():
    try:
        return max(1, int(os.environ.get("CT_VLM_WAITING", "4")))
    except ValueError:
        return 4


#: Spooled asks (vlm_reader.spooled) at which no read starts (env CT_VLM_SPOOL_MAX): at ~6.7 asks
#: a minute 200 are half an hour of the VLM's work, and each read begun past that only waits.
#: A number in ~/.cache/corpus_queue/vlm_spool_max (env CT_VLM_SPOOL_MAX_FILE) beats the env, so
#: the depth is tunable live: a deep spool adds no throughput, it only delays new code's asks.
#: Defined in vlm_reader (a read past it spools nothing and ends deferred: "spool full"); one
#: source for the reader and the queue.
def vlm_spool_max():
    return vlm_reader.vlm_spool_max()


#: Seconds the drainer may send nothing while asks are spooled before it logs why (then once as
#: often while that lasts): 10-28 23:20 and 10-29 01:14 it sent nothing for minutes, and the log said not why.
DRAINER_STALL = 120
#: How often (seconds) the drainer queues again the claims no live process is asking
#: (vlm_reader.requeue_claimed): a hand drainer killed mid-ask, an image before a re-exec.
DRAINER_SWEEP = 60
#: Seconds an idle drainer thread waits before it looks again.
DRAINER_IDLE = 5
#: The drainer's shared state: when it last sent an ask (or had none to send), last logged a
#: stall, last swept the claims, and the errors it logged (each once).
_DRAIN = {"sent": float("-inf"), "logged": float("-inf"), "swept": float("-inf"), "errors": set()}
_DRAIN_LOCK = threading.Lock()
_START_LOCK = threading.Lock()


def drainer_stalled(n, why, now=None):
    """Log, at most every DRAINER_STALL seconds, that `n` asks are spooled and the drainer has sent
    none for DRAINER_STALL seconds, and `why`."""
    now = time.monotonic() if now is None else now
    with _DRAIN_LOCK:
        idle = now - _DRAIN["sent"]
        if idle < DRAINER_STALL or now - _DRAIN["logged"] < DRAINER_STALL:
            return False
        _DRAIN["logged"] = now
    log(f"vlm drainer: {n} spooled, nothing sent for {idle:.0f} s, because {why}")
    return True


def drain_step():
    """One look of a drainer thread: sweep stale claims (every DRAINER_SWEEP s), then ask the oldest
    spooled ask when the VLM is up. Whether it sent one (the thread looks again at once)."""
    now = time.monotonic()
    with _DRAIN_LOCK:
        sweep = now - _DRAIN["swept"] >= DRAINER_SWEEP
        if sweep:
            _DRAIN["swept"] = now
    if sweep:
        n = vlm_reader.requeue_claimed(start=False)
        if n:
            log(f"vlm drainer: {n} claimed ask(s) no live drainer was asking queued again")
    queued = vlm_reader.spooled()
    if not queued:
        with _DRAIN_LOCK:
            _DRAIN["sent"] = now  # nothing to send is no stall
        return False
    if not vlm_up():
        drainer_stalled(len(queued), f"the VLM is down ({vlm_reader.cause() or 'not answering'}; "
                                     f"vlm_reader.up asks again every {vlm_reader.UP_EVERY} s)")
        return False
    if vlm_reader.drain_one():
        with _DRAIN_LOCK:
            _DRAIN["sent"] = time.monotonic()
        return True
    drainer_stalled(len(queued), vlm_reader.MISS[0] or "drain_one sent nothing")
    return False


def vlm_drainer(stop, threads):
    """The VLM stage: one thread per ask in flight (vlm_reader.slots() + PIPELINE) takes the
    oldest spooled ask (vlm_reader.drain_one), asks the server and caches the answer, so no
    read blocks on the VLM. Idle, or the VLM down (vlm_up), it waits and looks again.
    `threads` (the caller's list) holds the threads; run again, it starts only the ones that
    have ended. A thread survives any error (logged once each), so it never ends silently."""
    def work():
        while not stop.is_set():
            try:
                if drain_step():
                    continue
            except Exception as e:  # never die: a dead drainer leaves the spool to rot
                what = f"{type(e).__name__}: {e}"
                with _DRAIN_LOCK:
                    new = what not in _DRAIN["errors"]
                    _DRAIN["errors"].add(what)
                if new:
                    import traceback
                    log(f"vlm drainer: {what} (the thread goes on)\n{traceback.format_exc().rstrip()}")
            stop.wait(DRAINER_IDLE)
    with _START_LOCK:  # the early start (dispatch's drainer_early) and the loop's check may race
        first = not threads
        dead = [t for t in threads if not t.is_alive()]
        for t in dead:
            threads.remove(t)
        want = max(1, vlm_reader.slots() + max(0, vlm_reader.PIPELINE)) - len(threads)
        if want <= 0:
            return
        with _DRAIN_LOCK:
            _DRAIN["sent"] = time.monotonic()
        n = vlm_reader.requeue_claimed(start=first)
        if dead:
            log(f"vlm drainer: {len(dead)} thread(s) had ended; started again")
        if n:
            log(f"vlm drainer: {n} claimed ask(s) of a drainer gone queued again")
        for _ in range(want):
            t = threading.Thread(target=work, daemon=True, name="vlm drainer")
            t.start()
            threads.append(t)


#: How often (seconds) the queue is planned again.
REPLAN = 60
#: While no core is idle, a plan is made every REPLAN * IDLE_BACKOFF seconds
#: (5 minutes), as long as the last plan holds enough untried units to keep
#: the pools full: the planner thread's stats are CPU the burn wants.
IDLE_BACKOFF = 5
#: A plan may use at most 1/PLAN_DUTY of the wall clock: the next waits PLAN_DUTY times
#: as long as the last took (2026-10-17: plans of 29k scans and 47k reads took a median 48 s,
#: p90 280 s, max 5000 s on a host at load 28, replanned every 60-300 s, so the planner ran
#: near-continuously against the OCR it feeds). The queue is a burn of ~190 scans and ~310
#: reads an hour; a plan stale by a few minutes costs nothing.
PLAN_DUTY = 10
#: ... but never more than this many seconds. 1800 until 12-15: plans then took 2,200-4,800 s, so one was being
#: made most of the day, its processes holding ~1.2-1.9 GB of their own (the room of two reads) and reading ~18 GB
#: off the disk each. A new reason does not wait for this: code of another plan key is planned at once.
PLAN_WAIT_MAX = 7200
#: How often (seconds) the dispatch loop looks for editions just laid out
#: (fresh): a listing of the cache and a stat of each item dir, ~0.3s.
FRESH_POLL = 30
#: How long a stop waits for the units it TERMed before it KILLs them.
STOP_GRACE = 30


GAME_DROP_EVERY = 900  # seconds between page-cache drops while a game lasts

def game_scans():
    """Scans left running while a game runs (CT_GAME_SCAN_WORKERS, 3): the rest are TERMed and left deferred."""
    try:
        return max(0, int(os.environ.get("CT_GAME_SCAN_WORKERS", "3")))
    except ValueError:
        return 3


def yield_grace():
    """Seconds the running units get to finish once the desktop yields (CT_YIELD_GRACE, 50: the game-guard drains the VLM for 60)."""
    try:
        return float(os.environ.get("CT_YIELD_GRACE", "50"))
    except ValueError:
        return 50.0
#: A unit's exit status: what read_unit/scan_unit/a fetcher's unit returned.
EXITS = edition_commit.EXITS

#: The fetch units (--fetch SOURCE): each source's plan() of units (its unit
#: runs FETCH_UNITS), how many run at once and each one's time limit. archive.org
#: throttles each connection (~100 KB/s), not the client, so its units run
#: in parallel, one connection each; an answer 429 lowers its slots by one,
#: and FETCH_OUTAGES units in a row finding it down stop its fetches for
#: the run (fetch_archive_org_editions.outage).
FETCHERS = {
    "archive.org": {"plan": lambda: fetch_ao.plan(fetch_ao.downloads.ARCHIVE_ORG), "workers": 12, "seconds": 1200},
    # Trove is asked at most once a second across every unit (fetch_trove
    # pace()); three at once overlap one's request with the others' waits.
    "trove": {"plan": lambda: fetch_trove.plan(), "workers": 3, "seconds": 900},
    # The Nation's page scans (archive.org pub_nation) and the reading of their crosswords: one at a time, one
    # request every few seconds, the reading in a niced child. Fetch units come after every scan and read in the queue.
    "nation": {"plan": lambda: fetch_nation_scans.plan(), "workers": 1, "seconds": 1800},
}
FETCH_OUTAGES = fetch_ao.FAILURES_IN_A_ROW
#: How often (seconds) a run makes each fetch source's plan again, from when
#: the last was made: archive.org's stats every done edition's dirs (minutes
#: on the media mount) and a fetch due a few minutes late costs nothing.
FETCH_REPLAN = 600


def log(line):
    print(f"{time.strftime('%H:%M:%S')} {line}", file=sys.stderr, flush=True)


def plan(papers, cache=fa.CACHE, reread=None, out=None):
    """(scan units, read units) of every paper, each list most urgent
    first: by rank, then the paper's place in `papers`, then plan's order.
    A paper whose ledger a batch run holds throughout is left out (its units
    could not add their rows)."""
    own = per_paper()
    if not own:
        load_caches()
    _HELD_SEEN.clear()
    try:
        # One scope for the whole plan: each series is listed and the VLM probed once, not per paper.
        with fa.held_once(), plan_fast.scope(fa):
            if own:
                fa.vlm_seen()  # probed once here: each paper's child forks with the answer
            return arrange_first_reads(_plan_kept(papers, cache, reread, out), out)
    finally:
        # The listings are a hint for the next process (each stands only while its dir_key does), and
        # pickling them is ~1s CPU a plan: written at most every DIR_SAVE_EVERY seconds, first plan included.
        # So are the parse caches (~35 MB, rewritten on nearly every plan as puzzles are filed): each entry
        # stands only while its file's stat does, so an older snapshot costs the next process a few re-parses.
        if not own and time.monotonic() - _DIR_SAVED[0] >= DIR_SAVE_EVERY:
            save_caches()
            _DIR_SAVED[0] = time.monotonic()
        give_back_memory()


def behind_last(planned):
    """`planned` (scans, reads, ...) with the units of LAST_PAPERS after every other paper's in each list, the order
    within each group kept: the plan's own urgency tiers put them anywhere. arrange_first_reads comes after, so the
    scouts it takes from their never-read pages lead, and the rest of them stay last (first_reads.arrange keeps each
    never-read slot's paper)."""
    def sort(units):
        return [u for u in units if u.get("paper") not in LAST_PAPERS] + [u for u in units if u.get("paper") in LAST_PAPERS]
    return (sort(planned[0]), sort(planned[1]), *planned[2:])


FIRST_READS_TALLY = first_reads.Tally()
#: The same tally for the "again" reads (again_first): what each paper-decade's rereads of unsaved pages bring an hour.
AGAIN_TALLY = first_reads.Tally(lambda: first_reads.tally_path().with_name("again_reads.json"))


def arrange_first_reads(planned, out=None):
    """`planned` (scans, reads) with the never-read reads scouted and ordered by measured yield (first_reads),
    one log line in `out`. Only a small json file is read: no scan, no ledger. The Times and the
    CT_NEWEST_FIRST papers keep their own order; any failure leaves the plan as it was."""
    scans, reads = planned[0], planned[1]
    try:
        counts = FIRST_READS_TALLY.counts(plan_saved.tally_identity())
        first_reads.warm_shapes([u["rel"] for u in reads if first_reads.is_first_read(u)], fetch_ao.downloads.ARCHIVE_ORG)
        new, scouts, held = first_reads.arrange(reads, counts, newest_first_papers() | {"times"}, LAST_PAPERS,
                                                 order=FIRST_READS_TALLY.standing())
        if scouts or held:
            line = first_reads.log_line(new, scouts, held)
            if out is not None and line:
                out.append(line)
        if scouts:
            scans = first_reads.scouts_scans(scans, scouts)
        new = again_forward(new)
        new = trial_forward(new, scans, out)
        return (scans_by_first_reads(scans, new), new, *planned[2:])
    except Exception as e:
        if out is not None:
            out.append(f"first reads: left in plan order ({type(e).__name__}: {e})")
        return planned


class PlanDeferred(Exception):
    """The plan fork died and the VM is short of memory: poll_plan makes no plan this pass and forks again."""


#: Seconds poll_plan waits after a PlanDeferred before the next fork.
PLAN_DEFER_S = 30
# How far past its slice a run goes on to let a plan in the making finish (the
# wrapper's hard timeout allows the slice plus 1800 s).
PLAN_FINISH_S = 1200


def plan_on_disk(papers, cache=fa.CACHE, reread=None, out=None):
    """plan_forked()'s answer, refused while the media disk is missing, before or after: every ledger and page on it is
    then "not there", so each done page plans as never read (12-14 16:19: 85,868 scans planned and kept, the disk off
    the Mac since 16:14). Raised as the outage it is, so the queue waits for the disk and plans again."""
    import downloads
    if downloads.disk_missing():
        raise downloads.MediaMissing(downloads.ROOT)
    made = plan_forked(papers, cache, reread, out)
    if downloads.disk_missing():
        raise downloads.MediaMissing(downloads.ROOT)
    return made


def plan_forked(papers, cache=fa.CACHE, reread=None, out=None):
    """plan()'s answer, made in a forked child that exits (CT_PLAN_FORK=0: in this process): a plan's heap
    (~2 GB of transient objects pinned by the caches, none of it returned by malloc_trim) went with the child
    and not the parent's RSS. What the parent reads from the caches the plan fills comes back with the answer:
    fa._PLANNED_DIRS (brief, read_unit and fresh() start from it) and _DIR_SAVED (when the caches were last
    saved, so the child's save is not made again at the next plan). Every other cache (the parse caches,
    fa's per-paper plan memos, _QUEUE's whole-plan reuse) is the child's and is rebuilt by the next plan from
    the pickles it saved; the parent loads the same pickles on demand (load_caches, as a re-exec's briefs do)."""
    if not plan_fork.enabled():
        return plan(papers, cache, reread, out)
    notes = [] if out is not None else None
    shed_parent(freeze=True)

    def work():
        _PLAN_CHILD[0] = True
        began = time.monotonic()
        made = plan(papers, cache, reread, notes)
        text = plan_stats(began, notes)
        return made, notes, dict(fa._PLANNED_DIRS), _DIR_SAVED[0], text
    status, got = plan_fork.run(work, [(dir_cache, "_THREADS_LOCK"), (scan_queue, "_KEPT_LOCK"), (vlm_reader, "_DRAINING_LOCK"),
                                       (vlm_reader, "_MINE_LOCK"), (fa, "_HELD_LOCKS"), (sys.modules[__name__], "_LOAD_LOCK")])
    if status == "err":
        if transient_oserror(got):
            # 11-19 07:59: EAGAIN opening a Gale PDF on CIFS in the plan child killed the queue (rc=1)
            log(f"plan met a momentary CIFS refusal ({got}); planning again next pass")
            raise PlanDeferred(got)
        tb = getattr(got, "plan_child_traceback", None)
        if tb:
            log("plan child raised:\n" + tb.rstrip())
        if isinstance(got, FileNotFoundError) and "/puzzles/" in str(getattr(got, "filename", "") or ""):
            # 11-19 12:19: a git rebase rewrote a puzzle file while the plan child read it; planned again next pass
            log(f"plan met a puzzle file vanishing ({got}); planning again next pass")
            raise PlanDeferred(got)
        raise got
    if status == "failed":
        if mem_gate.vm_short():
            log(f"plan fork failed ({got}); VM short of memory, not planned in this process: forking again next pass")
            raise PlanDeferred(got)
        log(f"plan fork failed ({got}); planned in this process")
        return plan(papers, cache, reread, out)
    made, notes, dirs, saved, *stats = got
    _PLAN_STATS[0] = stats[0] if stats else ""
    shed_parent()
    fa._PLANNED_DIRS.update(dirs)
    _DIR_SAVED[0] = max(_DIR_SAVED[0], saved)
    if out is not None:
        out.extend(notes)
    return made


#: Seconds between plan()'s writes of DIR_CACHE, and when the last was (monotonic).
DIR_SAVE_EVERY = 600
_DIR_SAVED = [float("-inf")]


def save_caches():
    """Write the caches a plan fills (the edition listings, the held puzzles' parses, what likely read, the count-left
    verdicts), each only when it moved: for the next process to start warm."""
    dir_cache.save(DIR_CACHE)
    fa.save_held(HELD_CACHE)
    fa.save_likely(LIKELY_CACHE)
    scan_queue.save_count_left(COUNT_LEFT_CACHE)


#: What the plan child reports of itself, shown with the "planned:" line (set by plan_forked from the child's answer).
_PLAN_STATS = [""]
#: (what was planned, its stats) of each own_child of this plan child: {"secs", "peak" MB, "read" MB, "disk" MB, "loaded" MB}.
_CHILD_STATS = []
#: Whether this process is one of a plan child's own children (it plans one thing and exits).
_OWN_CHILD = [False]


def per_paper():
    """Whether this plan child gives each paper (and the asks, the Listener, Trove) a short-lived child of its own, so
    its heap goes with it and only the largest paper's is ever live: the plan child held every paper's
    (~2 GB resident at 5 minutes, 12-05). CT_PLAN_PER_PAPER=0: all in this process."""
    return (_PLAN_CHILD[0] and not _OWN_CHILD[0] and plan_fork.enabled()
            and os.environ.get("CT_PLAN_PER_PAPER", "1") not in ("", "0"))


def parallel_papers():
    """Whether this plan child plans several papers' children at once (plan_parallel: up to CT_PLAN_PARALLEL, 3 by
    default, each extra one only while the memory gate allows). CT_PLAN_PARALLEL=1: one at a time."""
    return per_paper() and plan_parallel.WIDTH > 1


def plan_locks():
    return [(dir_cache, "_THREADS_LOCK"), (scan_queue, "_KEPT_LOCK"), (vlm_reader, "_DRAINING_LOCK"),
            (vlm_reader, "_MINE_LOCK"), (fa, "_HELD_LOCKS"), (sys.modules[__name__], "_LOAD_LOCK")]


def process_stats():
    """{"peak": the largest resident MB this process reached, "rss": now, "read": MB its read calls returned,
    "disk": MB its reads took from the disk (the page cache's hits are not), "cpu": seconds of CPU it used (user + system,
    its own: a child's is that child's)}."""
    import resource
    used = resource.getrusage(resource.RUSAGE_SELF)
    out = {"peak": used.ru_maxrss // 1024, "rss": 0, "read": 0, "disk": 0, "cpu": used.ru_utime + used.ru_stime}
    try:
        with open("/proc/self/status") as f:
            out["rss"] = next(int(l.split()[1]) // 1024 for l in f if l.startswith("VmRSS"))
        with open("/proc/self/io") as f:
            io = dict(l.split(": ") for l in f.read().splitlines() if ": " in l)
        out["read"], out["disk"] = int(io["rchar"]) >> 20, int(io["read_bytes"]) >> 20
    except (OSError, StopIteration, KeyError, ValueError):
        pass
    return out


def plan_stats(began, notes=None):
    """One line of the plan child's peak resident MB and bytes read, its own children's counted in (and a note of
    each paper's in `notes`): "plan child peak 1210 MB (gale), read 2310 MB, 640 MB of it from the disk"."""
    me = process_stats()
    peak, who, read, disk, cpu = me["peak"], "plan child", me["read"], me["disk"], me["cpu"]
    for name, st in list(_CHILD_STATS):
        read += st["read"]
        disk += st["disk"]
        cpu += st.get("cpu", 0.0)
        if st["peak"] > peak:
            peak, who = st["peak"], name
    if notes is not None and _CHILD_STATS:
        parts = ", ".join(f"{name} {st['peak']} MB (loaded {st.get('loaded', 0)}, read {st['read']}, "
                          f"{st['secs']:.0f}s wall, {st.get('cpu', 0.0):.0f}s cpu)"
                          for name, st in sorted(_CHILD_STATS, key=lambda t: -t[1]["peak"]))
        notes.append(f"plan child memory: itself {me['peak']} MB; each child's peak: {parts}")
    # "cpu": the seconds of CPU the plan child and its children used, to read against the wall seconds (a plan on a loaded
    # host that is slower in wall than in cpu waited; one slower in both did more work)
    return (f"plan child peak {peak} MB ({who}), read {read} MB, {disk} MB of it from the disk, "
            f"{time.monotonic() - began:.0f}s wall, {cpu:.0f}s cpu")


def drop_reads(*paths):
    """In a plan child's own child: hand back the VM's page cache of what it loaded (the pickles of the caches, the
    ledger folds, the saved plans, the ledgers given), clean pages only; what is read again is read from the disk."""
    if os.environ.get("CT_DROP_READ_CACHE", "1") == "0":
        return
    try:
        import mem_frugal
        mem_frugal.drop_files(DIR_CACHE, HELD_CACHE, LIKELY_CACHE, COUNT_LEFT_CACHE, f"{fa.LEDGER_FOLDS}/*.pickle",
                              *([f"{fa.HELD_SERIES_CACHE}/*.pickle"] if fa.HELD_SERIES_CACHE else []),
                              "~/.cache/cryptic-teacher/scan-kept-*.pickle", f"{plan_saved.dir_()}/*.pickle", *paths)
    except Exception:
        pass


def own_child(name, fn):
    """fn()'s answer, made in a child of this plan child that exits with it (so the heap it fills is not kept), its
    stats noted in _CHILD_STATS. Outside a plan child, or on CT_PLAN_PER_PAPER=0, fn() is called here. A child that dies
    or hangs: fn() is called here after all."""
    if not per_paper():
        return fn()

    def work():
        _OWN_CHILD[0] = True
        began = time.monotonic()
        got = fn()
        st = process_stats()
        st["secs"] = time.monotonic() - began
        return got, st
    status, got = plan_fork.run(work, plan_locks())
    if status == "ok":
        answer, st = got
        _CHILD_STATS.append((name, st))
        return answer
    if status == "err":
        raise got
    log(f"plan child of {name} failed ({got}); planned in the plan child")
    return fn()


def planned_paper(key, cache, reread, asked, stamps, out=None):
    """saved_paper_plan's answer: in a child of its own when this plan child plans each paper so (per_paper). That
    child loads the caches itself (a cache entry stands only while its file's stat does), stamps the paper, plans
    it and saves the caches it filled, so the next paper's child starts from them."""
    if not per_paper():
        return saved_paper_plan(key, cache, reread, asked, stamps, out)
    paper = fa.FILERS[key]

    def work():
        _LOADED.clear()
        load_caches()
        taken = cache_stamps()
        drop_reads()
        loaded = process_stats()["rss"]
        stages = plan_stages.start(fa)  # where the child's time goes, noted below (None: off)
        plan_listing.install()  # this child only: its glob calls over the big rapid/ directory list it once
        began = time.monotonic()
        stamp = fa.plan_stamp(paper, cache, reread, asked)
        mine = {key: None if stamp is None else (stamp, ledger_held(fa.ledger_of(cache, paper)))}
        notes = []
        sc, rd = saved_paper_plan(key, cache, reread, asked, mine, notes)
        if stages is not None:
            try:
                line = stages.line(key, time.monotonic() - began)
                if line:
                    notes.append(line)
                stages.stop()
            except Exception:
                pass
        save_caches_merged(taken)
        drop_reads(str(fa.ledger_of(cache, paper)))
        return sc, rd, notes, fa._PLANNED_DIRS.get((str(cache), paper.key)), loaded
    sc, rd, notes, dirs, loaded = own_child(key, work)
    for name, st in reversed(list(_CHILD_STATS)):  # by name: children of other papers may be landing too (plan_parallel)
        if name == key:
            st["loaded"] = loaded
            break
    if dirs is not None:
        fa._PLANNED_DIRS[(str(cache), paper.key)] = dirs
    if out is not None:
        out.extend(notes)
    return sc, rd


def asked_planned():
    """_asked()'s answer, worked out in a child of its own (it reads the three ledgers' last rows) when per_paper:
    the child's _REDO and _ASKED_WHY come back with it."""
    if not per_paper():
        return _asked()

    def work():
        got = (_asked(), set(_REDO), dict(_ASKED_WHY), set(_DOUBTED))
        drop_reads(*map(str, scan_queue.LEDGERS.values()))
        return got
    asked, redo, why, doubted = own_child("asks", work)
    _REDO.clear()
    _REDO.update(redo)
    _DOUBTED.clear()
    _DOUBTED.update(doubted)
    _ASKED_WHY.clear()
    _ASKED_WHY.update(why)
    return asked


def listener_units():
    """The Listener's reads before the blanket filter: Mephisto, Jumbo, TLS and Listener pages."""
    return (gale_mephisto_read.plan() + gale_jumbo_read.plan() + gale_tls_read.plan_back() + gale_tls_read.plan()
            + gale_listener.plan() + gale_listener.plan_rejoin())


def load_caches():
    """Take what the last process's plan() saved (DIR_CACHE, HELD_CACHE,
    LIKELY_CACHE, COUNT_LEFT_CACHE), once a process: plan() and prepare()
    call it, as a re-exec starts units from the last plan whose briefs would
    else parse every filed puzzle (held_files) before its first plan loads
    them."""
    with _LOAD_LOCK:
        if not _LOADED:
            dir_cache.load(DIR_CACHE)
            fa.load_held(HELD_CACHE)
            fa.load_likely(LIKELY_CACHE)
            scan_queue.load_count_left(COUNT_LEFT_CACHE)
            _LOADED.append(True)


_LOAD_LOCK = threading.Lock()


def cache_stamps():
    """{path: (mtime_ns, size) or None} of the four cache pickles load_caches reads, as they stand now."""
    out = {}
    for path in (DIR_CACHE, HELD_CACHE, LIKELY_CACHE, COUNT_LEFT_CACHE):
        try:
            st = os.stat(path)
            out[path] = (st.st_mtime_ns, st.st_size)
        except OSError:
            out[path] = None
    return out


def save_caches_merged(taken):
    """save_caches for a paper's child (planned_paper), where `taken` is cache_stamps() as the child loaded them. Children
    that run together (plan_parallel) each save the caches whole, the last write standing: so, one at a time and only when
    a sibling's save moved a pickle since this child loaded, the pickles as they stand are loaded in again first (every
    load keeps what the process already holds and takes only the rest), so no sibling's entries are dropped. Alone
    (CT_PLAN_PARALLEL=1) it is save_caches."""
    if not plan_parallel.together():
        save_caches()
        return
    with plan_parallel.merge_lock():
        if cache_stamps() != taken:
            dir_cache.load(DIR_CACHE)
            fa.load_held(HELD_CACHE)
            fa.load_likely(LIKELY_CACHE)
            scan_queue.load_count_left(COUNT_LEFT_CACHE)
        save_caches()


#: Where plan() keeps the edition and article dirs' listings between
#: processes (dir_cache.save): a slice or a re-exec starts warm, not with a
#: stat of every file on the media mount.
DIR_CACHE = Path(os.path.expanduser("~/.cache/corpus_queue/dir_cache.pickle"))
#: Where plan() keeps held_files' parse of each filed puzzle between
#: processes (fa.save_held), so a re-exec does not parse the corpus again.
HELD_CACHE = Path(os.path.expanduser("~/.cache/corpus_queue/held_files.pickle"))
#: Where plan() keeps what fa.likely read between processes: the solution
#: headings in each edition's archive.org text, each filed puzzle's state.
LIKELY_CACHE = Path(os.path.expanduser("~/.cache/corpus_queue/likely.pickle"))
#: Where plan() keeps scan_queue.count_left_requests' verdict on each filed
#: puzzle between processes, so a re-exec's first plan parses only the files
#: that moved, not ~8k (most of a minute on a loaded host).
COUNT_LEFT_CACHE = Path(os.path.expanduser("~/.cache/corpus_queue/count_left.pickle"))
#: Non-empty once this process has loaded DIR_CACHE and HELD_CACHE: later
#: plans hold everything those had, so they are read once a process.
_LOADED = []


#: The last whole plan (see _plan_kept): {"key", "stamps", "extra", "made", "out", "notes"}.
_QUEUE = {}


#: {(paper key, source): what the open requests said} as _asked last saw them:
#: the puzzle and the checks that met a misread, for the "annotation asked" log line.
_ASKED_WHY = {}
#: The (paper key, source)s of puzzles whose hints wait to be redone (scan_queue.redo_requests): read first of all.
_REDO = set()
#: The (paper key, source)s whose open request names a doubted answer (scan_queue.DOUBTED_ANSWER): read before everything
#: else (urgency_tier -1), and no cap holds such a read back (solution_unit).
_DOUBTED = set()


def doubted_unit(unit):
    """Whether read `unit` is for an open request that names a doubted answer, or for a Jumbo page whose answers are held already
    (its plan's "doubted" stamp, or _DOUBTED)."""
    return unit.get("kind") == "read" and (bool(unit.get("doubted")) or (unit.get("paper"), unit.get("rel")) in _DOUBTED)


def asked_doubted_pages():
    """{rel} of the Jumbo pages asked to be read again whose answers a blog gives (gale_jumbo_read.ANSWERS_KNOWN): their read files
    the puzzle whole with no solve, so they go with the doubted answers."""
    return set(gale_jumbo_read.asked_units(why=gale_jumbo_read.ANSWERS_KNOWN))


def doubt_listener_reads(reads, doubted=None):
    """Stamp "doubted" on the Listener-pool read units of `reads` (dicts) whose page is asked for a doubted answer: `doubted`
    ({rel}; the Listener's share of _DOUBTED when None). _DOUBTED is made in the plan fork's child and never comes back to the queue
    process that starts the units, so only a unit's own stamp carries it there (only_evidence stamps the archive papers' units; the
    Listener's came in unstamped). 12-15: all 94 asked Jumbo pages stood first in the saved plan, and not one started in 3 hours
    (the queue took them for fix rereads of reason "annotation asked", held by the fix share). Returns how many it stamped."""
    if doubted is None:
        doubted = {rel for paper, rel in _DOUBTED if paper == "listener"}
    n = 0
    for u in reads:
        if u.get("paper") == "listener" and u.get("kind", "read") == "read" and u.get("rel") in doubted and not u.get("doubted"):
            u["doubted"] = True
            n += 1
    return n


def _ask_detail(req):
    return f"puzzle {req.get('id')}: {', '.join(req.get('why') or ())}"[:200]


#: Whether this process is a plan fork's child (plan_forked's work): it exits with its plan, so what one step
#: of the plan loaded and no later step reads is dropped as it goes (shed_sources).
_PLAN_CHILD = [False]


def shed_sources():
    """In a plan fork's child, once _asked has its answer: drop scan_queue's kept ledger rows (sources():
    the last row of every puzzle of three ledgers, 461 MB resident on 12-02 and the plan's first step) and
    hand the pages back. Nothing else in a plan reads them (all_open_requests is their one reader here);
    the next reader loads them again. CT_PLAN_SHED=0 keeps them."""
    if not _PLAN_CHILD[0] or os.environ.get("CT_PLAN_SHED", "1") in ("", "0"):
        return
    with scan_queue._KEPT_LOCK:
        scan_queue._KEPT.clear()
    scan_queue._SOURCES_MEMO[0] = None
    scan_queue._DERIVED_MEMO[0] = None
    # The memos keyed on the rows' own strings (each row's readAt, its blank reasons): pure, worked out again.
    for memo in (scan_queue._parse_when, scan_queue._mended_at):
        memo.cache_clear()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass


def shed_words():
    """In a plan fork's child, after each paper's plan: drop trove_solution_ocr's word caches (WordNet lemmas
    and inflections _WORDS, the synsets, the one-fit and printed-fit memos: ~300 MB resident after gale on
    12-02) and fa's per-paper plan memos (_PAPER_PLANS, _PLANNED). A later paper loads them again (WordNet in
    ~1 s). fa's _WHOLE and _HELD are kept: the next paper reads them. CT_PLAN_SHED=0 keeps all."""
    if not _PLAN_CHILD[0] or os.environ.get("CT_PLAN_SHED", "1") in ("", "0"):
        return
    import trove_solution_ocr as tso
    tso._ONE_FIT.clear()
    tso._PRINTED_FIT.clear()
    tso._SYNSETS.clear()
    tso._WORDS = None
    tso._JOINS = None
    # This child plans each paper once and exits, and the next plan is another process: fa's per-paper memos
    # (PaperPlan: each edition's reason, likely and text-link tuples, kept for a long-lived process's next plan)
    # and the unfiltered unit lists _PLANNED keeps for the stamp's reuse stand for nothing after the paper's
    # units are in `scans` and `reads` (and its raw plan saved by plan_saved). Not the units lists themselves.
    fa._PAPER_PLANS.clear()
    fa._PLANNED.clear()
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass


def _asked():
    """{paper key: {source}} the annotation asked to have read again."""
    asked = _asked_now()
    shed_sources()
    return asked


def _asked_now():
    asked = {}
    why = {}
    redo = set()
    doubted = set()
    try:
        for req in scan_queue.all_open_requests():
            # A source of its own, not the ledger row's string: one string kept of a row keeps the row's page.
            req = {**req, "source": req["source"].encode().decode()}
            if req["filer"] == "archive":
                p = fa.filer_of(req["source"])
                if p is not None:
                    asked.setdefault(p.key, set()).add(req["source"])
                    why.setdefault((p.key, req["source"]), []).append(_ask_detail(req))
                    if scan_queue.HINT_REDO in (req.get("why") or ()):
                        redo.add((p.key, req["source"]))
                    if scan_queue.DOUBTED_ANSWER in (req.get("why") or ()):
                        doubted.add((p.key, req["source"]))
            elif req["filer"] == "trove":
                asked.setdefault("trove", set()).add(req["source"])
                why.setdefault(("trove", req["source"]), []).append(_ask_detail(req))
        # A Jumbo page asked to be read again (gale_jumbo_read.request_page) leads with the hintRedo pages.
        redo.update(("listener", rel) for rel in gale_jumbo_read.asked_units())
        # One whose answers a blog gives files whole on that read, so it goes with the doubted answers, before the solution
        # rereads (urgency_tier -1): 12-15, 88 such pages had no start in 3 hours behind the solution tiers.
        doubted.update(("listener", rel) for rel in asked_doubted_pages())
    except (OSError, ValueError) as e:
        log(f"the annotation re-read requests did not load ({type(e).__name__}: {e}); planned without them")
    _REDO.clear()
    _REDO.update(redo)
    _DOUBTED.clear()
    _DOUBTED.update(doubted)
    _ASKED_WHY.clear()
    _ASKED_WHY.update({k: "; ".join(v)[:300] for k, v in why.items()})
    return asked


#: The reasons a reread or rescan is planned for: a puzzle never read or
#: scanned, laid out just now, or with concrete evidence of a bug (the
#: annotation asked, a refusal whose fix landed since). The rest are blanket:
#: "inputs changed", "titles changed", "scan stale*", "--reread", "read by
#: another VLM", "read without the VLM", "solution moved", "solution short, read
#: by other code", "short Times page, its third clue column read since" and the
#: listener's "version changed" flag no puzzle in particular, so they are not
#: planned unless CT_BLANKET_REREADS=1 (the old behaviour).
def evidence_reason(reason):
    return (reason in ("never read", "never scanned", "never read (Gale fetch)", "just laid out", "annotation asked",
                       fa.UNCONFIGURED_READ)  # read OCR-only by accident (the VLM URL empty): as good as unread
            or (reason.startswith("refused ") and reason.endswith(" before its fix"))
            or reason == fa.NO_TITLE_RESCAN  # a Gale 1957-62 or 2000-14 page no title was found on, scan code since
            # A Gale 1930-69 page no title was found on before grids_on took a grid with inset blocks (fa.inset_rescan).
            or reason in (fa.INSET_GRID, fa.LONE_TITLE, fa.GF_TITLE, fa.FAILED_SCAN, fa.GF_UNREAD, fa.FOOTER_TITLE, fa.SMALL_TITLE,
                          fa.SMALL_HEADED,  # a 1930-33 heading-titled page refused for its neighbours' count
                          fa.CLUE_GARBLED,  # named Gale Times puzzles whose stored clue text is cut or garbled
                          fa.VLM_PLAIN,  # a 1930-33 page unfiled over a count-less clue the VLM's column reply holds
                          fa.WINNERS_TITLE, fa.SUNDAY_NUMBER, fa.WINNERS_NUMBER, fa.SUNDAY_WEEKLY, fa.TELEQUICK, fa.TELEPAIR, fa.TELEPRIZE, fa.TELE_GRID, fa.TELEGRAPH_DATED, fa.GUARDIAN_SET, fa.FT_RIGHT,  # a Gale Sunday Times 1993-94 page scanned before its winners box was refused
                          fa.TELEGRAPH_NEXT_DAY, fa.TELEGRAPH_HOSTED, fa.TELEGRAPH_PRIZE_DAY, fa.TELEGRAPH_SATURDAY, fa.TELEGRAPH_WHOLE,  # a Gale Telegraph 1980+ puzzle with no solution read, its next day's heading garbled
                          fa.TELEGRAPH_CELLS, fa.FT_FAINT, fa.INDY_BARRED_LATE, fa.INDY_LINKS, fa.INDY_COLUMNS, fa.INDY_ABOVE, fa.INDY_WIDE, fa.INDY_DROPPED, fa.SUNDAY_FOOT, fa.IOS_TITLES, fa.TELEGRAPH_OWN, fa.TELEGRAPH_FIGURE, fa.INDY_REDATED, fa.INDY_PAIRED, fa.IOS_EVEN, fa.IOS_EVEN, fa.TELEGRAPH_LEAD_NUMBER, fa.TELEGRAPH_STOP, fa.TELEGRAPH_FITTED, fa.GUARDIAN_LAID, fa.GUARDIAN_CUT, fa.GUARDIAN_FOURTH, fa.GUARDIAN_NOTICE, fa.GUARDIAN_PAIR, fa.GUARDIAN_ACROSS, fa.INDY_OVER_PLAIN, fa.INDY_GUTTER_DOWN, fa.IOS_WORDS, fa.PALE_RULES, fa.INDY_THIN, fa.FT_LEAD_WHOLE, fa.FT_SIDE_RIGHT, fa.SUNTEL_RIGHT, fa.NUMBERLESS_LAID, fa.QUARTER_DOWN, fa.QUARTER_HEADLESS, fa.QUARTER_GLUED, fa.FT_SMALL_TEXT, fa.FT_TITLE_GLUED, fa.FT_NOISY_TITLE, fa.INDY_BANNER, fa.IOS_ENTRY_LINES, fa.SUNTEL_BY, fa.SUNTEL_BARE, fa.FT_SPECK_WORDS, fa.SUNDAY_ABOVE, fa.SUNDAY_WIDE, fa.SUNDAY_NOTICE_CUT, fa.SUNDAY_PRIZE_CUT, fa.SUNDAY_LEAD, fa.SUNDAY_RESTART, fa.INDY_THREE, fa.INDY_REPARSE, fa.SUNDAY_UNDER_DOWN, fa.SUNDAY_TOP, fa.SUNDAY_UNDER_WIDE, fa.SUNDAY_MERGED, fa.SUNDAY_TAIL, fa.INDY_FRAME, fa.WHOLE_INK, fa.FAINT_EDGE, fa.INDY_DOWN_FOOT, fa.INDY_UNDER, fa.IOS_FOOT, fa.SUNTEL_FOOT, fa.SUNTEL_LIST, fa.INDY_TITLED, fa.IOS_WRAP, fa.IOS_ACROSS, fa.IOS_LEAD, fa.DOWN_HALF, fa.BARRED_NUMBER, fa.SUNDAY_VOTE_OTHER, fa.SUNDAY_MERGED2, fa.SUNDAY_BAND3,  # a Gale Telegraph solution grid read short with no cell classified
                          fa.INDEPENDENT_HEADINGS,  # a Gale Independent page, its glued title / weekday-only solution heading read since
                          fa.INDY_THREE_MORE,  # a Gale Independent page whose three clue columns stood in a later cached window
                          fa.INDY_UNDER_SPLIT, fa.INDY_RIGHT_CUT, fa.INDY_THREE_FEW,  # a Gale Independent page whose first two clue columns under the grid ran together
                          fa.INDY_FOOT_TAIL,  # a Gale Independent page refused no ACROSS and DOWN lists, its third column / low DOWN heading read since
                          fa.INDEPENDENT_RIGHT, fa.INDY_BARRED,  # a Gale Independent page refused for its grid / clue lists, clues right of the grid read since
                          fa.FT_HEADINGS,  # a Gale FT page, its glued title / solution heading read since
                          fa.FT_CLUES, fa.FT_GLUED, fa.FT_THIRD, fa.SUNDAY_TIMES_FOOT, fa.SUNDAY_GRID, fa.SUNDAY_LEFT, fa.SUNDAY_BAND, fa.SUNDAY_PAIR, fa.SUNDAY_TITLE_GRID, fa.SUNDAY_OVER, fa.SUNDAY_CAPTION, fa.SUNDAY_STACKED, fa.SUNDAY_BETWEEN, fa.FT_NUMBER_MENDED, fa.TLS_MONTHLY, fa.SUNDAY_MID, fa.NUMBER_GRID, fa.SUNDAY_QUICKIE_CUT, fa.SUNDAY_UNDER, fa.SUNDAY_NOTICE, fa.SUNDAY_FEET, fa.SUNDAY_TALL, fa.SUNDAY_1970S, fa.PLAIN_LAID, fa.QUARTER_PLAIN, fa.QUARTER_BLANKS, fa.QUARTER_1934, fa.QUARTER_1935, fa.PLAIN_BETWEEN, fa.CLUE_BLOCK, fa.SUB_COLUMNS, fa.SUB_REFUSED, fa.MARKED_HYPHEN, fa.MARKED_RISE, fa.SOLO_READ, fa.COUNT_FIRST, fa.NUMBERLESS_FIT, fa.NUMBERLESS_EARLY, fa.TEL_TITLE_FAR, fa.BLOCK_FORTIES, fa.TELE_OVER, fa.TELE_HEAD, fa.MID_OTHER, fa.MID_TIMES, fa.UNGLUE_LEAD, fa.SIDES_HEADED, fa.WEEKDAY_RIGHT, fa.LEFT_EDGE_GRID,  # a Gale FT page (and WEEKDAY_RIGHT's Telegraph weekday 1999-2000 refused no reading parses, its columns right of its grid read since; and SIDES_HEADED's Telegraph Saturday 1999-2000 refused no ACROSS and DOWN lists, its headed columns read since) with a blank clue or unparsed list, its columns read from the title's line since
                          fa.HEAD_GRID, fa.TELE_LEFT, fa.INDY_THIRD_TOP,  # a Gale Telegraph weekday 2000-10..12 refused no reading parses, its grid off its Across heading
                          fa.SIDES_READ,  # a Gale Telegraph page refused no reading parses, its columns either side of its grid
                          fa.SUNDAY_SIDES,  # the same for a Gale Sunday Telegraph 1987-98 page
                          fa.SUNDAY_RIGHT,  # that page read since, still no clue lists: its columns right of its grid
                          fa.QUICK_SET,  # a Gale Sunday Telegraph 1972-77 page filed with its Quickie clue set
                          fa.QUICK_HELD,  # that page read under QUICK_SET, its cryptic reading held off by the Quickie file
                          fa.JUMBO_SOLUTION,  # a filed Times Jumbo whose Gale solution page is on disk
                          fa.HEADINGS_JOINED)  # a Gale FT/Telegraph/Independent/Sunday Times page no title was found on
            # A Times page refused "not a grid" whose grid's heavy ink runs up into its title, its blocks
            # backsolved from the clue list since (fa.touching_grid, fa.touching_refused), once.
            or reason == fa.TOUCHING_GRID
            or reason == "unfiled before its fix"  # a puzzle written with blank clues, a column-layout fix since
            # A 2000-14 Times page written unfiled before the 10-25 clue-11 and cut-window fixes (fa.unfiled_modern).
            or reason == fa.UNFILED_MODERN
            # A Times page written unfiled for a blank the print's close-set dash made ("Beat,—with"; fa.dash_joined).
            or reason == fa.DASH_JOINED
            # A Times page written unfiled for a word's old or spoken form read as no word ("loveth", "fishin'"; fa.old_formed).
            or reason == fa.OLD_FORM
            # A 1969-or-older Times page written unfiled for a stray letter, a letter-spaced word's ("l i t t l e"; fa.spaced_worded).
            or reason == fa.LETTER_SPACED
            # A Times page written unfiled for a Mc surname or "Messrs." read as a name that lost a letter (fa.cluster_named).
            or reason == fa.NAME_CLUSTER
            # A Times page written unfiled for a derived word the lexicon lacks ("immortaliser"; fa.derived_formed).
            or reason == fa.DERIVED_FORM
            # A Times page written unfiled for a word every reading spells alike ("Nil nisi bonum") or one
            # reader ran together ("thewordsof"), which the vote blanked first (fa.shared_worded).
            or reason == fa.SHARED_WORD
            # A Times page written unfiled for a mark the print sets in a word ("(under)world",
            # "kissin'-cousin", "end,—or") every reading prints so (fa.marked_worded).
            or reason == fa.MARKED_WORD
            # A Times page written unfiled for a clue whose number the gutter's rule, read as a mark, hid
            # inside a line read across both columns ("show '22 Noisome"; fa.marked_next_due).
            or reason == fa.MARKED_NEXT_READ
            # A Times page written unfiled for a linked clue's tail light, its head's count torn over a line
            # break or its later number split off it ("1, 9 A revolutionary story"; fa.linked_count_due).
            or reason == fa.LINKED_COUNT_READ
            # A Times page written unfiled for a linked clue's later light, its head's comma read as a stop
            # ("25. 26 A good local"; fa.stray_link_due).
            or reason == fa.STRAY_LINK_READ
            # A 1936-40 Gale Times page whose OCR readings all stopped at a clue tail mid-list ("paniment (7)
            # 19 Half changed"), so the VLM read every column; the mended parse reads the tail (fa.tail_read_due).
            or reason == fa.TAIL_READ
            # A 1936-40 Gale Times page unfiled for lights no reading laid, its four clue columns read as a window of
            # their own (fa.quarter_read_due).
            or reason == fa.QUARTER_READ
            # A 1939-12 to 1940 Gale Times page refused no reading parses, the two clue columns right of its grid
            # read with the two under it (fa.right_wide_due).
            or reason == fa.RIGHT_WIDE
            # A Times page written unfiled, every light answered, for a light no reading laid whose clue the VLM's
            # list-less column reading holds (fa.vlm_laid_due).
            or reason == fa.VLM_LAID
            # A Times page written unfiled for a clue that swallowed the next one's number, after a
            # neighbouring column's words read past a count ("(7). Walks 8 Some"; fa.neighbour_tailed).
            or reason == fa.NEIGHBOUR_TAIL
            # A Times page whose write the gate refused over clue punctuation a mend now clears (";,", a
            # quotation's lost "—" before its comma; fa.punct_mended).
            or reason == fa.PUNCT_MENDED
            # A Times page whose write was refused as a copy of a held book file with no answer or annotation,
            # its reading every answer: such a book now gives way (fa.book_yields_due).
            or reason == fa.BOOK_YIELDS
            # A Times page whose write the gate refused over speck marks at a clue's word gap (".:", " ,") the
            # mends leave, before agree() took the marks other readings print there (ocr_clues.gap_voted; fa.gap_vote_due).
            or reason == fa.GAP_VOTED
            # A 1940-44 Gale Times page written unfiled for its down clues set over the grid (fa.strip_tailed).
            or reason == fa.STRIP_TAIL
            # A Times page written unfiled whose clue window caught the line-end letters of the column to
            # its left, before clue numbers ("e 11 Office worker") or alone (fa.edge_lettered).
            or reason == fa.EDGE_LETTERS
            # A Times page written unfiled for a clue line no reading of its whole crop held, its windows
            # now read alone in tiles (fa.alone_lost).
            or reason == fa.ALONE_READ
            # A 1939-49 Gale Times page refused for a grid whose top lies within its title's line, taken as
            # right of the title or missed, read under it since (fa.band_grid, fa.band_due).
            or reason == fa.BAND_GRID
            # A 1945-47 Gale Times page refused "no reading parses" for its clue columns left of the grid,
            # read as two columns since (fa.lead_split's LEAD_TWO, ftp.SEE_LINKED; fa.left_split_due).
            or reason == fa.LEFT_SPLIT
            # A 1940-41 Gale Times page pending for a grid trove_grid could not read at its scan's size,
            # read shrunk since (fa.scaled_grid, fa.scaled_grid_due).
            or reason == fa.SCALED_GRID
            # A 1948-54 Gale Times page refused "no reading parses" at a bare count before lead_split's
            # LEAD_TWO split its two clue columns left of the grid (fa.left_late_due).
            or reason == fa.LEFT_LATE
            # SCALED_GRID's shape on a 1939 Gale Times page (fa.scaled_early_due).
            or reason == fa.SCALED_EARLY
            # A 1939-67 Gale Times page written unfiled whose clue window left of the grid started inside its
            # own column (numbers clipped, or the ACROSS column cut off), read again from further left
            # since (fa.lead_retried, fa.lead_retry_due).
            or reason == fa.LEAD_RETRY
            # A 1950-67 Gale Times page refused "not a grid" for a grid whose top lies within its title's
            # line, read under it since (fa.band_grid past OFFSET_UNDER_FIRST_YEARS, fa.band_late_due).
            or reason == fa.BAND_LATE
            # A 1940-41 Gale Times page printed small, refused "not a grid" for its grid under grid_shaped's
            # floor, taken as the grid since (fa.small_grid, fa.small_page_due).
            or reason == fa.SMALL_PAGE
            # A 1946-48 Gale Times page refused "no reading parses" for the adverts right of its grid read as
            # clue columns, before right_or_over was gated off pre-2014 Gale (fa.right_ads_due).
            or reason == fa.RIGHT_ADS
            # A 1950-54 Gale Times page refused "no reading parses", every reading finding no lists, read before
            # title_left cut its lead column and its grid box stopped short of the advert (fa.fifties_left_due).
            or reason == fa.FIFTIES_LEFT
            # A 1940-41 Gale Times page refused "not a grid" for a grid its scan broke into pieces, found in the
            # page's ink with its gaps closed since (fa.closed_grid, fa.closed_grid_due).
            or reason == fa.CLOSED_GRID
            # A Times page written unfiled for a linked clue's first light ("26, 30 Women", "1, 10 8 sailors"),
            # read before lay_loose took a tail in the other direction and LEAD a linked head (fa.linked_lead_lost).
            or reason == fa.LINKED_LEAD
            # A Times page written unfiled for Down lights lost after a wrapped clue line opening "solution" or
            # "yesterday" in lower case, where ftp.sections once ended the Down list (fa.down_cut_lost).
            or reason == fa.DOWN_CUT
            # A Times page written unfiled for its first Down lights, its DOWN heading set alone at the foot of
            # the across column past a gap that once ended the column (fa.down_foot_lost).
            or reason == fa.DOWN_FOOT
            # A Times page written unfiled for a clue blanked on a stray mark or no-word token the mends now
            # clear: a space lost by a comma or closing quote, a slip mended before the blanking (fa.speck_blank).
            or reason == fa.SPECK_MENDED
            # A Times page written unfiled for lights no reading laid after a clue's last line opening on a STOP
            # word ("Jumbo?(6.3.6).") ended the column; a clue's count closing it now keeps it (fa.stop_tail_read).
            or reason == fa.STOP_TAIL
            # A Times page written unfiled for lights no reading laid while the gutter under the grid lay right of
            # the second column's clue openings; it is now sought where they open (fa.opening_gutter_read).
            or reason == fa.OPENING_GUTTER
            # A Times page written unfiled for a clue the vote blanked on words read on past its count (the
            # noise under a list's last clue); tail_cut now cuts it at its count (fa.run_on_tail_read).
            or reason == fa.RUN_ON_TAIL
            # A Times page written unfiled whose blank lights a replay of the current reader's vote over its
            # cached clue windows lays, no other reason due (fa.LAID_PUZZLES, fa.laid_blanks_due).
            or reason == fa.LAID_BLANKS
            # A Times page written unfiled while a reading of its clue window ended a line on a count whose 1 was
            # read as i ("(i1)."); clue_text.ones_in_count now reads it (fa.ones_count_read).
            or reason == fa.ONES_COUNT
            # A Times page refused "no reading parses" or written unfiled while a reading of its clue window held a
            # clue opening on "See 16" and running on ("19 See 16 about covering ... (9)"); ftp.see_runs_on reads it.
            or reason == fa.SEE_RUNS_ON
            # A puzzle its read wrote that the corpus no longer holds (fa.lost_writes): as good as unread.
            or reason == fa.LOST_WRITE
            # A title its scan found whose read gave no verdict, its puzzle unheld (fa.unread_titles): unread.
            or reason == fa.UNREAD_TITLES
            # A filed Canberra puzzle short of answers, its next crossword page's solution grid unread (ftp.SOLUTION_ZONE_READ): once.
            or reason == ftp.SOLUTION_ZONE_READ
            # A solution host of an unanswered Times puzzle read before loose_bands read the heading over a
            # near-square solution grid (the 1940s'): once (fa.host_rescan_reason); a scan, kept as a host's.
            or reason == fa.HOST_GRID_RESCAN
            # ... read before column_headings read a heading set in a narrow column beside another, its number on
            # the row under it, and named_day_headings the 2007-14 "Monday's Solution 23,792": once.
            or reason == fa.HOST_COLUMN_RESCAN
            # ... a championship puzzle's week-later host (fa.WEEK_ON_SOLUTIONS) read before its "Solution to
            # Eliminator Puzzle No 17,907" heading was read (fa.championship_number): once.
            or reason == fa.HOST_WEEK_ON_RESCAN
            # ... a host of a TITLE_HEADINGS era (1940-46, 1951-86) read before the slices under its title were
            # read (fa.era_bands), where its era prints the heading: once.
            or reason == fa.HOST_LAYOUT_RESCAN
            # ... a host of 1947-50 or 1987-2002 (fa.ERA_HEADINGS), whose layouts era_bands did not hold: once.
            or reason == fa.HOST_ERA_RESCAN
            # A held 2005-06 Gale Times page whose clue window ran into the box beside DOWN, read before
            # right_foreign() cut it at the gutter (fa.right_foreign_held): once.
            or reason == fa.RIGHT_FOREIGN_READ
            # A held puzzle whose solution grid read 3+ lights short before unlisted_reads (Paul 10-24: every
            # short grid current code may improve, once); no likely gain, so after the 1-2-short ones.
            or reason == fa.SHORT_WIDE
            # A held puzzle whose grid read 1-2 lights short since unlisted_reads, before the VLM's unlisted
            # strip words stood (fa.unlisted_word): likely() predicts it nothing, so this keeps it, once.
            or reason == fa.VLM_UNLISTED
            # One read since, its reading's strip of a light left blank, before the VLM's word stood one
            # cell under the classifier's floor (fa.floor_word): once.
            or reason == fa.VLM_FLOOR_SHORT
            # A held puzzle 1-2 answers short, a blank light of it with no strip cut (fa.late_short), once.
            or reason == fa.LATE_STRIPS
            # The same held 3-5 blank (up to fa.LATE_MAX), read before late_strips asked of more than 2, once.
            or reason == fa.WIDE_STRIPS
            # One read since VLM_UNLISTED, a blank light's strip kept, before answers_only judged the VLM's
            # word again on the checked crossings and took a phrase's short piece (fa.rejudged), once.
            or reason == fa.VLM_REJUDGED
            # A held puzzle 6+ blank on a classified grid, read before answers_only read its lights by their
            # clues' candidates and asked the VLM to pick among them (fa.candidate_reads), once.
            or reason == fa.CANDIDATE_READS
            # The same held 1-2 blank, read before answers_only read such lights by their clues' candidates and
            # took a VLM name the classifier spells in every cell (fa.candidate_reads, fa.agreed_word), once.
            or reason == fa.CLUE_SHORT
            # The same, read before answers_only took such a light's VLM read against held crossings that read
            # again as listed words (fa.clash_reads), once.
            or reason == fa.CLASH_SHORT
            # The same held 3-5 blank, read before answers_only read such lights by their clues' candidates
            # (fa.candidate_reads on any short grid, since CLUE_SHORT's code), once.
            or reason == fa.CLUE_WIDE
            # A held puzzle short whose solution the same day's other scan prints too, read before
            # answers_only read that copy's grid where its own left a light blank (fa.SOLUTION_COPIES), once.
            or reason == fa.OTHER_COPY
            # A held puzzle short whose blank light's cached VLM reply, a letter long or short or a square unread,
            # mends to one listed word vlm_word takes (fa.mend_word), read before it did, once.
            or reason == fa.NEAR_WORD
            # A held puzzle short whose blank light's cached VLM reply, the light's length, is one letter
            # swapped off one listed word the classifier reads in every open cell (fa.swap_word), once.
            or reason == fa.SWAP_WORD
            # A held puzzle short whose blank light's cached VLM reply vlm_word refuses is near one listed word
            # its clue defines (fa.defined_word), once.
            or reason == fa.DEFINED_WORD
            # A held puzzle short whose answers-only checks dropped a held answer the grid read alike, its light
            # still blank and never stripped (late_strips counted it held: fa.misread_short), once.
            or reason == fa.MISREAD_STRIPS
            # A held puzzle short whose answers-only checks dropped the reading's word as a misread where a
            # cached VLM strip reply spells it alike (fa.agreed_short; late_strips' agreed_held keeps it), once.
            or reason == fa.AGREED_HELD
            # A held puzzle more than fa.LATE_MAX short, read before candidate_reads asked each open light's
            # plain strip on such a grid and took the words a second reader agrees on (fa.wide_asks), once.
            or reason == fa.WIDE_AGREED
            # A held puzzle short whose answers-only checks dropped a VLM name (the VLM and the classifier
            # spell it alike) as a misread for a listed word one crossed letter off (fa.named_short;
            # checked_answers now spares it: fa.vlm_named), once.
            or reason == fa.VLM_NAMED
            # A held puzzle short whose blank light's cached VLM name (the classifier spells it alike) was refused
            # for a surname alone one open letter off (fa.near_short with named; fa.word_away), once.
            or reason == fa.NAME_RIVALS
            # A held puzzle short whose blank light's cached VLM reply reads one open letter under the floor where
            # the classifier is sure of another, its word otherwise the classifier's (fa.near_short with argmax;
            # fa.argmax_word), once.
            or reason == fa.ARGMAX_SHORT
            # A held puzzle short whose blank light's cached VLM reply lies one open letter off the classifier's
            # word, the clue settling it: its definition links that word alone, or it names something for a name
            # the classifier spells (fa.near_short with paired; fa.paired_word), once.
            or reason == fa.PAIRED_SHORT
            # A held puzzle short whose blank light's cached VLM reply every other mend refuses and the clue's
            # wordplay spells as read, an anagram or hidden word (fa.near_short with spelt; fa.spelt_word), once.
            or reason == fa.SPELT_SHORT
            # A held puzzle short whose blank light's cached VLM reply every other mend refuses and another puzzle's
            # filed answer spells as read, the classifier reading it too (fa.near_short with filed; fa.filed_word), once.
            or reason == fa.FILED_NAME
            # A held puzzle 1-2 short whose blank light's strip only late_strips cut (none kept by the reading) has a
            # cached VLM reply vlm_word takes now (fa.near_short with late), once.
            or reason == fa.LATE_JUDGED
            # A held puzzle short whose blank light's cached VLM word a classifier rival on an unchecked letter dropped
            # and vlm_stands keeps (fa.near_short with rivaled), once.
            or reason == fa.VLM_RIVALED
            # A held puzzle 1-5 short whose answers-only read cut no late strip (late_strips ran while it was 6+
            # short, the reads after it left it 1-5) and one blank light never asked (fa.unasked_short), once.
            or reason == fa.LATE_UNASKED
            # A held puzzle 1-5 short whose blank light's cached VLM reply vlm_word now mends to the word its clue
            # defines two open letters off (fa.near_short with far: far_word), once.
            or reason == fa.FAR_DEFINED
            # A held puzzle 1-5 short whose blank light's cached VLM reply vlm_word now mends to the classifier's
            # likeliest of the near words its clue names (fa.near_short with tied: tied_word), once.
            or reason == fa.TIED_DEFINED
            # A held puzzle 1-5 short whose blank light's cached long VLM reply every other mend refuses vlm_word now
            # takes, the classifier's likeliest listed word (fa.near_short with lengthy: long_word), once.
            or reason == fa.LONG_FLOOR
            # A held puzzle 1-5 short whose blank light's cached VLM reply a letter long or short every other mend
            # refuses vlm_word now mends to the word the classifier reads (fa.near_short with shifted:
            # shifted_word), once.
            or reason == fa.SHIFTED_WORD
            # A held puzzle 1-2 short whose every blank light is a light of a linked answer ("See 11"), its VLM
            # reply a fragment vlm_word's lists refused; linked_reads judges the group's whole answer
            # (fa.linked_short), once.
            or reason == fa.LINKED_ANSWER
            # The same puzzle read before linked_name took a linked answer's unlisted piece both readers spell alike
            # (OMNIUM GATHERUM, EBBW VALE), once.
            or reason == fa.LINKED_NAME
            # A held puzzle short whose last read was a full read answers_only did not try first (no strip cut,
            # no VLM ask, none of its later reads: fa.full_short), at any time, once a read.
            or reason == fa.FULL_SHORT
            # A held puzzle 1-5 short whose blank light's cached reply to answers_only's first ask, on the reading's
            # own crossings (not the held file's, as every near_short check looks it up), vlm_word takes now
            # (fa.crossed_short), once.
            or reason == fa.READ_CROSSED
            # A held puzzle short whose blank light's clue's anagram or hidden word is the one listed word its
            # held crossings allow (fa.held_wordplay), read before answers_only read clues' wordplay, once.
            or reason == fa.WORDPLAY_SHORT
            # The same with a blank light's wordplay word linked to its clue's definition in WordNet
            # (fa.held_clue_solved), filed as ours (solutions origin "model"), read before it did, once.
            or reason == fa.CLUE_SOLVED
            # A held puzzle whose linked solution grid was refused (its blocks, or its ink's size) before
            # read_solution looked for it by its blocks (matched_box), once. likely() predicts nothing for
            # a refused grid, so without this only_evidence dropped every one: Paul 10-24, ~650 Times
            # puzzles held short (1980s ~250, 1990s ~115, 1970s ~105) stood so, none planned.
            or reason == fa.REFUSED_GRID
            # The same refused for its blocks after that fix, before read_solution read a matched grid on
            # matched_box's own lattice (fa.MATCHED_LATTICE): its crop's framings missed rows, once.
            or reason == fa.MATCHED_GRID
            # The same refused at blocks just under SOLUTION_BLOCKS with half its lights or more accepted,
            # before read_solution took such a read (fa.near_read), once.
            or reason == fa.NEAR_GRID
            # A held puzzle whose grid read short at blocks just under SURE_BLOCKS (a heavy print's inked
            # letters read as blocks) before the classifier read such grids (fa.heavy_short), once.
            or reason == fa.HEAVY_PRINT
            # The same read under SURE_BLOCKS with no cell classified, before read_framed classified on the
            # best sure framing, not only the best-fitting one, and very heavy prints (fa.unsure_short), once.
            or reason == fa.SURE_FRAMING
            # The same band read since: its crop read for another puzzle's grid, the page's other heading's
            # taken where the page swapped them (fa.other_grid_short, fa.swapped_heading), once.
            or reason == fa.OTHER_GRID_SHORT
            # A held puzzle whose own grid answers-only refused as another puzzle's through a neighbour's
            # stray held answers (or one dated on or after the page), its cached sure reading passing
            # wrong_grid now (fa.stray_grid): once, and again when a neighbour's held file moves.
            or reason == fa.STRAY_GRID
            # A held puzzle short whose grid the classifier cannot read (no sure framing), the uncrossed check
            # having dropped every answer an unread crossing left unchecked, whose cached reading gives a blank
            # light uncrossed keeps now (fa.unsure_uncrossed, fa.unsure_lone), once.
            or reason == fa.UNSURE_LONE
            # A held puzzle short whose grid read with no cell classified: a framing whose blocks are exactly
            # the image's most inked cells is sure since (trove_solution_ocr.blocks_ranked), once.
            or reason == fa.RANKED_BLOCKS
            # Likewise a grey print's grid whose blocks are its darkest cells blurred to a tone
            # (trove_solution_ocr.blurred_framing), once.
            or reason == fa.BLURRED_BLOCKS
            # Likewise a grid no framing's blocks judge, classified on the framing whose letters its reading
            # reads (trove_solution_ocr.lettered_framing), once.
            or reason == fa.LETTERED_BLOCKS
            # A blank light's VLM read against a held crossing the classifier reads its way (fa.classed_clash),
            # taken with the crossing re-read: the puzzles of fa.CLASSED_PUZZLES, once.
            or reason == fa.CLASSED_CLASH
            # A blank light's VLM name one clue word spells (trove_solution_ocr.word_spells), taken by spelt_word:
            # the puzzles of fa.ONE_WORD_PUZZLES, once.
            or reason == fa.ONE_WORD_SHORT
            # A blank light's VLM name the VLM and the classifier spelled alike on two puzzles or more
            # (fa.TWICE_NAMES), taken by twice_word: the puzzles of fa.TWICE_PUZZLES, once.
            or reason == fa.TWICE_READ
            # A blank light's VLM reply one crossing letter off, mended to that letter where the classifier
            # spells the mend and a print vouches for it (fa.crossed_word): the puzzles of fa.FORCED_PUZZLES, once.
            or reason == fa.FORCED_WORD
            # A blank light whose crossings leave one past answer the classifier allows (trove_solution_ocr.vouched_fit),
            # taken by clue_solved_reads as ours: the puzzles of fa.VOUCHED_PUZZLES, once.
            or reason == fa.VOUCHED_FIT
            # A blank light whose clue another committed puzzle prints again, its answer fitting the crossings
            # (trove_solution_ocr.clue_repeat), taken by clue_solved_reads as ours: the puzzles of fa.CLUE_REPEAT_PUZZLES, once.
            or reason == fa.CLUE_REPEATED
            # A puzzle whose solution heading prints in a late host (fa.LATE_SOLUTIONS) that links it since
            # (fa.late_linked, r37: 13 Times puzzles 1972-86 filed with every clue, none answered): once.
            or reason == fa.LATE_LINKED
            # A Gale Sunday Telegraph puzzle whose solution list (the issue a week on) links since, or filed with
            # every clue and no answers-only read tried (fa.sunday_listed): its held file answered by the list, once.
            or reason == fa.SUNDAY_LISTED
            # A puzzle with one blank light that has one fitting word its clue's definition links
            # (fa.one_blank_word, taken by clue_solved_reads as ours): fa.held_one_blank, once.
            or reason == fa.ONE_BLANK_FIT
            # A puzzle 1-5 short whose answers-only read took clue-solved fills and cut no late strip (late_strips
            # counted those lights blank, 6+): one blank light never asked (fa.final_unasked), once.
            or reason == fa.FINAL_STRIPS
            # A puzzle 6-14 short whose blank lights without a clue-read candidate were never asked (fa.blind_unasked): once.
            or reason == fa.BLIND_STRIPS
            # A puzzle short whose solution grid is a 1930 Times print page read with no cell classified
            # (fa.printed_short, PRINT_CLASSIFIED): once.
            or reason == fa.PRINTED_CELLS
            # A puzzle 1-5 short whose blank lights' plain strip asks were all refused (fa.prepped_unasked): asked
            # again as prepared strips (fa.prepped_strip), once.
            or reason == fa.PREPPED_STRIPS
            # A puzzle 1-2 lights short where a blank light's print-crossed letters leave one word of the lexicon and
            # the past answers (fa.held_printed_fit, taken by clue_solved_reads as ours, tagged), once.
            or reason == fa.PRINTED_FIT
            # A puzzle filed a number off its title and renumbered to it since: its answers were read off
            # the wrong number's grid (fa.renumbered). Ranked and answers-only (SOLUTION_FIXES) since 10-25,
            # but no evidence reason, so only_evidence dropped every one (33 Times puzzles, 2001-02), once.
            or reason == fa.RENUMBERED
            # A held file with a suspect clue whose answers-only reading went to --out (fa.suspect_held), once.
            or reason == fa.SUSPECT_HELD
            # A held file with every clue whose full read's answers went to --out, or whose write a mended
            # clue's fault refused (fa.unfiled_held), once.
            or reason == fa.UNFILED_HELD
            # A held file off a printed grid whose linked grid's reading reads a held answer otherwise
            # (an OCR slip), refused whole before settle_held (fa.held_clash), once.
            or reason == fa.HELD_CLASH
            # The other two answers_only rereads likely() predicts nothing for: a grid older code read short
            # (cells unclassified) for a puzzle held short from its page that short_again passes over (its
            # blocks under SURE_BLOCKS), and a held puzzle with a clue filed without its count. Paul 10-24:
            # ~670 and ~275 Times puzzles held every clue short of answers so, none planned. Each once: a
            # reread writes this solution_key; unenumerated_held wants a read before REREAD_UNENUMERATED.
            # Plain "solution short, its cells unclassified" (no puzzle answers_only can read) stays out.
            or reason in (fa.UNCLASSIFIED_HELD, "answers held back by a clue with no enumeration")
            # A page whose scan finds no title while the puzzle filed from it waits on its answers
            # (fa.held_titles: Paul 10-25, ~240 Times puzzles a host's heading names): answers-only, once.
            or reason == fa.HELD_TITLE
            # A held title's row left answerless before a host's heading linked it (fa.held_linked: failure shapes
            # r31, 17 Times puzzles 2-5 short, none planned): answers-only, no VLM ask, once.
            or reason == fa.HELD_LINKED
            # Such a held title's reread whose blank lights' strips its CPU-only read never asked (fa.held_strips:
            # 10-26, 172 Times puzzles 1-5 short, none planned): answers-only with the VLM, once.
            or reason == fa.HELD_STRIPS
            # One a HELD_TITLE reread read again after HELD_STRIPS' time with no ask (fa.held_asked: 10-27, 131
            # Times puzzles 1-5 short, 1950s 106, none planned): answers-only with the VLM, once.
            or reason == fa.HELD_ASKED
            or reason in fix_reasons.of("kept")  # a fix registered in tools/reasons/
            or reason.endswith(" cured since"))  # trove: the fix for the cause a read was refused for landed


#: Paul 10-22: ~1,500 Gale Times 2000-14 editions had no puzzle filed. 2007's 312 (each read once on 10-12,
#: ~10 down clues blank: the third clue column under the grid) were never reread: their reason is the blanket
#: "short Times page, its third clue column read since", which only_evidence dropped, and the 2008-13 pages
#: the same fix reread (10-18) no longer leave that column blank. Also ~270 pages of 2006-11 whose rescan
#: found a title the read never covered ("titles changed", no verdict: a puzzle never read). Each is concrete
#: evidence of a page that can file, so planned, for the years named here (widen them as each is read).
THREE_COLUMNS = fa.THREE_COLUMNS
THREE_COLUMNS_YEARS = fa.THREE_COLUMNS_YEARS
#: The Gale Times years whose "titles changed" rereads (a title no verdict covers) are planned.
NEW_TITLE_YEARS = (2000, 2014)
#: ...except these: Paul 10-22, of the ~86 2005-06 rereads started 08:23-09:30, every 2005 one (17) filed nothing and
#: every 2006 one that wrote only rewrote a puzzle already filed (the old scan's titles were false).
NEW_TITLE_SKIP_YEARS = (2005, 2006)


def year_evidence(unit):
    """Whether `unit` is a Gale Times reread planned for the page's own evidence (see THREE_COLUMNS):
    a short third-column page of THREE_COLUMNS_YEARS, or a "titles changed" one of NEW_TITLE_YEARS."""
    year = (unit.get("date") or "")[:4]
    if unit.get("paper") != "gale" or not year.isdigit():
        return False
    reason = unit.get("reason")
    if reason == THREE_COLUMNS:
        return THREE_COLUMNS_YEARS[0] <= int(year) <= THREE_COLUMNS_YEARS[1]
    return (reason == "titles changed" and NEW_TITLE_YEARS[0] <= int(year) <= NEW_TITLE_YEARS[1]
            and int(year) not in NEW_TITLE_SKIP_YEARS)


def blanket_rereads():
    return os.environ.get("CT_BLANKET_REREADS", "") not in ("", "0")


#: The blanket reasons of a read of a puzzle's short or missing printed solution: "solution short, ..." (the solution grid's code
#: moved: solution_current) and "scan stale, answers missing" (the scan's did).
SOLUTION_BLANKET = ("solution short", "scan stale, answers missing")


def supplies_answers(paper, unit, answerless=None):
    """Whether blanket read `unit` is kept for the answers it can fill: its reason is one of SOLUTION_BLANKET and its edition (its
    own page, or a page it needs) is the page of a filed puzzle with every clue and a blank answer, or prints such a puzzle's
    solution (solution_serving.supplies). 12-15: only_evidence dropped 1,763 of 1,766 such reads; 113 of them stood for puzzles
    lacking answers (50 their own). Once read by the code now in force the planner no longer gives the reason (fa's
    solution_current / scan_current compare the row's key with the code's), so it is kept only until then, and again only
    when that code moves (a fix for the failure): a read that filled nothing is not kept for ever."""
    return (unit.get("reason") or "").startswith(SOLUTION_BLANKET) and solution_serving.supplies(paper, unit, answerless) > 0


def only_evidence(paper, scans, reads, out=None):
    """`scans`, `reads` (fa.plan's units of one paper) without the blanket
    rereads, each kept read carrying "detail" (the puzzle and what the
    annotation or the refusal said); a scan stays when it is a first scan or a
    kept read waits on it."""
    # A read fa.likely() predicts to file a puzzle whole (e.g. "answers linked": a scan now links the
    # printed solution of a puzzle filed without answers) is evidence too. Paul 10-21: filling the
    # Times answers printed in the papers takes priority over the other papers.
    reads = [u for u in reads if evidence_reason(u["reason"]) or year_evidence(u) or fa.likely_gain(u) > 0
             or supplies_answers(paper, u)]
    # Paul 10-21: "The goal is to get the solutions to the puzzles that have all their clues already in
    # hand but no solutions." The Times scans kept for that are fa.HOST_SCAN's alone (planned by
    # fa.solution_hosts: the one issue printing such a puzzle's solution, OCR with no VLM ask); once
    # one links the heading the puzzle's read is due with "answers linked" likely (answers_only, 0
    # asks), which is evidence above. No scan of a read's own edition or the week after it is kept for
    # a Times read (it was cd3554e547d's, ~10,000 rescans).
    times = getattr(fa.FILERS.get(paper), "series", None) == fa.SERIES
    for u in reads:
        if year_evidence(u) and not u.get("detail"):
            u["detail"] = "a title no read covered" if u["reason"] == "titles changed" else "clues short of lights"
        if not evidence_reason(u["reason"]) and not u.get("detail"):
            u["detail"] = ", ".join(f"{k} x{n}" for k, n in sorted((u.get("likely") or {}).items()))
        if u["reason"] == "annotation asked" and not u.get("detail"):
            u["detail"] = _ASKED_WHY.get((paper, u["rel"]), "")
        if u["reason"] == "annotation asked" and (paper, u["rel"]) in _DOUBTED:
            u["doubted"] = True  # kept with the saved plan, so a restart's first walk still leads with it
    # Paul 10-22: the stale full scans of the editions in the week after a Times or Gale Times read
    # (its "needs" beyond its own page) were ~1,340 of the queue's 2,647 scans. A read needs its own
    # page scanned (prepare: SCAN_FIRST) and nothing else to file its puzzle; where the printed solution
    # is, is a HOST_SCAN's business once the puzzle is filed with every clue and no answers.
    if times:
        needed = {u["rel"] for u in reads if u["reason"] not in fa.STALE_SCAN and u["rel"] in (u.get("needs") or ())}
        week = {rel for u in reads if u["reason"] not in fa.STALE_SCAN for rel in u.get("needs") or ()} - needed
    else:
        needed = {rel for u in reads for rel in u.get("needs") or ()}
        week = set()
    gated = [u for u in scans if u["reason"] == "scan stale" and u["rel"] in week]
    scans = [u for u in scans if u["reason"] in ("never scanned", *fa.HOST_REASONS) or u["rel"] in needed]
    # The scans a year_evidence read waits on go with it (a "scan stale" scan is tier 2, so those reads, tier 1,
    # waited behind every other unit for the scan they need: 2007's 312 pages stood unread for that).
    # Paul 11-14: so do the scans a kept FIX_LANDED reread waits on (fix_landed_reread): 933 of the first 2,000
    # reads needed a scan at 1,000+ of 24,000 (SIDES_HEADED: none started in 6 h); fix_rereads_forward orders them.
    fixed = {rel for u in reads if year_evidence(u) or is_fix_reread(u) or u["reason"] in (fa.NO_TITLE_RESCAN, fa.INSET_GRID, fa.LONE_TITLE, fa.GF_TITLE, fa.FAILED_SCAN, fa.GF_UNREAD, fa.FOOTER_TITLE, fa.SMALL_TITLE, fa.HEADINGS_JOINED, fa.WINNERS_TITLE, fa.SUNDAY_NUMBER, fa.WINNERS_NUMBER, fa.SUNDAY_WEEKLY, fa.TELEQUICK, fa.TELEPAIR, fa.TELEPRIZE, fa.TELE_GRID, fa.TELEGRAPH_DATED, fa.GUARDIAN_SET, fa.FT_RIGHT, fa.TELEGRAPH_NEXT_DAY, fa.TELEGRAPH_HOSTED, fa.TELEGRAPH_PRIZE_DAY, fa.TELEGRAPH_SATURDAY, fa.TELEGRAPH_WHOLE, fa.INDEPENDENT_HEADINGS, fa.IOS_TITLES, fa.IOS_ENTRY_LINES, fa.SUNTEL_BY, fa.SUNTEL_BARE, fa.FT_HEADINGS, fa.FT_SMALL_TEXT, fa.FT_TITLE_GLUED, fa.FT_NOISY_TITLE, fa.FT_NOISY_TITLE)
             for rel in u.get("needs") or ()}
    scans = [{**u, "fix": True} if u["rel"] in fixed and u["reason"] == "scan stale" else u for u in scans]
    if gated and out is not None:
        out.append(f"{paper}: left out {len(gated)} stale scans of editions only in the week after a kept read "
                   f"(its own page's scan is kept; a solution host's is planned by fa.solution_hosts)")
    return scans, reads


#: Seconds a plan waits out a hold on a paper's ledger before it leaves the paper out. Every unit's
#: row (scan_queue.append) takes the same lock for its write, so with ~20 units running a wait of 0
#: met one now and then: 10-27 08:37:55 a plan left all of gale out ("a run holds filed-gale.lock"),
#: ~9,250 Gale Times reads with every DASH_JOINED/OLD_FORM and ~1,280 lost-write reread, and that
#: plan was kept (plan_file) and run from. A batch run holding it throughout outlasts this.
PLAN_HOLD_WAIT = 20

#: A paper whose ledger is held past PLAN_HOLD_WAIT is planned after every other paper, its ledger looked at
#: again for this many PLAN_HOLD_WAITs, and left out only if it is held still. 11-16: about one plan in five
#: left out Times, Telegraph, Guardian, FT and the Gale papers (archive_org_editions/filed.jsonl, one ledger
#: and one lock for all of them; "planned: 0 scans, 2979 reads"), each after its own 20 s wait, twice
#: (plan_inputs, _plan), while a restart's ledger_upkeep re-keyed that ledger once per paper (3-5 min held);
#: the partial plan was kept and run from for ~20 min.
PLAN_HOLD_RETRY = 6

#: {lock path: held} of ledger_held within one plan() (cleared as it starts): papers sharing a ledger (and
#: plan_inputs then _plan) wait on its lock once, not once each.
_HELD_SEEN = {}


def ledger_held(ledger, wait=None):
    """Whether a batch run holds `ledger` (scan_queue.held after PLAN_HOLD_WAIT), not a unit's write; the
    answer this plan already had for its lock (_HELD_SEEN) unless `wait` (seconds) asks it again."""
    path = str(scan_queue.lock_path(ledger))
    if wait is None and path in _HELD_SEEN:
        return _HELD_SEEN[path]
    _HELD_SEEN[path] = held = bool(scan_queue.held(ledger, PLAN_HOLD_WAIT if wait is None else wait))
    return held


def plan_inputs(papers, cache, reread, asked):
    """(key, stamps, extra): what a plan of `papers` is made of, each cheap to
    read (stats, one listing per series, one VLM probe). `key` is the request
    (papers, cache, reread, CT_NEWEST_FIRST); `stamps` each archive paper's
    fa.plan_stamp and whether a run holds its ledger (None for any: not told
    cheaply, as off the media disk); `extra` the Listener's and Trove's units
    (small, and Trove's kept for TROVE_REPLAN seconds on their own)."""
    key = (tuple(papers), str(cache), reread, tuple(sorted(newest_first_papers())), blanket_rereads())
    stamps = {}
    for k in papers:
        if k in ("listener", "trove"):
            continue
        paper = fa.FILERS[k]
        stamp = fa.plan_stamp(paper, cache, reread, asked.get(k, ()))
        stamps[k] = None if stamp is None else (stamp, ledger_held(fa.ledger_of(cache, paper)))
    extra = {}
    if "listener" in papers:
        extra["listener"] = gale_mephisto_read.plan() + gale_jumbo_read.plan() + gale_tls_read.plan_back() + gale_tls_read.plan() + gale_listener.plan() + gale_listener.plan_rejoin()
    if "trove" in papers:
        led = media_manifest.trove_ledger(ftp.CACHE)
        trove_held = ledger_held(led)
        extra["trove"] = (trove_held, None if trove_held else trove_plan(reread, asked.get("trove", ())))
    return key, stamps, extra


def _plan_kept(papers, cache, reread, out):
    """_plan's answer, the last whole plan's lists themselves while nothing it
    is made of moved (plan_inputs equal, and under fa.PLAN_REUSE seconds old,
    fa's own backstop): the queue is built once and consumed (dispatch drops
    each unit it has tried), not derived again each tick. Any input moving
    (a ledger row, a new scan or fetch, filed puzzles, the scan code, the
    VLM, the request, CT_NEWEST_FIRST) derives it again, whole, as before:
    each paper through fa's own per-paper memo, so only what moved is worked
    out."""
    asked = asked_planned()
    if per_paper():  # a fresh child has no last plan to reuse; each paper's child stamps its own
        key, stamps, extra = (tuple(papers), str(cache), reread, tuple(sorted(newest_first_papers())), blanket_rereads()), {}, {}
    else:
        key, stamps, extra = plan_inputs(papers, cache, reread, asked)
    last = _QUEUE.get("last")
    if (not per_paper() and last is not None and last["key"] == key and None not in stamps.values() and last["stamps"] == stamps
            and last["extra"] == extra and time.monotonic() - last["made"] < fa.PLAN_REUSE):
        if out is not None:
            out.extend(last["notes"])
        return last["result"]
    notes = []
    result = _plan(papers, cache, reread, notes, asked, stamps)
    # An edition dated before cryptics existed (cryptic_epoch) can file nothing: neither scanned nor read. Left out
    # here, before the lists are kept, so a plan that reuses them hands back the same lists, not filtered copies.
    # LAST_PAPERS' units go behind here for the same reason.
    result = behind_last((cryptic_epoch.without_early(result[0]), cryptic_epoch.without_early(result[1]), *result[2:]))
    if out is not None:
        out.extend(notes)
    # Notes about a slow plan describe that plan, not the one that reuses it.
    _QUEUE["last"] = {"key": key, "stamps": stamps, "extra": extra, "made": time.monotonic(), "result": result,
                      "notes": [n for n in notes if not n.startswith("slow plan")]}
    return result


def saved_paper_plan(key, cache, reread, asked, stamps, out=None):
    """fa.plan(key's paper)'s raw answer (scans, reads) from the plan this paper's last pass saved (plan_saved) when
    nothing it is made of moved, else from fa.plan itself, saved as it lands: so a restart, a reload or a killed plan
    child in the middle of a pass continues with the papers already planned instead of starting over. Any trouble with
    the saved files plans the paper as before (CT_PLAN_SAVED=0: always)."""
    paper = fa.FILERS[key]
    stamp = (stamps or {}).get(key)
    stamp = stamp[0] if stamp else None
    try:
        got = plan_saved.reuse(key, cache, reread, asked, stamp,
                               rows=lambda: [{}, *fa._planned_known(fa.ledger_of(cache, paper)).values()])
    except Exception:
        got = None
    if got is not None:
        sc, rd, dirs, note = got
        if dirs is not None:
            fa._PLANNED_DIRS[(str(cache), paper.key)] = dirs
            if out is not None:
                out.append(note)
            return sc, rd
    if out is not None and plan_saved.why_not() not in ("", "none saved", "CT_PLAN_SAVED=0"):
        out.append(f"{key}: saved plan not taken ({plan_saved.why_not()}); planned afresh")
    # In a plan child's own child (it exits with the plan): each edition's verdicts the last fresh plan worked out stand while its
    # row, held puzzles and reasons are as they were (plan_verdicts), so only what a push moved is asked of the reasons again.
    verdicts = None
    if _OWN_CHILD[0]:
        try:
            verdicts = plan_verdicts.begin(fa, paper, cache, reread, fa.ledger_of(cache, paper), stamp, out)
        except Exception as e:
            log(f"{key}: saved verdicts not read ({type(e).__name__}: {e}); planned afresh")
    sc, rd = fa.plan(paper, cache, reread=reread, asked=asked)
    rd = trial_also(rd, cache, paper)
    try:
        plan_saved.save(key, cache, reread, asked, stamp, fa.ledger_of(cache, paper), sc, rd,
                        fa._PLANNED_DIRS.get((str(cache), paper.key)))
    except Exception:
        pass
    if verdicts is not None:
        try:
            verdicts.finish(out)
        except Exception:
            verdicts.uninstall()
    return sc, rd


def _plan(papers, cache, reread, out, asked=None, stamps=None):
    asked = _asked() if asked is None else asked
    scans, reads = [], []
    blanket = blanket_rereads()
    if vlm_reader.unconfigured() and out is not None:
        out.append(f"VLM NOT CONFIGURED: {vlm_reader.UNCONFIGURED}; treated as VLM down, "
                   "reads that need it wait (an explicitly empty VLM_READER_URL is the OCR-only opt-out)")
    began, took, later = time.monotonic(), {}, []

    # Papers planned together (plan_parallel), the longest-measured first; each one's answer and notes are taken at
    # its own place in `papers`, so the lists, the notes and what by_urgency sorts are what one at a time gave.
    batch, batch_notes = None, {}
    if parallel_papers():
        mine = [key for key in papers if key not in ("listener", "trove") and key in fa.FILERS
                and not ledger_held(fa.ledger_of(cache, fa.FILERS[key]))]
        if len(mine) > 1:
            def planned_here(key):
                batch_notes[key] = []
                return planned_paper(key, cache, reread, asked.get(key, ()), stamps, batch_notes[key])
            batch = plan_parallel.Batch(mine, planned_here, order=plan_parallel.largest_first(mine, plan_parallel.recall()))

    def paper_units(k, key, use_batch=False):
        if use_batch and batch is not None and key in batch.done:
            sc, rd = batch.result(key)
            if out is not None:
                out.extend(batch_notes.get(key, ()))
        else:
            sc, rd = planned_paper(key, cache, reread, asked.get(key, ()), stamps, out)
        if not per_paper():
            shed_words()
        if not blanket:
            sc, rd = only_evidence(key, sc, rd, out)
        scans.extend((u["rank"], k, n, u) for n, u in enumerate(sc))
        reads.extend((u["rank"], k, n, u) for n, u in enumerate(rd))

    for k, key in enumerate(papers):
        took[key] = time.monotonic()
        if key == "listener":
            made = [{**u, "kind": "read", "paper": "listener"} for u in own_child("listener", listener_units)]
            doubt_listener_reads(made)  # the stamp the queue process starts from (the plan fork's _DOUBTED does not reach it)
            reads += [(u["rank"], k, n, u) for n, u in enumerate(made) if blanket or evidence_reason(u["reason"])]
            continue
        if key == "trove":
            led = media_manifest.trove_ledger(ftp.CACHE)
            if ledger_held(led):
                if out is not None:
                    out.append(f"trove: a run holds {led.with_suffix('.lock')}; left out")
                continue
            _, tr = (None, own_child("trove", lambda: trove_plan(reread, asked.get("trove", ()))))
            if not blanket:
                _, tr = only_evidence("trove", [], tr)
            reads += [(u["rank"], k, n, u) for n, u in enumerate(tr)]
            continue
        if ledger_held(fa.ledger_of(cache, fa.FILERS[key])):
            later.append((k, key, len(out) if out is not None else 0))  # after the others (PLAN_HOLD_RETRY)
            continue
        paper_units(k, key, use_batch=True)
    # A held ledger once more, each lock once, after every other paper: a restart's upkeep or a convoy of
    # unit writes is over by now, and only a run holding it still (a batch run's) leaves its papers out.
    asked_again, gone = set(), 0
    for k, key, at in later:
        ledger = fa.ledger_of(cache, fa.FILERS[key])
        lock = str(scan_queue.lock_path(ledger))
        took[f"{key} (held)"] = time.monotonic()
        held = ledger_held(ledger, None if lock in asked_again else PLAN_HOLD_RETRY * PLAN_HOLD_WAIT)
        asked_again.add(lock)
        if not held:
            paper_units(k, key)
        elif out is not None:
            out.insert(at + gone, f"{key}: a run holds {lock}; left out")
            gone += 1
    scans, reads = hold_refusal_rereads(scans, reads, out)
    scans, reads = hold_low_yield_eras(scans, reads, out)
    scans, reads = solution_serving.tag(scans, reads)
    scans = mark_solution_waits(scans, reads)
    ended = time.monotonic()
    if per_paper():  # what each child took, to start the longest first next time (plan_parallel.largest_first)
        plan_parallel.remember({n: st["secs"] for n, st in list(_CHILD_STATS) if n in fa.FILERS})
    if out is not None and ended - began >= SLOW_PLAN:
        out.append(slow_plan_note(took, ended, began))
    reads_only = [t[3] for t in reads]
    return (by_urgency(scans, serves=solution_needs(reads_only), fixing=fixing_needs(reads_only),
                       newest=fixing_needs(reads_only, newest_only=True)),
            by_urgency(reads))


def fixing_needs(reads, newest_only=False):
    """The (paper, rel) of every edition a newest-first paper's fix reread (fixing_work) waits on: its own
    and its needs. by_urgency puts the scans of these first of all, with those rereads."""
    named = newest_first_papers()
    return {(u["paper"], rel) for u in reads if u.get("paper") in named and (newest_fix(u) if newest_only else fixing_work(u))
            for rel in [u["rel"], *(u.get("needs") or ())]}


#: How many of UNFILED_FIRST's last reasons (the newest fixes) go ahead of the other fix rereads.
#: Paul 10-28: "Things you're fixing should be at the front of the queue": r35's VOUCHED_FIT units stood
#: at plan places 649-1065 behind ~1,200 older fix rereads, none started in the hours since it shipped.
NEWEST_FIX_COUNT = 1


def newest_fix(unit):
    """Whether `unit` is a reread for one of the newest fixes (the last NEWEST_FIX_COUNT of UNFILED_FIRST)."""
    return unit.get("reason") in UNFILED_FIRST[-NEWEST_FIX_COUNT:]


def fixing_work(unit):
    """Whether `unit` rereads a page for a reader fix just shipped (UNFILED_FIRST: a page held back
    unfiled whose failure shape a fix since reads, or a lost write)."""
    return unit.get("reason") in UNFILED_FIRST


def solution_needs(reads):
    """The (paper, rel) of every edition a newest-first paper's solution read (times_solution_work)
    waits on: its own and its needs. by_urgency puts the scans of these first with that work: on 10-24
    3,528 such rereads waited on their own stale scan, 3,385 of those scans past 5,000 in the scan list."""
    named = newest_first_papers()
    return {(u["paper"], rel) for u in reads if u.get("paper") in named and (times_solution_work(u) or solution_unit(u))
            for rel in [u["rel"], *(u.get("needs") or ())]}


#: Reasons of a puzzle never read or scanned: new work, filed before any refusal is read again.
NEW_WORK = ("never read", "never scanned", "never read (Gale fetch)", "just laid out")
#: Rereads whose refusal was an input not yet fetched, the input there since: a first real read of
#: the page, not a bet on a code fix, so hold_refusal_rereads keeps them like never-read work (11-27:
#: 2,697 Canberra Times articles refused "zones-not-fetched" waited behind every never-read unit after
#: their clue-column images arrived; no Trove read started from 11-03 on).
INPUT_ARRIVED = (ftp.ZONES_ARRIVED,)


#: Title and heading rescans of a fix: pages scanned wrong, so as good as never read; never refusal rereads,
#: so hold_refusal_rereads leaves them at the front while never-read work remains.
TITLE_RESCANS = (fa.HEADINGS_JOINED, fa.WINNERS_TITLE, fa.SUNDAY_NUMBER, fa.WINNERS_NUMBER, fa.SUNDAY_WEEKLY, fa.TELEQUICK, fa.TELEPAIR, fa.TELEPRIZE, fa.TELE_GRID, fa.TELEGRAPH_DATED, fa.GUARDIAN_SET, fa.FT_RIGHT, fa.TELEGRAPH_NEXT_DAY, fa.TELEGRAPH_HOSTED, fa.TELEGRAPH_PRIZE_DAY, fa.TELEGRAPH_SATURDAY, fa.TELEGRAPH_WHOLE, fa.INDEPENDENT_HEADINGS, fa.IOS_TITLES, fa.IOS_ENTRY_LINES, fa.SUNTEL_BY, fa.SUNTEL_BARE, fa.FT_HEADINGS, fa.FT_SMALL_TEXT, fa.FT_TITLE_GLUED, fa.FT_NOISY_TITLE, fa.FT_NOISY_TITLE)


def refusal_reread(reason):
    return reason not in TITLE_RESCANS and (
        reason.endswith(" cured since") or reason in FIX_LANDED
        or (reason.startswith("refused ") and reason.endswith(" before its fix")))


#: Refusal rereads whose cause a 10-PAGE CANARY proved fixed: they skip the hold below and
#: are ordered (by_urgency) right after the never-read units of the CT_NEWEST_FIRST papers,
#: alongside other papers' never-read work, ahead of every other reread. One tuple per case:
#: (paper key, refusal cause as in "refused <cause> before its fix", first year, last year, note).
#: RULE: add a line only after a 10-page canary of that cause and era was read with the
#: current code and mostly parsed; the note records the date and the canary's result.
CANARY_PROVEN = (
    ("gale", "no-reading-parses", 1960, 1966, "10-18 canary: 20 of 22 sample pages parsed"),
    ("gale", "no-reading-parses", 2005, 2006, "10-18 canary: 20 of 22 sample pages parsed"),
    # cause "unfiled" is the reason "unfiled before its fix" (a page written with blank clues).
    ("gale", "unfiled", 2005, 2006, "10-20 canary: 8 of 10 Dec 2005 pages read complete, 0 uncached VLM asks"),
    ("ft", "unfiled", 1986, 1986, "10-20 canary: 4 of 5 pages read complete, 0 uncached VLM asks"),
    ("gale", "no-reading-parses", 1950, 1959, "10-21 canary: 8 of 9 1950s pages parsed from OCR alone (was 0 of 6), 0 VLM asks"),
    ("gale", "unfiled", 1950, 1959, "10-21 canary: 8 of 10 one-blank 1950s pages read complete from OCR alone (was 0 of 10), 4 of 4 filed pages still complete"),
    # Since 10-24 unfiled_blank leaves out a puzzle already filed with every clue, so these are pages never filed.
    ("gale", "unfiled", 1945, 1949, "10-24 canary: 3 of 8 never-filed 1945-48 pages filed whole (was 0), blanks 32 -> 5 "
                                    "on the 6 written, 1 refused, 1 found nothing; 51 live rereads since 10-22: blanks 366 -> 24"),
    # 11-09: the Gale Sunday Telegraph's clue-column rereads were held behind its own 202 never-read and 182 never-scanned
    # units (hold_refusal_rereads: 0 of either reason in the plan). Live SUNDAY_SIDES rereads: 84 of 173 pages gained clue
    # lists (was 0 of 173), 8 filed; SUNDAY_RIGHT is 11 rows, a run too small to hold.
    ("galesundaytelegraph", fa.SUNDAY_SIDES, 1987, 1998, "11-09 live: 84 of 173 reread pages gained clue lists (was 0), 8 filed"),
    ("galesundaytelegraph", fa.SUNDAY_RIGHT, 1987, 1998, "11-09: 11 rows, the crop right of the grid; its own canary"),
    # 11-10: 59 filed Sunday Telegraph puzzles of 1972-77 carry the Quickie clue set (census of sundaytel-580..859, 1.4 to 2.2
    # words a clue): wrong files, so the reread stands whatever the paper's refusal hold.
    ("galesundaytelegraph", fa.QUICK_SET, 1972, 1977, "11-10 census: 59 filed puzzles carry the Quickie set, not the cryptic"),
    ("galesundaytelegraph", fa.QUICK_HELD, 1972, 1977, "11-10: QUICK_SET rereads read the cryptic clues but decide() kept the Quickie file; wrong files, own canary"),
    # 11-09: SUNDAY_LISTED was held by this very hold (0 in the plan; 45 due once the crop headings link): an
    # answers-only reread of a held file from the next issue's text lists, no clue-column read.
    ("galesundaytelegraph", fa.SUNDAY_LISTED, 1987, 1998, "11-09: answers-only from the printed text lists, 45 due"),
)


#: Refusal rereads that a canary or live reading showed still fail: held even for the
#: CT_NEWEST_FIRST papers, until the cause is fixed. Same tuple shape as CANARY_PROVEN.
CANARY_FAILED = (
    # Paul 10-21: "Why are we rereading times when all we want is their solutions": these reread the
    # clue pages, and live they rewrote the same blanks (~350 writes an hour, 5 new filings).
    # 10-24: most were puzzles already filed whole (now left out by unfiled_blank); a canary of 4 never-filed
    # 1974-84 pages filed 2 (times-13689, -15170), cut 1 from 8 blanks to 1, and left 1 worse (9 blanks -> 26:
    # its clues laid on no light, nothing written). Under the 10-page rule: ~116 such pages left to sample.
    ("times", "unfiled", 1785, 2100, "10-21 live: ~350 writes/h made 5 new filings; 10-24 canary 2 of 4 filed"),
    ("gale", "unfiled", 1785, 1944, "10-20 canary: 1 of 3 1945-49 pages with blanks improved (1945-49 proven 10-24)"),
)


def canary_failed(unit):
    """The CANARY_FAILED note of a refusal reread `unit`, or None."""
    return canary_match(unit, CANARY_FAILED)


def canary_proven(unit):
    """The CANARY_PROVEN note of a refusal reread `unit`, or None."""
    return canary_match(unit, CANARY_PROVEN)


def canary_match(unit, table):
    reason, year = unit.get("reason") or "", (unit.get("date") or "")[:4]
    if not year.isdigit():
        return None
    for paper, cause, first, last, note in table:
        # A cause naming its whole reason (one with a space: fa.UNFILED_MODERN) is that reason.
        want = "unfiled before its fix" if cause == "unfiled" else cause if " " in cause else f"refused {cause} before its fix"
        if (unit.get("paper") == paper and reason == want
                and first <= int(year) <= last):
            return note
    return None


def refusal_rereads_wanted():
    return os.environ.get("CT_REFUSAL_REREADS", "") not in ("", "0")


def hold_refusal_rereads(scans, reads, out=None):
    """(scans, reads) (_plan's (rank, k, n, unit) tuples) without the refusal
    rereads while the plan holds any never-read or never-scanned unit: they
    spend the one-slot VLM that new puzzles wait for. "annotation asked"
    rereads stay (concrete bug evidence), as do scans a kept read needs; a
    scan only a held read needed goes too. CT_REFUSAL_REREADS=1 keeps all.
    One note says how many were held and why."""
    new = any(u["reason"] in NEW_WORK for _, _, _, u in scans + reads)
    proven = [t for t in reads if refusal_reread(t[3]["reason"]) and canary_proven(t[3])]
    if proven and out is not None:
        for note in dict.fromkeys(canary_proven(t[3]) for t in proven):
            out.append(f"canary-proven rereads: kept {sum(canary_proven(t[3]) == note for t in proven)} ({note})")
    # CT_NEWEST_FIRST papers' refusal rereads are never held: Paul 10-21, "Read the remaining times
    # puzzles before doing ft" (their never-read pages ran out; ~1,200 rereads waited behind FT's).
    named = newest_first_papers()
    # Nor are the Listener's: read on local OCR in their own pool (LISTENER_WORKERS), they ask no VLM, so
    # holding them saved the VLM nothing. Held, its 619 pages read before the paragraph-list fixes
    # (CLUES_FIX) waited behind 2,858 never-read ones (~110 h of its pool, 10-24), and no Listener filed.
    # Nor are the named fixes' (reason in FIX_LANDED): Paul 11-13, "Things you're fixing should be at the front
    # of the queue". 3,548 of them (SIDES_READ, INDY_LINKS, SUNDAY_GRID, ...) were held behind 23,941 never-read
    # units, 0 in the plan. Only the generic "... cured since" / "refused X before its fix" rereads are held.
    # Nor a crash's (11-23): a crashed page was never read at all, and its crash was fixed in code
    # (Gale Independent 1999-02..03's 30 pages waited behind every never-read unit after placed()'s fix).
    held = [t for t in reads if refusal_reread(t[3]["reason"]) and not canary_proven(t[3])
            and t[3]["reason"] != "refused crashed before its fix" and t[3]["reason"] not in INPUT_ARRIVED
            and not (t[3]["reason"] in FIX_LANDED and not t[3]["reason"].endswith((" before its fix", " cured since")))
            and t[3]["paper"] != "listener" and (t[3]["paper"] not in named or canary_failed(t[3]))]
    if not held:
        return scans, reads
    if refusal_rereads_wanted():
        if out is not None:
            out.append(f"refusal rereads: {len(held)} kept (CT_REFUSAL_REREADS=1)")
        return scans, reads
    if not new:
        if out is not None:
            out.append(f"refusal rereads: {len(held)} kept, no never-read or never-scanned unit left")
        return scans, reads
    # (by identity: each tuple is its (paper's place, plan's place) alone, so == meant `is`; a list's `in` was held x reads dict compares)
    held_ids = {id(t) for t in held}
    reads = [t for t in reads if id(t) not in held_ids]
    kept = {(t[3]["paper"], rel) for t in reads for rel in t[3].get("needs") or ()}
    gone = {(t[3]["paper"], rel) for t in held for rel in t[3].get("needs") or ()} - kept
    before = len(scans)
    scans = [t for t in scans if t[3]["reason"] in NEW_WORK or (t[3]["paper"], t[3]["rel"]) not in gone]
    if out is not None:
        out.append(f"refusal rereads: held {len(held)} (and {before - len(scans)} scans only they needed) "
                   f"while never-read or never-scanned units remain; CT_REFUSAL_REREADS=1 restores them")
    return scans, reads


#: Trove print years whose never-read articles file rarely: measured on
#: trove-filed.jsonl (articles read, not skipped; filed = a puzzle id and no
#: refusal), 1973-1989 file 306 of 4331 reads (7.1%; per year 1973 9%, 1974 3%,
#: 1975 14%, 1976 4%, 1977 9%, 1978 0.5%, 1979 18%, 1980 14%, 1981 5%, 1982 1%,
#: 1983 19%, 1984 6%, 1985-1989 0.6-17%), the rest "zones-not-fetched" and
#: "no-grid". Every other year is above 20% (1972 39%, 1990 29%, 1992+ 32-54%);
#: 1968 and 1971 dip on 63 and 46 reads but 1967-1970 average higher, so they stay.
LOW_YIELD_YEARS = range(1973, 1990)


def low_yield_eras_held():
    return os.environ.get("CT_LOW_YIELD_ERAS", "") not in ("", "0")


def low_yield_trove(unit):
    return (unit["paper"] == "trove" and unit["reason"] in NEW_WORK
            and unit.get("date", "")[:4].isdigit() and int(unit["date"][:4]) in LOW_YIELD_YEARS)


def hold_low_yield_eras(scans, reads, out=None):
    """(scans, reads) without the never-read Trove articles of LOW_YIELD_YEARS
    while the plan holds any other never-read or never-scanned unit: they
    spend the one-slot VLM on articles that mostly refuse. Once only they
    are left they come back. CT_LOW_YIELD_ERAS=1 keeps them. One note says how many."""
    held = [t for t in reads if low_yield_trove(t[3])]
    if not held:
        return scans, reads
    if low_yield_eras_held():
        if out is not None:
            out.append(f"low-yield eras: {len(held)} kept (CT_LOW_YIELD_ERAS=1)")
        return scans, reads
    if not any(u["reason"] in NEW_WORK for _, _, _, u in scans + reads if not low_yield_trove(u)):
        if out is not None:
            out.append(f"low-yield eras: {len(held)} kept, no other never-read or never-scanned unit left")
        return scans, reads
    if out is not None:
        out.append(f"low-yield eras: held {len(held)} never-read Trove articles of {LOW_YIELD_YEARS[0]}-{LOW_YIELD_YEARS[-1]} "
                   f"(filing yield under 20%) while other never-read or never-scanned units remain; "
                   f"CT_LOW_YIELD_ERAS=1 restores them")
    held_ids = {id(t) for t in held}
    return scans, [t for t in reads if id(t) not in held_ids]


#: A plan of the papers that takes this many seconds says, in its notes, what each paper cost.
SLOW_PLAN = 30


def slow_plan_note(starts, ended, began):
    """The note a slow plan logs: the whole in seconds and the three papers
    that took the most (a paper's span is from its start to the next's)."""
    stamps = list(starts.items())
    spans = sorted(((nxt - at, key) for (key, at), (_, nxt) in zip(stamps, [*stamps[1:], (None, ended)])), reverse=True)
    return (f"slow plan: papers took {ended - began:.0f}s; "
            + ", ".join(f"{key} {s:.0f}s" for s, key in spans[:3]))


def fresh(papers, cache=fa.CACHE, now=None):
    """(scan units, read units) of the editions of `papers` laid out in the
    last fa.FRESH seconds with no reading of their current files, each the
    latest laid out first, ranked fa.RANKS["just laid out"]; found without a
    plan, so dispatch starts them ahead of everything planned however long
    the planner takes. On the media disk the editions come off the edition
    manifests (media_manifest.edition_rows: the fetcher and gale_inbox append
    a row as they lay one out), so this 30 s tick lists and stats nothing
    there. A read needs its own scan and those of the fresh editions
    dated SOLUTION_DAYS after it (where its solution prints)."""
    now = time.time() if now is None else now
    cache = Path(cache)
    if media_manifest.on_media(cache):
        # The edition manifests' rows laid out within FRESH, never a listing.
        laid = [(row["at"], cache / rel) for rel, row in media_manifest.edition_rows().items()
                if now - row.get("at", 0) <= fa.FRESH and "/" in rel]
    else:
        laid = _laid_out_listed(cache, now)
    rank = fa.RANKS["just laid out"]
    scans, reads = [], []
    for key in papers:
        paper = fa.FILERS.get(key)
        if paper is None or key in LAST_PAPERS:  # LAST_PAPERS read behind the plan, never ahead of it as just laid out
            continue
        found, rows = [], None
        for staged, d in laid:
            if not any(p.item.match(d.parent.name) for p in (paper, *paper.also)):
                continue
            rows = ledger_retry(fa.standing, paper, cache) if rows is None else rows
            row = rows.get(f"{d.parent.name}/{d.name}") or {}
            try:
                if "inputs" not in row or row.get("filesHash") != fa.input_hash(d):
                    found.append((staged, d))
            except OSError:
                continue
        found.sort(key=lambda t: t[0], reverse=True)
        dirs = [d for _, d in found]
        planned = fa._PLANNED_DIRS.get((str(cache), key))
        known_dirs = set(planned) if planned is not None and dirs else None
        if known_dirs is not None and not set(dirs) <= known_dirs:
            # A read prepared here (brief) finds its solution among them.
            fa._PLANNED_DIRS[(str(cache), key)] = [*planned, *(d for d in dirs if d not in known_dirs)]
        rel = {d: f"{d.parent.name}/{d.name}" for d in dirs}

        def needs(d, dirs=dirs, rel=rel):
            day = fa.edition_date(d)
            after = [o for o in dirs if day and fa.edition_date(o)
                     and day < fa.edition_date(o) <= day + datetime.timedelta(days=fa.SOLUTION_DAYS)]
            return [rel[d]] + [rel[o] for o in after]
        scans += [{"kind": "scan", "paper": key, "rel": rel[d], "rank": rank, "date": fa.day_of(d),
                   "reason": "just laid out"} for d in dirs]
        reads += [{"kind": "read", "paper": key, "rel": rel[d], "rank": rank, "date": fa.day_of(d),
                   "reason": "just laid out", "needs": needs(d), "force": False} for d in dirs]
    return scans, reads


def _laid_out_listed(cache, now):
    """fresh's [(staged_at, edition dir)] laid out within fa.FRESH of a folder
    off the media disk (a test's), listed: only items moved within FRESH are
    looked in (laying an edition out renames or makes a dir in its item)."""
    try:
        names = os.listdir(cache)
    except OSError:
        return []
    out = []
    for name in names:
        try:
            if now - (cache / name).stat().st_mtime > fa.FRESH:
                continue
            editions = os.listdir(cache / name)
        except OSError:
            continue
        for e in editions:
            try:
                staged = fa.staged_at(cache / name / e)
            except OSError:
                continue
            if now - staged <= fa.FRESH:
                out.append((staged, cache / name / e))
    return out


def alternate(a, b):
    """The items of `a` and `b` taken one from each in turn, the longer's tail last."""
    out = [x for pair in zip(a, b) for x in pair]
    return out + a[len(b):] + b[len(a):]


def back_first(units, prefix):
    """`units` with those whose rel opens with `prefix` first, each group in its order."""
    mine = [u for u in units if str(u.get("rel", "")).startswith(prefix)]
    return mine + [u for u in units if not str(u.get("rel", "")).startswith(prefix)]


def jumbo_tls_alternate(units, jumbo_prefix, tls_prefix):
    """`units` with the Jumbo's and the TLS's taken one for one first, then the rest, each in its order."""
    jumbo = [u for u in units if str(u.get("rel", "")).startswith(jumbo_prefix)]
    tls = [u for u in units if str(u.get("rel", "")).startswith(tls_prefix)]
    taken = {id(u) for u in jumbo + tls}
    rest = [u for u in units if id(u) not in taken]
    return alternate(tls, jumbo) + rest


#: 11-07/08: ~24 h went to Gale Telegraph 1990-91, FT 1999-2000, Independent 2008-09 and Sunday Times 1987,
#: nearly every unit ending "checked, no puzzle" or "nothing filed (vlm 0)", while productive work waited.
#: A (paper, year) band whose last BAND_RUN completed units in a row found no puzzle and filed nothing goes
#: behind the other units of its rank (never dropped, never the Times'); it is back in order when any unit of
#: it files, or after BAND_HOURS.
BAND_RUN = 20
BAND_HOURS = 4
PAPER_RUN = 25
PAPER_HOURS = 3


def band_of(unit):
    """(paper, year) of `unit`, or None when its edition has no date to read."""
    m = re.search(r"(\d{4})-\d\d-\d\d", unit.get("rel") or "") or re.match(r"(\d{4})", unit.get("date") or "")
    return (unit.get("paper"), m.group(1)) if m else None


class BandYield:
    """The recent outcomes of the units this process ended, per band (band_of): the run of them in a row that
    found no puzzle and filed nothing, and the bands demoted for it (demoted())."""

    def __init__(self, run=BAND_RUN, hours=BAND_HOURS, clock=time.monotonic, paper_run=PAPER_RUN,
                 paper_hours=PAPER_HOURS, reason_path=None):
        self.run, self.span, self.clock = run, hours * 3600, clock
        self.paper_run, self.paper_span = paper_run, paper_hours * 3600
        self.zero, self.since = {}, {}
        self.paper_zero, self.paper_since = {}, {}
        self.reason_zero, self.reason_since = {}, {}
        self.reason_path, self.reason_loaded = reason_path, False
        self.lock = threading.Lock()

    def noted(self, unit, puzzles, filed, whole=None):
        """A completed unit of `unit`'s band found `puzzles` puzzles and filed or updated `filed`, `whole` of
        them complete (unset: all of them)."""
        if is_fix_reread(unit):
            # Paul 11-14: fixes go first. A fix reread is demoted per reason (reason_noted), never by its
            # paper or band: 37 SIDES_HEADED reads sat ~10 h behind the Telegraph's demotion. 12-01: this ran
            # after the Times early return below, so Times fix rereads never demoted: three reasons read 122
            # Gale Times pages in 6 h (CPU-only, ~40 min each, every slot) and wrote none.
            if unit.get("kind") == "read":
                with self.lock:
                    self.reason_noted(unit, whole if whole is not None else filed, filed)
            return
        band = band_of(unit)
        if band is None or unit.get("paper") == "times":
            return
        with self.lock:
            self.paper_noted(unit, filed if whole is None else whole)
            if filed:
                self.zero[band] = 0
                if self.since.pop(band, None) is not None:
                    log(f"{band[0]} {band[1]}: a page filed; back in the usual order")
            elif puzzles:
                self.zero[band] = 0
            else:
                self.zero[band] = self.zero.get(band, 0) + 1
                if self.zero[band] >= self.run and band not in self.since:
                    self.since[band] = self.clock()
                    log(f"{band[0]} {band[1]}: last {self.run} pages found no puzzle; moved behind other work")

    def paper_noted(self, unit, whole):
        """A completed read of `unit`'s paper filed `whole` complete puzzles (the lock is held). 11-09: Gale
        Sunday Telegraph 1993-97 took 61% of the GPU for ~0 filings: its reads found puzzles (so the band
        count above never ran) but left 3-16 answers blank, unfiled. A paper whose last PAPER_RUN reads
        filed nothing whole goes behind every other paper's work for PAPER_HOURS, or until a read files."""
        if unit.get("kind") != "read" or is_fix_reread(unit):
            return
        paper = unit.get("paper")
        if whole:
            self.paper_zero[paper] = 0
            if self.paper_since.pop(paper, None) is not None:
                log(f"{paper}: a page filed whole; back in the usual order")
            return
        self.paper_zero[paper] = self.paper_zero.get(paper, 0) + 1
        if self.paper_zero[paper] >= self.paper_run and paper not in self.paper_since:
            self.paper_since[paper] = self.clock()
            log(f"{paper}: last {self.paper_run} reads filed no whole puzzle; moved behind other papers' work")

    def reason_noted(self, unit, whole, wrote):
        """A completed fix reread (is_fix_reread) filed `whole` complete puzzles and wrote `wrote` files (a
        write, even unfiled, gains answers; the lock is held). A reason whose last PAPER_RUN reads in a row
        filed none whole and wrote none goes behind the other work for PAPER_HOURS, or until a read gains."""
        key = (unit.get("paper"), unit.get("reason"))
        self.reason_load()
        if whole or wrote:
            self.reason_zero[key] = 0
            if self.reason_since.pop(key, None) is not None:
                log(f"{key[0]}: fix reason gained answers; back in the usual order")
            self.reason_save()
            return
        self.reason_zero[key] = self.reason_zero.get(key, 0) + 1
        if self.reason_zero[key] >= self.paper_run and key not in self.reason_since:
            self.reason_since[key] = self.clock()
            log(f"{key[0]}: last {self.paper_run} reads for '{str(key[1])[-60:]}' gained no answers; "
                "moved behind other work")
        self.reason_save()

    def reason_load(self):
        """The reason runs (reason_zero/reason_since) as the last process left them (reason_path), read once.
        12-01: the queue reloads about hourly and started each reason's count from 0, so a reason reading
        about 10 pages an hour never reached PAPER_RUN in a row and never demoted."""
        if self.reason_path is None or self.reason_loaded:
            return
        self.reason_loaded = True
        try:
            rows = json.loads(Path(self.reason_path()).read_text())
        except (OSError, ValueError):
            return
        now, wall = self.clock(), time.time()
        for row in rows if isinstance(rows, list) else []:
            try:
                key = (row["paper"], row["reason"])
                self.reason_zero.setdefault(key, int(row.get("zero") or 0))
                if row.get("since") is not None and key not in self.reason_since:
                    self.reason_since[key] = now - max(0.0, wall - float(row["since"]))
            except (KeyError, TypeError, ValueError):
                continue

    def reason_save(self):
        """Write the reason runs to reason_path (since as wall-clock seconds), best effort."""
        if self.reason_path is None:
            return
        now, wall = self.clock(), time.time()
        rows = [{"paper": k[0], "reason": k[1], "zero": self.reason_zero.get(k, 0),
                 "since": (wall - (now - self.reason_since[k])) if k in self.reason_since else None}
                for k in set(self.reason_zero) | set(self.reason_since)]
        try:
            path = Path(self.reason_path())
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps(rows))
            os.replace(tmp, path)
        except OSError:
            pass

    def reason_demoted(self, unit):
        """Whether a fix reread's reason is behind other work now; past the span it is lifted (logged)."""
        if not is_fix_reread(unit):
            return False
        key = (unit.get("paper"), unit.get("reason"))
        with self.lock:
            self.reason_load()
            if key not in self.reason_since:
                return False
            if self.clock() - self.reason_since[key] < self.paper_span:
                return True
            del self.reason_since[key]
            self.reason_zero[key] = 0
            log(f"{key[0]}: {self.paper_span / 3600:g} hours passed; fix reason back in the usual order")
            return False

    def paper_demoted(self, unit):
        """Whether `unit`'s paper is behind all other papers' work now; past its span it is lifted (logged)."""
        paper = unit.get("paper")
        if paper == "times" or paper in newest_first_papers() or is_fix_reread(unit):
            return False
        with self.lock:
            if paper not in self.paper_since:
                return False
            if self.clock() - self.paper_since[paper] < self.paper_span:
                return True
            del self.paper_since[paper]
            self.paper_zero[paper] = 0
            log(f"{paper}: {self.paper_span / 3600:g} hours passed; back in the usual order")
            return False

    def demoted(self, unit):
        """Whether `unit`'s band is behind other work now; a band past its span is lifted (and logged) here."""
        band = band_of(unit)
        if band is None or unit.get("paper") == "times" or unit.get("paper") in newest_first_papers() \
                or is_fix_reread(unit):
            return False
        with self.lock:
            if band not in self.since:
                return False
            if self.clock() - self.since[band] < self.span:
                return True
            del self.since[band]
            self.zero[band] = 0
            log(f"{band[0]} {band[1]}: {self.span / 3600:g} hours passed; back in the usual order")
            return False

    def reaped(self, unit, pid, secs=None):
        """Take what the ended unit process `pid` left (YieldTee.save); none left is no news. `secs`: how long
        the unit ran (CLASS_YIELD's unit-hours)."""
        return self.reaped_yield(unit, pid, secs)[0]

    def reaped_yield(self, unit, pid, secs=None):
        """(files written, new puzzles written) by the ended unit process `pid`: reaped()'s work. A first read counts
        for its group by the second (first_reads.Tally): 12-10, FT 1970s/80s "filed" 58-79% of first reads by the
        first and gave 26% and 3% new puzzles, and held 74% of the never-read slots."""
        path = yield_dir() / f"{pid}.json"
        try:
            got = json.loads(path.read_text())
            path.unlink()
        except (OSError, ValueError):
            return 0, 0
        self.noted(unit, got.get("puzzles", 0), got.get("filed", 0), got.get("whole"))
        try:
            for line in TRIALS.note(unit, got.get("whole") or 0, got.get("filed") or 0, trial_stamps()):
                log(line)
        except Exception:
            pass
        wrote = max(got.get("filed", 0) or 0, got.get("whole") or 0)
        if secs is not None:
            # New whole puzzles alone: 12-04, updates to held files and files still missing answers counted as much as a
            # new puzzle, so rereads that only mend text (40 of 98 writes an hour were new) kept half the slots.
            CLASS_YIELD.note(unit, got.get("new", 0) or 0, secs)
            note_again(unit, got.get("new", 0) or 0, secs)
            CLASS_YIELD.note_scan(unit, got.get("puzzles", 0) or 0, secs)
        return wrote, got.get("new", 0) or 0

    def dropped(self, pid):
        """Remove what the unit `pid` left (YieldTee.save) when its end is not taken as a yield (deferred,
        failed): unread, they piled up in yield_dir() (3,284 by 12-02)."""
        try:
            (yield_dir() / f"{pid}.json").unlink()
        except OSError:
            pass


def reason_yield_path():
    return Path(os.environ.get("HOME") or "/tmp") / ".cache" / "corpus_queue" / "reason_yield.json"


BANDS = BandYield(reason_path=reason_yield_path)

#: 12-02: ~9 slots all ran fix rereads of hard failed pages (Gale Times 1930-60s, 30-40 min CPU each, near
#: zero writes) while ~13,800 never-read pages started none (never-read Gale pages file ~40/h): fix rereads
#: sat ahead of every never-read row. Unit slots are now shared by measured yield: each class of read (a fix
#: reread, or any other read) has the writes per unit-hour of its reads that ended in the last CLASS_HOURS,
#: and fix rereads start only while their live count is under their share of the ceiling (fix_split, by reason; fix_quota).
CLASS_HOURS = 12
#: A prior of one unit-hour at this many writes an hour in each class, so a class with no reads yet is neither
#: starved nor handed every slot.
CLASS_PRIOR_RATE = 1.0
#: A fix reason's first reads (finished, in the window) measure it: a reason with fewer is on its first reads (fix_split).
FIRST_READS = 3
#: A reason is measured only once its reads also cover the prior's unit-hour (CLASS_PRIOR_RATE's, `measured`; sooner by SETTLE_P): a count of writes is judged by its error, which
#: is about 1/sqrt(writes), and at never-read's ~8 an hour that unit-hour holds about as many as the ~10 that separate a
#: reason from it. 12-13: three ~80 s reads (0.07 unit-hours, no new puzzle) stood as the whole measure of lend_pool.
CLASS_PRIOR_HOURS = 1.0
#: ... unless its reads already show it cannot write what never-read does: with `wrote` writes in hours that, at never-read's rate, would
#: have had more writes with probability above 1 - this (settle_hours: the Poisson bound, which for no write is expected writes of 3).
#: 12-14: ~109 old reasons that had long proven to write ~0 were explored again and again (each took its unit-hour, and its rows
#: left the 12 h window), 5 of 12-15 slots at under 1 new puzzle a unit-hour while never-read wrote 10.
SETTLE_P = 0.05
#: The hours the first reads of the fix reasons not yet measured may take together (fix_split): a new reason is measured
#: within about an hour, whatever the share.
EXPLORE_HOURS = 1.0


def reads_class(unit):
    """"again" for a page whose puzzle was left unsaved by an old read (again_first), "fix" for a fix reread (is_fix_reread, or a Listener-pool reread of a page read before its fix: those
    rereads yield like any fix reread, ~0.7 writes per unit-hour against ~7.7 for a never-read page) and for a reread
    annotation asked for, "new" for any other read, None for scans and fetches. 12-04: rereads for waiting hints
    (6 of 128 wrote) counted as new held ~1,100 scanned, never-read pages of other papers to two slots."""
    if unit.get("kind") != "read":
        return None
    if again_first(unit):
        return "again"
    return ("fix" if is_fix_reread(unit) or listener_stamp_reread(unit) or unit.get("reason") == "annotation asked"
            else "new")


def again_first(unit):
    """Whether read `unit` is of a page whose last read left a puzzle unsaved for blank clues (fa.plan's "again", when that
    read was made) while such reads write at least as many new puzzles a unit-hour as never-read ones (again_pays). 12-15: 309
    rereads of pages short of 1-5 clues and last read before December gave 161 new puzzles, 8.3 a unit-hour against 4.7 for a
    never-read page, and ~1,500 more stood at plan places 17,000-25,000, each behind the cap of one of ~60 fix reasons.
    Not while its own reason is measured (poor_reasons) to write less than never-read reads: it then stands a fix reread, held to its
    reason's slots (fix_split) like any, not carried on the pooled rate of the reasons that pay (12-16: 8 of 28 job-hours, no
    reason cap, no fix share, counted as never-read work)."""
    return (unit.get("kind") == "read" and bool(unit.get("again")) and not solution_reason(unit.get("reason") or "")
            and CLASS_YIELD.again_pays() and unit.get("reason") not in CLASS_YIELD.poor_reasons())


def note_again(unit, new, secs):
    """Take the end of an "again" read for its paper-decade (AGAIN_TALLY): `new` puzzles no file held before in `secs` job seconds."""
    if again_first(unit) and not solution_unit(unit) and unit.get("paper") != "listener":
        AGAIN_TALLY.append([AGAIN_TALLY.clock(), first_reads.group_of(unit["rel"]), int(new or 0), plan_saved.tally_identity(), 1, round(secs, 1)])


def again_forward(reads):
    """`reads` with the "again" units (again_first) ahead of the first never-read one, the paper-decade whose rereads bring the
    most new puzzles a job-hour first (first_reads.value over AGAIN_TALLY), longest unread first within it: the more fixes have
    landed since a page was read, the likelier its next read saves it. A paper-decade whose rereads bring less than never-read
    pages do, their scans counted, waits behind the last never-read one. Every other unit keeps its order. 12-15 19:45 to 12-16
    01:00, oldest first whatever the paper: 24 a job-hour for the Independent's 2000s, 3 for the Telegraph's 1960s, 0 for the
    Times's 1930s, and no never-read page started in four hours."""
    mine = [u for u in reads if again_first(u) and not solution_unit(u)]
    if not mine:
        return reads
    ids = {id(u) for u in mine}
    rest = [u for u in reads if id(u) not in ids]
    unread = [i for i, u in enumerate(rest) if never_read_unit(u)]
    at, end = (unread[0], unread[-1] + 1) if unread else (len(rest), len(rest))
    counts, first = AGAIN_TALLY.standing(), FIRST_READS_TALLY.standing()
    hours = sum(c[3] for c in first.values())
    bar = sum(c[2] for c in first.values()) / hours if hours > 0 and any(c[4] for c in counts.values()) else 0.0
    worth = {g: first_reads.value(counts, g) for g in {first_reads.group_of(u["rel"]) for u in mine}}
    rates, never = CLASS_YIELD.again_rates()
    mine.sort(key=lambda u: (-rates.get(u.get("reason") or "", never), -worth[first_reads.group_of(u["rel"])], u["again"]))
    good = [u for u in mine if worth[first_reads.group_of(u["rel"])] >= bar]
    return rest[:at] + good + rest[at:end] + mine[len(good):] + rest[end:]


TRIALS = reason_trials.Tally()


def trial_stamps():
    """{reason text: when it landed (epoch seconds)} of the registered reasons that name a REREAD."""
    if not _TRIAL_STAMPS:
        fix_reasons.registered()
        _TRIAL_STAMPS.append(reason_trials.stamps_of(fix_reasons.STAMPS, fix_reasons._utc))
    return _TRIAL_STAMPS[0]


_TRIAL_STAMPS = []


def trial_forward(reads, scans=(), out=None, now=None):
    """`reads` with the pages of each reason on trial (reason_trials: landed in the last TRIAL_DAYS, fewer than TRIAL_PAGES of its pages
    read since) that it still needs marked "trial" and put ahead of every ordinary read, after the solution reads (which lead every
    other reread), spread over papers and decades, at most FRONT_MAX of them in all; one log line in `out`. The reads since landing
    are the class-yield rows of the reason and the trial tally (members: a page due for an older reason too counts). Marked units
    carry the mark in the saved plan, so a re-exec keeps it, and every plan makes it again."""
    now = time.time() if now is None else now
    with CLASS_YIELD.lock:
        CLASS_YIELD.load()
        rows = list(CLASS_YIELD.rows)
    stamps = trial_stamps()
    need = reason_trials.needs(stamps, now, rows, TRIALS.get())
    if not need:
        return reads
    waiting = {(u["paper"], u["rel"]) for u in scans}

    def ready(u):
        return (u["paper"], u["rel"]) not in waiting and not any((u["paper"], n) in waiting for n in u.get("needs") or ())

    def skip(u):
        return solution_unit(u) or u.get("rank", 0) >= fa.BLANKET or (u.get("reason") or "") in CHECKS_MODEL
    picks = reason_trials.pick(reads, need, ready, skip)
    if not picks:
        return reads
    at = next((i for i, u in enumerate(reads) if not solution_unit(u)), 0)
    if out is not None:
        by = collections.Counter(r for _, r in picks)
        out.append(f"reason trials: {len(picks)} pages of {len(by)} of {len(need)} reasons on trial brought forward "
                   f"({reason_trials.TRIAL_PAGES} reads since landing each, at most {reason_trials.FRONT_MAX}), "
                   f"{len({reads[n].get('paper') for n, _ in picks})} papers; at most "
                   f"{reason_trials.trial_cap(mem_gate.unit_ceiling())} run together")
    return reason_trials.forward(reads, picks, at)


@contextlib.contextmanager
def fa_asked(row):
    """fa.fix_reason's own setting while one row's reasons are asked: the older reasons' chain worked out once for `row`."""
    fa._SPECIFIC_ASKED = [row, None, False]
    try:
        yield
    finally:
        fa._SPECIFIC_ASKED = None


def trial_also(reads, cache, paper):
    """`reads` (one paper's fa.plan answer) with the trial reasons each page of a registered reason is also due for marked ("also",
    reason_trials.also_due) from the paper's ledger rows, already folded by the plan; any failure leaves them as they are."""
    try:
        now = time.time()
        stamps = trial_stamps()
        registered = fix_reasons.registered().values()
        # Asked as fix_reasons.due asks them (not for an answers-only reason its read already answered), in fa.fix_reason's memo of the
        # older reasons' chain, which each registered due asks of the row (specific_fix_reason).
        dues = {r.text: (lambda row, r=r: not fix_reasons.answered_since(r, row) and r.due(row)) for r in registered
                if r.due is not None and reason_trials.on_trial(stamps.get(r.text), now)}
        if not dues:
            return reads
        known = fa._planned_known(fa.ledger_of(cache, paper))
        return reason_trials.also_due(reads, known.get, dues, {r.text for r in registered}, around=fa_asked)
    except Exception:
        return reads


def stale_rescan(unit):
    """Whether `unit` scans a page again only because its scan is by older code. 12-04 21:37-21:50 UTC: 129 such Times
    rescans counted as Times work due, filled 9 of 11 slots and held ~1,000 scanned, never-read pages to two."""
    return unit.get("kind") == "scan" and (unit.get("reason") or "").startswith("scan stale")


def solution_wait_pages(reads):
    """{(paper, rel)} of the pages whose own scan a solution read waits on: each read of `reads` ((rank, paper's place, plan's
    place, unit) tuples, tagged by solution_serving.tag) that solution_unit takes for one that can supply a puzzle's missing
    answers, by its own page (read_waits: the scan a read cannot start without)."""
    return {(u["paper"], u["rel"]) for _, _, _, u in reads if u.get("kind") == "read" and solution_unit(u)}


def mark_solution_waits(scans, reads):
    """`scans` ((rank, place, place, unit) tuples) with each stale rescan a solution read of `reads` waits on marked
    "solution_wait": the rescan is part of getting that puzzle's answers, so solution_unit takes it for one that supplies
    them (it leads, no cap holds it) and scan_share counts it as serving. 12-11 audit: ~2,060 of ~5,340 planned solution
    reads (FT 1,740, Telegraph 707, Independent 92 host editions) waited on their own stale rescan, which scan_share left
    out of `serving` (stale_rescan) and scans_by_first_reads sorted behind the never-scanned scans never-read pages wait on:
    49 started in a day."""
    pages = solution_wait_pages(reads)
    return [(r, k, n, {**u, "solution_wait": True}) if stale_rescan(u) and (u["paper"], u["rel"]) in pages else (r, k, n, u)
            for r, k, n, u in scans] if pages else scans


def serving_scan(unit):
    """Whether scan `unit` counts as serving in scan_share: it leads for the solution it prints or that a solution read waits
    on. A stale rescan counts only when such a read waits on it (the 12-04 bulk of Times rescans no read waits on did not)."""
    return bool(unit.get("solution_wait") or unit.get("serves") and not stale_rescan(unit))


def first_read_work(unit):
    """Whether `unit` is a never-read read, or the scan a scouted one waits on (first_reads.scouts_scans). 12-04:
    the non-Times cap let never-read reads past but none of their scans, so no scan began for 2 hours and the
    scouts of seven paper-decades (12,000 pages) never ran."""
    return reads_class(unit) in ("new", "again") or bool(unit.get("scout"))


def first_read_pages(reads):
    """{(paper, rel)} of the pages the never-read `reads` wait on: each one's own page and its "needs"."""
    return {(u["paper"], r) for u in reads if never_read_unit(u) for r in [u["rel"], *(u.get("needs") or ())]}


def scans_by_first_reads(scans, reads):
    """`scans` with those that feed a never-read read of `reads` (in their order, best group first: first_reads.arrange)
    ordered by the read they unblock, stale rescans and never-scanned scans alike, ahead of every stale rescan no unread
    page waits on. They take only the places stale rescans and such feeders held (not scouts, not fix scans, not the scans
    that supply a missing solution: they lead, solution_unit), so the other scans keep theirs. 12-10: 710 of 769 never-read Telegraph 1960s pages (77% give a new puzzle) waited on stale
    scans sorted among ~830 stale scans of later decades that no never-read page waits on."""
    first = {}
    for i, u in enumerate(reads):
        if never_read_unit(u):
            for r in [u["rel"], *(u.get("needs") or ())]:
                first.setdefault((u["paper"], r), i)
    slots = [i for i, s in enumerate(scans)
             if (stale_rescan(s) or (s.get("reason") == "never scanned" and (s["paper"], s["rel"]) in first))
             and not s.get("scout") and not s.get("fix") and not solution_unit(s)]
    if len(slots) < 2 or not first:
        return scans
    mine = sorted((scans[i] for i in slots), key=lambda s: first.get((s["paper"], s["rel"]), len(reads)))
    out = list(scans)
    for i, s in zip(slots, mine):
        out[i] = s
    return scans if out == scans else out


def listener_stamp_reread(unit):
    """Whether `unit` is a Listener-pool reread of a page read before a fix ("... before its fix", the
    Mephisto/Jumbo/TLS STAMP_REREAD): a reread, so it takes its place in the fix share, not a never-read slot."""
    return unit.get("paper") == "listener" and (unit.get("reason") or "").endswith(" before its fix")


def class_rate(rows, cls, now, hours=CLASS_HOURS):
    """Writes per unit-hour of `cls` reads among `rows` ([when, class, reason, wrote, secs]) ended in the
    last `hours`, with the prior (CLASS_PRIOR_RATE for one unit-hour). The "new" rate is the yardstick of what a never-read page
    pays, so the rereads a newly found solution brings (FEEDS, classed "new" as no fix reread) are not in it: 12-16, 126 of their
    puzzles in 5.5 unit-hours beside 84 in 18.8 of never-read pages read as 7.9 a unit-hour, not 4.1, and held back every fix
    reason that writes between the two."""
    wrote, hrs = CLASS_PRIOR_RATE, 1.0
    for when, c, reason, w, secs in rows:
        if c == cls and not (cls == "new" and reason in FEEDS) and now - when <= hours * 3600:
            wrote += w
            hrs += secs / 3600.0
    return wrote / hrs


def fill_may_pass_cap(rows, reason, now, unmeasured=True, cls=None):
    """Whether a gpu_fill pick of `reason` may start past the reason cap: never for a LOW_YIELD reason (its
    low_yield_cap stands), and for any other only when its measured writes per unit-hour (rows of that reason
    in CLASS_HOURS, only those of class `cls` when given) are at least the never-read class's; a reason with no measured row gets `unmeasured`. 12-03
    13:09-13:11: 7 of 15 slots (all memory-bound) held 'never read (Gale fetch)' Jumbo pages (~1,100 s each,
    188 starts in 8 h gave 31 files, ~0.66 a unit-hour) as gpu_fill picks past their cap of 0, while the
    dailies' 'never read' (~300 s, ~2.2 files a unit-hour, ~13,900 queued) sat at its cap of 5 because
    others_wait counted the Jumbo units as other waiting work."""
    if (reason or "").startswith(LOW_YIELD):
        return False
    wrote, hrs, seen = 0, 0.0, False
    for when, c, r, w, secs in rows:
        if r == reason and (cls is None or c == cls) and now - when <= CLASS_HOURS * 3600:
            wrote, hrs, seen = wrote + w, hrs + secs / 3600.0, True
    if not seen:
        return unmeasured
    return wrote / max(hrs, 1e-6) >= class_rate(rows, "new", now)


def yield_cap(rows, reason, cap, now):
    """`cap` (the most units of one reason at once; 0 = off) scaled down to `reason`'s new puzzles per unit-hour
    over the "new" class's, at least 1, both with class_rate's prior. 12-10: "annotation asked" rereads (~500 s
    each) held 2.4 of 12.7 unit-hours for no new puzzle while never-read pages gave 11 a unit-hour. A reason with
    no measured row keeps `cap`; a solution read is not capped at all (solution_unit)."""
    if not cap:
        return cap
    wrote, hrs, seen = CLASS_PRIOR_RATE, 1.0, False
    for when, _c, r, w, secs in rows:
        if r == reason and now - when <= CLASS_HOURS * 3600:
            wrote, hrs, seen = wrote + w, hrs + secs / 3600.0, True
    new = class_rate(rows, "new", now)
    if not seen or new <= 0:
        return cap
    return max(1, int(round(cap * min(1.0, wrote / hrs / new))))


def fix_quota(fix_rate, new_rate, ceiling):
    """Slots fix rereads may hold at once while never-read reads wait: 1 (they go on being measured) while the never-read
    reads pay better, as each slot moved to them then gains the difference; else the ceiling in proportion to the two
    classes' writes per unit-hour, at most ceiling - 1 (with 2+ slots) so each class keeps one. 12-11: fix 4.8 and
    never-read 12.3 new puzzles a unit-hour held 4 of 14 slots, and the hour filed 65 new against the 100 asked for."""
    if ceiling <= 1:
        return max(ceiling, 0)
    if new_rate > fix_rate:
        return 1
    total = fix_rate + new_rate
    share = fix_rate / total if total > 0 else 0.5
    return min(ceiling - 1, max(1, int(round(ceiling * share))))


#: Scans a paper-decade's measure is smoothed with, at the pooled rate of all decades (scan_pair_rate).
SCAN_PRIOR = 2


def scan_band_key(unit):
    """"scan:PAPER:DECADE" of a never-scanned scan unit (the row's reason of class "scan"), else None."""
    if unit.get("kind") != "scan" or unit.get("reason") != "never scanned":
        return None
    band = band_of(unit)
    return f"scan:{band[0]}:{band[1][:3]}" if band else None


def reread_rate(rows, now, hours=CLASS_HOURS):
    """New whole puzzles per unit-hour of the reads of pages already read ("fix" rereads and the other rereads such
    as "annotation asked": every read whose reason is not NEW_WORK), with the prior of class_rate."""
    wrote, hrs = CLASS_PRIOR_RATE, 1.0
    for when, c, reason, w, secs in rows:
        if c in ("fix", "new") and reason not in NEW_WORK and now - when <= hours * 3600:
            wrote += w
            hrs += secs / 3600.0
    return wrote / hrs


def scan_pair_rate(rows, now, key=None, hours=CLASS_HOURS):
    """(rate, read_fraction) of a never-scanned page: new whole puzzles per unit-hour of its scan plus its read, and
    the share of those hours its read takes; None with no scan or no never-read read measured. A scan finds a puzzle
    with chance p (rows of class "scan": found 0/1), and the read of such a page writes w new files in h hours (rows
    of class "new" with a NEW_WORK reason), so a scan of s hours is worth p*w files for s + p*h hours; a scan that
    finds nothing has no read to pay for. `key` (scan_band_key) takes p and s of that paper-decade, smoothed with
    SCAN_PRIOR scans at the pooled values: a decade whose scans find nothing falls toward 0 by this same measure,
    and goes back to the pooled value as its rows leave the window."""
    n0 = f0 = h0 = 0
    n = f = hb = 0
    for when, c, reason, w, secs in rows:
        if c == "scan" and now - when <= hours * 3600:
            n0, f0, h0 = n0 + 1, f0 + w, h0 + secs / 3600.0
            if reason == key:
                n, f, hb = n + 1, f + w, hb + secs / 3600.0
    reads = [(w, secs / 3600.0) for when, c, reason, w, secs in rows
             if c == "new" and reason in NEW_WORK and now - when <= hours * 3600]
    if not n0 or not reads:
        return None
    wr = sum(w for w, _ in reads) / len(reads)
    hr = sum(h for _, h in reads) / len(reads)
    p0, s0 = f0 / n0, h0 / n0
    if key is None:
        p, s = p0, s0
    else:
        p, s = (f + p0 * SCAN_PRIOR) / (n + SCAN_PRIOR), (hb + s0 * SCAN_PRIOR) / (n + SCAN_PRIOR)
    hrs = s + p * hr
    if hrs <= 0:
        return None
    return p * wr / hrs, p * hr / hrs


FixSplit = collections.namedtuple("FixSplit", "explore slots need")


def poisson_cdf(k, mu):
    """P(X <= k) for X Poisson with mean `mu`."""
    if mu <= 0:
        return 1.0
    return min(1.0, sum(math.exp(-mu + i * math.log(mu) - math.lgamma(i + 1)) for i in range(int(k) + 1)))


def settle_hours(wrote, rate):
    """The unit-hours of reads that measure a fix reason with `wrote` writes so far, given never-read's `rate` (writes per unit-hour):
    CLASS_PRIOR_HOURS, or fewer when its writes are already improbable at `rate` (Poisson cdf under SETTLE_P: with none, hours
    that would expect 3 at `rate`), as it cannot write what never-read does. More time does not change a rate that low."""
    if rate <= 0 or poisson_cdf(wrote, rate * CLASS_PRIOR_HOURS) >= SETTLE_P:
        return CLASS_PRIOR_HOURS
    lo, hi = 0.0, CLASS_PRIOR_HOURS
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if poisson_cdf(wrote, rate * mid) < SETTLE_P else (mid, hi)
    return hi


def measured(reads, hours, wrote=0, rate=0.0):
    """Whether a fix reason's `reads` finished reads in `hours` unit-hours with `wrote` writes measure it: FIRST_READS of them and
    settle_hours (the prior's unit-hour, CLASS_PRIOR_HOURS, unless `rate`, never-read's, rules it out sooner), whichever comes later."""
    return reads >= FIRST_READS and hours >= settle_hours(wrote, rate)


#: The classes whose reads are of a fix reason (reads_class): a reason's pages are "again" ones (again_first) while it pays and "fix" ones
#: after, so its rows are one record whichever class they stood in (12-16: its again rows measured it for no one else, and a reason
#: that stopped being "again" would have been explored afresh).
FIX_ROWS = ("fix", "again")


def fix_seen(rows, now, past=None):
    """{reason: [reads, wrote, unit-hours]} of the fix reads (FIX_ROWS) among `rows` ended in the last CLASS_HOURS, on top of `past` (the same
    for the reads that left the window, ClassYield.past): a reason measured once is not measured again each time its rows age out."""
    window = now - CLASS_HOURS * 3600
    seen = {r: list(v) for r, v in (past or {}).items()}
    for when, c, r, w, s in rows:
        if c in FIX_ROWS and when >= window:
            got = seen.setdefault(r, [0, 0, 0.0])
            got[0], got[1], got[2] = got[0] + 1, got[1] + w, got[2] + s / 3600.0
    return seen


def fix_split(rows, due, ceiling, cap, now, past=None):
    """The fix class's slots by reason (FixSplit), from `rows` (ClassYield's) and `due` ({reason: fix rereads queued}): the
    marginal slot goes where it writes most. A due reason earns slots only while its own rate (new puzzles per unit-hour, as
    yield_cap measures it) is at least class_rate's "new": it may then hold `cap` slots (yield_cap's full cap), the best
    first, the lot held to fix_quota's share of `ceiling` at the earners' mean rate. A reason that writes less holds none,
    but for the class's one slot (the best of them, when none earns and none is being measured): never-read reads, which pay
    better, take the rest. So never-read keeps all but one slot (and the exploring ones, at most a third) while it
    pays better than every due reason, which is Paul's 12-08 half and more (never_read_floor, half again since 12-15, holds only
    solution reads back); where reasons pay better, the two classes share by fix_quota's proportion of their rates.
    A reason not yet measured (`measured`: FIRST_READS reads covering settle_hours, the prior's unit-hour or less where it plainly cannot
    write what never-read does) has no rate yet: `need` is how many of its reads are still to run,
    and `explore` the slots they hold together, as many as read them all in EXPLORE_HOURS (1 to a third of `ceiling`, as the
    reason cap's default), so each new reason is measured within about an hour and a third of the slots at most go on unmeasured work.
    12-13 (12 slots): the pooled fix rate, 4.66 writes a unit-hour against never-read 7.91, held the whole class to one slot
    for 4 hours while ~100 old reasons that write 0-4 an hour shared it with the new reasons (lend_pool 3,084 due, left_print
    805, grow_wide 327: three rereads each). On those rows this gives the one reason that writes 12.3 (solution grids
    read 1-2 lights short) its 4 slots (8 with CT_REASON_CAP 8), and a third of the ceiling at most to the exploring reads of the
    reasons not yet measured (a unit-hour each: three ~80 s reads were all lend_pool's measure, 0.07 unit-hours).
    12-14 (never-read 9.75 new puzzles a unit-hour, ~12-15 slots): ~109 old reasons were measured again and again, as each one's rows aged
    out of the 12 h window before the next pass (~140 rereads in 2.3 h over ~25 reasons, nearly all 0 new, held 4-5 slots).
    `past` keeps each reason's reads, writes and unit-hours from the rows that left (ClassYield), so a reason is measured once, and
    one with no write in 0.31 unit-hours (3 expected at never-read's rate) is measured then, not at the full unit-hour."""
    window = now - CLASS_HOURS * 3600
    seen = fix_seen(rows, now, past)  # reason -> [reads, wrote, unit-hours]
    secs = [s for when, c, _r, _w, s in rows if c == "fix" and when >= window]
    new = class_rate(rows, "new", now)
    every = sum(secs) / len(secs) if secs else 0.0  # a fix read's mean seconds, for a reason with none yet
    need, mean = {}, {}  # reason -> reads still to run; reason -> its mean seconds a read
    for r, k in due.items():
        n, w, hrs = seen.get(r, (0, 0, 0.0))
        if not measured(n, hrs, w, new):
            mean[r] = hrs * 3600.0 / n if n else every
            more = math.ceil(max(0.0, settle_hours(w, new) - hrs) * 3600.0 / mean[r]) if mean[r] > 0 else 0
            need[r] = min(k, max(1, FIRST_READS - n, more))
    rated = sorted(((((seen[r][1] + CLASS_PRIOR_RATE) / (seen[r][2] + 1.0)), r) for r in due if r not in need), reverse=True)
    explore = 0
    if need:
        hours = sum(k * mean[r] for r, k in need.items()) / 3600.0
        explore = max(1, min(max(2, ceiling // 3), len(need), max(ceiling - 1, 1), math.ceil(hours / EXPLORE_HOURS)))
    earners = [(rate, r, min(due[r], yield_cap(rows, r, cap, now) if cap else due[r])) for rate, r in rated if rate >= new]
    slots = {}
    if earners:
        mine = sum(a for _, _, a in earners)
        budget = fix_quota(sum(rate * a for rate, _, a in earners) / mine, new, ceiling) - explore
        slots = spread_slots(budget, earners)
    elif rated and not need:
        slots[rated[0][1]] = 1  # the class keeps its one slot, for the best of what is due
    return FixSplit(explore, {r: k for r, k in slots.items() if k > 0}, need)


def fix_total(split):
    """The slots the fix class holds at most under `split` (at least the one each class keeps)."""
    return max(1, split.explore + sum(split.slots.values()))


def fix_capped(unit, split, live, exploring, reads_wait):
    """Whether fix reread `unit` waits for its reason's share (fix_split): never-read reads wait (`reads_wait`) and either its
    reason is on its first reads and these hold their `explore` slots together (`exploring` running) or already as many of
    this reason as it has reads to run, or its reason has no slot left (`live` units of it run, as many as its slots). A reason
    not due when the split was made holds none."""
    if reads_class(unit) != "fix" or not reads_wait:
        return False
    reason = unit.get("reason") or ""
    if reason in split.need:
        return exploring >= split.explore or live >= split.need[reason]
    return live >= split.slots.get(reason, 0)


def never_read_unit(unit):
    """Whether `unit` reads a page never read (NEW_WORK's "never read", "never read (Gale fetch)" ...), or one that supplies a
    puzzle we hold no file of whatever its reason (fa.unheld_correction: a "corrects" fix of a puzzle whose file is gone, "unheld";
    a page an old read left unsaved, again_first)."""
    return unit.get("kind") == "read" and (unit.get("reason") in NEW_WORK or bool(unit.get("unheld")) or again_first(unit))


def never_read_floor_held(ceiling_left, never_live, never_wait, floor=1):
    """Whether a solution read (solution_unit, no part of the fix share) waits: the last ceiling slot stays for the never-read
    pages while some wait and none runs, so a plan of solution reads cannot take every slot (each class keeps one, as in
    fix_quota). Past that one slot the solution reads lead: 12-06 owner, "focus the scan readings on getting solutions".
    `floor`: how many slots they keep (never_read_floor)."""
    return bool(never_wait and never_live < floor and ceiling_left <= floor - never_live)


def never_read_floor(ceiling):
    """The slots solution reads leave to never-read pages: half of the unit ceiling, at least one. 12-08: behind the
    solution reads, first reads fell from ~1,000 a day to 81-290 with ~13,000 pages waiting (owner: "scans being that slow
    sucks"). 12-10 to 12-15 it was three quarters, for new puzzles an hour; with the pages that file easily read, a day measured
    6.9 puzzles made whole per slot-hour of solution reads against 0.6 (2.5 new files) of never-read ones, while 3,301 solution
    reads waited on about one slot. Fix rereads yield to solution reads (fix_yields_to_solutions), so the slots come from them first."""
    return max(1, ceiling // 2)


def fix_yields_to_solutions(ready, slots):
    """Whether a fix reread waits for solution reads: `ready` of them could start now and the `slots` left (free read slots, within
    the unit ceiling) are no more than they would take. Solution reads lead the plan (Paul 12-06), but only fix_held's
    never-read floor held them back: the fix share (its quota, 6-7 running) was no part of that floor, so fix rereads and never-read
    reads filled every slot a solution read was refused (12-15 00:42-01:33: 89 fix and 40 never-read starts against 8 solution ones,
    none running at any minute sampled). The slot a solution read leaves goes to a never-read read (the floor's business) until
    the floor is met, then to the solution read; no fix reread takes it."""
    return ready > 0 and slots <= ready


#: The reasons whose rows are what a rescan reason's headings feed: such a reason's own read writes nothing (its edition's read is "not
#: due" once the scan is made: 12-16 11:36-12:37, 62 of 93 starts, 64 of 73 rescans gained a solution heading), and the puzzles
#: those headings complete are written by the "inputs changed" rereads of their editions (solutionsSeen moved), under that reason.
FEEDS = ("inputs changed",)


@functools.lru_cache(maxsize=None)
def feeder_reasons():
    """The texts of the registered reasons that rescan a page for solution headings (a `rescan` hook and `solution`): the work of their
    reads is the scan, so their rows alone read as zero (solution_outranked pools them with FEEDS')."""
    return frozenset(r.text for r in fix_reasons.registered().values() if r.rescan is not None and r.solution)


@functools.lru_cache(maxsize=None)
def registered_texts():
    """The texts of the registered fix reasons: a unit planned under one is due by fa.fix_reason alone (read_gone)."""
    return frozenset(r.text for r in fix_reasons.registered().values())


def reason_seen(rows, now, past, reasons):
    """[reads, wrote, unit-hours] of the reads of any class whose reason is one of `reasons`, ended in the last CLASS_HOURS among `rows`,
    on top of `past` (ClassYield.past: the fix reads that left the window). fix_seen's, but for reads of a class other than "fix" too:
    a solution read is classed "new" when it is no fix reread (reads_class)."""
    window = now - CLASS_HOURS * 3600
    got = [0, 0, 0.0]
    for r in reasons:
        for i, v in enumerate((past or {}).get(r, ())):
            got[i] += v
    for when, _c, r, w, s in rows:
        if r in reasons and when >= window:
            got[0], got[1], got[2] = got[0] + 1, got[1] + w, got[2] + s / 3600.0
    return got


def reason_rate(wrote, hours):
    """New puzzles per unit-hour as fix_split rates a fix reason (the prior of CLASS_PRIOR_RATE for a unit-hour added)."""
    return (wrote + CLASS_PRIOR_RATE) / (hours + 1.0)


def poor_reasons(rows, now, past):
    """The fix reasons (fix_seen) measured to write fewer new puzzles per unit-hour than never-read reads (class_rate "new"): the test
    fix_split holds a reason with no slot by (`measured` reads and unit-hours, then reason_rate under the never-read rate), made once
    for all of them. A reason whose reads are still few or short of settle_hours is not in it."""
    never = class_rate(rows, "new", now)
    return frozenset(r for r, (n, wrote, hrs) in fix_seen(rows, now, past).items()
                     if measured(n, hrs, wrote, never) and reason_rate(wrote, hrs) < never)


def spread_slots(budget, earners):
    """{reason: slots} of `budget` slots shared among `earners` ((rate, reason, most it may hold), best rate first) in proportion to
    their rates, largest remainders first, none above its own most; what a reason's most leaves over goes down the list in rate
    order. 12-17: the best reason took the whole budget up to its cap (4 of 4 slots to one reason of 13 that write 5-9 a unit-hour,
    with 328 reads of one waiting), so none of the others held a slot however well they paid."""
    if budget <= 0 or not earners:
        return {}
    total = sum(rate for rate, _r, _a in earners)
    want = [budget * rate / total if total > 0 else budget / len(earners) for rate, _r, _a in earners]
    got = [min(a, int(w)) for w, (_rate, _r, a) in zip(want, earners)]
    order = sorted(range(len(earners)), key=lambda i: (-(want[i] - int(want[i])), i))
    for i in order + list(range(len(earners))) * budget:
        if sum(got) >= budget or all(g >= e[2] for g, e in zip(got, earners)):
            break
        if got[i] < earners[i][2]:
            got[i] += 1
    return {r: g for g, (_rate, r, _a) in zip(got, earners) if g > 0}


def again_rates(rows, now, past):
    """{reason: new puzzles per unit-hour} of the reasons seen (fix_seen: the fix and "again" rows) as fix_split rates them (reason_rate:
    the prior of CLASS_PRIOR_RATE for a unit-hour, so a reason with a handful of reads is neither banned nor favoured on noise). The
    rows of the last CLASS_HOURS alone rate a reason with FIRST_READS reads in them (a reason that gave out is read as it is now),
    `past` (the reads that left the window) the rest. again_forward gives a reason not seen the never-read class's rate: no better
    and no worse than what it would stand behind."""
    recent, every = fix_seen(rows, now), fix_seen(rows, now, past)
    out = {}
    for r, (n, wrote, hrs) in every.items():
        if recent.get(r, (0,))[0] >= FIRST_READS:
            n, wrote, hrs = recent[r]
        out[r] = reason_rate(wrote, hrs)
    return out


def owed_reason(slots, live, left):
    """The first reason of `slots` (fix_split's awards, best rate first) whose awarded slots stand unfilled (`live`: its running reads) while a
    read of it is still to start (`left`: its reads not yet tried, fix_due), or None: a slot freed now is owed to it."""
    for reason, n in slots.items():
        if live.get(reason, 0) < n and left.get(reason, 0) > live.get(reason, 0):
            return reason
    return None


def fix_bar(rows, now, past, reason):
    """The rate fix reason `reason` writes (reason_rate over its own fix reads; the prior alone while none is measured): the bar a
    solution reason must reach to hold the fix reread back (solution_outranked)."""
    _n, wrote, hrs = fix_seen(rows, now, past).get(reason, (0, 0, 0.0))
    return reason_rate(wrote, hrs)


def solution_outranked(rows, now, past, reason, bar, feeders=frozenset()):
    """Whether solution reason `reason` is measured to complete fewer new puzzles per unit-hour than `bar` (fix_bar of a fix reason): its
    reads (FIRST_READS of them, the unit-hour `measured` asks) are in the rows and rate below it. A reason not yet measured is not: it
    leads as it did (Paul 12-06, "focus the scan readings on getting solutions"). A feeder (feeder_reasons) is rated with the
    reasons its headings feed (FEEDS), its own rows holding no write for what its rescans made possible: the pool counts every
    "inputs changed" write, whichever heading made it, so it flatters the feeder and never reads it as zero.
    12-16: the two heading-rescan reasons wrote 35 in 7.1 unit-hours (4.9) beside 18-20 for the blank-page and held-clue rereads
    that waited on them; pooled with the "inputs changed" rows (104 in 4.3) they rate 12."""
    reads, wrote, hrs = reason_seen(rows, now, past, (reason,))
    if reason in feeders:
        _n, more, hours = reason_seen(rows, now, past, FEEDS)
        wrote, hrs = wrote + more, hrs + hours
    if not measured(reads, hrs, wrote, class_rate(rows, "new", now)):
        return False
    return reason_rate(wrote, hrs) < bar


def fix_reread_gone(row):
    """Whether a fix reread queued from an older plan finds nothing due of `row`, its edition's last ledger row now (its scan standing):
    no fix reason at all (fa.fix_reason: the call due_reason ends on, so the unit's own process would end "not due"). 12-16 11:36-12:37:
    71 of 502 starts of the heading-reading reasons in the log's tail were an edition a rescan (a sibling reason's, in another
    unit) had stamped since the plan, each a process start of 13-55 s that counted as a solution read ready to start. A row whose
    scan is to be made again (scan_current false: a rescan reason's) is not gone: that read's work is the scan."""
    return bool(row) and "inputs" in row and fa.fix_reason(row) is None


#: The seconds a pass may spend in read_gone (fa.fix_reason of rows read since the plan was made, in the parent's one loop, where no
#: unit is started and no ended one reaped meanwhile): what one start that ends "not due" costs, the slot time a check saves. 12-17 15:58-16:40
#: in the log: 33 units ended "not due", 9-38 s (median 21 s) each, 3% of 1,071 starts; the 192 rows checked cost 5 ms each warm but
#: 21-90 s the first time a paper's held puzzles are read in a process, one walk of 6 minutes (16:11-16:17) with 2 of 12 slots running.
#: A check is worth making while the pass has spent less than that on them; the one in flight is not interrupted.
GONE_PASS_SECS = 21.0


class ClassYield:
    """The recent finished reads per class (reads_class): [when, class, reason, wrote, secs], kept in a file
    so the hourly reload keeps them. `past` (in its own file, `past_path`): for each fix reason the reads, writes and unit-hours
    of the fix reads that left the CLASS_HOURS window, kept for good so a measured reason is not explored again (fix_seen)."""

    def __init__(self, path=None, clock=time.time, past_path=None):
        self.path, self.clock, self.rows, self.loaded = path, clock, [], False
        self.past_path, self.past = past_path, {}
        self.again = None
        self.poor = None
        self.rated = None
        self.lock = threading.Lock()

    def load(self):
        if self.loaded or self.path is None:
            return
        self.loaded = True
        try:
            rows = json.loads(Path(self.path()).read_text())
            self.rows = [r for r in rows if isinstance(r, list) and len(r) == 5] + self.rows
        except (OSError, ValueError):
            pass
        try:
            past = json.loads(Path(self.past_path()).read_text()) if self.past_path else {}
            self.past = {r: v for r, v in past.items() if isinstance(v, list) and len(v) == 3}
        except (OSError, ValueError, AttributeError):
            pass

    def trim(self, now):
        """Drop the rows older than CLASS_HOURS, adding the fix reads among them to `past`. Under the lock, loaded."""
        keep = [r for r in self.rows if now - r[0] <= CLASS_HOURS * 3600]
        for when, c, r, w, s in self.rows:
            if c in FIX_ROWS and now - when > CLASS_HOURS * 3600:
                got = self.past.setdefault(r, [0, 0, 0.0])
                got[0], got[1], got[2] = got[0] + 1, got[1] + w, got[2] + s / 3600.0
        folded = len(keep) < len(self.rows)
        self.rows = keep
        return folded

    def note(self, unit, wrote, secs):
        cls = reads_class(unit)
        if cls is None:
            return
        with self.lock:
            self.load()
            now = self.clock()
            self.rows.append([now, cls, unit.get("reason") or "", wrote, secs])
            self.trim(now)
            self.save()

    def note_scan(self, unit, found, secs):
        """A finished never-scanned scan: a row of class "scan" for its paper-decade (scan_band_key), `found` 1 when it
        found a puzzle. Same file and window as the reads' rows; no other rate reads class "scan"."""
        key = scan_band_key(unit)
        if key is None:
            return
        with self.lock:
            self.load()
            now = self.clock()
            self.rows.append([now, "scan", key, 1 if found else 0, secs])
            self.trim(now)
            self.save()

    def save(self):
        if self.path is not None:
            try:
                path = Path(self.path())
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
                tmp.write_text(json.dumps(self.rows))
                os.replace(tmp, path)
                if self.past_path is not None:
                    past = Path(self.past_path())
                    tmp = past.with_name(past.name + f".{os.getpid()}.tmp")
                    tmp.write_text(json.dumps(self.past))
                    os.replace(tmp, past)
            except OSError:
                pass

    def scan_value(self, key=None):
        """(new files per unit-hour of a never-scanned page's scan plus its read, share of that time the read takes)
        for paper-decade `key` (None: all), or None before any scan is measured (scan_pair_rate)."""
        with self.lock:
            self.load()
            return scan_pair_rate(self.rows, self.clock(), key)

    def reread_rate(self):
        with self.lock:
            self.load()
            return reread_rate(self.rows, self.clock())

    def rates(self):
        with self.lock:
            self.load()
            now = self.clock()
            return class_rate(self.rows, "fix", now), class_rate(self.rows, "new", now)

    def again_pays(self):
        """Whether the "again" reads (again_first) write at least what never-read ones do, on the rows of the last CLASS_HOURS,
        each with class_rate's prior; also while their own hours are under the prior's, as nothing is measured yet. Worked out once a
        minute: asked for every unit of the plan."""
        now = self.clock()
        if self.again is None or not 0 <= now - self.again[0] < 60:
            with self.lock:
                self.load()
                hours = sum(secs for when, c, _r, _w, secs in self.rows if c == "again" and now - when <= CLASS_HOURS * 3600) / 3600.0
                self.again = (now, hours < CLASS_PRIOR_HOURS
                              or class_rate(self.rows, "again", now) >= class_rate(self.rows, "new", now))
        return self.again[1]

    def reason_rates(self):
        """{fix reason: reason_rate} of every fix reason measured (fix_seen; `measured` reads and unit-hours) on the rows now."""
        with self.lock:
            self.load()
            now = self.clock()
            never = class_rate(self.rows, "new", now)
            return {r: reason_rate(w, h) for r, (n, w, h) in fix_seen(self.rows, now, self.past).items() if measured(n, h, w, never)}

    def poor_reasons(self):
        """poor_reasons of the rows now, worked out once a minute: asked for every unit of the plan (again_first)."""
        now = self.clock()
        if self.poor is None or not 0 <= now - self.poor[0] < 60:
            with self.lock:
                self.load()
                self.poor = (now, poor_reasons(self.rows, now, self.past))
        return self.poor[1]

    def again_rates(self):
        """(again_rates of the rows now, the never-read class's rate as the default), worked out once a minute: asked for the plan."""
        now = self.clock()
        if self.rated is None or not 0 <= now - self.rated[0] < 60:
            with self.lock:
                self.load()
                never = class_rate(self.rows, "new", now)
                self.rated = (now, again_rates(self.rows, now, self.past), never)
        return self.rated[1], self.rated[2]

    def solution_outranked(self, reason, fix):
        """Whether solution reason `reason` rates below fix reason `fix` (solution_outranked)."""
        with self.lock:
            self.load()
            now = self.clock()
            return solution_outranked(self.rows, now, self.past, reason, fix_bar(self.rows, now, self.past, fix), feeder_reasons())

    def passes_cap(self, reason, unmeasured=True, cls=None):
        """Whether a read of `reason` may pass the reason cap (fill_may_pass_cap) on the measured rows (of class `cls` when given)."""
        with self.lock:
            self.load()
            return fill_may_pass_cap(self.rows, reason, self.clock(), unmeasured, cls)

    def cap_of(self, reason, cap):
        """The per-reason `cap` as `reason`'s measured yield earns it (yield_cap)."""
        with self.lock:
            self.load()
            return yield_cap(self.rows, reason, cap, self.clock())

    def split(self, due, ceiling, cap):
        """The fix class's slots by reason (fix_split) for the reasons `due` ({reason: rereads queued})."""
        with self.lock:
            self.load()
            now = self.clock()
            if self.trim(now):
                self.save()
            return fix_split(self.rows, due, ceiling, cap, now, self.past)

    def first_reads_done(self, unit):
        with self.lock:
            self.load()
            now = self.clock()
            reads, wrote, hours = fix_seen(self.rows, now, self.past).get(unit.get("reason") or "", (0, 0, 0.0))
            return measured(reads, hours, wrote, class_rate(self.rows, "new", now))


def class_yield_path():
    # Named for what a row counts (puzzles with no file on master before, since 12-10; new whole puzzles 12-04 12:39 on): rows of the old class_yield.json counted
    # updates too, and for 12 h they kept 4 of 12 slots on fix rereads writing 0.8 new puzzles a unit-hour while
    # never-read reads wrote 7.2. A row that counts something else goes in a file of another name.
    return Path(os.environ.get("HOME") or "/tmp") / ".cache" / "corpus_queue" / "class_yield_new_puzzles.json"


def class_past_path():
    """What ClassYield keeps of the fix reads that left its window, by reason (a file beside class_yield_path's)."""
    return class_yield_path().with_name("class_yield_new_puzzles_past.json")


CLASS_YIELD = ClassYield(path=class_yield_path, past_path=class_past_path)
#: What each finished read cost in slot and card seconds and wrote new, by reason and paper-decade (unit_value): the rows' seconds
#: are priced (slot time and card time, each half), and a reread of a reason that pays less at its paper-decade than never-read
#: pages do waits (value_held).
UNIT_VALUE = unit_value.UnitValue(CLASS_HOURS)


def card_seconds(rel):
    """The card seconds (prompt plus generation ms of each answered ask, vlm_asks.log) edition `rel` has taken so far."""
    if not UNIT_VALUE.card_price:
        return 0.0
    try:
        return dir_cache.appended(ask_log_fold._log(), dict, unit_value.fold_card).get(rel, 0.0)
    except Exception:
        return 0.0


REASON_CHANGES = reason_changes.Tally()


def note_reread(unit, wrote):
    """Take a reread's end for its reason (reason_changes): a first read (NEW_WORK, a titled page never read) and a solution read
    are not rereads of the plan's other reasons, and are no measure of them. Nor is a page a person or annotation asked for
    (ASKED_REASON): one reason for unlike pages, asked again after a fix, so past empty reads say nothing of the next."""
    if unit.get("reason") not in NEW_WORK and unit.get("reason") not in (fa.UNREAD_TITLES, gale_jumbo_read.ASKED_REASON) \
            and not solution_unit(unit):
        REASON_CHANGES.note(unit, wrote)


def idle_reads(units):
    """The reads of `units` ((rank, ...) tuples) of a reason that wrote nothing in all its measured reads (reason_changes:
    12-15, 100 reasons took 17.6 of 137 reread job-hours for no file written), a solution read and a first read never: ids."""
    idle = REASON_CHANGES.idle(lambda mu: poisson_cdf(0, mu) < SETTLE_P)
    return {id(t[3]) for t in units
            if idle and t[3].get("kind") == "read" and t[3].get("reason") in idle and not solution_unit(t[3])
            and t[3].get("reason") not in NEW_WORK}


def demote_bands(units):
    """The (rank, ...) tuples `units` with each rank's units of demoted bands (BANDS) after the rest of it, and then those
    of a reason whose reads wrote nothing (idle_reads: behind the rereads that write, none dropped), every other order kept."""
    idle = idle_reads(units)
    return sorted(units, key=lambda t: (BANDS.paper_demoted(t[3]) or BANDS.reason_demoted(t[3]), t[0],
                                        BANDS.demoted(t[3]), id(t[3]) in idle))


def is_fix_reread(unit):
    """Whether `unit` is a reread for a fix just shipped (FIX_LANDED or UNFILED_FIRST: a reason naming a fix
    "... since"): exempt from the paper and band demotions, demoted per reason instead (BandYield.reason_noted)."""
    reason = unit.get("reason") or ""
    return bool(reason) and (fix_landed_reread(unit) or reason in UNFILED_FIRST)


def by_paper_turns(units):
    """The (rank, paper's place, plan's place, unit) tuples `units`, already in by_urgency's order, with the
    papers of each rank taking turns: the first of each paper's, then the second of each ... (a paper's own
    order is kept; ranks stay in order). 11-06 13:00: sorted newest edition first across papers, 7,700 Gale
    Independent 2011-15 never-scanned scans (7 filed an hour) stood ahead of 15,700 Telegraph 1992 and older
    ones (28 an hour), so the Telegraph started none for 11 hours."""
    by_rank = {}
    for t in units:
        by_rank.setdefault(t[0], {}).setdefault(t[3].get("paper"), []).append(t)
    out = []
    for rank in sorted(by_rank):
        queues = sorted(by_rank[rank].values(), key=lambda q: q[0][1:3])
        for i in range(max(len(q) for q in queues)):
            out.extend(q[i] for q in queues if i < len(q))
    return demote_bands(out)


def fix_landed_reread(unit):
    """Whether `unit` is a reread a named fix landed for (reason in FIX_LANDED, not the held 'before its fix' /
    'cured since' kinds hold_refusal_rereads keeps)."""
    reason = unit.get("reason") or ""
    return reason in FIX_LANDED and not reason.endswith((" before its fix", " cured since"))


#: Fix rereads of the fixes being worked on now: first of all the fix rereads (fix_rereads_forward).
#: Add the newest fix's reason; drop one once its rereads are read.
NEWEST_LANDED = (fa.SUNDAY_NOTICE, fa.SUNDAY_FEET, fa.SUNDAY_TALL, fa.QUARTER_BLANKS, fa.QUARTER_1934,
                 fa.QUARTER_1935, fa.PLAIN_BETWEEN, fa.CLUE_BLOCK, fa.SUB_COLUMNS, fa.SUB_REFUSED, fa.MARKED_HYPHEN,
                 fa.MARKED_RISE, fa.COUNT_FIRST, fa.NUMBERLESS_FIT, fa.NUMBERLESS_EARLY, fa.TEL_TITLE_FAR,
                 fa.BLOCK_FORTIES, fa.TELE_OVER, fa.TELE_HEAD, fa.MID_OTHER, fa.MID_TIMES, fa.QUARTER_PLAIN,
                 fa.PLAIN_LAID, fa.SUNDAY_1970S, fa.FT_FAINT, fa.SUNDAY_UNDER, fa.LEFT_EDGE_GRID, fa.WEEKDAY_RIGHT,
                 fa.SIDES_HEADED, fa.TELEGRAPH_CELLS, fa.TELEGRAPH_FITTED, fa.GUARDIAN_LAID, fa.GUARDIAN_CUT,
                 fa.GUARDIAN_FOURTH, fa.GUARDIAN_NOTICE, fa.GUARDIAN_PAIR, fa.GUARDIAN_ACROSS, fa.INDY_OVER_PLAIN,
                 fa.INDY_GUTTER_DOWN, fa.IOS_WORDS, fa.INDY_FRAME, fa.WHOLE_INK, fa.FAINT_EDGE, fa.FT_NUMBER_MENDED,
                 fa.TLS_MONTHLY, fa.SUNDAY_PAIR, fa.SUNDAY_CAPTION, fa.SUNDAY_STACKED, fa.SUNDAY_BETWEEN,
                 fa.NUMBER_GRID, fa.SUNDAY_QUICKIE_CUT, fa.SUNDAY_TITLE_GRID, fa.IOS_EVEN, fa.PALE_RULES,
                 fa.WINNERS_NUMBER, fa.SUNDAY_WEEKLY, fa.INDY_THIN, fa.SUNDAY_ABOVE, fa.SUNDAY_WIDE,
                 fa.SUNDAY_NOTICE_CUT, fa.SUNDAY_PRIZE_CUT, fa.SUNDAY_LEAD, fa.SUNDAY_RESTART, fa.INDY_FOOT_TAIL,
                 fa.INDY_THREE, fa.INDY_REPARSE, fa.SUNDAY_UNDER_DOWN, fa.SUNDAY_TOP, fa.SUNDAY_UNDER_WIDE,
                 fa.SUNDAY_MERGED, fa.INDY_THREE_MORE, fa.SUNDAY_TAIL, fa.TELEQUICK, fa.TELEPAIR, fa.TELEPRIZE,
                 fa.TELE_GRID, fa.TELEGRAPH_DATED, fa.GUARDIAN_SET, fa.FT_RIGHT, fa.FT_LEAD_WHOLE, fa.FT_SIDE_RIGHT,
                 fa.SUNTEL_RIGHT, fa.NUMBERLESS_LAID, fa.QUARTER_DOWN, fa.QUARTER_HEADLESS, fa.QUARTER_GLUED,
                 fa.FT_SMALL_TEXT, fa.INDY_BANNER, fa.IOS_ENTRY_LINES, fa.SUNTEL_BY, fa.SUNTEL_BARE,
                 fa.FT_SPECK_WORDS, fa.INDY_DOWN_FOOT, fa.INDY_UNDER, fa.IOS_FOOT, fa.SUNTEL_FOOT, fa.SUNTEL_LIST,
                 fa.INDY_TITLED, fa.IOS_WRAP, fa.IOS_ACROSS, fa.IOS_LEAD, fa.DOWN_HALF, fa.BARRED_NUMBER,
                 fa.FT_TITLE_GLUED, fa.FT_NOISY_TITLE, fa.HEAD_GRID, fa.SOLO_READ, fa.UNGLUE_LEAD, fa.SUNDAY_VOTE_OTHER, fa.SUNDAY_MERGED2, fa.SUNDAY_BAND3, fa.INDY_UNDER_SPLIT, fa.INDY_RIGHT_CUT, fa.TELE_LEFT, fa.INDY_THREE_FEW, fa.INDY_THIRD_TOP) + fix_reasons.of("newest_landed")


#: The fixes whose rereads lead every other fix reread (fix_rereads_forward), whatever their rank: drop one
#: once its rereads have started. 11-16: six sat 10-18 hours without a start.
FIRST_FIXES = (fa.TELEQUICK, fa.TELEPAIR, fa.TELE_GRID, fa.FAINT_EDGE, fa.FT_SMALL_TEXT, fa.SUNDAY_WIDE, fa.TELEGRAPH_DATED, fa.INDY_TITLED)


def fix_rereads_forward(out):
    """`out` (units in dispatch order) with the other papers' fix rereads (fix_landed_reread, rank 2, not the
    CT_NEWEST_FIRST papers' nor the Listener's: those have their own fixes-first rule) moved, in their order,
    ahead of the first never-read/never-scanned unit of such a paper. Paul 11-13/14: "Things you're fixing
    should be at the front of the queue" - 1-2k Telegraph/FT/Independent fix rereads stood behind 13,700
    Telegraph never-read units (rank 1) and would not have run for days."""
    named = newest_first_papers()

    def other(u):
        return u.get("paper") not in named and u.get("paper") != "listener"
    # The scans such a reread waits on (a "scan stale" unit marked "fix" by only_evidence) go with them.
    # 11-16: the title rescans of FIRST_FIXES (TELEQUICK, TELEGRAPH_DATED: rank 1) sat among the rank-1 Telegraph
    # never-read units (index 9,239+), and the rank-2 ones (FAINT_EDGE, SUNDAY_WIDE, INDY_TITLED, FT_SMALL_TEXT)
    # at 1,359-3,700 behind ~300 older NEWEST_LANDED rereads of the same capped non-Times slots
    # (CT_NON_TIMES_BESIDE_TIMES = 2, ~900 s a Sunday Telegraph read): not one "start read" in 10-18 hours.
    fix = [u for u in out if other(u)
           and ((u.get("rank", 9) > 1 and (is_fix_reread(u) or (u.get("kind") == "scan" and u.get("fix"))))
                or (u.get("kind") == "read" and u.get("reason") in FIRST_FIXES))]
    if not fix:
        return out
    # 11-14: the newest fixes' rereads lead the block (stable, the order otherwise kept). The block is ~3,350
    # fix rereads of 5+ papers taking turns, and fresh reads start only as the VLM spool has room (spool_cap_hit),
    # so the walk's frontier sat at ~50: 37 SIDES_HEADED and 446 TELEGRAPH_CELLS rereads (index 289-500)
    # had not one "start read" in hours while older fixes' kept re-entering ahead of them.
    fix.sort(key=lambda u: (not (u.get("kind") == "read" and u.get("reason") in FIRST_FIXES),
                            u.get("kind") != "read" or u.get("reason") not in NEWEST_LANDED))
    ids = {id(u) for u in fix}
    rest = [u for u in out if id(u) not in ids]
    at = next((i for i, u in enumerate(rest) if other(u) and u.get("rank", 9) <= 1), len(rest))
    return rest[:at] + fix + rest[at:]


def by_urgency(units, serves=frozenset(), fixing=frozenset(), newest=frozenset()):
    """`ordered_by_urgency`'s order with the Jumbo solution units first of all (11-11): answers only, local
    CPU, a handful of units; they stood last of the plan behind the Times work and ~300 Jumbo page reads,
    so no jumbo:solution unit had run in 8 hours."""
    out = fix_rereads_forward(ordered_by_urgency(units, serves, fixing, newest))
    sol = (gale_jumbo_read.SOLUTION_PREFIX, gale_tls_read.SOLUTION_PREFIX)
    first = [u for u in out if str(u.get("rel", "")).startswith(sol)]
    out = first + [u for u in out if not str(u.get("rel", "")).startswith(sol)] if first else out
    # The pages of puzzles whose hints wait to be redone (and the scans of those pages) lead: the burn cannot
    # touch such a puzzle until its page is re-read. 12-04: "annotation asked" rereads stood at 16,665 of 29,775.
    out = sorted(out, key=lambda u: (u.get("paper"), u.get("rel")) not in _REDO) if _REDO else out
    # The units that can supply a filed puzzle's MISSING answers (solution_unit: its edition prints the solution of a puzzle
    # lacking them, or its reason is a blank or short solution read, a missed heading, an unread fetched page) lead everything
    # (Paul 12-06), ahead of the Jumbo units, "annotation asked" and _REDO; stable, the order within each group stands. A
    # solution reread that only corrects held answers (CORRECTS_HELD) is not one: it stays with the other fixes.
    # Of those, the reads that give a puzzle with NO answers its whole set (supplies_answerless) go first: 12-06, 305 such reads
    # (138 Telegraph, 160 FT; 0 VLM asks, one read each) stood at plan places 149-10,702 behind ~1,960 rereads of puzzles that
    # held most of their answers and ~950 FT prize-heading reads, and 23 Telegraph puzzles whose solution page was fetched
    # that morning were still unread 90 minutes on.
    return sorted(out, key=lambda u: urgency_tier(u, serves))


def reads_published_solution(unit):
    """Whether read `unit` is for the published solution of a puzzle held with answers blank or short by its REASON (a registered
    solution reread, a short or refused grid read again, a missed heading read, a page predicted to complete answers), not merely
    because its edition's date is one that prints some such solution (solution_unit's `serves`)."""
    return unit.get("kind") == "read" and (solution_reason(unit.get("reason") or "") or answers_gain(unit)) and solution_unit(unit)


def urgency_tier(unit, serves=frozenset()):
    """by_urgency's last order, the plan's order kept within a tier: 0 reads that give an answerless puzzle its whole answers
    (supplies_answerless); 1 reads of a published solution for a puzzle lacking answers (reads_published_solution: the
    solution-grid rereads, heading reads, short-grid rereads); 2 the rest of solution_unit (units of an edition that prints a
    missing solution, the Jumbo and TLS solution pages); 3 rereads that correct answers a puzzle holds from a published solution
    (CORRECTS_HELD: wrong, doubted or another puzzle's); 4 everything else; 5 the checks of a model's solve against its printed
    solution (CHECKS_MODEL), last of all. 12-06: the 3,900 solution-grid rereads (60cf5bb2b3d)
    had no start in hours: the one tier of ~13,000 solution units kept the plan's order (rank, then the newest edition first
    across papers), which put their old editions at places 2,300-13,000 behind newer pages that merely serve; and the ~125 box-conflict rereads,
    which correct wrong answers off a published solution, stood at 16,700-34,500 with the other fixes."""
    if doubted_unit(unit):
        return -1  # an open request names a doubted answer, or a Jumbo page whose answers are held: before every other tier
    if (unit.get("reason") or "") in CHECKS_MODEL:
        return 5  # the printed solution read to check a model's solve: after all other work, however its edition serves
    if supplies_answerless(unit):
        return 0
    if reads_published_solution(unit):
        return 1
    if solution_unit(unit) or (unit.get("paper"), unit.get("rel")) in serves:
        return 2
    return 3 if (unit.get("reason") or "") in CORRECTS_HELD and not unit.get("unheld") else 4  # unheld: a first read


def supplies_answerless(unit):
    """Whether read `unit` is a solution unit predicted to file a puzzle that holds every clue and no answers whole off a
    solution heading a scan links now (fa.LIKELY[0], "answers linked": answers_only, no VLM ask), so one read ends the puzzle's
    cold solve; or a Trove article whose whole printed solution grid is held (ftp.SOLUTION_ZONE_READ; 12-11, 545 such reads stood
    at plan places 1,846 on, behind every reread of a partly answered puzzle). The other solution units complete or correct answers a puzzle holds in part."""
    return unit.get("kind") == "read" and (
        fa.LIKELY[0] in (unit.get("likely") or ()) or unit.get("reason") == ftp.SOLUTION_ZONE_READ) and solution_unit(unit)


def ordered_by_urgency(units, serves=frozenset(), fixing=frozenset(), newest=frozenset()):
    """The units of (rank, paper's place, plan's place, unit) by rank, then
    the most puzzles predicted to file whole (fa.likely_gain), then the
    newest edition first ("date") across papers, rank 0 (never read, Gale fetch) in
    its plans' order, then the paper's place and plan's order. With
    CT_NEWEST_FIRST set (newest_first), the units of those papers come first,
    ahead of rank 0 (hand-saved pages) too, strictly newest edition first whatever their rank and
    fa.likely_gain (scans and reads alike: a read's scan is its edition's
    date too), the paper's place and plan's order breaking a tie; the rest
    keep the order above after them. Last, with CT_NEWEST_FIRST: those papers' solution work
    (times_solution_work, or a scan whose (paper, rel) is in `serves`) first of all, then their
    never-read units, then the Listener's, then the rest."""
    units = sorted(units, key=lambda t: t[1:3])
    units.sort(key=lambda t: "" if t[0] == 0 else t[3].get("date", ""), reverse=True)
    units.sort(key=lambda t: (t[0], -fa.likely_gain(t[3])))
    if newest_first_papers():
        named = newest_first_papers()
        newest = [t for t in units if t[3].get("paper") in named]
        newest.sort(key=lambda t: "9" if unproven_first(t[3]) else t[3].get("date", ""), reverse=True)
        # stable: newest first in each group; the scans of the issues printing the answers of puzzles
        # filed without them (fa.HOST_SCAN) first of the Times work (Paul 10-21: printed answers first)
        # A read whose answers a stored heading links (fa.LIKELY[0]) goes ahead of the host scans: they ran
        # all first and 663 Gale 2001-05 solution headings were linked on 10-22 with no answer filed from
        # them (each read files its puzzle's answers by OCR alone, ~110 s; a scan only links the next).
        newest.sort(key=lambda t: (files_likely_tier(t[0], t[3]),
                                   0 if t[3].get("kind") == "read" and fa.LIKELY[0] in (t[3].get("likely") or {})
                                   else 1 if t[3].get("reason") in fa.HOST_REASONS else 2))
        rest = by_paper_turns([t for t in units if t[3].get("paper") not in named])
        # Another paper's never read/scanned units go ahead of the named papers' rereads: once the named
        # papers' new pages are read, those rereads mostly end "already held" or an update (10-18: 34 new
        # filings of 184 writes), and 3,300 never-read FT pages waited behind ~30k of them.
        # CANARY_PROVEN rereads are interleaved with that never-read work, one for one: on 10-20 the named
        # papers' new pages ran out and 3,300 FT never-read reads (most end in seconds, their scan found no
        # puzzle) went first, leaving the GPU idle while ~970 proven Times rereads waited behind them.
        proven = [t for t in units if canary_proven(t[3])]
        proven_ids = {id(t) for t in proven}  # by identity, as hold_refusal_rereads' held: (place, unit) tuples are unique
        newest = [t for t in newest if id(t) not in proven_ids]
        rest = [t for t in rest if id(t) not in proven_ids]
        # The Listener's units go first below (by their own alternation): left in `rest` (rank 0 and 1)
        # they took the alternation's slots and moved the other papers' work among themselves. Taken out
        # here, in the order they held, the others alternate as if there were none.
        listener_units = [t for t in newest + rest if t[3].get("paper") == "listener"]
        newest = [t for t in newest if t[3].get("paper") != "listener"]
        rest = [t for t in rest if t[3].get("paper") != "listener"]
        # Paul 10-21: "Read the remaining times puzzles before doing ft": the named papers' likely filers
        # and proven rereads go before any other paper's. Their other rereads alternate one for one with
        # other papers' never-read work: on 10-21 with only those rereads left, ~350 writes an hour made
        # 5 new filings (most rewrote the same blanks) while 1,304 never-read FT pages waited.
        units = (listener_units + [t for t in newest if files_likely_tier(t[0], t[3]) == 0] + [t for t in proven if t[3].get("paper") in named]
                 + alternate([t for t in newest if files_likely_tier(t[0], t[3]) > 0],
                             alternate([t for t in rest if t[0] <= 1], [t for t in proven if t[3].get("paper") not in named]))
                 + [t for t in rest if t[0] > 1])
    # Paul 10-23: "switch from filing the FT next to doing the listener". Behind the Times' likely filers
    # (thousands) a Listener unit never met a free ceiling slot: FT reached them as the VLM's fills, which
    # a Listener read (local OCR, no VLM) never is. So the Listener's go first: its own pool
    # (LISTENER_WORKERS), the idle-core gate and the fill reserve keep them from taking more.
    # Its pages read before a reader fix alternate one for one with its never-read ones: ranked after
    # them, the 619 read short or unparsed before CLUES_FIX waited behind 2,858 (~110 h of its pool),
    # while a 10-24 canary of the near-complete ones read whole (No 2: 42 -> 43 of 43 clues) and
    # never-read pages read that day filed none.
    listener, again = [], []
    for *_, u in units:
        if u.get("paper") == "listener":
            (again if refusal_reread(u.get("reason") or "") else listener).append(u)
    listener_order = alternate(again, listener)
    # Times Jumbo pages (gale_jumbo_read, rel "jumbo:NAME") go right after the Times work, ahead of the Listener's.
    # The TLS's (gale_tls_read, "tls:NAME") follow the Jumbo's, still ahead of the Listener's.
    # 11-13: with the Jumbo's all ahead, no TLS unit ever started (944 never read): they now alternate one for one.
    listener_order = jumbo_tls_alternate(listener_order, gale_jumbo_read.PREFIX, gale_tls_read.PREFIX)
    # Paul 11-14: work being fixed goes at the front. The 60 modern TLS back issues (tlsback:N, the-tls.com
    # images tools/tls_puzzles.py could not read) lead the Listener's pool, ahead of the Jumbo's and the TLS's.
    listener_order = back_first(listener_order, gale_tls_read.BACK_PREFIX)
    # The Sunday Times Mephisto pages (gale_mephisto_read, "mephisto:NAME", ~185 so far, the fetch still adding) lead.
    listener_order = back_first(listener_order, gale_mephisto_read.PREFIX)
    # The rejoin unit (refused numbers joined again on changed join code, saved readings only) leads: one small unit.
    listener_order = back_first(listener_order, "rejoin:")
    others = [u for *_, u in units if u.get("paper") != "listener"]
    # Paul 10-24: "Remember times is the most important", "getting them with their solutions is highest
    # priority". The named papers' solution rereads (answers-only work, few or no VLM asks) go first of
    # all, not interleaved with any other paper's; then their never-read pages; then the Listener's; then
    # the rest in the order above. On 10-24 2,727 Listener never-read reads stood ahead of every Times
    # solution reread and ~3,300 more were alternated one for one with Telegraph never-read pages.
    # gpu_fill still picks VLM-asking reads (FT, Telegraph) out of order to keep an idle GPU busy.
    named = newest_first_papers()
    if not named:
        return listener_order + others
    # Paul 10-28: "Things you're fixing should be at the front of the queue". A fix's rereads (fixing_work,
    # and the scans they wait on) go first of all, ahead of the solution work: on 10-28 ~1,000 of them
    # stood at 2,600+ of 25,600 reads behind solution rereads, so no fix could be judged for hours.
    fixes = [u for u in others if u.get("paper") in named
             and (fixing_work(u) or (u.get("paper"), u.get("rel")) in fixing)]
    # The newest fixes' rereads (and the scans they wait on, `newest`) go ahead of the older fixes'.
    fixes.sort(key=lambda u: 0 if newest_fix(u) or (u.get("paper"), u.get("rel")) in newest else 1)
    first = {id(u) for u in fixes}
    solution = [u for u in others if u.get("paper") in named and id(u) not in first
                and (times_solution_work(u) or (u.get("paper"), u.get("rel")) in serves)]
    first |= {id(u) for u in solution}
    # A lost write's reread (fa.LOST_WRITE, rank 2) is as good as never read: it goes with the never-read.
    # 10-27: the 247 planned stood at 9,309+ of 22,373, behind the Listener, two days after REREAD_LOST.
    # So do UNFILED_FIRST's (a puzzle held back unfiled by one blank a fix since reads): each files a new
    # puzzle, and the 60 close-set dash ones stood at 10,076+ of 22,814 behind the Listener (10-27).
    new = [u for u in others if u.get("paper") in named and id(u) not in first
           and (u.get("rank", 9) <= 1 or u.get("reason") in UNFILED_FIRST)]
    first |= {id(u) for u in new}
    return fixes + solution + new + listener_order + [u for u in others if id(u) not in first]


def fresh_worse(fresh, planned, counts=None):
    """The `fresh` units whose paper-decade's first reads measure below those of the first never-read unit in `planned`
    (arrange_first_reads puts the best group first); a scout or a LAST_PAPERS unit leads by no yield. None when the
    plan holds no such unit. `counts`: first_reads.standing_counts' (the live tally when None)."""
    if not fresh:
        return []
    lead = next((u for u in planned if u.get("reason") in ("never read", "never scanned") and not u.get("scout")
                 and not u.get("heldPuzzles") and u.get("paper") not in LAST_PAPERS
                 and u.get("paper") not in newest_first_papers() and u.get("paper") != "times"), None)
    if lead is None:
        return []
    counts = FIRST_READS_TALLY.standing() if counts is None else counts
    best = first_reads.value(counts, first_reads.group_of(lead["rel"]))
    return [u for u in fresh if first_reads.value(counts, first_reads.group_of(u["rel"])) < best]


def fresh_turns(fresh, planned):
    """The queue's order for the units just laid out (`fresh`, fresh()'s) and the plan's (`planned`) of one kind.
    11-10: a fetch laid out ~100 Gale Sunday Telegraph editions an hour (CPU-only reads, no VLM asks), and
    fresh units stood ahead of the whole plan, so they held the 4 scan slots and most read slots all night:
    0 Gale Telegraph scans in 300 starts, 15,000 Telegraph/6,700 Independent/5,400 FT never-scanned units
    waited and the VLM got 2-30 asks per 10 min. The named papers' fresh units (the Times') still go first;
    the other papers' fresh units take turns by paper, then alternate one for one with the plan.
    12-10: a fetch of 1963 Telegraphs (a third of their first reads file) held every never-read slot for half an hour while
    740 Independents (80%) waited, and new puzzles fell from 100 an hour to 51: a fresh unit whose paper-decade's first
    reads give fewer new puzzles per job-hour than the plan's leading never-read page's (first_reads.value) waits behind the plan, where the
    next plan places it among the never-read pages."""
    named = newest_first_papers()
    head = [u for u in fresh if u.get("paper") in named]
    by_paper = {}
    low = [u for u in fresh if no_ask_sunday(u)]
    fresh = [u for u in fresh if not no_ask_sunday(u)]
    worse = {id(u) for u in fresh_worse([u for u in fresh if u.get("paper") not in named], planned)}
    low += [u for u in fresh if id(u) in worse]
    for u in fresh:
        if u.get("paper") not in named and id(u) not in worse:
            by_paper.setdefault(u.get("paper"), []).append(u)
    queues = list(by_paper.values())
    rest = [q[i] for i in range(max(map(len, queues), default=0)) for q in queues if i < len(q)]
    return head + alternate(rest, planned) + low


#: Rank 2 rereads of the named papers that file a puzzle the corpus lacks, ordered with their never-read
#: pages (by_urgency): a lost write, or a page written unfiled for one blank a reader fix since reads.
UNFILED_FIRST = (fa.LOST_WRITE, fa.DASH_JOINED, fa.OLD_FORM, fa.LETTER_SPACED, fa.NAME_CLUSTER, fa.DERIVED_FORM,
                 fa.NEIGHBOUR_TAIL, fa.PUNCT_MENDED, fa.STRIP_TAIL, fa.EDGE_LETTERS, fa.ALONE_READ, fa.BAND_GRID, fa.LEFT_SPLIT, fa.SCALED_GRID, fa.LEFT_LATE, fa.SCALED_EARLY, fa.LEAD_RETRY, fa.BAND_LATE, fa.SMALL_PAGE, fa.RIGHT_ADS, fa.FIFTIES_LEFT, fa.CLOSED_GRID, fa.LINKED_LEAD, fa.DOWN_CUT, fa.DOWN_FOOT,
                 fa.INSET_GRID, fa.LONE_TITLE, fa.SPECK_MENDED, fa.STOP_TAIL, fa.OPENING_GUTTER, fa.RUN_ON_TAIL, fa.LAID_BLANKS, fa.ONES_COUNT, fa.SEE_RUNS_ON,
                 fa.GF_TITLE, fa.GAP_VOTED, fa.FAILED_SCAN, fa.GF_UNREAD, fa.SHARED_WORD, fa.MARKED_WORD, fa.MARKED_NEXT_READ,
                 fa.LINKED_COUNT_READ, fa.STRAY_LINK_READ, fa.BOOK_YIELDS, fa.FOOTER_TITLE, fa.NUMBER_DATE_REFUSED,
                 # r35 10-29: answers-only, but a fix's 95 rereads sat behind 1,289 fix rereads + solution work.
                 fa.VOUCHED_FIT,
                 # r36 10-29: the newest fix goes first of all (NEWEST_FIX_COUNT).
                 fa.CLUE_REPEATED,
                 # r37 10-29: a late host's heading links; the newest fix goes first.
                 fa.LATE_LINKED,
                 # r38 10-31: a 1936-40 Gale Times page the OCR readers could not parse (a clue tail mid-list),
                 # read by the VLM column by column; the newest fix goes first.
                 fa.TAIL_READ,
                 # r39 10-31: a 1936-40 Gale Times page unfiled for lights no reading laid, its four clue columns
                 # (the "quarters" window) read; the newest fix goes first.
                 fa.QUARTER_READ,
                 # r40 10-31: a 1939-12 to 1940 Gale Times page refused no reading parses, the clue columns right
                 # of its grid read with the two under it; the newest fix goes first.
                 fa.RIGHT_WIDE,
                 # r41 11-02: a Times page unfiled with every answer for a light only the VLM's list-less column
                 # reading holds; the newest fix goes first.
                 fa.VLM_LAID,
                 # r42 11-02: an untitled 1930-33 Gale Times page (numbers of 1-3 digits: "PUZZLE No. 357") its cached
                 # page reads title, scanned again with no OCR then read; the newest fix goes first.
                 fa.SMALL_TITLE,
                 # r43 11-03: a 1930-33 heading-titled page refused "fit more than one" of its neighbours' counts,
                 # read again taking the heading's title (small_headed); the newest fix goes first.
                 fa.SMALL_HEADED,
                 # r44 11-03: named Gale Times puzzles with cut or garbled clue text, read again whole; the newest
                 # fix goes first.
                 fa.CLUE_GARBLED,
                 # r45 11-03: a 1930-33 Gale Times page unfiled over a count-less clue only the VLM's column reply
                 # holds (vlm_laid_plain), read again; the newest fix goes first.
                 fa.VLM_PLAIN,
                 # r43 11-06: a Times puzzle one light short whose only fitting word its clue's definition links
                 # (fa.one_blank_word), read again; the newest fix goes first.
                 fa.ONE_BLANK_FIT,
                 # r43 11-06: a Times puzzle 1-5 short after clue-solved fills whose last lights' strips late_strips
                 # never asked (fa.final_unasked), read again; the newest fix goes first.
                 fa.FINAL_STRIPS,
                 # r44 11-06: a Times puzzle 6-14 short whose blank lights without a clue-read candidate were never
                 # asked (fa.blind_unasked, wide_asks blind), read again; the newest fix goes first.
                 fa.BLIND_STRIPS,
                 # r45 11-06: a Times puzzle short whose solution grid is a 1930 Times print page read with no cell
                 # classified (fa.printed_short, PRINT_CLASSIFIED), read again; the newest fix goes first.
                 fa.PRINTED_CELLS,
                 # 11-06: a Times puzzle 1-5 short whose blank lights' plain strip asks were all refused
                 # (fa.prepped_unasked), asked again as prepared strips (PREPPED_STRIPS); the newest fix goes first.
                 fa.PREPPED_STRIPS,
                 # 11-08: an untitled Gale FT (1999-2010), Telegraph (1990-91, Saturdays, 2000), Independent (2008-10)
                 # or Sunday Times (1987-92) page, its title's number a column away or five digits, scanned again
                 # then read (fa.joined_rescan); the newest fix goes first.
                 fa.HEADINGS_JOINED,
                 # 11-09: a Gale Sunday Times 1993-94 page scanned before its winners box was refused as the title,
                 # scanned again then read (fa.winners_rescan); the newest fix goes first.
                 fa.WINNERS_TITLE,
                 # 11-09: a Times puzzle 1-2 short whose blank light's printed crossings leave one fitting past
                 # answer (fa.printed_fit_short), read again; the newest fix goes first.
                 fa.PRINTED_FIT,
                 # 11-09: a Gale Telegraph page refused no reading parses, its clue columns either side of its
                 # grid (fa.sides_columns), read again; the newest fix goes first.
                 fa.SIDES_READ,
                 # 11-09: a Gale Sunday Telegraph puzzle whose text-list solution links (fa.sunday_listed); newest first.
                 fa.SUNDAY_LISTED,
                 # 11-09: a Gale Sunday Telegraph 1987-98 page refused no reading parses, its clue columns either side
                 # of its grid (fa.sunday_sides_due), read again; the newest fix goes first.
                 fa.SUNDAY_SIDES,
                 # 11-09: the same page read since, still no clue lists (fa.sunday_right_due): its columns right of its grid.
                 fa.SUNDAY_RIGHT,
                 # 11-10: a Gale Sunday Telegraph 1972-77 page filed with the Quickie clue set (fa.quick_set_due), read again.
                 fa.QUICK_SET,
                 # 11-10: that page read under QUICK_SET, its cryptic reading held off by the Quickie-clue file (fa.quick_held_due).
                 fa.QUICK_HELD,
                 # 11-11: a Times Jumbo puzzle gale_jumbo_read filed whose Gale solution page is on disk
                 # (answers only); the newest fix goes first.
                 fa.JUMBO_SOLUTION,
                 # 11-13: a Gale Telegraph Mon-Fri 1980+ puzzle with no solution read, its next day's page scanned
                 # again for a garbled "Solution No." heading (fa.telegraph_next_due); the newest fix goes first.
                 fa.TELEGRAPH_NEXT_DAY, fa.TELEGRAPH_HOSTED,
                 # 11-13: a Gale Independent page (daily) whose glued title or weekday-only "Wednesday's solution"
                 # heading was read since (fa.indy_next_due); the newest fix goes first.
                 fa.INDEPENDENT_HEADINGS,
                 # 11-13: a Gale Independent page refused for its grid (a wide page) or its clue lists (clues
                 # right of the grid), read since (fa.indy_right_due); the newest fix goes first.
                 fa.INDEPENDENT_RIGHT, fa.INDY_BARRED,
                 # 11-13: a Gale FT page whose glued title or solution heading was read since (fa.ft_next_due);
                 # the newest fix goes first.
                 fa.FT_HEADINGS,
                 # 11-13: a Gale FT page read with a blank clue or an unparsed list, its columns read from the
                 # title's line since (fa.ft_clues_due); the newest fix goes first.
                 fa.FT_CLUES, fa.FT_GLUED, fa.FT_THIRD, fa.SUNDAY_TIMES_FOOT,
                 # 11-13: a Gale Sunday Times 1987-94 page with no title or only its winners box, its heading "No N" alone
                 # over ACROSS read since (fa.sunday_number_rescan), scanned again then read; the newest fix goes first.
                 fa.SUNDAY_NUMBER,
                 # 11-14: a Gale Sunday Times 1960-99 page refused for its grid (a wide scan's solution-sized grid under
                 # its title taken for an ad's frame), read since (fa.sunday_grid_due); the newest fix goes first.
                 fa.SUNDAY_GRID,
                 # 11-13: a Gale Sunday Times 1960-67 page refused "no reading parses", its one clue column left of its
                 # grid read since (fa.sunday_left_due); the newest fix goes first.
                 fa.SUNDAY_LEFT,
                 # 11-14: a Gale Sunday Times 1980-84 page whose ACROSS clues stand in a band over its grid and its DOWN
                 # clues right of it, refused "no reading parses" or filed incomplete, read since
                 # (fa.sunday_band_due); the newest fix goes first.
                 fa.SUNDAY_BAND,
                 # 11-15: a Gale Sunday Times 1985-89 page refused "no reading parses", its ACROSS and DOWN columns side by
                 # side left of the grid read since (fa.sunday_pair_due).
                 fa.SUNDAY_PAIR,
                 # 11-13: a Gale Sunday Times 1968-76 page whose title stands under its grid, the clue columns over the
                 # grid, refused "not a grid" (fa.sunday_over_due); the newest fix goes first.
                 fa.SUNDAY_OVER,
                 # 11-17: a Gale Sunday Times 1985-90 page refused whose scanned title is a caption under its grid, the
                 # grid over it and the clue columns left of it read since (fa.sunday_caption_due).
                 fa.SUNDAY_CAPTION,
                 # 11-13: a Gale Telegraph puzzle whose linked solution grid read short with no cell classified
                 # (fa.telegraph_cells_due, PRINT_CLASSIFIED), read again; the newest fix goes first.
                 fa.TELEGRAPH_CELLS,
                 # 11-13: a 2001-15 Independent on Sunday Beelzebub page whose barred grid was unread (fa.indy_barred_late_due).
                 fa.INDY_BARRED_LATE, fa.INDY_LINKS, fa.INDY_COLUMNS, fa.INDY_ABOVE, fa.INDY_WIDE, fa.INDY_DROPPED, fa.SUNDAY_FOOT, fa.IOS_TITLES,
                 # 11-13: a Gale Telegraph Saturday puzzle 1987-2000 with no solution read, its Monday's "PRIZE SOLUTION of
                 # DECEMBER 3-No." heading read since (fa.telegraph_prize_due); the newest fix goes first.
                 fa.TELEGRAPH_PRIZE_DAY, fa.TELEGRAPH_SATURDAY,
                 # 11-13: a Gale Telegraph Mon-Fri puzzle with every clue worded and no solution read, its next day's page
                 # scanned again (fa.telegraph_whole_due); the newest fix goes first.
                 fa.TELEGRAPH_WHOLE,
                 # 11-13: a Gale FT page refused number-date-mismatch ("not near", "out of date order": a title's
                 # digit lost, a misfiled neighbour) read since (fa.ft_number_due); 11-15: the archive.org FT too
                 # (1977, 1984: neighbours filed 200 off weighed by their offsets, Held.steady).
                 fa.FT_NUMBER_MENDED,
                 # 11-13: a Gale Sunday Times 1976-78 page refused "not a grid" (its scanned title the winners caption):
                 # the live heading right of it, grid and three clue columns read since (fa.sunday_mid_due).
                 fa.SUNDAY_MID,
                 # 11-15: a Gale Sunday Times 1987-99 page refused "not a grid" under its short "No N" heading, its grid
                 # right of it and two clue columns left of it, read since (fa.number_grid_due).
                 fa.NUMBER_GRID, fa.SUNDAY_QUICKIE_CUT,
                 # 11-13: a Gale Telegraph page with a clue blank "starts mid-clue" (the clue before's torn tail laid in
                 # front, its own number glued and misread), read since (fa.telegraph_own_due); the newest fix goes first.
                 fa.TELEGRAPH_OWN, fa.TELEGRAPH_FIGURE, fa.INDY_REDATED, fa.TELEGRAPH_LEAD_NUMBER, fa.TELEGRAPH_STOP, fa.TELEGRAPH_FITTED,
                 # 11-14: a Gale Telegraph Saturday of 1999-10 to 2000-10 refused no reading parses (no ACROSS and DOWN
                 # lists: the scan's grid the Quick crossword's): its headed columns and own grid read since
                 # (fa.sides_headed_due).
                 fa.SIDES_HEADED,
                 # 11-14: a Gale Telegraph weekday of 1999-2000 refused no reading parses (grid at the left edge, both
                 # clue columns right of it): read to where the Quick crossword's clues begin (fa.weekday_right_due).
                 fa.WEEKDAY_RIGHT,
                 # 11-14: that page whose grid the scan took far under its title (fa.left_edge_grid_due).
                 fa.LEFT_EDGE_GRID,
                 # 11-15: an Independent on Sunday Beelzebub page whose barred grid was refused for bars just under symmetric (fa.indy_paired_due).
                 fa.INDY_PAIRED,
                 # 11-15: a Gale Sunday Times 1960-67 page written incomplete with a clue no reading laid (the DOWN list's
                 # columns under the grid cut at the grid's left edge), read since (fa.sunday_under_due).
                 fa.SUNDAY_UNDER,
                 # 11-15: a Gale FT page whose solution grid was refused for its blocks, its faint letters stretched since
                 # (fa.ft_faint_due, faint_stretch).
                 fa.FT_FAINT,
                 # 11-15: a Gale Sunday Times 1968-78 page written incomplete with a clue no reading laid (its columns over a
                 # grid found above the title, or three columns under its own title), read since (fa.sunday_1970s_due).
                 fa.SUNDAY_1970S,
                 # 11-15: a Guardian page written incomplete with a clue no reading laid, read since (fa.guardian_laid_due).
                 fa.GUARDIAN_LAID, fa.GUARDIAN_CUT, fa.GUARDIAN_FOURTH, fa.GUARDIAN_NOTICE, fa.GUARDIAN_PAIR, fa.GUARDIAN_ACROSS,
                 # 11-15: a 1930-33 Gale Times page unfiled over an imageDisagrees (a stray digit read as a count),
                 # its clues laid on the lights their numbers name, read since (fa.plain_laid_due).
                 fa.PLAIN_LAID,
                 # 11-15: a 1930-33 Gale Times page unfiled with a light blank (a down light 18-23), its four clue columns
                 # read since (fa.quarter_plain_due).
                 fa.QUARTER_PLAIN, fa.INDY_OVER_PLAIN, fa.INDY_GUTTER_DOWN, fa.IOS_WORDS,
                 # 11-15: a Gale TLS page of 1982-91 refused number-date-mismatch ("not near the -379": the crossword ran
                 # monthly then, TLS_ANCHORS now counts it so) read since (fa.tls_monthly_due); the newest fix goes first.
                 fa.TLS_MONTHLY,
                 # 11-15: a Gale Sunday Times 1985-89 page refused "no reading parses" whose grid touches its title, its one
                 # clue column left of it read since (fa.sunday_title_grid_due).
                 fa.SUNDAY_TITLE_GRID,
                 # 11-15: a 1930-33 Gale Times page unfiled with a light blank of a joined line (a clue number and text,
                 # a digit inside a word), read before QUARTER_PLAIN: its four clue columns read since (fa.quarter_blanks_due).
                 fa.QUARTER_BLANKS, fa.QUARTER_1934, fa.PLAIN_BETWEEN, fa.CLUE_BLOCK, fa.SUB_COLUMNS, fa.SUB_REFUSED, fa.MID_OTHER,
                 # 11-15: a Gale Sunday Times 1987-2013 page written incomplete with a clue no reading laid, its columns left of
                 # the grid read since under the grid's foot cut (fa.sunday_feet_due).
                 fa.SUNDAY_FEET, fa.SUNDAY_TALL,
                 # 11-15: an Independent on Sunday Beelzebub page whose barred grid stood unread, its rules counted wrong (fa.ios_even_due).
                 fa.IOS_EVEN,
                 # 11-15: an Independent on Sunday Beelzebub page whose barred grid stood unread, its rules counted wrong (fa.ios_even_due).
                 fa.IOS_EVEN,
                 # 11-16: a Gale page whose stretched grid lattice was called larger than its frame (fa.indy_frame_due).
                 fa.INDY_FRAME, fa.WHOLE_INK, fa.FAINT_EDGE, fa.INDY_DOWN_FOOT, fa.INDY_UNDER, fa.IOS_FOOT, fa.SUNTEL_FOOT, fa.SUNTEL_LIST,fa.INDY_TITLED, fa.IOS_WRAP, fa.IOS_ACROSS, fa.IOS_LEAD, fa.DOWN_HALF,
                 # 11-15: a Gale Sunday Times 1997 to 2005-09-11 page titled by its winners box, three numbers low (fa.winners_number_rescan).
                 fa.WINNERS_NUMBER, fa.SUNDAY_WEEKLY,
                 # 11-16: a Gale Independent page refused no ACROSS and DOWN lists (a solution grid's cell numbers beside
                 # its third print column hid the three columns), read since (fa.indy_thin_due).
                 fa.INDY_THIN,
                 # 11-16: a Gale Independent page whose first down clues stood blank under a DOWN heading set low in the
                 # across list's second column, read since (fa.indy_down_foot_due).
                 fa.INDY_DOWN_FOOT, fa.INDY_UNDER, fa.IOS_FOOT, fa.SUNTEL_FOOT, fa.SUNTEL_LIST,fa.INDY_TITLED, fa.IOS_WRAP, fa.IOS_ACROSS, fa.IOS_LEAD, fa.DOWN_HALF,
                 # 11-15: a Gale Sunday Telegraph 1980-89 page whose ACROSS list starts over the grid's title, with a blank
                 # clue or a grid-clue disagreement, read from its heading since (fa.sunday_above_due).
                 fa.SUNDAY_ABOVE, fa.SUNDAY_WIDE, fa.SUNDAY_NOTICE_CUT, fa.SUNDAY_PRIZE_CUT, fa.SUNDAY_LEAD, fa.SUNDAY_RESTART, fa.FT_LEAD_WHOLE, fa.FT_SIDE_RIGHT, fa.SUNTEL_RIGHT, fa.NUMBERLESS_LAID, fa.QUARTER_DOWN, fa.QUARTER_HEADLESS, fa.QUARTER_GLUED, fa.FT_SMALL_TEXT, fa.FT_TITLE_GLUED, fa.FT_NOISY_TITLE, fa.INDY_BANNER, fa.IOS_ENTRY_LINES, fa.FT_SPECK_WORDS,
                 # 11-15: a Gale Sunday Times 1960-67 page still incomplete after SUNDAY_UNDER, its DOWN column's first line read
                 # as one word with the prize notice beside it, cut before the notice since (fa.sunday_notice_due).
                 fa.SUNDAY_NOTICE,
                 # 11-15 r30: a 1940s Gale Times page refused "only N white cells found" (its rules paler than the paper line),
                 # read since by the crop's black and white (fa.pale_rules_due).
                 fa.PALE_RULES,
                 # 11-16: a Gale Telegraph 1985-87 page refused not a grid for the Quick crossword's ink, its cryptic heading
                 # found over its clue block since (fa.telequick_rescan).
                 fa.TELEQUICK, fa.TELEPAIR, fa.TELE_GRID,
                 # 11-16: an archive.org Daily Telegraph 1984-85 page of no title, numbered by its date since (fa.telegraph_dated_rescan).
                 fa.TELEGRAPH_DATED,
                 # 11-16: a Gale Sunday Telegraph 1990-94 page with no title found, its misread "Puzzle No N by setter" line
                 # read since (fa.suntel_by_due).
                 fa.SUNTEL_BY, fa.SUNTEL_BARE,
                 # 11-17: an archive.org Guardian page whose down list ends in a fourth column of two clues, the third
                 # column's two last clues blank, read since (fa.guardian_pair_due).
                 fa.GUARDIAN_PAIR,
                 # 11-17: an archive.org Guardian page whose across list runs on atop the column right of the grid, the
                 # last across clues blank, read since (fa.guardian_across_due).
                 fa.GUARDIAN_ACROSS,
                 # 11-17: a Gale Sunday Telegraph or Telegraph 1980-89 page unfiled with a clue blank "starts mid-clue", a
                 # reader having lost its first line, laid from the other reader since (fa.mid_other_due).
                 fa.MID_OTHER,
                 # 11-18 r215: a 1930-49 Gale Times page unfiled with a clue blank "starts mid-clue" (fa.mid_times_due).
                 fa.MID_TIMES,
                 # 11-17 r134: a 1930-39 Gale Times page refused no reading parses, the sub-column window "halves" taken
                 # as the page's reading when it scored best, read since (fa.sub_refused_due).
                 fa.SUB_REFUSED,
                 # 11-17 r142: a Gale Telegraph 1990-94 page with no title found (a Monday's "WINNERS OF PRIZE Crossword No N"
                 # line, a Saturday's numberless "Today's Prize Crossword"), titled since (fa.teleprize_due).
                 fa.TELEPRIZE,
                 # 11-17 r146: a Gale Sunday Telegraph 1990-92 puzzle with no solution linked, its bare "COMPETITION No N"
                 # heading (no WINNERS) read since (fa.suntel_bare_due).
                 fa.SUNTEL_BARE,
                 # 11-17 r139: a 1935-39 Gale Times page unfiled with a blank light or a clue "[]" laid on no light, a clue's
                 # number behind a rule's mark in a row ending on a broken word, read since (fa.marked_hyphen_due).
                 fa.MARKED_HYPHEN, fa.COUNT_FIRST,
                 # 11-17 r156: a 1935-39 Gale Times page unfiled with a light blank or a clue "[]" laid on no light, its
                 # numberless clue laid on the one free light its count fills since (fa.numberless_fit_due).
                 fa.NUMBERLESS_FIT,
                 # 11-17 r149: a 1935 Gale Times page unfiled with a light blank or a clue laid on no light, its four clue
                 # columns read since (fa.quarter_1935_due).
                 fa.QUARTER_1935,
                 # 11-17 r154: a Gale Sunday Times 1970-74 page refused "not a grid" whose ACROSS and DOWN stack in one
                 # column over the grid (fa.sunday_stacked_due).
                 fa.SUNDAY_STACKED,
                 # 11-17 r160: the same for a 1930-34 Gale Times page, the second pass now serving those years too
                 # (fa.numberless_early_due).
                 fa.NUMBERLESS_EARLY,
                 # 11-17 r162: a Gale Telegraph 1985-89 page read with 9+ blank lights, its title far over the grid
                 # (fa.tel_title_far_due).
                 fa.TEL_TITLE_FAR, fa.BLOCK_FORTIES,
                 # 11-17 r169: a 1935-39 Gale Times page unfiled with a light blank, a clue's number behind a "!", "[" or "("
                 # mark in a row ending on a lower-case word read since (fa.marked_rise_due).
                  fa.MARKED_RISE,
                  # 11-17 r177: an FT page of 1990-94 with no puzzle found, its title run onto a neighbouring column's words
                  # or its number under large print, read since (fa.ft_title_host); the newest fix goes first.
                  fa.FT_TITLE_GLUED,
                 # 11-17 r182: a 1985-89 Gale Telegraph page refused "ink under the title" for a title that was the Quick's
                 # ACROSS (or a stray word), its cryptic's heading over the clue columns read since (fa.tele_over_due).
                 fa.TELE_OVER,
                 # 11-17 r184: a Gale Sunday Times 1985-89 page whose grid right of its title was unread a row short (fa.sunday_tall_due).
                 fa.SUNDAY_TALL,
                 # 11-18 r191: an FT page of 1985-94 with no puzzle found, its title noisy (a stray word or mark between "CROSSWORD"
                 # and "No.N", "F.T.CROSSWORD" glued, "PUZZLE No. N" or "No.N Set by X" alone) read since (fa.ft_noisy_host).
                 fa.FT_NOISY_TITLE,
                 # 11-18 STparse6569: a Gale Sunday Times 1965-69 page refused "no reading parses" whose clue columns stand
                 # between its heading and its grid (fa.sunday_between_due).
                 fa.SUNDAY_BETWEEN,
                 # 11-18 r220: a Gale Telegraph 1990-2000 page whose grid read but whose clue columns began at a title box
                 # set mid-list (only the lower clues laid), its heading over the columns read since (fa.tele_head_due).
                 fa.TELE_HEAD,
                 # 11-18 r222: a Gale Times 1930-49 page unfiled for a clue whose number stood glued to the word before it
                 # across a gutter, behind a bar or comma, cut there since (fa.barred_number_due).
                 fa.BARRED_NUMBER,
                 # 11-18 r222: a Gale Telegraph weekday 2000-10..12 refused no reading parses, its grid off its Across
                 # heading and both clue columns right of it read since (fa.head_grid_due).
                 fa.HEAD_GRID,
                 # 11-18 r229: a Gale Sunday Telegraph page whose DOWN list was cut at a late number misread as 1 or 2 (fa.sunday_restart_due).
                 fa.SUNDAY_RESTART,
                 # 11-18 r235: an Independent page refused no ACROSS and DOWN lists, its third column and low DOWN heading read since (fa.indy_foot_tail_due).
                 fa.INDY_FOOT_TAIL,
                 # 11-18 r234: a Gale Independent page whose third clue column stood past the window's gutter (fa.indy_three_due)
                 fa.INDY_THREE,
                 # 11-19: an archive.org Guardian weekday page with no puzzle, its glued or lost title numbered by its date
                 # since (fa.guardian_set_rescan).
                 fa.GUARDIAN_SET,
                 # 11-19: an Independent page refused no ACROSS and DOWN lists, reread since (fa.indy_reparse_due)
                 fa.INDY_REPARSE,
                 # 11-19 r252: a Gale Sunday Telegraph 1977-98 page with a DOWN clue no reading laid, its second DOWN column under the grid read since (fa.sunday_under_down_due)
                 fa.SUNDAY_UNDER_DOWN, fa.SUNDAY_TOP, fa.SUNDAY_UNDER_WIDE, fa.SUNDAY_TAIL,
                 # 11-19 r253: an archive.org FT 1985-94 page with no puzzle, the band right of its grid read for its title
                 # since (fa.ft_right_rescan).
                 fa.FT_RIGHT,
                 # 11-19 r263: a Gale Sunday Times 1980-84 page held with ACROSS clues no reading laid, its band's merged lines read since (fa.sunday_merged_due)
                 fa.SUNDAY_MERGED,
                 # 11-19 r283: the same held page whose title stands under 0.2 grid widths over its grid (fa.sunday_merged2_due)
                 fa.SUNDAY_MERGED2,
                 # 11-19 r285: the same held page whose fourth column's numbers stand below the band's rows, a fifth beyond the crop (fa.sunday_band3_due)
                 fa.SUNDAY_BAND3,
                 # 11-19 r271: a Gale Independent page whose three clue columns stood in a later cached window (fa.indy_three_more_due)
                 fa.INDY_THREE_MORE,
                 # 11-19 r277: a Gale Times 1930-49 page unfiled over a clue only one reading printed, read again alone by the other readers (fa.solo_read_due)
                 fa.SOLO_READ,
                 # 11-19 r267: a 1930-49 Gale Times page blank "no other reading has" a short first word, its glued misread
                 # second-reader word parted since (fa.unglue_lead_due).
                 fa.UNGLUE_LEAD,
                 # 11-19 r273: a Gale Sunday Telegraph page with a clue "no other reading has" a word, laid from the reading that spelt it whole since (fa.sunday_vote_other_due)
                 fa.SUNDAY_VOTE_OTHER,
                 # 11-19 r291: a Gale Independent 2010-13 page whose first two clue columns under the grid ran together (fa.indy_under_split_due)
                 fa.INDY_UNDER_SPLIT,
                 # 11-19 r292: a Gale Independent 2011-13 page whose clue columns right of the grid were cut through their first line (fa.indy_right_cut_due)
                 fa.INDY_RIGHT_CUT,
                 # 11-19 r291: a Gale Telegraph page whose grid read a column short (its first column cut off by the crop
                 # under a bare ACROSS title box), the grid widened to the left since (fa.tele_left_due).
                 fa.TELE_LEFT,
                 # 11-19 r294: a Gale Independent page whose third clue column held 4-5 clue starts, read before INDY_THREE landed (fa.indy_three_few_due)
                 fa.INDY_THREE_FEW,
                 # 11-19 r296: a Gale Independent 2004 page whose third clue column began beside the grid, its first clues
                 # (4 and 5 down) read since (fa.indy_third_top_due).
                 fa.INDY_THIRD_TOP) + fix_reasons.of("unfiled_first")



def times_solution_work(unit):
    """Whether `unit` is solution work of a newest-first paper's puzzle: its reason one of
    TIMES_SOLUTION's (below LOW_ASK), or a read whose answers a stored heading links (fa.LIKELY[0])."""
    reason = unit.get("reason") or ""
    if reason in CORRECTS_HELD:
        return False  # it only corrects held answers (solution_unit): it goes with the other fixes
    return (reason.startswith(TIMES_SOLUTION)
            or (unit.get("kind") == "read" and fa.LIKELY[0] in (unit.get("likely") or {})))


#: The rank 2 reasons whose last read was refused or short and a fix landed
#: since: fa.likely_gain is 0 for these (it counts only fa.LIKELY causes), yet
#: they are the rereads that can file. Other rank 2 reasons ("inputs changed",
#: "titles changed", ...) are held behind them unless likely_gain > 0.
FIX_LANDED = ("short Times page, its third clue column read since", "solution short, read by other code",
              "solution short, its cells unclassified", "read without the VLM", "unfiled before its fix",
              "titles changed", fa.NO_TITLE_RESCAN, "answers held back by a clue with no enumeration",
              fa.SHORT_UNFITTED, fa.UNMERGED, fa.UNLISTED, fa.VLM_UNLISTED, fa.SHORT_WIDE, fa.REFUSED_GRID, fa.MATCHED_GRID,
              fa.NEAR_GRID, fa.TOUCHING_GRID, fa.UNCLASSIFIED_HELD, fa.LOST_WRITE, fa.RIGHT_FOREIGN_READ, fa.UNFILED_MODERN, fa.HEAVY_PRINT, fa.SUSPECT_HELD,
              fa.UNFILED_HELD, fa.HELD_CLASH, fa.VLM_FLOOR_SHORT, fa.LATE_STRIPS, fa.WIDE_STRIPS, fa.SURE_FRAMING, fa.OTHER_GRID_SHORT, fa.VLM_REJUDGED, fa.CANDIDATE_READS, fa.HELD_STRIPS,
              fa.HELD_ASKED, fa.HELD_LINKED, fa.RENUMBERED, fa.CLUE_SHORT, fa.CLASH_SHORT, fa.CLUE_WIDE, fa.OTHER_COPY, fa.NEAR_WORD, fa.WORDPLAY_SHORT,
              fa.CLUE_SOLVED, fa.SWAP_WORD, fa.DEFINED_WORD, fa.MISREAD_STRIPS, fa.AGREED_HELD, fa.WIDE_AGREED, fa.VLM_NAMED,
              fa.NAME_RIVALS, fa.ARGMAX_SHORT, fa.PAIRED_SHORT, fa.SPELT_SHORT, fa.FILED_NAME, fa.LATE_JUDGED, fa.VLM_RIVALED, fa.LATE_UNASKED, fa.FAR_DEFINED, fa.TIED_DEFINED, fa.LONG_FLOOR, fa.SHIFTED_WORD, fa.LINKED_ANSWER, fa.LINKED_NAME, fa.FULL_SHORT, fa.READ_CROSSED, fa.STRAY_GRID, fa.UNSURE_LONE, fa.RANKED_BLOCKS, fa.BLURRED_BLOCKS, fa.LETTERED_BLOCKS, fa.CLASSED_CLASH, fa.ONE_WORD_SHORT, fa.TWICE_READ, fa.FORCED_WORD, fa.VOUCHED_FIT, fa.CLUE_REPEATED, fa.LATE_LINKED, fa.ONE_BLANK_FIT, fa.FINAL_STRIPS, fa.BLIND_STRIPS, fa.PRINTED_CELLS, fa.PREPPED_STRIPS, fa.PRINTED_FIT, fa.SUNDAY_LISTED, fa.DASH_JOINED, fa.OLD_FORM, fa.LETTER_SPACED, fa.NAME_CLUSTER, fa.DERIVED_FORM,
              fa.NEIGHBOUR_TAIL, fa.PUNCT_MENDED, fa.STRIP_TAIL, fa.EDGE_LETTERS, fa.ALONE_READ, fa.BAND_GRID, fa.LEFT_SPLIT, fa.SCALED_GRID, fa.LEFT_LATE, fa.SCALED_EARLY, fa.LEAD_RETRY, fa.BAND_LATE, fa.SMALL_PAGE, fa.RIGHT_ADS, fa.FIFTIES_LEFT, fa.CLOSED_GRID, fa.LINKED_LEAD, fa.DOWN_CUT, fa.DOWN_FOOT,
              fa.INSET_GRID, fa.LONE_TITLE, fa.SPECK_MENDED, fa.STOP_TAIL, fa.OPENING_GUTTER, fa.RUN_ON_TAIL, fa.LAID_BLANKS, fa.ONES_COUNT, fa.SEE_RUNS_ON,
              fa.GF_TITLE, fa.GAP_VOTED, fa.FAILED_SCAN, fa.GF_UNREAD, fa.SHARED_WORD, fa.MARKED_WORD, fa.MARKED_NEXT_READ,
              fa.LINKED_COUNT_READ, fa.STRAY_LINK_READ, fa.BOOK_YIELDS, fa.FOOTER_TITLE, fa.TAIL_READ, fa.QUARTER_READ, fa.RIGHT_WIDE, fa.VLM_LAID, fa.SMALL_TITLE, fa.SMALL_HEADED, fa.CLUE_GARBLED, fa.VLM_PLAIN, fa.HEADINGS_JOINED, fa.WINNERS_TITLE, fa.SIDES_READ, fa.SUNDAY_SIDES, fa.SUNDAY_RIGHT, fa.QUICK_SET, fa.QUICK_HELD, fa.TELEGRAPH_NEXT_DAY, fa.TELEGRAPH_HOSTED, fa.TELEGRAPH_PRIZE_DAY, fa.TELEGRAPH_SATURDAY, fa.TELEGRAPH_WHOLE, fa.INDEPENDENT_HEADINGS, fa.INDEPENDENT_RIGHT, fa.INDY_BARRED, fa.FT_HEADINGS, fa.FT_CLUES, fa.FT_GLUED, fa.FT_THIRD, fa.SUNDAY_TIMES_FOOT, fa.SUNDAY_NUMBER, fa.WINNERS_NUMBER, fa.SUNDAY_WEEKLY, fa.SUNDAY_GRID, fa.SUNDAY_LEFT, fa.SUNDAY_BAND, fa.SUNDAY_PAIR, fa.SUNDAY_TITLE_GRID, fa.SUNDAY_OVER, fa.SUNDAY_CAPTION, fa.SUNDAY_STACKED, fa.SUNDAY_BETWEEN, fa.FT_NUMBER_MENDED, fa.TLS_MONTHLY, fa.SUNDAY_MID, fa.NUMBER_GRID, fa.SUNDAY_QUICKIE_CUT, fa.SUNDAY_UNDER, fa.SUNDAY_NOTICE, fa.SUNDAY_FEET, fa.SUNDAY_TALL, fa.SUNDAY_1970S, fa.PLAIN_LAID, fa.QUARTER_PLAIN, fa.QUARTER_BLANKS, fa.QUARTER_1934, fa.QUARTER_1935, fa.PLAIN_BETWEEN, fa.CLUE_BLOCK, fa.SUB_COLUMNS, fa.MID_OTHER, fa.SIDES_HEADED, fa.WEEKDAY_RIGHT, fa.LEFT_EDGE_GRID, fa.TELEGRAPH_CELLS, fa.FT_FAINT, fa.INDY_BARRED_LATE, fa.INDY_LINKS, fa.INDY_COLUMNS, fa.INDY_ABOVE, fa.INDY_WIDE, fa.INDY_DROPPED, fa.SUNDAY_FOOT, fa.IOS_TITLES, fa.TELEGRAPH_OWN, fa.TELEGRAPH_FIGURE, fa.INDY_REDATED, fa.INDY_PAIRED, fa.IOS_EVEN, fa.TELEGRAPH_LEAD_NUMBER, fa.TELEGRAPH_STOP, fa.TELEGRAPH_FITTED, fa.GUARDIAN_LAID, fa.GUARDIAN_CUT, fa.GUARDIAN_FOURTH, fa.GUARDIAN_NOTICE, fa.GUARDIAN_PAIR, fa.GUARDIAN_ACROSS, fa.INDY_OVER_PLAIN, fa.INDY_GUTTER_DOWN, fa.IOS_WORDS, fa.PALE_RULES, fa.INDY_THIN, fa.FT_LEAD_WHOLE, fa.FT_SIDE_RIGHT, fa.SUNTEL_RIGHT, fa.NUMBERLESS_LAID, fa.QUARTER_DOWN, fa.QUARTER_HEADLESS, fa.QUARTER_GLUED, fa.FT_SMALL_TEXT, fa.FT_TITLE_GLUED, fa.FT_NOISY_TITLE, fa.INDY_BANNER, fa.IOS_ENTRY_LINES, fa.SUNTEL_BY, fa.SUNTEL_BARE, fa.FT_SPECK_WORDS, fa.SUNDAY_ABOVE, fa.SUNDAY_WIDE, fa.SUNDAY_NOTICE_CUT, fa.SUNDAY_PRIZE_CUT, fa.SUNDAY_LEAD, fa.SUNDAY_RESTART, fa.INDY_THREE, fa.INDY_REPARSE, fa.SUNDAY_UNDER_DOWN, fa.SUNDAY_TOP, fa.SUNDAY_UNDER_WIDE, fa.SUNDAY_MERGED, fa.INDY_THREE_MORE, fa.SUNDAY_TAIL, fa.TELEQUICK, fa.TELEPAIR, fa.TELEPRIZE, fa.TELE_GRID, fa.TELEGRAPH_DATED, fa.GUARDIAN_SET, fa.FT_RIGHT, fa.INDY_FRAME, fa.WHOLE_INK, fa.FAINT_EDGE, fa.INDY_DOWN_FOOT, fa.INDY_UNDER, fa.IOS_FOOT, fa.SUNTEL_FOOT, fa.SUNTEL_LIST, fa.INDY_TITLED, fa.IOS_WRAP, fa.IOS_ACROSS, fa.IOS_LEAD, fa.DOWN_HALF, fa.BARRED_NUMBER, fa.SUB_REFUSED, fa.MARKED_HYPHEN, fa.COUNT_FIRST, fa.NUMBERLESS_FIT, fa.NUMBERLESS_EARLY, fa.TEL_TITLE_FAR, fa.BLOCK_FORTIES, fa.TELE_OVER, fa.TELE_HEAD, fa.MID_TIMES, fa.UNGLUE_LEAD, fa.SUNDAY_VOTE_OTHER, fa.SUNDAY_MERGED2, fa.SUNDAY_BAND3, fa.INDY_THREE_FEW, fa.INDY_THIRD_TOP,
                 # 11-17 r169: a 1935-39 Gale Times page unfiled with a light blank, a clue's number behind a "!", "[" or "("
                 # mark in a row ending on a lower-case word read since (fa.marked_rise_due).
                 fa.MARKED_RISE, fa.SOLO_READ) + fix_reasons.of("fix_landed")


def unproven_first(unit):
    """Whether `unit` is a Gale 2000 "no title found" reread (or the scan one waits on): ordered ahead of
    the newer year_evidence units so a first batch is read and judged (the 2007 third-column rereads had
    10 of 10 filed complete on 10-22; 2000's had not run, newest-first put them after all 2007's 301)."""
    return unit.get("paper") == "gale" and (unit.get("reason") == fa.NO_TITLE_RESCAN
                                            or bool(unit.get("fix") and (unit.get("date") or "")[:4] == "2000"))


def files_likely_tier(rank, unit):
    """A newest-first paper's unit's tier: 0 for one likely to file new
    (rank 0 or 1, fa.likely_gain > 0), 1 for a reread a fix landed for (a
    refusal's or one in FIX_LANDED), 2 for any other. A refusal's reread is
    not tier 0: "a fix landed" only means code touching its cause changed,
    and on 10-18 the 1,126 Gale no-reading-parses rereads (mostly the
    2005-06 layout) held 3,300 never-read FT pages behind them."""
    reason = unit.get("reason") or ""
    if rank <= 1 or fa.likely_gain(unit) > 0:
        return 0
    # Paul 10-22: 2007's 312 short third-column pages and 2000's ~208 "no title found" ones were planned but
    # stood at reads 4,534+ of 6,222 (tier 1, alternated one for one with FT never-read work, behind ~4,500
    # older "solution short" rereads): no 2007 read had started. Each is concrete evidence of a page that
    # can file, so they (and the scans they wait on, "fix") go in the first tier with the likely filers,
    # newest first among them.
    # A puzzle its read wrote that the corpus lost (fa.LOST_WRITE) is as good as never read: its page
    # filed once, so it files again (10-25: ~1,800 Gale Times pages, 1945-2014).
    if unit.get("fix") or year_evidence(unit) or reason in (fa.NO_TITLE_RESCAN, fa.INSET_GRID, fa.LONE_TITLE, fa.GF_TITLE, fa.FAILED_SCAN, fa.GF_UNREAD, fa.FOOTER_TITLE, fa.SMALL_TITLE, fa.SMALL_HEADED, fa.CLUE_GARBLED, fa.VLM_PLAIN, fa.LOST_WRITE,
                                                                    fa.HELD_TITLE, fa.HELD_LINKED, fa.HEADINGS_JOINED, fa.WINNERS_TITLE, fa.TELEGRAPH_NEXT_DAY, fa.TELEGRAPH_HOSTED, fa.TELEGRAPH_PRIZE_DAY, fa.TELEGRAPH_SATURDAY, fa.TELEGRAPH_WHOLE, fa.INDEPENDENT_HEADINGS, fa.INDEPENDENT_RIGHT, fa.INDY_BARRED, fa.FT_HEADINGS, fa.FT_CLUES, fa.FT_GLUED, fa.FT_THIRD, fa.SUNDAY_TIMES_FOOT, fa.SUNDAY_NUMBER, fa.WINNERS_NUMBER, fa.SUNDAY_WEEKLY, fa.SUNDAY_GRID, fa.SUNDAY_LEFT, fa.SUNDAY_BAND, fa.SUNDAY_PAIR, fa.SUNDAY_TITLE_GRID, fa.SUNDAY_OVER, fa.SUNDAY_CAPTION, fa.SUNDAY_STACKED, fa.SUNDAY_BETWEEN, fa.FT_NUMBER_MENDED, fa.TLS_MONTHLY, fa.SUNDAY_MID, fa.NUMBER_GRID, fa.SUNDAY_QUICKIE_CUT, fa.SUNDAY_UNDER, fa.SUNDAY_NOTICE, fa.SUNDAY_FEET, fa.SUNDAY_TALL, fa.SUNDAY_1970S, fa.PLAIN_LAID, fa.QUARTER_PLAIN, fa.QUARTER_BLANKS, fa.QUARTER_1934, fa.QUARTER_1935, fa.PLAIN_BETWEEN, fa.CLUE_BLOCK, fa.SUB_COLUMNS, fa.MID_OTHER, fa.SIDES_HEADED, fa.WEEKDAY_RIGHT, fa.LEFT_EDGE_GRID, fa.TELEGRAPH_CELLS, fa.FT_FAINT, fa.INDY_BARRED_LATE, fa.INDY_LINKS, fa.INDY_COLUMNS, fa.INDY_ABOVE, fa.INDY_WIDE, fa.INDY_DROPPED, fa.SUNDAY_FOOT, fa.IOS_TITLES, fa.TELEGRAPH_OWN, fa.TELEGRAPH_FIGURE, fa.INDY_REDATED, fa.INDY_PAIRED, fa.IOS_EVEN, fa.TELEGRAPH_LEAD_NUMBER, fa.TELEGRAPH_STOP, fa.TELEGRAPH_FITTED, fa.GUARDIAN_LAID, fa.GUARDIAN_CUT, fa.GUARDIAN_FOURTH, fa.GUARDIAN_NOTICE, fa.GUARDIAN_PAIR, fa.GUARDIAN_ACROSS, fa.INDY_OVER_PLAIN, fa.INDY_GUTTER_DOWN, fa.IOS_WORDS, fa.PALE_RULES, fa.INDY_THIN, fa.FT_LEAD_WHOLE, fa.FT_SIDE_RIGHT, fa.SUNTEL_RIGHT, fa.NUMBERLESS_LAID, fa.QUARTER_DOWN, fa.QUARTER_HEADLESS, fa.QUARTER_GLUED, fa.FT_SMALL_TEXT, fa.FT_TITLE_GLUED, fa.FT_NOISY_TITLE, fa.INDY_BANNER, fa.IOS_ENTRY_LINES, fa.SUNTEL_BY, fa.SUNTEL_BARE, fa.FT_SPECK_WORDS, fa.SUNDAY_ABOVE, fa.SUNDAY_WIDE, fa.SUNDAY_NOTICE_CUT, fa.SUNDAY_PRIZE_CUT, fa.SUNDAY_LEAD, fa.SUNDAY_RESTART, fa.INDY_THREE, fa.INDY_REPARSE, fa.SUNDAY_UNDER_DOWN, fa.SUNDAY_TOP, fa.SUNDAY_UNDER_WIDE, fa.SUNDAY_MERGED, fa.INDY_THREE_MORE, fa.SUNDAY_TAIL, fa.TELEQUICK, fa.TELEPAIR, fa.TELEPRIZE, fa.TELE_GRID, fa.TELEGRAPH_DATED, fa.GUARDIAN_SET, fa.FT_RIGHT, fa.INDY_FRAME, fa.WHOLE_INK, fa.FAINT_EDGE, fa.INDY_DOWN_FOOT, fa.INDY_UNDER, fa.IOS_FOOT, fa.SUNTEL_FOOT, fa.SUNTEL_LIST, fa.INDY_TITLED, fa.IOS_WRAP, fa.IOS_ACROSS, fa.IOS_LEAD, fa.DOWN_HALF, fa.BARRED_NUMBER, fa.SUB_REFUSED, fa.MARKED_HYPHEN, fa.COUNT_FIRST, fa.NUMBERLESS_FIT, fa.NUMBERLESS_EARLY, fa.TEL_TITLE_FAR, fa.BLOCK_FORTIES, fa.TELE_OVER, fa.TELE_HEAD, fa.MID_TIMES, fa.UNGLUE_LEAD, fa.SUNDAY_VOTE_OTHER, fa.SUNDAY_MERGED2, fa.SUNDAY_BAND3, fa.INDY_THREE_FEW, fa.INDY_THIRD_TOP,
                 # 11-17 r169: a 1935-39 Gale Times page unfiled with a light blank, a clue's number behind a "!", "[" or "("
                 # mark in a row ending on a lower-case word read since (fa.marked_rise_due).
                 fa.MARKED_RISE, fa.SOLO_READ):
        return 0
    if unit.get("fix") or reason in FIX_LANDED or (reason.startswith("refused ") and reason.endswith(" before its fix")):
        return 1
    return 2


def newest_first_papers():
    """The papers CT_NEWEST_FIRST names (comma-separated keys, e.g.
    "gale,times"), read at each call so a plan after an env change follows
    it; empty when unset: the order is then by rank and fa.likely_gain."""
    return frozenset(k.strip() for k in os.environ.get("CT_NEWEST_FIRST", "").split(",") if k.strip())


#: First year of the Gale Sunday Telegraph pages that ask the VLM in numbers. 11-10: 1964-77 pages (no
#: cryptic grid or the Quickie set) are CPU-only reads: ~17 asks for dozens of reads started, while 1978+
#: pages made 20-140 a year. As fills and as fresh units they held all 14 slots; the GPU sat empty.
SUNDAY_ASKS_FROM = 1978


def no_ask_sunday(unit):
    """Whether `unit` is a Gale Sunday Telegraph edition before SUNDAY_ASKS_FROM: it spools almost no asks."""
    if unit.get("paper") != "galesundaytelegraph":
        return False
    band = band_of(unit)
    return band is not None and int(band[1]) < SUNDAY_ASKS_FROM


#: The window of finished reads per reason whose new (uncached) VLM asks are kept, and how many of them
#: a reason needs before its average counts: 11-25 18:00 local, ten Gale Times 1930 rereads (FAR_RIGHT) held
#: the reserve slots while their answers were all cached ("vlm 14 cached"), the spool sat at 0 and the GPU at
#: 0%. A reason with fewer finished reads than ASK_MIN stays a fill, so a new reason is tried.
ASK_WINDOW = 8
ASK_MIN = 3
ASK_REASONS_MAX = 600


def ask_yield_path():
    return Path(os.environ.get("HOME") or "/tmp") / ".cache" / "corpus_queue" / "ask_yield.json"


#: [path, {reason: [new asks of its last ASK_WINDOW finished reads, oldest first]}] as last loaded or saved.
_ASK_YIELD = [None, {}]


def ask_yield_load(path=None):
    path = path or ask_yield_path()
    try:
        got = json.loads(path.read_text())
        return {str(k): [int(n) for n in v][-ASK_WINDOW:] for k, v in got.items()} if isinstance(got, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def ask_yield_store():
    """The per-reason window (ask_yield_load), read once per file path, kept in step by ask_yield_note."""
    path = ask_yield_path()
    if _ASK_YIELD[0] != path:
        _ASK_YIELD[:] = [path, ask_yield_load(path)]
    return _ASK_YIELD[1]


def ask_yield_note(reason, asks, path=None):
    """Record that a read of `reason` finished having spooled `asks` new VLM asks; the file keeps the last
    ASK_WINDOW per reason (read again first, so another queue's notes are kept). Returns the window."""
    path = path or ask_yield_path()
    store = ask_yield_load(path)
    window = (store.pop(reason, []) + [max(0, int(asks))])[-ASK_WINDOW:]
    store[reason] = window  # most recently read reasons last
    while len(store) > ASK_REASONS_MAX:
        store.pop(next(iter(store)))
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(store, indent=0))
        os.replace(tmp, path)
    except OSError:
        pass
    _ASK_YIELD[:] = [path, store]
    return window


def ask_yield_key(unit):
    """The window's key: paper and reason, since one reason text ("never read") spans papers that ask the
    VLM and papers that never do (the Listener reader), and only reads that need the VLM are noted."""
    return f"{unit.get('paper')}\t{unit.get('reason') or ''}"


def ask_dry(reason):
    """Whether the last finished reads of `reason` (at least ASK_MIN, at most ASK_WINDOW) averaged under one
    new VLM ask each: they run in plan order but fill no GPU slot (fills_gpu)."""
    window = ask_yield_store().get(reason) or []
    return len(window) >= ASK_MIN and sum(window) < len(window)


def fills_gpu(unit):
    """Whether `unit` is a read that asks the VLM: another paper's never-read read, or a
    CT_NEWEST_FIRST paper's reread of a page refused or unfiled before its fix (it reads
    its clue columns again; those papers' other rereads run on OCR alone). Paul 10-21:
    Times work goes ahead of FT's, and the GPU stays busy; the plan's order puts these
    Times rereads first."""
    if unit["kind"] != "read" or not needs_vlm(unit) or no_ask_sunday(unit):
        return False
    reason = unit.get("reason") or ""
    if reason.startswith(CPU_ONLY):
        return False  # answers_only: links answers, asks the VLM nothing
    if reason.startswith(LOW_ASK):
        return False  # solution rereads: minutes of CPU for 1-3 asks; they do not keep the VLM fed
    if reason.startswith((fa.QUICK_SET, fa.QUICK_HELD)):
        return False  # 11-10: Gale Sunday Telegraph Quickie-set rereads spool 0 asks ("0 asks spooled, target 4"); as fills they held the GPU empty
    if reason.startswith(fa.FOOTER_TITLE):
        return False  # 10-29: ~18 min of whole-page OCR before any ask; 6 counted as fills held the feed shut, GPU ~1%
    if ask_dry(ask_yield_key(unit)):
        return False  # 11-25: measured, not listed: its last finished reads spooled under one new VLM ask each (ask_yield_note)
    # Never-read reads of any paper, fix-landed rereads and canary-proven rereads ask the VLM.
    # 11-22: registry fix reasons (tools/reasons/, unfiled_first without fix_landed) were no fill: the feed's
    # never-read picks took the slots the reserve holds, and 170 Telegraph early-heading and 42 Independent
    # side-right rereads (plan index ~2,000) saw no start in 2 h while never-read reads behind them started.
    return (unit["rank"] <= 1 or "before its fix" in reason or reason in FIX_LANDED
            or is_fix_reread(unit) or canary_proven(unit))


#: Reasons of rereads that finish on CPU alone (answers_only, no VLM ask): they never feed the GPU.
#: fa.UNMERGED: a solution grid a full read read whole, its answers never merged; answers_only reads it
#: again whole (no light short, no strip asked) and merges them.
#: fa.HELD_TITLE: a page its scan found no title on, read answers-only under its held puzzle's number.
CPU_ONLY = ("inputs changed: answers linked", "scan stale, answers linked", fa.UNMERGED, fa.HELD_TITLE, fa.HELD_LINKED,
            fa.JUMBO_SOLUTION)  # a Jumbo solution grid read on CPU, asks the VLM nothing
#: Reasons of rereads that ask the VLM only a little: a Times solution reread spends 30-250 s of CPU, spools
#: 1-3 asks (solution strips are capped at vlm_reader STRIP_MAX) and defers. Paul 10-22: with all 18 slots
#: on these the GPU sat ~27% busy (~160 asks/h of ~400) while 798 FT never-read reads waited. They keep
#: their place in the plan (Times first) but are no fill: while spooled asks are under the feed target,
#: gpu_fill's reserve holds slots for reads that do ask. Unlike CPU_ONLY they are not answers-linked
#: (no batching) and not under the cpu-only cap (they would starve behind it).
LOW_ASK = ("solution short, its cells unclassified", "solution short, read by other code",
           "answers held back by a clue with no enumeration", fa.SHORT_UNFITTED, fa.UNLISTED, fa.VLM_UNLISTED, fa.SHORT_WIDE,
           fa.REFUSED_GRID, fa.MATCHED_GRID, fa.NEAR_GRID, fa.UNCLASSIFIED_HELD, fa.HEAVY_PRINT, fa.SUSPECT_HELD, fa.UNFILED_HELD,
           fa.HELD_CLASH, fa.VLM_FLOOR_SHORT, fa.LATE_STRIPS, fa.WIDE_STRIPS, fa.SURE_FRAMING, fa.OTHER_GRID_SHORT, fa.RENUMBERED, fa.VLM_REJUDGED, fa.CANDIDATE_READS,
           fa.HELD_STRIPS, fa.HELD_ASKED, fa.CLUE_SHORT, fa.CLASH_SHORT, fa.CLUE_WIDE, fa.OTHER_COPY, fa.NEAR_WORD, fa.WORDPLAY_SHORT,
           fa.CLUE_SOLVED, fa.SWAP_WORD, fa.DEFINED_WORD, fa.MISREAD_STRIPS, fa.AGREED_HELD, fa.WIDE_AGREED, fa.VLM_NAMED,
           fa.NAME_RIVALS, fa.ARGMAX_SHORT, fa.PAIRED_SHORT, fa.SPELT_SHORT, fa.FILED_NAME, fa.LATE_JUDGED, fa.VLM_RIVALED, fa.LATE_UNASKED, fa.FAR_DEFINED, fa.TIED_DEFINED, fa.LONG_FLOOR, fa.SHIFTED_WORD, fa.LINKED_ANSWER, fa.LINKED_NAME, fa.FULL_SHORT, fa.READ_CROSSED, fa.STRAY_GRID, fa.UNSURE_LONE, fa.RANKED_BLOCKS, fa.BLURRED_BLOCKS, fa.LETTERED_BLOCKS, fa.CLASSED_CLASH, fa.ONE_WORD_SHORT, fa.TWICE_READ, fa.FORCED_WORD, fa.VOUCHED_FIT, fa.CLUE_REPEATED, fa.LATE_LINKED, fa.ONE_BLANK_FIT, fa.FINAL_STRIPS, fa.BLIND_STRIPS, fa.PRINTED_CELLS, fa.PREPPED_STRIPS, fa.PRINTED_FIT, fa.SUNDAY_LISTED, fa.TELEGRAPH_CELLS, fa.FT_FAINT, fa.TELEGRAPH_FITTED)
#: Reason prefixes of a newest-first paper's solution work, ordered first of all (by_urgency; Paul 10-24:
#: the Times with their solutions first): the short-solution rereads (LOW_ASK), the answers-linked and
#: unmerged ones (CPU_ONLY) and the scans of the issues printing the answers (fa.HOST_REASONS).
TIMES_SOLUTION = LOW_ASK + CPU_ONLY + fa.HOST_REASONS


def reason_cap_for(ceiling):
    """Most units of one reason string running at once while other work waits: CT_REASON_CAP
    (integer, 0 = off), default max(2, ceiling // 3)."""
    try:
        v = int(os.environ.get("CT_REASON_CAP", ""))
    except ValueError:
        return max(2, ceiling // 3)
    return max(0, v)


#: Reasons whose units rarely end in a filed puzzle run at a third of the per-reason cap while other
#: work waits (low_yield_cap). 11-21/22, over 1,042 Gale-fetch Mephisto reads: 35 wrote a puzzle (3.4%),
#: 907 left lights blank (median 45% of a page's lights, "no clue read for it"), each result taking ~2.4
#: unit runs; they held their cap of 6 slots in 18, 27% of all unit time, at ~0.75 unit-hours a filed
#: puzzle against ~0.17 for the dailies' never-read reads and their scans. CT_LOW_YIELD_DIV overrides
#: the divisor (1 = the plain cap).
LOW_YIELD = ("never read (Gale fetch)",)


def low_yield_cap(reason, cap, vlm_busy=False):
    """The most units of `reason` at once while other work waits: `cap` (reason_cap_for; 0 = off), or
    for a LOW_YIELD reason a third of it (CT_LOW_YIELD_DIV), at least 1, and none at all while the VLM
    has a backlog (`vlm_busy`: asks spooled at or over the feed target). 11-22 00:00-04:50 UTC: Mephisto
    Gale-fetch reads made 505 of 1,527 VLM asks (33%, 5.0 an edition against 2.1-4.1 for the dailies)
    for 3.4% of their reads filed, while 80 of 92 deferred reads waited behind 8+ spooled asks: with the
    VLM busy their asks only delay the asks of pages that file. They start again once the spool is short."""
    if not cap or not (reason or "").startswith(LOW_YIELD):
        return cap
    if vlm_busy and os.environ.get("CT_LOW_YIELD_BUSY", "0") != "1":
        return 0
    try:
        div = max(1, int(os.environ.get("CT_LOW_YIELD_DIV", "3")))
    except ValueError:
        div = 3
    return max(1, cap // div)


def vlm_feed_reads():
    """The most gpu_fill reads running at once: CT_VLM_FEED_READS (default 8). A fill spends 100-500 s
    on OCR before its first ask and then makes only a few, so keeping the VLM fed takes many reads in
    the pipe, not just slots + PIPELINE; this cap is separate from the Times read pool."""
    try:
        return max(1, int(os.environ.get("CT_VLM_FEED_READS", "8")))
    except ValueError:
        return 8


def vlm_feed_target():
    """The asks (spooled plus VLM-needing reads in flight) the queue keeps the VLM fed with:
    CT_VLM_FEED (default 4), at least the stage's slots + PIPELINE (vlm_reader.feed_target: a read
    below it waits in-process for its spooled asks' answers rather than defer)."""
    return vlm_reader.feed_target()


def vlm_feed_ahead():
    """The asks (spooled plus those running fills will make) gpu_fill keeps ahead of the GPU:
    CT_VLM_FEED_AHEAD (default 40, ~9 min of the drainer's ~4 asks/min, the p90 lead of a never-read
    read). Never below vlm_feed_target(); fills are still bounded by vlm_feed_reads() and the free
    read slots, the unit ceiling and CT_VLM_SPOOL_MAX."""
    try:
        return max(vlm_feed_target(), int(os.environ.get("CT_VLM_FEED_AHEAD", "40")))
    except ValueError:
        return max(vlm_feed_target(), 40)


def vlm_fill_asks():
    """The asks a running fill is counted to make (CT_VLM_FILL_ASKS, default 2: a fill spools about 2 asks, 0-5 seen 11-21; 0 = count none)."""
    try:
        return max(0, int(os.environ.get("CT_VLM_FILL_ASKS", "2")))
    except ValueError:
        return 2


def vlm_feed_scans():
    """The most scans gpu_fill keeps running for fill reads that wait on them: CT_VLM_FEED_SCANS (default 4)."""
    try:
        return max(0, int(os.environ.get("CT_VLM_FEED_SCANS", "4")))
    except ValueError:
        return 4


def gpu_fill(read_cands, tried, busy, waits, vlm_waits, spooled, full, running_fills, max_fills,
             scan_of=None, scanning=frozenset(), max_scans=0, ahead=0, per_fill=0, prefer=(), rereads_room=None):
    """The units to start ahead of the queue's order because the VLM stage is short of asks (spooled
    below vlm_reader.slots() + PIPELINE) while CT_NEWEST_FIRST papers' OCR-only work holds the read
    pool: the next never-read reads of other papers that ask the VLM, as many as keep running fills
    (all of them, however old: each is asks still to come) under `max_fills` (the caller bounds it by
    CT_VLM_FEED_READS and the free read slots, not by Times' share of the pool). Empty with a fed VLM or
    a full spool.

    Only when no such read is ready (Paul 10-23: GPU 0% for 6+ min, all 656 FT never-read reads waiting
    on FT scans planned behind ~1,850 Gale stale scans, the Gale before-its-fix rereads on their own
    pages' stale scans) does it return the scans those fill reads wait on (`scan_of(u)`: the scan unit or
    None), in the reads' order, one per page, so that at most `max_scans` such scans run at once (a
    running scan in `scanning` that a fill read waits on counts). Ready reads always come first: on
    10-21, when a waiting read's scan was taken whenever met, 15 of ~25 feed starts were scans.

    `prefer`: the (unit, key) of the reads that can supply a puzzle's missing answers (solution_unit), taken before the rest
    of `read_cands` (12-06 owner: scan reading is for getting solutions): a fill read that asks the VLM and supplies answers
    is picked ahead of one that does not, while the picks still go on to the others, so the GPU stays fed whenever no
    supplying read is ready. The queue's order already leads with them; this holds for reads it left out of place
    (fresh reads laid out since the plan, interleaved with the plan's by fresh_turns).

    `rereads_room`: how many fills that are rereads supplying no missing answers (reads_class "fix", not solution_unit) may be
    picked: the free slots the ready solution reads (`prefer`) leave (None: no bound). 12-06 16:44-18:07: 21 of the 22 such
    rereads that started (half-turn, "starts mid-clue", ...) were fill picks, which the walk starts before the queue's order,
    while ~3,600 published-solution rereads (raw_first, plan places 100-3,720) had not one start. Never-read fills, and
    fills that supply answers, are not bound."""
    target = vlm_feed_target()
    yielded = 0
    # Lead time: a fill spends minutes on OCR before its first ask (never-read Gale reads: median 170 s,
    # p90 550 s over 5,700 reads) while the GPU drains ~4 asks/min, so a spool at the target is empty
    # before the next fill asks. Each running fill counts `per_fill` asks still to come toward `ahead`.
    ahead = max(target, ahead)
    coming = spooled + per_fill * running_fills
    if full or spooled >= ahead or coming >= ahead:
        return []
    left = min(max_fills - running_fills, max(target - spooled, -(-(ahead - coming) // per_fill) if per_fill else 0))
    out, waiting, seen = [], [], set()
    for u, k in itertools.chain(prefer, read_cands):
        if left <= 0:
            break
        if k in seen:
            continue
        seen.add(k)
        if not (fills_gpu(u) and k not in tried and k not in busy and not vlm_waits(u)):
            continue
        if rereads_room is not None and reads_class(u) == "fix" and not solution_unit(u):
            if yielded >= rereads_room:
                continue  # a solution read can take that slot: it does not go to a reread that supplies no answers
            if not waits(u):
                yielded += 1
        if not waits(u):
            out.append(u)
            left -= 1
        elif not out and scan_of is not None and max_scans > 0:
            waiting.append(u)
    if out or not waiting:
        return out
    # No fill read is ready: bring forward the scans the waiting ones need.
    feeding = {(u["paper"], u["rel"]) for u in waiting if (u["paper"], u["rel"]) in scanning}
    room = max_scans - len(feeding)
    seen = set(feeding)
    for u in waiting:
        if room <= 0:
            break
        pr = (u["paper"], u["rel"])
        if pr in seen:
            continue
        seen.add(pr)
        s = scan_of(u)
        if s is None or key_of(s) in tried or key_of(s) in busy:
            continue
        out.append(s)
        room -= 1
    return out


def cpu_only_unit(unit):
    """Whether `unit` never asks the VLM: a "scan stale" scan or an answer-linked reread."""
    if solution_unit(unit):
        return False  # it leads the plan; no cap holds it back
    reason = unit.get("reason") or ""
    if unit["kind"] == "scan":
        return reason.startswith("scan stale")
    return unit["kind"] == "read" and reason.startswith(CPU_ONLY)


#: The most answers-linked rereads of one item read in one unit process (CT_ANSWERS_BATCH; 1 turns
#: batching off). Each such read costs ~110 s wall / ~135 CPU-s, nearly all per-process setup (ledger and
#: held lists, the solution-heading index, OCR model init); in one process the 2nd-6th puzzle cost ~0 s.
ANSWERS_BATCH = max(1, int(os.environ.get("CT_ANSWERS_BATCH") or 8))
#: Seconds a batch's read limit grows by for each edition past its first (up to the larger of the
#: read limit and BATCH_LIMIT_MAX).
BATCH_EXTRA_SECONDS = 120
BATCH_LIMIT_MAX = 3600


def answers_linked(unit):
    """Whether read `unit` is due only because a solution grid is linked now (its reread is answers_only):
    its reason is one of CPU_ONLY, or its "likely" kinds (what fa.likely predicts the read files, shown
    as its detail, "answers linked x1") are all "answers linked" (the reason itself is then "inputs
    changed" or "scan stale, answers missing")."""
    if unit["kind"] != "read" or unit["paper"] not in fa.FILERS:
        return False
    if (unit.get("reason") or "").startswith(CPU_ONLY):
        return True
    kinds = set(unit.get("likely") or ()) or {k.rpartition(" x")[0] or k for k in (unit.get("detail") or "").split(", ") if k}
    return kinds == {"answers linked"}


#: The most LOW_ASK (short-solution) rereads of one paper read in one unit process (CT_LOWASK_BATCH; 1 turns
#: it off). 11-14: 1,331 answers-only units spent 18,816 CPU-s in 5 h, ~18 s of each in setup before the
#: first stage (solution_sources and sister_solutions linking, load_known, edition_dirs, imports). Modest
#: so a batch holds its slot a few minutes at most: each edition files as it ends, and one deferred for
#: the VLM (asks spooled) does not end the others' reads (file_archive_org_puzzles._run, "tolerant").
LOW_ASK_BATCH = max(1, int(os.environ.get("CT_LOWASK_BATCH") or 4))


def low_ask_batchable(unit):
    """Whether read `unit` is a LOW_ASK reread of an archive.org paper (batched with others of its paper)."""
    return (unit["kind"] == "read" and unit["paper"] in fa.FILERS
            and (unit.get("reason") or "").startswith(LOW_ASK))


def batch_kind(unit):
    """"answers" (answers_linked), "low_ask" (low_ask_batchable) or None: the reads batched together are of one kind."""
    if answers_linked(unit):
        return "answers"
    return "low_ask" if low_ask_batchable(unit) else None


def batch_mates(unit, cands, tried, busy, ready, size=None):
    """The reads that go with read `unit` in its process: up to `size` - 1 of `cands` ((unit, key) pairs in
    the queue's order) of the same paper, the same rank and the same batch_kind, not tried nor busy and for
    which `ready(unit)` holds (not waiting on a scan or the VLM). Answers-linked reads (ANSWERS_BATCH)
    must also share an item (the part of the edition's name before the "/"); LOW_ASK rereads
    (LOW_ASK_BATCH) need only the paper, the setup they share being the paper's. Empty for any other unit."""
    kind = batch_kind(unit)
    if kind is None:
        return []
    size = (ANSWERS_BATCH if kind == "answers" else LOW_ASK_BATCH) if size is None else size
    if size <= 1:
        return []
    item = unit["rel"].partition("/")[0]
    out = []
    for v, k in cands:
        if len(out) >= size - 1:
            break
        if (v["paper"] != unit["paper"] or v["rel"] == unit["rel"] or v["rank"] != unit["rank"]
                or k in tried or k in busy or batch_kind(v) != kind
                or kind == "answers" and v["rel"].partition("/")[0] != item):
            continue
        if ready(v):
            out.append(v)
    return out


def batch_mate_keys(unit):
    """The keys of the other editions read in `unit`'s process (its "batch"): none for a unit read alone."""
    return [("read", unit["paper"], r) for r in unit.get("batch") or ()]


def batch_note(unit):
    """What a log line says of the editions batched with `unit`: " (+N batched)" or nothing."""
    return f" (+{len(unit['batch'])} batched)" if unit.get("batch") else ""


def unit_limit(unit, base):
    """Seconds `unit` may run before it is killed: `base` (its kind's limit), and for a read batching
    several editions BATCH_EXTRA_SECONDS more for each past the first, never past the larger of `base`
    and BATCH_LIMIT_MAX."""
    extra = len(unit.get("batch") or ())
    if not extra or unit["kind"] != "read":
        return base
    return min(base + BATCH_EXTRA_SECONDS * extra, max(base, BATCH_LIMIT_MAX))


def newest_first(unit):
    """Whether `unit` is of a paper CT_NEWEST_FIRST names and not rank 0.
    Such a unit is never held back as a backlog's (queue's `fed`) nor as a
    whole-corpus re-read (fa.BLANKET) behind more urgent work: it is the
    most urgent there is, so its scan is not starved by ready older reads."""
    return solution_unit(unit) or unit["rank"] != 0 and unit["paper"] in newest_first_papers()


def solution_unit(unit):
    """Whether `unit` (a scan or read) can SUPPLY a filed puzzle's missing answers, so it leads the plan (by_urgency) and no cap
    holds it back (non_times_unit, the reason cap, reserve_held, newest_first, the VLM spool's hold; fix_held keeps one slot
    for never-read pages). Paul 12-06: scan reading is for getting solutions, so we need not cold solve them: a read that only
    corrects answers a puzzle already holds is not one (12-06 log, 23:40-00:27: of ~480 solution-led starts nearly all were such
    corrections; the heading reads of ~5,300 puzzles with no answers had not started). It supplies when
    - its edition prints the solution of a puzzle held with answers blank or short (solution_serving.tag's "serves", a fact the
      plan carries) and it is no clue or annotation fix of that edition, or
    - its reason names a puzzle with blank or short answers (solution_reason: a short or refused solution grid read again, a
      solution heading missed and read, a host scan of the issue printing answers), or a fetched solution page is unread, or
    - the read is predicted to complete a puzzle its last read left short (fa.LIKELY: answers_gain).
    A reason in CORRECTS_HELD (a held answer doubted, wrong or read off another puzzle's grid) never is, whatever its edition
    serves: it goes behind with the other fixes."""
    kind = unit.get("kind")
    if kind not in ("scan", "read"):
        return False
    reason = unit.get("reason") or ""
    if reason in CORRECTS_HELD or reason in CHECKS_MODEL:
        return False
    if doubted_unit(unit):
        return True  # urgency_tier -1: its request doubts a held answer, so no cap but the last never-read slot holds it
    if solution_reason(reason) or (str(unit.get("rel", "")).startswith(SOLUTION_PREFIXES) and not listener_stamp_reread(unit)):
        return True
    if kind == "read" and answers_gain(unit):
        return True
    return bool(unit.get("serves") or unit.get("solution_wait")) and reads_class(unit) != "fix"


def answers_gain(unit):
    """Whether read `unit` is predicted to complete a puzzle whose answers its last read left short (its "likely" kinds,
    SUPPLY_LIKELY: a stored heading links its grid, the next issue's text holds the answers, the grid lacks a few lights)."""
    return not SUPPLY_LIKELY.isdisjoint(unit.get("likely") or ())


#: The kinds fa.likely predicts a read to file a puzzle whole by, bar the one that mends blank CLUES: each is a puzzle left
#: with answers missing.
SUPPLY_LIKELY = frozenset(fa.LIKELY) - {fa.LIKELY[3]}
#: The solution rereads that only correct answers a puzzle holds already (a registry reason flagged `corrects`; fa.RENUMBERED:
#: the answers sat under another number): solution_unit leaves them with the other fixes.
CORRECTS_HELD = frozenset((fa.RENUMBERED, *fix_reasons.of("corrects")))
#: The rereads that read a printed solution only to check the answers a model solved (a registry reason flagged `checks`; their
#: reads are answers-only, so they stand in fa.SOLUTION_FIXES). They supply no missing answer: no solution_unit, no tier but the last.
CHECKS_MODEL = frozenset(fix_reasons.of("checks"))
#: The reasons of rereads that read or link a filed puzzle's answers: the answers-only solution rereads (fa.SOLUTION_FIXES, which
#: ends with the registry's solution_fix) and the registry's heading and winners reads (fix_reasons "solution").
SOLUTION_REASONS = frozenset(fa.SOLUTION_FIXES) | frozenset(fix_reasons.of("solution")) | {ftp.SOLUTION_ZONE_READ}
#: The Listener pool's fetched solution editions (Jumbo, TLS): answers only, CPU.
SOLUTION_PREFIXES = (gale_jumbo_read.SOLUTION_PREFIX, gale_tls_read.SOLUTION_PREFIX)


@functools.lru_cache(maxsize=None)
def solution_reason(reason):
    """Whether a reread of `reason` reads or links the answers of a puzzle that lacks them (solution_unit): SOLUTION_REASONS, or
    TIMES_SOLUTION's (the short-solution rereads, answers-linked and unmerged ones, the host scans); not CORRECTS_HELD's."""
    return bool(reason) and reason not in CORRECTS_HELD and reason not in CHECKS_MODEL and (reason in SOLUTION_REASONS or reason.startswith(TIMES_SOLUTION))


#: The slots the rereads that only correct puzzles we hold (correcting_unit) take together while work that can add a new puzzle waits.
#: 12-16 14:55-16:30: ~13 reasons flagged `corrects` stood in tier 3, ahead of every never-read, "again" and fix reread, passed the fix
#: share (fix_held) and each held its own reason cap of 1, so 3-4 of 8 slots (4.3 of 11.1 slot-hours) ran them for 1 new puzzle
#: while the slots' other work wrote 6.5 an hour; the six reasons the owner listed wrote 0.
CORRECTION_SLOTS = 1


def correcting_unit(unit):
    """Whether read `unit` only corrects a puzzle we hold: its reason is in CORRECTS_HELD and it supplies no puzzle (never_read_unit: a
    first read of a page, an "again" read of one left unsaved, a "corrects" fix of a puzzle whose file is gone)."""
    return unit.get("kind") == "read" and (unit.get("reason") or "") in CORRECTS_HELD and not never_read_unit(unit)


def corrections_held(live, adds_wait, slots=CORRECTION_SLOTS):
    """Whether a correcting read (correcting_unit) waits: work that can add a new puzzle waits (`adds_wait`) and the correcting reads
    already take their `slots` together (`live` running, of every such reason)."""
    return bool(adds_wait) and live >= slots


#: How often (seconds) the Trove articles are planned again: stat-ing
#: every article's inputs takes ~5s, and a new article is never urgent.
TROVE_REPLAN = 300
_TROVE = {}


def trove_plan(reread, asked):
    """file_trove_puzzles.plan()'s units, made again every TROVE_REPLAN
    seconds or when the annotation asks change."""
    asked = frozenset(asked)
    if _TROVE.get("asked") != asked or time.monotonic() - _TROVE.get("at", -TROVE_REPLAN) >= TROVE_REPLAN:
        units = [{**u, "kind": "read", "paper": "trove"} for u in ftp.plan(reread=reread, asked=asked)]
        _TROVE.update(asked=asked, at=time.monotonic(), units=units)
    return _TROVE["units"]


def transient_oserror(e):
    """A momentary refusal (EAGAIN, EINTR, EBUSY) from a CIFS lock, not a share that is gone."""
    return isinstance(e, (BlockingIOError, InterruptedError)) or getattr(e, "errno", None) in (errno.EAGAIN, errno.EINTR, errno.EBUSY)


def ledger_retry(fn, *args, tries=5, pause=2.0):
    """fn(*args), asked again `tries` times, `pause` s apart, while it fails transiently
    (11-16 20:30: open() of filed-gale.jsonl raised EAGAIN and killed the queue)."""
    for n in range(tries):
        try:
            return fn(*args)
        except OSError as e:
            if not transient_oserror(e) or n == tries - 1:
                raise
            time.sleep(pause)


def key_of(unit):
    return unit["kind"], unit["paper"], unit["rel"]


#: A read or scan killed for running past its limit is not started again for OVERRUN_HOLD seconds, doubled
#: for each kill of it so far, at most OVERRUN_HOLD_MAX (11-20/21: two Gale FT reads, 1993-07-09 and
#: 1993-07-22, were started 38 times in two days and each time held a unit slot at 100% of a core for the
#: whole 3600 s limit: 23 unit-hours on 11-21, 1 slot in 8 with the ceiling at 8). Kept in a file, so a
#: re-exec or a new slice keeps the hold; keyed by the unit's reason too, so a fix that re-dues it under
#: a new reason is tried at once. CT_OVERRUN_HOLD overrides (0 = off).
OVERRUN_HOLD = int(os.environ.get("CT_OVERRUN_HOLD") or 6 * 3600)
OVERRUN_HOLD_MAX = 7 * 86400


def overrun_path():
    return Path(os.environ.get("HOME") or "/tmp") / ".cache" / "corpus_queue" / "overruns.json"


def overrun_key(unit):
    return "|".join((unit["kind"], unit["paper"], unit["rel"], unit.get("reason") or ""))


def overrun_note(store, key, now, code=""):
    """`store` ({key: [kills, when last, code key]}) with one more kill of `key` at `now` (epoch seconds), made
    by the code `code` (unit_code_key). The kills only grow: a retry after a code change that hangs again waits longer."""
    return {**store, key: [(store.get(key) or [0, 0])[0] + 1, now, code or ""]}


def overrun_hold(entry, now, hold=None, code=""):
    """Seconds left before a unit killed `entry[0]` times, last at `entry[1]`, may start again: `hold`
    (OVERRUN_HOLD) after the first kill, doubled for each one more, never over OVERRUN_HOLD_MAX. 0: start.
    Also 0 when `code` (unit_code_key now) is not the code the kill was made by (entry[2]): the code it runs
    changed, so it is tried once more. An entry with no code noted (made before this) holds by time alone."""
    hold = OVERRUN_HOLD if hold is None else hold
    if not entry or hold <= 0:
        return 0
    kills, last = entry[0], entry[1]
    killed_by = entry[2] if len(entry) > 2 else ""
    if code and killed_by and code != killed_by:
        return 0
    return max(0, last + min(OVERRUN_HOLD_MAX, hold * 2 ** min(kills - 1, 20)) - now)


#: unit_code_key's answers: {(module, roots): (asked at, key)}, asked again after CODE_KEY_TTL s (the key
#: reads the tools/ tree's file stamps, and the dispatch walk asks for each held unit it passes).
_CODE_KEYS = {}
CODE_KEY_TTL = 60


def unit_code_roots(unit):
    """(module, [root names]) of the code `unit` runs in its own process (run_unit's branches)."""
    rel, paper = unit["rel"], unit["paper"]
    if paper == "trove":
        return "file_trove_puzzles", ["read_unit"]
    if paper == "listener":
        if rel.startswith("rejoin:"):
            return "file_gale_listener", ["rejoin_unit"]
        if rel.startswith(gale_mephisto_read.PREFIX):
            return "gale_mephisto_read", ["read_unit"]
        if rel.startswith(gale_jumbo_read.PREFIX):
            return "gale_jumbo_read", ["read_unit"]
        if rel.startswith(gale_tls_read.BACK_PREFIX):
            return "gale_tls_read", ["read_back_unit"]
        if rel.startswith(gale_tls_read.PREFIX):
            return "gale_tls_read", ["read_unit"]
        return "gale_listener", ["read_unit"]
    return UNIT_MODULES[None], ["scan_unit" if unit["kind"] == "scan" else "read_unit"]


def unit_code_key(unit, now=None):
    """A hash of the definitions `unit` runs (code_reach.key from its entry point), "" when it cannot be worked
    out: what a kill is noted under, so a change to the code the unit runs (and no other) ends its hold."""
    try:
        module, roots = unit_code_roots(unit)
        q = (module, tuple(roots))
        now = time.monotonic() if now is None else now
        hit = _CODE_KEYS.get(q)
        if hit is None or now - hit[0] > CODE_KEY_TTL:
            hit = _CODE_KEYS[q] = (now, code_reach.key(module, roots))
        return hit[1]
    except Exception:
        return ""


def overruns_load(path=None):
    try:
        got = json.loads((path or overrun_path()).read_text())
        return ({k: [int(v[0]), float(v[1]), str(v[2]) if len(v) > 2 else ""] for k, v in got.items()}
                if isinstance(got, dict) else {})
    except (OSError, ValueError, TypeError, IndexError):
        return {}


def overruns_save(store, path=None):
    path = path or overrun_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(store, indent=0, sort_keys=True))
        os.replace(tmp, path)
    except OSError:
        pass


def scan_share(ceiling, reads_due, pair=None, reread=None, ready_first=0, serving=0):
    """The most scans at once while reads are due; None when no read waits (scans keep their whole pool).
    Unmeasured (`pair` None: scan_pair_rate of all decades, `reread`: reread_rate): a third of the unit ceiling, at least 1.
    Measured: the ceiling in proportion to a never-scanned page's new files per unit-hour (scan plus read) and the
    waiting rereads', at least 1 and at most what leaves the reads their measured share of the time (the pair's
    read_fraction, at least 1 slot). While more scanned pages wait for their first read, or for a hint-redo one
    (`ready_first`), than there are slots, scans hold no more than the unmeasured third: those reads need no scan. 12-04 20:03-21:05 UTC: scans held to a third while never-read reads ran out (3.0 against 0.8).
    While more scans of editions printing a missing solution wait (`serving`) than there are slots, scans hold at least half (or a third, below):
    such a scan pays in the puzzle of ANOTHER edition (its answers-linked reread), which the pair's own new files leave out.
    12-07: 1,700 fetched FT solution pages waited behind 2 scan slots of 8, the scans and their rereads giving ~20 puzzles
    their whole answers per unit-hour and the Times solution-grid rereads in the other slots ~6. A third while `ready_first`
    pages wait past the slots: 12-11, 8 of 16 slots scanned ~150 pages ahead of the first reads, of which 2-3 ran (76 new an hour)."""
    if not reads_due:
        return None
    return max(_scan_share(ceiling, pair, reread, ready_first),
               0 if serving <= ceiling else max(1, ceiling // 3) if ready_first > ceiling else ceiling // 2)


def feeding_scans(share, feeder_cap):
    """The most scans at once while feed_scans runs: the larger of the scan share and the never-read slots no ready read
    fills, not their sum. 12-10 12:42-12:54: share plus feeders came to the whole ceiling, the queue lists scans first, and
    all 16 slots scanned while no read started."""
    return max(share, feeder_cap)


def _scan_share(ceiling, pair, reread, ready_first):
    """scan_share with reads due, before the scans that serve a missing solution."""
    if pair is None or reread is None:
        return max(1, ceiling // 3)
    rate, read_fraction = pair
    keep = max(1, math.ceil(ceiling * read_fraction - 1e-9))
    share = ceiling * rate / (rate + reread) if rate + reread > 0 else ceiling / 3
    return max(1, min(round(share), ceiling - keep, ceiling // 3 if ready_first > ceiling else ceiling))


def times_scans_pending(scan_lists, tried, busy, scanned):
    """The CT_NEWEST_FIRST papers' queued scans not yet tried, running or done: each is for a read of
    those papers (only_evidence keeps no other scan), so while any is left the Times work still has
    something to start and FT may fill only the slots it cannot use. Empty with no CT_NEWEST_FIRST."""
    named = newest_first_papers()
    if not named:
        return []
    return [u for us in scan_lists for u in us
            if u["paper"] in named and not stale_rescan(u) and key_of(u) not in tried and key_of(u) not in busy
            and (u["paper"], u["rel"]) not in scanned]


#: Paul 11-03: never-scanned Gale FT 2003 scans (600-1500 s each, 25 of 27 found no puzzle) held up to ~10
#: of the ~18-20 unit slots while Times 1933 reads waited and the VLM idled. While a Times (CT_NEWEST_FIRST
#: paper) read or scan is due or running, the other papers' scans and reads (FT, Guardian, Telegraph ...;
#: not the Listener's or Trove's own pools, nor fetches) keep at most this many units, as the Listener does.
NON_TIMES_BESIDE_TIMES = int(os.environ.get("CT_NON_TIMES_BESIDE_TIMES") or 2)


def non_times_unit(unit, times_papers):
    """Whether `unit` is a scan or read of a paper outside the CT_NEWEST_FIRST set `times_papers` and
    outside the Listener's and Trove's own pools (fetches are no scan or read)."""
    return (unit["kind"] in ("scan", "read") and unit["paper"] not in times_papers
            and unit["paper"] not in ("listener", "trove") and not solution_unit(unit))


def times_startable(times_reasons, taken, reason_live, cap):
    """Whether a Times unit could start now: one of `times_reasons` (key -> reason) not in `taken` (tried or
    running) whose reason runs under `cap` units (0 = no cap). 12-04: five slow withdrawn-puzzle rereads running,
    the rest of their reason held by its cap, kept 13,000 never-read pages of other papers to two slots."""
    return any(k not in taken and not (cap and reason and reason_live.get(reason, 0) >= cap)
               for k, reason in times_reasons.items())


#: Gates that only order who gets a slot while it is contended, in the order they give way (idle_relax_level).
RELAX_FIRST = ("non-Times cap", "reason cap", "scan yield", "slot reserve", "fix slots owed")
RELAX_LAST = "fix share"


def idle_relax_level(level, begun, ceiling_left, gate_hits):
    """The give-way level for the next walk: 0 every cap holds; 1 the RELAX_FIRST caps give way;
    2 the fix share gives way too. A walk that begins nothing with unit slots empty means no unit those caps let
    through could start, so what they hold back would only leave the slots empty: the next walk lifts the caps that
    refused units, never-read work first (level 1: the non-Times cap held never-read Telegraph reads for Times
    work that could not start), the fix share only if a walk with level 1 still left the slots empty, so a fix
    reread never takes a slot a never-read read could. Any start or a full ceiling returns to 0, so the caps
    hold again as soon as the slots are contended. 12-04: 4 of 8 slots sat empty for 63 s under the non-Times
    cap (Times work 'due' that the full spool kept from starting), and the pass's walk was skipped as unchanged."""
    if begun or ceiling_left <= 0 or not gate_hits:
        return 0
    if level < 1 and any(g in gate_hits for g in RELAX_FIRST):
        return 1
    return 2 if RELAX_LAST in gate_hits else (level if level else 0)


def non_times_held(unit, times_papers, times_due, live, cap):
    """Whether `unit` waits for Times work: Times work is `times_due`, the non-Times units running
    (`live`) are at `cap`, and `unit` is another one."""
    return times_due and live >= cap and non_times_unit(unit, times_papers)


def fix_share_open(unit, fix_live, fix_quota, share_held):
    """Whether fix reread `unit` (reads_class "fix") passes the non-Times cap: the fix class has a slot left in its share
    (`fix_live` running of `fix_quota`) and the share, which orders its reasons by measured yield (fix_split), does not hold
    this one (`share_held`, called only then). The cap held every non-Times fix reread ahead of the share while Times work
    was due, so the share saw the Times' alone: 12-16, FT fix rereads wrote 15-22 a slot-hour (04:00-10:00) and ran 11 times
    in four hours (never-read Telegraph pages, 2.6-3.4, took 4-5 of 10 slots and no slot sat empty for the cap to give way),
    "fix share: 0 fix rereads running of 6 slots". The cap goes on holding scans, and reads that are no fix reread."""
    return reads_class(unit) == "fix" and fix_live < fix_quota and not share_held()


def startable_fills(fill, times_papers, times_due, live, cap):
    """How many of the `fill` units the non-Times cap lets start: all of the Times papers' (and the
    Listener's, Trove's), and while Times work is due only `cap` - `live` of the rest. 11-06: the slot reserve
    counted every fill, but the Telegraph never-read fills sat behind the non-Times cap (2 running), so
    8 of 24 slots stayed empty for reads that could not start while 4,000 Times rereads waited."""
    room = max(0, cap - live)
    n = 0
    for u in fill:
        if non_times_held(u, times_papers, times_due, live, cap):
            continue
        if times_due and non_times_unit(u, times_papers):
            if room <= 0:
                continue
            room -= 1
        n += 1
    return n


def other_reason_waits(reason, queued, tried, free, held):
    """Whether a unit of another reason than `reason` could start in its place: one of `queued`
    ((unit, key, slot) triples) that is no fetch, untried, has room in its slot's pool (`free`) and is
    not `held` by its own cap. 11-03: FT reads waiting behind the non-Times cap and Listener reads
    behind their full pool counted as "other work", so the reason cap held the 788 1930-33 Times
    rereads (the only Times work due) at 8 and 12 of 24 slots sat idle."""
    return any(v["kind"] != "fetch" and v.get("reason") != reason and k not in tried
               and free.get(slot, 0) > 0 and not held(v)
               for v, k, slot in queued)


def scan_wide_max(pool):
    """Most scans at once while every due read waits on one: CT_SCAN_WIDE (default twice the pool)."""
    try:
        return max(pool, int(os.environ.get("CT_SCAN_WIDE", "")))
    except ValueError:
        return pool * 2


def scan_widen_room(live, pool, ceiling_left):
    """Scan starts allowed beyond a full pool: up to scan_wide_max(pool) scans in all, and a third of the
    ceiling slots left stay for the reads these scans will free (never more than ceiling_left)."""
    if ceiling_left <= 0:
        return 0
    keep = ceiling_left // 3
    return max(0, min(scan_wide_max(pool) - live, ceiling_left - keep))


def listener_free(free_listener, other_due, ceiling_left):
    """The Listener pool's free slots this pass: its fixed pool's (LISTENER_WORKERS, `free_listener`)
    while other read or scan work is due or running (`other_due`), else every unit-ceiling slot left
    (`ceiling_left`): its units ask no VLM, so nothing else wants them. The ceiling still bounds it."""
    if other_due or ceiling_left <= 0:
        return free_listener
    return max(free_listener, ceiling_left)


def times_scan_room(pending, ready_reads, free_scan, free_read, ceiling_left):
    """How many scans may start now while the CT_NEWEST_FIRST papers' scans are `pending` (a count):
    every unit-ceiling slot but those their `ready_reads` will take (at most `free_read`), so the
    reads waiting on those scans are not left idle behind the scan share while FT reads fill the
    slots. Never fewer than `free_scan` (the pool's own room)."""
    if not pending:
        return free_scan
    return max(free_scan, min(pending, ceiling_left - min(ready_reads, free_read)))


def slot_of(unit):
    """The pool a unit runs in: "scan", "read", "trove" (its article reads)
    or its fetch source ("fetch archive.org", "fetch trove")."""
    if unit["kind"] == "fetch":
        return f"fetch {unit['paper']}"
    return unit["paper"] if unit["paper"] in ("trove", "listener") else unit["kind"]


def mem_kind(unit):
    """The memory kind a unit's peak resident size is recorded and expected under (mem_gate): its pool,
    paper and reader (the rel's prefix before its last ":", e.g. jumbo, tls:solution) or series (the
    rel's first path part, e.g. GaleTimes1935UKEnglish), as units of one pool differ several-fold
    (Listener pages ~0.3 GB, Jumbo/TLS solution reads over 1 GB; 1930s Times reads ~1.1 GB)."""
    rel = str(unit.get("rel") or "")
    reader = rel.rpartition(":")[0] if ":" in rel else (rel.split("/", 1)[0] if "/" in rel else "")
    return " ".join(x for x in (slot_of(unit), unit["paper"], reader) if x)


def rels_by_paper(pairs):
    """{paper: {rel}} of (paper, rel) pairs: what read_waits tests needs against."""
    out = {}
    for p, r in pairs:
        out.setdefault(p, set()).add(r)
    return out


_NONE = frozenset()


def unchanged(old, new):
    """`old` when `new` holds the very same units in the same order, else
    `new`: dispatch keys its queue memo on the lists' ids, so a list rebuilt
    each pass to the same units (the stopped sources' fetches left out) must
    keep its id or the memo misses every pass (~25k units re-keyed)."""
    if len(old) == len(new) and all(a is b for a, b in zip(old, new)):
        return old
    return new


def unchanged_eq(old, new):
    """`old` when `new` equals it (fresh() builds new unit dicts each tick),
    else `new`: the same id-keeping as unchanged() for lists whose units are
    rebuilt equal, so queue_memo does not miss on every FRESH_POLL."""
    return old if old == new else new


def read_waits(u, scanning, unscanned, rescanned):
    """Whether read `u` waits on a scan: one it needs running, its own
    planned and not yet done, or one of a stale-scan re-read's ended since
    the plan. `scanning` and `rescanned` are rels_by_paper maps: each read's
    needs are tested in one isdisjoint, not a pair built per need (a pass
    asks it of every queued read, ~43k)."""
    p = u["paper"]
    return (not scanning.get(p, _NONE).isdisjoint(u["needs"]) or (p, u["rel"]) in unscanned
            or (u["reason"] in fa.STALE_SCAN and not rescanned.get(p, _NONE).isdisjoint(u["needs"])))


def plan_fetches(sources):
    """Every fetch source's units, each source's in its plan's order."""
    out = []
    for src in sources:
        out += [{**u, "kind": "fetch", "paper": src, "rank": 1} for u in FETCHERS[src]["plan"]()]
    return out


#: The script a unit is started as (tests swap it).
UNIT_SCRIPT = Path(__file__).resolve()


def unit_argv(unit):
    """A unit's command line: its kind, paper (or fetch source) and edition,
    article or file, also its name in ps."""
    return [sys.executable, str(UNIT_SCRIPT), "unit", unit["kind"], unit["paper"], unit["rel"]]


_ZYGOTE = []


def spawn_unit(unit, argv, env):
    """The pid of the new unit process: forked from the unit zygote (tools/unit_zygote.py: the imports a
    unit loads made once, their pages shared copy-on-write; CT_UNIT_ZYGOTE=0 turns it off), else, when
    that is off, not ready or not for this unit, posix_spawned afresh. Either way it is this process's
    child in its own process group."""
    if unit["kind"] in ("scan", "read") and Path(UNIT_SCRIPT) == Path(__file__).resolve():
        import unit_zygote
        if not _ZYGOTE:
            _ZYGOTE.append(unit_zygote.Client(UNIT_MODULES.values()))
        pid = _ZYGOTE[0].spawn(argv, env)
        if pid:
            return pid
    return os.posix_spawn(argv[0], argv, env, setpgroup=0, setsigmask=())


#: Set in the environment of an image a re-exec started (may_reexec).
REEXEC_ENV = "EDITION_QUEUE_REEXECED"


def code_files():
    """{path: sha1} of this run's own code: every loaded module under tools/
    and the script it was started as."""
    paths = {Path(m.__file__).resolve() for m in list(sys.modules.values()) if getattr(m, "__file__", None)}
    paths = {f for f in paths if f.parent == TOOLS}
    main_file = getattr(sys.modules.get("__main__"), "__file__", None)
    if main_file:
        paths.add(Path(main_file).resolve())
    return {f: digest(f) for f in paths}


#: Modules only the named paper's plan and units use: a run of other papers never executes them, so
#: a push to one (gale_mephisto_read changed six times in a 5 h Guardian run) is no reload for it.
PAPER_ONLY = {"listener": ("gale_mephisto_read", "gale_jumbo_read", "gale_tls_read", "gale_listener", "file_gale_listener"),
              "trove": ("file_trove_puzzles",)}
#: Modules the queue reaches only through a lazy import and no read runs: the Globe and Mail fetcher
#: (cross_validate's lazy import) and the shape-repair tools (wordplay's lazy import of fix_shape_suspects).
NEVER_RUN = ("fetch_globeandmail", "fix_shape_suspects", "fix_shape_notes")
#: Modules the queue and its units may load that decide no page's reading and nothing of what is planned: the enjoyment
#: ratings, the provenance stamps a filed puzzle carries, the annotation checks and the one that finds re-narrations, the
#: progress page's counts, the filing gate's reprint index. 12-10: each push to one of them reloaded the queue and made the
#: whole plan again (53 min). Their change takes effect at the next reload, which any push to the read path or the planner
#: brings, or a restart. Taken out of the closure once it is built, so what only they reach (the annotation helpers) still
#: counts.
NO_RELOAD = ("enjoyment", "provenance", "annotate_check", "find_renarration", "progress", "clue_index")


def reload_skip(papers=None):
    """The module stems whose change reloads nothing for a run of `papers` (None: every paper)."""
    papers = PAPERS if papers is None else papers
    return set(NEVER_RUN) | {m for k, ms in PAPER_ONLY.items() if k not in papers for m in ms}


def queue_closure(papers=None):
    """The tools/ files (repo-relative) whose change reloads a queue of `papers`:
    hot_reload.queue_code's, and every module this process has loaded that the
    run can reach (reload_skip's, and what only they reach, are left out)."""
    skip = reload_skip(papers)
    reach = hot_reload.import_reach(TOOLS, "edition_queue", skip)
    mine = {f"tools/{f.name}" for f in code_files() if f.stem in reach or f.stem == "edition_queue"}
    return {p for p in hot_reload.queue_code(TOOLS, exclude=skip) | mine if Path(p).stem not in NO_RELOAD}


def watched_code(code, papers=None):
    """`code` ({path: sha1}, code_files()) narrowed to the files whose change makes this image re-exec (reexec): queue_closure's
    (the same set the origin watcher reloads for) and the planner's own files (plan_saved.code_files), plus the script and
    anything outside tools/. Every module the process happened to load used to count: a push to progress.py, an
    annotation check or a fetcher the run never starts re-exec'd it, and the plan that follows a re-exec is whole when the
    tree also moved the planner's identity (12-15: 7 of 13 re-execs in 22 h). A unit forks from the unit_zygote, which
    restarts itself when the tools/ tree moved since its imports (unit_zygote: "stale") and starts the unit afresh, so
    code only a unit runs reaches the next unit without an image of its own. Any doubt keeps `code` whole."""
    try:
        names = {Path(p).name for p in queue_closure(papers)} | {f.name for f in plan_saved.code_files(TOOLS)}
    except Exception:
        return code
    return {f: h for f, h in code.items() if f.parent != TOOLS or f.name in names}


def digest(path):
    try:
        return hashlib.sha1(path.read_bytes()).hexdigest()
    except OSError:
        return None


#: Times a unit ends lost (the desktop stopped answering its reads, though it
#: answers others) before it is started with no desktop: an edition whose read
#: ends the desktop's server each time is read here, not deferred forever.
LOST_TRIES = 3

#: Where prepare() leaves each read it made for its unit (edition_commit.load_brief removes it).
BRIEFS = Path(os.environ.get("TMPDIR") or "/tmp") / "edition-briefs"


#: What prepare() returns for a read whose own scan is stale or missing: a
#: scan unit runs first, then the read is prepared for the desktop.
SCAN_FIRST = "scan first"

#: What a read's brief is while a pool thread makes it (brief_of).
PENDING = object()
#: Threads making briefs (prepare: held_files, the desktop request) beside the dispatch loop.
PREPARERS = 3
#: Seconds the loop waits for a brief it has just asked a pool thread for.
BRIEF_WAIT = 0.2
#: Seconds a made brief waits for its unit to be asked again before it is dropped.
BRIEF_KEEP = 600


def prepare(unit, cache, puzzles, reread):
    """The file of an archive.org or Gale read unit's read made here
    (file_archive_org_puzzles.brief), for its unit to send to the desktop
    and commit (tools/edition_commit.py); SCAN_FIRST when its own scan is
    stale or missing; or None: the unit runs whole, each cause logged as a
    "whole read <rel>: <why>" line (no desktop set, it is busy, not due,
    or making it failed)."""
    import desktop_busy
    import ocr_remote
    if unit["kind"] != "read" or unit["paper"] not in fa.FILERS:
        return None
    if not ocr_remote.hosts():
        return whole(unit, "no desktop (OCR_REMOTE unset)")
    why = desktop_busy.busy(ocr_remote.hosts())
    if why:
        return whole(unit, f"desktop busy ({why})")
    try:
        paper = fa.FILERS[unit["paper"]]
        load_caches()  # a re-exec's briefs start before its first plan loads them
        made = fa.brief(paper, unit["rel"], cache, puzzles=puzzles, reread=reread, force=unit.get("force"))
        if made is None:
            return whole(unit, "not due") if fa.scan_stands(paper, unit["rel"], cache) else SCAN_FIRST
        import tempfile
        BRIEFS.mkdir(parents=True, exist_ok=True)
        fd, path = tempfile.mkstemp(dir=BRIEFS, suffix=".brief")
        os.close(fd)
        edition_commit.save_brief(path, *made)
        return path
    except Exception as e:  # any raise: the unit runs whole and says nothing of it; the cause is logged here
        return whole(unit, f"brief failed: {scan_queue.failure((unit['rel'],), e)}")


def whole(unit, why):
    """Log why the read unit runs whole here, not prepared for the desktop (prepare returns this None)."""
    log(f"whole {unit['kind']} {unit['rel']}: {why}")


#: Each --beside run's --seconds when the queue has no --seconds of its own,
#: and how long past its --seconds it is let run before it is killed.
BESIDE_SECONDS = 3600
BESIDE_GRACE = 1200


class Beside:
    """A batch filer (one taking --seconds) run beside the units, again
    while its output says "left for the next run" and starting is allowed,
    each run given the queue's time left (or BESIDE_SECONDS) as its
    --seconds and killed BESIDE_GRACE after it. Its output goes to a file
    this loop copies to the log as it grows: no thread, so the queue's
    re-exec (code_files) leaves nothing half done."""

    def __init__(self, argv):
        self.argv, self.seconds = argv, 0
        self.proc, self.started, self.again, self.done = None, 0.0, True, False
        self.out, self.pos, self.text = None, 0, ""
        self.paused_at = None  # when a game stopped it, or None

    def copy(self):
        self.out.seek(self.pos)
        new = self.out.read()
        self.pos += len(new)
        if new:
            sys.stderr.write(new.decode(errors="replace"))
            sys.stderr.flush()
            self.text = (self.text + new.decode(errors="replace"))[-4096:]

    def poll(self, may_start, remaining=None):
        if self.proc is not None:
            self.copy()
            rc = self.proc.poll()
            if rc is None:
                if self.paused_at is None and time.monotonic() - self.started > self.seconds + BESIDE_GRACE:
                    log(f"beside: {shlex.join(self.argv)} ran {BESIDE_GRACE}s past its --seconds; killed")
                    os.killpg(self.proc.pid, signal.SIGKILL)
                return
            self.copy()
            self.out.close()
            self.again = "left for the next run" in self.text
            log(f"beside: {shlex.join(self.argv)[:120]} ended (rc={rc})"
                + ("; it left work, so it runs again" if self.again and rc == 0 else ""))
            self.proc, self.paused_at = None, None
            if rc != 0:
                self.done = True
        if self.done or not self.again or not may_start:
            return
        self.again, self.text, self.pos = False, "", 0
        import tempfile
        self.out = tempfile.TemporaryFile()
        self.seconds = max(60, int(BESIDE_SECONDS if remaining is None else remaining))
        self.proc = subprocess.Popen([*self.argv, "--seconds", str(self.seconds)], stdout=self.out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                     start_new_session=True)
        self.started = time.monotonic()

    def busy(self):
        return self.proc is not None

    def stop(self, sig):
        if self.proc is not None and self.proc.poll() is None:
            if sig in (signal.SIGTERM, signal.SIGKILL):
                self.resume()  # a stopped group does not act on a TERM until continued
            os.killpg(self.proc.pid, sig)

    def pause(self):
        """SIGSTOP its group for a game; its --seconds clock stops with it (resume credits the time)."""
        if self.proc is not None and self.paused_at is None and self.proc.poll() is None:
            self.paused_at = time.monotonic()
            os.killpg(self.proc.pid, signal.SIGSTOP)

    def resume(self):
        if self.paused_at is not None:
            self.started += time.monotonic() - self.paused_at
            self.paused_at = None
            if self.proc is not None and self.proc.poll() is None:
                try:
                    os.killpg(self.proc.pid, signal.SIGCONT)
                except ProcessLookupError:
                    pass


#: What the memory gate reads (tests swap it); None is mem_gate.available.
mem_gate_reader = None
#: What the CPU gate reads (tests swap it); None is mem_gate.load.
cpu_gate_reader = None
#: What the idle-core gate reads (tests swap it); None is mem_gate.idle_cores.
idle_gate_reader = None
#: What the burn-first gate reads (tests swap it); None is mem_gate.burn_state.
burn_gate_reader = None
#: Why the desktop is busy, or None (tests swap it); None is desktop_busy.busy over ocr_remote.hosts().
desktop_gate_reader = None
#: (when read, the desktop's free memory in MB), or None (tests swap it);
#: None is desktop_busy.free_mb over ocr_remote.hosts().
desktop_mem_reader = None
#: Whether the desktop's VLM answers (tests swap it); None is vlm_reader.up(),
#: asked at most every vlm_reader.UP_EVERY seconds, never once a unit.
vlm_gate_reader = None
#: Seconds a read ending deferred for the VLM (EXITS["vlm"]) holds the reads
#: that need it, whatever the last answer: the queue does not restart them on
#: an answer from before it went down. 11-06: one read's failed ask (58 s, "the VLM is down") froze every
#: VLM-asking start for 60 s while asks kept completing (units fell 22 -> 2, GPU ~1%); 15 s still outlives
#: the stale answer (vlm_reader.up() is rate-limited by UP_EVERY).
VLM_RECHECK = 15
#: A read that has ended deferred for the VLM's asks (spooled, or the spool full) twice running
#: in a row waits DEFER_BACKOFF * 2 ** (n - 2) seconds (at most DEFER_BACKOFF_MAX) before it
#: starts again: each start redoes its OCR, and one that finds a few new asks per pass (the
#: next stage's asks need the last's answers; a spool just below its cap) burned ~4 page
#: OCR passes a restart, 20+ restarts a read (the 10-21 log).
DEFER_BACKOFF = 120
DEFER_BACKOFF_MAX = 1800
#: A read whose asks were answered before it exited starts again at once; after this many such ends in a row
#: without finishing it waits out DEFER_BACKOFF like any read deferred again and again.
ANSWERED_RESTARTS = 3
#: At most this many seconds a pass that would walk the queue as the last
#: idle one did skips it (dispatch's idle_key): the walk is the loop's CPU.
IDLE_WALK = 5
#: The dispatch loop's tick while the reads left wait for the VLM and nothing
#: runs: it checks again, but does not walk the queue every second for nothing.
VLM_IDLE = 10
#: A pass that started nothing with every slot full waits this long (cut short by a child's exit or a TERM/INT) before the
#: next: the queue walk each pass costs ~20% of a core, and nothing it reads moves faster than this
#: except a unit ending, which wakes it (adopted units, a plan's end, a gate easing: a few seconds late).
QUIET_NAP = 5
#: The dispatch loop's tick: a pass that has free slots (or just started something) looks again after
#: this long. A module value so a test sets it short; the queue keeps 1 s.
TICK = 1
_wake = []  # [read end] of the self-pipe SIGCHLD/TERM/INT write to, made once


def nap(seconds):
    """Sleep up to `seconds`, waking at once on SIGCHLD, TERM or INT (self-pipe)."""
    import select
    if not _wake:
        r, w = os.pipe()
        os.set_blocking(r, False)
        os.set_blocking(w, False)
        signal.signal(signal.SIGCHLD, lambda *_: None)  # a handler, so the signal is delivered to the wakeup fd
        signal.set_wakeup_fd(w, warn_on_full_buffer=False)
        _wake.append(r)
    if select.select([_wake[0]], [], [], seconds)[0]:
        try:
            while os.read(_wake[0], 4096):
                pass
        except BlockingIOError:
            pass


#: While the media share is down (downloads.media_down: the Mac's SMB server refused the session
#: for a minute, 10-20 08:03 and 10-23 12:44, and the pass died), it is probed this often.
MEDIA_PROBE_EVERY = 20
#: A probe that has not answered in this many seconds found the share down (a hung SMB stat).
MEDIA_PROBE_TIMEOUT = 10
#: A unit ending deferred for the share this many times in a run while each probe found it up
#: fails instead: an errno on one path of a share that answers is that path's, not an outage.
MEDIA_TRIES = 3
#: The dispatch loop's own media error noted this many times in MEDIA_BLIP_WINDOW seconds, each
#: found answering at the first probe, is raised: a path the share refuses while it answers.
MEDIA_BLIPS = 5
MEDIA_BLIP_WINDOW = 600
#: The dispatch loop's nap between passes while the share is down (cut short by a unit's exit or a TERM).
MEDIA_NAP = 5
_media_reexec = [None, None]  # dispatch's reexec and the pids of its running units, for media_restart


def media_wait_limit():
    """Seconds the queue waits for the media share before it gives up (env CT_MEDIA_WAIT, 1800)."""
    return seconds_from_env("CT_MEDIA_WAIT", 1800)


_media_probe = [None]  # the probe thread last started (one at a time: a hung stat is not stacked)


def media_reachable(root=None, timeout=MEDIA_PROBE_TIMEOUT):
    """Whether the media share answers: a stat and a listing of `root` (downloads.ROOT) within
    `timeout` seconds, on a thread, so a hung SMB call never holds the dispatch loop."""
    import downloads
    root = root or downloads.ROOT
    if _media_probe[0] is not None and _media_probe[0].is_alive():
        return False  # the last one still hangs
    box = []

    def probe():
        try:
            os.stat(root)
            os.listdir(root)
            # A share whose disk dropped off still answers and lists (12-14): that is no share to start units on.
            box.append(root != downloads.ROOT or not downloads.disk_missing())
        except OSError:
            box.append(False)
    _media_probe[0] = threading.Thread(target=probe, daemon=True, name="media probe")
    _media_probe[0].start()
    _media_probe[0].join(timeout)
    return bool(box and box[0])


class MediaGone(Exception):
    """The media share stayed down past media_wait_limit(): the queue ends nonzero."""


class MediaGate:
    """The dispatch loop's hold while the media share is down. down(e) notes an outage (a
    unit that ended deferred for it, EXITS["media"], or the loop's own error on a media
    path); hold() then probes (`probe`, media_reachable) at once and every `every` seconds,
    and while the share does not answer no unit starts: "media down: waiting" is logged
    once, "media back" when it answers again. Past `limit` seconds down, hold() raises
    MediaGone. A note the first probe finds answered is let go without a line."""

    def __init__(self, probe=None, every=None, limit=None, clock=None, say=None):
        self.probe, self.clock = probe or media_reachable, clock or time.monotonic
        self.every = MEDIA_PROBE_EVERY if every is None else every
        self.limit = media_wait_limit() if limit is None else limit
        self.say = say or log
        self.since = None  # when the outage was first noted
        self.next_probe = None
        self.waiting = False  # "media down: waiting" logged, "media back" owed
        self.why = None
        self.error = None  # the loop's own error behind the note, if any
        self.blips = []  # when a note of the loop's own error met a share that answered
        self.seen_down = False  # a probe has found the share down

    def down(self, e=None):
        """Note an outage when `e` is None (a unit's EXITS["media"]) or downloads.media_down(e);
        whether it was noted (False: `e` is no outage, raise it)."""
        import downloads
        if e is not None and not downloads.media_down(e):
            return False
        if self.since is None:
            self.since = self.clock()
            self.next_probe = self.since
        if e is not None:
            self.why = f"{type(e).__name__}: {e}"
            self.error = e
        return True

    def held(self):
        """Whether an outage is noted and not yet seen over (no probe run)."""
        return self.since is not None

    def hold(self):
        """Whether no unit may start now: probes when one is due."""
        if self.since is None:
            return False
        now = self.clock()
        if now >= self.next_probe:
            self.next_probe = now + self.every
            if self.probe():
                if self.waiting:
                    self.say(f"media back after {now - self.since:.0f}s down; units start again")
                    self.blips.clear()
                elif self.error is not None:
                    self.blips = [t for t in self.blips if now - t < MEDIA_BLIP_WINDOW] + [now]
                    if len(self.blips) >= MEDIA_BLIPS:
                        raise self.error  # the share answers, this path does not: a bug, not an outage
                self.since, self.waiting, self.why, self.error = None, False, None, None
                return False
            self.seen_down = True
            if not self.waiting:
                self.waiting = True
                self.say(f"media down: waiting ({self.why or 'a unit ended deferred for it'}); no unit starts, "
                         f"probed every {self.every:.0f}s, given up after {self.limit:.0f}s")
        if now - self.since > self.limit:
            raise MediaGone(f"the media share has been down {now - self.since:.0f}s (CT_MEDIA_WAIT {self.limit:.0f}s)")
        return True

    def wait(self, sleep=None):
        """Block until the share answers (hold() false); MediaGone past the limit."""
        sleep = sleep or (lambda s: time.sleep(s))
        while self.hold():
            sleep(max(0.0, min(self.every, self.next_probe - self.clock())))


def vlm_up():
    """Whether the VLM answers: vlm_gate_reader(), else vlm_reader.up(). False
    when no VLM address was ever configured (vlm_reader.unconfigured: it is
    down, never OCR-only by accident); True under an explicitly empty
    VLM_READER_URL (the opt-out: then the reads are made without it)."""
    if vlm_gate_reader is not None:
        return vlm_gate_reader()
    import vlm_reader
    if vlm_reader.unconfigured():
        return False
    return not vlm_reader.URL or vlm_reader.up()


def needs_vlm(unit):
    """Whether `unit` is not started while the VLM is down: an archive.org
    or Gale edition's read (its clue columns are read with the VLM). Any
    other read starts and, asking for the VLM (vlm_reader.wanted), ends
    deferred, so a Trove article that is no crossword still files; one that
    has ended deferred so waits too (dispatch's vlm_held)."""
    return unit["kind"] == "read" and unit["paper"] in fa.FILERS


def asks_nothing(unit):
    """Whether read `unit` starts though the VLM is down: its reread only links answers (answers_linked), or
    the last reads of its paper and reason asked it nothing new (ask_dry). One that does ask ends deferred
    and waits (vlm_held). 12-07: a chat held the GPU 25 min and no edition read started, though of 820 reads
    that morning none needed a fresh ask."""
    return answers_linked(unit) or ask_dry(ask_yield_key(unit))


#: The desktop's free memory, in MB, it keeps: its VLM (~22 GB) and OCR
#: sessions page below it, so no unit that opens a session there starts.
DESKTOP_FLOOR_MB = 4096
#: What one OCR session takes on the desktop (private MB, 0.85-1.3 GB seen).
DESKTOP_SESSION_MB = 1024
#: Seconds a free-memory reading gates starts. desktop_busy keeps the last
#: one through every probe that fails (a saturated desktop, a LAN address
#: gone), so an old low reading would hold each desktop unit back until the
#: probe answered again; past this it is no reading, and the unit tries the
#: connection (ocr_remote alerts and reads here when none works).
DESKTOP_STALE_S = 600


def load_gated(unit):
    """Whether this host's load average holds `unit` back: a fetch always; a
    scan or read only with no desktop set. With one, its OCR and searches run
    there, and whatever it would read here waits for one of ocr_remote's
    LOCAL_SLOTS, so the burn's load on this host does not idle the desktop."""
    return unit["kind"] == "fetch" or not ocr_remote.hosts()


#: The pools whose units work on this host's CPU with a desktop set: a Trove
#: article's OCR and grid search (file_trove_puzzles), the Listener's
#: Tesseract. Scans and edition reads wait on the desktop, fetches on the
#: network: those pools stay their full width.
LOCAL_POOLS = ("trove", "listener")


def local_cpu(unit):
    """Whether `unit` works on this host's CPU, so starts only while the
    cores everything else leaves idle hold one more (mem_gate.idle_room): a
    LOCAL_POOLS unit, or any scan or read with no desktop set. Its pool is
    then as wide as the idle cores, at most its fixed count; units running
    are never touched."""
    return slot_of(unit) in LOCAL_POOLS or (unit["kind"] != "fetch" and not ocr_remote.hosts())


def share_local(entries, running, tried=()):
    """`entries` ((unit, key, slot) in plan order) with the LOCAL_POOLS units
    re-dealt over the positions local units hold: round-robin by pool, the pool
    with fewest running (plus dealt) first, ties to the earlier plan position. The
    idle-core room is shared by those pools, so a pool whose units sit late in
    the plan is not starved by one whose units come first. Other units keep
    their places; each pool's own order is kept."""
    spots = [i for i, e in enumerate(entries) if e[2] in LOCAL_POOLS]
    lanes = {sl: [e for e in entries if e[2] == sl and e[1] not in tried] for sl in LOCAL_POOLS}
    lanes = {sl: v for sl, v in lanes.items() if v}
    if len(lanes) < 2:
        return entries
    out, at, dealt = list(entries), {sl: 0 for sl in lanes}, dict(running)
    first = {sl: i for i, sl in enumerate(sorted(lanes, key=lambda sl: next(i for i, e in enumerate(entries) if e[2] == sl)))}
    for pos in spots:
        live = [sl for sl in lanes if at[sl] < len(lanes[sl])]
        if not live:
            out[pos] = (None, None, None)  # tried: the walk skips it
            continue
        sl = min(live, key=lambda x: (dealt.get(x, 0), first[x]))
        out[pos] = lanes[sl][at[sl]]
        at[sl] += 1
        dealt[sl] = dealt.get(sl, 0) + 1
    return out


#: The desktop address the yield probe last put first, to log a switch once.
_YIELD_VIA = [None]


def yield_hosts():
    """The ssh hosts whose busyness the queue yields to: OCR_REMOTE's, then
    any more in CT_YIELD_HOSTS (space-separated; unset or empty adds none).
    A host at one of the desktop's addresses (desktop_hosts) stands for the
    desktop: it is replaced by the desktop's every address, ranked (the ones
    answering now first, the tailnet one before the LAN ones), so a LAN
    lease that moved under CT_YIELD_HOSTS does not blind the probe. One line
    is logged when the address put first changes."""
    import desktop_hosts
    import ocr_remote
    hosts = ocr_remote.hosts()
    hosts = hosts + [h for h in os.environ.get("CT_YIELD_HOSTS", "").split() if h not in hosts]
    out = []
    for h in hosts:
        user, _, address = h.rpartition("@")
        if desktop_hosts.is_desktop(address):
            for a in desktop_hosts.ranked(22, tailnet_first=True):
                r = f"{user}@{a}" if user else a
                if r not in out:
                    out.append(r)
        elif h not in out:
            out.append(h)
    first = next((h.rpartition("@")[2] for h in out if desktop_hosts.is_desktop(h.rpartition("@")[2])), None)
    if first and first != _YIELD_VIA[0]:
        if _YIELD_VIA[0]:
            log(f"game-yield probe: desktop now at {first} (was {_YIELD_VIA[0]})")
        _YIELD_VIA[0] = first
    return out


def desktop_yielding():
    """Why the desktop OCR hosts are yielding to Paul, or None (also None
    when no desktop is set: then every read is made here anyway)."""
    if desktop_gate_reader is not None:
        return desktop_gate_reader()
    import desktop_busy
    hosts = yield_hosts()
    return desktop_busy.busy(hosts) if hosts else None


def desktop_free():
    """desktop_mem_reader(): (when read, free MB) of the desktop, or None."""
    if desktop_mem_reader is not None:
        return desktop_mem_reader()
    import desktop_busy
    import ocr_remote
    hosts = ocr_remote.hosts()
    return desktop_busy.free_mb(hosts) if hosts else None


#: Seconds a session runs before its memory surely shows in a reading: an
#: end is credited back only for a unit started this long before the
#: reading (or since it), not one whose session was still loading then.
DESKTOP_SETTLE_S = 30


def desktop_sessions(t, opened, closed=()):
    """The OCR sessions opened on the desktop since a reading at `t` and not
    closed again: each start in `opened` (start times) since it, less each
    unit in `closed` ((start, end) times) that ended since it, having
    started since it or DESKTOP_SETTLE_S before it (its memory was in the
    reading). Never below none."""
    ended = sum(e >= t and (s >= t or s <= t - DESKTOP_SETTLE_S) for s, e in closed)
    return max(0, sum(s >= t for s in opened) - ended)


def desktop_room(reading, opened, closed=()):
    """Whether the desktop has room for one more OCR session: its free
    memory at `reading` (desktop_free; None, or one over DESKTOP_STALE_S
    old: room), less a session for each still open of those started since
    that reading (desktop_sessions: starts less ends since it), stays above
    DESKTOP_FLOOR_MB after it.
    Counting only starts held the queue to (free - floor) / session starts
    per reading (~one a minute) however many units had ended: ~4 a minute
    at 9 GB free, so 6-12 units ran on a desktop with room for more."""
    if reading is None or time.time() - reading[0] > DESKTOP_STALE_S:
        return True
    t, free = reading
    return free - DESKTOP_SESSION_MB * (desktop_sessions(t, opened, closed) + 1) >= DESKTOP_FLOOR_MB


# dispatch() is split by what each part of a pass does, over one state (_Dispatch): _Poller (the units that
# ended, origin/master, the code on disk, the plan), _FetchPool, _Children (starting and reaping units),
# _SlotBalancer (the unit ceiling, the caps and the CPU / RAM / VLM gates) and _RankPicker (the walk of the
# queue by rank). What a pass's `settle` tells the loop:
END = "end"  # the run is over
AGAIN = "again"  # the next pass starts at once


class _Poller:
    """What a pass looks at before it starts anything: the units that ended, origin/master (hot reload),
    the code on disk (re-exec), the editions just laid out and the plan being made."""

    def replan_after(self):
        """Seconds after the last plan the next is made: `replan`, or
        IDLE_BACKOFF times it while no core is idle and the last plan still
        holds more untried units than the pools are wide (read at most every
        FRESH_POLL seconds)."""
        if self.planned_took[0] * PLAN_DUTY > self.replan and self.planned_took[0]:
            wait = min(self.planned_took[0] * PLAN_DUTY, PLAN_WAIT_MAX)
        else:
            wait = 0
        # Counting stops past pool_width: the queue is ~25k units and the untried come early.
        if sum(1 for _ in itertools.islice((u for u in self.queue if key_of(u) not in self.tried), self.pool_width + 1)) <= self.pool_width:
            return self.replan
        if self.idle_seen[0] is None or time.monotonic() - self.idle_seen[0] >= FRESH_POLL:
            self.idle_seen[:] = [time.monotonic(), mem_gate.idle_room(0, idle_gate_reader)]
        return max(wait, self.replan if self.idle_seen[1] else self.replan * IDLE_BACKOFF)

    def notice_refetches(self, notes=None):
        """Record the edition dirs another host laid out again since the
        manifests last said (media_manifest.notice_refetched), so the plan
        that follows finds their files hash moved and rescans them. Never
        fails a plan: the share down is media.hold's, anything else is noted."""
        if not media_manifest.on_media(self.cache):
            return
        began = time.monotonic()
        try:
            found = media_manifest.notice_refetched(self.cache)
        except (OSError, SystemExit, ValueError) as e:
            if notes is not None:
                notes.append(f"refetch check failed: {e!r}")
            return
        if found:
            # Their derived OCR reads are of the old pages: move them aside so the rescan redoes them.
            try:
                moved = refetch_purge.purge(found, root=self.cache)
            except (OSError, ValueError) as e:
                moved = None
                if notes is not None:
                    notes.append(f"refetch cache purge failed: {e!r}")
            if moved and notes is not None:
                notes.append(f"refetched editions' stale OCR cache files moved aside: {moved}")
        if found and notes is not None:
            notes.append(f"refetched editions noticed: {len(found)} ({', '.join(found[:3])}"
                         + f"{', ...' if len(found) > 3 else ''}) in {time.monotonic() - began:.1f}s")

    def replan_all(self, notes=None):
        self.notice_refetches(notes)
        sc, rd = plan_on_disk(self.papers, self.cache, self.reread, notes)
        return sc, rd, self.plan_fetch_units(notes)

    def may_start(self):
        if self.stop or self.reload or self.seconds is None:
            return not self.stop and not self.reload
        spent = time.monotonic() - self.begun
        # A slice whose plan is still being made runs on until it lands (up to
        # PLAN_FINISH_S over): a whole plan pass grew past one slice (about 62 min
        # against 60), and each new slice threw the half-made plan away and began
        # it again, so no plan ever finished and new reasons never entered it.
        return spent < self.seconds or (self.planner is not None and spent < self.seconds + PLAN_FINISH_S)

    def reload_check(self):
        """A reload asked (SIGHUP, or the watcher saw code change on origin/master):
        say so once and, at once, have what is filed committed (the wrapper's
        move to origin/master follows). With a handoff the main loop then hands
        the running units over and ends; without one they are waited for, and
        after CT_RELOAD_GRACE TERMed and left deferred, as a game does."""
        if self.watcher is not None and self.watcher.hit and not self.reload and not self.plan_owed() and not self.game_waits():
            self.reload.append(f"origin/master changed {hot_reload.summary(self.watcher.hit)}")
        if not self.reload:
            return
        now = time.monotonic()
        if self.reload_since[0] is None:
            self.reload_since[0] = now
            flag = os.environ.get("DURABLE_NOW")
            if flag:
                try:
                    Path(flag).touch()
                except OSError:
                    pass
            log(f"reload: {self.reload[0]}; no unit starts, {len(self.running) + len(self.adopted)} running "
                + ("are handed to the next run" if self.handoff else f"get {hot_reload.grace_seconds():.0f}s to finish, then are stopped and left deferred"))
        if self.handoff or now - self.reload_since[0] < hot_reload.grace_seconds():
            return
        for pid, (unit, _) in self.units_running():
            if pid not in self.yield_termed:
                self.yield_termed.add(pid)
                log(f"reload: grace over, TERM to {unit['kind']} {unit['rel']}")
                try:
                    os.killpg(pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
        if self.reload_termed_at[0] is None:
            self.reload_termed_at[0] = now
        elif now - self.reload_termed_at[0] >= STOP_GRACE:
            for pid in list(self.yield_termed):
                if pid in self.running or pid in self.adopted:
                    try:
                        os.killpg(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass

    def keep_untried(self):
        # What the next run starts from: the plan in force less the units
        # this one started (done, running or failed), so its first pass
        # fills the slots with new work, not units already done.
        if self.plan_at is not None:
            keep_plan(self.plan_file, self.plan_key, [[u for u in us if key_of(u) not in self.tried]
                                            for us in (self.scans, self.reads, self.fetches)], self.plan_at, self.planned_took[0])

    def reexec(self, why=None):
        """Hand the running units to this run's new image and become it."""
        path = self.handoff or self.resume or Path(f"/tmp/edition-queue-{os.getpid()}.json")
        self.thaw()  # the next image does not know the filers are stopped
        hand_over(path, self.units_running())
        self.keep_untried()
        argv =[sys.executable, *sys.argv]
        if self.seconds is not None:
            argv += ["--seconds", str(max(0.0, self.seconds - (time.monotonic() - self.begun)))]
        if not self.handoff:
            argv += ["--resume", str(path)]
        log(f"{why or 'code changed (' + ', '.join(sorted(f.name for f, h in self.code.items() if digest(f) != h)) + ')'}; "
            f"re-exec, {len(self.running) + len(self.adopted)} running unit(s) kept")
        sys.stdout.flush()
        sys.stderr.flush()
        signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM, signal.SIGINT, signal.SIGHUP})
        os.environ[REEXEC_ENV] = "1"
        vlm_reader.release_claims()  # the exec ends the drainer's asks in flight: queued again, not left claimed
        os.execv(argv[0], argv)

    # A slice's first image (started by the shell, not by a re-exec) runs the
    # plan the last slice kept, which can be a whole plan (half an hour on a
    # loaded host) older than the code it was started on, so it re-execs on a
    # change at once, mid-plan. Every image after a re-exec makes a plan of
    # its own first: changes landing faster than a plan takes still get plans
    # made on new code, and the chain re-execs without one at most once.
    def may_reexec(self):
        return not self.plan_owed() and not self.game_waits() and (self.plan_done is not None or not os.environ.get(REEXEC_ENV))

    def game_waits(self):
        """Whether a game is on and a plan is in hand: no read may start, so new code on origin/master and the next plan
        wait for its end. 12-05: a game saw two reloads for pushes, each planning every ledger again off a page cache
        the game's drops had emptied, and the machine stalled on io (25% of a minute, twice) with no read started."""
        return self.game_now[0] and self.plan_at is not None

    def plan_owed(self):
        """Whether the plan in force is over PLAN_REUSE old and the next is being made while this run still starts
        units: new code, on origin/master or in the tree, waits for it to land. A reload throws the half-made plan
        away, and on 12-03 pushes came every few minutes against a plan of an hour: none landed for 6 h, so no new
        reason was ever read. A SIGHUP, a stop and the slice's end do not wait.
        A plan made but not yet taken (poll_plan runs after reload_check in a pass) is owed too: on 12-14 the
        reload won that race twice, throwing away finished plans of 85 min and 3 h, and no reason landed since
        09:50 was read by 16:10."""
        return (self.planner is not None and (self.planner[0].is_alive() or "plan" in self.planner[1]) and self.may_start()
                and self.plan_at is not None and time.time() - self.plan_at > PLAN_REUSE)

    def poll_units(self):
        self.reap()
        self.reap_adopted()
        self.overdue()
        self.reload_check()
        if self.ceiling_ctl:
            running = sum(1 for _, (u, _) in self.units_running() if u["kind"] != "fetch")
            for line in self.ceiling_ctl.poll(running=running, kinds={pid: mem_kind(u) for pid, (u, _) in self.units_running() if u["kind"] != "fetch"}):
                log(line)
            n, why = self.ceiling_ctl.take_ends()
            if n:
                self.end_for_owner(n, why)
        self.owner_escalate()
        for b in self.beside:
            b.poll(self.may_start() and not self.game_now[0], None if self.seconds is None else self.seconds - (time.monotonic() - self.begun))

    def media_waits(self):
        """Whether the pass is over because the media share is down (True: the loop goes on to the next)."""
        # The media share down: nothing is planned, looked for or started (each would meet it) until a
        # probe finds it answering; units running are reaped and kept to their limits meanwhile. A stop,
        # a reload or the slice's end goes on as ever (none starts a unit).
        if self.may_start():
            try:
                media_holds = self.media.hold()
            except MediaGone as e:
                log(f"media down: giving up, {e}; stopping")
                self.media_gone.append(str(e))
                self.stop.append("media")
                media_holds = False
            if media_holds:
                nap(MEDIA_NAP)
                return True
        return False

    def reexec_on_new_code(self):
        # A plan stats every edition and article (minutes on the media
        # mount), so after the first it is made on a thread while this loop
        # goes on reaping and starting from the plan before it.
        # Checked apart from planning: a plan can take minutes (a cold cache
        # on the media mount), and the code it would run is the old. An image
        # a re-exec started re-execs only once it has made a whole plan of
        # its own (kept in plan_file for the next), or changes landing faster
        # than a plan takes would leave every image running the last kept,
        # stale plan; a slice's first image need not (may_reexec).
        if self.may_start() and self.may_reexec() and time.monotonic() - self.code_checked >= self.replan:
            self.code_checked = time.monotonic()
            if not any(b.busy() for b in self.beside) and any(digest(f) != h for f, h in self.code.items()):
                self.reexec()

    def poll_fresh(self):
        if self.may_start() and (self.fresh_at is None or time.monotonic() - self.fresh_at >= min(self.replan, FRESH_POLL)):
            self.fresh_at = time.monotonic()
            try:
                self.new_scans, self.new_reads = fresh(self.papers, self.cache)
            except OSError as e:
                if not self.media.down(e):
                    raise
                self.new_scans, self.new_reads = self.fresh_scans, self.fresh_reads  # looked for again once the share answers
            self.fresh_scans, self.fresh_reads = unchanged_eq(self.fresh_scans, self.new_scans), unchanged_eq(self.fresh_reads, self.new_reads)

    def poll_plan(self):
        if self.may_start() and self.planner is None and not self.game_waits() and not self.media.held() and time.monotonic() >= getattr(self, "plan_defer_until", 0) and (
                self.plan_done is None or time.monotonic() - self.plan_done >= self.replan and time.monotonic() - self.plan_done >= self.replan_after()):
            box = {"begun": time.monotonic(), "notes": []}

            def make(box=box):
                try:
                    while self.upkept:
                        self.upkept.pop()()
                    box["plan"] = self.replan_all(box["notes"])
                except BaseException as e:  # raised again on the dispatch loop
                    box["error"] = e
            self.planner = (threading.Thread(target=make, daemon=True), box)
            if self.planned is None and self.fetch:
                # Scans and reads start first; the fetch plan (every done
                # edition's siblings, minutes off a cold cache) is made on
                # the thread at once after.
                try:
                    while self.upkept:
                        self.upkept.pop()()
                    self.notice_refetches(box["notes"])
                    box["plan"], box["partial"] = (*plan_on_disk(self.papers, self.cache, self.reread, box["notes"]), []), True
                except BaseException as e:  # raised again below, as make()'s
                    box["error"] = e
            elif self.planned is None:
                make()
            else:
                self.planner[0].start()
        if self.planner is not None and not self.planner[0].is_alive() and "error" in self.planner[1] and self.media.down(self.planner[1]["error"]):
            self.planner = None  # the plan met the media share down: made again once it answers (media.hold)
        if self.planner is not None and not self.planner[0].is_alive() and isinstance(self.planner[1].get("error"), PlanDeferred):
            self.planner = None  # the fork died with the VM short of memory: forked again after PLAN_DEFER_S
            self.plan_defer_until = time.monotonic() + PLAN_DEFER_S
        if self.planner is not None and not self.planner[0].is_alive():
            box, self.planner = self.planner[1], None
            if "error" in box:
                raise box["error"]
            self.scans, self.reads, self.fetches = box["plan"]
            self.planned, self.plan_done = box["begun"], None if box.get("partial") else time.monotonic()
            if self.plan_done is not None:
                self.planned_took[0] = self.plan_done - self.planned
                self.plan_at = time.time()
                keep_plan(self.plan_file, self.plan_key, box["plan"], self.plan_at, self.planned_took[0])
            else:
                # The scans and reads first, fetches next: a fetch queue's whole plan can outlast the next reload
                # (none was kept 14:55-16:20 on 11-13, so each reload started nothing until its first plan), so the
                # partial one is kept too, with no fetches: a run starting from it never takes it as its whole plan.
                try:
                    keep_plan(self.plan_file, self.plan_key, box["plan"], time.time(), 0.0)
                except OSError:
                    pass
            for n in box["notes"]:
                log(n)
            log(f"planned: {len(self.scans)} scans, {len(self.reads)} reads"
                + (", fetches next" if box.get("partial") else f", {len(self.fetches)} fetches" if self.fetch else "")
                + f" due in {time.monotonic() - self.planned:.0f}s; running {len(self.running) + len(self.adopted)}"
                + (f"; {_PLAN_STATS[0]}" if _PLAN_STATS[0] else ""))


class _FetchPool:
    """The fetch sources' pools: their plans, their outages, and the sources stopped for the run."""

    def plan_fetch_units(self, notes=None):
        """The units of the fetch sources not stopped, each source's plan made again `fetch_replan` seconds after the last."""
        live = [s for s in self.fetch if s not in self.stopped]
        for src in live:
            if src not in self.fetch_made or time.monotonic() - self.fetch_made[src][0] >= (
                    FETCH_REPLAN if self.fetch_replan is None else self.fetch_replan):
                t0 = time.monotonic()
                units = plan_fetches([src])
                self.fetch_made[src] = (time.monotonic(), units)
                if notes is not None and self.fetch_made[src][0] - t0 >= SLOW_PLAN:
                    notes.append(f"slow plan: {src} fetches took {self.fetch_made[src][0] - t0:.0f}s")
        return [u for src in live for u in self.fetch_made[src][1]]

    def drop_stopped_fetches(self):
        self.fetches = unchanged(self.fetches, [u for u in self.fetches if u["paper"] not in self.stopped])

    def fetch_ended(self, unit, rc):
        """A fetch unit ended with `rc`: its source's outages, its pool narrowed on a 429, the source stopped for the run."""
        src = unit["paper"]
        self.outages[src] = self.outages[src] + 1 if rc == 5 else 0
        if rc == 6 and self.pools[f"fetch {src}"] > 1:
            self.pools[f"fetch {src}"] -= 1
            log(f"{src}: answered 429; at most {self.pools[f'fetch {src}']} fetches at once from now on")
        if (rc == 7 or self.outages[src] >= FETCH_OUTAGES) and src not in self.stopped:
            self.stopped.add(src)
            log(f"{src}: no more fetches this run ({'disk full' if rc == 7 else f'{self.outages[src]} in a row found it down'})")


class _Children:
    """The units this run started (or took over): starting, reaping, limits, and the desktop yielding."""

    def units_running(self):
        return list(self.running.items()) + list(self.adopted.items())

    def yield_stop(self, yielding):
        if not yielding:
            self.yield_held.clear()
        if not (yielding and os.environ.get("CT_YIELD_HOSTS", "").split()):
            self.yield_since[0] = self.yield_termed_at[0] = None
            self.yield_killed[0] = False
            return
        if str(yielding).startswith("desktop: not answering"):  # desktop_busy.NOT_ANSWERING
            # Unreachable, not busy: no new read starts (the gate), but running units are left to
            # finish or fail on their own, and no game timer starts.
            return
        now = time.monotonic()
        if self.yield_since[0] is None:
            self.yield_since[0] = now
            flag = os.environ.get("DURABLE_NOW")  # durable.sh commits what is filed now, before units stop
            if flag:
                try:
                    Path(flag).touch()
                except OSError:
                    pass
            log(f"yield: {yielding}; no read starts, the {len([1 for _, (u, _) in self.units_running() if u['kind'] == 'read'])} "
                f"running get {yield_grace()}s to finish, then are stopped and left until the PC is idle")
        if now - self.yield_since[0] < yield_grace():
            return
        fresh_pids = [pid for pid, (u, _) in self.units_running() if u["kind"] == "read" and pid not in self.yield_termed]
        if fresh_pids:
            if self.yield_termed_at[0] is None:
                self.yield_termed_at[0] = now
                log(f"yield: grace over, TERM to {len(fresh_pids)} unit(s), up to {STOP_GRACE}s")
            for pid in fresh_pids:
                self.yield_termed.add(pid)
                try:
                    os.killpg(pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
        if self.yield_termed_at[0] is not None and not self.yield_killed[0] and now - self.yield_termed_at[0] >= STOP_GRACE:
            self.yield_killed[0] = True
            for pid in list(self.yield_termed):
                if pid in self.running or pid in self.adopted:
                    try:
                        os.killpg(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass

    def end_for_owner(self, n, why=""):
        """The owner is back at the desktop and Windows is short of RAM (mem_gate.CeilingController, away
        mode): TERM the `n` newest unit children (not fetches), KILL after STOP_GRACE. As in a game's yield,
        yield_termed makes reap count each one deferred, never a failure: it is left for the next plan and
        runs again once the ceiling has room. Returns how many were ended."""
        live = [(t0, pid, u) for pid, (u, t0) in self.units_running()
                if u["kind"] != "fetch" and pid not in self.yield_termed]
        pids = mem_gate.newest_units([(pid, t0) for t0, pid, _ in live], n)
        now = time.monotonic()
        for pid in pids:
            self.owner_shed[pid] = now
            self.yield_termed.add(pid)
            try:
                os.killpg(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        if pids:
            kinds = sorted({u["kind"] for _, pid, u in live if pid in pids})
            log(f"owner back: ended {len(pids)} {'/'.join(kinds)} unit(s) to give Windows its room ({why}); left for the next plan")
        return len(pids)

    def owner_escalate(self):
        """KILL the units end_for_owner TERMed that are still running STOP_GRACE later."""
        now = time.monotonic()
        for pid, at in list(self.owner_shed.items()):
            if pid not in self.running and pid not in self.adopted:
                del self.owner_shed[pid]
            elif now - at >= STOP_GRACE:
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    def drop_cache(self, now):
        cmd = os.environ.get("CT_GAME_DROP_CACHE", "").strip()
        if not cmd:
            return
        began, last = self.drop_at
        if last is None:
            if any(u["kind"] != "fetch" for _, (u, _) in self.units_running()) and now - began < 2 * STOP_GRACE + yield_grace():
                return
        elif now - last < GAME_DROP_EVERY:
            return
        self.drop_at[1] = now
        try:
            subprocess.Popen(["sh", "-c", cmd], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
            log("game: dropping the VM's page cache so Windows gets the RAM back")
        except OSError as e:
            log(f"game: page-cache drop failed: {e}")

    def freeze(self, game):
        self.game_now[0] = game
        if not game:
            self.thaw()
            self.shed.clear()
            self.drop_at[:] = [None, None]
            return
        now = time.monotonic()
        if self.drop_at[0] is None:
            self.drop_at[0] = now
        live = sorted((t0, pid) for pid, (u, t0) in self.units_running() if u["kind"] == "scan" and pid not in self.shed)
        new = [pid for _, pid in live[game_scans():]]  # the oldest scans keep running
        for pid in new:
            self.shed[pid] = now
            self.yield_termed.add(pid)
            try:
                os.killpg(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        for pid, at in list(self.shed.items()):
            if pid not in self.running and pid not in self.adopted:
                del self.shed[pid]
            elif now - at >= STOP_GRACE:
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
        for b in self.beside:
            b.pause()
        if new:
            log(f"game: TERM to {len(new)} scan(s) beyond the {game_scans()} that may run on; they are left for after it")
        self.drop_cache(now)

    def thaw(self):
        """SIGCONT the stopped --beside filers, crediting them the time stopped."""
        for b in self.beside:
            b.resume()

    def brief_of(self, unit):
        """The prepare() result of read `unit`, made on a pool thread so the
        loop goes on reaping and starting others meanwhile: PENDING until it
        is made (asked again every pass), then the result, once."""
        key = key_of(unit)
        if key not in self.preparing:
            self.preparing[key] = (time.monotonic(), self.briefers.submit(lambda: prepare_shed(unit, self.cache, self.puzzles, self.reread)))
            concurrent.futures.wait([self.preparing[key][1]], timeout=BRIEF_WAIT)  # a quick one starts this pass
        if not self.preparing[key][1].done():
            return PENDING
        return self.preparing.pop(key)[1].result()

    def drop_stale_briefs(self):
        """Forget the briefs no pass asked for in BRIEF_KEEP seconds (a
        unit that left the plan), removing the file each made."""
        for key, (t, fut) in list(self.preparing.items()):
            if time.monotonic() - t >= BRIEF_KEEP and fut.done():
                del self.preparing[key]
                path = fut.result()
                if path and path is not SCAN_FIRST:
                    Path(path).unlink(missing_ok=True)

    def start(self, unit, mates=()):
        """Start `unit`; False when it is not started: a read whose own scan
        is stale or missing waits on a scan unit queued for it (first).
        PENDING while its brief is being made. `mates` (batch_mates): more
        answers-linked reads of its item read in the same process, whole
        (answers_only needs no desktop), each logged and tracked as a unit."""
        sys.stdout.flush()
        sys.stderr.flush()
        alone = self.losses.get(key_of(unit), 0) >= LOST_TRIES
        if mates and not alone:
            unit = {**unit, "batch": [v["rel"] for v in mates]}
        else:
            mates = ()
        argv = unit_argv(unit)
        if alone or mates or unit["kind"] != "read" or unit["paper"] not in fa.FILERS:
            made = None
        else:
            made = self.brief_of(unit)
            if made is PENDING:
                return PENDING
        if made == SCAN_FIRST and (unit["paper"], unit["rel"]) in self.scanned:
            made = whole(unit, "own scan stale or missing, scanned this run already")
        elif made == SCAN_FIRST:
            self.first.append({"kind": "scan", "paper": unit["paper"], "rel": unit["rel"], "rank": unit["rank"],
                          "reason": "its read's own scan is stale or missing"})
            return False
        env = {**os.environ, "CT_EDITION_UNIT": json.dumps({**self.spec, "unit": unit, "limit": self.limit_of(unit), **({"brief": made} if made else {})}),
               # setproctitle then keeps /proc/<pid>/environ (the title fits
               # in its argv), so the room tag the bridge's watchdog reads stays.
               "SPT_NOENV": "1"}
        if unit["kind"] == "read":
            # A read needing the VLM while it is down ends deferred, never read without it (vlm_reader.wanted).
            env[vlm_reader.DEFER_ENV] = "1"
            # ... and its ask the VLM has not answered is spooled for the drainer, not waited for (vlm_reader.SPOOL_ENV).
            if os.environ.get(vlm_reader.SPOOL_ENV, "1") != "0":
                env[vlm_reader.SPOOL_ENV] = "1"
        if alone:
            env["OCR_REMOTE"] = ""
        elif unit["kind"] != "fetch":
            # Its OCR is not moved onto this host while the desktop yields: it ends deferred, run again once idle.
            env[ocr_remote.DEFER] = "1"
        pid = spawn_unit(unit, argv, env)
        self.running[pid] = (unit, time.monotonic())
        self.tried.add(key_of(unit))
        if unit["kind"] == "read" and key_of(unit) not in self.card_mark:
            self.card_mark[key_of(unit)] = card_seconds(unit["rel"])  # its card seconds are what its edition takes from here to its end
        log(f"start {unit['kind']} {unit['rel']} ({unit['reason']}{': ' + unit['detail'] if unit.get('detail') else ''})"
            + (f" in a batch of {len(mates) + 1} ({batch_kind(unit)}: one setup, ~18 CPU-s saved a mate)" if mates else ""))
        for v in mates:
            self.tried.add(key_of(v))
            log(f"start {v['kind']} {v['rel']} ({v['reason']}) in the batch of {unit['rel']}")
        return True

    def ended(self, unit, t0):
        # Its desktop session has closed: desktop_room credits it back.
        if not load_gated(unit):
            now = time.time()
            self.closed.append((now - (time.monotonic() - t0), now))

    def reap(self):
        # A unit this process started before a re-exec is adopted and still its child.
        while self.running or self.adopted:
            try:
                pid, status, usage = os.wait4(-1, os.WNOHANG)
            except ChildProcessError:
                return
            if pid == 0:
                return
            if pid not in self.running and pid not in self.adopted:
                continue
            kind = mem_kind((self.running.get(pid) or self.adopted[pid])[0])
            if kind.split()[0] != "fetch":  # peak resident size (KiB on Linux), for the ceiling's step-up reserve
                mem_gate.record_peak(kind, usage.ru_maxrss if sys.platform == "darwin" else usage.ru_maxrss << 10)
            unit, t0 = self.running.pop(pid) if pid in self.running else self.adopted.pop(pid)
            self.ended(unit, t0)
            rc = os.waitstatus_to_exitcode(status)
            # A read that spooled an ask leaves a mark (vlm_reader.spooled_mark); gone with its process, whatever
            # its exit, so a reused pid never finds a stale one.
            spooled_marked = vlm_reader.spooled_mark(pid).exists()
            if spooled_marked:
                vlm_reader.spooled_mark(pid).unlink(missing_ok=True)
            if rc == -signal.SIGXCPU:  # the unit's own deadline (self_deadline): an overrun kill all the same
                log(f"{unit['kind']} {unit['rel']}{batch_note(unit)} ended itself past its deadline (SIGXCPU)")
                self.note_overrun(pid, unit)
            # TERMed or KILLed for a game (yield_stop): left for the next run, never a failure.
            parked = pid in self.yield_termed and rc in (-signal.SIGTERM, -signal.SIGKILL, 128 + signal.SIGTERM)
            self.yield_termed.discard(pid)
            if parked:
                self.tried.discard(key_of(unit))
                self.tried.difference_update(batch_mate_keys(unit))
                self.outcomes["deferred"] = self.outcomes.get("deferred", 0) + 1
                log(f"end {unit['kind']} {unit['rel']}{batch_note(unit)}: deferred (stopped for a game) in {time.monotonic() - t0:.0f}s")
                continue
            if rc == EXITS["lost"]:
                self.losses[key_of(unit)] = self.losses.get(key_of(unit), 0) + 1
            # The media share did not answer: deferred, and no unit starts until it does (media.hold).
            # One deferred for it MEDIA_TRIES times this run fails: that path's error, not an outage.
            media_retry = False
            if rc == EXITS["media"]:
                self.media_tries[key_of(unit)] = self.media_tries.get(key_of(unit), 0) + 1
                media_retry = self.media_tries[key_of(unit)] <= MEDIA_TRIES
                self.media.down()
            if rc == EXITS["vlm"]:
                if unit["kind"] == "read":
                    # Its job time is the cost of the read that finishes it: the yield rows (CLASS_YIELD, AGAIN_TALLY) charged a finishing run
                    # alone (12-16, 8 h: 2.9 of one reason's 4.3 job-hours were such runs), so a reason that took 2-4 times the time a
                    # never-read page does for the same puzzles read as paying. A read still waiting for its asks is charged to no one yet.
                    self.defer_secs[key_of(unit)] = self.defer_secs.get(key_of(unit), 0.0) + (time.monotonic() - t0)
                spooled_by = vlm_reader.spooled_by(pid)
                # 12-09: asks the drainer answered before the unit exited are no longer spooled_by it; the unit's mark
                # says it did spool (it was read as "the VLM is down": vlm_held, and every VLM start held 15 s).
                answered_end = spooled_marked and not spooled_by
                spooled_end = bool(spooled_by) or spooled_marked
                if unit["kind"] == "read":  # its new asks, kept across its deferred runs until it finishes (ask_yield_note)
                    self.new_asks[key_of(unit)] = self.new_asks.get(key_of(unit), 0) + (len(spooled_by) or int(answered_end))
                full_end = vlm_reader.full_mark(pid).exists()
                if full_end:
                    vlm_reader.full_mark(pid).unlink(missing_ok=True)
                    self.full_wait.pop(key_of(unit), None)
                    self.full_wait[key_of(unit)] = None  # started again once the spool has room for it
                if spooled_end or full_end:
                    n = self.defer_runs[key_of(unit)] = self.defer_runs.get(key_of(unit), 0) + 1
                    if n >= 2:
                        self.defer_until[key_of(unit)] = time.monotonic() + min(DEFER_BACKOFF_MAX, DEFER_BACKOFF * 2 ** (n - 2))
                    if self.defer_file:
                        keep_defers(self.defer_file, self.defer_runs, self.defer_until, self.defer_secs)
                if spooled_by:
                    self.spool_wait[key_of(unit)] = set(spooled_by)  # started again once the drainer has answered them
                    for k in batch_mate_keys(unit):  # a batch's editions share its pid's asks: none reread before they are answered
                        self.spool_wait[k] = set(spooled_by)
                    self.full_wait.pop(key_of(unit), None)  # its asks are spooled: the answers, not the cap, release it
                    self.answered_runs.pop(key_of(unit), None)
                elif answered_end and not full_end:
                    # Its asks are answered (cached): nothing to wait for, it starts at once (spool_wait with no
                    # pending ask). Not the VLM's loss: no vlm_held, no vlm_lost_at. A read that went on ending so
                    # without finishing falls back to the backoff above (defer_until).
                    n = self.answered_runs[key_of(unit)] = self.answered_runs.get(key_of(unit), 0) + 1
                    if n <= ANSWERED_RESTARTS:
                        self.spool_wait[key_of(unit)] = set()
                        for k in batch_mate_keys(unit):
                            self.spool_wait[k] = set()
                elif not full_end:
                    self.vlm_held.add(key_of(unit))
                    if unit["kind"] == "read" and needs_vlm(unit):
                        self.vlm_wet.add(ask_yield_key(unit))  # asked the VLM while it was down: its kind of read waits too (vlm_waits)
                    if not self.vlm_off:  # known down already: one more deferral must not put off the look for its return
                        self.vlm_lost_at[0] = time.monotonic()
            # 11-26: a read deferred for the VLM by an earlier run of the queue (defer_runs is kept across reloads,
            # new_asks is not) spooled its asks there; its finishing run here sees 0 and would mark its reason dry.
            asks_unseen = unit["kind"] == "read" and key_of(unit) in self.defer_runs and key_of(unit) not in self.new_asks
            carried = 0.0  # the job seconds of this read's earlier runs that ended deferred for the VLM (defer_secs), charged to its end
            if rc in (EXITS["deferred"], EXITS["lost"], EXITS["vlm"]) or media_retry:
                self.tried.discard(key_of(unit))  # started again once the desktop is idle, the VLM or the media share answers
                self.tried.difference_update(batch_mate_keys(unit))  # ... each batched edition on its own
                if unit.get("batch"):
                    self.unbatched.update(batch_mate_keys(unit))
                    self.unbatched.add(key_of(unit))
                if self.desktop_bound and unit["kind"] == "scan":
                    self.yield_held.add(key_of(unit))
            else:
                self.finished[key_of(unit)] = time.monotonic()
                for k in batch_mate_keys(unit):
                    self.finished[k] = self.finished[key_of(unit)]
                carried = self.defer_secs.pop(key_of(unit), 0.0)
                if self.defer_runs.pop(key_of(unit), None) is not None and self.defer_file:
                    self.defer_until.pop(key_of(unit), None)
                    keep_defers(self.defer_file, self.defer_runs, self.defer_until, self.defer_secs)
                self.defer_until.pop(key_of(unit), None)
                self.answered_runs.pop(key_of(unit), None)
            if unit["kind"] == "read" and rc not in (EXITS["deferred"], EXITS["lost"], EXITS["vlm"]) and not media_retry:
                asks = self.new_asks.pop(key_of(unit), 0)
                if rc == 0 and unit.get("reason") and needs_vlm(unit) and not asks_unseen:  # finished: the new asks of its whole read (the reason's window)
                    ask_yield_note(ask_yield_key(unit), asks)
            if unit["kind"] == "scan" and rc == 0:
                self.scanned.add((unit["paper"], unit["rel"]))
            elif unit["kind"] == "scan" and rc != EXITS["deferred"] and not media_retry:
                self.scan_failed.add((unit["paper"], unit["rel"]))
            what = {0: "done", 3: "busy (another unit has it)", 4: "held (a run holds the ledger)",
                    5: "failed, the source looks down", 6: "done, but throttled (429)",
                    7: "not started: the disk is full",
                    EXITS["media"]: "deferred (the media share is down)" if media_retry
                    else f"failed (the media share's error {MEDIA_TRIES + 1} times this run)",
                    EXITS["deferred"]: "deferred (the desktop is busy)",
                    EXITS["lost"]: "deferred (the desktop was lost)",
                    EXITS["vlm"]: "deferred (spooled)" if rc == EXITS["vlm"] and spooled_end
                    else "deferred: VLM spool full" if rc == EXITS["vlm"] and full_end else "deferred (the VLM is down)"}.get(rc, f"failed (rc={rc})")
            if rc == 0 and unit["kind"] in ("scan", "read"):
                card = self.card_taken(unit)
                wrote, new = BANDS.reaped_yield(unit, pid, UNIT_VALUE.priced(time.monotonic() - t0 + carried, card))
                note_reread(unit, wrote)  # a reread that left no tally wrote nothing
                # a first read that left no tally wrote nothing new; its seconds, and a never-scanned scan's, are its group's hours
                FIRST_READS_TALLY.note(unit, new, plan_saved.tally_identity(), UNIT_VALUE.priced(time.monotonic() - t0, card))
                self.value_noted(unit, new, time.monotonic() - t0 + carried, card)
            elif unit["kind"] in ("scan", "read"):
                BANDS.dropped(pid)
                if (unit["kind"] == "read" and not media_retry
                        and rc not in (EXITS["deferred"], EXITS["lost"], EXITS["vlm"], EXITS["media"])):
                    # A failed or killed read spent its unit time and wrote nothing: its class pays for it.
                    card = self.card_taken(unit)
                    CLASS_YIELD.note(unit, 0, UNIT_VALUE.priced(time.monotonic() - t0 + carried, card))
                    note_again(unit, 0, UNIT_VALUE.priced(time.monotonic() - t0 + carried, card))
                    self.value_noted(unit, 0, time.monotonic() - t0 + carried, card)
                    if rc not in (3, 4, 5, 7):  # not "busy", "held", "source down", "disk full": those say nothing of the page
                        FIRST_READS_TALLY.note(unit, 0, plan_saved.tally_identity(), UNIT_VALUE.priced(time.monotonic() - t0, card))
                elif not media_retry and rc not in (3, 4, 5, 7):
                    # A first read that ended deferred (its VLM asks spooled) or a scan that failed took job time and has no
                    # outcome to carry it: its group's hours (12-15: deferred runs were 24% of first reads' job-hours).
                    FIRST_READS_TALLY.cost(unit, time.monotonic() - t0, plan_saved.tally_identity())
            if unit["kind"] == "fetch":
                self.fetch_ended(unit, rc)
            self.outcomes[what.split(" ")[0]] = self.outcomes.get(what.split(" ")[0], 0) + 1
            log(f"end {unit['kind']} {unit['rel']}: {what} in {time.monotonic() - t0:.0f}s")
            for r in unit.get("batch") or ():
                log(f"end {unit['kind']} {r}: {what} in the batch of {unit['rel']}")

    def reap_adopted(self):
        for pid, (unit, t0) in list(self.adopted.items()):
            if not alive(pid):
                del self.adopted[pid]
                self.ended(unit, t0)
                if pid in self.yield_termed:  # stopped for a game: left for the next run
                    self.yield_termed.discard(pid)
                    self.tried.discard(key_of(unit))
                    self.tried.difference_update(batch_mate_keys(unit))
                    log(f"end {unit['kind']} {unit['rel']}{batch_note(unit)}: deferred (stopped for a game, taken over) in {time.monotonic() - t0:.0f}s")
                    continue
                self.finished[key_of(unit)] = time.monotonic()
                for k in batch_mate_keys(unit):
                    self.finished[k] = self.finished[key_of(unit)]
                if unit["kind"] in ("scan", "read"):
                    # Its exit code is not ours to read; its yield tally (if it left one) is, so units handed
                    # over at a reload (most long reads) count for their band, reason and class too.
                    card = self.card_taken(unit)
                    slot = time.monotonic() - t0 + self.defer_secs.pop(key_of(unit), 0.0)
                    got = BANDS.reaped_yield(unit, pid, UNIT_VALUE.priced(slot, card))
                    note_reread(unit, got[0])
                    FIRST_READS_TALLY.note(unit, got[1], plan_saved.tally_identity(), UNIT_VALUE.priced(time.monotonic() - t0, card))
                    self.value_noted(unit, got[1], slot, card)
                log(f"end {unit['kind']} {unit['rel']}: ended (taken over) in {time.monotonic() - t0:.0f}s")

    def card_taken(self, unit):
        """The card seconds read `unit`'s edition took since the read first started (card_mark), 0 for a scan."""
        if unit["kind"] != "read":
            return 0.0
        now = card_seconds(unit["rel"])
        return max(0.0, now - self.card_mark.pop(key_of(unit), now))

    def value_noted(self, unit, new, slot_s, card_s):
        """Take a finished read for its reason at its paper-decade (UNIT_VALUE), but for the reads that supply answers (solution_unit,
        a rate of their own that would lift every reason's prior) and the Listener's."""
        if unit["kind"] == "read" and unit.get("reason") and unit.get("paper") != "listener" and not solution_unit(unit):
            UNIT_VALUE.note(unit["reason"], first_reads.group_of(unit["rel"]), new, slot_s, card_s)

    def value_held(self, v):
        """Whether reread `v` waits for what its reason pays at its paper-decade (unit_value.held): measured, with the benefit of one
        standard error to a group with few reads, to write fewer new puzzles per slot-and-card second than never-read pages, while
        never-read pages wait. 12-17: the Down-clues reason held the corrections slot at 1.6 new a unit-hour, nearly all on Sunday Times
        pages of 1930-50s (card time 18 s an ask) that gave 11 in 9 slot-hours. It gives way as the other gates of RELAX_FIRST do."""
        if self.idle_relax >= 1 or v["kind"] != "read" or not v.get("reason") or never_read_unit(v) or not self.never_read_waits():
            return False
        group = first_reads.group_of(v["rel"])
        if not UNIT_VALUE.held(v["reason"], group, NEW_WORK):
            return False
        self.value_waits[(v["reason"], group)] = self.value_waits.get((v["reason"], group), 0) + 1
        return True

    def limit_of(self, unit):
        """Seconds `unit` may run before the queue kills it."""
        return (FETCHERS[unit["paper"]]["seconds"] if unit["kind"] == "fetch" else
                LISTENER_SECONDS if unit["paper"] == "listener" else
                unit_limit(unit, self.read_seconds) if unit["kind"] == "read" else self.scan_seconds)

    def note_overrun(self, pid, unit):
        # Every paper's reads and scans, the Listener's pages too (12-10: a Jumbo page ran its 1800 s and was
        # started again at once 116 times, the Listener being left out of the hold). Not one a game's yield, the
        # owner's memory shed or a reload already TERMed (yield_termed): its time ran out stopped, not hung.
        if unit["kind"] in ("read", "scan") and pid not in self.overrun_pids and pid not in self.yield_termed:
            # (noted once a kill; read again first, so another queue's notes are kept)
            self.overrun_pids.add(pid)
            self.overruns = overrun_note({**self.overruns, **overruns_load()}, overrun_key(unit), time.time(), unit_code_key(unit))
            overruns_save(self.overruns)

    def overdue(self):
        for pid, (unit, t0) in self.units_running():
            limit = self.limit_of(unit)
            if time.monotonic() - t0 > limit:
                log(f"{unit['kind']} {unit['rel']}{batch_note(unit)} ran past {limit}s; killed, left for the next run")
                self.note_overrun(pid, unit)
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass


class _SlotBalancer:
    """How many units may start this pass: the unit ceiling, the per-reason, CPU-only and non-Times
    caps, and the CPU / RAM / VLM gates, each logged once as it binds."""

    def drainer_early(self):
        # A fresh image (a re-exec, a new slice) makes its first plan before the dispatch loop starts,
        # minutes on a loaded host, while the units it adopted spool asks: 10-29 01:14-01:19 nothing
        # drained, and with a push every ~5 min the drainer was down most of the hour. So the drainer
        # starts as soon as anything is spooled, until the loop's own check runs (or an hour passes).
        end = time.monotonic() + 3600
        while not self.drainer_looped.is_set() and not self.drainer and time.monotonic() < end:
            if vlm_reader.spooled():
                vlm_drainer(self.drainer_stop, self.drainer)
                return
            self.drainer_looped.wait(5)

    def count_slots(self):
        self.busy = {key_of(u) for _, (u, _) in self.units_running()}
        # A read of an edition read before, waiting only on a new scan, starts
        # after the plan that follows its scans: the scan may leave it not due.
        self.rescanned = {(p, r) for (k, p, r), t in self.finished.items() if k == "scan" and t > (self.planned or 0)}
        # A read waits on the scans it needs while they run, and on its own
        # edition's planned scan until that ends done (a scan that failed or
        # was killed leaves the read for the next run); a days-after scan
        # still queued behind a full scan pool stands as last scanned.
        self.scanning = {(p, r) for k, p, r in self.busy if k == "scan"}
        # The (paper, rel) of every queued scan, made again only when one of
        # its lists is replaced or grows (~25k units, a pass a second).
        scan_lists = tuple((id(us), len(us)) for us in (self.fresh_scans, self.scans, self.first))
        if self.scan_keys[0] != scan_lists:
            self.scan_keys[:] = [scan_lists, frozenset((u["paper"], u["rel"]) for u in self.fresh_scans + self.scans + self.first),
                            (self.fresh_scans, self.scans, self.first)]  # held, so no id is reused while keyed
        self.unscanned = set(self.scan_keys[1])
        self.unscanned -= self.scanned
        self.free = dict(self.pools)
        for _, (u, _) in self.units_running():
            self.free[slot_of(u)] = self.free.get(slot_of(u), 0) - 1
        # The unit-children ceiling (mem_gate.unit_ceiling) over every pool but the
        # fetches: the pools' widths stay, the slots left are zeroed once it is met.
        self.ceiling_left = mem_gate.unit_ceiling() - sum(1 for _, (u, _) in self.units_running() if u["kind"] != "fetch")
        if self.ceiling_left <= 0:
            self.free.update({sl: 0 for sl in self.free if not sl.startswith("fetch ")})
            if not self.ceiling_bound and any(self.pools[sl] for sl in self.pools if not sl.startswith("fetch ")):
                self.ceiling_bound = True
                log(f"unit ceiling: {mem_gate.unit_ceiling()} unit children running; no read or scan starts until one exits")
        else:
            self.ceiling_bound = False

    def gate_vlm(self):
        vlm_waiting = vlm_reader.waiting_now()
        self.queued = vlm_reader.spooled()
        self.drainer_looped.set()  # the early start (drainer_early) is done: this check is the drainer's now
        if self.queued and (not self.drainer or not all(t.is_alive() for t in self.drainer)):
            vlm_drainer(self.drainer_stop, self.drainer)
        stage = (len(self.queued), len(self.spool_wait))
        if stage != self.stage_seen[0] and (stage[0] or self.stage_seen[0]) and time.monotonic() - self.stage_seen[1] >= 30:
            self.stage_seen[:] = [stage, time.monotonic()]
            log(f"vlm stage: {stage[0]} asks spooled, {stage[1]} reads waiting")
        # With the spool on, a spooled read holds no RAM and no slot, so it never counts: the gate is the
        # spool's depth (CT_VLM_SPOOL_MAX) plus the OTHER processes blocked in an ask. The queue's own mark
        # (its drainer threads asking, slots()+PIPELINE) is not one: counting it held every read start
        # while the GPU drained, so the CPU idled. Spool off: the old cap on reads waiting in the VLM's lock.
        spool_on = os.environ.get(vlm_reader.SPOOL_ENV, "1") != "0"
        if spool_on and (vlm_reader._waiting_dir() / str(os.getpid())).exists():
            vlm_waiting -= 1
        if spool_on:
            # A full spool does not stop reads: one that needs an uncached ask then ends deferred
            # ("VLM spool full", vlm_reader.ask_png) and waits in full_wait; OCR-only reads go on.
            self.vlm_full = vlm_waiting >= vlm_waiting_cap()
        else:
            vlm_waiting += len(self.queued) * vlm_waiting_cap() // vlm_spool_max()  # a full spool counts as a full cap
            self.vlm_full = vlm_waiting >= vlm_waiting_cap()
        if self.vlm_full != self.vlm_bound:
            self.vlm_bound = self.vlm_full
            if self.vlm_full:
                log(f"vlm-bound: {vlm_waiting} reads wait for the VLM (CT_VLM_WAITING {vlm_waiting_cap()}), "
                    f"{len(self.queued)} asks spooled (CT_VLM_SPOOL_MAX {vlm_spool_max()}); no read starts until it drains")
        # CPU round 2 (11-14): 1,445 reads ended "deferred: VLM spool full" (~40 s of OCR each, redone later)
        # because the spool, a few asks under its cap when they started, was filled by the reads already
        # running (6,054 spooled-ask deferrals, a few asks each). A fresh read starts only with room for
        # the asks of half the reads in flight (at most a third of the cap); those in flight are not held.
        reading = sum(1 for _, (u, _) in self.units_running() if u["kind"] == "read" and needs_vlm(u))
        reserve = min(reading // 2, vlm_spool_max() // 3)
        self.spool_cap_hit = len(self.queued) + reserve >= vlm_spool_max()
        # Of the reads held for a full spool only as many as the spool has room for start this pass, oldest first:
        # all at once they would OCR their pages and defer again as it fills.
        self.full_free = list(self.full_wait)[:max(0, vlm_spool_max() - len(self.queued) - reserve)]

    def gate_host(self):
        self.begun_now = self.charged = 0
        self.costs = None  # unit_costs, measured at this pass's first start
        self.held_back = self.cpu_held = self.idle_held = False
        # local_cpu units begun this pass, a core each, and those begun within the idle window before it: the
        # measured idle figure averages IDLE_SPAN_S, so a unit started a pass ago has not yet shown as load there
        # (a second would start on the same idle core).
        now = time.monotonic()
        self.local_now = sum(1 for _, (v, began) in self.units_running()
                             if local_cpu(v) and now - began < mem_gate.IDLE_SPAN_S)
        self.idle_read = {}
        self.starved = mem_gate.burn_starved(burn_gate_reader)
        if self.starved and not self.burn_bound:
            log(f"{mem_gate.burn_line(self.starved)} ({len(self.running) + len(self.adopted)} running are left alone)")
        self.burn_bound = bool(self.starved)
        # While the desktop yields, its OCR would fall back to this host's
        # CPU: only fetches start until it is idle again.
        self.yielding = desktop_yielding()
        if self.yielding and not self.desktop_bound:
            log(f"desktop-bound: desktop yielding ({self.yielding}); only fetches start until it is idle "
                f"({len(self.running) + len(self.adopted)} running are left alone)")
        self.desktop_bound = bool(self.yielding)
        self.yield_stop(self.yielding)
        self.game = bool(self.yielding) and str(self.yielding).startswith("game")  # desktop_busy's "game: ..."
        self.freeze(self.game)
        self.live_scans = sum(1 for pid, (u, _) in self.units_running() if u["kind"] == "scan")
        self.yield_opt_in = bool(os.environ.get("CT_YIELD_HOSTS", "").split())  # scans go on during a game only then
        self.desk_mem = desktop_free() if not self.yielding else None
        self.opened[:] = [s for s in self.opened if s > time.time() - 3600]
        self.closed[:] = [c for c in self.closed if c[1] > time.time() - 3600]
        self.desk_held = False
        self.vlm_now = []  # whether the VLM answers, asked once a pass and only when a read needs it
        self.full_held = set()  # reads this pass held for a full spool (full_wait)
        self.cap_held = set()  # of those, the fresh reads held for the spool's cap (spool_cap_hit), not for a read's own deferral
        self.scan_rates, self.reread_now = {}, CLASS_PRIOR_RATE  # set_caps, once a pass


    def cap_listener(self):
        # Paul 10-24: the plan held only Listener reads (local OCR, no VLM) and its fixed pool ran 8 of the
        # 24 ceiling slots, 16 idle. While no other read or scan is due (queued untried) or running, the
        # Listener pool takes every ceiling slot left; once one is, it is back to LISTENER_WORKERS.
        other_due = bool(self.other_keys - self.tried) or any(
            slot_of(v) != "listener" and v["kind"] != "fetch" for _, (v, _) in self.units_running())
        widen = not other_due and bool(self.listener_keys - self.tried)
        if widen:
            self.free["listener"] = listener_free(self.free.get("listener", 0), other_due, self.ceiling_left)
        if widen != self.listener_wide and (widen or self.listener_wide):
            n_listener = sum(1 for _, (v, _) in self.units_running() if slot_of(v) == "listener")
            log(f"listener pool: widened to {n_listener + max(0, self.free['listener'])}, nothing else due "
                f"(unit ceiling {mem_gate.unit_ceiling()})" if widen else
                f"listener pool: back to {self.pools['listener']} (CT_LISTENER_WORKERS), "
                + ("other work due" if other_due else "no Listener read left"))
        self.listener_wide = widen
        # Times first (Paul 10-24): while its work is due or running, the Listener keeps at most
        # LISTENER_BESIDE_TIMES units.
        # 12-02: Times fix rereads (hard failed pages, ~0 writes) are not "Times work due": only its answer-fill
        # and never-read work holds the other papers to NON_TIMES_BESIDE_TIMES (fix rereads share by yield).
        # 12-04: nor is Times work that is running already or that its reason's cap holds: no slot kept for it fills.
        self.times_due = times_startable(self.times_reasons, self.tried | self.busy, self.reason_live, self.reason_cap)
        self.non_times_live = sum(1 for _, (v, _) in self.units_running() if non_times_unit(v, self.times_papers))
        self.non_times_capped = False
        if self.times_due:
            n_listener = sum(1 for _, (v, _) in self.units_running() if slot_of(v) == "listener")
            self.free["listener"] = max(0, min(self.free.get("listener", 0), LISTENER_BESIDE_TIMES - n_listener))

    def share_scans(self):
        # Reads feed the VLM and file puzzles; scans only find them. While a read is due the scans
        # keep to scan_share of the unit ceiling, so they cannot crowd the reads out of it.
        # Paul 10-21: "Read the remaining times puzzles before doing ft". While the CT_NEWEST_FIRST papers'
        # scans are pending, their reads wait on them (1,123 Times answer fills behind ~1,200 scans), so FT
        # reads, FT scans and the scan share took the slots: the scans those reads need take every slot
        # the ready Times reads will not, and FT fills only what is left, plus the few gpu_fill reads that
        # keep an otherwise idle VLM fed.
        named_now = newest_first_papers()
        tf_pending = times_scans_pending(self.scan_keys[2], self.tried, self.busy, self.scanned) if named_now else []
        tf_ready = sum(1 for u, k in self.read_cands if u["paper"] in named_now and k not in self.tried and k not in self.busy
                       and not self.waits(u)) if named_now else 0
        # (Nor while the VLM is down: no read that asks it starts, so slots kept for them stand empty. 12-05: a chat
        # room's model held the card and 4 of 8 slots idled.)
        reads_due = not self.vlm_full and not self.yielding and not self.vlm_off and (
            tf_ready > 0 or (not tf_pending and any(k not in self.tried and not self.waits(u) for u, k in self.read_cands)))
        ready_first = sum(1 for u, k in self.read_cands if (u.get("reason") == "never read" or (u["paper"], u["rel"]) in _REDO)
                          and k not in self.tried and k not in self.busy and not self.waits(u)) if reads_due else 0
        share = scan_share(mem_gate.unit_ceiling(), reads_due, CLASS_YIELD.scan_value(), CLASS_YIELD.reread_rate(), ready_first,
                           sum(1 for us in self.scan_keys[2] for u in us if serving_scan(u)
                               and key_of(u) not in self.tried and key_of(u) not in self.busy
                               and (u["paper"], u["rel"]) not in self.scanned) if reads_due else 0)
        self.feed_scans(share)
        if self.feeder_cap is not None and self.ceiling_left > 0 and self.may_start():
            # 12-10: scans held to 3 of 3 while ~14,000 never-read pages waited on scans (and scanned ones ran out): the
            # scans a never-read read waits on count as never-read work, up to the never-read slots no ready read fills.
            live = sum(1 for _, (v, _) in self.units_running() if v["kind"] == "scan")
            self.free["scan"] = max(0, min(feeding_scans(share, self.feeder_cap) - live, self.ceiling_left))
        elif self.free.get("scan", 0) > 0 and share is not None:
            live = sum(1 for _, (v, _) in self.units_running() if v["kind"] == "scan")
            if live + self.free["scan"] > share:
                self.free["scan"] = max(0, share - live)
                if not self.scan_held and self.free["scan"] == 0:
                    self.scan_held = True
                    log(f"scan held for reads: {live} scans running of {share} allowed while reads are due "
                        f"(unit ceiling {mem_gate.unit_ceiling()})")
        if tf_pending and not self.yielding and self.ceiling_left > 0 and self.may_start():
            room = times_scan_room(len(tf_pending), tf_ready, self.free.get("scan", 0), self.free.get("read", 0), self.ceiling_left)
            if room > self.free.get("scan", 0):
                self.free["scan"] = room
                if not self.times_first[0]:
                    self.times_first[0] = True
                    log(f"times first: {len(tf_pending)} Times/Gale scans pending for {tf_ready} ready reads and "
                        f"the reads waiting on them; scans may use {room} slots, FT fills only what is left")
        elif self.times_first[0] and not tf_pending:
            self.times_first[0] = False
        self.widen_scans(share, tf_pending)
        if self.free.get("scan", 0) > 0 or share is None:
            self.scan_held = False

    def feed_scans(self, share):
        """While fewer scanned never-read pages are ready than the never-read slots (never_read_floor, less the never-read
        reads running) could start, the scans those pages' reads wait on (self.feeders) may fill the empty ones
        (self.feeder_cap of them) instead of keeping to the scan share `share`; the other scans keep to the share. Run
        before set_caps: no gate that needs its state is asked here."""
        self.feeders, self.feeder_cap, self.feeders_live, self.plain_live, self.scan_base = frozenset(), None, 0, 0, share or 0
        self.waited, self.waited_live = frozenset(), 0
        if share is None:
            return
        # Every scan a never-read read waits on counts as never-read work against the solution reads (fix_held); only the
        # best ones' scans pass the share. 12-11: every such page passed it, so later pages' scans took the slots.
        self.waited = frozenset(first_read_pages(u for u, k in self.read_cands if k not in self.tried and k not in self.busy))
        self.waited_live = sum(1 for _, (v, _) in self.units_running()
                               if v["kind"] == "scan" and (v["paper"], v["rel"]) in self.waited)
        never_live = sum(1 for _, (v, _) in self.units_running() if never_read_unit(v))
        room = never_read_floor(mem_gate.unit_ceiling()) - never_live
        # Only the best `room` never-read reads count (first_reads.arrange's order): a scanned page of a group that files
        # nothing is no reason to leave the better group's pages unscanned (12-10: 0 Telegraph 1960s scans started while
        # Sunday Times 1930s-50s pages, 0 of 19 new, were ready).
        best = list(itertools.islice((u for u, k in self.read_cands if never_read_unit(u) and k not in self.tried
                                 and k not in self.busy), max(room, 0)))
        ready = sum(1 for u in best if not self.waits(u))
        if ready >= room:
            return
        self.feeders = frozenset(first_read_pages(u for u in best if self.waits(u)))
        self.feeder_cap = room - ready
        for _, (v, _) in self.units_running():
            if v["kind"] == "scan":
                if (v["paper"], v["rel"]) in self.feeders:
                    self.feeders_live += 1
                else:
                    self.plain_live += 1

    def feeder_scan(self, v):
        """Whether `v` is a scan feed_scans lets use the never-read slots (a never-read read waits on it)."""
        return self.feeder_cap is not None and v["kind"] == "scan" and (v["paper"], v["rel"]) in self.feeders

    def scan_share_held(self, v, key):
        """Whether the split scan share refuses scan `v` (key_of): while feed_scans runs, the feeders keep to the never-read
        slots left or the scan share, whichever is more, and the other scans to the share (a Times scan or a fill's scan has its own room)."""
        if self.feeder_cap is None or v["kind"] != "scan" or key in self.fill_keys or newest_first(v):
            return False
        if self.feeder_scan(v):
            # 12-11: feeders kept to their cap even below the share, so with one never-read slot left one scan ran of the
            # 5 the share allows, and FT 1960s reads (38% new) ran while Independent 1990s pages (85%) stood unscanned.
            return self.feeders_live >= self.feeder_cap and self.feeders_live + self.plain_live >= self.scan_base
        return self.plain_live >= self.scan_base

    def scout_held(self, v):
        """Whether `v` is a scout unit (first_reads.arrange's scouts and the scans they wait on) while another runs: one
        scout unit at a time, read or scan (set_caps counts them)."""
        return bool(v.get("scout")) and self.scout_live >= 1

    def widen_scans(self, share, tf_pending):
        # 11-06: the plan held only Telegraph (never scanned + never read); every read waits on its own scan, the
        # scan pool (6) ran full at ~190 s a scan, so reads started ~2/min and the unit count sat at 13-18 of 24
        # with the CPU and VLM idle. While no read is ready (all wait on scans) and the pool is full, scans take
        # the ceiling slots left, up to scan_wide_max(); the ceiling, RAM and CPU gates still apply to each start.
        live = sum(1 for _, (v, _) in self.units_running() if v["kind"] == "scan")
        if (share is not None or tf_pending or self.times_due or self.yielding or self.vlm_full
                or self.free.get("scan", 0) > 0 or self.ceiling_left <= 0 or not self.may_start()):
            widen = False
        else:
            cands = [(v, k) for v, k in self.read_cands if k not in self.tried and k not in self.busy]
            ready = sum(1 for v, _ in cands if not self.waits(v))
            widen = ready == 0 and any(self.waits(v) for v, _ in cands)
        if widen:
            self.free["scan"] = scan_widen_room(live, self.pools["scan"], self.ceiling_left)
        if (widen and self.free.get("scan", 0) > 0) != self.scan_wide:
            self.scan_wide = not self.scan_wide
            log(f"scan pool: widened to {live + self.free.get('scan', 0)} (pool {self.pools['scan']}), every read waits on a scan "
                f"(unit ceiling {mem_gate.unit_ceiling()})" if self.scan_wide else
                f"scan pool: back to {self.pools['scan']}, reads are ready or nothing waits on a scan")

    def vlm_busy(self):
        """Whether the VLM has a backlog: asks spooled at or over the feed target (low_yield_cap)."""
        return len(self.queued) >= vlm_feed_target()

    def count_reasons(self):
        # 10-29: one fix-reread reason (~100 untitled 1939 pages) took every unit slot with ~18 min of OCR each
        # and the VLM got no asks. While other reads wait, units of one reason run at most reason_cap at once.
        self.reason_cap = reason_cap_for(mem_gate.unit_ceiling())
        self.yield_caps = {}
        self.fill_pass = {}  # (reason, is a gpu_fill pick) -> whether its reads pass the reason cap
        self.reason_live = {}
        if self.reason_cap:
            for _, (v, _at) in self.units_running():
                if v["kind"] != "fetch" and v.get("reason"):
                    self.reason_live[v["reason"]] = self.reason_live.get(v["reason"], 0) + 1


    def set_caps(self):
        # Paul 10-21: CPU-only units (answers-linked rereads, scans) filled the whole unit ceiling and the
        # GPU sat idle. While fills are wanted, that many ceiling slots (at most a third) are kept for them.
        self.reserve_hit = False
        self.solutions_ready_for = {}  # fix reason -> the solution reads ready to start that its reason waits for, counted when first asked this pass (fix_yields)
        self.outranked_memo = {}  # (solution reason, fix reason) -> whether the solution reason is measured to write less (solution_outranked), a pass's
        # While the GPU is underfed the CPU-only units (stale scans, answer-linked rereads) share at most a
        # third of the ceiling, so the rest goes to reads that ask the VLM.
        self.cpu_cap = mem_gate.unit_ceiling() // 3 if len(self.queued) < vlm_feed_target() and not self.vlm_off else None
        self.cpu_live = sum(1 for _, (v, _at) in self.units_running() if cpu_only_unit(v)) if self.cpu_cap is not None else 0
        self.cpu_capped = False
        self.reason_other = {}  # reason -> whether a unit of another reason is queued and untried
        # Fix rereads and never-read reads share the slots by measured writes per unit-hour (fix_quota).
        # A trial read (reason_trials) is no part of either class's count: it has its own share, a quarter of the ceiling at most.
        self.fix_live = sum(1 for _, (v, _at) in self.units_running() if reads_class(v) == "fix" and not v.get("trial"))
        self.never_floor = never_read_floor(mem_gate.unit_ceiling())
        self.never_live = sum(1 for _, (v, _at) in self.units_running() if never_read_unit(v) and not v.get("trial"))
        self.corrections_pay = {}  # reason -> whether its own fix rows write what never-read does (corrections_only), once a pass
        self.corrections_n = 0  # correcting reads the joint slot held in this pass's walk
        self.value_waits = {}
        self.corrections_live = sum(1 for _, (v, _at) in self.units_running() if self.corrections_only(v) and not v.get("trial"))
        self.trial_live = collections.Counter(v["trial"] for _, (v, _at) in self.units_running() if v.get("trial") and v.get("kind") == "read")
        self.trial_cap = reason_trials.trial_cap(mem_gate.unit_ceiling())
        self.trial_seen = {}  # reason -> its reads since landing, once a pass (trial_pass)
        self.trial_tally = TRIALS.get()
        self.scout_live = sum(1 for _, (v, _at) in self.units_running() if v.get("scout"))
        self.never_waits = None
        self.first_scans = None  # (paper, rel) of the pages queued never-read reads wait on (feeds_first_read), once a pass
        self.fix_exploring = sum(1 for _, (v, _at) in self.units_running()
                                 if reads_class(v) == "fix" and not v.get("trial") and not CLASS_YIELD.first_reads_done(v))
        self.fix_live_by = collections.Counter((v.get("reason") or "") for _, (v, _at) in self.units_running()
                                               if reads_class(v) == "fix" and not v.get("trial"))
        # The slots each due fix reason's own measured yield earns (fix_split), not the class's pooled rate: 12-13, the pooled
        # 4.66 against never-read 7.91 gave the whole class one slot while its best reasons wrote more than never-read.
        self.fix_split = CLASS_YIELD.split(self.fix_due(), mem_gate.unit_ceiling(), reason_cap_for(mem_gate.unit_ceiling()))
        self.fix_quota = fix_total(self.fix_split)
        self.reason_rates = CLASS_YIELD.reason_rates()
        self.owed = owed_reason(self.fix_split.slots, self.fix_live_by, self.fix_left)
        self.owed_rate = self.reason_rates.get(self.owed, 0.0) if self.owed else 0.0
        self.scan_rates = {}  # paper-decade -> its scan_value, read once a pass (scan_better)
        self.reread_now = CLASS_YIELD.reread_rate()
        self.reads_wait = None
        self.fix_capped_n = 0
        self.reason_capped = []
        self.gate_hits = {}  # gate name -> units it refused in this pass's walk (log_idle_slots)
        # 12-03 13:35 UTC: the reserve counted VLM fills the fix share refuses (Times fix rereads), so 3 of 10
        # slots stayed held for reads that could not start while never-read pages waited. A fill counts toward
        # the reserve only if the fix share would let it start, as it counts only fills the non-Times cap lets.
        fills = [u for u in self.fill if not self.fix_held(u)]
        startable = startable_fills(fills, self.times_papers, self.times_due, self.non_times_live, NON_TIMES_BESIDE_TIMES)
        self.reserve = min(startable, max(1, mem_gate.unit_ceiling() // 3)) if startable else 0

    def scan_better(self, v):
        """Whether never-scanned scan `v` measures at least what the waiting rereads do (scan_pair_rate of its
        paper-decade against reread_rate); None when it is no such scan or nothing is measured yet."""
        key = scan_band_key(v)
        if key is None:
            return None
        if key not in self.scan_rates:
            self.scan_rates[key] = CLASS_YIELD.scan_value(key)
        got = self.scan_rates[key]
        return None if got is None else got[0] >= self.reread_now

    def non_times_gate(self, v):
        """Whether the non-Times cap refuses unit `v` now (the walk's gate); it gives way once a walk left slots empty.
        A never-scanned scan that measures at least the waiting rereads passes it, as a never-read read does,
        and first reads under their floor (12-08: the cap of 2 kept them from the slots never_read_floor held for them).
        A fix reread the fix share lets start passes too (fix_share_open): the share, not this cap, orders the fix rereads."""
        return (self.idle_relax < 1 and non_times_held(v, self.times_papers, self.times_due, self.non_times_live, NON_TIMES_BESIDE_TIMES)
                and not ((first_read_work(v) or self.feeds_first_read(v))
                         and (self.fix_live >= self.fix_quota or self.never_live < self.never_floor))
                and not self.scan_better(v)
                and not fix_share_open(v, self.fix_live, self.fix_quota, lambda: self.fix_held(v)))

    def feeds_first_read(self, v):
        """Whether `v` is a scan some queued, untried never-read read waits on (its own page or in its needs): first-read
        work as the read is, so the non-Times cap does not hold it while the read passes (first_read_pages; once a pass).
        12-10: 710 of 769 never-read Telegraph 1960s pages waited on a "scan stale" scan the cap held (Times work due,
        2 non-Times units running), while their reads, first-read work, would have passed."""
        if v.get("kind") != "scan":
            return False
        if self.first_scans is None:
            self.first_scans = first_read_pages(u for u, k in self.read_cands if k not in self.tried and k not in self.busy)
        return (v["paper"], v["rel"]) in self.first_scans

    def scan_unyielding(self, v):
        """Whether the scan-yield gate refuses never-scanned scan `v`: its paper-decade's scans measure below the
        waiting rereads and another scan runs already (one keeps measuring it). Not the Times papers' scans."""
        return (self.idle_relax < 1 and self.scan_better(v) is False and not newest_first(v)
                and any(w["kind"] == "scan" for _, (w, _) in self.units_running()))

    def trial_pass(self, v):
        """Whether read `v`, a page picked for its reason's trial (trial_forward, reason_trials: "trial"), starts past the class caps now
        (the non-Times cap, the fix share, the slot reserve, the cpu-only cap, the reason cap): the trial reads running are under a quarter of
        the unit ceiling, its reason's reads since landing and its running ones are under TRIAL_PAGES, and the slots the never-read pages'
        floor keeps are left (the test a solution read is held by). It does not yield to waiting solution reads as a fix reread does
        (fix_yields): with ~1,000 solution reads ready that yield never let a trial start; the quarter is the bound, and the solution
        reads keep the rest of the ceiling beside the never-read half."""
        reason = v.get("trial")
        if not reason or v.get("kind") != "read":
            return False
        if sum(self.trial_live.values()) >= self.trial_cap:
            return False
        if reason not in self.trial_seen:
            stamp = trial_stamps().get(reason)
            self.trial_seen[reason] = (reason_trials.TRIAL_PAGES if stamp is None or not reason_trials.on_trial(stamp, time.time()) else
                                       reason_trials.reads_since(reason, stamp, CLASS_YIELD.rows, self.trial_tally))
        if self.trial_seen[reason] + self.trial_live.get(reason, 0) >= reason_trials.TRIAL_PAGES:
            return False
        if never_read_floor_held(self.ceiling_left, self.never_live + self.waited_live, self.never_read_waits(), self.never_floor):
            return False
        return True

    def fix_held(self, v):
        """Whether the fix share refuses unit `v` now (the walk's fix-share gate)."""
        if self.idle_relax >= 2 or v["kind"] != "read" or never_read_unit(v):
            return False
        # Whatever class the solution read is of: 12-11, 475 Canberra solution reads (classed "new") passed the floor, and ~10
        # never-read pages started in an hour.
        supplies = solution_unit(v)
        if reads_class(v) != "fix" and not supplies:
            return False
        if supplies or (v.get("reason") or "") in CORRECTS_HELD:
            # A solution read is no part of the fix share (it leads), but it leaves the last slot to the never-read pages.
            # Nor is a reread that corrects answers off a published solution (CORRECTS_HELD, the third tier): it stood
            # behind the share the solution reads themselves counted into (12-06 18:59: "5 fix rereads running of 4 slots").
            # The scans never-read reads wait on fill never-read slots too (feed_scans): else they and the floor both
            # take slots from the solution reads (12-10: none started while 16 such scans ran).
            return (never_read_floor_held(self.ceiling_left, self.never_live + self.waited_live, self.never_read_waits(), self.never_floor)
                    or (not supplies and self.value_held(v)) or self.corrections_capped(v))
        return self.fix_yields(v) or self.value_held(v) or fix_capped(v, self.fix_split, self.fix_live_by.get(v.get("reason") or "", 0), self.fix_exploring,
                                                self.new_reads_wait())

    def slot_owed(self, v):
        """Whether the slot `v` would take is owed to a fix reason (owed_rate): `v` is an "again" read (again_first) of a reason measured to
        write less than the reason whose awarded slots (fix_split) stand unfilled with a read of it still to start. 12-16 18:50 on, 0 fix
        rereads ran of 5-8 slots while "again" reads of reasons writing 2-4 a unit-hour took every freed slot and the 2,800 reads of a
        reason writing 8 waited. Gives way as the other gates of RELAX_FIRST do: a walk that begins nothing frees it. Never-read reads, solution
        reads and unmeasured reasons are not held."""
        if self.idle_relax >= 1 or not self.owed or not again_first(v):
            return False
        mine = self.reason_rates.get(v.get("reason") or "")
        return mine is not None and mine < self.owed_rate

    def corrections_only(self, v):
        """Whether read `v` is a correcting one (correcting_unit) of a reason not measured to write what never-read does: a reason
        whose own fix rows write at least the never-read class's (fill_may_pass_cap) adds puzzles, it is no mere correction. Asked once
        a pass for each reason; one nothing is measured of counts as correcting."""
        if not correcting_unit(v):
            return False
        reason = v["reason"]
        if reason not in self.corrections_pay:
            self.corrections_pay[reason] = CLASS_YIELD.passes_cap(reason, unmeasured=False, cls="fix")
        return not self.corrections_pay[reason]

    def adds_puzzles_wait(self):
        """Whether work that can add a new puzzle is queued: a never-read or "again" read (never_read_waits), or a fix reason
        the share gives slots (fix_split: those that write what never-read does, and those not yet measured)."""
        return self.never_read_waits() or bool(self.fix_split.slots) or bool(self.fix_split.need)

    def corrections_capped(self, v):
        """Whether the correcting reads' joint slot (CORRECTION_SLOTS) is taken and `v` is one more (corrections_held)."""
        held = self.corrections_only(v) and corrections_held(self.corrections_live, self.adds_puzzles_wait())
        self.corrections_n += held
        return held

    def fix_yields(self, v):
        """Whether fix reread `v` waits for the solution reads ready to start (fix_yields_to_solutions); their count is worked out
        once a pass for each fix reason (set_caps) and counted no further than the unit ceiling. Not the solution reads of a reason
        measured to complete fewer new puzzles per unit-hour than `v`'s (solution_outranked): those no longer stand ahead of it."""
        if reads_class(v) != "fix":
            return False
        reason = v.get("reason") or ""
        if reason not in self.solutions_ready_for:
            self.solutions_ready_for[reason] = self.solutions_ready(max(1, mem_gate.unit_ceiling()), reason)
        return fix_yields_to_solutions(self.solutions_ready_for[reason], min(self.free.get("read", 0), max(0, self.ceiling_left)))

    def solutions_ready(self, limit, below=None):
        """How many solution reads (supply_cands: not tried, running, waiting on a scan or held for the VLM, nor gone: read_gone) could
        start now, counted no further than `limit`; with `below` (a fix reason), not those whose reason rates below it."""
        ready = 0
        for v, k in self.supply_cands:
            if ready >= limit:
                break
            if below is not None and self.outranked(v.get("reason") or "", below):
                continue
            if k not in self.tried and k not in self.busy and not self.waits(v) and not self.vlm_waits(v) and not self.read_gone(v):
                ready += 1
        return ready

    def outranked(self, reason, fix):
        """Whether solution reason `reason` is measured to write fewer new puzzles per unit-hour than fix reason `fix` (once a pass)."""
        if (reason, fix) not in self.outranked_memo:
            self.outranked_memo[reason, fix] = CLASS_YIELD.solution_outranked(reason, fix)
        return self.outranked_memo[reason, fix]

    def read_gone(self, u):
        """Whether fix reread `u`, planned earlier, finds nothing due of its edition's row now (fix_reread_gone), its scan standing: its
        process would start, load the ledger and end "not due" (12-16: ~15% of the heading rereads' starts). Asked of the units the
        walk would start and of those counted as ready, once each a pass; the cost is fa.fix_reason of one row, not a plan's."""
        if u["kind"] != "read" or u["paper"] not in fa.FILERS or not is_fix_reread(u) \
                or u.get("reason") not in registered_texts():
            return False  # (a reason due_reason gives before it asks fix_reason, as "answers linked late", is not the registry's to deny)
        try:
            row = self.stands[u["paper"]].get(u["rel"]) if self.stood(u) else None
        except OSError:
            return False  # the ledger or files did not answer: the walk's own check says so
        if row is None:
            return False  # its scan is to be made again (a rescan reason's read does that), or it has no row
        key = key_of(u)
        seen = self.gone_seen.get(key)
        if seen is None or seen[0] is not row:  # asked again only when its row is another (the ledger's fold keeps a row's identity)
            if self.gone_spent >= GONE_PASS_SECS:
                return False  # not asked this pass, nor kept: its process says "not due" at the cost of GONE_PASS_SECS, or the next pass asks
            began = time.monotonic()
            try:
                seen = self.gone_seen[key] = (row, fix_reread_gone(row))
            except Exception as e:  # fa.fix_reason shares a global with the brief threads: a raise leaves the unit to its process
                log(f"read {u['rel']}: still due not checked ({type(e).__name__}: {str(e)[:80]})")
                seen = self.gone_seen[key] = (row, False)
            self.gone_spent += time.monotonic() - began
            if self.gone_spent >= GONE_PASS_SECS:
                log(f"stale-plan checks: {self.gone_spent:.0f} s of this pass spent asking fa.fix_reason of rows read since the plan "
                    f"(a start that ends \"not due\" costs a slot ~{GONE_PASS_SECS:.0f} s); the rest of the pass starts and reaps, "
                    f"the rows not asked yet are left to their own process or the next pass")
        return seen[1]

    def reserve_held(self, v):
        """Whether the VLM-fill slot reserve refuses unit `v` now. It gives way once a walk left slots empty: the reads
        it kept them for could not start (12-05: 1-2 of 8 slots empty for 70 minutes, 37,448 units refused)."""
        return bool(self.idle_relax < 1 and self.reserve and self.ceiling_left <= self.reserve and key_of(v) not in self.fill_keys
                    and not solution_unit(v))

    def log_walk_bounds(self):
        if not self.skip_walk:
            if len(self.full_held) != self.spool_held[0] and (time.monotonic() - self.spool_held[1] >= 60 or len(self.full_held) // 10 != self.spool_held[0] // 10):
                self.spool_held[:] = [len(self.full_held), time.monotonic()]
                if self.full_held:
                    log(f"spool full: {len(self.full_held)} reads that ended deferred for it held until it is below its cap "
                        f"({len(self.queued)} asks spooled, CT_VLM_SPOOL_MAX {vlm_spool_max()}); reads with spooled asks go on")
            if self.reserve_hit and not self.reserve_bound:
                log(f"slot reserve: {self.reserve} of {mem_gate.unit_ceiling()} unit slots held for VLM-asking reads "
                    f"({len(self.queued)} asks spooled, target {vlm_feed_target()}); other starts wait")
            self.reserve_bound = self.reserve_hit
            if self.cpu_capped and not self.cpu_cap_bound:
                log(f"cpu-only cap: {self.cpu_live} stale scans/answer-linked rereads running of {self.cpu_cap} allowed "
                    f"while {len(self.queued)} asks spooled (target {vlm_feed_target()}); the rest wait for VLM-asking reads")
            self.cpu_cap_bound = self.cpu_capped
            if self.non_times_capped and not self.non_times_bound[0]:
                log(f"non-Times cap: {self.non_times_live} FT/other-paper scans and reads running of "
                    f"{NON_TIMES_BESIDE_TIMES} allowed (CT_NON_TIMES_BESIDE_TIMES) while Times work is due; "
                    f"the rest of the {mem_gate.unit_ceiling()} slots are for it")
            self.non_times_bound[0] = self.non_times_capped
            if self.fix_capped_n and not self.fix_cap_logged[0]:
                log(f"fix share: {self.fix_live} fix rereads running of {self.fix_quota} slots their reasons' yield earns "
                    f"({self.fix_split.explore} to measure {len(self.fix_split.need)} new reasons, {sum(self.fix_split.slots.values())} "
                    f"for {len(self.fix_split.slots)} reasons that write at least what never-read does, "
                    f"{CLASS_YIELD.rates()[1]:.2f} a unit-hour); never-read reads take the rest")
            self.fix_cap_logged[0] = bool(self.fix_capped_n)
            if self.corrections_n and not self.corrections_logged[0]:
                log(f"corrections: {self.corrections_live} rereads that only correct held puzzles running of {CORRECTION_SLOTS} slot for them all "
                    f"while work that adds new puzzles waits; the rest of the {mem_gate.unit_ceiling()} slots are for it")
            self.corrections_logged[0] = bool(self.corrections_n)
            waits = tuple(sorted(self.value_waits))
            if waits and waits != self.value_logged[0]:
                for reason, group in waits[:3]:
                    log(f"pays too little here: {self.value_waits[(reason, group)]} rereads of '{reason[:70]}' at {group} wait for never-read pages "
                        f"({UNIT_VALUE.say(reason, group, NEW_WORK)}); they start once a walk would leave slots empty")
            self.value_logged[0] = waits or None
            # Every reason held (not the first only: 12-03 'never read (Gale fetch)' hid 'never read' for an hour).
            reason_hit = tuple(sorted(set(self.reason_capped))) or None
            if reason_hit and reason_hit != self.reason_cap_logged[0]:
                for running, reason in reason_hit:
                    log(f"reason cap: {running} running of '{reason[:60]}' (cap {self.cap_for(reason)}); other work starts")
            self.reason_cap_logged[0] = reason_hit
            self.log_idle_slots()

    def log_idle_slots(self):
        """One line each time a walk leaves unit slots empty (ceiling slots left, no start this pass) while gates
        refused units, naming the gates and how many units each refused; again when the set of gates changes or
        every 10 minutes. Without it the once-per-change gate lines hid why 4 of 8 slots stayed empty."""
        # A reason cap holds a reason back only so OTHER work starts; a pass that left slots empty with the
        # cap among its refusals proves nothing else could start (some gate others_wait cannot see held it),
        # so the next pass lets the capped reason take the empty slots. 12-03: after gate_refuses landed, 4 of 8
        # slots still sat empty with 13,900 never-read units refused by the reason cap.
        # The same for the non-Times cap (Times work that cannot start keeps no slots) and then the fix share
        # (idle_relax_level); idle_walked is the level this walk ran at, which its idle_key must name.
        self.idle_walked = self.idle_relax
        self.idle_relax = idle_relax_level(self.idle_relax, self.begun_now, self.ceiling_left, self.gate_hits)
        self.reason_cap_idle = self.idle_relax >= 1
        if self.begun_now or self.ceiling_left <= 0 or not self.gate_hits:
            self.idle_slots_logged[0] = None
            return
        names = tuple(sorted(self.gate_hits))
        last = self.idle_slots_logged[0]
        if last is None or last[0] != names or time.monotonic() - last[1] >= 600:
            self.idle_slots_logged[0] = (names, time.monotonic())
            log(f"idle slots: {self.ceiling_left} of {mem_gate.unit_ceiling()} unit slots empty, nothing started this pass; "
                "units refused by " + ", ".join(f"{n} ({self.gate_hits[n]})" for n in names))

    def log_bounds(self):
        if self.held_back and not self.memory_bound:
            self.memory_bound = True
            log(f"memory-bound: {((mem_gate_reader or mem_gate.available)() or 0) >> 20} MB available, floor {mem_gate.FLOOR >> 20} MB, "
                f"memory pressure {mem_gate.pressure()} (max {mem_gate.psi_max()}), "
                f"{self.charged >> 20} MB charged to {self.begun_now} begun this pass; a unit costs "
                + ", ".join(f"{k} {v >> 20} MB" for k, v in sorted((self.costs or {}).items()))
                + f" (else {mem_gate.UNIT >> 20} MB); no unit starts until a later pass finds room "
                f"({len(self.running) + len(self.adopted)} running are left alone)")
        if self.desk_held and not self.desk_mem_bound:
            log(f"desktop-memory-bound: {self.desk_mem[1]} MB free there {time.time() - self.desk_mem[0]:.0f}s ago, "
                f"{desktop_sessions(self.desk_mem[0], self.opened, self.closed)} session(s) opened since and still open "
                f"at {DESKTOP_SESSION_MB} MB each, "
                f"floor {DESKTOP_FLOOR_MB} MB; only fetches start until it has room "
                f"({len(self.running) + len(self.adopted)} running are left alone)")
        self.desk_mem_bound = self.desk_held
        down = self.vlm_deferred - self.cap_deferred  # the reads that wait for the VLM itself
        if self.walked:
            self.vlm_pending[0] = down
        if down and (self.vlm_logged[0] is None or time.monotonic() - self.vlm_logged[0] >= 600):
            self.vlm_logged[:] = [time.monotonic(), down]
            log(f"VLM down ({vlm_reader.cause() or 'unreachable'}): {down} scans deferred; their reads start once it answers, "
                f"scans, fetches and reads that do not ask it go on ({len(self.running) + len(self.adopted)} running)")
        if self.cap_deferred and time.monotonic() - self.cap_logged >= 600:
            self.cap_logged = time.monotonic()
            log(f"VLM ask list full, the VLM is up: {self.cap_deferred} reads that may ask it wait until its {len(self.queued)} spooled asks "
                f"drain below the cap of {vlm_spool_max()}; reads that ask it nothing go on ({len(self.running) + len(self.adopted)} running)")
        if self.cpu_held and not self.cpu_bound:
            self.cpu_bound = True
            log(f"cpu-bound: load over {mem_gate.LOAD_PER_CORE:g} per core; only units the desktop reads start until it falls "
                f"({len(self.running) + len(self.adopted)} running are left alone)")
        if self.idle_held and not self.idle_bound:
            idle = (idle_gate_reader or mem_gate.idle_cores)()
            log(f"idle-bound: {idle if idle is None else round(idle, 1)} idle core(s), {self.local_now} local unit(s) "
                f"begun this pass; no unit that works on this host's CPU (local_cpu) starts until a core "
                f"is idle, those waiting on the desktop or the network go on "
                f"({sum(local_cpu(v) for _, (v, _) in self.units_running())} local running are left alone)")
        self.idle_bound = self.idle_held


class _RankPicker:
    """Which units start, in what order: the queue by rank, the urgent ones first, the GPU-fill reads, and
    the walk that starts what the slots and gates leave room for."""

    #: Whether the last look found the VLM down (vlm_waits).
    vlm_off = False
    #: Of the reads vlm_deferred counts, those held for the spool's cap (the VLM is up and answering; its ask list is full).
    cap_deferred = 0
    #: feed_scans' state (a pass's): the pages never-read reads wait on, the never-read slots they may fill (None: the scan
    #: share holds every scan), the feeder and other scans running, the scan share; set_caps' count of running scout units.
    feeders, feeder_cap, feeders_live, plain_live, scan_base, scout_live = frozenset(), None, 0, 0, 0, 0
    waited, waited_live = frozenset(), 0

    def vlm_waits(self, u):
        """Whether read `u` waits for the VLM: it needs it (needs_vlm,
        or it ended deferred for it) and it is down."""
        if u["kind"] == "read" and key_of(u) in self.full_wait and key_of(u) not in self.spool_wait:
            # Ended deferred for a full spool with no ask spooled (any paper, needs_vlm or not): its
            # OCR would be redone for nothing. A read with spooled asks is in spool_wait and never held here.
            if key_of(u) not in self.full_free:
                self.full_held.add(key_of(u))
                return True  # not again until the spool has room for it
            self.full_wait.pop(key_of(u), None)
        if u["kind"] != "read" or not (key_of(u) in self.vlm_held or needs_vlm(u)):
            return False
        if self.spool_cap_hit and key_of(u) not in self.spool_wait and key_of(u) not in self.full_wait and not solution_unit(u) \
                and not asks_nothing(u):
            # The spool is at its cap: a fresh read that may ask would OCR its pages (~25 CPU-s),
            # be refused ("VLM spool full") and start again once held, churning while the drainer
            # works. It waits here, free, until the spool is below its cap. A read that asks nothing (asks_nothing: answers only, or
            # its reason's last reads asked nothing new) has no ask to refuse, and the VLM-down branch below lets it start too:
            # 12-16, the reason that filed most per job-hour (31 new in 4 h, 7 asks in 54 reads) stood held with the rest.
            self.full_held.add(key_of(u))
            self.cap_held.add(key_of(u))
            return True
        if key_of(u) in self.spool_wait:
            if any(vlm_reader.pending(k) for k in self.spool_wait[key_of(u)]):
                return True
            del self.spool_wait[key_of(u)]  # answered: its asks hit the cache now
            # ... and it starts at once: the backoff spares OCR redone for asks still unanswered, and
            # 10-24 held reads whose asks an idle drainer answered in seconds for 120 s+ (the GPU at 0%).
            self.defer_until.pop(key_of(u), None)
        elif self.defer_until.get(key_of(u), 0) > time.monotonic():
            return True  # deferred again and again for its asks: backed off (DEFER_BACKOFF)
        if not self.vlm_now:
            self.vlm_now.append(time.monotonic() - self.vlm_lost_at[0] >= VLM_RECHECK and vlm_up())
            self.vlm_off = not self.vlm_now[0]
            if self.vlm_now[0] and (self.vlm_held or self.vlm_wet):
                log(f"VLM back: {len(self.vlm_held)} read(s) deferred for it start again"
                    + (f", {len(self.vlm_wet)} kind(s) of read held for its asks" if self.vlm_wet else ""))
                self.vlm_held.clear()
                self.vlm_wet.clear()
            if self.vlm_now[0]:
                self.vlm_logged[0] = None
        # A paper and reason whose read ended deferred for the VLM while it was down are held with it, even though their
        # last reads asked nothing new (asks_nothing): 12-09, 40 such reads did 30-700 s of OCR each, met the VLM held
        # by a chat model and were thrown away. Cleared with vlm_held when the VLM is back.
        return not self.vlm_now[0] and (key_of(u) in self.vlm_held or ask_yield_key(u) in self.vlm_wet or not asks_nothing(u))

    def load_queue(self):
        self.vlm_deferred = self.cap_deferred = 0
        # The whole-corpus re-reads (fa.BLANKET) wait until nothing more
        # urgent is left to start, in any pool: new and fixed work first
        # (a read waiting for the VLM holds none back).
        lists = (self.first, self.fresh_scans, self.fresh_reads, self.scans, self.reads, self.fetches)
        sig = tuple((id(l), len(l)) for l in lists)
        self.times_papers = newest_first_papers()
        if self.queue_memo[0] != sig:
            scans_q, reads_q = fresh_turns(self.fresh_scans, self.scans), fresh_turns(self.fresh_reads, self.reads)
            q = self.first + scans_q + reads_q + self.fetches
            self.qkeys, self.qslots, self.last_of = [key_of(u) for u in q], [slot_of(u) for u in q], {}
            for i, sl in enumerate(self.qslots):
                self.last_of[sl] = i
            body = scans_q + reads_q
            cands = [(u, key_of(u), slot_of(u)) for u in body
                     if (u["rank"] < fa.BLANKET or newest_first(u)) and self.pools.get(slot_of(u))]
            first_at = {}  # each urgent candidate's key: its first index in cands
            for i, (_, k, _) in enumerate(cands):
                first_at.setdefault(k, i)
            read_cands = [(v, key_of(v)) for v in reads_q if slot_of(v) == "read"]
            self.queue_memo[:] = [sig, q, self.qkeys, self.qslots, self.last_of, cands,
                             read_cands, lists,  # lists held: no id reused
                             frozenset(first_at), first_at,
                             # A whole-corpus re-read (fa.BLANKET) waits behind the Listener's due reads anyway, so it
                             # is not "other work due": 10-24 five held FT/Guardian --reread units kept the pool at 8
                             # of 24 slots while it, in turn, held them (load 8, one File in 25 min).
                             frozenset(k for u, k, sl in zip(q, self.qkeys, self.qslots) if sl != "listener" and not sl.startswith("fetch ")
                                       and (u["rank"] < fa.BLANKET or newest_first(u))),
                             frozenset(k for k, sl in zip(self.qkeys, self.qslots) if sl == "listener"),
                             {k: u.get("reason") for u, k, sl in zip(q, self.qkeys, self.qslots) if sl in ("read", "scan")
                              and u["paper"] in self.times_papers and not is_fix_reread(u) and reads_class(u) != "fix"
                              and not stale_rescan(u)},
                             # The reads that can supply missing answers (gpu_fill's `prefer`), in the queue's order.
                             [(v, k) for v, k in read_cands if solution_unit(v)]]
        (_, self.queue, self.qkeys, self.qslots, self.last_of, self.urgent_cands, self.read_cands, _, self.urgent_keys, self.urgent_first,
         self.other_keys, self.listener_keys, self.times_reasons, self.supply_cands) = self.queue_memo

    def find_urgent(self):
        # Whether an untried urgent unit is not waiting for the VLM. The untried keys come from one set
        # difference (stored hashes, C speed), not a key built and looked up per candidate each pass
        # (~half the loop's CPU while all are tried); the walk then starts at the first untried one, so
        # vlm_waits is asked of the same units in the same order as a walk of them all.
        untried_urgent = self.urgent_keys - self.tried
        self.urgent = bool(untried_urgent) and any(
            k not in self.tried and not self.vlm_waits(u)
            for u, k, _ in itertools.islice(self.urgent_cands, min(map(self.urgent_first.__getitem__, untried_urgent)), None))

    def start_reads(self):
        # A pass with no free slot starts nothing; and once a gate holds
        # one unit back it holds every later one (begun_now only grows), so
        # the gates are read at most once a unit begun, not once a unit due.
        self.mem_read, self.cpu_read = {}, {}
        # Each ledger read once a pass, not once a queued scan: a scan unit
        # checks its row again before it scans (scan_unit's "current").
        self.stands = {}
        self.gone_spent = 0.0  # the seconds read_gone has spent this pass (GONE_PASS_SECS)
        self.stand_keys, self.cache_s = {}, os.fspath(self.cache)  # current_keys by paper, a pass's; the cache's str, not a Path to fspath each ask


    def stood(self, u):
        paper = fa.FILERS[u["paper"]]
        if u["paper"] not in self.stands:
            self.stands[u["paper"]] = ledger_retry(fa.standing, paper, self.cache)
        return fa.scan_stands(paper, u["rel"], self.cache_s, self.stands[u["paper"]], self.stand_keys, u.get("reason") in fa.HOST_REASONS)

    def stage_reads(self):
        self.scanning_by = rels_by_paper(self.scanning)  # kept in step as scans begin below

        # Whether a read waits on a scan; a partial, not a closure: no Python frame of its own.
        self.waits = functools.partial(read_waits, scanning=self.scanning_by, unscanned=self.unscanned,
                                  rescanned=rels_by_paper(self.rescanned))

    def begin_pick(self):
        # A fresh scan is never held for a backlog's reads (fed).
        self.firsts = {key_of(u) for u in self.first + self.fresh_scans}
        self.ready = []
        self.heads = {}  # rank: the scans the next full read pool at that rank needs, or None (not full)

        self.walked = self.may_start() and any(v > 0 for v in self.free.values())

    def ready_reads(self):
        # 10-30: a read whose reason is at its cap is not ready: the walk skips it while a scan waits, so
        # counting it held every scan back as "fed" for reads that could not start (load 8 on 28 threads).
        # 12-10: the same for every other gate the walk applies (gate_refuses: the fix share, the non-Times cap, the
        # slot reserve, the cpu-only cap): 12,791 never-read reads planned, 73 ready, and the fix rereads the share
        # refused ("units refused by fix share (37384)") still made a full pool that held every stale scan the
        # never-read Telegraph pages wait on (710 of 769 of the 1960s ones, none started since 12-09).
        return [v for v, k in self.read_cands if k not in self.tried and k not in self.busy and not self.waits(v) and not self.vlm_waits(v)
                and not self.gate_refuses(v)]

    def fed(self, u):
        """Whether scan `u` only feeds a backlog: the next full read pool
        of ready reads ranked as it or more urgent, in the queue's order,
        are there and none needs it. Then its desktop CPU (scans run above
        reads there) is the reads' instead. Worked out once a pass per
        rank: a pass asks it of every queued scan (~12k)."""
        if self.vlm_full:
            return False  # reads cannot start (vlm-bound), so no scan is held for their CPU
        if u.get("scout"):
            return False  # the sample page waiting on it decides which pages are read next (first_reads)
        if self.feeder_scan(u):
            return False  # never-read work while the never-read slots outnumber the ready reads (feed_scans)
        if u.get("fix"):
            # Paul 11-14: "Things you're fixing should be at the front of the queue". A fix scan (a kept fix
            # reread's "needs", only_evidence) is never held for the ready reads' CPU: rank 2, it was "fed" by
            # the pool of ready reads while rank-1 never-scanned scans (no full pool of reads) started, so 4,019
            # fix scans (37 SIDES_HEADED rereads) waited for hours.
            return False
        if not self.ready:
            self.ready.append(self.ready_reads())
        if u["rank"] not in self.heads:
            nxt = [v for v in self.ready[0] if v["rank"] <= u["rank"]][:self.pools["read"]]
            self.heads[u["rank"]] = ({(v["paper"], r) for v in nxt for r in v["needs"]}
                                if len(nxt) >= self.pools["read"] else None)
        needed = self.heads[u["rank"]]
        return needed is not None and (u["paper"], u["rel"]) not in needed

    def fill_scan(self, u):
        """The queued scan read `u` waits on (its own, not yet done), or None."""
        if (u["paper"], u["rel"]) not in self.unscanned:
            return None
        if self.scan_of_rel[0] is not self.scan_keys[2]:
            self.scan_of_rel[:] = [self.scan_keys[2], {(s["paper"], s["rel"]): s for us in self.scan_keys[2] for s in us}]
        return self.scan_of_rel[1].get((u["paper"], u["rel"]))

    def rereads_room(self):
        """The free read slots left once the solution reads ready to start (supply_cands: not tried, running, waiting on a scan
        or held for the VLM) have each one: how many fill picks that are rereads supplying no missing answers may start now
        (gpu_fill's rereads_room). Worked out once a pass, counting no further than the slots."""
        slots = min(self.free.get("read", 0), max(0, self.ceiling_left))
        return slots - self.solutions_ready(slots)

    def feed_gpu(self):
        # An idle GPU is a bug: with the VLM stage short of asks, other papers' never-read reads (which
        # ask the VLM) go ahead of the CT_NEWEST_FIRST papers' OCR-only rereads (gpu_fill).
        fills_running = sum(1 for _, (v, _at) in self.units_running() if fills_gpu(v))
        self.fill = gpu_fill(self.read_cands, self.tried, self.busy, self.waits, self.vlm_waits, len(self.queued), self.vlm_full or self.spool_cap_hit,
                        fills_running,
                        # Paul 10-21: "you should also be letting things through which use gpu so it doesn't sit
                        # idle". Fills run up to CT_VLM_FEED_READS at once (each spends minutes on OCR before
                        # its first ask), never past the free read slots; Times work still starts first.
                        min(vlm_feed_reads(), fills_running + self.free.get("read", 0)),
                        self.fill_scan, self.scanning,
                        # Paul 10-23: no fill read ready, GPU 0%: the scans they wait on start, a few at once.
                        min(vlm_feed_scans(), max(1, mem_gate.unit_ceiling() // 3)),
                        vlm_feed_ahead(), vlm_fill_asks(), self.supply_cands, self.rereads_room()
                        ) if (self.free.get("read", 0) > 0 and self.may_start() and not self.yielding and not self.starved) else []
        self.fill_keys = {key_of(u) for u in self.fill}
        fill_scans = sum(1 for u in self.fill if u["kind"] == "scan")
        if fill_scans and self.free.get("scan", 0) < fill_scans and self.ceiling_left > 0:
            # The scan share held scans for reads, but no fill read can start until these end.
            self.free["scan"] = min(fill_scans, self.ceiling_left)
            if fill_scans != self.fill_scan_logged[0]:
                log(f"vlm feed: no VLM-asking read ready ({len(self.queued)} asks spooled, target {vlm_feed_target()}); "
                    f"{fill_scans} scan(s) they wait on start ahead of the queue")
        self.fill_scan_logged[0] = fill_scans

    def pool_before_fills(self):
        """Work out fed()'s pool now when fills start ahead of the queue. After set_caps: ready_reads asks this pass's gates
        (12-10 05:27: asked before the first set_caps, no never_live yet, and the queue died on its start)."""
        if self.fill and self.free.get("scan", 0) > 0 and not self.vlm_full:
            # The fill reads start ahead of the queue: the pool fed() asks about is the one before they begin,
            # else a scan no read waits on is "not fed" the moment they take the last read slot and starts
            # ahead of them (the queue lists scans first).
            self.ready.append(self.ready_reads())

    def fill_bypass(self, u):
        """Whether unit `u` passes the reason cap: its reason's measured yield is at least the never-read class's
        (fill_may_pass_cap; once a pass per reason), or it is a gpu_fill pick of a reason not measured yet. The cap
        keeps one slow reason from taking every slot; a reason that files more per unit-hour than the rest is what
        the slots are for. 12-03 17:00-23:00 UTC: Jumbo pages took 35 of 71 unit-hours at ~1.2 new files each while
        the dailies' 'never read' (3.4-5.7) sat at its cap of 3-5: the slots its cap left empty then let every
        capped reason through (reason_cap_idle), the Jumbo pages first."""
        fill = key_of(u) in self.fill_keys
        if not fill and u["kind"] != "read":
            return False
        reason = u.get("reason") or ""
        if (reason, fill) not in self.fill_pass:
            self.fill_pass[reason, fill] = CLASS_YIELD.passes_cap(reason, unmeasured=fill)
        return self.fill_pass[reason, fill]

    def others_wait(self, reason):
        if self.reason_cap_idle:
            return False  # the last pass left slots empty under the cap: nothing else could start
        if reason not in self.reason_other:
            self.reason_other[reason] = other_reason_waits(
                reason, zip(self.queue, self.qkeys, self.qslots), self.tried, self.free,
                self.gate_refuses)
        return self.reason_other[reason]

    def gate_refuses(self, v):
        """Whether another gate of the walk would refuse unit `v` now, whatever its reason: the non-Times cap,
        the fix share, the VLM-fill slot reserve, the cpu-only cap, or its own reason's cap. The per-reason cap
        holds a reason back only for other work that can START. 12-03 13:05 UTC: 2 of 8 slots ran the 13,534
        'never read' units (cap 2) while the only other units queued were Times fix rereads the fix share
        refused (and Gale-fetch ones at their own cap): the cap counted them as waiting work, the fix share
        held them, and 4 slots stayed empty for an hour. A held-back class that cannot start holds nothing."""
        if self.trial_pass(v):
            return False
        if self.non_times_gate(v):
            return True
        if self.scout_held(v):
            return True
        if self.fix_held(v):
            return True
        if self.reserve_held(v):
            return True
        if (self.cpu_cap is not None and self.cpu_live >= self.cpu_cap and cpu_only_unit(v) and key_of(v) not in self.fill_keys
                and not self.feeder_scan(v) and not (self.listener_wide and slot_of(v) == "listener")):
            return True
        if (self.reason_cap and v.get("reason") and not self.fill_bypass(v)
                and self.reason_live.get(v["reason"], 0) >= self.cap_for(v["reason"])):
            return True
        return False

    def fix_due(self):
        """{reason: fix rereads queued} (the queue as last made, once for each queue): the reasons fix_split shares the fix
        slots among. A solution read and a reread that corrects answers are no part of the fix share (fix_held), nor is a
        whole-corpus re-read behind more urgent work."""
        if self.fix_due_memo[0] is not self.queue:
            mine = {key_of(u): u.get("reason") or "" for u in self.queue
                    if u["kind"] == "read" and reads_class(u) == "fix" and (u.get("reason") or "") not in CORRECTS_HELD
                    and (u["rank"] < fa.BLANKET or newest_first(u)) and not solution_unit(u)}
            self.fix_due_memo[:] = [self.queue, collections.Counter(mine.values()), mine]
        # Not the reads this run began (tried: running, finished or deferred ones stay in the queue until the next plan): 12-16, 4 of 7 slots
        # stood awarded to a reason of 27 queued reads that had none left to start, and the reasons behind it were awarded none.
        left = collections.Counter(self.fix_due_memo[1])
        for k in self.tried:
            if k in self.fix_due_memo[2]:
                left[self.fix_due_memo[2][k]] -= 1
        for reason, n in self.fix_live_by.items():  # the running ones count toward what a reason may hold
            left[reason] += n if reason in self.fix_due_memo[1] else 0
        self.fix_left = +left
        return self.fix_left

    def new_reads_wait(self):
        """Whether a never-read (not fix) read is queued, untried and with room in its pool (computed once a
        pass). The non-Times cap does not count: it gives way to never-read reads once the fix rereads hold
        their share (start loop), so counting it here kept the share from ever capping (12-02: times_due
        stayed true on ~100 non-fix Times units, 6 of 8 slots ground Times fix rereads while 11,000
        never-read Telegraph reads got 2)."""
        if self.reads_wait is None:
            self.reads_wait = any(
                reads_class(v) == "new" and k not in self.tried and k not in self.busy and self.free.get(slot, 0) > 0
                and (v["rank"] < fa.BLANKET or newest_first(v))
                for v, k, slot in zip(self.queue, self.qkeys, self.qslots))
        return self.reads_wait

    def never_read_waits(self):
        """Whether a never-read read (NEW_WORK) is queued, untried and with room in its pool (computed once a pass)."""
        if self.never_waits is None:
            self.never_waits = any(
                never_read_unit(v) and k not in self.tried and k not in self.busy and self.free.get(slot, 0) > 0
                and (v["rank"] < fa.BLANKET or newest_first(v))
                for v, k, slot in zip(self.queue, self.qkeys, self.qslots))
        return self.never_waits

    def idle_key(self, gates, relax=None):
        """What a walk of the queue (~12k units) that begins nothing
        depends on: the plan, the units running and tried, the gates it
        read (`gates`: the (mem, cpu, idle) readings by their arguments),
        and the IDLE_WALK slot of time (a ledger another process moved,
        the VLM back, a desktop session aged out: noticed within
        IDLE_WALK seconds)."""
        return (self.planned, self.plan_done, self.fresh_at, len(self.queue), len(self.first), len(self.tried), len(self.scanned), len(self.scan_failed),
                sum(self.losses.values()), len(self.vlm_held), len(self.spool_wait), len(self.full_wait), self.spool_cap_hit, self.vlm_full, tuple(self.running), tuple(self.adopted), tuple(sorted(self.free.items())),
                len(self.stopped), self.urgent, tuple(self.fill_keys), bool(self.starved), bool(self.yielding), self.desk_mem, len(self.opened), len(self.closed),
                int(time.monotonic() // IDLE_WALK), self.idle_relax if relax is None else relax, gates)

    def gates_again(self, gates):
        """The gates the last idle walk read, read again with the same
        arguments: once each, as that walk did."""
        mem, cpu, idle = gates
        return (tuple((k, mem_gate.room(k[0], mem_gate_reader, unit=k[1])) for k, _ in mem),
                tuple((k, mem_gate.cpu_room(k, cpu_gate_reader)) for k, _ in cpu),
                tuple((k, mem_gate.idle_room(k, idle_gate_reader)) for k, _ in idle))

    def skip_idle_walk(self):
        # A pass the last idle one's state and gates stand for would begin
        # nothing again: its outcome stands, the walk is skipped. The state
        # is compared first: the gates are read only when it matches.
        self.skip_walk = (self.walked and self.idle_walk[0] is not None and self.idle_key(self.idle_walk[0][-1]) == self.idle_walk[0]
                     and self.gates_again(self.idle_walk[0][-1]) == self.idle_walk[0][-1])
        if self.skip_walk:
            self.held_back, self.desk_held, self.cpu_held, self.idle_held, self.vlm_deferred, self.cap_deferred = self.idle_walk[1]

    def cap_for(self, reason):
        """The most units of `reason` at once while other work waits: low_yield_cap of what its yield earns."""
        caps = self.yield_caps  # worked out once a pass
        if reason not in caps:
            caps[reason] = CLASS_YIELD.cap_of(reason, self.reason_cap)
        return low_yield_cap(reason, caps[reason], self.vlm_busy())

    def walk(self):
        # The walk ends past the last unit of any pool with a free slot: no later unit can start.
        reach = max((self.last_of.get(sl, -1) for sl, v in self.free.items() if v > 0), default=-1)
        may_start, free, tried = self.may_start, self.free, self.tried  # the walk's hot lines (same objects all pass)
        order = (itertools.chain(((v, key_of(v), slot_of(v)) for v in self.fill), zip(self.queue, self.qkeys, self.qslots))
                 if reach >= 0 and not self.skip_walk else ())
        if reach >= 0 and not self.skip_walk and all(free.get(sl, 0) > 0 and self.last_of.get(sl, -1) >= 0 for sl in LOCAL_POOLS):
            order = share_local(list(order), {sl: self.pools[sl] - free[sl] for sl in LOCAL_POOLS}, tried)
        for i, (u, ukey, uslot) in enumerate(order, -len(self.fill)):
            if u is None:
                continue
            if i > reach or self.media.held():
                break  # (the media share noted down this pass: nothing more starts until it answers)
            if not may_start() or free[uslot] <= 0 or ukey in tried:
                continue
            if self.overruns and overrun_key(u) in self.overruns:
                wait = overrun_hold(self.overruns[overrun_key(u)], time.time(), code=unit_code_key(u))
                if wait > 0:
                    # Not this run: `tried` also keeps it out of the VLM feed's picks (gpu_fill).
                    self.tried.add(ukey)
                    log(f"overrun hold: {u['kind']} {u['rel']} was killed at its limit {self.overruns[overrun_key(u)][0]} time(s); "
                        f"not started again for {wait / 3600:.1f} h ({u.get('reason') or 'no reason'})")
                    continue
            if laptop_hold.held(u):  # on the laptop's list (tools/laptop_ocr.py): not started here until the hold's expiry
                self.tried.add(ukey)
                continue
            trial = self.trial_pass(u)  # a trial read passes the class caps below (the memory, load and VLM gates still hold it)
            if not trial and self.non_times_gate(u):
                # Times first: the slots left are for its scans and reads. A never-read read of another paper
                # passes once the fix rereads (the Times' included) hold the share their yield earns: the
                # slots past that share are the never-read reads', whichever paper. A fix reread of another paper
                # passes while the share has room and holds it not (fix_share_open): the share is measured by yield.
                self.non_times_capped = True
                self.gate_hits["non-Times cap"] = self.gate_hits.get("non-Times cap", 0) + 1
                continue
            if self.scout_held(u):
                self.gate_hits["scout cap"] = self.gate_hits.get("scout cap", 0) + 1
                continue
            if self.scan_share_held(u, ukey):
                self.gate_hits["scan share"] = self.gate_hits.get("scan share", 0) + 1
                continue
            if self.scan_unyielding(u) and ukey not in self.fill_keys and ukey not in self.firsts:
                # Its paper-decade's scans bring fewer new files per unit-hour than the rereads waiting (12-04:
                # long FT scans found no puzzle while reads waited); one scan keeps measuring it.
                self.gate_hits["scan yield"] = self.gate_hits.get("scan yield", 0) + 1
                continue
            # (Fill picks too: a GPU-fill fix reread starts only inside the share, or as the one exploring read.)
            if not trial and self.fix_held(u):
                self.fix_capped_n += 1  # the fix rereads hold their share of slots by yield; never-read reads start
                self.gate_hits["fix share"] = self.gate_hits.get("fix share", 0) + 1
                continue
            if not trial and self.slot_owed(u):
                self.gate_hits["fix slots owed"] = self.gate_hits.get("fix slots owed", 0) + 1
                continue
            if not trial and not uslot.startswith("fetch ") and self.reserve_held(u):
                self.reserve_hit = True  # the last slots are for reads that ask the VLM
                self.gate_hits["slot reserve"] = self.gate_hits.get("slot reserve", 0) + 1
                continue
            if (not trial and self.cpu_cap is not None and self.cpu_live >= self.cpu_cap and cpu_only_unit(u) and ukey not in self.fill_keys
                    and not self.feeder_scan(u) and not (self.listener_wide and uslot == "listener")):  # no VLM-asking read is due to keep slots for
                self.cpu_capped = True  # the GPU is underfed: the rest of the ceiling is for reads that ask the VLM
                self.gate_hits["cpu-only cap"] = self.gate_hits.get("cpu-only cap", 0) + 1
                continue
            if (not trial and self.reason_cap and u["kind"] != "fetch" and u.get("reason") and not solution_unit(u) and not again_first(u) and not self.fill_bypass(u)
                    and self.reason_live.get(u["reason"], 0) >= self.cap_for(u["reason"]) and self.others_wait(u["reason"])):
                self.reason_capped.append((self.reason_live.get(u["reason"], 0), u["reason"]))
                self.gate_hits["reason cap"] = self.gate_hits.get("reason cap", 0) + 1
                continue  # waits (not dropped): other work starts first
            if self.urgent and u["kind"] != "fetch" and u["rank"] >= fa.BLANKET and not newest_first(u):
                continue
            # Held before its ledger row is checked: stood() stats the
            # edition's files, and a held scan is asked again every pass.
            if u["kind"] == "scan" and ukey not in self.firsts and ukey not in self.fill_keys and self.fed(u) and not newest_first(u):
                continue
            try:
                stands_now = u["kind"] == "scan" and u["paper"] in fa.FILERS and self.stood(u)
            except OSError as e:  # its ledger or files on the media share, which did not answer (10-20, 10-23)
                if transient_oserror(e):
                    continue  # 11-16: EAGAIN on the CIFS ledger outlasted its retries: skip this unit this pass, not the queue
                if not self.media.down(e):
                    raise
                break
            if stands_now:
                # Scanned since the plan was made (a kept plan, a read, another queue): its reads may go on.
                self.tried.add(ukey)
                self.scanned.add((u["paper"], u["rel"]))
                continue
            if u["kind"] == "read" and self.waits(u):
                if (u["paper"], u["rel"]) in self.unscanned and (u["paper"], u["rel"]) in self.scan_failed:
                    self.tried.add(ukey)
                continue
            if u["kind"] == "read" and self.read_gone(u):
                # Read or rescanned since the plan: no fix reason is due of its row now, so its process would only say "not due".
                self.tried.add(ukey)
                log(f"read {u['rel']}: no fix reason is due of its row now, not started ({(u.get('reason') or '')[:60]})")
                continue
            # A game stops the VLM: no read starts (nor a scan its desktop deferred) while it yields;
            # scans and fetches go on (CPU work).
            # Nor does a scan during a game beyond CT_GAME_SCAN_WORKERS running (the rest are shed).
            if self.starved or self.yielding:
                self.gate_hits["burn/desktop yield"] = self.gate_hits.get("burn/desktop yield", 0) + 1
            if self.starved or (self.yielding and (u["kind"] == "read" or ukey in self.yield_held
                                         or (u["kind"] == "scan" and (not self.yield_opt_in or (self.game and self.live_scans >= game_scans()))))):
                continue
            if self.vlm_waits(u):
                counted = ukey not in self.spool_wait and ukey not in self.full_wait and ukey not in self.defer_until  # a read for the drainer is no "VLM down"
                self.vlm_deferred += counted
                self.cap_deferred += counted and ukey in self.cap_held  # ... nor one held for the spool's cap: the VLM answers
                continue
            if self.vlm_full and u["kind"] == "read":
                self.gate_hits["vlm-bound"] = self.gate_hits.get("vlm-bound", 0) + 1
                continue
            if self.costs is None:
                self.costs = mem_gate.unit_costs({pid: slot_of(v) for pid, (v, _) in self.units_running()})
            cost = self.costs.get(uslot, mem_gate.UNIT)
            if not self.held_back and (self.charged, cost) not in self.mem_read:
                self.mem_read[self.charged, cost] = mem_gate.room(self.charged, mem_gate_reader, unit=cost)
            if self.held_back or not self.mem_read[self.charged, cost]:
                self.held_back = True
                self.gate_hits["memory"] = self.gate_hits.get("memory", 0) + 1
                continue
            if not load_gated(u):
                if self.desk_held or not desktop_room(self.desk_mem, self.opened, self.closed):
                    self.desk_held = True
                    continue
            if load_gated(u):
                if not self.cpu_held and self.begun_now not in self.cpu_read:
                    self.cpu_read[self.begun_now] = mem_gate.cpu_room(self.begun_now, cpu_gate_reader)
                if self.cpu_held or not self.cpu_read[self.begun_now]:
                    self.cpu_held = True
                    self.gate_hits["cpu load"] = self.gate_hits.get("cpu load", 0) + 1
                    continue
            local = local_cpu(u)
            if local:
                if not self.idle_held and self.local_now not in self.idle_read:
                    self.idle_read[self.local_now] = mem_gate.idle_room(self.local_now, idle_gate_reader)
                if self.idle_held or not self.idle_read[self.local_now]:
                    self.idle_held = True
                    self.gate_hits["idle cores"] = self.gate_hits.get("idle cores", 0) + 1
                    continue
            # Answers-linked rereads of one item go in one process: the setup is ~all of their cost.
            # (An edition of a batch that ended deferred is read alone from then on: one needing the VLM's
            # asks would end its whole batch again, the other editions unread.)
            began = self.start(u, [] if ukey in self.unbatched else batch_mates(
                u, self.read_cands, self.tried, self.busy | self.unbatched,
                lambda v: not self.waits(v) and not self.vlm_waits(v) and key_of(v) not in self.firsts))
            if not began and began is not PENDING:
                self.unscanned.add((u["paper"], u["rel"]))
                continue
            if ukey in self.fill_keys:
                log(f"vlm feed: start {ukey[0]} {ukey[1]} {ukey[2]} ({u.get('reason') or 'rank ' + str(u['rank'])}; "
                    f"{len(self.queued)} asks spooled, target {vlm_feed_target()})")
            # A unit whose brief is being made holds its slot and its gates' charges as if begun.
            self.local_now += local
            self.begun_now += 1
            self.live_scans += u["kind"] == "scan"
            self.cpu_live += cpu_only_unit(u)
            self.non_times_live += non_times_unit(u, self.times_papers)
            if trial:
                self.trial_live[u["trial"]] += 1
                self.trial_seen.pop(u["trial"], None)
            self.fix_live += reads_class(u) == "fix" and not trial
            if reads_class(u) == "fix" and not trial:
                self.fix_live_by[u.get("reason") or ""] += 1
            self.never_live += never_read_unit(u) and not trial
            self.corrections_live += self.corrections_only(u) and not trial
            self.scout_live += bool(u.get("scout"))
            if u["kind"] == "scan":
                self.waited_live += (u["paper"], u["rel"]) in self.waited
                if self.feeder_scan(u):
                    self.feeders_live += 1
                else:
                    self.plain_live += 1
            # A fix reason's first (measuring) reads take one slot past the share together: count each one
            # begun in this walk, else every new reason in one walk got its own (12-02: four 1930s Gale
            # Times first reads started in one walk at 23:58 UTC while the share held 1 slot).
            self.fix_exploring += reads_class(u) == "fix" and not trial and not CLASS_YIELD.first_reads_done(u)
            if self.reason_cap and u["kind"] != "fetch" and u.get("reason"):
                self.reason_live[u["reason"]] = self.reason_live.get(u["reason"], 0) + 1
            self.charged += cost
            if began is not PENDING and not load_gated(u):
                self.opened.append(time.time())
            self.free[uslot] -= 1
            if not uslot.startswith("fetch "):
                self.ceiling_left -= 1
                if self.ceiling_left <= 0:
                    self.free.update({sl: 0 for sl in self.free if not sl.startswith("fetch ")})
            if self.free[uslot] <= 0:
                reach = max((self.last_of.get(sl, -1) for sl, v in self.free.items() if v > 0), default=-1)
            if began is PENDING:
                continue
            if u["kind"] == "scan":
                self.scanning.add((u["paper"], u["rel"]))
                self.scanning_by.setdefault(u["paper"], set()).add(u["rel"])

    def remember_idle_walk(self):
        if self.walked and not self.skip_walk and not self.begun_now:
            self.idle_walk[:] = [self.idle_key((tuple(sorted(self.mem_read.items())), tuple(sorted(self.cpu_read.items())),
                                      tuple(sorted(self.idle_read.items()))), self.idle_walked),
                            (self.held_back, self.desk_held, self.cpu_held, self.idle_held, self.vlm_deferred, self.cap_deferred)]
        elif not self.skip_walk:
            self.idle_walk[:] = [None, None]


class _Dispatch(_Poller, _FetchPool, _Children, _SlotBalancer, _RankPicker):
    """One run of the queue: `run` loops the passes of the pieces above over this one state."""

    def __init__(self, papers, cache, puzzles, reread, seconds, workers, scan_workers, beside, read_seconds, scan_seconds, replan, fetch, trove_workers, handoff, resume, fetch_replan, upkeep, plan_reuse, watch):
        self.papers = papers
        self.cache = cache
        self.puzzles = puzzles
        self.reread = reread
        self.seconds = seconds
        self.beside = beside
        self.read_seconds = read_seconds
        self.scan_seconds = scan_seconds
        self.replan = replan
        self.fetch = fetch
        self.handoff = handoff
        self.resume = resume
        self.fetch_replan = fetch_replan
        self.stop = []
        signal.signal(signal.SIGTERM, lambda *_: self.stop.append(signal.SIGTERM))
        signal.signal(signal.SIGINT, lambda *_: self.stop.append(signal.SIGINT))
        # SIGHUP (or the watcher: origin/master's tools/ code moved) reloads: see reload_check.
        self.reload = []  # why a reload was asked, once
        self.reload_since = [None]  # when this run began to wind down for it
        self.reload_termed_at = [None]  # when the first TERM went at the end of the grace
        signal.signal(signal.SIGHUP, lambda *_: self.reload.append("SIGHUP"))
        # A re-exec blocks these across it (reexec); the handlers are in place now.
        signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGTERM, signal.SIGINT, signal.SIGHUP})
        self.code = watched_code(code_files(), self.papers)
        self.watcher = hot_reload.Watcher(TOOLS.parent, closure=queue_closure(self.papers)).start() if hot_reload.enabled() and watch else None
        self.begun = self.code_checked = time.monotonic()
        self.running = {}  # pid: (unit, started)
        self.tried = set()
        self.finished = {}
        self.scanned, self.scan_failed = set(), set()  # (paper, rel) of the scans that ended done, or failed, this run
        self.outcomes = {}
        self.losses = {}  # key_of(unit): times it ended lost (EXITS["lost"])
        self.overruns = overruns_load()  # overrun_key(unit): [kills at its limit, when last] (overrun_hold)
        self.overrun_pids = set()
        self.card_mark = {}  # key_of(read unit): its edition's card seconds when it first started (card_taken)
        self.value_waits = {}  # (reason, paper-decade): reads value_held refused this walk (logged when they change)
        self.value_logged = [None]
        self.new_asks = {}  # key_of(read unit): new VLM asks its deferred runs spooled so far (ask_yield_note)
        self.unbatched = set()  # keys of the editions of a batch that ended deferred: read alone from then on (batch_mates)
        # Paul 10-13: "If the vision model is down and you need it just go onto
        # the next scan and do it when it is back". The reads that ended deferred
        # for the VLM (EXITS["vlm"]), held with needs_vlm's while it is down.
        self.vlm_held = set()
        self.vlm_wet = set()  # ask_yield_key of the reads that ended deferred with the VLM down: all of that paper and reason wait with it (vlm_waits)
        self.answered_runs = {}  # {key_of(read): times in a row it ended deferred with its asks already answered}
        self.vlm_lost_at = [float("-inf")]  # when a read last ended deferred for it
        self.vlm_logged = [None, 0]  # (when the "VLM down" line was last logged, its count)
        self.cap_logged = -600.0  # when the "VLM ask list full" line was last logged (monotonic)
        self.vlm_pending = [0]  # the reads waiting for it at the last pass that could start units
        self.idle_walk = [None, None]  # (idle_key, (held flags, vlm_deferred)) of the last pass whose walk began nothing
        # The media share down (a unit's EXITS["media"], or this loop's own error on a media path):
        # no unit starts until it answers, and past CT_MEDIA_WAIT the run ends 1 (MediaGate).
        self.media = MediaGate()
        self.media_tries = {}  # key_of(unit): times it ended deferred for the share this run (MEDIA_TRIES)
        self.media_gone = []  # why the run gave up on the share
        self.beside = [Beside(argv) for argv in self.beside or ()]
        self.scans = self.reads = self.fetches = []
        # The editions just laid out (fresh), looked for every FRESH_POLL
        # seconds on this loop, not the planner's thread, and started first.
        self.fresh_scans = self.fresh_reads = []
        self.fresh_at = None
        self.first = []  # scan units of reads whose own scan was stale when they were to start (start)
        self.planned = None  # when the plan in force was begun
        self.plan_done = None  # when it was made
        self.planner = None  # (thread, its result box) making the next plan
        # The last plan is kept beside the hand-over, so a re-exec or the next
        # slice starts units from it at once while its own plan is made.
        self.plan_file = Path(f"{self.handoff or self.resume or f'/tmp/edition-queue-{os.getpid()}.json'}.plan")
        self.plan_key = [list(self.papers), str(self.cache), self.reread and self.reread.isoformat(), sorted(self.fetch), plan_version(self.code)]
        self.plan_at = None  # when the plan in force was made (wall clock), once one is kept
        plan_reuse = PLAN_REUSE if plan_reuse is None else plan_reuse
        self.planned_took = [0.0]  # seconds the last whole plan took (replan_after)
        if self.handoff or self.resume:
            kept, self.plan_at, kept_took = last_plan(self.plan_file, self.plan_key)
            other_code = False
            if not kept:
                kept, self.plan_at, kept_took = last_plan(self.plan_file, self.plan_key, loose=True)
                other_code = bool(kept)
            if kept:
                self.scans, self.reads, self.fetches = kept
                try:
                    doubt_listener_reads(self.reads, asked_doubted_pages())  # a plan kept by older code carries no stamp
                except (OSError, ValueError):
                    pass
                self.planned = time.monotonic()
                log(f"started from the last plan{' (made by other code: the whole plan follows)' if other_code else ''}: "
                    f"{len(self.scans)} scans, {len(self.reads)} reads, {len(self.fetches)} fetches")
                if not other_code and plan_whole(self.fetches, self.fetch, kept_took) and time.time() - self.plan_at < plan_reuse:
                    # Young enough to stand as made: the next whole plan comes when it
                    # would have without the re-exec (fresh() already looks for new
                    # editions every FRESH_POLL), and the image may re-exec again at once.
                    self.plan_done = self.planned
                    self.planned_took[0] = kept_took
                    log(f"the plan is {time.time() - self.plan_at:.0f}s old: kept, not made again now")
        self.queue = []  # the units of the last pass, started or not
        self.fix_due_memo = [None, collections.Counter(), {}]  # (queue, its fix_due, {key: reason} of those reads)
        self.fix_left = collections.Counter()  # fix_due net of the reads tried (what fix_split shared the slots of)
        self.owed = None  # the fix reason whose awarded slots stand unfilled (owed_reason), once a pass
        self.owed_rate, self.reason_rates = 0.0, {}  # its measured rate; every measured fix reason's, once a pass
        self.idle_seen = [None, True]  # when idle cores were last read (monotonic), and whether one was idle
        self.pool_width = scan_workers + workers

        self.upkept = [upkeep] if upkeep else []  # run, and emptied, before the first plan made here
        self.left = 0
        self.pools = {"scan": scan_workers, "read": workers, "trove": trove_workers, "listener": LISTENER_WORKERS,
                 **{f"fetch {src}": FETCHERS[src]["workers"] for src in self.fetch}}
        self.outages = dict.fromkeys(self.fetch, 0)
        self.memory_bound = self.cpu_bound = self.desktop_bound = self.desk_mem_bound = False  # logged once per slice
        self.idle_bound = False  # logged once each time the idle cores run out
        self.vlm_bound = False  # logged once each time the VLM-waiting cap is met
        self.drainer = []  # the VLM stage's threads, started with the first spooled ask
        self.drainer_stop = threading.Event()
        self.drainer_looped = threading.Event()  # set once the dispatch loop has looked at the spool (drainer_early)
        self.spool_wait = {}  # {key_of(read): its spooled asks' keys} of the reads deferred for the drainer
        self.full_wait = {}  # {key_of(read): None} of the reads deferred for a full spool, oldest first: released as the spool has room
        self.spool_held = [0, 0.0]  # reads the last log line said were held for a full spool, and when (once a minute, or per 10)
        self.defer_runs = {}  # {key_of(read): times in a row it ended deferred for the VLM's asks}
        self.defer_secs = {}  # {key_of(read): job seconds of its runs that ended deferred for the VLM, charged to the run that ends it}
        self.defer_until = {}  # {key_of(read): monotonic time before which it is not started again (DEFER_BACKOFF)}
        self.defer_file = Path(f"{self.handoff or self.resume}.defer") if self.handoff or self.resume else None  # kept across re-execs
        if self.defer_file:
            self.defer_runs, self.defer_until, self.defer_secs = last_defers(self.defer_file)
        self.solutions_ready_for, self.outranked_memo = {}, {}  # set_caps starts each pass with them empty (fix_yields)
        self.gone_seen = {}  # read key -> (the ledger row it was asked of, whether its read is gone), read_gone's
        self.gone_spent = 0.0  # start_reads zeroes it each pass
        self.stage_seen = [None, float("-inf")]  # the "vlm stage" line's last (spooled, waiting) and when
        self.reason_cap_logged = [None]  # (running, reason) last logged by the per-reason cap
        self.idle_slots_logged = [None]  # (gate names, when) of the last "idle slots" line
        self.idle_relax = self.idle_walked = 0  # idle_relax_level now, and the level the last walk ran at
        self.reason_cap_idle = False  # the last walk left slots empty with the reason cap refusing (others_wait)
        self.fix_cap_logged = [False]  # logged once each time the fix share holds fix rereads back
        self.corrections_logged = [False]  # logged once each time the correcting reads' joint slot holds more back
        self.trial_live, self.trial_cap, self.trial_seen, self.trial_tally = collections.Counter(), 1, {}, {}  # reason_trials: set_caps makes them each pass
        self.non_times_bound = [False]  # logged once each time the non-Times cap holds a start back
        self.cpu_cap_bound = False  # logged once each time the CPU-only cap holds a start back
        self.reserve_bound = False  # logged once each time the VLM-fill slot reserve holds a start back
        self.ceiling_bound = False  # logged once each time the unit-children ceiling is met
        self.scan_wide = False  # logged once each time the scan pool widens past its width or narrows back
        self.listener_wide = False  # logged once each time the Listener pool widens to the ceiling or narrows back
        self.times_first = [False]  # logged once each time the Times scans take the slots FT would
        self.scan_held = False  # logged once each time the scans are held to their share for the reads
        self.opened = []  # when this run started each unit that opens a desktop session (desktop_room), the last hour's
        self.closed = []  # (start, end) wall times of those units that ended, the last hour's (desktop_sessions)
        self.burn_bound = False  # logged once each time the burn starts starving
        self.stopped = set()  # fetch sources started no more this run
        self.adopted = {**(take_over(self.handoff) if self.handoff else {}), **(take_over(self.resume) if self.resume else {})}  # pid: (unit, started)
        if not titled():
            log("setproctitle is not installed: every unit's command line shows the queue's (pip install setproctitle)")
        for unit, _ in self.adopted.values():
            self.tried.add(key_of(unit))
            log(f"taken over: {unit['kind']} {unit['rel']}")

        # Opt-in (CT_YIELD_HOSTS set): when a game starts, no new unit starts, the running ones get
        # CT_YIELD_GRACE seconds to finish, then are TERMed (STOP_GRACE, then KILLed) and left deferred.
        self.yield_since = [None]  # when this yield began
        self.yield_termed = set()  # pids stopped for it
        self.yield_termed_at = [None]  # when the first TERM went
        self.yield_killed = [False]
        self.yield_held = set()  # scans that ended deferred (desktop busy) during a yield: not retried until it ends

        # A game also sheds the CPU work (Paul 10-17: WoW choppy, WSL2's VM competes as a whole, nice does not
        # help; a SIGSTOPped scan keeps its ~0.6 GB, and Windows paged at 3.8k/s): the scans beyond
        # CT_GAME_SCAN_WORKERS (3; the oldest keep running) are TERMed, then KILLed after STOP_GRACE, and end
        # deferred (a scan is ~200 s of work; yield_termed makes reap count it deferred, never a failure) to run
        # again once the game ends. No scan starts beyond that cap. Fetches (network) go on. The --beside filers
        # (a long batch, costly to lose) are SIGSTOPped instead, their --seconds clock stopped with them (resume
        # credits the time), and SIGCONTed when the game ends, on a TERM, or before a hand-over.
        self.shed = {}  # pid: when its TERM went
        self.owner_shed = {}  # pid: when its TERM went, units ended for the owner's return (end_for_owner)
        self.game_now = [False]

        # A game also wants the RAM the WSL VM holds: Linux's page cache stays in the VM (Windows sees it
        # as vmmemWSL) after the units end (Paul 10-18: "wow is slow ... you're not freeing your ram hog
        # thing"; Windows was down to 1 GB free, 7 GB after a drop). CT_GAME_DROP_CACHE, a shell command
        # (unset runs none), runs once the stopped units are gone (or their grace is over), then
        # every GAME_DROP_EVERY seconds while the game lasts, in the background.
        self.drop_at = [None, None]  # (when the game began, when the last drop ran)

        self.fetch_made = {}  # source: (when its plan was made, its units)
        # The queue's units with their key and slot, made once per plan (the lists' (id, len)
        # change with it), not per unit per pass: (signature, queue, keys, slots, last index of
        # each slot, (unit, key, slot) of the urgent candidates, (unit, key) of the read-slot reads, lists,
        # the urgent candidates' keys, {key: its first index among them}).
        self.queue_memo = [None] * 14
        self.scan_of_rel = [None, {}]  # the scan_keys lists, their scans by (paper, rel): gpu_fill's scan_of
        self.fill_scan_logged = [0]  # the fill scans last logged: logged again when their count changes
        self.scan_keys = [None, frozenset(), None]  # the lists' (id, len), their scans' (paper, rel), the lists

        self.spec = {"cache": str(self.cache), "puzzles": self.puzzles and str(self.puzzles), "reread": self.reread and self.reread.isoformat()}

        self.preparing = {}  # key: (when submitted, the future of prepare(unit)) of the reads being briefed
        self.briefers = ThreadPoolExecutor(PREPARERS, "brief")

        # A media error this loop does not catch itself ends dispatch; main waits for the share
        # and hands the running units to a new image through this (media_restart).
        _media_reexec[:] = [self.reexec, lambda: [pid for pid, _ in self.units_running()]]

        # The unit ceiling follows the Windows host's free RAM and CPU (mem_gate.ceiling_controller; opt-in by
        # env, hosts default from CT_YIELD_HOSTS and the VLM's /metrics); its probes run on a thread.
        self.ceiling_ctl = mem_gate.ceiling_controller(f"{vlm_reader.URLS[0]}/metrics" if vlm_reader.URLS else None)
        if self.ceiling_ctl:
            clamped = mem_gate.clamp_ceiling_start(running=sum(1 for u, _ in self.adopted.values() if u["kind"] != "fetch"))
            if clamped:
                log(clamped)
            log(f"ceiling controller on: host {self.ceiling_ctl.host}, metrics {self.ceiling_ctl.metrics}, every {self.ceiling_ctl.every} s")

        threading.Thread(target=self.drainer_early, daemon=True, name="vlm drainer start").start()

    def run(self):
        """The passes, until nothing due is left to start (or a stop, a reload or the slice's end); the exit status."""
        while True:
            log_parent_rss()
            self.poll_units()
            if self.media_waits():
                continue
            self.reexec_on_new_code()
            self.poll_fresh()
            self.poll_plan()
            self.drop_stopped_fetches()
            self.count_slots()
            self.gate_vlm()
            self.gate_host()
            self.load_queue()
            self.count_reasons()  # cap_listener asks which Times reads their reason's cap holds
            self.cap_listener()
            self.find_urgent()
            self.start_reads()
            self.stage_reads()
            self.share_scans()
            self.begin_pick()
            self.count_reasons()
            self.feed_gpu()
            self.set_caps()
            self.pool_before_fills()
            self.skip_idle_walk()
            self.walk()
            self.log_walk_bounds()
            self.remember_idle_walk()
            self.log_bounds()
            verdict = self.settle()
            if verdict == END:
                break
            if verdict == AGAIN:
                continue
            self.rest()
        return self.finish()

    def settle(self):
        """END when the run is over, AGAIN when the next pass starts at once, else None (the pass rests)."""
        if self.stop:
            return END
        if self.handoff and not self.may_start() and not any(b.busy() for b in self.beside):
            self.left = sum(k not in self.tried for k in self.qkeys) + len(self.running) + len(self.adopted)
            self.thaw()
            hand_over(self.handoff, self.units_running())
            self.keep_untried()
            log(f"slice over: {len(self.running) + len(self.adopted)} unit(s) handed over to the next run, still running")
            self.running.clear()
            self.adopted.clear()
            return END
        if not self.running and not self.adopted and self.planner is None and not any(b.busy() for b in self.beside) and not (
                self.media.held() and self.may_start()):
            untried = sum(k not in self.tried for k in self.qkeys)
            if not self.may_start():
                self.left = untried + sum(b.again and not b.done for b in self.beside)
                return END
            if not untried:
                # Nothing left to start: one more plan, in case something
                # landed, made on the new code when it changed.
                if self.may_reexec() and any(digest(f) != h for f, h in self.code.items()):
                    self.reexec()
                try:
                    self.scans, self.reads, self.fetches = self.replan_all()
                    self.new_scans, self.new_reads = fresh(self.papers, self.cache)
                except OSError as e:
                    if not self.media.down(e):
                        raise
                    return AGAIN  # planned again once the media share answers (media.hold)
                self.fresh_scans, self.fresh_reads = unchanged_eq(self.fresh_scans, self.new_scans), unchanged_eq(self.fresh_reads, self.new_reads)
                self.fresh_at = time.monotonic()
                self.drop_stopped_fetches()
                self.planned = time.monotonic()
                if all(key_of(u) in self.tried for u in self.first + self.fresh_scans + self.fresh_reads + self.scans + self.reads + self.fetches) and not any(b.again and not b.done
                                                                             for b in self.beside):
                    return END
                return AGAIN
        return None

    def rest(self):
        # Only reads waiting for the VLM left to start, and nothing running:
        # look again every VLM_IDLE seconds (vlm_up is asked once a minute).
        self.drop_stale_briefs()
        if self.vlm_deferred and not self.begun_now and not self.running and not self.adopted:
            time.sleep(VLM_IDLE)
        elif not self.begun_now and not any(v > 0 for v in self.free.values()):
            nap(1 if self.game_now[0] else QUIET_NAP)  # a game: shed scans past the cap soon. Every slot full: only an exit (or a stop) can change what this pass would start
        else:
            time.sleep(TICK)

    def finish(self):
        if self.stop:
            log(f"stop asked: TERM to {len(self.running) + len(self.adopted)} running unit(s), up to {STOP_GRACE}s")
            self.thaw()  # SIGCONT first: a stopped filer would sit on the TERM, then be left stopped
            for unit, _ in [*self.running.values(), *self.adopted.values()]:  # stopped half done: the next run starts them again
                self.tried.discard(key_of(unit))
                self.tried.difference_update(batch_mate_keys(unit))
            # 12-15: a stop kept the plan as it was made, so the 18:58 restart started 340 units in 25 minutes that the
            # run before it had finished ("not due"), half of all its starts.
            self.keep_untried()
            for pid in list(self.running) + list(self.adopted):
                try:
                    os.killpg(pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
            for b in self.beside:
                b.stop(signal.SIGTERM)
            end = time.monotonic() + STOP_GRACE
            while (self.running or self.adopted) and time.monotonic() < end:
                self.reap()
                self.reap_adopted()
                time.sleep(0.2)
            for pid in list(self.running) + list(self.adopted):
                try:
                    os.killpg(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            for b in self.beside:
                b.stop(signal.SIGKILL)
            self.reap()
            if self.media_gone:
                print(f"edition queue: the media share stayed down; {self.media_gone[0]}")
                return 1
            return 143
        print(f"edition queue: {len(self.tried)} units started; " + ", ".join(f"{v} {k}" for k, v in sorted(self.outcomes.items())))
        if self.vlm_pending[0]:
            print(f"  VLM down: {self.vlm_pending[0]} scans deferred")
        if self.left:
            print(f"  {self.left:5d}  left for the next run")
        if self.reload:
            print(f"reload: {self.reload[0]}; exiting {hot_reload.RELOAD_RC} for the wrapper to move the tree and start again")
            return hot_reload.RELOAD_RC
        return 0


def dispatch(papers=PAPERS, cache=fa.CACHE, puzzles=None, reread=None, seconds=None, workers=WORKERS,
             scan_workers=SCAN_WORKERS, beside=None, read_seconds=READ_SECONDS,
             scan_seconds=SCAN_SECONDS, replan=REPLAN, fetch=(), trove_workers=TROVE_WORKERS, handoff=None,
             resume=None, fetch_replan=None, upkeep=None, plan_reuse=None, watch=True):
    """Run the queue until nothing due is left to start (or `seconds` have
    passed, or a TERM), then wait for the units running. `fetch` names the
    FETCHERS whose units run too, in pools of their own. With `handoff` (a
    path), the units another run handed over there are taken on (counted in
    their pools, killed at their limits, TERMed on a stop), and when
    `seconds` pass the units still running are handed over there in turn and
    this run ends at once, not waiting for them. `resume` (a path) is the
    hand-over of this run's own image before a re-exec (code_files changed),
    taken on the same way. Each fetch source's plan is made again
    `fetch_replan` (FETCH_REPLAN when None) seconds after the last.
    `upkeep` (main's ledger_upkeep) runs once before the first plan made
    here: on the planner thread when the run starts units from the last
    plan, so a slice's or re-exec's slots refill at once, not after it.
    Returns the exit status: 0, or 143 after a TERM."""
    scan_workers = min(scan_workers, scan_cap())
    return _Dispatch(papers, cache, puzzles, reread, seconds, workers, scan_workers, beside, read_seconds,
                     scan_seconds, replan, fetch, trove_workers, handoff, resume, fetch_replan, upkeep,
                     plan_reuse, watch).run()


def alive(pid):
    """Whether process `pid` still runs (a zombie has ended)."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except (OSError, IndexError):
        return True


def child(pid):
    """Whether `pid` is this process's child (one it started before a
    re-exec): ended or not, reap() collects its status."""
    try:
        return int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[1]) == os.getpid()
    except (OSError, IndexError, ValueError):
        return False


#: How old a kept plan (keep_plan) a run may start from: the longest wait for the next plan and the making of it.
PLAN_KEPT = 2 * PLAN_WAIT_MAX

#: Under this many seconds old, a kept plan a run starts from also stands as
#: that run's own whole plan: a re-exec on a code change (261 in full_pass.log,
#: each replanning 55-175 s, up to ~1600 s under load) no longer replans.
PLAN_REUSE = 600


def plan_version(code):
    """What a kept plan depends on besides its arguments, so a plan kept by
    other code, scan keys or environment is not started from (a restart after
    a change started units the new code would have skipped): the digests of
    the planner's own files (`code`, code_files()), each paper's scan key and
    the solution key, CT_NEWEST_FIRST and the request files' path."""
    own = [code.get(Path(f).resolve()) for f in (__file__, fa.__file__, scan_queue.__file__)]
    keys = [sorted(fa.current_keys(p)) for p in fa.FILERS.values()]
    return json.loads(json.dumps([own, keys, fa.solution_key(), sorted(newest_first_papers()),
                                  str(scan_queue.REQUESTS)], default=str))


def keep_plan(path, key, made, at, took=0.0):
    """Save plan `made` (scans, reads, fetches), made at `at` (time.time())
    in `took` seconds, for a run with `key`'s arguments."""
    tmp = Path(f"{path}.tmp")
    # Streamed to the file: json.dumps made the whole ~40 MB text (and its encoder's chunks) on the heap
    # at each plan, the fragmentation the parent kept as resident memory.
    with open(tmp, "w") as f:
        json.dump({"key": key, "at": at, "took": took, "plan": made}, f)
    tmp.replace(path)
    give_back_memory()


ARENA_MAX = 2  # glibc malloc arenas the run process keeps (M_ARENA_MAX)


def cap_arenas():
    """Hold the run process to ARENA_MAX glibc malloc arenas before its threads start: by default each
    of its ~33 threads may take an arena of its own (up to 8 per CPU), and on 11-14 the live parent kept
    ~1.9 GB of private memory that none of its planner state accounted for (RAMparent census)."""
    try:
        ctypes.CDLL("libc.so.6").mallopt(-8, ARENA_MAX)  # M_ARENA_MAX
    except (OSError, AttributeError):
        pass


RSS_LOG_EVERY = 1800  # seconds between "parent rss" log lines
_RSS_LOGGED = [float("-inf")]


def log_parent_rss(now=None):
    """Log this process's resident memory (VmRSS) at most every RSS_LOG_EVERY seconds: the parent held
    ~2.8 GB (RAMcensus 11-14) and a cut to what it holds shows here."""
    now = time.monotonic() if now is None else now
    if now - _RSS_LOGGED[0] < RSS_LOG_EVERY:
        return
    _RSS_LOGGED[0] = now
    try:
        with open("/proc/self/status") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    log(f"parent rss {int(line.split()[1]) // 1024} MB")
                    return
    except (OSError, ValueError):
        pass


#: Seconds between give_back_memory's trims, and when the last started (monotonic).
GIVE_BACK_EVERY = 60.0
_GAVE_BACK = [None]


def give_back_memory():
    """Return the heap's free pages to the OS (glibc malloc_trim): a plan and the saving of it leave
    tens of MB of freed but resident arena the parent would otherwise hold for good. At most once per
    GIVE_BACK_EVERY seconds, and no full gc.collect (it holds the GIL, stalling the dispatch loop that
    calls keep_plan on a big heap): a trim is all that returns pages to the OS."""
    now = time.monotonic()
    if _GAVE_BACK[0] is not None and now - _GAVE_BACK[0] < GIVE_BACK_EVERY:
        return
    _GAVE_BACK[0] = now
    try:
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass
    if not _PLAN_CHILD[0]:
        import heap_note  # what this process holds after the trim, one line each 15 minutes (tools/heap_note.py)
        heap_note.note(Path(os.environ.get("HOME") or "/tmp") / ".cache" / "corpus_queue" / "parent_heap.jsonl")


def plan_whole(fetches, sources, took):
    """Whether a kept plan is a whole one: a partial plan (the fetches of `sources` still to come) is kept with no
    fetches and `took` 0. 12-15: no fetch was due any more, so every whole plan passed for a partial one and each
    re-exec planned all of it again at once."""
    return bool(fetches or not sources or took > 0)


def last_plan(path, key, loose=False):
    """(the plan keep_plan saved at `path` for these arguments, when it was
    made, how long it took), if under PLAN_KEPT seconds old (any age when `loose`), else
    (None, None, 0.0): its units may be done by now, and each says so as it
    starts (\"current\"). `loose` also takes a plan kept by other code or
    keys (all of key[4]: the files' digests, scan keys, solution key, ...)
    when the cache and reread time agree and no paper was dropped: a hot reload moves one of those on
    nearly every push (the 16:23 and 16:30 reloads each planned ~6 minutes
    with nothing started), and the new run starts units from it while it
    plans; each unit re-checks it is current as it starts."""
    try:
        kept = json.loads(Path(path).read_text())
    except (FileNotFoundError, ValueError):
        return None, None, 0.0
    if time.time() - kept.get("at", 0) > PLAN_KEPT and not loose:
        # Loose takes a plan of any age: it is the newest there is, and each unit re-checks it is current as it
        # starts. 12-01 15:04: plans took longer than a slice, so none was kept for two hours, the 12:56 plan
        # aged past PLAN_KEPT and the run started nothing for over an hour while it planned.
        return None, None, 0.0
    key = json.loads(json.dumps(key))
    then = kept.get("key")
    if then != key:
        try:
            # A paper or a fetch source added since leaves the kept units good (12-08: a new --fetch idled the queue
            # through a whole cold plan); another source list's fetches are left to the plan that follows.
            same = loose and then[1:3] == key[1:3] and set(then[0]) <= set(key[0])
            if same and then[3] != key[3]:
                kept["plan"][2] = []
        except (TypeError, IndexError, KeyError):
            same = False
        if not same:
            return None, None, 0.0
    return tuple(kept["plan"]), kept["at"], kept.get("took", 0.0)


def keep_defers(path, runs, until, secs=None):
    """Save the deferral backoff (DEFER_BACKOFF) at `path`, beside the hand-over, so a
    re-exec does not restart the backed-off reads at once: [key, runs, wall time until, job seconds of the runs (defer_secs)]."""
    now_wall, now = time.time(), time.monotonic()
    rows = [[list(k), n, now_wall + (until[k] - now) if k in until else 0, round((secs or {}).get(k, 0.0), 1)] for k, n in runs.items()]
    tmp = Path(f"{path}.tmp")
    tmp.write_text(json.dumps(rows))
    tmp.replace(path)


def last_defers(path):
    """(defer_runs, defer_until, defer_secs) the last run kept at `path`; a read whose wait ended
    over DEFER_BACKOFF_MAX seconds ago is forgotten (its run count would restart too)."""
    try:
        rows = json.loads(Path(path).read_text())
    except (FileNotFoundError, ValueError):
        return {}, {}, {}
    now_wall, now = time.time(), time.monotonic()
    runs, until, secs = {}, {}, {}
    for k, n, at, *spent in rows:
        if at < now_wall - DEFER_BACKOFF_MAX:
            continue
        runs[tuple(k)] = n
        if spent and spent[0]:
            secs[tuple(k)] = float(spent[0])
        if at > now_wall:
            until[tuple(k)] = now + (at - now_wall)
    return runs, until, secs


def hand_over(path, units):
    """Write the units still running for the next run to take on."""
    now_wall, now = time.time(), time.monotonic()
    rows = [{"pid": pid, "unit": unit, "startedAt": now_wall - (now - t0)} for pid, (unit, t0) in units]
    tmp = Path(f"{path}.tmp")
    tmp.write_text(json.dumps(rows))
    tmp.replace(path)


def take_over(path):
    """{pid: (unit, started)} of the units a run handed over at `path` that
    still run or are this process's children; the file is removed."""
    try:
        rows = json.loads(Path(path).read_text())
    except FileNotFoundError:
        return {}
    Path(path).unlink()
    now_wall, now = time.time(), time.monotonic()
    return {r["pid"]: (r["unit"], now - (now_wall - r["startedAt"])) for r in rows if alive(r["pid"]) or child(r["pid"])}


def ledger_upkeep(papers, cache):
    """Re-key and fold each paper's ledger (under its lock, so units append
    meanwhile): tens of seconds on the media mount, so each ledger once. (11-16: archive_org_editions/filed.jsonl
    is a dozen papers' ledger and was re-keyed once per paper, its lock held 3-5 min after each restart; a
    plan made then left all those papers out, ledger_held.)"""
    done = set()
    for key in [k for k in papers if k != "listener"]:
        ledger = media_manifest.trove_ledger(ftp.CACHE) if key == "trove" else fa.ledger_of(cache, fa.FILERS[key])
        if (key == "trove", str(ledger)) in done:
            continue
        done.add((key == "trove", str(ledger)))
        if key != "trove" and (n := fa.rekey_scans(ledger)):
            log(f"{ledger.name}: {n} scans re-keyed to the narrowed scan key")
        if key == "trove" and (n := ftp.rekey_unchanged(ledger)):
            log(f"{ledger.name}: {n} articles re-keyed: their files are as they were read")
        # No fold here (scan_queue.compact, kept for a ledger no other machine writes): replacing a
        # ledger the Mac also appends to leaves its SMB client writing at the old, longer EOF, which
        # tore filed-gale.jsonl (a partial row, hundreds of NULs, a full row; 10-21). Readers keep
        # the last row a key (scan_queue.ledger_rows), so duplicates only cost file size.
    give_back_memory()  # the re-key's parse of every row is garbage now


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    u = sub.add_parser("unit", help="run one unit (the queue starts these; CT_EDITION_UNIT holds it)")
    u.add_argument("kind")
    u.add_argument("paper")
    u.add_argument("rel")
    for name in ("run", "plan"):
        p = sub.add_parser(name)
        p.add_argument("--paper", action="append", choices=PAPERS, help="default: every paper, in PAPERS order")
        p.add_argument("--cache", type=Path, default=fa.CACHE)
        p.add_argument("--reread", metavar="BEFORE", help="re-read every edition last read before BEFORE (ISO)")
        p.add_argument("--fetch", action="append", default=[], choices=sorted(FETCHERS),
                       help="this source's fetch units too, each source in a pool of its own")
    r = sub.choices["run"]
    r.add_argument("--out", type=Path, help="where a puzzle with a blank clue goes (file_archive_org_puzzles --out)")
    r.add_argument("--seconds", type=float, help="start no unit after this many seconds")
    r.add_argument("--workers", type=int, default=WORKERS, help="reads at once")
    r.add_argument("--scan-workers", type=int, default=scan_cap())
    r.add_argument("--handoff", type=Path, metavar="FILE",
                   help="take on the units a run handed over in FILE; after --seconds, hand those still "
                        "running over there and end at once")
    r.add_argument("--resume", type=Path, metavar="FILE", help="take on the units this run's own image handed "
                   "over in FILE before re-exec'ing on a code change")
    r.add_argument("--trove-workers", type=int, default=TROVE_WORKERS, help="Trove article reads at once")
    r.add_argument("--wait", action="store_true", help="accepted for tools/ocr_full_pass.sh's slices; units never wait")
    r.add_argument("--beside", action="append", default=[], metavar="COMMAND",
                   help="a batch filer taking --seconds to run beside the units (shell words), again while it "
                        "leaves work")
    args = ap.parse_args(argv)
    if args.cmd == "unit":
        return unit_main(json.loads(os.environ["CT_EDITION_UNIT"]))
    if args.cmd == "run":
        cap_arenas()
        mem_gate.load_peaks()  # measured peaks survive a restart (and start being saved)
        mem_gate.load_pool()  # likewise the step-up reserve's measured falls and steady sizes
    papers = args.paper or PAPERS
    reread = scan_queue.when(args.reread)
    if args.cmd == "plan":
        notes = []
        scans, reads = plan(papers, args.cache, reread, notes)
        for n in notes:
            print(n)
        print(f"{len(fresh(papers, args.cache)[1])} reads just laid out, started before any of these")
        for kind, units in (("scans", scans), ("reads", reads)):
            counts = {}
            for u in units:
                counts[(u["rank"], u["paper"], u["reason"])] = counts.get((u["rank"], u["paper"], u["reason"]), 0) + 1
            print(f"{len(units)} {kind} due")
            for (rank, paper, reason), n in sorted(counts.items()):
                print(f"  rank {rank}  {paper:9s} {reason:22s} {n:6d}")
        likely = {}
        for u in reads:
            for fix, n in (u.get("likely") or {}).items():
                k = likely.setdefault((u["rank"], u["paper"], fix), [0, 0])
                k[0], k[1] = k[0] + 1, k[1] + n
        print(f"{sum(bool(u.get('likely')) for u in reads)} reads first in their rank: predicted to file puzzles whole")
        for (rank, paper, fix), (n, whole) in sorted(likely.items()):
            print(f"  rank {rank}  {paper:9s} {fix:38s} {n:6d} reads {whole:6d} puzzles")
        fetches = plan_fetches(args.fetch)
        if args.fetch:
            print(f"{len(fetches)} fetches due")
        counts = {}
        for u in fetches:
            counts[(u["paper"], u["reason"])] = counts.get((u["paper"], u["reason"]), 0) + 1
        for (src, reason), n in sorted(counts.items()):
            print(f"  {src:11s} {reason:22s} {n:6d}")
        return 0
    try:
        return dispatch(papers, args.cache, args.out, reread, args.seconds, args.workers, args.scan_workers,
                        [shlex.split(b) for b in args.beside], fetch=args.fetch, trove_workers=args.trove_workers,
                        handoff=args.handoff, resume=args.resume,
                        # A re-exec onto new code keeps its slice's ledgers: their upkeep ran at the slice's start.
                        upkeep=None if args.resume else lambda: ledger_upkeep(papers, args.cache))
    except OSError as e:
        import downloads
        if not downloads.media_down(e):
            raise
        return media_restart(e)


def media_restart(e, gate=None, execv=None):
    """The dispatch loop met the media share down (`e`, downloads.media_down) where it does
    not wait for it itself: wait for it (MediaGate), then hand the running units to a new
    image (dispatch's reexec; else re-exec as started). A share that answers at the first
    probe raises `e` again: that path's error is a bug, not an outage. 1 past CT_MEDIA_WAIT."""
    gate = gate or MediaGate()
    gate.down(e)

    def stopped(signum, _frame):  # dispatch's handlers are gone with it: a stop TERMs its units and ends
        for pid in (_media_reexec[1]() if _media_reexec[1] else ()):
            try:
                os.killpg(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        raise SystemExit(128 + signum)
    if execv is None:
        signal.signal(signal.SIGTERM, stopped)
        signal.signal(signal.SIGINT, stopped)
    try:
        gate.wait()
    except MediaGone as gone:
        log(f"media down: giving up, {gone}")
        return 1
    if not gate.seen_down:
        raise e
    why = f"media back: the loop met it down ({type(e).__name__}: {e})"
    if _media_reexec[0] is not None and execv is None:
        _media_reexec[0](why)
    log(f"{why}; re-exec")
    sys.stdout.flush()
    sys.stderr.flush()
    if execv is None:
        vlm_reader.release_claims()  # the exec ends the drainer's asks in flight
    (execv or os.execv)(sys.executable, [sys.executable, *sys.argv])
    return 0


if __name__ == "__main__":
    sys.exit(main())
