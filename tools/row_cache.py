"""A per-file pass over the corpus that parses only the files it has not seen.

    rows = row_cache.cached_map("index_row", index_row, paths, deps=deps, prepare=prepare)
    # == parallel.pmap(index_row, paths)

reindex() and difficulty.all_scores() each read all ~45k puzzle files, and
every job start whose tree moved ran them: minutes of CPU to re-derive rows
for files that had not changed. A row here is stored under a key of
  - the code the function reaches (code_reach.text_key over `fn`, plus `roots`),
  - the file's path under the repo and its git blob sha (puzzle_integrity's
    listing(), read off git's index; a dirty or untracked file is hashed),
  - `salt`, for an input shared by every row (a data file's hash),
so a row is reused exactly when the code and the file are those it was made
from. What a row reads besides its file, per row (a sidecar's line for the
puzzle's id, a generated file the call writes), is `deps(path, row)`: taken
when the row is made, taken again before it is reused, and the row is made
afresh when the two differ.

`prepare()` runs only when some row is missing, before the workers fork:
the place to load what only a miss needs (the lexicon, wordnet).

A map with `stale_ok` (puzzle_integrity's) also keeps, per file, a pointer to
the last row made for it; a code change then leaves the answer complete from
the older rows while fresh ones are made, deadline by deadline.

The store is one sqlite file under the git common dir, shared by every
worktree of the checkout and by nothing else (a fresh clone, CI, starts
empty). Outside a git checkout, or when the store cannot be opened, the map
runs in full and says why on stderr. Rows unused for PRUNE_DAYS are dropped; under CI
(KEEP_NEWEST) a map that makes rows under a new code key also deletes the key it made before.
A shared checkout's store holds many codes, all in use the same day, so elsewhere it is bounded by
last use instead: KEEP_CODES code keys a map and MAX_BYTES in all (_bound).
Under CI, a map's rows a code change left cold are made a part to a job (tools/row_share.py).
"""
import contextlib
import gc
import hashlib
import json
import os
import pickle
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

import budget
import code_reach
import gitio
import parallel
import puzzle_paths
import unit_more

PRUNE_DAYS = 3
#: The code keys a map keeps in a shared checkout's store, by last use: this code, and two
#: worktrees' or the code before an edit. (A `stale_ok` map's older keys still hold rows it answers
#: with, so only MAX_BYTES drops them.)
KEEP_CODES = 3
#: The most the pages holding rows come to; over it the least recently used code key goes. One code of
#: puzzle_integrity's _file_row is ~600 MB of pages (a 1.3 kB row takes a page of its own here) and the
#: other maps' together ~200 MB, so this holds the current code's maps and two older codes of the big
#: one, and leaves _shrink's VACUUM (twice this) room on a disk with 6 GB free.
MAX_BYTES = 5 * 1024 ** 3 // 2
#: Free pages left in the file to be used again, not handed back to the disk at once.
SLACK_BYTES = 256 * 1024 ** 2
#: Pages handed back per write transaction (16 MB at sqlite's 4096), so others write in between.
VACUUM_PAGES = 4096
#: The most missing rows made between deadline checks, under a deadline
#: (tools/budget.py): enough for every worker. Each batch is also cut to the
#: rows the time left holds at the pace measured so far (batch_size), so a stop
#: lands at the deadline, not a batch past it: 1024 cold puzzle views took
#: ~2 minutes at nice 19, and the burn's re-plan was killed waiting on one.
BATCH = 1024
#: The first batch, which measures the pace.
FIRST_BATCH = 64
#: Without a deadline, a map that is missing more rows than this makes and stores them COLD_BATCH at a time
#: instead of all at once: a cold run (the deploy's, ~15 minutes) that is stopped part way (its annotation
#: check failed, a runner died) keeps what it made, so the next run starts where it stopped, not at nothing.
COLD_MISSING = 8192
COLD_BATCH = 8192
#: A map this many seconds from its last row, at the pace measured, makes it though its deadline has passed:
#: the caller of one that stops goes without its whole answer. A burn re-plan lost its showcase to 248 rows
#: of 104,885, about 2 s of work (12-23).
NEARLY_DONE_S = 10


def batch_size(left, per_row):
    """Rows for the next batch: what `left` seconds hold at `per_row` seconds a
    row, at least one, at most BATCH."""
    if per_row <= 0:
        return BATCH
    return max(1, min(BATCH, int(max(left, 0) / per_row)))
#: The store; None finds it under the git common dir. Tests set it.
STORE = None
#: Env naming the store file when it is not under the git common dir.
STORE_ENV = "CT_ROWS_STORE"


def _store():
    if STORE is not None:
        return Path(STORE)
    if os.environ.get(STORE_ENV):
        # CI: a fresh clone has no store under .git, so the integrity job keeps its own in the
        # cache directory its workflow saves (without it every run made all ~55k rows afresh, 217 s).
        path = Path(os.environ[STORE_ENV]).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        return path
    root = puzzle_paths.ROOT
    out = subprocess.run(["git", "-C", str(root), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                         check=False, capture_output=True, text=True)
    if out.returncode:
        raise OSError(f"no git checkout at {root}: {out.stderr.strip()}")
    return Path(out.stdout.strip()) / "ct-rows.sqlite"


#: {map: the hash of its code} of the maps this process has asked of a store of CI's own.
_noted = {}


def _note_code(code):
    """Beside a store named by STORE_ENV, `<store>.key`: the code every row of this process's maps is made by. The
    workflow puts it in the name it saves the store as. Named by one source file's hash and the hour, a store
    whose rows a change elsewhere had voided found its name taken, was not saved, and the next pushes of that
    hour each made all ~111k rows again: 265 s, five runs of 2026-12-22."""
    if STORE is None and os.environ.get(STORE_ENV):
        path = _store()
        # A map's rows reach other maps' (a VIEWED map's, the view digests): the name holds each, in map order.
        _noted[code.split(":", 1)[0]] = hashlib.sha1(code.encode()).hexdigest()
        path.with_name(path.name + ".key").write_text("-".join(_noted[m] for m in sorted(_noted)))


ROWS_TABLE = ("CREATE TABLE IF NOT EXISTS rows(key TEXT PRIMARY KEY, val BLOB, deps BLOB, used INTEGER)"
              " WITHOUT ROWID")


def _open():
    conn = sqlite3.connect(_store(), timeout=600)
    # A new store can hand free pages back a few at a time; only takes hold before the first table
    # (an older store is converted by _shrink's VACUUM).
    conn.execute("PRAGMA auto_vacuum=INCREMENTAL")
    conn.execute("PRAGMA journal_mode=WAL")
    # Under CI the machine is gone when the job is, and a sync there waited for the gigabytes the checkout and the
    # caches had left unwritten (2.6 s for 259 rows). A process that dies loses nothing by it, only a machine that does.
    conn.execute(f"PRAGMA synchronous={'OFF' if KEEP_NEWEST else 'NORMAL'}")
    conn.execute("PRAGMA journal_size_limit=268435456")  # a checkpointed -wal is cut back to 256MB
    conn.execute(ROWS_TABLE)
    return conn


PRUNE_BATCH = 2000


def _prune(conn, cutoff):
    """Drop rows used before cutoff, PRUNE_BATCH keys per transaction.

    One DELETE over a store of tens of gigabytes keeps every freed page in the
    WAL until it commits (21GB seen); a batch per key range commits, then
    checkpoints, so the WAL stays small and a killed prune keeps its progress."""
    # The key reached is kept (table prune_at, with its cutoff) in the batch's
    # own transaction: a prune the caller's timeout kills used to start over
    # at the first key on the next call, re-reading the whole store (7.6GB)
    # every call for as long as no call lived to the end of it.
    conn.execute("CREATE TABLE IF NOT EXISTS prune_at(cutoff INTEGER, lo TEXT)")
    saved = conn.execute("SELECT cutoff, lo FROM prune_at").fetchone()
    lo = saved[1] if saved and saved[0] == cutoff else None
    while True:
        args = (lo,) if lo is not None else ()
        row = conn.execute(f"SELECT max(key) FROM (SELECT key FROM rows {'WHERE key > ?' if args else ''}"
                           f" ORDER BY key LIMIT {PRUNE_BATCH})", args).fetchone()
        hi = row[0]
        if hi is None:
            with conn:
                conn.execute("DELETE FROM prune_at")
            return
        with conn:
            conn.execute("DELETE FROM rows WHERE used < ?" + (" AND key > ?" if args else "") + " AND key <= ?",
                         (cutoff, *args, hi))
            conn.execute("DELETE FROM prune_at")
            conn.execute("INSERT INTO prune_at VALUES(?,?)", (cutoff, hi))
        conn.execute("PRAGMA wal_checkpoint(PASSIVE)")
        lo = hi


#: Keep only the newest code key's rows of each map (see _note_newest). On under CI, where one
#: checkout runs one code and the store is saved to a cache after every run; a developer's store is
#: shared by worktrees on different code, each of which would delete the others' rows.
KEEP_NEWEST = bool(os.environ.get("CI"))


def _note_newest(conn, marker, row, prefix, today):
    """Record `prefix` as the newest code key of the map `marker` names (row `C:<map>:<roots>`,
    in the caller's transaction); the key it replaces, or None. `row` is the marker's (val, used),
    read by the caller BEFORE its transaction: one that reads first and then writes fails at once
    with "database is locked" when another process is writing, whatever the connection's timeout.

    A cold code made ~100k rows a map and every deploy of a changing hint code made one: the saved
    store held 91 older keys (1985 of 2764 MB) that nothing reads again, and each job restored and
    saved them (~75 s). The pruning by age (PRUNE_DAYS) cannot tell them from a key in use. A
    `stale_ok` map keeps its older rows on purpose and writes no marker."""
    old = pickle.loads(row[0]) if row else None
    if old != prefix or row[1] != today:
        conn.execute("INSERT OR REPLACE INTO rows VALUES(?,?,?,?)", (marker, pickle.dumps(prefix), b"", today))
    return old if old != prefix else None


def _drop_prefix(conn, prefix):
    """Delete every row stored under the code key `prefix`, PRUNE_BATCH keys per transaction
    (as _prune does, so the WAL stays small)."""
    lo = prefix + ":"
    while True:
        with conn:
            n = conn.execute("DELETE FROM rows WHERE key IN (SELECT key FROM rows WHERE key >= ? AND key < ?"
                             " LIMIT ?)", (lo, lo[:-1] + ";", PRUNE_BATCH * 10)).rowcount
        conn.execute("PRAGMA wal_checkpoint(PASSIVE)")
        if n == 0:
            return


#: The code prefixes this process has asked for: _bound never drops them.
_asked = set()


def _used(conn, mapped, prefixes):
    """Record that the code keys `prefixes` of the map `mapped` were used now (table `codes`), to the
    second: every row of every code in a busy checkout is used the same day."""
    _asked.update(prefixes)
    now = time.time()
    with conn:
        conn.execute("CREATE TABLE IF NOT EXISTS codes(prefix TEXT PRIMARY KEY, map TEXT, used REAL)")
        conn.executemany("INSERT OR REPLACE INTO codes VALUES(?,?,?)", ((p, mapped, now) for p in prefixes))


def _stored_prefixes(conn):
    """Every code prefix with rows: a seek per prefix, not a scan."""
    lo = ""
    while (key := conn.execute("SELECT min(key) FROM rows WHERE key >= ?", (lo,)).fetchone()[0]) is not None:
        if re.match("[0-9a-f]{16}:", key):
            yield key[:16]
            lo = key[:16] + ";"
        elif key[1:2] == ":":   # the pointers (L:) and markers (C:), passed over whole
            lo = key[0] + ";"
        else:                   # a legacy bare sha1
            lo = key + "\0"


def _bytes(conn):
    """(bytes of the pages holding rows, bytes of free pages) in the store."""
    size, pages, free = (conn.execute(f"PRAGMA {name}").fetchone()[0]
                         for name in ("page_size", "page_count", "freelist_count"))
    return size * (pages - free), size * free


def _drop_code(conn, prefix):
    _drop_prefix(conn, prefix)
    with conn:
        conn.execute("DELETE FROM codes WHERE prefix=?", (prefix,))


def _bound(conn, mapped, stale_ok=False):
    """Bound a shared checkout's store: the map `mapped` keeps its KEEP_CODES last used codes, then
    whole codes go, least recently used first, until the rows fit MAX_BYTES, and the file shrinks.
    A code this process asked for stays. A process still reading a dropped code makes those rows
    again (_reached), and one still writing it just stores rows the next bound drops."""
    if not stale_ok:
        for prefix, in conn.execute("SELECT prefix FROM codes WHERE map=? ORDER BY used DESC LIMIT -1 OFFSET ?",
                                    (mapped, KEEP_CODES)).fetchall():
            if prefix not in _asked:
                _drop_code(conn, prefix)
    if _bytes(conn)[0] > MAX_BYTES:
        known = [p for p, in conn.execute("SELECT prefix FROM codes ORDER BY used")]
        # A code no `codes` row names was last used by code from before the table: oldest of all.
        for prefix in [p for p in _stored_prefixes(conn) if p not in set(known)] + known:
            if prefix in _asked:
                continue
            _drop_code(conn, prefix)
            if _bytes(conn)[0] <= MAX_BYTES:
                break
    _shrink(conn)


def _shrink(conn):
    """Hand the store's free pages back to the disk, once they pass SLACK_BYTES."""
    live, free = _bytes(conn)
    if free <= SLACK_BYTES:
        return
    if conn.execute("PRAGMA auto_vacuum").fetchone()[0] != 2:
        # Once per older store. VACUUM writes the live rows twice over (a temp file, then the WAL) and
        # holds the write lock meanwhile, so only after the drop, and only with the room for it. Without
        # the room the free pages are still used again: the file stops growing.
        need = 2 * live + SLACK_BYTES
        if min(shutil.disk_usage(d).free for d in (_store().parent, tempfile.gettempdir())) < need:
            return
        conn.execute("PRAGMA auto_vacuum=INCREMENTAL")
        conn.execute("VACUUM")
    else:
        for _ in range(free // (conn.execute("PRAGMA page_size").fetchone()[0] * VACUUM_PAGES) + 1):
            conn.executescript(f"PRAGMA incremental_vacuum({VACUUM_PAGES})")
            conn.execute("PRAGMA wal_checkpoint(PASSIVE)")
    conn.execute("PRAGMA wal_checkpoint(PASSIVE)")   # the file is cut as the WAL is copied into it


def _blobs(paths, listed=None):
    """{path: git blob sha} for each path, off `listed`
    (puzzle_integrity.listing(), read here unless the caller holds it)."""
    import puzzle_integrity  # lazy: it imports fetch_puzzle, which imports this
    root = puzzle_paths.PUZZLE_DIR.parent  # what listing() names files under
    if listed is None:
        listed = puzzle_integrity.listing()
    rels = puzzle_paths.relatives(paths, root)
    return {p: listed.get(rels[p]) or _blob_sha(p) for p in paths}


def vouched(paths):
    """cached_map's `listed`, {name under the repo root: git blob sha}, of each of `paths` whose file git's
    index vouches for: its mtime and size are those the index recorded, so it is not opened (a new or edited
    file is left to be hashed). Unlike puzzle_integrity.listing() it stats these paths alone, not the corpus.
    None outside a git checkout, where the store has no home either."""
    root = puzzle_paths.PUZZLE_DIR.parent
    want = {rel: p for p, rel in puzzle_paths.relatives(paths, root).items() if rel}
    if not want:
        return {}
    listed = {}
    try:
        # An entry as new as the index may have been rewritten within the same tick: not vouched for.
        index = os.stat(Path(root, gitio.out("rev-parse", "--git-path", "index", repo=root).strip())).st_mtime_ns
        listing = gitio.out("ls-files", "-z", "-s", "--debug", "--", os.path.commonpath(list(want)), repo=root,
                            text=False)
        for _, blob, name, mtime, _, size in gitio.index_entries(listing):
            name = os.fsdecode(name)
            if (p := want.get(name)) is None or mtime >= index:
                continue
            sig = _sig(p)
            if sig and sig[0] == mtime and sig[1] & 0xFFFFFFFF == size:
                listed[name] = blob.decode()
    except (OSError, subprocess.CalledProcessError):
        return None
    return listed


#: Seconds a file counts as just written: its row is checked by hash, not stat.
RECENT_S = 600


def _sig(path):
    """(mtime ns, size, inode) of path, or None if it is gone."""
    try:
        st = path.stat()
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_size, st.st_ino)


def _blob_sha(path):
    import puzzle_integrity  # lazy, as in _blobs
    return puzzle_integrity._blob_sha(path)


def _legacy_key(code, path, blob):
    """The key rows were stored under before 2026-10-15: a bare sha1, which
    scatters one run's rows over the whole store."""
    name = puzzle_paths.relative(path, puzzle_paths.ROOT) or puzzle_paths.real(path)
    return hashlib.sha1(f"{code}\0{name}\0{blob}".encode()).hexdigest()


def _prefix(code):
    return hashlib.sha1(code.encode()).hexdigest()[:16]


def _key(code, path, blob):
    """`<code prefix>:<legacy key>`: every row one code made sorts together,
    so a map reads its rows in one range scan. Point lookups of ~55k sha1
    keys in a store of gigabytes cost a random page read each, ~10s per 900
    keys on a loaded host: most of a warm puzzle_integrity run (2026-10-15)."""
    return f"{_prefix(code)}:{_legacy_key(code, path, blob)}"


def _keys(code, blobs):
    """{path: _key(code, path, blob)} for {path: blob}: the prefix hashed once, each name asked once."""
    lead, code = _prefix(code) + ":", code.encode() + b"\0"
    rels = puzzle_paths.relatives(blobs, puzzle_paths.ROOT)
    return {p: lead + hashlib.sha1(code + f"{rels[p] or puzzle_paths.real(p)}\0{b}".encode()).hexdigest()
            for p, b in blobs.items()}


#: A map over this many files or fewer asks for its own: their rows by key and their blobs by hashing them, not
#: every row its code has stored (~110k, 100 MB) and every name in git's index (12-24: a re-plan's handful of
#: changed files cost both, twice over with the view digests).
FEW = 500


#: How many missing keys are looked up under their legacy key before the
#: rest are: a new code has no legacy rows, and looking up all ~55k of them
#: would cost minutes for nothing.
LEGACY_PROBE = 200


def _lookup(conn, code, keys, vals=True):
    """({key: (val, deps, used)}, {key: legacy key}) for the wanted keys
    (the values of `keys`) stored under `code`: one range scan, then, for
    keys it lacks, their legacy keys if a probe of LEGACY_PROBE finds any.
    A row found only under its legacy key has used None, to be written anew.
    Without `vals` every val is None: a lazy map reads each row's val as it
    is reached (_reached), since even held squeezed the ~70k of them (390MB
    of pickles) kept every blog_facts process in its tree at 400-500MB:
    freed, the heap they took never went back."""
    lo = _prefix(code) + ":"
    want = set(keys.values())
    col = "val" if vals else "NULL"
    if len(want) <= FEW:
        stored = {k: (v, d, u) for k, v, d, u in conn.execute(
            f"SELECT key, {col}, deps, used FROM rows WHERE key IN ({','.join('?' * len(want))})", sorted(want))}
    else:
        stored = {k: (v, d, u) for k, v, d, u in conn.execute(
            f"SELECT key, {col}, deps, used FROM rows WHERE key >= ? AND key < ?", (lo, lo[:-1] + ";")) if k in want}
    legacy = {k: k[len(lo):] for k in want if k not in stored}
    names = list(legacy.values())
    found = {}
    parts = [names[:LEGACY_PROBE]] + [names[i:i + 900] for i in range(LEGACY_PROBE, len(names), 900)]
    for n, part in enumerate(p for p in parts if p):
        if n and not found:
            break
        found.update((k, (v, d)) for k, v, d in conn.execute(
            f"SELECT key, {col}, deps FROM rows WHERE key IN ({','.join('?' * len(part))})", part))
    moved = {}
    for k, old in legacy.items():
        if old in found:
            stored[k] = (*found[old], None)
            moved[k] = old
    return stored, moved


def data_files(name, roots):
    """The tools/data files (not folders) that code `roots` (in module
    `name`) reach, as Paths: each is hashed into every row's key by
    cached_map, so a new data-file read is keyed without being declared.
    A folder a row reads one file of must come through deps(). A file read
    only through a DERIVED definition is left out: that definition's output
    keys the row instead."""
    return keyed_inputs(name, roots)[0]


#: Definitions whose output, not the data files behind them, keys a row that
#: reaches them. build_abbreviations.table() is built from blocks.json's clue
#: counts (only whether a sense has a clue at all), and the blog-facts unit
#: commits a new blocks.json each run: keyed on the file's bytes, every
#: index_row, difficulty, blog_facts and puzzle_integrity row (~55k each) was
#: made again after each one, though the table rarely moves (2026-10-15).
DERIVED = {"build_abbreviations.table": lambda: __import__("build_abbreviations").table()}


#: Definitions a map's rows reach whose code is left out of the row key, because each row
#: carries their code key in its deps() instead, and only where they can run: {(module,
#: function): the definitions}. index_build.index_row reaches the shape detectors (about
#: 400 definitions, the rules that edit most) through shape_queue.hidden, which runs them
#: only for a puzzle the repair queue lists, a few hundred of ~70k. index_row_deps adds
#: verdict_code() to the deps of exactly those rows, so a rule edit re-makes their rows and
#: leaves every other row as it was (a puzzle with no listed clue has no verdict to change).
#: row_cache.verdict_code is the machinery that finds that key, not what a row is made of.
#: solver_pick.load reads the picks, which the daily ratings add puzzles to: index_row_deps carries what the
#: table says of the row's own puzzle. Keyed on its bytes, all ~111k rows were made again after each daily
#: commit (120 to 220 s in every job that builds the index, 2026-12-22).
#: shape_queue._listed_by_puzzle reads the repair queue: all a row takes of it is its own puzzle's entry (shape_queue.listed),
#: and that entry is in its deps (shape_queue.listed_ids). How the shards are listed, read and held decides which entry,
#: never what a row does with it: an edit to stamp(), which says when to read them again, made all ~111k rows again (418 s).
#: shim_record.md5, sidecar_blob and answer_rows are asked by the deps alone, which hold their answers: code that gives
#: another answer has the row made again, and code that gives the same one has not moved it.
#: puzzle_tags.blogged_ninas reads one table of every puzzle's ninas: plan_row_deps says whether the row's own is in it.
#: DISPUTED_PROOF is what provenance.check asks of a puzzle with a square its print's readers dispute (solutions.disputed), and of
#: no other: a row of such a puzzle has disputed_code() in its deps (integrity_audit._proof_deps).
DISPUTED_PROOF = ("disputed_square.fault", "apply_solution.hint_proves")
VERDICTS = {("fetch_puzzle", "index_row"): ("shape_queue.verdict", "row_cache.verdict_code", "solver_pick.load",
                                            "shape_queue._listed_by_puzzle",
                                            "shape_queue._kept_by_puzzle", "shim_record.md5",
                                            "index_build.sidecar_blob", "index_build.answer_rows"),
            ("plan_rows", "plan_row"): ("puzzle_tags.blogged_ninas",),
            ("puzzle_integrity", "_file_row"): DISPUTED_PROOF}


#: Maps whose rows carry style_profile.series_hash(id) in their deps, so style_profile.bands
#: (and the tools/data/style_profiles.json it reads) is left out of their key: an edit to a
#: band re-makes only the rows of the series it names, plus a band naming none re-makes all.
#: The deps functions of exactly these maps must call series_hash (tests/test_style_deps.py).
#: Only the view reads the bands, so only its digests do: the VIEWED maps carry those.
STYLE = {("view_digest", "digest_row")}


#: Maps whose rows read each puzzle through annotation.view_puzzle (read_puzzle_view) and nothing
#: else of the hint code: view_puzzle's code (the evaluator, ~100 wordplay and 60 annotation
#: definitions) is left out of their key, and each row carries the digest of its puzzle's view in
#: its deps (view_digest.py), so an edit to a hint rule remakes the rows of the puzzles whose view
#: it changed. A map joins only if view_puzzle's output is all it takes from that code: the others
#: reached by name (annotation.display_answer, ...) stay in the key. puzzle_integrity._file_row is
#: one: its checks run on the view, and only wordplay.parts_of of the evaluator in its key.
VIEWED = {("fetch_puzzle", "index_row"), ("difficulty", "difficulty_row"), ("difficulty", "check_row"),
          ("og_list", "card_row"), ("puzzle_integrity", "_file_row")}
VIEW_OPAQUE = ("annotation.view_puzzle",)


#: Definitions a row's function reaches for what the row does not hold, left out of its key: {(module, function): them}.
#: puzzle_integrity's cross-puzzle row takes the id, entries, size, number, day and series of a view, never its
#: annotations or its name.
UNHELD = {("puzzle_integrity", "_summary"): ("annotation.view", "series.display_name")}


def is_viewed(name, roots):
    return any(module == name and fn in roots for module, fn in VIEWED)


def opaque_for(name, roots):
    """The `opaque` definitions of a map over `roots` in module `name`: the transport
    modules, the VERDICTS its rows carry in their deps, what its rows do not hold (UNHELD),
    the style bands (STYLE) and the view (VIEWED)."""
    return (*code_reach.TRANSPORT,
            *(VIEW_OPAQUE if is_viewed(name, roots) else ()),
            *(v for (module, fn), vs in sorted({**VERDICTS, **UNHELD}.items()) if module == name and fn in roots for v in vs),
            *(("style_profile.bands",) if any(module == name and fn in roots for module, fn in STYLE) else ()))


def verdict_code():
    """The code key of what shape_queue.verdict runs: its code and the data files it reads."""
    if _verdict_code[0] is None:
        _verdict_code[0] = code_for("shape_queue", "verdict")
    return _verdict_code[0]


#: verdict_code()'s answer for this process (the code does not move under a run).
_verdict_code = [None]


def disputed_code():
    """The code key of the disputed square's proof (DISPUTED_PROOF): its code and the data files it reads."""
    if _disputed_code[0] is None:
        _disputed_code[0] = "+".join(code_for(*name.split(".")) for name in DISPUTED_PROOF)
    return _disputed_code[0]


#: disputed_code()'s answer for this process, as verdict_code()'s.
_disputed_code = [None]


def reach_past_derived(name, roots):
    """(what `roots` reach short of any DERIVED definition, the DERIVED
    definitions they reach)."""
    opaque = opaque_for(name, roots)
    full = code_reach.reach(name, set(roots), opaque=opaque)
    derived = sorted(d for d in DERIVED if tuple(d.split(".", 1)) in full)
    if not derived:
        return full, []
    return code_reach.reach(name, set(roots), opaque=(*opaque, *derived)), derived


def keyed_inputs(name, roots):
    """(data_files(name, roots), the DERIVED definitions they reach).

    Which reached names hold a path under tools/data is kept on disk per state of tools/ (code_reach._kept):
    following the code to them parses and imports every module it reaches, 1 to 4 s of processor time that each
    process asking for a row or two paid again. What those names hold is read off the modules each time."""
    import importlib
    data = (Path(__file__).resolve().parent / "data").resolve()

    def held(mod, attr):
        obj = getattr(importlib.import_module(mod), attr, None)
        return obj if isinstance(obj, Path) and obj.is_relative_to(data) else None

    def ask():
        reached, derived = reach_past_derived(name, roots)
        return [sorted([mod, attr] for mod, attr in reached if held(mod, attr) is not None), derived]
    names, derived = code_reach._kept(["data names", str(code_reach.TOOLS), name, sorted(roots),
                                       sorted(opaque_for(name, roots)), sorted(DERIVED)], ask)
    found = {held(mod, attr) for mod, attr in names} - {None}
    return sorted(p for p in found if not p.is_dir()), derived


#: keyed_inputs() per (module, roots, code key): following the code to its
#: data files took ~4s a call, and blog_facts.puzzle_rows calls three times a
#: run. The files are a function of the code, so the code key keys them; their
#: bytes, and the DERIVED outputs, are hashed afresh each call.
_DATA_FILES = {}


def _data_salt(name, roots, code_key=None, as_bytes=None):
    """`as_bytes` {file name: bytes}: hash those files as having that content
    (what the key was when the file read so), not what is on disk."""
    k = (name, frozenset(roots), code_key)
    if code_key is None or k not in _DATA_FILES:
        _DATA_FILES[k] = keyed_inputs(name, roots)
    files, derived = _DATA_FILES[k]
    as_bytes = as_bytes or {}
    h = hashlib.sha1()
    for p in files:
        body = as_bytes[p.name] if p.name in as_bytes else (p.read_bytes() if p.exists() else b"absent")
        h.update(p.name.encode() + b"\0" + body + b"\0")
    for d in derived:
        out = json.dumps(DERIVED[d](), sort_keys=True, separators=(",", ":"))
        h.update(d.encode() + b"\0" + out.encode() + b"\0")
    return h.hexdigest()[:16]


def _pointers(conn, ns):
    """{path under the repo: (blob, key, used)}: for each file, the key of the
    last row made for it by any code (written when `stale_ok`)."""
    lo = f"L:{ns}:"
    return {k[len(lo):]: (*pickle.loads(v), u) for k, v, u in conn.execute(
        "SELECT key, val, used FROM rows WHERE key >= ? AND key < ?", (lo, lo[:-1] + ";"))}


def _carry_over(conn, ptrs, want):
    """{path: row} for the files in `want` ({path: (rel, blob)}) whose pointer
    names a row of the same content made by older code: one range scan per old
    code (a code's rows sort together), not a point lookup per row."""
    by_code = {}
    for p, (rel, blob) in want.items():
        ptr = ptrs.get(rel)
        if ptr and ptr[0] == blob:
            by_code.setdefault(ptr[1].split(":", 1)[0], {})[ptr[1]] = p
    out = {}
    for prefix, keys in by_code.items():
        lo = prefix + ":"
        for k, v in conn.execute("SELECT key, val FROM rows WHERE key >= ? AND key < ?", (lo, lo[:-1] + ";")):
            if k in keys:
                out[keys[k]] = pickle.loads(v)
    return out


def code_for(name, fn_name, roots=(), salt="", as_bytes=None):
    """The code part of every row key cached_map(name, fn, roots=roots,
    salt=salt) makes: the code fn reaches plus the data files it reads. Two
    checkouts with the same answer make the same row from the same file, so
    an index another machine built for that answer is the one this machine
    would build (index_build.reindex_from_deploy)."""
    code_key = code_reach.text_key(name, {fn_name, *roots}, opaque=opaque_for(name, {fn_name, *roots}))
    return f"{name}.{fn_name}:{code_key}:{salt}:{_data_salt(name, {fn_name, *roots}, code_key, as_bytes)}"


def _peak_mb():
    """This process's peak resident size in MB (0 where `resource` is absent: Windows)."""
    try:
        import resource
    except ImportError:
        return 0
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024


#: Set (pages.yml sets it) to print each map's phases on stderr: which part of a
#: deploy step's seconds is the code key, the listing, the store, the deps.
TIMES_ENV = "CT_ROW_TIMES"
_LOADED = time.monotonic()


def _times(ns, n, miss, marks):
    """One line of a map's phase seconds, when TIMES_ENV is set."""
    if not os.environ.get(TIMES_ENV):
        return
    parts = ", ".join(f"{name} {b - a:.1f}s" for (_, a), (name, b) in zip(marks, marks[1:]))
    print(f"row cache for {ns}: {n} rows, {miss} made; {parts} (ended {marks[-1][1] - _LOADED:.1f}s"
          " after row_cache loaded)", file=sys.stderr, flush=True)


@contextlib.contextmanager
def _collector_off():
    """The cycle collector off while a corpus of stored rows is unpickled: none of it is garbage, and
    each full collection walks every row held so far."""
    was = gc.isenabled()
    gc.disable()
    try:
        yield
    finally:
        if was:
            gc.enable()


class TooManyMisses(Exception):
    """cached_map found more missing rows than its `max_miss` allows."""

    def __init__(self, ns, misses, limit):
        super().__init__(f"row cache for {ns}: {misses} rows missing (limit {limit})")
        self.misses, self.limit = misses, limit


def cached_map(name, fn, paths, roots=(), salt="", deps=None, prepare=None, listed=None, stale_ok=False,
               stale_s=None, max_miss=None, lazy=False, deps_now=None, share=True):
    """[fn(p) for p in paths], each row reused when its file, its code and
    deps(p, row) are those it was made from. `name` is fn's module:
    code_reach.text_key(name, {fn.__name__, *roots}). `listed` is
    puzzle_integrity.listing() where the caller has read it already: read
    again here, it cost puzzle_integrity's whole-corpus run ~40s.

    `stale_ok`: every code change makes every row missing, and a map whose
    rows take longer than a unit's deadline to make (puzzle_integrity's
    validator changes most days; 55k rows, ~30 minutes) would never finish a
    build before the code moved again (2026-10-16: "0 were stored" at the
    start of each run). With it, a file whose content is unchanged since a
    row made by OLDER code keeps that row until a fresh one is made; rows no
    code has made come first; at the deadline the map returns, with the
    unit marked as having backlog left, instead of stopping, so the caller
    always has a complete answer and the rows catch up across runs.

    `stale_s`: with `stale_ok`, how many seconds the rows that have an older one are made afresh for, deadline or none.

    `max_miss`: raise TooManyMisses, making nothing, when more rows than this
    are missing, or more of the view digests they are checked with.

    `deps_now`: a function giving a deps(path, row) that answers exactly as `deps` does, from what it
    read once for the whole corpus. The stored rows are checked with it (asked a puzzle at a time,
    ~250 us each, the check was 28 s of a reindex that made 25 rows); a row made here is stored with
    `deps` itself. tests/test_row_cache.py holds the two to the same answers.

    `lazy` (no `deps`): the rows come back as a generator, a stored row
    unpickled as it is reached and its blob let go, never all ~33k rows held
    at once (blog_facts.puzzle_rows' were ~1.5GB beside the blobs). Read it
    through once; the rows made here are held until they are reached."""
    assert not (lazy and deps), "lazy rows are not checked against deps"
    paths = list(paths)
    if listed is None and len(paths) <= FEW and all(p.is_file() for p in paths):
        listed = {}   # _blobs hashes each file, the view digests' too; one not on disk (light_index) is git's to name
    marks = [("start", time.monotonic())]
    try:
        conn = _open()
        code = code_for(name, fn.__name__, roots, salt)
        _note_code(code)
        mapped = f"{name}.{fn.__name__}:{','.join(sorted(roots))}"
        if not KEEP_NEWEST:   # before anything is made: another process's _bound must see it in use
            _used(conn, mapped, [_prefix(code)])
        marks.append(("code key", time.monotonic()))
        if listed is None and is_viewed(name, {fn.__name__, *roots}):
            import puzzle_integrity  # read once, for the rows and for the view digests
            listed = puzzle_integrity.listing()
        blobs = _blobs(paths, listed)
        keys = _keys(code, blobs)
        marks.append(("blobs", time.monotonic()))
        with _collector_off():
            stored, moved = _lookup(conn, code, keys, vals=not lazy)
        marks.append(("lookup", time.monotonic()))
    except (OSError, sqlite3.Error) as err:
        print(f"row cache for {name}.{fn.__name__}: {err!r}; computing every row", file=sys.stderr)
        if prepare:
            prepare()
        rows = parallel.pmap(fn, paths)
        return iter(rows) if lazy else rows
    own, views = deps or (lambda path, row: None), None
    if is_viewed(name, {fn.__name__, *roots}):
        import view_digest  # lazy: it imports fetch_puzzle, which imports this
        views = view_digest.digests(paths, listed, max_miss)

    def and_view(asked):
        return asked if views is None else lambda path, row: (asked(path, row), views[path])
    told, deps = deps, and_view(own)

    def held():
        """({path: row} of the stored rows that hold here (none of a lazy map's), the paths whose row is to be made)."""
        check = and_view(deps_now() if deps_now and stored and not lazy else own)
        out, miss = {}, []
        with _collector_off():
            for p in paths:
                hit = stored.get(keys[p])
                if hit is not None:
                    if lazy:
                        continue
                    row = pickle.loads(hit[0])
                    if pickle.loads(hit[1]) == check(p, row):
                        out[p] = row
                        continue
                miss.append(p)
        return out, miss
    out, miss = held()
    marks.append(("deps check", time.monotonic()))
    shared = 0
    if share and os.environ.get("CT_ROWS_JOB"):
        import row_share   # CI: what this run's other jobs make joins the store, and is read from it
        shared = row_share.fill(conn, f"{name}.{fn.__name__}", _prefix(code), miss,
                                lambda some: cached_map(name, fn, some, roots, salt, told, prepare, listed, share=False))
        if shared:
            with _collector_off():
                stored, moved = _lookup(conn, code, keys, vals=not lazy)
            out, miss = held()
            marks.append(("the other jobs' rows", time.monotonic()))
    if max_miss is not None and len(miss) > max_miss:
        # Before anything is made: a cache-key change must not silently turn
        # a cheap step into a whole-corpus scan (`max_miss`: raise instead).
        raise TooManyMisses(f"{name}.{fn.__name__}", len(miss), max_miss)
    missed = set(miss)
    today = int(time.time() // 86400)
    ns = f"{name}.{fn.__name__}"
    root = puzzle_paths.PUZZLE_DIR.parent
    rels = {p: puzzle_paths.relative(p, root) for p in paths} if stale_ok else {}
    ptrs, fresh_from = {}, 0
    if stale_ok:
        try:
            ptrs = _pointers(conn, ns)
            old = _carry_over(conn, ptrs, {p: (rels[p], blobs[p]) for p in miss}) if miss else {}
            if old and not KEEP_NEWEST:   # the older codes it answers with are in use too
                _used(conn, mapped, {ptrs[rels[p]][1].split(":", 1)[0] for p in old})
        except sqlite3.Error as err:
            print(f"row cache for {ns}: could not read older rows: {err!r}", file=sys.stderr)
            old = {}
        # Rows no code has made first; the ones with an older row after them.
        miss = [p for p in miss if p not in old] + [p for p in miss if p in old]
        fresh_from = len(miss) - len(old)
        out.update(old)

    def point(ps):
        """Pointer rows for `ps`, written where they are not those stored."""
        return ((f"L:{ns}:{rels[p]}", pickle.dumps((blobs[p], keys[p])), pickle.dumps(None), today)
                for p in ps if ptrs.get(rels[p], (None, None))[:2] != (blobs[p], keys[p]))

    def store(made):
        # A file rewritten since the listing was read as its new content: its
        # row is not stored under the old content's key.
        # Judged by stat against the one taken before the rows were made, not
        # by hashing: hashing every made file again read the whole corpus a
        # second time (a code change makes ~31k rows; 40 minutes, 2026-11-05).
        # A file written in the last RECENT_S seconds is hashed anyway, for a
        # rewrite between the listing and that stat.
        def unchanged(p):
            sig = _sig(p)
            if sig is None:
                return False
            if sig == sigs.get(p) and sig[0] < recent:
                return True
            return _key(code, p, _blob_sha(p)) == keys[p]

        keep = [p for p in made if unchanged(p)]
        new = ((keys[p], pickle.dumps(out[p]), pickle.dumps(deps(p, out[p])), today) for p in keep)
        conn.executemany("INSERT OR REPLACE INTO rows VALUES(?,?,?,?)", new)
        if stale_ok:
            conn.executemany("INSERT OR REPLACE INTO rows VALUES(?,?,?,?)", point(keep))

    unstored = miss
    packed = {}
    sigs = {p: _sig(p) for p in miss}
    recent = time.time_ns() - RECENT_S * 10**9
    if miss:
        if prepare:
            prepare()
        if budget.deadline() is None and not lazy and len(miss) <= COLD_MISSING:
            out.update(zip(miss, parallel.pmap(fn, miss)))
        else:
            # Under a unit's deadline (tools/budget.py), a batch at a time,
            # each stored as it is made: a cold cache (new code, a grown
            # corpus) is then a few runs that each stop cleanly, not a kill.
            unstored = []
            i, n, spent_s, began = 0, min(BATCH, FIRST_BATCH), 0.0, time.monotonic()
            while i < len(miss):
                late = budget.spent() or stale_s is not None and time.monotonic() - began >= stale_s
                if stale_ok and i >= fresh_from and late:
                    # Only rows that have an older row are left: the answer is
                    # complete, so keep it and finish them next run.
                    unit_more.backlog_left()
                    print(f"out of time ({'CT_DEADLINE' if budget.spent() else 'stale_s'}): row cache for {ns}: {i - fresh_from} of {len(old)} rows"
                          f" made afresh; the rest keep the row older code made, next run", file=sys.stderr)
                    break
                part = miss[i:min(i + n, fresh_from) if stale_ok and i < fresh_from else i + n]
                t = time.time()
                out.update(zip(part, parallel.pmap(fn, part)))
                spent_s += time.time() - t
                try:
                    with conn:
                        store(part)
                except sqlite3.Error as err:
                    print(f"row cache for {name}.{fn.__name__}: could not store {len(part)} rows: {err!r}",
                          file=sys.stderr)
                if lazy:
                    # Stored (or not), a made row waits to be reached packed like a stored one:
                    # held whole, a cold cache's ~31k rows grew the run past 2GB (OOM kill, 11-12).
                    for p in part:
                        packed[p] = zlib.compress(pickle.dumps(out.pop(p), pickle.HIGHEST_PROTOCOL), 1)
                done = i = i + len(part)
                if len(miss) > FIRST_BATCH:  # a few rows made in one batch need no progress line
                    print(f"row cache for {ns}: made {done} of {len(miss)} missing rows, peak RSS "
                          f"{_peak_mb()}MB", file=sys.stderr, flush=True)
                rest_s = (len(miss) - done) * spent_s / done
                finish = bool(budget.deadline()) and rest_s <= NEARLY_DONE_S
                if done < len(miss) and budget.spent() and not finish and not (stale_ok and done >= fresh_from):
                    conn.close()
                    budget.stop(f"row cache for {name}.{fn.__name__}: made {done} of {len(miss)} missing rows"
                                f" ({len(paths) - len(miss)} were stored); the rest next run")
                # A lazy map with no deadline still goes a batch at a time, each
                # packed as it is made, never every made row held whole.
                n = ((BATCH if lazy else COLD_BATCH) if budget.deadline() is None
                     else batch_size(max(budget.left(), NEARLY_DONE_S if finish else 0), spent_s / done))
    marks.append(("make", time.monotonic()))
    marker = None if stale_ok or not KEEP_NEWEST else f"C:{ns}:{','.join(sorted(roots))}"
    try:
        noted = marker and conn.execute("SELECT val, used FROM rows WHERE key=?", (marker,)).fetchone()
        with conn:
            store(unstored)
            # A row found under its legacy key is written under its new one;
            # the legacy row ages out with the prune.
            again = {keys[p] for p in paths if p not in missed and keys[p] in moved}
            if lazy:  # no val is held: copied over inside the store
                conn.executemany("INSERT OR REPLACE INTO rows SELECT ?, val, deps, ? FROM rows WHERE key=?",
                                 ((k, today, moved[k]) for k in again))
            else:
                conn.executemany("INSERT OR REPLACE INTO rows VALUES(?,?,?,?)",
                                 ((k, stored[k][0], stored[k][1], today) for k in again))
            if stale_ok:
                conn.executemany("INSERT OR REPLACE INTO rows VALUES(?,?,?,?)",
                                 point(p for p in paths if p not in missed))
                conn.executemany("UPDATE rows SET used=? WHERE key=?",
                                 ((today, f"L:{ns}:{rels[p]}") for p in paths
                                  if p not in missed and ptrs.get(rels[p], (0, 0, today))[2] != today))
            conn.executemany("UPDATE rows SET used=? WHERE key=?",
                             ((today, keys[p]) for p in paths
                              if p not in missed and keys[p] not in moved and stored[keys[p]][2] != today))
            gone = _note_newest(conn, marker, noted, _prefix(code), today) if marker else None
        if gone:
            _drop_prefix(conn, gone)
        # The prune is a full scan (`used` has no index, and the store is
        # gigabytes: 2.6GB re-read per call, three calls a reindex, under
        # memory pressure), yet its cutoff moves only when the day does,
        # so it runs once a day: user_version holds the day it last ran.
        if conn.execute("PRAGMA user_version").fetchone()[0] != today:
            _prune(conn, today - PRUNE_DAYS)
            with conn:
                conn.execute(f"PRAGMA user_version={today}")
                if not KEEP_NEWEST:
                    conn.execute("DELETE FROM codes WHERE used < ?", ((today - PRUNE_DAYS) * 86400,))
        if not KEEP_NEWEST:
            _used(conn, mapped, [_prefix(code)])
            _bound(conn, mapped, stale_ok)
    except (OSError, sqlite3.Error) as err:
        # Rows made in batches are stored already (or said so above): `unstored` are the rest.
        print(f"row cache for {name}.{fn.__name__}: could not finish the store ({len(unstored)} rows to write,"
              f" then the old rows' clean-up): {err!r}", file=sys.stderr)
    finally:
        conn.close()
    marks.append(("store", time.monotonic()))
    # Shared rows count as made: tests.yml saves the store early when many were.
    _times(f"{name}.{fn.__name__}", len(paths), len(miss) + shared, marks)
    if lazy:
        return _reached(paths, out, {keys[p]: moved.get(keys[p], keys[p]) for p in paths if p not in missed},
                        keys, packed, fn)
    return [out[p] for p in paths]


#: The stored rows a lazy map reads from the store in one query as it is reached.
REACH_BATCH = 256


def _reached(paths, out, stored, keys, packed, fn):
    """cached_map's lazy rows: a row made here off `out` (or `packed`, its
    compressed pickle), a stored one read off the store REACH_BATCH at a time
    (`stored`: {key: the key its row is stored under}), each let go as it is
    yielded. A stored row gone by the time it is reached (a prune by another
    run) is made again with `fn`."""
    conn = None
    try:
        for i in range(0, len(paths), REACH_BATCH):
            chunk = paths[i:i + REACH_BATCH]
            want = [stored[keys[p]] for p in chunk if p not in packed and p not in out]
            vals = {}
            if want:
                conn = conn or _open()
                vals = dict(conn.execute(f"SELECT key, val FROM rows WHERE key IN ({','.join('?' * len(want))})",
                                         want))
            for p in chunk:
                if p in packed:
                    yield pickle.loads(zlib.decompress(packed.pop(p)))
                elif p in out:
                    yield out.pop(p)
                else:
                    v = vals.pop(stored.pop(keys[p]), None)
                    yield fn(p) if v is None else pickle.loads(v)
    finally:
        if conn is not None:
            conn.close()
