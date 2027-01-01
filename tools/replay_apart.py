#!/usr/bin/env python3
"""A chain of commits moved to a newer master, in a few git processes.

    python3 tools/replay_apart.py OLD NEW TIP

OLD..TIP, one commit after another on the master commit OLD, is replayed onto NEW, each commit with its own message and
author, signed where it was signed. Prints the new tip. tools/push_puzzle_commit.sh asks this first after a lost race:
its own replay takes a dozen processes a commit, minutes for a batch on a loaded machine, and master moves meanwhile.

It answers only where that replay would have nothing to settle, and gives the same commits. Exits 3, printing nothing,
where a commit conflicts, where OLD..TIP takes out a puzzle (tools/drop_credit.py looks at the whole of master for
those), where what came since moved or took out a file the chain changes (tools/follow_renames.py), or where
it filed a puzzle the chain adds a clues-only copy of (tools/drop_clues_only_twin.py --replayed).
"""
import os
import subprocess
import sys

import gitio

NOT_APART = 3
#: A chain longer than this is no waiting batch: OLD is not under TIP.
MOST = 300


class NotApart(Exception):
    """This replay has something to settle."""


def paths_of(status):
    """{path: its letter} of a -z --name-status listing."""
    parts = status.split("\0")
    return dict(zip(parts[1::2], parts[::2]))


def changes(old, new):
    return paths_of(gitio.out("diff-tree", "-r", "-z", "--no-renames", "--name-status", old, new))


def chain_of(old, tip):
    """[(commit, its author line's three, its message, whether it is signed)] of OLD..TIP, oldest first. Read parent by
    parent out of one git: a revision walk took 36 s for 11 commits on a loaded disk (12-30)."""
    found, at = [], tip
    with subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        while at != old:
            if len(found) == MOST:
                raise NotApart
            proc.stdin.write(f"{at}\n".encode())
            proc.stdin.flush()
            raw = proc.stdout.read(int(proc.stdout.readline().split()[2]))
            proc.stdout.read(1)
            head, _, message = raw.partition(b"\n\n")
            lines = head.split(b"\n")
            parents = [line[7:].decode() for line in lines if line.startswith(b"parent ")]
            if len(parents) != 1:
                raise NotApart
            who = next(line for line in lines if line.startswith(b"author "))[len(b"author "):]
            name, rest = who.rsplit(b" <", 1)
            email, when = rest.split(b"> ", 1)
            found.append((at, (name, email, b"@" + when), message, b"\ngpgsig" in head))
            at = parents[0]
    return found[::-1]


def bulk(old, new, chain):
    """Each commit's tree on NEW, of a chain that changes no file OLD..NEW does: one git merges them all."""
    asked = "".join(f"{old} -- {new} {c}\n" for c in chain)
    said = [part for part in gitio.out("merge-tree", "--stdin", "-X", "no-renames", input=asked).split("\0") if part.strip()]
    if len(said) != 2 * len(chain) or set(said[::2]) != {"1"}:
        raise NotApart
    return dict(zip(chain, said[1::2]))


def merged(prev, commit):
    done = gitio.run("merge-tree", "--write-tree", "-X", "no-renames", "--merge-base", f"{commit}^", prev, commit)
    if done.returncode == 1:
        raise NotApart
    if done.returncode:
        raise subprocess.CalledProcessError(done.returncode, done.args, done.stdout, done.stderr)
    return done.stdout.split("\n", 1)[0]


def replay(old, new, tip):
    held = {commit: rest for commit, *rest in chain_of(old, tip)}
    chain = list(held)
    if not chain:
        return new
    theirs = changes(old, new)
    each = {}
    for part in gitio.out("diff-tree", "--stdin", "-r", "-z", "--no-renames", "--name-status", "--format=%x01%H",
                          input="\n".join(chain) + "\n").split("\x01")[1:]:
        sha, _, status = part.partition("\0")
        each[sha.strip()] = paths_of(status.lstrip("\n\0"))
    ours = {path for paths in each.values() for path in paths}
    if any(letter == "D" and path.startswith("puzzles/") for paths in each.values() for path, letter in paths.items()):
        raise NotApart
    if any(theirs.get(path) == "D" for path in ours):
        raise NotApart
    filed = {path.rsplit("/", 1)[-1] for path in theirs if path.startswith("puzzles/")}
    if any(path.startswith("clues_only/") and path.rsplit("/", 1)[-1] in filed for path in ours):
        raise NotApart
    apart = not ours & theirs.keys()
    trees = bulk(old, new, chain) if apart else {}
    recut = any(path.startswith("tools/sharded_table") for path in theirs)
    prev, prev_tree = new, gitio.out("rev-parse", f"{new}^{{tree}}").strip()
    for commit in chain:
        tree = trees[commit] if apart else merged(prev, commit)
        if recut or not apart:
            import legacy_table

            if any(path.startswith(tuple(legacy_table.TABLE_DIRS)) for path in each[commit]):
                tree = legacy_table.rehome(commit, tree)
        if tree == prev_tree:
            continue
        (name, email, when), message, signed = held[commit]
        env = {**os.environb, b"GIT_AUTHOR_NAME": name, b"GIT_AUTHOR_EMAIL": email, b"GIT_AUTHOR_DATE": when}
        prev = gitio.out("commit-tree", *(["-S"] if signed else []), tree, "-p", prev, input=message, env=env,
                         text=False).decode().strip()
        prev_tree = tree
    return prev


if __name__ == "__main__":
    try:
        print(replay(*(gitio.out("rev-parse", "--verify", f"{rev}^{{commit}}").strip() for rev in sys.argv[1:4])))
    except NotApart:
        raise SystemExit(NOT_APART) from None
