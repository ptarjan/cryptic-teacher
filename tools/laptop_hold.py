"""Pages the edition queue leaves alone while another machine (Paul's laptop, tools/laptop_ocr.py) reads them.

One small JSON file, {"kind|paper|rel": expiry (epoch seconds)}, read again by the queue each time it walks its
plan for units to start (edition_queue.walk): a listed unit is not started here until its expiry passes, so a
laptop that dies gives its pages back by itself. The queue never writes the file; `tools/laptop_ocr.py hold`,
`pack`, `topup` and `collect` do (add() and release() under a lock file beside it, as two of those may run at once).
A unit already running here is not stopped by it.

    CT_LAPTOP_HOLD names another file; the default is ~/.cache/corpus_queue/laptop_hold.json.
"""
import contextlib
import json
import os
import time
from pathlib import Path


def path():
    return Path(os.environ.get("CT_LAPTOP_HOLD") or Path(os.environ.get("HOME") or "/tmp") / ".cache" / "corpus_queue" / "laptop_hold.json")


def key(unit):
    """The hold's key of a unit: its kind, paper and rel."""
    return "|".join((unit["kind"], unit["paper"], unit["rel"]))


#: {path: (mtime_ns, size, {key: expiry})}: the file parsed again only when it changed.
_READ = {}


def load(p=None):
    """{key: expiry} of the file at `p` (the default path): {} when it is missing or torn."""
    p = Path(p) if p else path()
    try:
        st = p.stat()
    except OSError:
        return {}
    hit = _READ.get(str(p))
    if hit and hit[:2] == (st.st_mtime_ns, st.st_size):
        return hit[2]
    try:
        got = json.loads(p.read_text())
        rows = {str(k): float(v) for k, v in got.items()} if isinstance(got, dict) else {}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}  # a file mid-write (not seen with write()'s rename) or hand-broken: nothing held
    _READ[str(p)] = (st.st_mtime_ns, st.st_size, rows)
    return rows


def held(unit, now=None, p=None):
    """Whether `unit` is listed and its expiry has not passed."""
    rows = load(p)
    if not rows:
        return False
    exp = rows.get(key(unit))
    return exp is not None and exp > (time.time() if now is None else now)


def write(rows, p=None, now=None):
    """Save {key: expiry} at `p`, the expired ones left out, by rename so a reader never sees half a file."""
    p = Path(p) if p else path()
    now = time.time() if now is None else now
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f"{p.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps({k: v for k, v in sorted(rows.items()) if v > now}, indent=0))
    os.replace(tmp, p)


@contextlib.contextmanager
def locked(p=None):
    """An exclusive lock on <file>.lock for a read-change-write of the file (add, release): `collect` and `topup` run in
    separate processes and each would otherwise write back without the other's change. No lock where fcntl is missing."""
    p = Path(p) if p else path()
    try:
        import fcntl
        p.parent.mkdir(parents=True, exist_ok=True)
        fh = open(p.with_name(p.name + ".lock"), "a+")
    except (ImportError, OSError):
        yield
        return
    with fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield


def add(keys, hours, p=None, now=None):
    """Hold `keys` until `hours` from now (an earlier hold of one is pushed out, never cut short)."""
    now = time.time() if now is None else now
    with locked(p):
        rows = dict(load(p))
        for k in keys:
            rows[k] = max(rows.get(k, 0), now + hours * 3600)
        write(rows, p, now)
    return rows


def release(keys, p=None, now=None):
    """Drop `keys` from the file."""
    with locked(p):
        rows = {k: v for k, v in load(p).items() if k not in set(keys)}
        write(rows, p, now)
    return rows
