#!/usr/bin/env python3
"""Re-apply a commit's annotation onto origin's copy of its puzzle, for
tools/push_puzzle_commit.sh, when the 3-way replay conflicts.

    python3 tools/reapply_annotation.py PARENT BASE COMMIT TREE PATH...
    python3 tools/reapply_annotation.py --origin-rows PARENT BASE COMMIT TREE PATH...

The puzzle merge driver (tools/json_merge.py --puzzle) refuses a puzzle both
sides changed in the same field differently: origin re-dated it, re-read a
clue, added a setter, while the burn's commit annotated it. Refusing stopped
the burn's sync for hours (10-13: 16 Genius annotations held from 05:05). The
annotation is what the commit is for, and it is still good on origin's file as
long as the clue words it explains are the same, so here origin's file is the
base: origin wins every field both sides changed, and the commit's
annotations, annotatedBy and every field only it changed are written onto it
(json_merge.reapply). What origin kept is noted on stderr.

A light origin annotated itself since the commit's base keeps origin's
annotation (a concurrent run did the same clue: 12-05 timesjumbo-445, annotated
by the daily run and the burn at once). When that covers everything the commit
annotated, the replay is dropped as already done, with no alert; the shared data
rows of those lights (tools/data/*.json "<id>/<light>" keys) stay origin's too.

A row goes with its light. A light that comes out with other clue words or
another answer than the commit's (origin's stood) keeps origin's rows too:
telegraph-15592 (12-09) landed the rows correcting TASK to TACK and PASTER to
EASTER on a grid still holding TASK and PASTER, and CI went red. So where origin
holds only a program's fill of the grid the commit solved whole, the commit's
solve stands (json_merge.solve_over_fill). --origin-rows prints TREE with every
row of the puzzles PATH... as origin has it, for a replay that leaves those
puzzles out (push_puzzle_commit.sh partial_replay).

TREE is merge-tree's conflicted result; PATH... its conflicted paths. Prints
the settled tree, or exits 1 with nothing on stdout when a path is not a
puzzle file both sides hold or no annotation the commit wrote survives (the
caller then refuses the commit as before).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

import json_merge


def git(*args, stdin=None, env=None):
    return subprocess.run(("git",) + args, input=stdin, capture_output=True,
                          text=True, check=True, env=env).stdout


def blob(rev, path):
    try:
        return json.loads(git("cat-file", "-p", f"{rev}:{path}"))
    except subprocess.CalledProcessError:
        return None


def answer_fixes(tree, parent, commit, pid):
    """{light id: row} of puzzle `pid`'s rows in the source_answer_wrong shards
    the commit changed, as merged into `tree`."""
    out = {}
    for path in git("diff-tree", "-r", "--name-only", "--no-commit-id", parent, commit,
                    "--", "tools/data/source_answer_wrong/").split():
        rows = blob(tree, path)
        out.update({k.split("/", 1)[1]: v for k, v in (rows if isinstance(rows, dict) else {}).items()
                    if k.startswith(f"{pid}/")})
    return out


def origin_rows(parent, base, commit, tree, theirs_key):
    """{path: text} for the shared data tables the commit changed, with each row
    whose key `theirs_key` picks ("<pid>/<number>-<direction>", as
    tools/data/source_clue_wrong/*.json holds them) put back as origin `base`
    has it: those lights are origin's, so the rows that go with them stay
    origin's too (the table merge takes the replayed side's row where both
    sides wrote one)."""
    out = {}
    changed = git("diff-tree", "-r", "--name-only", "--no-commit-id", parent, commit,
                  "--", "tools/data/").split()
    for path in changed:
        if not path.endswith(".json"):
            continue
        try:
            ours = json.loads(git("cat-file", "-p", f"{tree}:{path}"))
        except (subprocess.CalledProcessError, ValueError):
            continue
        theirs = blob(base, path) or {}
        if not isinstance(ours, dict) or not isinstance(theirs, dict):
            continue
        fixed = dict(ours)
        moved = sorted(k for k in set(ours) | set(theirs)
                       if theirs_key(k) and ours.get(k) != theirs.get(k))
        for k in moved:
            if k in theirs:
                fixed[k] = theirs[k]
            else:
                fixed.pop(k, None)
        if moved:
            out[path] = json_merge.dump_lines(fixed)
            print(f"reapply_annotation: {path}: kept origin's rows for {', '.join(moved)}", file=sys.stderr)
    return out


def with_files(tree, rewrites):
    """The id of `tree` with each {path: text} of `rewrites` written into it."""
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "GIT_INDEX_FILE": os.path.join(tmp, "index")}
        git("read-tree", tree, env=env)
        for path, text in rewrites.items():
            sha = git("hash-object", "-w", "--stdin", stdin=text).strip()
            git("update-index", "--cacheinfo", f"100644,{sha},{path}", env=env)
        return git("write-tree", env=env).strip()


def puzzle_id(path):
    return os.path.basename(path)[:-5]


def main(argv):
    if len(argv) < 5:
        print(__doc__, file=sys.stderr)
        return 1
    if argv[0] == "--origin-rows":
        parent, base, commit, tree, *paths = argv[1:]
        pids = {puzzle_id(p) for p in paths}
        print(with_files(tree, origin_rows(parent, base, commit, tree, lambda k: k.split("/", 1)[0] in pids)))
        return 0
    parent, base, commit, tree, *paths = argv
    rewrites, settled = {}, set()
    for path in paths:
        if not (path.startswith("puzzles/") and path.endswith(".json")):
            return 1
        o, a, b = blob(parent, path), blob(base, path), blob(commit, path)
        if a is None or b is None:
            return 1
        try:
            merged, notes = json_merge.reapply(
                o or {}, a, b, answer_fixes(tree, parent, commit, puzzle_id(path)))
        except json_merge.Conflict as err:
            print(f"reapply_annotation: {path}: cannot re-apply ({err})", file=sys.stderr)
            return 1
        for note in notes:
            print(f"reapply_annotation: {path}: {note}", file=sys.stderr)
        if merged == a:
            # origin already holds all of it: its file, byte for byte
            print(f"reapply_annotation: {path}: origin already annotated it; "
                  "the replay is dropped as done", file=sys.stderr)
            rewrites[path] = git("cat-file", "-p", f"{base}:{path}")
        else:
            print(f"reapply_annotation: {path}: annotation re-applied onto origin's file",
                  file=sys.stderr)
            rewrites[path] = json.dumps(merged, indent=1, ensure_ascii=False) + "\n"
        settled |= {f"{puzzle_id(path)}/{n}-{d}"
                    for n, d in json_merge.superseded(o or {}, a, b) | json_merge.unlike(merged, b)}
    if settled:
        rewrites.update(origin_rows(parent, base, commit, tree, settled.__contains__))
    print(with_files(tree, rewrites))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (subprocess.CalledProcessError, ValueError) as err:
        print(f"reapply_annotation: {err}", file=sys.stderr)
        sys.exit(1)
