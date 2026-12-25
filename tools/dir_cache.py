"""What a planner re-reads every minute off a slow disk, kept until it moves.

A dir's state is its (mtime, ctime): every writer of an edition dir
adds, replaces or removes an entry (fetch_archive_org_editions.write_atomic,
gale_inbox.lay_out_fetched's rename and relink), which moves them, so an unmoved key
is unmoved files. Not its inode: the Media mount (Docker's virtiofs)
numbers a dir afresh once the kernel forgets it, its files unmoved. A dir changed within SETTLED seconds is never kept: a
change within one tick of the filesystem's clock leaves the mtime unmoved.

A ledger is appended to or replaced whole; appended() parses
only the whole lines added since its last call, and reads a ledger cut or
rewritten (its bytes before the mark moved) whole again. Its
accumulator is per thread: a caller iterates it while appended() folds new
lines into it in place, so no other thread may hold the same one.
"""
import errno
import json
import os
import pickle
import sqlite3
import threading
import time

#: Seconds since a dir's last change before its state is kept.
SETTLED = 10

#: {dir: ((mtime, ctime), sorted names, {derived value: value})}
#: of each settled dir listed (seen).
_SEEN = {}

#: {(ledger, fold, thread ident): (inode, bytes read, their last 64 bytes,
#: folded)} (appended).
_READ = {}

#: The thread idents with entries in _READ; a new one drops dead threads'.
_THREADS = set()
_THREADS_LOCK = threading.Lock()


def _thread_key():
    """This thread's ident, first dropping the _READ entries of threads gone
    since, so threads that come and go leave no folds behind."""
    me = threading.get_ident()
    if me not in _THREADS:
        with _THREADS_LOCK:
            live = {t.ident for t in threading.enumerate()} | {me}
            for k in list(_READ):
                if k[2] is not None and k[2] not in live:
                    _READ.pop(k, None)
            _THREADS.intersection_update(live)
            _THREADS.add(me)
    return me

#: The memo entries save() keeps: facts of the files (each name's size, a
#: meta.json's title), not values derived by code that may change.
FACTS = ("sizes", "title", "with_pages", "sources", "staged", "cited")

#: {(file, derive): ((mtime_ns, size), derive(its parsed JSON))} (derived).
_DERIVED = {}


#: errnos of a share that is busy or was interrupted, not of a path that is wrong (a CIFS listing under load raised
#: BlockingIOError [Errno 11] from os.listdir and failed a whole unit).
TRANSIENT = (errno.EAGAIN, errno.EINTR, errno.EWOULDBLOCK, errno.EBUSY)
#: Seconds slept before each retry of a transient error (so at most ~1.1 s in all, then the error stands).
BACKOFF = (0.05, 0.25, 0.8)


def retried(fn, *args):
    """fn(*args), again after a short BACKOFF sleep while it raises a TRANSIENT OSError; the last error stands."""
    for pause in BACKOFF:
        try:
            return fn(*args)
        except OSError as e:
            if e.errno not in TRANSIENT:
                raise
            time.sleep(pause)
    return fn(*args)



#: Where mirrored() keeps local copies of ledgers on the share. None (CT_LEDGER_MIRROR=0) reads the share itself.
MIRRORS = None if os.environ.get("CT_LEDGER_MIRROR") == "0" else os.path.expanduser("~/.cache/ledger_mirrors")
#: Bytes copied from the share at a time.
MIRROR_CHUNK = 8 << 20
#: Bytes compared at each place _agrees looks, to tell an append from a rewrite.
MIRROR_CHECK = 4096
#: Seconds an mtime may still move after an append whose size was already seen (a CIFS mount settles it late).
MIRROR_SETTLE = 5


def _read_some(fh, n):
    """fh.read(n), raising BlockingIOError where it returns None (a soft cifs EAGAIN reaches a buffered read as None)."""
    b = fh.read(n)
    if b is None:
        raise BlockingIOError(errno.EAGAIN, "read returned None")
    return b


def _agrees(src, local, size):
    """Whether the first `size` bytes of `src` (an open file) look like the copy `local`'s: MIRROR_CHECK bytes compared at
    the start, at each third and before the end."""
    n = min(size, MIRROR_CHECK)
    with open(local, "rb") as mine:
        return all(retried(os.pread, src.fileno(), n, at) == os.pread(mine.fileno(), n, at)
                   for at in sorted({0, (size - n) // 3, (size - n) * 2 // 3, size - n}))


def mirrored(ledger):
    """A local copy of `ledger` brought up to date, or `ledger` itself (MIRRORS off or unwritable), for every reader of a
    ledger on the share. The copy carries the size and mtime of what it was made from: while the share's file has the same
    two it is not opened, only statted. Else the bytes appended since are sent, in reads of MIRROR_CHUNK.
    A ledger is appended to or replaced whole: a shorter file, other bytes where _agrees looks, or an mtime moved over
    MIRROR_SETTLE with the size unmoved (rewritten in place) copies it whole again (a temp file renamed in, so a reader
    holding the old copy reads it to its end). Not its inode: the share is mounted without server inode numbers, so the
    kernel numbers the same file afresh whenever it forgets it. One process syncs at a time."""
    if not MIRRORS:
        return ledger
    import fcntl
    import hashlib
    local = os.path.join(MIRRORS, hashlib.sha1(os.path.abspath(ledger).encode()).hexdigest()[:12] + "-"
                         + os.path.basename(ledger))

    def held():
        """(size, mtime_ns) of the copy; (0, 0) before there is one."""
        try:
            st = os.stat(local)
        except FileNotFoundError:
            return 0, 0
        return st.st_size, st.st_mtime_ns

    try:
        st = retried(os.stat, ledger)
        if held() == (st.st_size, st.st_mtime_ns):
            return local
        os.makedirs(MIRRORS, exist_ok=True)
        with open(local + ".lock", "a") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            with open(ledger, "rb") as src:
                st = os.fstat(src.fileno())
                have, stamp = held()
                if (have, stamp) == (st.st_size, st.st_mtime_ns) and os.path.exists(local):
                    return local  # another process synced it meanwhile
                whole = (not have or have > st.st_size
                         or have == st.st_size and abs(st.st_mtime_ns - stamp) > MIRROR_SETTLE * 10 ** 9
                         or not _agrees(src, local, have))
                dest = local + ".new" if whole else local
                done = 0 if whole else have
                src.seek(done)
                with open(dest, "wb" if whole else "ab") as out:
                    # To the size statted and no further: a copy with later bytes under this stamp would be neither state.
                    while done < st.st_size:
                        chunk = retried(_read_some, src, min(MIRROR_CHUNK, st.st_size - done))
                        if not chunk:
                            break
                        out.write(chunk)
                        done += len(chunk)
                if done == st.st_size:
                    os.utime(dest, ns=(st.st_atime_ns, st.st_mtime_ns))
                if whole:
                    os.replace(dest, local)
        return local
    except FileNotFoundError:
        raise
    except OSError:
        return ledger


def local_copy(path):
    """The file to open to read the ledger `path`: its mirrored() copy when it is on the media share, else `path`. A write
    goes to `path` itself. A scratch ledger under the temp dir is read where it is, unless MIRRORS is there too."""
    import tempfile

    import downloads  # not at the top: it imports this module
    if not MIRRORS or not downloads.on_media(path):
        return path
    temp = os.path.abspath(tempfile.gettempdir()) + os.sep
    if os.path.abspath(path).startswith(temp) and not os.path.abspath(MIRRORS).startswith(temp):
        return path
    return mirrored(path)


def dir_key(d):
    """(key, settled): dir `d`'s (mtime, ctime) and whether it last
    changed over SETTLED seconds ago. Raises FileNotFoundError."""
    st = retried(os.stat, d)
    return (st.st_mtime_ns, st.st_ctime_ns), time.time() - st.st_mtime > SETTLED


#: The planner's listings and FACTS for the other processes (save() writes it beside its pickle): one row per dir
#: in a sqlite file, so a unit asks for the dirs it needs (a handful) and holds none of the ~24k others (the whole
#: pickle is +51 MB resident). Off with CT_DIR_SHARED=0.
SHARED = os.path.expanduser("~/.cache/corpus_queue/dir_cache.pickle.sqlite")
_SHARED_CONN = {}
_CONN_LOCK = threading.Lock()


def _shared_conn():
    """This process's read-only connection to SHARED, or None (off, missing, unreadable); tried again after a minute."""
    if os.environ.get("CT_DIR_SHARED", "1") in ("", "0"):
        return None
    me = os.getpid()
    hit = _SHARED_CONN.get("c")
    if hit and hit[0] == me and (hit[1] is not None or time.monotonic() - hit[2] < 60):
        return hit[1]
    conn = None
    try:
        if os.path.exists(SHARED):
            conn = sqlite3.connect(f"file:{SHARED}?mode=ro", uri=True, timeout=5, check_same_thread=False)
            conn.execute("PRAGMA cache_size=-512")
    except (sqlite3.Error, OSError):
        conn = None
    _SHARED_CONN["c"] = (me, conn, time.monotonic())
    return conn


def shared(d, key):
    """(key, names, facts) the planner saved of dir `d` when its dir_key was `key` still, else None. The listing
    is as old as the planner's last save (DIR_SAVE_EVERY, ten minutes): a dir changed since has another key and is
    listed afresh, so an edition that appeared stays seen; only the facts of an unmoved dir are taken."""
    conn = _shared_conn()
    if conn is None:
        return None
    try:
        with _CONN_LOCK:
            row = conn.execute("SELECT mt, ct, blob FROM dirs WHERE d=?", (os.fspath(d),)).fetchone()
        if row is None or (row[0], row[1]) != key:
            return None
        names, facts = pickle.loads(row[2])
        return key, names, facts
    except (sqlite3.Error, pickle.UnpicklingError, EOFError, ValueError, TypeError, AttributeError):
        return None


def seen(d):
    """Dir `d`'s (key, sorted names, memo), listed afresh only when its
    dir_key moved; `memo` holds what callers derive from the listing. A settled dir this process has not
    listed is taken from the planner's save (shared) while its dir_key is unmoved: a stat, not a listing."""
    key, settled = dir_key(d)
    hit = _SEEN.get(d)
    if hit and hit[0] == key:
        return hit
    hit = settled and shared(d, key) or (key, sorted(retried(os.listdir, d)), {})
    if settled:
        _SEEN[d] = hit
    else:
        _SEEN.pop(d, None)
    return hit


def listed(d):
    """The sorted names in dir `d` ([] when it is no dir)."""
    try:
        return seen(d)[1]
    except (FileNotFoundError, NotADirectoryError):
        return []


#: {appended's key: the byte offset its kept fold (keep) was last loaded from or written at}.
_KEPT = {}
#: Bytes of a ledger a kept fold (appended's `keep`) may trail before it is written again.
KEEP_EVERY = 4 << 20
#: Bytes of the appended part of a ledger appended() reads and folds at a time.
READ_CHUNK = 8 << 20
#: Ledger bytes a call must have folded from nothing for its acc to be built again dense (_densified). 12-17 measured
#: (a separate process each, private bytes after gc and malloc_trim): a cold fold of filed.jsonl (56k rows) holds 450 MB,
#: the same rows unpickled 193 MB; filed-gale.jsonl 217 against 91 MB. The 160 MB of objects a fold makes are
#: the same either way: the cold parse's rows are spread through arenas it also filled with each line's discarded
#: parse, which no trim returns. CT_DENSE_FOLD=0: never.
DENSE_MIN = 16 << 20


def _dense_blob(acc):
    """`acc` pickled, for _appended to build it again from (one unpickle packs its objects together), or None when it
    should stay as it is: it is no dict (a set's or a list's order could change in the copy), will not pickle, or
    CT_DENSE_FOLD is 0. The copy has the same keys in the same order and equal values, and the strings compact() shared
    are still one object each (pickle's memo)."""
    if os.environ.get("CT_DENSE_FOLD", "1") in ("", "0") or type(acc) is not dict:
        return None
    try:
        return pickle.dumps(acc, protocol=pickle.HIGHEST_PROTOCOL)
    except Exception:
        return None


def _trim_heap():
    """Give the heap's free pages back (glibc malloc_trim) once a fold's old objects are gone."""
    try:
        import ctypes
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass


def _keep_path(keep, ledger):
    """Where appended's kept fold of `ledger` is: `keep` is (dir, the fold's source text), one file per
    ledger, its name carrying a hash of that text so changed fold code never reads an old one."""
    import hashlib
    return os.path.join(keep[0], f"{os.path.basename(ledger)}.{hashlib.sha256(keep[1].encode()).hexdigest()[:12]}.pickle")


def _keep_load(path, fh):
    """(inode, bytes read, tail, acc) of the fold kept at `path`, only while `fh`'s ledger still holds the
    bytes it was folded from (at least as long, the same last 64 bytes); else None."""
    try:
        with open(path, "rb") as f:
            ino, done, tail, acc = pickle.load(f)
        st = os.fstat(fh.fileno())
        if (done <= st.st_size and acc is not None
                and os.pread(fh.fileno(), len(tail), done - len(tail)) == tail):
            return ino, done, tail, acc
    except (OSError, EOFError, ValueError, TypeError, AttributeError, pickle.UnpicklingError):
        pass
    return None


def _keep_save(path, state):
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp, "wb") as f:
            pickle.dump(state, f, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, path)
    except OSError:
        pass


def drop_thread():
    """Forget this thread's folded accs (_READ entries): the next appended() call of this thread folds again from
    the kept fold or the ledger. For a pool thread that is done with a task and would else hold them until it dies."""
    me = threading.get_ident()
    for k in list(_READ):
        if k[2] == me:
            _READ.pop(k, None)


#: Serialises the folds of `shared` accs (appended).
_SHARED_LOCK = threading.RLock()


def shared_on():
    return os.environ.get("CT_SHARED_FOLDS", "1") not in ("", "0")


def compact(obj, memo):
    """`obj` (a ledger row: dicts, lists, strs and ints as json.loads makes them) rebuilt so that equal strings,
    dict keys and ints above 256 are one object, through `memo` ({value: its one object}). Each parsed line makes
    its own copy of every key and value, ~1.55M of the 1.8M str objects in the filed.jsonl fold were another's
    equal: a fold of 43k rows held 223 MB resident, 137 MB once its equal strings are shared (filed-gale 154 ->
    92 MB), and a pickle of shared strings is smaller (33 -> 19 MB) and loads shared. Equal in value, so nothing
    that reads the row can tell; the containers are new, the atoms shared."""
    t = type(obj)
    if t is str:
        return memo.setdefault(obj, obj)
    if t is dict:
        return {memo.setdefault(k, k) if type(k) is str else k: compact(v, memo) for k, v in obj.items()}
    if t is list:
        return [compact(v, memo) for v in obj]
    if t is int and obj > 256:
        return memo.setdefault(obj, obj)
    return obj


def compacted(acc, sample=12):
    """Whether the rows of the folded `acc` (a dict of dicts) already share their key strings: a few rows'
    equal keys being one object each says so (a fold kept before compact() was added holds a copy per row).
    An acc that is no dict of dicts, or is empty, has nothing to share."""
    if not isinstance(acc, dict):
        return True
    seen, n = {}, 0
    for row in acc.values():
        if not isinstance(row, dict):
            return True
        for key in row:
            if seen.setdefault(key, key) is not key:
                return False
        n += 1
        if n >= sample:
            break
    return True


def compact_changed(acc, base):
    """In dict `acc`, compact() each value that is not the object `base` holds under its key (a row a fold
    just replaced or added); the rest were compacted when they came."""
    memo = {}
    for k, v in list(acc.items()):
        if base.get(k) is not v and type(v) in (dict, list):
            acc[k] = compact(v, memo)


def appended(ledger, start, fold, keep=None, shared=False, compact_rows=False):
    """fold(acc, line) over each whole line of `ledger` (bytes, no newline)
    into acc = start(), carried from the last call with this `fold` so only
    the lines appended since are folded. A missing ledger is start().
    The acc is this thread's own (keyed by thread), so a caller may iterate
    it while another thread's call folds into its own. `shared` (a fold that
    only replaces keys of a flat dict, read by callers that change none): one acc for
    every thread, so the brief pool's threads hold one copy of a ~100 MB fold, not one each; lines
    appended are folded into a shallow copy that replaces it, so a caller iterating the
    acc it was given sees no change (CT_SHARED_FOLDS=0: per thread). `keep`: a dir where
    the folded acc is also kept between processes (a fresh process starts
    from it and folds only what was appended since; written again once it
    trails the ledger by KEEP_EVERY bytes): the acc must pickle. `compact_rows` (a shared fold that is a dict
    of json rows): the rows a call folds in, and a kept fold's every row once, are compact()ed, and a kept fold
    found uncompacted is written again compacted (CT_COMPACT_ROWS=0: not)."""
    if shared and shared_on():
        with _SHARED_LOCK:
            return _appended(ledger, start, fold, keep, (os.fspath(ledger), fold, None), True,
                             compact_rows and os.environ.get("CT_COMPACT_ROWS", "1") not in ("", "0"))
    return _appended(ledger, start, fold, keep, (os.fspath(ledger), fold, _thread_key()), False)


def _appended(ledger, start, fold, keep, k, copy, squeeze=False):
    try:
        sst = os.stat(ledger)
    except FileNotFoundError:
        _READ.pop(k, None)
        return start()
    hit = _READ.get(k)
    if hit and hit[4] == (sst.st_ino, sst.st_size, sst.st_mtime_ns) and hit[1] == sst.st_size:
        return hit[3]  # unmoved since the last fold: nothing appended
    try:
        fh = open(local_copy(ledger), "rb")
    except FileNotFoundError:
        _READ.pop(k, None)
        return start()
    with fh:
        st = os.fstat(fh.fileno())
        ino, done, tail, acc = (_READ.get(k) or (None, 0, b"", None))[:4]
        # What the rows of `acc` are compared with to find those this call folds in; {} when a kept fold's
        # rows each hold their own copy of every string, so all of them are compacted (and the fold written again).
        base, rewrite = acc, False
        # Not `ino`: the share's file is numbered afresh whenever the kernel forgets it (mirrored), which had the whole
        # ledger read off the share and folded again, its rows unmoved.
        if (acc is None or st.st_size < done
                or os.pread(fh.fileno(), len(tail), done - len(tail)) != tail):
            done, tail, acc = 0, b"", start()
            kept = keep and _keep_load(_keep_path(keep, ledger), fh)
            if kept:
                ino, done, tail, acc = kept
            _KEPT[k] = done
            base = acc
            if squeeze and kept and not compacted(acc):  # only a kept fold is looked at: rows folded since share per call
                base, rewrite = {}, True
        fh.seek(done)
        started = done
        # The appended bytes in chunks of READ_CHUNK, not whole: a cold fold of filed.jsonl held its 153 MB as one bytes object
        # beside the rows it made (12-11 profile: 146 MB at a unit's start). Each chunk is folded to its last newline; the
        # line it ends in is carried to the next, as a last line without its newline is no row yet.
        carry, last, copied = b"", tail, False
        while True:
            chunk = fh.read(READ_CHUNK)
            if not chunk:
                break
            if copy and acc is not None and not copied:
                acc = dict(acc)  # readers of the acc given before keep theirs, unchanged
                copied = True
            data = carry + chunk if carry else chunk
            end = data.rfind(b"\n") + 1
            # Line by line off `data`, not data[:end].split(): that was a copy of the appended bytes and a list of every
            # line of them.
            pos = 0
            while pos < end:
                nl = data.find(b"\n", pos, end)
                line = data[pos:nl]
                pos = nl + 1
                if line.strip():
                    fold(acc, line)
            carry = data[end:]
            done += end
            # The last 64 bytes of the bytes consumed so far, without joining them to all that was appended.
            if end:
                last = data[end - 64:end] if end >= 64 else (last + data[:end])[-64:]
    if squeeze and copy and acc is not None:
        compact_changed(acc, base)
    if squeeze and started == 0 and done >= DENSE_MIN:  # (squeeze: the caller says its rows are json, which a pickle gives back whole)
        # Folded whole from the ledger, not from a kept fold: its rows lie among the arenas of every line's discarded
        # parse (450 MB resident for 160 MB of rows). Built again from one pickle of it, with the old one freed first.
        blob = _dense_blob(acc)
        if blob is not None:
            acc = base = None
            acc = pickle.loads(blob)
            del blob
            _trim_heap()
    if keep and (rewrite or done - _KEPT.get(k, 0) >= KEEP_EVERY):
        _keep_save(_keep_path(keep, ledger), (st.st_ino, done, last, acc))
        _KEPT[k] = done
    _READ[k] = (st.st_ino, done, last, acc,
                # The ledger's own state, not its copy's: what the next call's stat is compared with.
                (sst.st_ino, sst.st_size, sst.st_mtime_ns) if done == sst.st_size else None)
    return acc


def derived(path, derive):
    """derive(the JSON in file `path`), parsed again only when its
    (mtime_ns, size) moved; a file changed within SETTLED seconds is
    parsed each call. Raises FileNotFoundError."""
    st = os.stat(path)
    stamp = (st.st_mtime_ns, st.st_size)
    k = (os.fspath(path), derive)
    hit = _DERIVED.get(k)
    if hit and hit[0] == stamp:
        return hit[1]
    with open(path, "rb") as f:
        value = derive(json.loads(f.read()))
    if time.time() - st.st_mtime > SETTLED:
        _DERIVED[k] = (stamp, value)
    else:
        _DERIVED.pop(k, None)
    return value


def save(path):
    """Write the settled dirs' listings and FACTS to `path`, for load() in
    the next process (a re-exec or the next slice) to start warm, and to `path`.sqlite (SHARED's layout) for the
    units, which read a dir of it at a time."""
    snap = {d: (key, names, {k: memo[k] for k in FACTS if k in memo}) for d, (key, names, memo) in list(_SEEN.items())}
    tmp = f"{os.fspath(path)}.{os.getpid()}.tmp"
    os.makedirs(os.path.dirname(os.fspath(path)) or ".", exist_ok=True)
    with open(tmp, "wb") as f:
        pickle.dump(snap, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, path)
    _save_shared(f"{os.fspath(path)}.sqlite", snap)


def _save_shared(path, snap):
    tmp = f"{path}.{os.getpid()}.tmp"
    try:
        if os.path.exists(tmp):
            os.unlink(tmp)
        conn = sqlite3.connect(tmp)
        try:
            conn.execute("CREATE TABLE dirs (d TEXT PRIMARY KEY, mt INTEGER, ct INTEGER, blob BLOB) WITHOUT ROWID")
            conn.executemany("INSERT INTO dirs VALUES (?, ?, ?, ?)",
                             ((os.fspath(d), key[0], key[1], pickle.dumps((names, facts), protocol=pickle.HIGHEST_PROTOCOL))
                              for d, (key, names, facts) in snap.items()))
            conn.commit()
        finally:
            conn.close()
        os.replace(tmp, path)
    except (sqlite3.Error, OSError):
        try:
            os.unlink(tmp)
        except OSError:
            pass


def load(path):
    """Take the listings save() wrote to `path` for each dir this process
    has not listed; each stands only while its dir_key is unmoved (seen)."""
    try:
        with open(path, "rb") as f:
            snap = pickle.load(f)
    except (OSError, EOFError, pickle.UnpicklingError, AttributeError, ValueError):
        return
    for d, hit in snap.items():
        _SEEN.setdefault(d, hit)
