"""One map over the corpus, spread across the machine's cores.

The build reads every puzzle file several times over (tens of thousands of
them), and each read is independent of the others, so the deploy's runner
does that work on all its cores instead of one.

Forked, not spawned: a worker starts with everything the parent had already
built in memory (the lexicon, a lookup table, a cache), so what a worker needs
is whatever was loaded before pmap() was called, and nothing is pickled but
the items and the results. Results come back in the order of the items, so a
caller gets exactly what the serial loop would have produced.

A SystemExit in a worker (the tools' way of refusing) is raised again in the
parent with its message, as soon as its turn comes: nothing waits for the
rest. So is a worker's death (out of memory, a signal), which a Pool alone
waits on forever. And a process ends any aside() it has not waited for, so a
tool that refuses is gone at once.

  pmap(fn, items)   # [fn(x) for x in items]; fn must be a module-level function
"""
import atexit
import gc
import math
import multiprocessing
import os

_FN = None
#: The 1-minute load average (tests swap it).
LOAD_READER = lambda: os.getloadavg()[0]
#: How long pmap() waits on a chunk before it looks whether a worker has died.
DEATH_CHECK_S = 5


class _Exit:
    def __init__(self, code):
        self.code = code


def _call(xs):
    try:
        return [_FN(x) for x in xs]
    except SystemExit as err:
        return _Exit(err.code)


def workers():
    """Cores to use. CT_JOBS overrides, and CT_JOBS=1 runs serially, in-process.

    A niced process is background work (the daily units, the corpus job), so
    it takes only the cores the load average leaves idle, down to one, which
    runs serially with no fork at all. Every core regardless, on a box at load
    24 of 6, was six forked workers of 750 MB each pushing it into swap
    (fetch:fetch_puzzle's reindex, 2026-10-15). The deploy's build is not
    niced, and keeps every core."""
    if os.environ.get("CT_JOBS"):
        return int(os.environ["CT_JOBS"])
    cores = os.cpu_count() or 1
    if os.nice(0) > 0:
        cores = max(1, cores - math.ceil(LOAD_READER()))
    return cores


def _tell(give, fn, args):
    try:
        out = True, fn(*args)
    except BaseException as err:  # a refusal (SystemExit) is the caller's to raise again
        out = False, err
    give.send(out)
    give.close()


def aside(fn, *args):
    """Start fn(*args) in a forked copy of this process and return a function that waits for it and gives
    what it returned, or raises what it raised. For a long serial stretch beside another: what fn changes in
    memory is lost, so it returns whatever the caller needs. Where pmap() would run serially, so does this."""
    if workers() <= 1 or multiprocessing.current_process().daemon:
        out = fn(*args)
        return lambda: out
    fork = multiprocessing.get_context("fork")
    got, give = fork.Pipe(duplex=False)
    child = fork.Process(target=_tell, args=(give, fn, args))
    child.start()
    give.close()
    # Python joins its children as it exits, and one with a long answer nobody reads never ends: a page build that
    # refused hung there until its job's time was up. Registered after multiprocessing's own exit, so run before it.
    atexit.register(child.terminate)

    def wait():
        atexit.unregister(child.terminate)
        try:
            ok, out = got.recv()
        except EOFError:
            child.join()
            raise RuntimeError(f"{fn.__name__} ended with no answer (exit {child.exitcode})") from None
        child.join()
        if not ok:
            raise out
        return out
    return wait


def _serial(fn, items):
    """The map in this process, with the collector on as it is in a worker. A caller may run with it off
    (index_build.reindex); its garbage then stays: ~170 KB a puzzle view, 5 GB by 25,000 of them. What the
    caller holds is frozen meanwhile, so no collection walks it."""
    if gc.isenabled():
        return [fn(x) for x in items]
    gc.freeze()
    gc.enable()
    try:
        return [fn(x) for x in items]
    finally:
        gc.disable()
        gc.unfreeze()


def _answers(pool, fn, chunks):
    """_call()'s answer for each chunk, in order; raises when a worker has died, whose chunk never comes."""
    began = list(pool._pool)   # the pool replaces a dead worker, so the ones it began with are asked
    coming = pool.imap(_call, chunks)
    for _ in chunks:
        while True:
            try:
                yield coming.next(DEATH_CHECK_S)
                break
            except multiprocessing.TimeoutError:
                died = [p.exitcode for p in began if p.exitcode is not None]
                if died:
                    raise RuntimeError(f"a worker of {fn.__name__} died (exit {died[0]})") from None


def pmap(fn, items, chunksize=64):
    global _FN
    items = list(items)
    n = min(workers(), max(1, len(items) // chunksize))
    if n <= 1 or multiprocessing.current_process().daemon:
        return _serial(fn, items)
    _FN = fn
    # What the parent holds now is moved out of the collector's generations before the fork: a
    # worker's collections then never walk it, and so never write to (copy) its pages.
    gc.freeze()
    try:
        # A caller may run with the collector off (index_build.reindex); its workers, thousands of items each, not.
        with multiprocessing.get_context("fork").Pool(n, initializer=gc.enable) as pool:
            out = []
            for got in _answers(pool, fn, [items[i:i + chunksize] for i in range(0, len(items), chunksize)]):
                if isinstance(got, _Exit):
                    raise SystemExit(got.code)
                out += got
    finally:
        _FN = None
        gc.unfreeze()
    return out
