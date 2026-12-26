#!/usr/bin/env python3
"""A checkout with only some of the puzzles, in which reading any other fails the run.

    python3 tools/part_checkout.py tree COMMIT            # everything but puzzles/
    python3 tools/part_checkout.py puzzles < SCRIPTS      # then the puzzles those scripts read
    python3 tools/part_checkout.py whole                  # the rest after all, beside running scripts

Writing out ~146k puzzle files is 8 to 13 s of a corpus shard's start (tests.yml), and most of its scripts read one
series. tests/part_puzzles.txt says which puzzles each such script reads; a shard that is dealt only those scripts
(tools/ci_shards.js) has their puzzles and no others.

A missing file would be found by nobody: a sweep would list fewer puzzles and pass. So every puzzle that is not checked out
is there by name, and a listing, a glob, a `find` or a stat for its presence says what it says in a full checkout. What the
name leads to is no puzzle: one file a folder (ABSENT), linked under each name, whose text says so and is not JSON.
tools/run_scripts.py watches those files (Watch, below: the kernel reports every open of one, by any process and under any
name) and fails the run when one was opened, whatever the script that did it made of what it read.

Git holds every puzzle still (the whole store is restored), so `git show`, `ls-tree` and `cat-file` answer as ever. The
index has the absent ones marked skip-worktree, so git does not call them modified. Only a file's size and times are not
the puzzle's.
"""
import collections
import concurrent.futures
import ctypes
import os
import re
import select
import struct
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = "tests/part_puzzles.txt"
#: Under .git: the one file of each folder with absent puzzles, named puzzles,<series>,<year>.
ABSENT = "ct-absent"
#: A sample of the corpus: files[K::N] of puzzle_paths.puzzle_files(), whose order `sample` keeps.
EVERY = re.compile(r"every:([1-9][0-9]*)\+([0-9]+)")


def git(*args, stdin=None):
    return subprocess.run(["git", *args], input=stdin, check=True, stdout=subprocess.PIPE).stdout


def git_dir(root=None):
    out = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=root, check=True, capture_output=True, text=True)
    return Path(out.stdout.strip())


def table(text):
    """{script, or "<script> <i>/<n>" for one slice of it: its patterns}. A pattern ending in / is a folder with all below it,
    <folder>/*.json the puzzles there without their blog sidecars, every:N+K each Nth puzzle from the Kth on (0 the first) of
    the whole corpus in name order, with its sidecar, another a puzzle's name with no suffix; @name is the patterns of the line `@name: ...` above."""
    rows = {}
    for line in text.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, colon, said = line.partition(":")
        if not colon or name in rows:
            raise SystemExit(f"{TABLE}: {'listed twice' if colon else 'no colon'}: {line}")
        patterns = []
        for p in said.split():
            if p.startswith("@") and p not in rows:
                raise SystemExit(f"{TABLE}: {name} names {p}, which no line above it says")
            patterns += rows[p] if p.startswith("@") else [p]
        for p in patterns:
            if not EVERY.fullmatch(p) and (not p.startswith("puzzles/") or p == "puzzles/"):
                raise SystemExit(f"{TABLE}: {name} names {p}, not a folder or a puzzle under puzzles/")
        rows[name] = patterns
    return rows


def group(name):
    """The series of the table's line `@name`, for a sweep that is cut in slices by series."""
    return {p.split("/")[1] for p in table((ROOT / TABLE).read_text(encoding="utf-8"))[name]}


def reads(rows, item):
    """The patterns of a script or of one slice of it, or None when the table has neither."""
    return rows.get(item, rows.get(item.split(" ")[0]))


def sample(names, every):
    """The puzzles of an every:N+K, with no suffix. A script that lists them in any other order opens one that is not here,
    and fails."""
    step, start = map(int, EVERY.fullmatch(every).groups())
    return {n.removesuffix(".json") for n in sorted(n for n in names if n.endswith(".json"))[start::step]}


def wanted(names, patterns):
    """(the names a checkout for these patterns has, the rest). A pattern that fits no name is an error: it was misspelt, or
    what it named has moved, and its script would read none."""
    folders = tuple({p for p in patterns if p.endswith("/")})
    bare = tuple({p.removesuffix("*.json") for p in patterns if p.endswith("/*.json")})
    samples = {p: sample(names, p) for p in set(patterns) if EVERY.fullmatch(p)}
    files = {p for p in patterns if not p.endswith(("/", "/*.json")) and p not in samples}.union(*samples.values())
    have, rest, met = [], [], set()
    for name in names:
        stem = name.rsplit(".", 1)[0]
        if stem in files:
            met.add(stem)
        elif name.count("/") == 1:   # puzzles/.gitattributes, which git reads
            pass
        elif not (name.startswith(folders) or name.endswith(".json") and name.startswith(bare)):
            rest.append(name)
            continue
        have.append(name)
    met.update(f for f in {*folders, *bare} if any(name.startswith(f) for name in have))
    if lost := {*folders, *bare, *files, *(p for p, those in samples.items() if not those)} - met:
        raise SystemExit(f"{TABLE} names puzzles this commit does not have: {' '.join(sorted(lost))}")
    return have, rest


def listing(*under):
    return [os.fsdecode(n) for n in git("ls-files", "-z", "--", *under).split(b"\0") if n]


def nul(names):
    return b"".join(os.fsencode(n) + b"\0" for n in names)


def write_out(names):
    if names:
        git("-c", "checkout.workers=0", "checkout-index", "-f", "-u", "-z", "--stdin", stdin=nul(names))


def tree(commit):
    """The commit's files but the puzzles, which the index marks as not here."""
    git("symbolic-ref", "HEAD", "refs/heads/master")
    git("update-ref", "refs/heads/master", commit)
    git("read-tree", "--reset", commit)
    git("update-index", "-z", "--skip-worktree", "--stdin", stdin=nul(listing("puzzles")))
    write_out(listing(".", ":!puzzles"))


def puzzles(scripts):
    """The puzzles the scripts read, and every other one as a name that leads to no puzzle."""
    rows = table(Path(TABLE).read_text(encoding="utf-8"))
    scripts = {s.strip() for s in scripts if s.strip()}
    if unlisted := {s for s in scripts if reads(rows, s) is None}:
        raise SystemExit(f"{TABLE} does not say which puzzles these read: {' '.join(sorted(unlisted))}")
    names = listing("puzzles")
    have, rest = wanted(names, [p for s in scripts for p in reads(rows, s)])
    hold = git_dir() / ABSENT
    hold.mkdir()   # there already: this is no fresh checkout
    began = time.monotonic()
    git("update-index", "-z", "--no-skip-worktree", "--stdin", stdin=nul(have))
    # Every folder before the two that fill them start: git takes one made since it looked for a file in its way, and stops.
    for folder in {os.path.dirname(name) for name in names}:
        os.makedirs(folder, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(1) as beside:
        writing = beside.submit(write_out, have)
        folders = name_only(rest, hold)
        named = time.monotonic() - began
        writing.result()
    there = sum(len(files) for _, _, files in os.walk("puzzles"))
    if there != len(names):
        raise SystemExit(f"{there} files under puzzles/, and the commit has {len(names)}")
    print(f"{len(have)} puzzle file(s) checked out for {len(scripts)} script(s); {len(rest)} more are names alone, in {folders} "
          f"folders, and opening one fails the run ({named:.1f}s for the names, {time.monotonic() - began:.1f}s in all)")


def name_only(rest, hold):
    """Each of these puzzles' names, leading to its folder's one file that says it is not here. The number of folders."""
    folders = collections.defaultdict(list)
    for name in rest:
        folders[os.path.dirname(name)].append(name)
    for folder, inside in folders.items():
        one = hold / folder.replace("/", ",")
        one.write_text(f"NOT CHECKED OUT: this shard has only the puzzles {TABLE} names; {folder} is not all here\n", encoding="utf-8")
        one.chmod(0o444)
        for name in inside:
            os.link(one, name)
    return len(folders)


def whole(root=ROOT):
    """Every absent puzzle checked out after all, in place of its name, while scripts run beside it: for a job that finds
    it has to read the corpus (tools/row_share.py). Nothing to do in a full checkout."""
    hold = git_dir(root) / ABSENT
    if not hold.exists():
        return
    ids = {one.stat().st_ino for one in hold.iterdir()}
    os.chdir(root)
    names = [n for n in listing("puzzles") if os.stat(n).st_ino in ids]
    # Through an index of its own: a script's `git status` may hold the other's lock, and that one still marks these as
    # not here, which says no more than that git need not look at them.
    aside = hold.parent / "ct-whole"
    own = ["env", f"GIT_INDEX_FILE={hold.parent / 'ct-whole-index'}", "git", "-c", "checkout.workers=0"]
    subprocess.run([*own, "read-tree", "HEAD"], check=True)
    subprocess.run([*own, "checkout-index", "-z", "--stdin", f"--prefix={aside}/"], input=nul(names), check=True)
    for name in names:   # put in place whole, so that no listing meanwhile is a file short
        os.replace(aside / name, name)
    print(f"checked out the {len(names)} puzzle file(s) that were names alone")


class Watch:
    """The kernel's word of each open of one of these files or folders, {path: what to call it}, by inode: any process, any
    name or link. A folder is opened when it is listed; opening what is in it does not count."""
    OPEN = 0x20
    OVERFLOW = 0x4000

    def __init__(self, paths):
        libc = ctypes.CDLL(None, use_errno=True)
        self.fd = libc.inotify_init1(os.O_CLOEXEC | os.O_NONBLOCK)
        self.folders = {}
        if self.fd < 0:
            raise OSError(ctypes.get_errno(), "inotify_init1")
        for one, name in paths.items():
            wd = libc.inotify_add_watch(self.fd, os.fsencode(one), self.OPEN)
            if wd < 0:
                raise OSError(ctypes.get_errno(), f"cannot watch {one}")
            self.folders[wd] = name
        if not self.folders:
            raise SystemExit("nothing to watch: which puzzles are absent is not known")

    def waiting(self, seconds):
        """Whether an open is there to be told, or comes within so many seconds."""
        return bool(select.select([self.fd], [], [], seconds)[0])

    def opened(self):
        """What was opened since the last call, by its name (for an absent puzzle, its folder's)."""
        got = set()
        while self.waiting(0):
            data = os.read(self.fd, 1 << 16)
            at = 0
            while at < len(data):
                wd, mask, _, size = struct.unpack_from("iIII", data, at)
                at += 16 + size
                if mask & self.OVERFLOW:
                    got.add("(so many that the kernel lost count)")
                elif mask & self.OPEN and not size:   # with a size, a file in a watched folder
                    got.add(self.folders[wd])
        return got


def watch(root=ROOT):
    """A Watch when this checkout has absent puzzles, else None."""
    try:
        hold = git_dir(root) / ABSENT
    except (OSError, subprocess.CalledProcessError):
        return None   # no repository: a fixture's folder
    return Watch({one: one.name.replace(",", "/") for one in sorted(hold.iterdir())}) if hold.exists() else None


def watch_light(root=ROOT):
    """A Watch of every folder of puzzles, for a checkout that has a few of them and no names of the others."""
    return Watch({one: str(one.relative_to(root)) for one in sorted(Path(root).glob("puzzles/*/*")) if one.is_dir()})


if __name__ == "__main__":
    os.chdir(ROOT)
    match sys.argv[1:]:
        case ["tree", commit]:
            tree(commit)
        case ["puzzles"]:
            puzzles(sys.stdin.read().splitlines())
        case ["whole"]:
            whole()
        case _:
            raise SystemExit(__doc__)
