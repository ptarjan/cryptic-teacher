#!/usr/bin/env python3
"""A job's checkout whose puzzle files are the main checkout's own, one inode
under two names, for a machine with a small footprint (tools/footprint.py).

    python3 tools/link_tree.py fill MAIN TREE      # a tree just added with --no-checkout
    python3 tools/link_tree.py refresh MAIN TREE   # a tree reused: share again what has drifted
    python3 tools/link_tree.py status TREE         # how much of a tree is its own

puzzles/ is 4.2 GB of a 4.3 GB checkout. Linked, it costs a tree its folders
and an index, and is there in seconds. Only puzzles/ is shared, and there only
the files git tracks: tools/ is written in place by many jobs, and what is
generated under puzzles/ (index.json, idx/, shims) is each tree's own.

What keeps one tree's work out of the others:
  * git replaces a file it changes (unlink, then a new one), and so does every
    tool here (json_merge.write_atomic; tests/test_inplace_puzzle_writers.py).
    The new file is that tree's alone, and the others keep the old one.
  * a shared file is read-only (chmod a-w, before it gets its second name), so
    a write into it is refused rather than seen by every tree. The mode is the
    inode's, so the main checkout's file is read-only with it. That stops no
    replacement: it asks the folder's permission, not the file's.
  * root is refused nothing, so nothing is linked for root, nor where a write
    into a read-only file is found to go through.

The main checkout may move to a new commit meanwhile. Its index is copied
first, with its time, and `git reset --hard` then compares each file with it:
one replaced since is another inode with another time, is read, and is written
out again as the tree's own when its content is not the commit's.

A link or a chmod changes a file's ctime, for which git would read every
puzzle of the main checkout again at its next `git status`, so `fill` sets
core.trustctime=false (the repository's config, which every worktree reads).
Size, mtime and inode still tell git of a change.

`fill` exits 1 with nothing linked when any of this cannot be had, and
tools/nightly_worktree.sh then runs no job: a machine with the switch on has no
room for whole trees, and a quiet 4.3 GB each would fill its disk.
`refresh` never fails a run: what it cannot share stays the tree's own.
"""
import contextlib
import os
import re
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

SHARED = "puzzles"
#: In a tree's git dir: its mtime is when its files were last linked. It holds the commit they were linked at
#: and, NUL-separated, the puzzles that could not be shared then: the next refresh looks only at those and at
#: what that commit and HEAD differ in. Empty, it looks at every puzzle.
STAMP = "ct-linked"
#: Every commit leaves the puzzles it changed twice on the disk, the main
#: checkout's and the tree's (10,000 a day), so a reused tree is linked again
#: when it was last done this long ago.
REFRESH_SECS = 20 * 3600
#: The main checkout's fast-forward holds this lock (nightly_worktree.sh, _ct_follow_origin).
FOLLOW_LOCK = "ct-follow-origin.lock"
WRITE = stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH


class CannotLink(Exception):
    pass


def git(tree, *args, data=None, check=True):
    r = subprocess.run(["git", "-C", str(tree), *args], input=data, capture_output=True, check=False)
    if r.returncode and check:
        raise CannotLink(f"git {args[0]} in {tree}: {r.stderr.decode(errors='replace').strip()[:200]}")
    return r.stdout


def git_path(tree, *args):
    return Path(os.fsdecode(git(tree, "rev-parse", "--path-format=absolute", *args).strip()))


def home_name(path):
    """`path` by its name under $HOME, when the same folder is there too. A
    container can have one folder mounted twice (the Mac's /data/home is also
    /Users/pt), and a link from one mount to the other is refused ("Invalid
    cross-device link") although the disk is one. resolve() does not see it:
    neither name is a symlink."""
    path, home = Path(path).resolve(), Path.home().resolve()
    if home in path.parents:
        return path
    for i in range(1, len(path.parts)):
        there = home.joinpath(*path.parts[i:])
        with contextlib.suppress(OSError):
            if os.path.samefile(there, path):
                return there
    return path


def write_refused(path):
    """Whether this process may not write into `path`. Nothing is written."""
    try:
        os.close(os.open(path, os.O_WRONLY | os.O_APPEND))
    except PermissionError:
        return True
    return False


def protected(tree):
    """Raise unless a read-only file in `tree` refuses this user's writes."""
    if os.geteuid() == 0:
        raise CannotLink("root is refused no write, so a shared file would not be safe")
    probe = Path(tree) / f".ct-link-probe.{os.getpid()}.part"
    try:
        probe.write_bytes(b"x")
        probe.chmod(0o444)
        if not write_refused(probe):
            raise CannotLink("a write into a read-only file is not refused here")
    finally:
        probe.unlink(missing_ok=True)


@contextlib.contextmanager
def main_still(main, wait):
    """Hold the main checkout's fast-forward off for up to `wait` seconds'
    asking; yields whether it is held. Another git may still move it."""
    import fcntl
    with open(git_path(main, "--git-common-dir") / FOLLOW_LOCK, "a") as f:
        until, held = time.monotonic() + wait, False
        while not held:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                held = True
            except BlockingIOError:
                if time.monotonic() >= until:
                    break
                time.sleep(0.5)
        yield held


def ignore_ctime(main):
    """core.trustctime=false for the repository, written only when it is not."""
    for _ in range(5):
        if git(main, "config", "--type=bool", "--get", "core.trustctime", check=False).strip() == b"false":
            return
        git(main, "config", "core.trustctime", "false", check=False)   # another job may hold config.lock
        time.sleep(0.2)
    raise CannotLink("core.trustctime could not be set")


def share(src, dst):
    """Give `src` the second name `dst`, read-only first. The stat of what
    `dst` now is, or None when it is not shared (gone, no file, another user's)."""
    try:
        st = os.lstat(src)
        if not stat.S_ISREG(st.st_mode):
            return None
        if st.st_mode & WRITE:
            os.chmod(src, stat.S_IMODE(st.st_mode) & ~WRITE)
        os.link(src, dst)
    except (FileNotFoundError, PermissionError):
        return None
    st = os.lstat(dst)
    if st.st_mode & WRITE:   # `src` was replaced between the two
        os.chmod(dst, stat.S_IMODE(st.st_mode) & ~WRITE)
    return st


def tracked(tree):
    """{path: (mode, blob)} of the puzzle files in the tree's index."""
    out = {}
    for row in git(tree, "ls-files", "-z", "-s", "--", SHARED).split(b"\0"):
        if row:
            said, name = row.split(b"\t", 1)
            mode, blob, stage = said.split()
            if stage == b"0" and mode.startswith(b"100"):
                out[os.fsdecode(name)] = (mode, blob)
    return out


def whole(main):
    """Raise unless the main checkout has every file its index lists and says so plainly."""
    if git(main, "config", "--type=bool", "--get", "core.sparseCheckout", check=False).strip() == b"true":
        raise CannotLink("the main checkout is sparse")
    if git(main, "config", "--get", "core.fsmonitor", check=False).strip() not in (b"", b"false"):
        raise CannotLink("the main checkout's index is kept by a file monitor")
    if odd := {row[:1] for row in git(main, "ls-files", "-z", "-v", "--", SHARED).split(b"\0")} - {b"H", b""}:
        raise CannotLink(f"the main checkout's index has entries git does not check ({b' '.join(sorted(odd)).decode()})")


def copy_index(main, tree):
    """The main checkout's index, and the shared one it may be split from, as
    the tree's. Their times are kept: git trusts an entry as old as the index
    less than an older one."""
    index, to = git_path(main, "--git-path", "index"), git_path(tree, "--absolute-git-dir")
    for _ in range(3):
        base = git(main, "rev-parse", "--path-format=absolute", "--shared-index-path").strip()
        for src in ([Path(os.fsdecode(base))] if base else []) + [index]:
            shutil.copy2(src, to / "ct-link-index.part")   # whole or not at all: a tree with half an index is no tree
            os.replace(to / "ct-link-index.part", to / src.name)
        if subprocess.run(["git", "-C", str(tree), "ls-files", "--", ".gitattributes"], capture_output=True).returncode == 0:
            return
    raise CannotLink("the main checkout's index could not be copied")


def undo(tree):
    """Take the tree back to what `git worktree add --no-checkout` left. Only names go."""
    folder = Path(tree) / SHARED
    if not folder.is_symlink():
        shutil.rmtree(folder, ignore_errors=True)
    for f in git_path(tree, "--absolute-git-dir").glob("*index*"):
        if f.name == "index" or f.name.startswith("sharedindex."):
            f.unlink(missing_ok=True)


def fill(main, tree):
    """Check a tree out at its HEAD, its puzzles linked. How many are."""
    main, tree = home_name(main), home_name(tree)
    if main == tree or not (tree / ".git").is_file():
        raise CannotLink(f"{tree} is no worktree")
    if (tree / SHARED).exists() or (tree / SHARED).is_symlink():
        raise CannotLink(f"{tree}/{SHARED} is there already")
    if not (main / SHARED).is_dir() or os.stat(main / SHARED).st_dev != os.stat(tree).st_dev:
        raise CannotLink(f"{main}/{SHARED} is not on the tree's disk")
    protected(tree)
    whole(main)
    ignore_ctime(main)
    count = 0
    try:
        with main_still(main, 60):
            copy_index(main, tree)
            made = set()
            for name in tracked(tree):
                folder, _, _ = name.rpartition("/")
                if folder not in made:
                    os.makedirs(tree / folder, exist_ok=True)
                    made.add(folder)
                st = share(f"{main}/{name}", f"{tree}/{name}")
                if st is None:
                    continue
                if not count and not write_refused(tree / name):
                    raise CannotLink("a write into a shared file is not refused")
                count += 1
        if not count:
            raise CannotLink("no file could be linked")
        git(tree, "reset", "-q", "--hard")
        # The files that did write out are as new as the index, to the second, and git trusts no such entry:
        # it runs a filter (.gitattributes) over each of 1,000 tables at the next look, 45 s of python starts.
        # Nothing else is in the tree yet, so in the next second the index is newer than all it lists.
        time.sleep(1.01 - time.time() % 1)
        os.utime(git_path(tree, "--git-path", "index"))
        mark(git_path(tree, "--absolute-git-dir") / STAMP, head_of(tree), ())
    except BaseException:
        undo(tree)
        raise
    return count


#: One entry of `git ls-files -z -s --debug`, whose layout git does not promise:
#: nothing matches another one, and then nothing is linked.
ENTRY = re.compile(rb"(100\d{3}) ([0-9a-f]+) 0\t([^\0]+)\0  ctime: \d+:\d+\n  mtime: (\d+):(\d+)\n"
                   rb"  dev: \d+\tino: (\d+)\n  uid: \d+\tgid: \d+\n  size: (\d+)\tflags: [0-9a-f]+\n")


def settled(tree, names):
    """{path: (mode, blob, mtime ns, inode, size)} of the checkout's puzzles
    in `names` as git last found them, without those as new as the index itself."""
    index = os.stat(git_path(tree, "--git-path", "index")).st_mtime_ns
    out = {}
    for m in ENTRY.finditer(git(tree, "ls-files", "-z", "-s", "--debug", "--", SHARED)):
        mode, blob, name, sec, ns, ino, size = m.groups()
        at = int(sec) * 10 ** 9 + int(ns)
        if at < index and (name := os.fsdecode(name)) in names:
            out[name] = (mode, blob, at, int(ino), int(size))
    return out


def seen_as(st):
    """A file's stat as `settled` holds it."""
    return (st.st_mtime_ns, st.st_ino & 0xFFFFFFFF, st.st_size)


def head_of(tree):
    return git(tree, "rev-parse", "HEAD").strip()


def mark(stamp, commit, owed):
    part = stamp.with_name(f"{stamp.name}.{os.getpid()}.part")
    part.write_bytes(b"\0".join([commit, *(os.fsencode(n) for n in sorted(owed))]))
    os.replace(part, stamp)


def drifted(tree, stamp, head):
    """The puzzles that may be in two files since the tree was last linked, or
    None when that is not known and every puzzle may be."""
    try:
        base, *owed = stamp.read_bytes().split(b"\0")
    except OSError:
        return None
    if not base or git(tree, "cat-file", "-t", os.fsdecode(base), check=False).strip() != b"commit":
        return None
    changed = git(tree, "diff-tree", "-r", "-z", "--name-only", "--no-renames", os.fsdecode(base), os.fsdecode(head),
                  "--", SHARED).split(b"\0")
    return {os.fsdecode(n) for n in [*changed, *owed] if n}


def refresh(main, tree, now=None):
    """Share again each puzzle that the main checkout and the tree hold as the
    same blob in two files. How many were. The tree is at rest (its lease is held)."""
    main, tree = home_name(main), home_name(tree)
    stamp = git_path(tree, "--absolute-git-dir") / STAMP
    with contextlib.suppress(OSError):
        if (time.time() if now is None else now) - stamp.stat().st_mtime < REFRESH_SECS:
            return 0
    if main == tree or not (tree / SHARED).is_dir() or (tree / SHARED).is_symlink() or \
            os.stat(main / SHARED).st_dev != os.stat(tree / SHARED).st_dev:
        return 0
    if git(tree, "config", "--type=bool", "--get", "core.sparseCheckout", check=False).strip() == b"true":
        return 0
    protected(tree)
    head = head_of(tree)
    names = drifted(tree, stamp, head)
    if names is not None and not names:
        mark(stamp, head, ())
        return 0
    whole(main)
    ignore_ctime(main)
    done, owed = [], set()
    with main_still(main, 0) as held:
        if not held:
            return 0   # the next run's
        # Before the work, not after: it takes minutes on a busy disk, a job killed in it would do it over at
        # every start, and what is left unshared costs only space until the next day's.
        stamp.touch()
        entries = tracked(tree)
        names = set(entries) if names is None else names & entries.keys()
        theirs, ours = settled(main, names), settled(tree, names)
        for name in names:
            src, dst = f"{main}/{name}", f"{tree}/{name}"
            try:
                st, own = os.lstat(src), os.lstat(dst)
            except OSError:
                owed.add(name)
                continue
            if st.st_ino == own.st_ino:
                continue
            mode, blob, *seen = theirs.get(name, (None, None))
            # behind or ahead in the main checkout, or a file the tree has written since git last looked
            if (mode, blob) != entries[name] or seen_as(own) != ours.get(name, ())[2:]:
                owed.add(name)
                continue
            folder, _, base = dst.rpartition("/")
            part = f"{folder}/.{base}.{os.getpid()}.part"
            try:
                st = share(src, part)
                # what git found under this name, not one put there since
                if st and seen_as(st) == tuple(seen):
                    os.replace(part, dst)
                    done.append(name)
                else:
                    owed.add(name)
            finally:
                with contextlib.suppress(FileNotFoundError):
                    os.unlink(part)
    if done:
        # git reads each of them now, so a wrong one is found here and written out again.
        git(tree, "update-index", "-z", "--stdin", data=b"".join(os.fsencode(n) + b"\0" for n in done))
        now_held = tracked(tree)
        if wrong := [n for n in done if now_held.get(n) != entries[n]]:
            git(tree, "checkout", "-q", "HEAD", "--pathspec-from-file=-", "--pathspec-file-nul",
                data=b"".join(os.fsencode(n) + b"\0" for n in wrong))
            print(f"link_tree: {len(wrong)} puzzle(s) were not what the main checkout's index said; written out", file=sys.stderr)
            done = [n for n in done if n not in set(wrong)]
    mark(stamp, head, owed)
    return len(done)


def linked(tree):
    """Whether the tree's puzzles were linked: it holds little that is its own."""
    try:
        return (git_path(tree, "--absolute-git-dir") / STAMP).exists()
    except (CannotLink, OSError):
        return False


def status(tree):
    """(files shared, bytes shared, files its own, bytes its own) of what is on the disk."""
    got = [0, 0, 0, 0]
    for folder, _, files in os.walk(tree):
        for f in files:
            st = os.lstat(os.path.join(folder, f))
            at = 0 if st.st_nlink > 1 else 2
            got[at] += 1
            got[at + 1] += st.st_blocks * 512
    return tuple(got)


def main(argv):
    if len(argv) == 3 and argv[0] in ("fill", "refresh"):
        began = time.monotonic()
        try:
            n = (fill if argv[0] == "fill" else refresh)(argv[1], argv[2])
        except (CannotLink, OSError, ValueError) as e:
            print(f"link_tree: {argv[2]} not linked: {e}", file=sys.stderr)
            return 1 if argv[0] == "fill" else 0
        if n:
            print(f"link_tree: {n} puzzle files of {argv[2]} shared with the main checkout ({time.monotonic() - began:.1f}s)")
        return 0
    if len(argv) == 2 and argv[0] == "status":
        n, size, own, mine = status(argv[1])
        print(f"{argv[1]}: {n} files shared ({size / 1e6:,.0f} MB), {own} its own ({mine / 1e6:,.0f} MB)")
        return 0
    print("usage: link_tree.py fill|refresh MAIN TREE | status TREE", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
