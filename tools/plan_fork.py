"""Run one function in a forked child and take its pickled answer back.

The edition queue's parent keeps the heap a plan pass leaves behind (~2.4 GB
RSS after the first plan, none of it returned by malloc_trim): the plan runs
here in a child that exits, so its heap goes with it. edition_queue.plan_forked
is the caller; it ships back what the parent reads from the caches the plan
fills (fa._PLANNED_DIRS, the time of the last cache save)."""
import ctypes
import fcntl
import os
import pickle
import signal
import stat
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


def enabled():
    return os.environ.get("CT_PLAN_FORK", "1") not in ("", "0")


def fresh_locks(locks):
    """In the child, replace each (module, name) lock, or each lock in a dict, with a new one: a thread of the
    parent may have held it at the fork, and nothing would ever release it here."""
    for mod, name in locks:
        cur = getattr(mod, name)
        if isinstance(cur, dict):
            for k in list(cur):
                cur[k] = threading.Lock()
        else:
            setattr(mod, name, threading.Lock())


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
    try:
        pid = os.fork()
    except OSError as e:
        os.unlink(path)
        return "failed", f"fork ({type(e).__name__}: {e})"
    if pid == 0:
        code = 1
        try:
            try:  # the parent's end (a reload's re-exec) takes the child with it
                ctypes.CDLL("libc.so.6").prctl(1, signal.SIGKILL)
            except (OSError, AttributeError):
                pass
            fresh_locks(locks)
            drop_pipes()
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
