"""The audit of puzzle_integrity.py: its checks over many files at once, and what only a set of files can show.

audit() runs every per-file check (puzzle_integrity.check_puzzle) on the files asked for, then the findings that weigh one
file against the rest: DUPLICATE, NEARDUP, DATE (integrity_dates.check_dates) and FILED. The two caches that spare a run
the files that did not move are here too, with listing(), the corpus as git's index has it. refused() is what a
committer asks. The command, its flags and its report are puzzle_integrity.py's.

puzzle_integrity imports this module, so the checks and their exception tables are read from it when asked for."""
import contextlib
import hashlib
import json
import os
import pickle
import re
import sqlite3
import subprocess
import sys
import time
from collections import defaultdict
from datetime import timedelta
from itertools import combinations
from pathlib import Path

import disputed_square
import parallel
import puzzle_paths
import reprints
import series as series_meta
import sharded_table
from clue_index import MIN_CLUES, THRESHOLD, ClueIndex, clue_keys, known_copy
from integrity_dates import check_dates, date_of, dated_row, newest_today
from puzzle_io import read_puzzle_view
from puzzle_write import held_book_yields, pointed_reprint


def _rel(path):
    try:
        return str(path.relative_to(puzzle_paths.PUZZLE_DIR.parent))
    except ValueError:
        return str(path)


def check_filed(path, puzzle, flags):
    """FILED: `path` is not file_for(the puzzle it holds)."""
    try:
        want = puzzle_paths.file_for(puzzle)
    except SystemExit as err:
        flags.append(("FILED", puzzle.get("id"), f"{_rel(path)}: {err}"))
        return
    if path != want:
        flags.append(("FILED", puzzle["id"], f"{_rel(path)} belongs at {_rel(want)}"))


def check_strays(published, flags, files):
    """FILED for every .json under puzzles/ that puzzle_files() does not walk
    — a flat puzzles/<id>.json, one loose in a series folder — other than the
    generated index and series output and the authored drafts."""
    root = puzzle_paths.PUZZLE_DIR
    prefix = root.relative_to(puzzle_paths.PUZZLE_DIR.parent).as_posix() + "/"
    for name in sorted(files, key=lambda n: n.split("/")):
        rel = name[len(prefix):].split("/")
        if name in published or name == prefix + "index.json" or rel[0] in ("series", "authored"):
            continue
        path = puzzle_paths.PUZZLE_DIR.parent / name
        try:
            puzzle = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as err:
            flags.append(("FILED", path.stem, f"{_rel(path)}: not a puzzle file ({err})"))
            continue
        if not isinstance(puzzle, dict) or "id" not in puzzle:
            flags.append(("FILED", path.stem, f"{_rel(path)}: not a puzzle file"))
            continue
        check_filed(path, puzzle, flags)


#: Clues-only copies kept beside a filed puzzle on purpose, until their cleaner clue text
#: (the filed Gale OCR holds ad text and misreads) is carried into it (11-18).
KEPT_TWINS = {"independent-8764", "independent-8823", "independent-8913"}


def check_twin_clues_only(paths, flags):
    """FILED for each puzzle id held both as puzzles/<series>/<year>/<id>.json and
    clues_only/<series>/<id>.json: one id, one state (tools/clues_only.py). The
    clues-only twin is a stale reading that the annotate burn must not pick up
    (times-26591, 11-17)."""
    held = {}
    for path in (puzzle_paths.PUZZLE_DIR.parent / "clues_only").glob("*/*.json"):
        held[path.stem] = path
    for name in paths:
        twin = held.get(name.rsplit("/", 1)[-1][:-len(".json")])
        if twin is not None and twin.stem not in KEPT_TWINS:
            flags.append(("FILED", twin.stem, f"{_rel(twin)} is the clues-only copy of the filed "
                          f"{name}: drop it (tools/drop_clues_only_twin.py)"))


_TODAY = None


def _one_file(path):
    """Everything audit() needs from one file, for parallel.pmap: its own
    flags, and what the cross-file checks weigh it by."""
    return _findings(path, read_puzzle_view(path))


def _findings(path, puzzle):
    """_one_file's answer for the file at `path` holding the viewed `puzzle`."""
    import puzzle_integrity  # lazy: it imports this module
    flags = []
    check_filed(path, puzzle, flags)
    pid = puzzle["id"]
    row = (pid, puzzle_integrity.content_hash(puzzle), clue_keys(puzzle), dated_row(puzzle))
    puzzle_integrity.check_puzzle(puzzle, _TODAY, flags)
    return flags, row


def _file_row(path):
    """_one_file(path), the first day the file's findings no longer depend on
    (check_shape's future-date finding is the only one that reads today, and
    fires while today < date - the series' cover-date lead; None for a file
    with no calendar date), and whether it has a square its print's readers
    dispute, whose proof check_provenance asks of the hints' rules."""
    puzzle = read_puzzle_view(path)
    d = date_of(puzzle)
    horizon = None if d is None else d - timedelta(
        days=series_meta.cover_date_lead(series_meta.of(puzzle) or "cryptic"))
    return (*_findings(path, puzzle), horizon, bool((puzzle.get("solutions") or {}).get(disputed_square.KEY)))


def _proof_deps(row):
    """The code of the disputed square's proof (row_cache.disputed_code), for a row whose puzzle has one: that code, the
    whole hint evaluator, is not in the rows' key (row_cache.VERDICTS), so an edit to it has these few proofs asked again
    and leaves every other row as it was."""
    import row_cache
    return row_cache.disputed_code() if row[3] else None


def _today_deps(path, row):
    """What a cached _file_row read besides its file and code: whether
    today is before its horizon, so the row is made afresh the day its
    future-date finding would come or go."""
    return row[2] is not None and _TODAY < row[2]


#: Below this many judged files (a pre-push check of a few edits) the row
#: cache costs more than it saves: following the code to its key and data
#: files takes seconds, viewing a file a few milliseconds.
ROW_CACHE_MIN = 500


def _own_rows(data=None):
    """{puzzle id: a digest of its rows} in the tools/data tables that source_rows.load_source_table reads by a
    computed name, which row_cache.data_files() cannot follow; _one_file reaches SOURCE_ANSWER_WRONG and
    SOURCE_CLUE_WRONG, and asks each only of the puzzle's own id (corrected_clue, provenance.key_corrected). So a row of
    these keys its own puzzle's cached row alone: hashed whole into the code key, as they were, one correction filed
    (most of the annotator's commits hold one) voided all ~111k rows, 8 minutes of every CI run."""
    data = data or Path(__file__).resolve().parent / "data"
    src = (Path(__file__).resolve().parent / "source_rows.py").read_text(encoding="utf-8")
    own = {}
    for name in sorted(set(re.findall(r'load_source_table\("(\w+)"\)', src))):
        for key, row in sorted(sharded_table.load(name, data).items()):
            own.setdefault(key.split("/", 1)[0], []).append((name, key, row))
    return {pid: hashlib.sha1(repr(rows).encode()).hexdigest()[:16] for pid, rows in own.items()}


def _judge(paths, files=None):
    """[_one_file(p) for p in paths], over every core; a long list through
    row_cache, so a file whose content, code and horizon are those of its
    stored row is not viewed again. `files` is the caller's listing(), whose
    blob shas key the rows: not read a second time."""
    if len(paths) < ROW_CACHE_MIN:
        return parallel.pmap(_one_file, paths)
    import row_cache
    own = _own_rows()
    # A store of CI's own (row_cache.STORE_ENV) keeps no row older code made: with no deadline none is ever used there,
    # and three days of them were 1.9 GB for each job to restore.
    rows = row_cache.cached_map("puzzle_integrity", _file_row, paths, listed=files,
                                deps=lambda path, row: (_today_deps(path, row), own.get(row[1][0]), _proof_deps(row)),
                                stale_ok=not os.environ.get(row_cache.STORE_ENV))
    # A row older code made may hold fewer things after its first two.
    return [([f for f in flags if not _forgiven(f)], row) for flags, row, *_ in rows]


def judge_listed(files):
    """Every file of `files` (listing()) judged as of today, for its stored row alone (tools/row_share.py)."""
    global _TODAY
    _TODAY = newest_today()
    _judge([puzzle_paths.PUZZLE_DIR.parent / name for name in files], files)


_OFF_BOARD = re.compile(r": (?:\d+ cells (?:across|down) from \(|square \(-?\d+, -?\d+\) is off a )")


def _forgiven(flag):
    """Whether the tables as they are now forgive `flag`. The check_* functions
    forgive as they go, but a stale_ok row was made by older code, so its
    findings are judged again here by the current PUBLISHED_WRONG and
    UNLINKED_IN_SOURCE, with the same keys and scope: UNLINKED_IN_SOURCE
    forgives LENGTH only, and an off-board GRID finding is forgiven by none."""
    import puzzle_integrity  # lazy: it imports this module
    kind, pid, finding = flag
    if kind == "GRID" and _OFF_BOARD.search(finding):
        return False
    if (pid, finding) in puzzle_integrity.PUBLISHED_WRONG:
        return kind in ("LENGTH", "GRID", "NUMBER", "CROSS", "DATE")
    return kind == "LENGTH" and (pid, finding) in puzzle_integrity.UNLINKED_IN_SOURCE


CACHE = Path.home() / ".cache" / "cryptic-teacher" / "integrity-rows.sqlite"


def _git(*args):
    out = subprocess.run(["git", "-C", str(puzzle_paths.PUZZLE_DIR.parent), *args], capture_output=True, check=True).stdout
    return [x for x in out.decode("utf-8", "surrogateescape").split("\0") if x]


def _git_records(*args):
    """The NUL-separated records of `git -C <repo> <args>`, one at a time as they arrive (_git holds the
    whole output as bytes, text and a list). Raises CalledProcessError as _git does."""
    proc = subprocess.Popen(["git", "-C", str(puzzle_paths.PUZZLE_DIR.parent), *args],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    tail = b""
    try:
        while chunk := proc.stdout.read(1 << 20):
            parts = (tail + chunk).split(b"\0")
            tail = parts.pop()
            for part in parts:
                if part:
                    yield part.decode("utf-8", "surrogateescape")
        if tail:
            yield tail.decode("utf-8", "surrogateescape")
        err = proc.stderr.read()
    finally:
        proc.stdout.close()
        proc.stderr.close()
    if proc.wait():
        raise subprocess.CalledProcessError(proc.returncode, proc.args, stderr=err)


def _blob_sha(path):
    data = path.read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def listing(edits=True):
    """{name: git blob sha}, name being the path under the repo root as a
    string (pathlib is the cost at 80k paths), of every .json under puzzles/ that is tracked or
    untracked-and-not-ignored — what puzzle_files() and check_strays() walk,
    read off git's index in a fraction of a second instead of a 40k-entry
    directory walk. A file edited since the index was written is hashed from
    its bytes. Outside a git checkout, every file is hashed.

    Not `edits`: a tracked file edited since is named as the index has it, a new one still by its bytes. To find the
    edited ones git stats every file, 185 MB of inodes off the disk when the machine's cache has let go of them: 22 s to
    over 4 minutes at the burn's disk priority (12-27), for the launch's question about a few puzzles."""
    return puzzle_paths.snapshot(("listing", str(puzzle_paths.PUZZLE_DIR), edits), lambda: _read_listing(edits))


def _index_names():
    """{name: blob sha} of every .json under puzzles/ that git's index holds: one `ls-files -s`, which reads the
    index alone and stats nothing."""
    # Read as git prints it, a record at a time (_git_records), into the one dict this returns: the
    # listing is ~110k names, and held whole as bytes, text, a list and two dicts it was ~45 MB over
    # the ~25 MB it is.
    names = {}
    for rec in _git_records("ls-files", "-s", "-z", "--", "puzzles"):
        meta, name = rec.split("\t", 1)
        if name.endswith(".json"):
            names[name] = meta.split()[1]
    return names


def _read_listing(edits=True):
    """listing(), read now (three git ls-files and the hash of each edited file)."""
    root = puzzle_paths.PUZZLE_DIR.parent
    try:
        names = _index_names()
        specs = puzzle_paths.corpus_pathspecs()
        # -m names a tracked file that is gone from the disk too: it does not hash below, and is dropped there. (Asked
        # for with -d as well, git stat'd the ~110k files a second time in every command that lists the corpus.)
        dirty = {n for n in _git_records("ls-files", "-m", "-z", "--", "puzzles") if n.endswith(".json")} if edits else set()
        if specs:
            dirty.update(n for n in _git_records("ls-files", "-o", "--exclude-standard", "-z", "--", *specs)
                         if n.endswith(".json"))
        for n in dirty:
            names[n] = None
    except (OSError, subprocess.CalledProcessError):
        names = {p.relative_to(root).as_posix(): None for p in puzzle_paths.PUZZLE_DIR.rglob("*.json")}
    for n in [n for n, sha in names.items() if sha is None]:
        try:
            names[n] = _blob_sha(root / n)
        except OSError:
            del names[n]
    return names


def _staged_listing(targets):
    """listing() for a committer's question about `targets` (names under the repo root): git's index, with each
    target as the disk holds it. No `ls-files -m` or `-o`: both stat the whole corpus, over 30 minutes off a cold disk
    on a loaded machine, at every checkpoint commit. What the index lacks is not committed, so the pre-push never
    weighs a target against it. Outside a git checkout, listing()."""
    root = puzzle_paths.PUZZLE_DIR.parent
    try:
        names = _index_names()
    except (OSError, subprocess.CalledProcessError):
        return dict(listing())
    names.update((name, _blob_sha(root / name)) for name in targets)
    return names


def _sha_if_there(path):
    try:
        return _blob_sha(path)
    except FileNotFoundError:
        return None


def _as_on_disk(files, paths, held):
    """Bring the files of a _staged_listing() that _fill() is about to read (the contents of `paths` the cache `held`
    lacks) into line with the disk, so no row is stored under a blob it was not read from: a file edited since it
    was staged is named by its bytes. One that is not there (deleted since, or left out by a sparse checkout) cannot
    be read: it is dropped and counted on stderr. Changes `files`; the paths still in it."""
    root = puzzle_paths.PUZZLE_DIR.parent
    seen, gone = set(), 0
    # Again while a move leaves another name of the same content to be looked at.
    while todo := [name for _, name in _lacking(files, [n for n in paths if n in files and n not in seen], held)]:
        seen.update(todo)
        for name, sha in zip(todo, parallel.pmap(_sha_if_there, [root / n for n in todo])):
            if sha is None:
                del files[name]
                gone += 1
            else:
                files[name] = sha
    if gone:
        print(f"puzzle_integrity: {gone} uncached puzzles are not on disk, left out of the comparison", file=sys.stderr)
    return [n for n in paths if n in files]


PUBLISHED_NAME = re.compile(r"[^/]*-[0-9][^/]*\.json")


def published(files):
    """The names in listing() that puzzle_files() would return, sorted."""
    prefix = puzzle_paths.PUZZLE_DIR.relative_to(puzzle_paths.PUZZLE_DIR.parent).as_posix() + "/"
    out = []
    for name in files:
        if name.startswith(prefix):
            rel = name[len(prefix):].split("/")
            if len(rel) == 3 and PUBLISHED_NAME.fullmatch(rel[2]):
                out.append(name)
    # As by the parts of each: "/" before every other character.
    out.sort(key=lambda n: n.replace("/", "\0"))
    return out


def _fingerprint():
    """A hash of the code _summary() makes a stored row by and the data files it reads (row_cache.code_for), so a
    comment, a docstring or a definition moved to another file re-reads none of the ~117k puzzles."""
    import row_cache
    return hashlib.sha1(row_cache.code_for("puzzle_integrity", "_summary").encode()).hexdigest()


def cache_path(fp):
    return CACHE.with_name(f"{CACHE.stem}-{fp[:16]}{CACHE.suffix}")


def _prune(keep, days=1):
    """Drop cache files of other fingerprints untouched for `days`, and the
    old single-file cache. Each is ~220 MB and made again in minutes; at several
    code versions a day, three days of them held 4 GB of a full disk."""
    cutoff = time.time() - days * 86400
    for old in [CACHE, *CACHE.parent.glob(f"{CACHE.stem}-*{CACHE.suffix}*")]:
        if old.name.startswith(keep.name):
            continue
        try:
            if old == CACHE or old.stat().st_mtime < cutoff:
                old.unlink()
        except OSError:
            pass


def _open_cache():
    """The sqlite cache of cross-puzzle facts, keyed by git blob sha so that it
    holds across checkouts and worktrees: one row per distinct file content
    (id, digest, number of clue keys, the dated row) and one (clue key, row)
    pair per clue key, indexed by key so a single puzzle's neighbours are an
    index lookup instead of a 50 MB load."""
    fp = _fingerprint()
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    path = cache_path(fp)
    conn = sqlite3.connect(path, timeout=60)
    conn.execute("PRAGMA synchronous=OFF")
    # One file per source fingerprint: a worktree with different source never
    # touches this file, so nothing is ever dropped under a running audit.
    with conn:
        conn.executescript(
            "CREATE TABLE IF NOT EXISTS rows(id INTEGER PRIMARY KEY, blob TEXT UNIQUE, pid TEXT, digest TEXT,"
            " nkeys INTEGER, held BLOB);"
            "CREATE TABLE IF NOT EXISTS clues(key TEXT, id INTEGER, PRIMARY KEY(key, id)) WITHOUT ROWID;")
    _prune(path)
    return conn


def _store(conn, new):
    """new: [(blob, (pid, digest, keys, held))] — rows the cache lacks.

    The clue keys go in sorted, so each page of the index is written once a batch: in the order the puzzles
    come, every key lands on another page, and a full rebuild wrote 100 times the file's size."""
    clues = []
    # The pages it will change are read before the write starts, a random read a key: under the write lock another
    # run's write waited for them, and gave up after its minute.
    conn.execute("PRAGMA cache_size=-65536")
    wanted = sorted({k for _, (_, _, keys, _) in new for k in keys})
    for i in range(0, len(wanted), 500):
        part = wanted[i:i + 500]
        conn.execute(f"SELECT count(*) FROM clues WHERE key IN ({','.join('?' * len(part))})", part).fetchone()
    with conn:
        for blob, (pid, digest, keys, held) in new:
            cur = conn.execute("INSERT OR IGNORE INTO rows(blob, pid, digest, nkeys, held) VALUES(?,?,?,?,?)",
                               (blob, pid, digest, len(keys), pickle.dumps(held)))
            if cur.rowcount:
                clues.extend((k, cur.lastrowid) for k in keys)
        conn.executemany("INSERT OR IGNORE INTO clues VALUES(?,?)", sorted(clues))


#: How long a run waits for another that fills the cache, before it reads what it lacks itself. The whole corpus
#: takes minutes to read; past this the other run is stuck, or starved of the cores. Under the 15 minutes a caller
#: may give the whole check.
FILL_WAIT_S = 600
#: Seconds between two looks at the lock.
FILL_LOOK_S = 0.5


@contextlib.contextmanager
def _fill_turn(conn):
    """Held by the one run at a time that reads files into the cache: when a code change moves the cache's key, every
    run that starts finds all ~117k rows missing. A flock, so a run that dies lets go of it, on a file of this
    cache's own, beside it, so runs of other code do not wait for each other. After FILL_WAIT_S it goes ahead without."""
    import fcntl  # POSIX only: the desktop, which loads this module, never fills
    path = conn.execute("PRAGMA database_list").fetchone()[2] + ".lock"
    with open(path, "a") as lock:
        # The readers are forked (parallel.pmap) and would hold the lock on after this process was killed.
        os.register_at_fork(after_in_child=lock.close)
        end, said = time.monotonic() + FILL_WAIT_S, False
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                os.utime(path)   # not _prune's while it is in use
                break
            except BlockingIOError:
                if time.monotonic() >= end:
                    print(f"puzzle_integrity: another run has filled the row cache for {FILL_WAIT_S:g}s: reading "
                          "what is missing here too", file=sys.stderr, flush=True)
                    break
                if not said:
                    print("puzzle_integrity: waiting for another run that fills the row cache", file=sys.stderr, flush=True)
                    said = True
                time.sleep(FILL_LOOK_S)
        yield


#: Cache misses read, and stored, at a time. Each batch rewrites most of the index, so a small one costs disk.
BATCH = 4000


def _cached(conn, files):
    """{blob: (id, pid, digest, nkeys, held)} for the blobs of `files` the cache holds."""
    wanted = set(files.values())
    out = {}
    for rid, blob, pid, digest, nkeys, held in conn.execute("SELECT id, blob, pid, digest, nkeys, held FROM rows"):
        if blob in wanted:
            out[blob] = (rid, pid, digest, nkeys, pickle.loads(held))
    return out


def _lacking(files, paths, *held):
    """[(blob, name)] of the contents of `paths` that none of `held` (each keyed by blob) has, one name for each."""
    rest = {}
    for p in paths:
        if not any(files[p] in h for h in held):
            rest.setdefault(files[p], p)
    return list(rest.items())


def _fill(conn, todo):
    """Read the files of `todo` (_lacking) and store their rows, in batches, each stored before the next is read,
    so a run that is cut off leaves what it read."""
    root = puzzle_paths.PUZZLE_DIR.parent
    for start in range(0, len(todo), BATCH):
        batch = todo[start:start + BATCH]
        rows = parallel.pmap(_summary, [root / n for _, n in batch])
        _store(conn, [(b, row) for (b, _), row in zip(batch, rows)])
        if len(todo) > BATCH:
            print(f"puzzle_integrity: read {min(start + BATCH, len(todo))}/{len(todo)} uncached puzzles",
                  file=sys.stderr, flush=True)


def _summary(path):
    """_one_file's cross-file row alone, for a file the run does not judge."""
    import puzzle_integrity  # lazy: it imports this module
    puzzle = read_puzzle_view(path)
    return puzzle["id"], puzzle_integrity.content_hash(puzzle), clue_keys(puzzle), dated_row(puzzle)


def _neardups(conn, cached, files, paths, mine_rows):
    """The NEARDUP findings that name one of `mine_rows` ((pid, keys) pairs),
    from the cache's clue index: every other puzzle sharing at least THRESHOLD
    of the smaller one's clues, exactly what ClueIndex.pairs() reports for
    those pairs."""
    by_id = {}
    for path in paths:                       # the last file of an id wins, as in ClueIndex
        rid, pid, _, nkeys, _ = cached[files[path]]
        by_id[pid] = (rid, nkeys)
    found = set()
    for pid, keys in mine_rows:
        if not keys:
            continue
        marks = ",".join("?" * len(keys))
        ids = dict(conn.execute(f"SELECT id, count(*) FROM clues WHERE key IN ({marks}) GROUP BY id", list(keys)))
        for other, (rid, nkeys) in by_id.items():
            shared = ids.get(rid)
            if not shared or other == pid:
                continue
            small = min(len(keys), nkeys)
            if small >= MIN_CLUES and shared >= THRESHOLD * small and not known_copy(pid, other):
                a, b = sorted((pid, other))
                na, nb = (len(keys), nkeys) if a == pid else (nkeys, len(keys))
                found.add((a, b, shared, na, nb))
    return sorted(found)


def reprints_agree(a, b):
    """reprints.same_print of the held files of ids `a` and `b`: a book and a newspaper puzzle
    (only those are read) whose answers agree throughout."""
    kinds = {series_meta.parse_id(i)[0] == series_meta.BOOK_SERIES for i in (a, b)}
    if kinds != {True, False}:
        return False
    paths = [puzzle_paths.find(i) for i in (a, b)]
    if None in paths:
        return False
    try:
        return reprints.same_print(*(json.loads(Path(p).read_text(encoding="utf-8")) for p in paths))
    except (OSError, ValueError):
        return False


def unread_reprint(a, b):
    """Whether ids `a` and `b` are a book and a newspaper puzzle one of whose files is not on disk (the
    burn push check's sparse checkout holds only the folders a push changed). Their answers decide
    whether they are one print (one_puzzle), so such a pair is left to the whole-corpus run."""
    kinds = {series_meta.parse_id(i)[0] == series_meta.BOOK_SERIES for i in (a, b)}
    return kinds == {True, False} and None in [puzzle_paths.find(i) for i in (a, b)]


def pointed_pair(a, b):
    """puzzle_write.pointed_reprint of held ids `a` and `b`, the write gate's own test: renamed_ids.json
    points the book at the newspaper puzzle, which was filed beside it."""
    for paper, book in ((a, b), (b, a)):
        if series_meta.parse_id(paper)[0] == series_meta.BOOK_SERIES or (path := puzzle_paths.find(paper)) is None:
            continue
        try:
            if pointed_reprint(json.loads(Path(path).read_text(encoding="utf-8")), book):
                return True
        except (OSError, ValueError):
            continue
    return False


def one_puzzle(a, b):
    """Whether held ids `a` and `b` are one puzzle printed twice, not a copy filed under a wrong id:
    reprints_agree, or a book file with no answer and no annotation beside the newspaper's own copy of
    every answer on one grid, which gives way (puzzle_write.unsolved_book_yields) and is retired by
    fetch_puzzle.py --retire-yielded-books; or a book renamed_ids.json points at the newspaper puzzle
    (pointed_pair)."""
    return reprints_agree(a, b) or held_book_yields(a, b) is not None or pointed_pair(a, b)


def duplicate_groups(groups, cache_only=False):
    """The groups of ids holding the same clues that are filing slips: some pair of the group is neither
    a listed copy (known_copy) nor one_puzzle, the rule NEARDUP goes by, since a book whose clues match
    its newspaper original to the letter is no worse than one matching nearly. With `cache_only`, a pair
    whose file is not on disk (unread_reprint) is left to the whole-corpus run."""
    def fine(a, b):
        return known_copy(a, b) or one_puzzle(a, b) or (cache_only and unread_reprint(a, b))
    return sorted(sorted(ids) for ids in groups if len(ids) > 1
                  and not all(fine(a, b) for a, b in combinations(ids, 2)))


def check_table_ids(held, flags):
    """A FILED finding for each puzzle PUBLISHED_WRONG or UNLINKED_IN_SOURCE
    forgives a finding of that is not among the filed ids `held`: a row written
    ahead of its puzzle (or left after it went) forgives nothing, and is a
    finding here rather than a crash in whatever reads the puzzle it names.
    Not part of audit(): its test repos hold none of the tables' puzzles, so
    test_puzzle_integrity.py runs it over the real corpus instead."""
    import puzzle_integrity  # lazy: it imports this module
    for name in ("PUBLISHED_WRONG", "UNLINKED_IN_SOURCE"):
        for pid in sorted({pid for pid, _ in getattr(puzzle_integrity, name)} - held):
            flags.append(("FILED", pid, f"{name} forgives findings of {pid}, which is not filed"))


#: Set, each phase of audit() prints its seconds on stderr (tests.yml sets it, so the
#: log says which phase the next cut should come from). Silent otherwise.
TIMES_ENV = "CT_CHECK_TIMES"
_LAP = [time.monotonic()]


def _lap(what):
    now = time.monotonic()
    if os.environ.get(TIMES_ENV):
        print(f"puzzle_integrity: {what} {now - _LAP[0]:.1f}s", file=sys.stderr, flush=True)
    _LAP[0] = now


def audit(files, paths, today, only=None, cache_only=False, staged=False):
    """One flat list of (flag, puzzle id, what) plus the duplicate groups, over
    the puzzle files `paths` (published(files)) in `files` ({name: blob sha}, from listing()) and whatever
    else sits under puzzles/.

    With `only` (a set of published files), just those files are judged: their
    own checks, and the DUPLICATE, NEARDUP and DATE findings that name one of
    them, weighed against every other file through the cache.

    With `cache_only`, a file the cache lacks is not read: it is left out of the
    comparison (and counted on stderr), so a run costs the judged files and no more.

    `staged`: `files` is a _staged_listing(), whose uncached files are matched to the disk before they are read."""
    global _TODAY
    _TODAY = today
    judged = paths if only is None else [n for n in paths if n in only]
    root = puzzle_paths.PUZZLE_DIR.parent
    _lap("listing and published")
    results = _judge([root / n for n in judged], files)
    _lap("each puzzle's own checks")
    flags, rows = [], {}
    for path, (own, row) in zip(judged, results):
        flags.extend(own)
        rows[path] = row
    conn = _open_cache()
    cached = _cached(conn, files)
    if staged:
        paths = _as_on_disk(files, paths, cached)
    have = {files[p]: rows[p] for p in judged if files[p] not in cached}
    if have:
        _store(conn, list(have.items()))
    if not cache_only and _lacking(files, paths, cached, have):
        with _fill_turn(conn):
            # Looked at again: the run that had the turn before this one has stored most or all of it.
            _fill(conn, _lacking(files, paths, _cached(conn, files)))
    cached = _cached(conn, files)
    _lap("row cache: lookup, storing and reading the uncached")
    if cache_only:
        known = [p for p in paths if files[p] in cached]
        print(f"puzzle_integrity: {len(paths) - len(known)} of {len(paths)} puzzles not in the cache, "
              "left out of the DUPLICATE, NEARDUP and DATE comparison", file=sys.stderr)
        paths = known
    by_content = defaultdict(list)
    held = []
    for path in paths:
        _, pid, digest, _, row = cached[files[path]]
        by_content[digest].append(pid)
        held.append(row)
    cross = []
    _lap("grouping by content")
    check_dates(held, cross)
    _lap("dates")
    check_twin_clues_only(paths if only is None else judged, cross)
    _lap("twin clues-only")
    if only is None:
        check_strays(set(paths), cross, files)
        _lap("strays")
        index = ClueIndex()
        for path in paths:
            index.add_keys(rows[path][0], rows[path][2])
        pairs = index.pairs()
        _lap("near-duplicate pairs")
    else:
        pairs = _neardups(conn, cached, files, paths, [(rows[p][0], rows[p][2]) for p in judged])
    # A book and a newspaper puzzle answering alike throughout are one puzzle printed
    # twice (reprints.same_print), as a clue_index.REPRINTS row would say.
    # An unsolved book beside its newspaper copy of every answer gives way too (one_puzzle).
    pairs = [p for p in pairs if not one_puzzle(p[0], p[1])]
    if cache_only and (unread := [p for p in pairs if unread_reprint(p[0], p[1])]):
        print("puzzle_integrity: not on disk here, left to the whole-corpus run: "
              + ", ".join(f"{p[0]} beside {p[1]}" for p in unread), file=sys.stderr)
        pairs = [p for p in pairs if p not in unread]
    for a, b, k, na, nb in pairs:
        cross.append(("NEARDUP", a, f"{k} of {na} clues are the same as {b}'s ({nb}) "
                                    "— one is another's copy filed under a wrong id"))
    # A group every pair of which clue_index lists as a known copy (a reprint,
    # a syndication) is the paper printing one puzzle twice, not a filing slip.
    copies = duplicate_groups(by_content.values(), cache_only)
    if only is not None:
        mine = {rows[p][0] for p in judged}
        names = re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(mine))) + r")\b")
        cross = [f for f in cross if f[1] in mine or names.search(f[2])]
        copies = [ids for ids in copies if mine & set(ids)]
    conn.close()
    return flags + cross, copies


def refused(targets, today):
    """{repo-relative path: [what]} of the puzzle files `targets` that the
    pre-push audit would refuse: a flag on the file's own puzzle, a DUPLICATE
    group holding it, or a cross-file finding that names it (DATE's "not after
    listener-93's"), so a committer can hold those back and commit the rest.
    The other files are weighed as git's index has them (_staged_listing)."""
    root = puzzle_paths.PUZZLE_DIR.parent
    only = {puzzle_paths.resolve_puzzle(a).resolve().relative_to(root).as_posix() for a in targets}
    files = _staged_listing(only)
    paths = published(files)
    flags, copies = audit(files, paths, today, only, staged=True)
    out = {}
    for path in sorted(only & set(paths)):
        pid = json.loads((root / path).read_text(encoding="utf-8")).get("id")
        own = re.compile(rf"\b{re.escape(str(pid))}\b")
        why = [f"{flag} {fpid}: {what}" for flag, fpid, what in flags if fpid == pid or own.search(what)]
        why += ["DUPLICATE of " + ", ".join(i for i in ids if i != pid) for ids in copies if pid in ids]
        if why:
            out[path] = why
    return out
