#!/usr/bin/env python3
"""The per-entry ledgers kept as a folder of small shard files, not one big file.

    tools/data/source_clue_wrong/<shard>.json
    tools/data/blog_disagree/<shard>.json
    tools/data/source_answer_wrong/<shard>.json

Each was one 1-2 MB object that a burn run rewrote many times a day, and git
stores a whole new blob per change: the two were the biggest source of repo
growth. A row lives in the shard its puzzle id picks (shard_of), so a commit
touching a few puzzles rewrites a few tens of kB.

A shard is "<series>-<bucket>[-<part>]": the id's series, its number divided into
buckets of BUCKET[series] (BUCKET_DEFAULT where unlisted), zero padded, and the part of
the bucket, PART numbers wide, so `times-18749/3-down` is in `times-18-2.json` and
`azed-82/32-across` in `azed-00.json`. The rule depends only on the key, so every writer agrees where a
row goes and a merge never sees one row in two files. Every shard is a flat
object keyed "puzzle id/entry id", one row per line (json_merge.dump_lines), and
merged per key by .gitattributes' json-keys driver.

load(name) is the whole table; of_puzzle(name, id) is the rows of the one shard that holds
that puzzle's, for a caller that looks up one puzzle (the whole table is hundreds of files
to parse); update(name, {key: row, or None to drop it}) changes
those rows and no others. For a table not sharded they read and write the one
file tools/data/<name>.json, so a caller needs not know.

The burn runs 20-odd puzzles in one tree, each filing rows of these tables, so a
writer never puts back a whole table it read earlier: that took out every row a
sibling, in any shard, had filed since the read (12-10: times-23246, 20993, 24375:
one check said "filed", the next "clue changed under an annotation"). update()
reads, changes and writes under locked(), which every other read-then-write of
these files takes too (tools/own_rows.py, merge_held_rows.py, the burn's sync).
save(name, rows) replaces the whole table: for re-cutting shards, and tests.
"""
import contextlib
import json
import os
import re
from pathlib import Path

#: Read at each call, so a test that points it at a temp folder never touches the real tables.
DATA = Path(__file__).resolve().parent / "data"
#: The ledgers kept as folders.
SHARDED = ("source_clue_wrong", "blog_disagree", "source_answer_wrong")
#: Numbers per shard: times is most of both ledgers.
BUCKET = {"times": 1000}
BUCKET_DEFAULT = 5000
#: Puzzle numbers per file: each bucket is cut into equal parts this wide. Part 0 keeps the
#: bucket's name, the others add "-1", "-2"... One width per series (PART, or PART_OF's), small
#: enough that no file nears check_file_sizes' 512 KB: cutting only the shards that had filled let
#: five fill in turn, and each time the burn's commits went out without their rows. To change it, load() and
#: save() every table with the old rule's files in place, and the repair queue, whose shards are cut by
#: the same rule (shape_queue.load_all() and save_all()); a commit made before the change is
#: folded into the new files where it replays (tools/legacy_table.py), but only by a tree on the
#: new code: reload the burn first thing after the push. One commit replayed by the old code (12-21,
#: 8cb4e517150) put 88 emptied files back whole beside the new ones; save(name, load(name)) drops them.
PART = 250
#: A series whose rows crowd some numbers is cut finer: at 250 the Nation's archive pages took
#: nation-00 past the limit, and telegraph-00-6 and sundaytimes-00-4 came near it. The Listener's clue notes
#: took listener-00-15 past it, and pushes made side by side kept meeting in its few files.
PART_OF = {"listener": 50, "nation": 50, "sundaytimes": 50, "telegraph": 50}
_ID = re.compile(r"([a-z][a-z0-9]*)-(\d+)")


def shard_of(key):
    """The shard name ("times-18") of a key "<puzzle id>[/<entry id>]"."""
    m = _ID.fullmatch(key.split("/", 1)[0])
    if not m:
        return "other"
    series, num = m.group(1), int(m.group(2))
    bucket = BUCKET.get(series, BUCKET_DEFAULT)
    shard = f"{series}-{num // bucket:02d}"
    part = num % bucket // PART_OF.get(series, PART)
    return f"{shard}-{part}" if part else shard


def sharded(name):
    return name in SHARDED


def folder(name, data=None):
    return Path(data or DATA) / name


def files(name, data=None):
    """The files holding table `name`, sorted."""
    if not sharded(name):
        p = Path(data or DATA) / f"{name}.json"
        return [p] if p.exists() else []
    d = folder(name, data)
    return sorted(d.glob("*.json")) if d.is_dir() else []


def rel_paths(name):
    """The repo-relative glob/path that names table `name`'s file(s)."""
    return f"tools/data/{name}/*.json" if sharded(name) else f"tools/data/{name}.json"


def table_of(rel):
    """The table a repo-relative path `tools/data/...` is a file of, or None."""
    m = re.fullmatch(r"tools/data/(\w+?)(?:/[\w\-]+)?\.json", rel)
    if not m:
        return None
    name = m.group(1)
    is_shard = rel.count("/") == 3
    return name if is_shard == sharded(name) else None


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load(name, data=None):
    """Table `name` whole: {"puzzle id/entry id": row}."""
    rows = {}
    for p in files(name, data):
        rows.update(_read(p))
    return rows


def of_puzzle(name, pid, data=None):
    """The rows of table `name` that puzzle `pid`'s are among: its one shard ({} when there
    is none), so another puzzle's row missing here says nothing. Read from disk each call: a
    sibling run files rows between two calls."""
    if not sharded(name):
        return load(name, data)
    try:
        return _read(folder(name, data) / f"{shard_of(str(pid))}.json")
    except FileNotFoundError:
        return {}


def split(rows):
    """{shard: {key: row}} of a table's rows."""
    out = {}
    for k, v in rows.items():
        out.setdefault(shard_of(k), {})[k] = v
    return out


@contextlib.contextmanager
def locked(data=None):
    """Exclusive hold on every table of the folder `data`, for a read-then-write. The
    lock is on the folder itself: nothing to create or ignore, the same for every
    process in the tree whatever its TMPDIR, and a shell takes it too (`exec 6<tools/data
    && flock 6`). Not re-entrant: never call update() or save() inside it."""
    try:
        import fcntl   # POSIX only: the desktop's OCR code runs on Windows
    except ImportError:
        yield
        return
    data = Path(data or DATA)
    data.mkdir(parents=True, exist_ok=True)
    fd = os.open(data, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def update(name, changed, data=None):
    """Set each key of `changed` in table `name` to its row, or drop it where that is
    None; every other row stays as the files have it now. Returns the paths written."""
    if not changed:
        return []
    with locked(data):
        if sharded(name) and (written := _update_shards(name, changed, data)) is not None:
            return written
        held = {p: _read(p) for p in files(name, data)}   # what load() reads, each file's own
        rows = {}
        for part in held.values():
            rows.update(part)
        rows.update(changed)
        return _save(name, {k: v for k, v in rows.items() if v is not None}, data, held)


def _update_shards(name, changed, data):
    """update() on the shards the changed keys pick, the others unread (a puzzle's few rows are in one shard of
    ~560), the lock held. None, with nothing written, when a key to drop is not in its shard: it may stand in a file
    an older rule cut, which only a read of the whole table finds."""
    from json_merge import dump_lines, write_atomic
    d = folder(name, data)
    new = {}
    for shard, part in split(changed).items():
        p = d / f"{shard}.json"
        was = _read(p) if p.exists() else {}
        if any(row is None and key not in was for key, row in part.items()):
            return None
        rows = {k: v for k, v in {**was, **part}.items() if v is not None}
        if rows != was:
            new[p] = rows
    d.mkdir(parents=True, exist_ok=True)
    for p, rows in new.items():
        if rows:
            write_atomic(p, dump_lines(rows))
        else:
            p.unlink()
    return list(new)


def changes(before, after):
    """What update() takes to turn the rows `before` into `after`."""
    return {**{k: None for k in before if k not in after},
            **{k: v for k, v in after.items() if k not in before or before[k] != v}}


def save(name, rows, data=None):
    """Replace the whole of table `name` by `rows`, whatever it holds now. A writer
    of some rows calls update()."""
    with locked(data):
        return _save(name, rows, data)


def _save(name, rows, data, held=None):
    """Write table `name` as `rows`, the lock held: a shard whose rows are unchanged is
    not touched, a shard with none left is removed. Returns the paths written. `held` ({path:
    its rows}) is every file as the caller read it under this same lock, not read again."""
    from json_merge import dump_lines, write_atomic
    data = Path(data or DATA)
    if not sharded(name):
        p = data / f"{name}.json"
        write_atomic(p, dump_lines(rows))
        return [p]
    d = folder(name, data)
    d.mkdir(parents=True, exist_ok=True)
    wanted = split(rows)
    written = []
    for shard, part in wanted.items():
        p = d / f"{shard}.json"
        was = held.get(p) if held is not None else _read(p) if p.exists() else None
        if was != part:
            write_atomic(p, dump_lines(part))
            written.append(p)
    for p in d.glob("*.json"):
        if p.stem not in wanted:
            p.unlink()
            written.append(p)
    return written
