#!/usr/bin/env python3
"""The corpus index, built in a CI checkout that has no puzzle files yet, for the other jobs of its run.

    light_index.py build TAR    # builds puzzles/index.json and idx/, and packs them (tools/handed_index.py)
    light_index.py check TAR    # in a full checkout: the index made there from the files is TAR's, byte for byte

A push changes a few puzzles of 111,000, and the row store (tools/row_cache.py) holds the rows of the rest by the
git blob each was made from. Git knows every blob's id without the file, so the build needs the files of the changed
puzzles only: this has the index some 20 s after a push, before the full checkout is there to build one from.

It is fetch_puzzle.reindex() itself, on the same rows under the same keys. What differs is where it looks:

- the puzzle files and blog sidecars are listed off git, not the folders (_listed_files, _sidecars);
- a file is fetched when it is wanted: those of every row about to be made (_made), and any other at the moment it is
  opened or looked up (_opened, _found). Nothing here can take a file that is not on disk for one that does not exist;
- a sidecar's hash is kept by its blob id (HASHES), and read off the file for one not seen before;
- a stored row's shim is taken to be the one the row was made with. Each job that takes the index holds its own shims
  to those hashes (handed_index.take).

With more than FEW files to fetch (new code: every row is to be made again) it packs a note that says so, and the jobs
that wait for the index build their own from their full checkouts. tests/test_light_index.py builds a small corpus both
ways, and each push's `generated` job (tests.yml) runs `check`: the puzzles listed off the folders and every file and
sidecar read there. That build takes a stored row's shim as this one does; the takers hold the shims.
"""
import functools
import hashlib
import json
import multiprocessing
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blog_store
import fetch_puzzle
import handed_index
import parallel
import puzzle_integrity
import puzzle_paths
import shim_record

ROOT = puzzle_paths.PUZZLE_DIR.parent
#: The folder tools/light_puzzles.sh watches: it has the network and the credentials, and this has neither.
ASK = "CT_PUZZLE_ASK"
#: The command `check` waits for TAR with, beside its own build: that build needs nothing of it (it waited 20 s to begin).
WAIT = "CT_LIGHT_WAIT"
#: Where that build leaves its rows for the comparison.
ROWS = "rows.json"
#: {git blob id: blog_store.hashes()'s hash of those bytes}, kept from run to run.
HASHES = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "cryptic-teacher" / "sidecar-hashes.json"
#: More files than this and a full checkout is as quick.
FEW = 6000
WAIT_S = 60

_BLOBS = {}   # {path under the root: blob id} of every file git has under puzzles/
_ASKED = [0]


class TooMany(SystemExit):
    pass


def _tracked():
    if not _BLOBS:
        for rec in puzzle_integrity._git("ls-files", "-s", "-z", "--", "puzzles"):
            meta, name = rec.split("\t", 1)
            _BLOBS[name] = meta.split()[1]
    return _BLOBS


def bring(names, most=None):
    """Have the tracked files `names` (paths under the root) on disk; those that are there already cost a stat."""
    want = sorted({n for n in names if n in _tracked() and not (ROOT / n).exists()})
    if not want:
        return
    most = most or FEW
    if len(want) > most:
        raise TooMany(f"light index: {len(want)} files to fetch, and {most} is the most")
    _ASKED[0] += 1
    ask = Path(os.environ[ASK]) / f"{os.getpid()}-{_ASKED[0]}"
    ask.with_suffix(".part").write_text("".join(f"{_BLOBS[n]} {n}\n" for n in want))
    os.replace(ask.with_suffix(".part"), ask.with_suffix(".want"))
    done, end = ask.with_suffix(".done"), time.monotonic() + WAIT_S
    while not done.exists():
        if time.monotonic() > end:
            raise SystemExit(f"light index: {len(want)} file(s) did not come in {WAIT_S}s")
        time.sleep(0.02)
    if gone := [n for n in want if not (ROOT / n).exists()]:
        raise SystemExit(f"light index: {len(gone)} file(s) did not come, {gone[0]} for one: {done.read_text().strip()}")
    print(f"light index: {len(want)} file(s) fetched, {want[0]} for one", file=sys.stderr)


def _name(path):
    """`path` under the root, as git names it, or None."""
    path = os.path.abspath(os.fsdecode(path))
    lead = os.path.join(str(ROOT), "")
    return path[len(lead):].replace(os.sep, "/") if path.startswith(lead) else None


def _with_sidecar(name):
    return name, name.removesuffix(".json") + blog_store.SUFFIX


def _opened(event, args):
    """The audit hook: a tracked file under puzzles/ is fetched before it is opened, and a folder of them is not listed,
    since what is on disk of it here is not what the commit has."""
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        name = _name(args[0])
        if name and name.startswith("puzzles/") and name in _BLOBS and not os.path.lexists(args[0]):
            bring([name])
    elif event in ("os.scandir", "os.listdir") and isinstance(args[0], (str, bytes, os.PathLike)):
        name = _name(args[0])
        if name and name.startswith("puzzles/") and not name.startswith("puzzles/idx"):
            raise RuntimeError(f"light index: {name} would be listed off a disk that does not hold it all")


def _listed_files():
    """puzzle_paths._all_puzzle_files(), off git."""
    return [ROOT / n for n in puzzle_integrity.published(puzzle_integrity.listing())]


_find = puzzle_paths.find


def _found(pid):
    """puzzle_paths.find(), off git; the file is on disk when this returns it."""
    if not _FILED:
        for name in _listed_files():
            if _FILED.setdefault(name.stem, name) != name:
                raise SystemExit(f"{name.stem} is filed twice: {_FILED[name.stem]}, {name}")
    path = _FILED.get(pid)
    if path:
        bring(_with_sidecar(_name(path)))
    return path


_FILED = {}


@functools.cache
def _series_listing(series):
    """puzzle_paths._folder_listing(), off git; a file it names is fetched when it is opened."""
    out = {}
    for name in _listed_files():
        if name.parent.parent.name == series:
            out[name.stem] = None if name.stem in out else name
    return out


def _sidecars():
    """fetch_puzzle._sidecars_there(), off git."""
    return {os.path.join(str(ROOT), n) for n in _tracked() if n.endswith(blog_store.SUFFIX)}


def _sidecar_hashes():
    """blog_store.hashes(), each by its blob id; the ones not seen before off their files."""
    try:
        held = json.loads(HASHES.read_text())
    except (OSError, ValueError):
        held = {}
    sides = {n: b for n, b in _tracked().items() if n.endswith(blog_store.SUFFIX)}
    if new := [n for n, b in sides.items() if b not in held]:
        bring(new, most=len(sides))   # all 34,000 (170 MB) when the kept hashes are lost: once, and the next run has them
        for n in new:
            held[sides[n]] = hashlib.sha1((ROOT / n).read_bytes()).hexdigest()[:16]
        kept = {b: held[b] for b in sides.values()}
        HASHES.parent.mkdir(parents=True, exist_ok=True)
        part = HASHES.with_suffix(".part")
        part.write_text(json.dumps(kept, separators=(",", ":")))
        os.replace(part, HASHES)
    return {n.rsplit("/", 1)[1].removesuffix(blog_store.SUFFIX): held[b] for n, b in sides.items()}


_pmap = parallel.pmap


def _made(fn, items, *rest, **kw):
    """parallel.pmap(), the files its puzzles need fetched first and in one go."""
    items = list(items)
    bring(n for p in items if isinstance(p, Path) and (name := _name(p)) for n in _with_sidecar(name))
    return _pmap(fn, items, *rest, **kw)


_deps_now = fetch_puzzle.index_deps_now


def _row_deps_now():
    """fetch_puzzle.index_deps_now(), but for the shim (its third): the one the row was made with (its `v`)."""
    of = _deps_now()

    def deps(path, row):
        side, nina, _, *rest = of(path, row)
        return (side, nina, row["v"], *rest)
    return deps


def look_to_git():
    """Point this process at git for what the checkout does not hold."""
    _tracked()
    puzzle_paths._all_puzzle_files = _listed_files
    puzzle_paths.find = _found
    puzzle_paths._folder_listing = _series_listing   # find_listed's, from the 17th puzzle of a series on
    parallel.pmap = _made
    blog_store.hashes = _sidecar_hashes
    fetch_puzzle._sidecars_there = _sidecars
    fetch_puzzle.index_deps_now = _row_deps_now
    shim_record.reader = lambda: lambda name: None
    sys.addaudithook(_opened)


def build(tar):
    (ROOT / "puzzles").mkdir(exist_ok=True)
    look_to_git()
    try:
        index = fetch_puzzle.reindex()
    except TooMany as err:
        print(f"::notice title=Index left to the full checkouts::{err}")
        handed_index.pack_none(tar, str(err), ROOT)
        return
    except BaseException as err:
        # The others are told at once: they waited 45 s for one that had failed (run 51185608972).
        handed_index.pack_none(tar, f"its build failed: {err}"[:300], ROOT)
        raise
    finally:
        # The ratings are made in a process of their own, which a build that stops leaves waiting to be asked: the
        # end of this one would wait for it in turn, for ever.
        for child in multiprocessing.active_children():
            child.terminate()
    handed_index.pack_light(tar, {p["file"]: p["v"] for p in index["puzzles"] + index["unlisted"]}, ROOT)


_write_index = fetch_puzzle.write_index


def _theirs(tar, theirs):
    """`tar` unpacked in `theirs`: what it says of itself, or None when there is no index in it to check."""
    if not tar.is_file():
        print("::warning title=No early index::none came to be checked; every job built its own")
        return None
    theirs.mkdir()
    subprocess.run(["tar", "--zstd", "-xf", tar, "-C", theirs], check=True)
    told = json.loads((theirs / handed_index.MANIFEST).read_text())
    if "none" in told:
        print(f"light index: none was built ({told['none']}); every job built its own")
        return None
    return told


def _make(mine):
    """Build this checkout's index under `mine`, and leave its rows in mine/ROWS."""
    os.setsid()   # check() stops it with all it started
    os.environ.pop("CT_ROWS_JOB", None)   # it takes no part in sharing out cold rows (row_share.fill): it is stopped then

    def written(index):
        here, puzzle_paths.PUZZLE_DIR = puzzle_paths.PUZZLE_DIR, mine / "puzzles"
        try:
            _write_index(index)
        finally:
            puzzle_paths.PUZZLE_DIR = here

    shim_record.reader = lambda: lambda name: None
    fetch_puzzle.index_deps_now, fetch_puzzle.write_index = _row_deps_now, written
    index = fetch_puzzle.reindex()
    (mine / ROWS).write_text(json.dumps({p["file"]: p for p in index["puzzles"] + index["unlisted"]}))


def check(tar):
    """Build the index from this full checkout, beside it and not in it, and compare. The build does not wait for the
    one it is held to, and is stopped when there is none: every row may be to make then, as it is in the other jobs."""
    with tempfile.TemporaryDirectory() as tmp:
        mine, theirs = Path(tmp) / "mine", Path(tmp) / "theirs"
        (mine / "puzzles").mkdir(parents=True)
        build = multiprocessing.get_context("fork").Process(target=_make, args=(mine,))
        build.start()
        told = None
        try:
            if os.environ.get(WAIT):
                subprocess.run(os.environ[WAIT], shell=True)   # its failing leaves no file, which is said
            told = _theirs(tar, theirs)
        finally:
            if told is None:
                build.terminate()
                try:
                    os.killpg(build.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass   # not a group of its own yet, or over
            build.join()
        if told is None:
            return
        if build.exitcode:
            sys.exit(f"light index: this checkout's own build failed (exit {build.exitcode})")
        rows = json.loads((mine / ROWS).read_text())
        (mine / ROWS).unlink()
        if told["commit"] != handed_index.head(ROOT):
            sys.exit(f"light index: built at {told['commit']}, and this is {handed_index.head(ROOT)}")
        files = {p.relative_to(mine).as_posix() for p in mine.rglob("*") if p.is_file()}
        sent = {f for f in told["files"] if f == "puzzles/index.json" or f.startswith("puzzles/idx/")}
        bad = sorted(files ^ sent) + sorted(f for f in files & sent if (mine / f).read_bytes() != (theirs / f).read_bytes())
        if bad or told["hashes"] != {n: p["v"] for n, p in rows.items()}:
            sent = json.loads((theirs / "puzzles/index.json").read_text(encoding="utf-8"))
            sent = {p["file"]: p for p in sent["puzzles"] + sent["unlisted"]}
            moved = sorted(n for n in rows.keys() | sent.keys() if rows.get(n) != sent.get(n))
            sys.exit(f"light index: NOT the index this checkout's files make. {len(bad)} file(s) differ: {bad[:5]}; "
                     f"{len(moved)} row(s): {moved[:10]}")
        print(f"light index: its {len(files)} files and {len(rows)} rows are the ones this checkout's files make")


def main(argv):
    if len(argv) != 3 or argv[1] not in ("build", "check"):
        sys.exit(__doc__.split("\n\n")[1])
    {"build": build, "check": check}[argv[1]](Path(argv[2]).resolve())


if __name__ == "__main__":
    main(sys.argv)
