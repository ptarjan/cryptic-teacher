#!/usr/bin/env python3
"""The files under puzzles/ that shard i of n of the annotation check needs, from git's index, each ended by a NUL.

    python3 tools/shard_files.py i/n | git checkout-index -z --stdin --ignore-skip-worktree-bits

A puzzle's check reads its own file, its blog sidecar and tools/, so a shard's checkout (pages.yml, annotate) holds no more
of puzzles/ than its share: writing all 146,000 files took 10 s of each. The shard with the authored puzzle compares it with
every other, and has them all."""
import subprocess
import sys
from pathlib import Path, PurePosixPath

from validate_annotations import shard_of, take_shard_arg


def needed(names, i, n):
    """Those of `names` (paths git tracks) that shard i of n needs."""
    if shard_of("authored-1", n) == i:
        return list(names)
    return [x for x in names if shard_of(PurePosixPath(x).stem, n) == i]


def main(argv):
    _, shard = take_shard_arg(["--shard", *argv])
    out = subprocess.run(["git", "ls-files", "-z", "--", "puzzles"], cwd=Path(__file__).resolve().parent.parent, capture_output=True, text=True, check=True)
    names = [x for x in out.stdout.split("\0") if x]
    if not names:
        sys.exit("shard_files: git has no file under puzzles/")
    sys.stdout.write("".join(x + "\0" for x in needed(names, *shard)))


if __name__ == "__main__":
    main(sys.argv[1:])
