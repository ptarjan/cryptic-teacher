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
on it is the dict it always was.
"""


class WordBuckets:
    """frozenset-like, for str members. `words` is any iterable of str."""

    def __init__(self, words):
        buckets = {}
        count = 0
        for w in words:
            if "\n" in w:
                continue  # a line's own text never holds one
            b = w.encode("utf-8", "surrogatepass")
            first = b[:1]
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
        held = self._buckets.get(b[:1])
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


class ShardRows(dict):
    """A sharded ledger's rows, each shard read the first time a key of it is touched.

    `convert(row)` makes the stored row the value (a tuple); keys are (puzzle id, entry id) tuples. Every
    dict operation is the dict's own once the shards it needs are in: a lookup, write, delete or pop of one key
    reads that key's shard first; every other operation reads them all."""

    def __init__(self, name, convert=tuple):
        super().__init__()
        self._name = name
        self._convert = convert
        self._read = set()
        self._whole = False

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
        if path.exists():
            for key, row in sharded_table._read(path).items():
                dict.__setitem__(self, tuple(key.split("/", 1)), self._convert(row))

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
        dict.__setitem__(self, key, value)

    def __delitem__(self, key):
        self._need(key)
        dict.__delitem__(self, key)

    def pop(self, key, *default):
        self._need(key)
        return dict.pop(self, key, *default)

    def setdefault(self, key, default=None):
        self._need(key)
        return dict.setdefault(self, key, default)

    # Anything else: every shard.
    def __iter__(self):
        self._all()
        return dict.__iter__(self)

    def __reversed__(self):
        self._all()
        return dict.__reversed__(self)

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
        return dict.keys(self)

    def values(self):
        self._all()
        return dict.values(self)

    def items(self):
        self._all()
        return dict.items(self)

    def copy(self):
        self._all()
        return dict(self.items())

    def update(self, *args, **kwargs):
        self._all()
        dict.update(self, *args, **kwargs)

    def clear(self):
        self._all()
        dict.clear(self)

    def popitem(self):
        self._all()
        return dict.popitem(self)
