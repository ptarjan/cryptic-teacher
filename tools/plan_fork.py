"""Run one function in a forked child and take its pickled answer back.

The edition queue's parent keeps the heap a plan pass leaves behind (~2.4 GB
RSS after the first plan, none of it returned by malloc_trim): the plan runs
here in a child that exits, so its heap goes with it. edition_queue.plan_forked
is the caller; it ships back what the parent reads from the caches the plan
fills (fa._PLANNED_DIRS, the time of the last cache save)."""
import ctypes
import faulthandler
import fcntl
import os
import pickle
import signal
import stat
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

#: Where a child leaves its answer for the parent (a pipe would block the child once it fills).
DIR = Path(os.path.expanduser("~/.cache/corpus_queue"))
#: Seconds a child may go without using any CPU before the parent takes it for hung, kills it and plans
#: in-process. A child still working is never cut off by wall time: 12-01/02 whole plan passes grew past a
#: fixed 3600 s limit, so every fork was killed a few minutes short of its answer and the parent then spent
#: another hour planning the same thing in-process (no plan landed for 6 h).
TIMEOUT = float(os.environ.get("CT_PLAN_FORK_TIMEOUT", "600"))
#: Wall-time backstop for a child that keeps burning CPU without ever finishing.
CEILING = float(os.environ.get("CT_PLAN_FORK_CEILING", "14400"))


def cpu_ticks(pid):
    """utime+stime of a live process from /proc (None when unreadable)."""
    try:
        with open(f"/proc/{pid}/stat") as f:
            tail = f.read().rsplit(")", 1)[1].split()
        return int(tail[11]) + int(tail[12])
    except (OSError, IndexError, ValueError):
        return None


def tree_ticks(pid, depth=3):
    """cpu_ticks of `pid` and of every process below it (a plan child plans each paper in a child of its own and
    only waits: the parent must not take its silence for a hang while those work). None when `pid` is unreadable."""
    total = cpu_ticks(pid)
    if total is None or depth <= 0:
        return total
    try:
        tids = os.listdir(f"/proc/{pid}/task")
    except OSError:
        return total
    for tid in tids:
        try:
            with open(f"/proc/{pid}/task/{tid}/children") as f:
                kids = [int(x) for x in f.read().split()]
        except (OSError, ValueError):
            continue
        for kid in kids:
            more = tree_ticks(kid, depth - 1)
            total += more or 0
    return total


def tree_pids(pid, depth=3):
    """`pid` and every process below it, as tree_ticks counts them."""
    out = [pid]
    if depth <= 0:
        return out
    try:
        tids = os.listdir(f"/proc/{pid}/task")
    except OSError:
        return out
    for tid in tids:
        try:
            with open(f"/proc/{pid}/task/{tid}/children") as f:
                kids = [int(x) for x in f.read().split()]
        except (OSError, ValueError):
            continue
        for kid in kids:
            out.extend(tree_pids(kid, depth - 1))
    return out


def catches_usr2(pid):
    """Whether process `pid` has a handler for SIGUSR2 (a plan child, which registers faulthandler's): one that has
    none would be ended by the signal."""
    try:
        with open(f"/proc/{pid}/status") as f:
            for line in f:
                if line.startswith("SigCgt:"):
                    return bool(int(line.split()[1], 16) >> (signal.SIGUSR2 - 1) & 1)
    except (OSError, ValueError, IndexError):
        pass
    return False


def wchans(pid):
    """What each thread of `pid` waits in the kernel for ("futex_wait_queue" for a lock, "hrtimer_nanosleep" for a sleep),
    as "name xN"."""
    names = {}
    try:
        for tid in os.listdir(f"/proc/{pid}/task"):
            try:
                with open(f"/proc/{pid}/task/{tid}/wchan") as f:
                    w = f.read().strip() or "-"
            except OSError:
                continue
            names[w] = names.get(w, 0) + 1
    except OSError:
        pass
    return ", ".join(f"{w} x{n}" for w, n in sorted(names.items()))


def say(line):
    print(f"{time.strftime('%H:%M:%S')} {line}", file=sys.stderr, flush=True)


def dump_stacks(pid, why):
    """Before a hung child is killed: each process of its tree that has faulthandler's SIGUSR2 handler writes every
    thread's stack to its stderr (the queue's log), and a line says what each is waiting for in the kernel, so the next
    hang names the line it stopped at. A hang that left no trace (four, each ten minutes of no CPU) could only be guessed
    at."""
    try:
        pids = [p for p in tree_pids(pid) if catches_usr2(p)]
        say(f"plan child {pid} hung ({why}); stacks of its {len(pids)} process(es) follow; kernel waits: "
            + "; ".join(f"{p}: {wchans(p)}" for p in tree_pids(pid)))
        for p in pids:
            os.kill(p, signal.SIGUSR2)
        time.sleep(2.0 if pids else 0)  # they write at once; the kill that follows must not cut a write short
    except OSError:
        pass


def enabled():
    return os.environ.get("CT_PLAN_FORK", "1") not in ("", "0")


#: The lock types (threading.Lock and RLock make these two).
_LOCK_TYPES = (type(threading.Lock()), type(threading.RLock()))
#: Seconds run() waits, in all, for the locks other threads hold to be let go before it forks (CT_PLAN_FORK_LOCK_WAIT).
LOCK_WAIT = float(os.environ.get("CT_PLAN_FORK_LOCK_WAIT", "20"))
#: The most members of a list or dict, and objects in all, module_locks looks into.
_SCAN_MEMBERS = 2000
_SCAN_OBJECTS = 20000


def module_locks(extra=()):
    """Every lock this repo's own modules keep: at module level, in a module-level list, dict or tuple, or in an attribute
    of an object or class of the repo's own that a module holds (to three links), then each (module, name) of `extra`
    (a lock, or a dict of them). A lock held by another thread at the fork stays held in the child, which waits for a thread that is not there
    (a thread folding a ledger holds dir_cache's _SHARED_LOCK for seconds); a list kept by hand finds them one hang
    at a time."""
    here = os.path.dirname(os.path.abspath(__file__)) + os.sep
    mods = [m for m in list(sys.modules.values())
            if (getattr(m, "__file__", None) or "").startswith(here)]
    ours = {m.__name__ for m in mods}
    found, seen = {}, set()

    def look(obj, depth):
        t = type(obj)
        if isinstance(obj, _LOCK_TYPES):
            found[id(obj)] = obj
            return
        if depth <= 0 or id(obj) in seen or len(seen) > _SCAN_OBJECTS:
            return
        if t is dict and len(obj) <= _SCAN_MEMBERS:
            inside = list(obj.values())
        elif t in (list, tuple) and len(obj) <= _SCAN_MEMBERS:
            inside = list(obj)
        elif getattr(t, "__module__", None) in ours or (isinstance(obj, type) and obj.__module__ in ours):
            inside = list(getattr(obj, "__dict__", {}).values())[:_SCAN_MEMBERS]
        else:
            return
        seen.add(id(obj))
        for v in inside:
            look(v, depth - 1)

    for m in mods:
        for v in list(vars(m).values()):
            look(v, 3)
    for mod, name in extra:
        cur = getattr(mod, name)
        for lk in (cur.values() if isinstance(cur, dict) else [cur]):
            found[id(lk)] = lk
    return list(found.values())


def hold_locks(locks, wait=None):
    """Take every one of `locks` in this thread at once, trying again while another thread holds one (for at most `wait`
    seconds, LOCK_WAIT): a thread that holds one is let finish what it is changing, so the child forks from state nobody
    is in the middle of. None is waited for while the others are held (a thread that holds A and wants B could never
    be let by one that holds B and waits for A), and the locks free when `wait` runs out are the ones given back:
    the rest are the child's to make free (child_locks), a hung thread must not keep the plan from forking. Gives back
    the locks taken. A plain lock this thread holds itself is never free: it costs `wait` and is made free in the child."""
    end = time.monotonic() + (LOCK_WAIT if wait is None else wait)
    while True:
        taken = []
        for lk in locks:
            try:
                if lk.acquire(blocking=False):
                    taken.append(lk)
            except Exception:
                continue
        if len(taken) == len(locks) or time.monotonic() >= end:
            return taken
        let_go(taken)
        time.sleep(0.05)


def let_go(taken):
    """In the parent, after the fork: give back the locks hold_locks took."""
    for lk in taken:
        try:
            lk.release()
        except Exception:
            pass


def child_locks(locks, taken):
    """In the child: let go of the locks it was forked holding (hold_locks'), and make free those a thread of the parent
    held and left behind (nothing would ever release them here: the state they guarded may be half changed, but it
    is a copy only this child reads, and a wait for them would never end)."""
    mine = {id(lk) for lk in taken}
    for lk in locks:
        try:
            if id(lk) in mine:
                lk.release()
            else:
                lk._at_fork_reinit()
        except Exception:
            pass


def drop_pipes():
    """In the child, point every inherited pipe write end past stderr at /dev/null. Another thread of the parent
    may be inside subprocess's Popen at the fork: this child never execs, so close-on-exec does not close its copy
    of that pipe, and the parent's read waits for an end of file until the plan is made (12-09: 12 min with no unit
    started or reaped, behind mem_gate's ps). Replaced, not closed: a file object still holding the number cannot
    then close a file the child opens later."""
    try:
        fds = [int(n) for n in os.listdir("/proc/self/fd")]
        null = os.open(os.devnull, os.O_RDWR)
    except OSError:
        return
    for fd in fds:
        try:
            if fd > 2 and stat.S_ISFIFO(os.fstat(fd).st_mode) and fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE != os.O_RDONLY:
                os.dup2(null, fd, inheritable=False)
        except OSError:
            continue
    os.close(null)


def run(fn, locks=()):
    """("ok", fn()'s answer), ("err", the exception fn raised) or ("failed", why: no fork, the child died,
    timed out or left an answer that would not load); the caller plans in-process on "failed"."""
    try:
        DIR.mkdir(parents=True, exist_ok=True)
        fd, path = tempfile.mkstemp(dir=DIR, prefix="plan_fork.", suffix=".pickle")
        os.close(fd)
    except OSError as e:
        return "failed", f"no answer file ({type(e).__name__}: {e})"
    every = module_locks(locks)
    waited = time.monotonic()
    taken = hold_locks(every)
    if len(taken) < len(every):
        say(f"plan fork: {len(every) - len(taken)} of {len(every)} locks still held by other threads after "
            f"{time.monotonic() - waited:.0f}s; made free in the child")
    try:
        pid = os.fork()
    except OSError as e:
        let_go(taken)
        os.unlink(path)
        return "failed", f"fork ({type(e).__name__}: {e})"
    if pid != 0:
        let_go(taken)
    if pid == 0:
        code = 1
        try:
            try:  # the parent's end (a reload's re-exec) takes the child with it
                ctypes.CDLL("libc.so.6").prctl(1, signal.SIGKILL)
            except (OSError, AttributeError):
                pass
            child_locks(every, taken)
            drop_pipes()
            try:  # a hang is looked at by the parent before it kills this child: SIGUSR2 writes every thread's stack to the log
                faulthandler.register(signal.SIGUSR2, file=2, all_threads=True)
            except (OSError, RuntimeError, ValueError):
                pass
            if os.environ.get("CT_DROP_READ_CACHE", "1") != "0":
                try:  # its reads leave ~3 GB in the VM's page cache, which Windows only gets back by a drop
                    import mem_frugal
                    mem_frugal.drop_read_cache()
                except Exception:
                    pass
            try:
                answer = ("ok", fn())
                try:  # the files its reads left in mem_frugal's window of the last read (dropped as they fall out of it)
                    import mem_frugal
                    mem_frugal.drop_recent()
                except Exception:
                    pass
            except BaseException as e:
                try:  # the parent's traceback stops at its re-raise: ship the child's call sites with the error
                    if getattr(e, "plan_child_traceback", None) is None:  # a child's own (its child's error re-raised here) stands
                        e.plan_child_traceback = traceback.format_exc()
                except Exception:
                    pass
                answer = ("err", e)
            try:
                blob = pickle.dumps(answer, protocol=pickle.HIGHEST_PROTOCOL)
            except Exception as e:  # an exception that will not pickle, or a plan that holds an object that will not
                blob = pickle.dumps(("failed", f"answer not picklable ({type(e).__name__}: {e})"))
            with open(path, "wb") as f:
                f.write(blob)
            os.rename(path, path + ".ready")  # whole before the parent looks
            code = 0
        finally:
            os._exit(code)
    begun = time.monotonic()
    ticks, moved = None, begun  # the child's last CPU reading and when it last went up
    ready = path + ".ready"
    gone = False  # the child reaped (by the parent's own waitpid(-1) reaper, which may take it first)
    try:
        while not os.path.exists(ready):
            if not gone:
                try:
                    done, _ = os.waitpid(pid, os.WNOHANG)
                except ChildProcessError:
                    done = pid
                if done:
                    gone = True
                    continue  # one more look for the answer it left
            else:
                return "failed", "child ended with no answer"
            now = time.monotonic()
            got = tree_ticks(pid)
            if got is None or got != ticks:
                ticks, moved = got, now
            why = None
            if now - moved > TIMEOUT:
                why = f"timed out: no CPU used for {TIMEOUT:.0f}s after {now - begun:.0f}s"
            elif now - begun > CEILING:
                why = f"timed out after {CEILING:.0f}s"
            if why:
                dump_stacks(pid, why)
                os.kill(pid, signal.SIGKILL)
                try:
                    os.waitpid(pid, 0)
                except ChildProcessError:
                    pass
                return "failed", why
            time.sleep(0.5)
        if not gone:
            try:
                os.waitpid(pid, 0)
            except ChildProcessError:
                pass
        try:
            with open(ready, "rb") as f:
                return pickle.load(f)
        except Exception as e:
            return "failed", f"answer unreadable ({type(e).__name__}: {e})"
    finally:
        for name in (path, ready):
            try:
                os.unlink(name)
            except OSError:
                pass
