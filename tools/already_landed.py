#!/usr/bin/env python3
"""Which paths of a commit that will not replay master still lacks, for tools/push_puzzle_commit.sh.

    python3 tools/already_landed.py PARENT ONTO COMMIT TIP PATH...

Prints, one per line, each PATH whose change from PARENT to COMMIT is not on ONTO (master, or the batch waiting on it).
It is there when ONTO holds the file as COMMIT leaves it, or as TIP does (the head of the line COMMIT is on, whose
later commit took its place; "" for none), or when some version of the file ONTO has held since PARENT already had all
of it: replaying the change onto that version changes nothing, so what differs now was put over it later.
"""
import json
import sys

import gitio
import json_merge

#: The versions of one file looked at, newest first. A commit older than this many edits of its file is kept as lacking.
VERSIONS = 50


def blob(rev, path):
    """The file's text at `rev`, None where it has none."""
    r = gitio.run("cat-file", "-p", f"{rev}:{path}")
    return r.stdout if r.returncode == 0 else None


def versions(parent, onto, path):
    """The commits to read `path` at: `onto`, then those that changed it since `parent`'s own master."""
    yield onto
    base = gitio.run("merge-base", parent, onto)
    if base.returncode == 0:   # a stand-in commit (follow_renames.py) shares no history with master
        yield from gitio.out("log", f"-n{VERSIONS}", "--format=%H", f"{base.stdout.strip()}..{onto}", "--", path).split()


def adds_nothing(path, old, held, new):
    """Whether the change `old` -> `new` replayed onto `held` leaves `held` as it is."""
    if held == new:
        return True
    if held is None or new is None or not path.endswith(".json"):
        return False
    try:
        o, a, b = (json.loads(t) if t and t.strip() else None for t in (old, held, new))
        if path.startswith("puzzles/"):
            return json_merge.merge_puzzle(o or {}, a, b) == a
        if json_merge.is_rows(a) and json_merge.is_rows(b):
            return json.loads(json_merge.merge_rows(o or [], a, b)) == a
        if isinstance(a, dict) and isinstance(b, dict):
            return json_merge.merge(o or {}, a, b) == a
    except (ValueError, json_merge.Conflict):
        pass
    return False


def landed(parent, onto, commit, tip, path):
    if tip and blob(tip, path) == blob(onto, path):
        return True
    old, new = blob(parent, path), blob(commit, path)
    return any(adds_nothing(path, old, blob(v, path), new) for v in versions(parent, onto, path))


def main(argv):
    if len(argv) < 5:
        sys.exit(__doc__)
    parent, onto, commit, tip, *paths = argv
    for path in paths:
        if not landed(parent, onto, commit, tip, path):
            print(path)


if __name__ == "__main__":
    main(sys.argv[1:])
