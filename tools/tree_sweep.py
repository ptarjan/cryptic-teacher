"""Remove job worktrees under ~/.cryptic-teacher that nothing is using.

    python3 tools/tree_sweep.py idle [--hours H] [--dry-run] [--force]   # every tree unused for H hours

A full job tree (tools/nightly_worktree.sh) is ~4 GB of tracked files. Re-cutting
one reads the whole corpus, so a tree is kept for reuse (nightly_worktree.sh
fetches and resets it to the wanted revision), but not for ever:
  * sweep_idle() (unit_queue.tick, at most hourly): any tree under the root
    whose job has not started a run for UNUSED_DAYS goes, whatever room the disk
    has. A job that runs daily or more often keeps its tree.
  * While the filesystem holding the root is short of space (disk_low(): free
    under LOW_FREE_FRACTION of the disk or under LOW_FREE_BYTES), sweep_idle()
    takes a tree after IDLE_HOURS, and sweep() lets unit_queue.tick drop a
    queue's slot trees (<TREE>-1 .. <TREE>-<SLOTS>) once nothing in the queue is
    running, started or waiting.
The next run's lease rebuilds a missing tree from the shared object store.

A tree whose puzzles are the main checkout's own files (tools/link_tree.py) is
~0.15 GB, and a re-cut costs an index rebuild, so a shortage takes none of those
until the disk is under the small footprint's floor (tools/footprint.py): only
UNUSED_DAYS does. Removing one unlinks names; the main checkout keeps its files.

The worktrees no job made (an agent's, a leased one) are not removed here, but
shrink_idle() (the same hourly pass) drops the puzzle folders of each that is
clean and was not used for SHRINK_HOURS: `tools/tree_puzzles.py --shrink`.

The safety rule is nightly_worktree.sh's CT_REMOVE_TREE one, plus a guard for
fetched data: a tree goes only when
  * its lease lock (.<name>.tree.lock in the main checkout) is free (flock -n),
  * `git cherry origin/master HEAD` is empty (no commit origin lacks),
  * no tracked file is edited,
  * no untracked, un-ignored file is in it (an unpublished fetched puzzle), and
  * every ignored path in it is one the tree rebuilds by itself (REGENERABLE):
    a raw fetch cache, a scratch script or any file this list does not name
    keeps the tree, and the reason is logged.
The shared-state symlinks (.claude, .alert-state, ...) are removed with the tree
by `git worktree remove --force`, which unlinks a symlink and never follows it.
"""
import argparse
import os
import re
import shutil
import sys
import time
from pathlib import Path

import footprint
import gitio
import link_tree
import tree_puzzles

#: Ignored paths a tree makes again by itself: the share symlinks
#: nightly_worktree.sh adds, python bytecode, what ct_generated writes
#: (fetch_puzzle.py --reindex: shims and their records, index, idx;
#: build_abbreviations.py), what the nightly's site build stages
#: (tools/stage_site.py), a killed write's .part, a data lock, and the scratch a
#: model run leaves as tools/_* (git-ignored for that).
REGENERABLE = re.compile(
    r"^(?:"
    r"\.alert-state|\.usage_cache\.json|\.claude/?|tools/data/minutecryptic/?"
    r"|(?:.*/)?__pycache__/"
    r"|abbreviations\.js"
    r"|puzzles/[^/]+\.js(?:\.gz)?|puzzles/shims\.(?:gz\.json|md5\.json|lazy)|puzzles/index\.(?:json|html)|puzzles/idx/|puzzles/series/"
    r"|(?:.*/)?\.[^/]+\.part|tools/data/[^/]+\.lock|tools/_[^/]+"
    r"|puzzles/(?:[a-z]+\d*-)?\d+/"  # a staged puzzle page dir: puzzles/<id>/index.html
    r"|(?:abbreviations|difficulty|indicators|learn|og|showcase|progress)/"
    r"|sitemap(?:-[^/]+)?\.xml"
    r"|sync/\.wrangler/"
    r")$")

#: How long a tree may go without a run before sweep_idle() takes it when space is short.
IDLE_HOURS = 12

#: And with room to spare: a tree no job has used for this long is waste.
UNUSED_DAYS = 3

#: The filesystem is short of space with less free than either of these.
LOW_FREE_FRACTION = 0.15
LOW_FREE_BYTES = 40 * 1024 ** 3

#: A worktree no job made keeps its puzzle folders this long after its last use.
SHRINK_HOURS = 1

#: The longest one narrowing may take: 5 GB took over a minute on a quiet disk, and one cut short has to be finished later.
SHRINK_LIMIT_S = 1800

#: Written in a tree's git dir by nightly_worktree.sh at the start of each run.
STAMP = "ct-last-run"


def _git(tree, *args):
    return gitio.out("--no-optional-locks", *args, repo=tree, check=False)


def disk_low(path):
    """True when the filesystem holding `path` is short of free space."""
    u, free = shutil.disk_usage(path), footprint.free_bytes(path)
    return free < LOW_FREE_BYTES or free < LOW_FREE_FRACTION * u.total


def removable(tree):
    """Why `tree` must stay, or None when nothing in it is worth keeping."""
    cherry = _git(tree, "cherry", "origin/master", "HEAD")
    if cherry is None or cherry.strip():
        return "commits origin/master lacks"
    # None is a failed git (keep the tree); "" is the clean answer.
    edits = _git(tree, "status", "--porcelain", "--untracked-files=no")
    if edits is None or edits.strip():
        return "tracked edits"
    others = _git(tree, "ls-files", "--others", "--exclude-standard")
    if others is None or others.strip():
        return "untracked files"
    ignored = _git(tree, "status", "--porcelain", "--ignored", "--untracked-files=normal")
    if ignored is None:
        return "unreadable status"
    for line in ignored.splitlines():
        path = line[3:].strip()
        if line.startswith("!! ") and not REGENERABLE.match(path):
            return f"ignored {path} is not rebuilt by itself"
    return None


def spared(root, name):
    """Whether a shortage leaves this tree: removing it would free next to nothing."""
    tree = Path(root) / name
    return tree.is_dir() and link_tree.linked(tree) and not footprint.disk_short(root)


def sweep(main, root, names, log=print, dry=False, force=False):
    """Remove each idle tree among `names` under `root`; `main` is the main checkout.
    Does nothing while the disk has room (disk_low), unless `force`.
    Returns the names removed (with `dry`, the names that would be)."""
    import fcntl
    gone = []
    if not force:
        if not disk_low(root):
            return gone
        names = [n for n in names if not spared(root, n)]
    for name in names:
        tree = Path(root) / name
        if not tree.is_dir() or tree.is_symlink():
            continue
        lock = Path(main) / f".{name}.tree.lock"
        with open(lock, "a") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                continue  # leased: a unit is using it
            why = removable(tree)
            if why:
                log(f"tree_sweep: keeping {name}: {why}")
                continue
            if dry:
                gone.append(name)
                continue
            r = gitio.run("worktree", "remove", "--force", str(tree), repo=main)
            if r.returncode or tree.exists():
                log(f"tree_sweep: could not remove {name}: {r.stderr.strip()[:200]}")
            else:
                gone.append(name)
        gitio.run("worktree", "prune", repo=main)
    if gone:
        log(f"tree_sweep: {'would remove' if dry else 'removed'} idle {' '.join(gone)}")
    return gone


def last_run(main, tree):
    """When the tree's job last started a run (epoch seconds): its STAMP, or for a
    tree made before the stamp existed, the newest of its lease lock, its git dir's
    HEAD and the tree's own directory."""
    gitfile = tree / ".git"
    times = []
    try:
        line = gitfile.read_text(encoding="utf-8").strip()
        gitdir = Path(line[len("gitdir:"):].strip()) if line.startswith("gitdir:") else None
    except OSError:
        gitdir = None
    if gitdir is not None:
        try:
            return (gitdir / STAMP).stat().st_mtime
        except OSError:
            pass
        times.append(gitdir / "HEAD")
    times += [Path(main) / f".{tree.name}.tree.lock", tree]
    return max((p.stat().st_mtime for p in times if p.exists()), default=time.time())


def sweep_idle(main, root, hours=IDLE_HOURS, log=print, dry=False, now=None, force=False):
    """Remove every worktree under `root` whose job has not run for `hours`;
    with room on the disk (and no `force`), for UNUSED_DAYS at least."""
    now = time.time() if now is None else now
    if not (force or disk_low(root)):
        hours = max(hours, UNUSED_DAYS * 24)
    unused = max(hours, UNUSED_DAYS * 24)
    names = sorted(d.name for d in Path(root).iterdir()
                   if d.is_dir() and not d.is_symlink() and (d / ".git").is_file()
                   and now - last_run(main, d) > (unused if not force and spared(root, d.name) else hours) * 3600)
    return sweep(main, root, names, log=log, dry=dry, force=True)


def last_used(gitdir, tree):
    """When git last wrote anything of a worktree (its index, HEAD or sparse set), or its folder changed."""
    times = [gitdir / "index", gitdir / "HEAD", gitdir / "logs" / "HEAD", gitdir / "info" / "sparse-checkout", tree]
    return max((p.stat().st_mtime for p in times if p.exists()), default=time.time())


def shrink_idle(main, log=print, now=None, limit=SHRINK_LIMIT_S):
    """Take the puzzle folders out of each worktree of `main` that no job made, that is clean and that was not used
    for SHRINK_HOURS. A job's tree (nightly_worktree.sh: it has a STAMP or a lease lock) sets its own folders and is
    left alone. Returns the trees narrowed."""
    now = time.time() if now is None else now
    rows = gitio.out("worktree", "list", "--porcelain", "-z", repo=main).split("\0")
    done = []
    for tree in (Path(r[len("worktree "):]) for r in rows if r.startswith("worktree ")):
        if not (tree / ".git").is_file() or (Path(main) / f".{tree.name}.tree.lock").exists():
            continue
        try:
            gitdir = tree_puzzles.git_dirs(tree)[0]
            if ((gitdir / STAMP).exists() or now - last_used(gitdir, tree) <= SHRINK_HOURS * 3600
                    or not tree_puzzles.sparse(tree)):
                continue
            if not (gitdir / tree_puzzles.MARK).exists() and not any(map(tree_puzzles.of_puzzles, tree_puzzles.patterns(tree))):
                continue
            if tree_puzzles.changes(tree, "."):
                log(f"tree_sweep: not shrinking {tree.name}: it has uncommitted work")
                continue
            if dropped := tree_puzzles.shrink(tree, limit=limit):
                log(f"tree_sweep: {tree.name} is idle, dropped {' '.join(dropped)}")
            done.append(tree.name)
        except (tree_puzzles.Refused, OSError) as e:   # one bad tree must not keep the rest
            log(f"tree_sweep: could not shrink {tree.name}: {e}")
    return done


def worktree_root():
    return os.environ.get("CT_WORKTREE_ROOT") or str(Path.home() / ".cryptic-teacher")


def main_checkout():
    return gitio.live_checkout(strict=True)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    idle = sub.add_parser("idle", help="remove every tree unused for --hours")
    idle.add_argument("--hours", type=float, default=IDLE_HOURS)
    idle.add_argument("--dry-run", action="store_true")
    idle.add_argument("--force", action="store_true", help="use --hours even when the disk has room")
    a = p.parse_args(argv)
    sweep_idle(main_checkout(), worktree_root(), a.hours, log=print, dry=a.dry_run, force=a.force)
    return 0


if __name__ == "__main__":
    sys.exit(main())
