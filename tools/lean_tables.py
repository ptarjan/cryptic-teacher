"""Tables a process asks a few questions of, held without building the whole table in memory.

WordBuckets: a set of words that answers `in`, truth, len() and iteration as a frozenset of the same
words does, but keeps them as one text per first letter ("\\nword\\nword\\n") and searches the one text a
question's first letter picks (a ~60 kB memmem, microseconds). The lexicon's ~190k words are ~20 MB as a
frozenset of strings and ~1.5 MB this way; the answers are the same however many are asked, so there is no
point at which it turns into the set.

ShardRows: the rows of a sharded ledger (tools/sharded_table.py) as the dict of {(puzzle id, entry id): row}
that load_source_table always gave, but a shard is read when a key of it is asked for, not at import. A
process that asks for one puzzle's rows reads one shard (~50 kB) instead of the whole ledger (~5 MB of files,
~10 MB of tuples); anything that needs every row (iteration, len, items) reads them all first, and from then
on it is the dict it always was. A process that outlives a move of its tree (a queue, and each unit it forks)
calls refresh() before it trusts the rows beside a file it has just read.
"""
import os
import time


class WordBuckets:
    """frozenset-like, for str members. `words` is any iterable of str."""

    def __init__(self, words):
        buckets = {}
        count = 0
        for w in words:
            if "\n" in w:
                continue  # a line's own text never holds one
            b = w.encode("utf-8", "surrogatepass")
            first = b[:2]
            held = buckets.get(first)
            if held is None:
                held = buckets[first] = bytearray(b"\n")
            held += b + b"\n"
            count += 1
        self._buckets = {k: bytes(v) for k, v in buckets.items()}
        self._count = count

    def __contains__(self, word):
        if not isinstance(word, str) or "\n" in word:
            return False
        b = word.encode("utf-8", "surrogatepass")
        held = self._buckets.get(b[:2])
        return held is not None and b"\n" + b + b"\n" in held

    def __bool__(self):
        return self._count > 0

    def __iter__(self):
        seen = set()
        for held in self._buckets.values():
            for w in held.decode("utf-8", "surrogatepass").split("\n")[1:-1]:
                if w not in seen:
                    seen.add(w)
                    yield w

    def __len__(self):
        return sum(1 for _ in self)


#: A folder's time younger than this may still gain a write under the same stamp (the kernel's clock ticks every few ms).
SETTLED_NS = 100_000_000


def _stamp(path):
    try:
        st = os.stat(path)
    except OSError:
        return None
    return st.st_mtime_ns, st.st_size, st.st_ino


class ShardRows(dict):
    """A sharded ledger's rows, each shard read the first time a key of it is touched.

    `convert(row)` makes the stored row the value (a tuple); keys are (puzzle id, entry id) tuples. Every
    dict operation is the dict's own once the shards it needs are in: a lookup, write, delete or pop of one key
    reads that key's shard first; every other operation reads them all.

    refresh() takes up the shards replaced on disk since they were read. This process's own edits stand over them.
    Iteration runs over the rows as they were when it began, so a refresh inside a loop over them is safe."""

    def __init__(self, name, convert=tuple):
        super().__init__()
        self._name = name
        self._convert = convert
        self._read = set()
        self._whole = False
        self._stamps = {}  # {shard: its file's stamp when read, None where there was none}
        self._keys = {}  # {shard: the keys its file gave}
        self._edits = {}  # {key: (value,), or () where this process took the row out}
        self._folder = None  # the folder's stamp at the last refresh that left nothing to look at again

    def _shard_of(self, key):
        import sharded_table
        if isinstance(key, tuple) and len(key) == 2 and all(isinstance(k, str) for k in key):
            return sharded_table.shard_of(key[0] + "/" + key[1])
        return None

    def _load_shard(self, shard):
        if shard in self._read:
            return
        self._read.add(shard)
        import sharded_table
        path = sharded_table.folder(self._name) / f"{shard}.json"
        self._stamps[shard] = _stamp(path)
        if path.exists():
            self._take(shard, sharded_table._read(path))

    def _take(self, shard, rows):
        rows = {tuple(key.split("/", 1)): self._convert(row) for key, row in rows.items()}
        self._keys[shard] = set(rows)
        for key, row in rows.items():
            dict.__setitem__(self, key, row)

    def refresh(self):
        """Read again each shard this process holds whose file was replaced since. One stat of the folder when nothing in it
        was: every writer replaces a file whole (json_merge.write_atomic, git), which moves the folder's own time. A file
        that is gone or half written (git moving the tree) keeps its held rows and is looked at again next time."""
        import sharded_table
        folder = sharded_table.folder(self._name)
        now = _stamp(folder)
        if now is None or now == self._folder:
            return
        settled = time.time_ns() - now[0] > SETTLED_NS
        for shard in list(self._read):
            path = folder / f"{shard}.json"
            stamp = _stamp(path)
            if stamp == self._stamps.get(shard):
                continue
            try:
                rows = sharded_table._read(path)
            except (OSError, ValueError):
                settled = False
                continue
            for key in self._keys.get(shard, ()):
                dict.pop(self, key, None)
            self._take(shard, rows)
            self._stamps[shard] = stamp
            for key, edit in self._edits.items():
                if self._shard_of(key) == shard:
                    if edit:
                        dict.__setitem__(self, key, edit[0])
                    else:
                        dict.pop(self, key, None)
        if self._whole:
            for path in sharded_table.files(self._name):
                self._load_shard(path.stem)  # a shard made since
        self._folder = now if settled else None

    def _held(self):
        """The rows held now, as a plain dict. (dict.copy asks a subclass for its keys(), which would ask this again.)"""
        return dict(dict.items(self))

    def _all(self):
        if self._whole:
            return
        import sharded_table
        for p in sharded_table.files(self._name):
            self._load_shard(p.stem)
        self._whole = True

    def _need(self, key):
        shard = self._shard_of(key)
        if shard is None:
            self._all()
        elif not self._whole:
            self._load_shard(shard)

    # One key: its shard.
    def __getitem__(self, key):
        self._need(key)
        return dict.__getitem__(self, key)

    def get(self, key, default=None):
        self._need(key)
        return dict.get(self, key, default)

    def __contains__(self, key):
        self._need(key)
        return dict.__contains__(self, key)

    def __setitem__(self, key, value):
        self._need(key)
        self._edits[key] = (value,)
        dict.__setitem__(self, key, value)

    def __delitem__(self, key):
        self._need(key)
        dict.__delitem__(self, key)
        self._edits[key] = ()

    def pop(self, key, *default):
        self._need(key)
        if dict.__contains__(self, key):
            self._edits[key] = ()
        return dict.pop(self, key, *default)

    def setdefault(self, key, default=None):
        self._need(key)
        if not dict.__contains__(self, key):
            self[key] = default
        return dict.__getitem__(self, key)

    # Anything else: every shard.
    def __iter__(self):
        self._all()
        return iter(list(dict.__iter__(self)))

    def __reversed__(self):
        self._all()
        return iter(list(dict.__reversed__(self)))

    def __len__(self):
        self._all()
        return dict.__len__(self)

    def __bool__(self):
        self._all()
        return dict.__len__(self) > 0

    def __eq__(self, other):
        self._all()
        return dict.__eq__(self, other)

    def __ne__(self, other):
        self._all()
        return dict.__ne__(self, other)

    __hash__ = None

    def __repr__(self):
        self._all()
        return dict.__repr__(self)

    def __or__(self, other):
        self._all()
        return dict.__or__(self, other)

    def __ror__(self, other):
        self._all()
        return dict.__ror__(self, other)

    def __ior__(self, other):
        self._all()
        return dict.__ior__(self, other)

    def keys(self):
        self._all()
        return self._held().keys()

    def values(self):
        self._all()
        return self._held().values()

    def items(self):
        self._all()
        return self._held().items()

    def copy(self):
        self._all()
        return self._held()

    def update(self, *args, **kwargs):
        for key, value in dict(*args, **kwargs).items():
            self[key] = value

    def clear(self):
        self._all()
        self._edits = {key: () for key in dict.__iter__(self)}
        dict.clear(self)

    def popitem(self):
        self._all()
        key, value = dict.popitem(self)
        self._edits[key] = ()
        return key, value


# ---------------------------------------------------------------------------------------------------------
# Tables of pairs and of keyed readings, held as text per first letter (see WordBuckets).

import json as _json
import re as _re

# A row is a key and a value that ends where a value ends (a line opening a nested object, `"a": {`, is not one).
_ROW = _re.compile(r'"(?:[^"\\]|\\.)*":\s.*[}\]"0-9el]')


class Raw(str):
    """A row's value as the JSON text the file holds, not yet parsed (TextMap stores it as it is)."""


_SPLIT = _re.compile(r'"((?:[^"\\]|\\.)*)":\s(.*)')


def json_rows(path, raw=False):
    """(key, value) of the flat JSON object at `path`, a row at a time. The shipped tables keep one
    row per line (json_merge.dump_lines), so each line is read alone and the whole object (a ~15 MB
    tree for a 2.6 MB file) is never built; a file of any other shape is read whole, with the same
    result json.loads gives, and a repeated key keeps the last value as there. `raw`: a line's value
    is given as its text (a Raw), not parsed."""
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    body = [l.strip().rstrip(",") for l in lines if l.strip()]
    if (len(body) >= 2 and body[0] == "{" and body[-1].strip(",") == "}"
            and all(_ROW.fullmatch(l) for l in body[1:-1])):
        for l in body[1:-1]:
            if raw:
                m = _SPLIT.fullmatch(l)
                yield (_json.loads(f'"{m[1]}"') if "\\" in m[1] else m[1]), Raw(m[2])
            else:
                (key, value), = _json.loads("{" + l + "}").items()
                yield key, value
    else:
        for key, value in _json.loads("\n".join(lines)).items():
            yield key, (Raw(_json.dumps(value, ensure_ascii=False)) if raw else value)


class PairText:
    """frozenset-like set of (str, str) pairs, `in` and truth as the set's; iteration, len and `|` read them
    all (as a set). One text per first letter of the first member, "\\nA\\tB\\n" a pair."""

    def __init__(self, pairs):
        buckets, odd, n = {}, set(), 0
        for a, b in pairs:
            n += 1
            if "\t" in a or "\n" in a or "\t" in b or "\n" in b:
                odd.add((a, b))
                continue
            ea = a.encode("utf-8", "surrogatepass")
            held = buckets.get(ea[:2])
            if held is None:
                held = buckets[ea[:2]] = bytearray(b"\n")
            held += ea + b"\t" + b.encode("utf-8", "surrogatepass") + b"\n"
        self._buckets = {k: bytes(v) for k, v in buckets.items()}
        self._odd = frozenset(odd)
        self._n = n

    def __contains__(self, pair):
        try:
            a, b = pair
        except (TypeError, ValueError):
            return False
        if not isinstance(a, str) or not isinstance(b, str):
            return False
        if "\t" in a or "\n" in a or "\t" in b or "\n" in b:
            return pair in self._odd
        ea = a.encode("utf-8", "surrogatepass")
        held = self._buckets.get(ea[:2])
        return held is not None and b"\n" + ea + b"\t" + b.encode("utf-8", "surrogatepass") + b"\n" in held

    def __bool__(self):
        return self._n > 0

    def _all(self):
        out = set(self._odd)
        for held in self._buckets.values():
            for line in held.decode("utf-8", "surrogatepass").split("\n")[1:-1]:
                a, _, b = line.partition("\t")
                out.add((a, b))
        return out

    def __iter__(self):
        return iter(self._all())

    def __len__(self):
        return len(self._all())

    def __or__(self, other):
        return self._all() | set(other)

    def __ror__(self, other):
        return set(other) | self._all()


class TextMap:
    """Mapping of str keys to JSON values, read by key from text per first letter; a repeated key keeps
    the last value, as a dict built in order does. `get` and `[]` parse the value afresh (a new dict each
    time); `keys`, iteration, len and `items` read every row."""

    def __init__(self, rows):
        buckets, odd = {}, {}
        for key, value in rows:
            if isinstance(value, Raw):
                text = str(value)
                if "\n" in text:
                    value, text = _json.loads(text), None
            else:
                text = _json.dumps(value, ensure_ascii=False)
            if "\t" in key or "\n" in key or text is None:
                odd[key] = _json.loads(text) if isinstance(value, Raw) else value
                continue
            ek = key.encode("utf-8", "surrogatepass")
            held = buckets.get(ek[:2])
            if held is None:
                held = buckets[ek[:2]] = bytearray(b"\n")
            held += ek + b"\t" + text.encode("utf-8", "surrogatepass") + b"\n"
        self._buckets = {k: bytes(v) for k, v in buckets.items()}
        self._odd = odd

    _MISSING = object()

    def get(self, key, default=None):
        if not isinstance(key, str):
            return default
        if "\t" in key or "\n" in key:
            return self._odd.get(key, default)
        ek = key.encode("utf-8", "surrogatepass")
        held = self._buckets.get(ek[:2])
        if held is None:
            return default
        want = b"\n" + ek + b"\t"
        at = held.rfind(want)
        if at < 0:
            return default
        start = at + len(want)
        return _json.loads(held[start:held.index(b"\n", start)].decode("utf-8", "surrogatepass"))

    def __getitem__(self, key):
        value = self.get(key, self._MISSING)
        if value is self._MISSING:
            raise KeyError(key)
        return value

    def __contains__(self, key):
        return self.get(key, self._MISSING) is not self._MISSING

    def __bool__(self):
        return bool(self._odd) or any(len(h) > 1 for h in self._buckets.values())

    def keys(self):
        seen = dict.fromkeys(self._odd)
        for held in self._buckets.values():
            for line in held.decode("utf-8", "surrogatepass").split("\n")[1:-1]:
                seen[line.partition("\t")[0]] = None
        return list(seen)

    def __iter__(self):
        return iter(self.keys())

    def __len__(self):
        return len(self.keys())

    def items(self):
        return [(k, self[k]) for k in self.keys()]


# ---------------------------------------------------------------------------------------------------------
# The built tables, kept between processes.

import hashlib as _hashlib
import os as _os
import pickle as _pickle
import tempfile as _tempfile
from pathlib import Path as _Path


def cache_dir():
    """$CT_LEAN_CACHE, else ~/.cache/cryptic-lean (read at each call, so a test can point it elsewhere)."""
    return _Path(_os.environ.get("CT_LEAN_CACHE") or _Path.home() / ".cache" / "cryptic-lean")


#: How many built tables of one name stay in the cache folder (the newest, by time last used).
KEEP_CACHED = 4


def cached(name, files, build):
    """build(), kept in cache_dir()/<name>.pickle keyed on the bytes of `files` (every file the value is
    computed from, this module and the caller's own file included, so an edited input or reader can never
    be served a stale table). Reading the lean tables from rows of JSON costs ~0.3-1 s each; a cached one
    is a few ms. A missing or unreadable or unwritable cache just means building. `build` raising raises."""
    h = _hashlib.sha256()
    for f in [*files, _Path(__file__)]:
        f = _Path(f)
        h.update(f.name.encode() + b"\0")
        h.update(f.read_bytes() if f.exists() else b"-")
        h.update(b"\0")
    key = h.hexdigest()
    # The key is in the file name: trees on different revisions each keep their own file, so they never
    # rebuild each other's. The newest KEEP_CACHED of a name are kept (a hit refreshes its time).
    path = cache_dir() / f"{name}-{key[:24]}.pickle"
    try:
        with open(path, "rb") as fh:
            held = _pickle.load(fh)
        if held[0] == key:
            try:
                _os.utime(path)
            except OSError:
                pass
            return held[1]
    except Exception:  # a torn, foreign or stale file is no reason to stop: build it
        pass
    value = build()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = _tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        with _os.fdopen(fd, "wb") as fh:
            _pickle.dump((key, value), fh, protocol=_pickle.HIGHEST_PROTOCOL)
        _os.replace(tmp, path)
        old = sorted(path.parent.glob(f"{name}-*.pickle"), key=lambda q: q.stat().st_mtime, reverse=True)
        for q in old[KEEP_CACHED:]:
            try:
                q.unlink()
            except OSError:
                pass
    except OSError:
        pass
    return value
