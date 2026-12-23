#!/usr/bin/env python3
"""Refuse to push a commit that puts files back to an older version.

    tools/clobber_guard.py [<upstream> [<tip>]]     # default origin/master HEAD; exit 0 ok, 4 refused

A commit whose parent is current but whose files are an older checkout's
reverts everything pushed since, and its diff looks like any other. It
happened as `git reset --soft origin/master` followed by `git commit`: the
index still held the old tree (b5f290e9f9e, 2026-12-23: 83 files of 35
commits; 456d5a0397, 10-16: 61 files).

For every file that a commit in <upstream>..<tip> changes, this asks: is the
new content exactly what the file held before one of the last WINDOW upstream
commits that changed it? A file that upstream added and the commit deletes
counts too. Reads `git log --raw` only (no blobs, about 0.2 s).

Not counted, because they happen in normal work: tools/data/ (ledgers and
queues) and *.blog (cached pages) going back; a clues_only/ file removed (its
puzzle was promoted); a file moved, i.e. removed by a commit that adds one of
the same name. One puzzle alone passes (a redo drops an annotation back to the
same bytes); PUZZLES_REFUSED puzzle or clues-only files, or one file of any
other kind, refuse the push.

A roll-back that is meant: `git revert`, a subject starting "Revert",
"Reapply" or "Restore" (that commit is not looked at), or CLOBBER_OK=1.

Called by tools/push_checked.sh, tools/push_puzzle_commit.sh and push_or_raced
(tools/nightly_worktree.sh). There is no git hook (Paul's rule), so a plain
`git push` is not guarded.
"""
import os
import subprocess
import sys

REFUSED = 4
WINDOW = 400          # upstream commits looked back over
MAX_PUSHED = 500      # commits of one push looked at
PUZZLES_REFUSED = 2
MEANT = ("Revert", "Reapply", "Restore")
PUZZLE_DIRS = ("puzzles/", "clues_only/")
ZERO = "0" * 40       # git's blob id for "no file"


def log(*args):
    """[(sha, [parents], subject, [(path, old blob, new blob)])], newest first."""
    out = subprocess.run(
        ["git", "-c", "core.quotePath=false", "log", "--first-parent", "--diff-merges=first-parent",
         "--raw", "--no-renames", "--no-abbrev", "--format=C%x09%H%x09%P%x09%s", *args, "--"],
        capture_output=True, text=True, errors="surrogateescape", check=True).stdout
    commits = []
    for line in out.split("\n"):
        if line.startswith("C\t"):
            _, sha, parents, subject = line.split("\t", 3)
            commits.append((sha, parents.split(), subject, []))
        elif line.startswith(":"):
            meta, path = line.split("\t", 1)
            fields = meta.split()
            commits[-1][3].append((path, fields[2], fields[3]))
    return commits


def counted(path, new, added):
    if path.startswith("tools/data/") or path.endswith(".blog"):
        return False
    return new != ZERO or not (path.startswith("clues_only/") or os.path.basename(path) in added)


def put_back(upstream, tip):
    """{path: (index, sha, parents, subject)}: the counted files a pushed commit
    returns to what they held before that upstream commit."""
    pushed = []
    for _, _, subject, changes in log("-n", str(MAX_PUSHED), f"{upstream}..{tip}"):
        if subject.startswith(MEANT):
            continue
        added = {os.path.basename(path) for path, old, _ in changes if old == ZERO}
        pushed += [(path, old, new) for path, old, new in changes if old != new and counted(path, new, added)]
    if not pushed:
        return {}
    before = {}
    for i, (sha, parents, subject, changes) in enumerate(log("-n", str(WINDOW), upstream)):
        if not parents:       # a shallow clone's edge lists every file as added
            continue
        for path, old, new in changes:
            if old != new:
                before.setdefault((path, old), (i, sha, parents, subject))
    return {path: before[path, new] for path, _, new in pushed if (path, new) in before}


def check(upstream, tip):
    """None when <upstream>..<tip> may be pushed, else why not and how to recover."""
    if os.environ.get("CLOBBER_OK"):
        return None
    hits = put_back(upstream, tip)
    puzzles = [p for p in hits if p.startswith(PUZZLE_DIRS)]
    if len(puzzles) == len(hits) and len(puzzles) < PUZZLES_REFUSED:
        return None
    paths = sorted(hits, key=lambda p: (p.startswith(PUZZLE_DIRS), p))
    listed = "".join(f"\n    {p}  (undoes {hits[p][1][:11]} {hits[p][3][:60]})" for p in paths[:10])
    if len(paths) > 10:
        listed += f"\n    ... and {len(paths) - 10} more"
    full = subprocess.run(["git", "rev-parse", tip], capture_output=True, text=True, check=True).stdout.strip()
    short = full[:11]
    # The tree the commit was really made from: just before the oldest change it undoes.
    base = max(hits.values())[2][0][:11]
    return (f"REFUSED, nothing was pushed. {short} would put {len(hits)} file(s) back to how they were "
            f"before upstream commits that changed them:{listed}\n"
            "  That is what a commit from a stale tree does (`git reset --soft` onto a newer master, or files\n"
            "  copied from an old checkout): it reverts work already pushed.\n"
            "  To recover, keeping your own change (run these one at a time):\n"
            f"    git branch stale-{short} {short}\n"
            "    git fetch -q origin master\n"
            f"    mine=$(git commit-tree '{short}^{{tree}}' -p {base} -m \"$(git log -1 --format=%B {short})\")\n"
            "    git reset --keep origin/master\n"
            "    git cherry-pick $mine      # on a conflict: resolve, git add, git cherry-pick --continue\n"
            "    git show --stat HEAD       # only your own files may be listed\n"
            "  then push again. Never `git reset --soft` onto a newer commit; use `git rebase`.\n"
            "  If rolling these back is the point: use `git revert`, or start the subject with Revert or\n"
            "  Restore, or push with CLOBBER_OK=1.")


def main(argv):
    upstream = argv[1] if len(argv) > 1 else "origin/master"
    tip = argv[2] if len(argv) > 2 else "HEAD"
    why = check(upstream, tip)
    if why:
        print("clobber_guard: " + why, file=sys.stderr)
        return REFUSED
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
