"""Plan several papers at once in a plan child: each paper is already planned in a forked child of its own
(edition_queue.planned_paper), and the children ran one after another. Here up to `width` run together, the largest
(by how long its child took the last pass: remember/recall) first, an extra one started only while `may_start()` says
the VM has the memory (the same gate the plan fork uses: mem_gate.vm_short) and at least SPACING seconds after the last
start (a child's first seconds are its load of the caches: its memory is not yet counted by the gate).

Nothing about the plan moves: each answer is taken back in the papers' own order (Batch.result), and a paper's plan is a
function of its own inputs, never of another paper's child. What a child shares with the others is the caches it saves
(edition_queue.save_caches: setdefault-merged under merge_lock when children run together, so none drops another's).
CT_PLAN_PARALLEL=1 plans one at a time as before."""
import contextlib
import fcntl
import json
import os
import tempfile
import threading
import time
from pathlib import Path

WIDTH = int(os.environ.get("CT_PLAN_PARALLEL") or 3)
#: Seconds between one child's start and the next's, so the gate sees the first one's memory.
SPACING = float(os.environ.get("CT_PLAN_PARALLEL_SPACING") or 20)
#: MB above the gate's floor (mem_gate.PLAN_FORK_MIN) that must be available before an extra child starts.
EXTRA_MB = int(os.environ.get("CT_PLAN_PARALLEL_MB") or 2500)
TIMES = Path(os.path.expanduser("~/.cache/corpus_queue/plan_paper_secs.json"))
LOCK = Path(os.path.expanduser("~/.cache/corpus_queue/plan_caches.lock"))
#: Whether this plan child may run papers together (set by Batch when its width is over one; children inherit it).
_TOGETHER = [False]


def together():
    return _TOGETHER[0]


def recall(path=None):
    """{paper key: seconds its child took the last time it was measured} ({} when unknown)."""
    try:
        got = json.loads(Path(path or TIMES).read_text())
        return {k: float(v) for k, v in got.items()}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def remember(secs, path=None):
    """Keep `secs` ({paper key: seconds}) with what was kept before (a paper not planned this time keeps its last)."""
    path = Path(path or TIMES)
    got = {**recall(path), **secs}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
        with os.fdopen(fd, "w") as f:
            json.dump(got, f)
        os.replace(tmp, path)
    except OSError:
        pass


def largest_first(keys, last):
    """`keys` ordered by last measured seconds, the longest first (those never measured first of all: unknown is
    taken as long); ties keep the plan's order."""
    pos = {k: i for i, k in enumerate(keys)}
    return sorted(keys, key=lambda k: (-last.get(k, float("inf")), pos[k]))


def memory_ok():
    """Whether an extra child may start: the plan fork's own gate (mem_gate.vm_short) and EXTRA_MB more than its floor."""
    try:
        import mem_gate
        if mem_gate.vm_short():
            return False
        avail = mem_gate.available()
        return avail is None or avail >= mem_gate.PLAN_FORK_MIN + (EXTRA_MB << 20)
    except Exception:
        return False


class Batch:
    """fn(key) for each of `keys` in worker threads (each blocks in its own forked child), `width` at a time, started
    in `order` (the first always at once, each further one when may_start() holds and SPACING has passed since the
    last start); result(key) waits for one and gives its answer or raises its error, so the caller takes them in the
    plan's order. After an error no further paper starts, and those not started raise it too."""

    def __init__(self, keys, fn, order=None, width=None, may_start=None, spacing=None, clock=time.monotonic):
        self.fn, self.may_start, self.clock = fn, may_start or memory_ok, clock
        self.spacing = SPACING if spacing is None else spacing
        self.queue = list(order if order is not None else keys)
        self.width = max(1, min(WIDTH if width is None else width, len(self.queue) or 1))
        self.lock = threading.Lock()
        self.done = {k: threading.Event() for k in keys}
        self.answers, self.errors, self.secs = {}, {}, {}
        self.running, self.last_start, self.failed = 0, None, False
        _TOGETHER[0] = self.width > 1  # decided before the first fork: every child inherits it
        self.threads = [threading.Thread(target=self._work, args=(i,), daemon=True) for i in range(self.width)]
        for t in self.threads:
            t.start()

    def _take(self, first):
        """The next key to plan, or None when there is none (or one failed); waits for the gate before a further child."""
        while True:
            with self.lock:
                if self.failed or not self.queue:
                    return None
                now = self.clock()
                ready = self.running == 0 or (self.last_start is not None and now - self.last_start >= self.spacing
                                              and self.may_start())
                if ready:
                    self.running += 1
                    self.last_start = now
                    return self.queue.pop(0)
            time.sleep(0.2 if not first else 0.05)

    def _work(self, i):
        while True:
            key = self._take(i == 0)
            if key is None:
                return
            began = self.clock()
            try:
                self.answers[key] = self.fn(key)
            except BaseException as e:  # given back by result(), in the plan's order
                with self.lock:
                    self.failed = True
                    left, self.queue = self.queue, []
                for k in (key, *left):  # a paper never started must not be waited for
                    self.errors[k] = e
                for k in left:
                    self.done[k].set()
            finally:
                self.secs[key] = self.clock() - began
                with self.lock:
                    self.running -= 1
                self.done[key].set()

    def result(self, key):
        self.done[key].wait()
        if key in self.errors:
            raise self.errors[key]
        return self.answers[key]


@contextlib.contextmanager
def merge_lock():
    """One child at a time through the cache merge-and-save (edition_queue.save_caches_merged)."""
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    with open(LOCK, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)
