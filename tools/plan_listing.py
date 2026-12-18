"""One listing of a big directory for the plan child's `glob.glob(dir/<name>_<n>.*.json)` calls.

The planner's reasons ask, per page, for the cached reads of that page: glob.glob(CROPS/rapid/<edition>_<number>.*.json).
glob lists the whole directory for each call (CROPS/rapid holds ~235,000 files: 0.2-0.5 s a call, 19 s of a 60 s plan of one
small paper on 12-18) and filters every name by a regular expression. Here the directory is listed once, sorted, and a call
with one `*` after a fixed prefix takes the names that start with the prefix by bisection.

The listing stands LISTING_SECONDS: the plan child is a snapshot of the corpus as of a minute or two (its units write into
this very directory while it runs, and a reread is judged from the ledger's rows, which a plan takes again), and a call
for a page whose files appeared since misses them for at most that long. Only the pattern shape glob.glob(dir/prefix*suffix)
with no other wildcard and no keyword is answered here; any other call goes to glob.glob as it was. Installed by
edition_queue's plan child only (install()); CT_PLAN_LISTING=0 leaves glob alone. No source of the planner is edited, so no
key or code identity moves."""
import bisect
import glob
import os
import time

#: Seconds a directory's listing is taken again after.
LISTING_SECONDS = 60.0
#: Directories listed at most this many at once (the listing of the rest is dropped).
MAX_DIRS = 8
_REAL = []
_LISTS = {}
_MAGIC = "*?["


def enabled():
    return os.environ.get("CT_PLAN_LISTING", "1") not in ("", "0")


def listing(d, now=None):
    """The sorted names in directory `d`, as listed at most LISTING_SECONDS ago."""
    now = time.monotonic() if now is None else now
    hit = _LISTS.get(d)
    if hit is None or now - hit[0] >= LISTING_SECONDS:
        if len(_LISTS) >= MAX_DIRS:
            _LISTS.clear()
        hit = _LISTS[d] = (now, sorted(os.listdir(d)))
    return hit[1]


def split(pattern):
    """(directory, prefix, suffix) when `pattern` is dir/prefix*suffix with one `*` and nothing else magic, else None."""
    if not isinstance(pattern, str):
        return None
    d, base = os.path.split(pattern)
    if not d or any(c in d for c in _MAGIC) or base.count("*") != 1 or any(c in base for c in "?[") or base.startswith(("*", ".")):
        return None
    prefix, suffix = base.split("*")
    return d, prefix, suffix


def matches(names, prefix, suffix):
    """The names of sorted `names` that start with `prefix` and end with `suffix` (one `*` between: no overlap)."""
    out = []
    for i in range(bisect.bisect_left(names, prefix), len(names)):
        name = names[i]
        if not name.startswith(prefix):
            break
        if len(name) >= len(prefix) + len(suffix) and name.endswith(suffix) and not name.startswith("."):
            out.append(name)
    return out


def fast_glob(pattern, *args, **kwargs):
    got = None if args or kwargs else split(pattern)
    if got is None:
        return _REAL[0](pattern, *args, **kwargs)
    d, prefix, suffix = got
    try:
        names = listing(d)
    except OSError:
        return []
    return [os.path.join(d, n) for n in matches(names, prefix, suffix)]


def install():
    """Rebind glob.glob to fast_glob (once); False when off or done already."""
    if not enabled() or _REAL:
        return False
    _REAL.append(glob.glob)
    glob.glob = fast_glob
    return True


def uninstall():
    if _REAL:
        glob.glob = _REAL.pop()
    _LISTS.clear()
