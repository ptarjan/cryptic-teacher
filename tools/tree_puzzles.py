#!/usr/bin/env python3
"""The puzzle folders of a sparse worktree: only the years that hold the puzzles being worked on.

    python3 tools/tree_puzzles.py ID [ID ...]        # add each puzzle's puzzles/<paper>/<year>/
    python3 tools/tree_puzzles.py --year PAPER/YEAR  # add a year for a puzzle that is not in HEAD yet
    python3 tools/tree_puzzles.py --shrink           # drop every puzzles/ folder again

Run it inside the worktree. An agent's or a leased tree starts with no puzzles/, and one whole paper is up to
a gigabyte; five of them in two trees once took the host under its free-space floor. The years are read from git's
own tree at HEAD, so nothing is checked out to find them. tools/local_guard.py refuses the commands that add a
whole paper, and tools/tree_sweep.py shrinks a tree its worker has left.

--shrink refuses while anything under puzzles/ is changed, staged or untracked, and always in the main checkout.
A narrowing that is cut short leaves files deleted but not marked skipped, which git reads as deletions; MARK, in
the tree's git dir while one runs, tells the next --shrink that those are its own, and it finishes the job.
"""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

import gitio

#: In a tree's git dir from the start of a narrowing until it is complete.
MARK = "ct-shrinking"


class Refused(Exception):
    pass


def git(tree, *args, **how):
    r = gitio.run(*args, repo=tree, **how)
    if r.returncode:
        raise Refused(f"git {args[0]} in {tree}: {r.stderr.strip()[:400]}")
    return r.stdout


def git_dirs(tree):
    """(its own git dir, the repository's): one and the same in the main checkout."""
    said = git(tree, "rev-parse", "--path-format=absolute", "--git-dir", "--git-common-dir")
    return tuple(Path(os.path.realpath(line)) for line in said.splitlines())


def linked(tree):
    """Whether `tree` is in a linked worktree, not a main checkout."""
    own, common = git_dirs(tree)
    return own != common


def sparse(tree):
    return (gitio.out("config", "--type=bool", "--get", "core.sparseCheckout", repo=tree, check=False) or "").strip() == "true"


def patterns(tree):
    return git(tree, "-c", "core.quotePath=false", "sparse-checkout", "list").splitlines()


def of_puzzles(pattern):
    """Whether a line of the sparse set brings in puzzles/ or a folder in it."""
    return pattern.strip('"/').split("/")[0] == "puzzles"


def year_folders(tree, ids):
    """The folders that hold `ids` at HEAD, sorted. Refused names each id HEAD lacks."""
    wanted = {f"{i}.json": i for i in ids}
    papers = sorted({f"puzzles/{i.rpartition('-')[0]}/" for i in ids if re.fullmatch(r"[a-z][a-z0-9-]*-\d+", i)})
    names = git(tree, "ls-tree", "-r", "-z", "--name-only", "HEAD", "--", *papers).split("\0") if papers else []
    found = {}
    for folder, _, name in (n.rpartition("/") for n in names):
        if name in wanted and folder.count("/") == 2:
            found.setdefault(wanted[name], set()).add(folder)
    if lacking := [i for i in ids if i not in found]:
        raise Refused(f"not in HEAD: {' '.join(lacking)} (for a new puzzle: --year PAPER/YEAR)")
    return sorted(set().union(*found.values()))


def new_folder(tree, year):
    """The folder of a `--year PAPER/YEAR`; the paper must be one HEAD has, so a slip is not taken for a new one."""
    if not re.fullmatch(r"[a-z][a-z0-9-]*/(\d{4}|undated)", year):
        raise Refused(f"--year {year}: not PAPER/YEAR, as in times/1998")
    paper = year.split("/")[0]
    if not git(tree, "ls-tree", "HEAD", "--", f"puzzles/{paper}"):
        raise Refused(f"--year {year}: HEAD has no puzzles/{paper}")
    return f"puzzles/{year}"


def add(tree, ids, years=()):
    """Add the folders of `ids` and `years` to the sparse set; those that were not in it."""
    if not sparse(tree):
        raise Refused(f"{tree} is not a sparse checkout: it holds every puzzle already")
    folders = sorted({*(year_folders(tree, ids) if ids else ()), *(new_folder(tree, y) for y in years)})
    had = {p.strip("/") for p in patterns(tree)}
    done = gitio.whole(["git", "-C", str(tree), "sparse-checkout", "add", *folders])
    if done.returncode:
        raise Refused(f"git sparse-checkout add in {tree}: {done.stderr.strip()[:400]}")
    return [f for f in folders if f not in had]


def changes(tree, *paths):
    """The files changed, staged or untracked under `paths`, without what a narrowing cut short deleted."""
    cut = (git_dirs(tree)[0] / MARK).exists()
    rows = git(tree, "--no-optional-locks", "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all",
               "--", *paths).split("\0")
    return [r[3:] for r in rows if r and not (cut and r.startswith(" D puzzles/"))]


def shrink(tree, limit=None):
    """Drop every puzzles/ folder from the sparse set of `tree` and nothing else; those dropped. A narrowing still
    going after `limit` seconds is told to end (so that git takes its locks away) and is Refused."""
    own, common = git_dirs(tree)
    if own == common:
        raise Refused(f"{tree} is the main checkout: --shrink is for worktrees only")
    if not sparse(tree):
        raise Refused(f"{tree} is not a sparse checkout: there is no puzzles/ folder to drop from its set")
    if touched := changes(tree, "puzzles"):
        raise Refused("changed, staged or untracked under puzzles/: " + " ".join(touched))
    was, mark = patterns(tree), own / MARK
    drop = [p for p in was if of_puzzles(p)]
    if not drop and not mark.exists():
        return []
    cone = gitio.out("config", "--type=bool", "--get", "core.sparseCheckoutCone", repo=tree, check=False) or "true"
    mark.touch()
    with subprocess.Popen(["git", "-C", str(tree), "sparse-checkout", "set", "--stdin",
                           "--cone" if cone.strip() == "true" else "--no-cone"],
                          stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True) as p:
        try:
            said = p.communicate("".join(f"{line}\n" for line in was if line not in drop), timeout=limit)[1]
        except subprocess.TimeoutExpired:
            p.terminate()
            said = f"not done in {limit} s; the next --shrink finishes it"
            p.wait()
    mark.unlink()
    if p.returncode:
        if changes(tree, "puzzles"):   # there were none before: these are the narrowing's own
            mark.touch()
        raise Refused(f"git sparse-checkout set in {tree}: {said.strip()[:400]}")
    return drop


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("ids", nargs="*", metavar="ID")
    p.add_argument("--year", action="append", default=[], metavar="PAPER/YEAR", help="a year folder by name, for a puzzle not in HEAD")
    p.add_argument("--shrink", action="store_true", help="drop every puzzles/ folder from this worktree")
    a = p.parse_args(argv)
    if a.shrink == bool(a.ids or a.year):
        p.error("give puzzle ids or --year, or --shrink alone")
    try:
        tree = Path(git(".", "rev-parse", "--show-toplevel").strip())
        if a.shrink:
            print("\n".join(f"dropped {f}" for f in shrink(tree)) or "no puzzles/ folder here to drop")
        else:
            print("\n".join(f"added {f}" for f in add(tree, a.ids, a.year)) or "already here")
    except Refused as e:
        print(f"tree_puzzles: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
