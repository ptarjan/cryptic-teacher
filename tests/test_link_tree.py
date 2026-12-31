#!/usr/bin/env python3
# Does tools/link_tree.py give a job a checkout that shares the main one's puzzle
# files, such that nothing done in either is seen in the other, whatever the main
# checkout does meanwhile, and that is left empty when it cannot?
#
#     python3 tests/test_link_tree.py
import contextlib
import errno
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import _path  # puts tools/ on sys.path
import link_tree
import tree_sweep
from json_merge import write_atomic
from _check import got_want_wanted_line as check, fails

for key, value in (("GIT_CONFIG_NOSYSTEM", "1"), ("GIT_CONFIG_GLOBAL", os.devnull), ("GIT_AUTHOR_NAME", "t"),
                   ("GIT_AUTHOR_EMAIL", "t@t"), ("GIT_COMMITTER_NAME", "t"), ("GIT_COMMITTER_EMAIL", "t@t")):
    os.environ[key] = value


def git(d, *args):
    return subprocess.run(["git", "-C", str(d), *args], check=True, capture_output=True, text=True).stdout.strip()


def refused(fn):
    try:
        fn()
    except PermissionError:
        return True
    except link_tree.CannotLink as e:
        return str(e)
    return False


def held(tree):
    return {str(p.relative_to(tree)): p.read_text() for p in sorted((tree / "puzzles/times").rglob("*.json"))}


def shared(tree):
    return sum(p.stat().st_nlink > 1 for p in (tree / "puzzles/times").rglob("*.json"))


def dirty(tree):
    return git(tree, "status", "--porcelain")


with tempfile.TemporaryDirectory() as t:
    t = Path(t).resolve()
    main = t / "main"
    git(t, "init", "-q", "-b", "master", str(main))
    for n in range(20):
        p = main / "puzzles" / "times" / "2001" / f"times-{n}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"puzzle {n}\n")
    (main / "tools").mkdir()
    (main / "tools" / "a.py").write_text("a\n")
    (main / ".gitignore").write_text("/puzzles/index.json\n.*.tree.lock\n")
    git(main, "add", "-A")
    git(main, "commit", "-qm", "one")
    one = held(main)
    (main / "puzzles" / "index.json").write_text("generated\n")

    def added(name):
        git(main, "worktree", "add", "-q", "--detach", "--no-checkout", str(t / name), "master")
        return t / name

    def index_later(*trees):
        """The main checkout's index, and each of `trees`', as written well after its files: an entry as new as the
        index is not trusted, and one tick of a runner's clock can hold both writes."""
        due = time.time() + link_tree.REFRESH_SECS + 60
        for d in (main, *trees):
            os.utime(git(d, "rev-parse", "--path-format=absolute", "--git-path", "index").strip(), (due, due))
        return due

    if os.geteuid() == 0:
        check("root is given no link", "root" in str(refused(lambda: link_tree.fill(main, added("root")))), True)
        sys.exit(1 if fails else 0)

    tree = added("tree")
    check("every puzzle is linked", link_tree.fill(main, tree), 20)
    check("the tree is its commit's, clean", (held(tree), dirty(tree)), (one, ""))
    check("only the tracked puzzles are shared",
          ((tree / "puzzles/index.json").exists(), shared(tree), (tree / "tools/a.py").stat().st_nlink), (False, 20, 1))
    check("git is told not to ask ctime, and the main checkout is clean",
          (git(main, "config", "core.trustctime"), dirty(main)), ("false", ""))
    three = "puzzles/times/2001/times-3.json"
    check("a write into a shared file is refused in either checkout",
          [refused(lambda d=d: (d / three).write_text("x")) for d in (tree, main)], [True, True])
    write_atomic(tree / three, "edited\n")
    check("a replaced file is the tree's own", (held(main) == one, (tree / three).read_text(), shared(tree)), (True, "edited\n", 19))
    git(tree, "commit", "-qam", "two")
    two = held(tree)
    git(main, "merge", "-q", "--ff-only", git(tree, "rev-parse", "HEAD"))
    check("the main checkout follows over a read-only file", (held(main), dirty(main)), (two, ""))

    later = added("later")
    link_tree.fill(main, later)
    check("a file git wrote since is read-only once a later tree has it", refused(lambda: (later / three).write_text("x")), True)

    # The edited puzzle is now one blob in two files.
    check("a refresh is not due on the same day", link_tree.refresh(main, tree), 0)
    due = index_later()
    check("a refresh shares what drifted", (link_tree.refresh(main, tree, now=due), shared(tree), held(tree), dirty(tree)),
          (1, 20, two, ""))
    check("nothing changed since: nothing is looked at again", (link_tree.refresh(main, tree, now=index_later()), shared(tree)), (0, 20))

    # The main checkout behind the tree: the puzzle is owed, and shared once it has followed.
    write_atomic(tree / "puzzles/times/2001/times-4.json", "ahead\n")
    git(tree, "commit", "-qam", "ahead")
    two = held(tree)
    check("a puzzle the main checkout lacks stays the tree's own", (link_tree.refresh(main, tree, now=index_later()), shared(tree)), (0, 19))
    git(main, "merge", "-q", "--ff-only", git(tree, "rev-parse", "HEAD"))
    check("and is shared at a later refresh", (link_tree.refresh(main, tree, now=index_later()), shared(tree), held(tree), dirty(tree)),
          (1, 20, two, ""))

    # Narrowed and widened again, git has written every puzzle out anew, and no commit says so.
    git(tree, "sparse-checkout", "set", "--cone", "tools")
    git(tree, "sparse-checkout", "disable")
    check("a widened tree's puzzles are its own", shared(tree), 0)
    check("and a refresh shares them all again",
          (link_tree.refresh(main, tree, now=index_later(tree)), shared(tree), held(tree), dirty(tree)), (20, 20, two, ""))

    # The main checkout moves on between the copy of its index and the links.
    was, moved = link_tree.copy_index, added("moved")

    def then_moves(m, tr):
        was(m, tr)
        write_atomic(main / "puzzles/times/2001/times-5.json", "PUZZLE 5\n")   # the same size
        git(main, "commit", "-qam", "three")
        git(main, "rm", "-q", "puzzles/times/2001/times-6.json")
        git(main, "commit", "-qm", "four")

    link_tree.copy_index = then_moves
    link_tree.fill(main, moved)
    link_tree.copy_index = was
    check("the tree holds its own commit all the same", (held(moved), dirty(moved)), (two, ""))
    check("and the main checkout its new one", (len(held(main)), dirty(main)), (19, ""))

    # A folder under a second mount is worked on by its name under $HOME: no link crosses mounts.
    home, twin = t / "home", t / "second"
    (home / "github" / "ct").mkdir(parents=True)
    (twin / "github" / "ct").mkdir(parents=True)
    was, same = os.environ.get("HOME"), os.path.samefile
    os.environ["HOME"] = str(home)
    os.path.samefile = lambda a, b: str(b).replace(str(twin), str(home)) == str(a)   # as two mounts of one folder
    check("the second mount's name", link_tree.home_name(twin / "github" / "ct"), home / "github" / "ct")
    check("a name under home stays", link_tree.home_name(home / "github" / "ct"), home / "github" / "ct")
    os.path.samefile = same
    check("another folder of that name is another", link_tree.home_name(twin / "github" / "ct"), twin / "github" / "ct")
    os.environ.pop("HOME") if was is None else os.environ.update(HOME=was)

    # What cannot be linked leaves a tree with nothing in it, and the main checkout as it was.
    four, really = held(main), link_tree.write_refused
    plain = added("plain")
    link_tree.write_refused = lambda f: False
    check("a disk that refuses no write", refused(lambda: link_tree.fill(main, plain)), "a write into a read-only file is not refused here")
    link_tree.write_refused = lambda f: "probe" in str(f)
    check("found only at the first file", refused(lambda: link_tree.fill(main, plain)), "a write into a shared file is not refused")
    link_tree.write_refused = really
    check("nothing of the attempt is left", (sorted(f.name for f in plain.iterdir()), held(main)), ([".git"], four))
    # One disk mounted twice: the same device, and no link from one mount to the other.
    def across(src, dst, **_):
        raise OSError(errno.EXDEV, "Invalid cross-device link")

    real_link, real_copy, copied = os.link, link_tree.copy_index, []
    os.link, link_tree.copy_index = across, lambda *a: copied.append(a)
    check("another mount: refused before anything is copied",
          ("Invalid cross-device link" in str(refused(lambda: link_tree.fill(main, plain))), copied,
           sorted(f.name for f in plain.iterdir()), list((main / "puzzles").glob(".*"))), (True, [], [".git"], []))
    stamp = link_tree.git_path(plain, "--absolute-git-dir") / link_tree.STAMP
    stamp.touch()
    scanned, real_tracked = [], link_tree.tracked
    link_tree.tracked = lambda tr: scanned.append(tr) or {}
    (plain / "puzzles").mkdir()
    check("a refresh there neither fails nor scans, and takes the stamp off",
          (link_tree.refresh(main, plain, now=index_later()), scanned, stamp.exists(), link_tree.linked(plain)),
          (0, [], False, False))
    (plain / "puzzles").rmdir()
    os.link, link_tree.copy_index, link_tree.tracked = real_link, real_copy, real_tracked
    uid, os.geteuid = os.geteuid, lambda: 0
    with contextlib.redirect_stderr(io.StringIO()):
        check("root: exit 1", link_tree.main(["fill", str(main), str(plain)]), 1)
    os.geteuid = uid
    git(plain, "reset", "-q", "--hard")
    check("then an ordinary checkout", (held(plain), shared(plain)), (four, 0))
    index_later(plain)
    check("which a refresh links whole", (link_tree.refresh(main, plain), held(plain), dirty(plain)), (19, four, ""))

    # A shortage of disk leaves a linked tree; removing one leaves the main checkout.
    tree_sweep.disk_low = lambda path: True
    git(main, "update-ref", "refs/remotes/origin/master", "master")
    check("a shortage spares a linked tree", tree_sweep.sweep(main, t, ["plain"], log=print), [])
    check("which goes when it is asked for", tree_sweep.sweep(main, t, ["plain"], log=print, force=True), ["plain"])
    shutil.rmtree(tree)
    check("the main checkout holds its files after both", (held(main), dirty(main)), (four, ""))

if fails:
    sys.exit(1)
print("ok: linked checkouts share the puzzles and nothing else")
