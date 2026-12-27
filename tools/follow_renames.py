#!/usr/bin/env python3
"""A commit still editing a puzzle at a path origin no longer has, for tools/push_puzzle_commit.sh.

    python3 tools/follow_renames.py PARENT ONTO COMMIT     # prints "PARENT2 COMMIT2" to merge instead

The replay merges with git's rename guess off (merge-tree -X no-renames): git pairs a deleted
puzzle with whatever new file reads most like it, and two puzzles' files read alike (12-27:
canberra-820625, renamed to cryptic-12963, was paired with the new telegraph-17770, and its
hints merged into that). Where a puzzle went is known, not guessed: the file of the same id on
ONTO (a re-date moves it between year folders), else of the id tools/data/renamed_ids.json
gives it. The commit's change is put onto that file entry by entry (by_entry): a hint goes
only to an entry whose clue and answer are the ones it was written for, and what ONTO changed
since stands. PARENT2 and COMMIT2 hold the moved puzzle at its new path, so merging COMMIT2
onto ONTO from PARENT2 takes exactly that. A puzzle that went nowhere is left to conflict.
"""
import json
import os
import re
import sys
import tempfile

import gitio
import json_merge
import puzzle_schema
import renamed_ids

git = gitio.out
PUZZLE = re.compile(r"puzzles/([a-z][a-z0-9]*)/(?:[^/]+/)*(\1-\d+)\.json")
HINTS = ("annotation", "annotationWithheld")


def blob(rev, path):
    r = gitio.run("show", f"{rev}:{path}")
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None


def moved_to(parent, onto, commit):
    """{the commit's path: ONTO's path} of each puzzle the commit edits where ONTO has no file."""
    changed = git("diff-tree", "-r", "--no-renames", "--diff-filter=M", "--name-only", parent, commit,
                  "--", "puzzles/").splitlines()
    edited = {p: m for p in changed if (m := PUZZLE.fullmatch(p))}
    if not edited:
        return {}
    gone = set(edited) - set(git("ls-tree", "-r", "--name-only", onto, "--", *edited).splitlines())
    if not gone:
        return {}
    renamed = blob(onto, renamed_ids.MAP.relative_to(renamed_ids.ROOT).as_posix()) or {}
    renamed.pop("README", None)
    wanted = {edited[p][2] for p in gone}
    for pid in list(wanted):
        while pid in renamed and renamed[pid] not in wanted:
            pid = renamed[pid]
            wanted.add(pid)
    folders = sorted({f"puzzles/{pid.rsplit('-', 1)[0]}/" for pid in wanted})
    live = {m[2]: p for p in git("ls-tree", "-r", "--name-only", onto, "--", *folders).splitlines()
            if (m := PUZZLE.fullmatch(p))}
    now = renamed_ids.current(renamed, live)
    out = {}
    for path in sorted(gone):
        pid = edited[path][2]
        target = live.get(pid) or live.get(now.get(pid))
        if target and target not in edited:
            out[path] = target
    return out


def clue_and_answer(entry):
    return (entry.get("clue") or {}).get("text"), entry.get("solution")


def put(out, key, held):
    """out[key] as `held` has it, absent where it does."""
    if key in held:
        out[key] = held[key]
    else:
        out.pop(key, None)


def by_entry(o, a, b):
    """(`a`, the puzzle where it is now, with the change from `o` to `b` made on it, the lights whose hint did not go).
    A field `a` holds as `o` did takes `b`'s; a hint (or its withholding) goes only onto an entry whose clue and answer
    are then `b`'s, and that no one has hinted meanwhile."""
    def key(e):
        return e.get("number"), e.get("direction")

    was, new = ({key(e): e for e in p.get("entries") or ()} for p in (o, b))
    entries, dropped, hinted = [], [], False
    for e in a.get("entries") or ():
        oe, be = was.get(key(e)), new.get(key(e))
        if oe is None or be is None or oe == be:
            entries.append(e)
            continue
        out = dict(e)
        for field in {*oe, *be} - set(HINTS):
            if oe.get(field) != be.get(field) and e.get(field) == oe.get(field):
                put(out, field, be)
        if any(oe.get(h) != be.get(h) for h in HINTS):
            if all(e.get(h) == be.get(h) for h in HINTS):
                hinted = True   # already there
            elif clue_and_answer(out) == clue_and_answer(be) and all(e.get(h) == oe.get(h) for h in HINTS):
                for h in HINTS:
                    put(out, h, be)
                hinted = True
            else:
                dropped.append(f"{e.get('number')}-{e.get('direction')}")
        entries.append(out)
    merged = {**a, "entries": entries}
    for field in {*o, *b} - {"entries", "id", "number"}:
        if o.get(field) != b.get(field) and a.get(field) == o.get(field) and (field != "annotatedBy" or hinted):
            put(merged, field, b)
    return merged, dropped


def commit_with(commit, files, gone, parent=None):
    """A commit of `commit`'s tree and message with the paths `gone` removed and each {path: text} of `files` written."""
    with tempfile.TemporaryDirectory() as tmp:
        env = {**os.environ, "GIT_INDEX_FILE": os.path.join(tmp, "index")}
        git("read-tree", commit, env=env)
        for path in gone:
            git("update-index", "--force-remove", "--", path, env=env)
        for path, text in files.items():
            sha = git("hash-object", "-w", "--stdin", input=text).strip()
            git("update-index", "--add", "--cacheinfo", f"100644,{sha},{path}", env=env)
        tree = git("write-tree", env=env).strip()
    return git("commit-tree", tree, *(["-p", parent] if parent else []),
               "-m", git("log", "-1", "--format=%B", commit)).strip()


def follow(parent, onto, commit):
    """(the parent, the commit) to merge onto `onto` in place of these."""
    moves = moved_to(parent, onto, commit)
    if not moves:
        return parent, commit
    base, ours = {}, {}
    for old, path in moves.items():
        o, a, b = blob(parent, old), blob(onto, path), blob(commit, old)
        merged, dropped = by_entry(o, a, b)
        print(f"follow_renames: {old} is now {path}"
              + (f"; its hints for {', '.join(dropped)} do not fit and are dropped" if dropped else ""),
              file=sys.stderr)
        base[path] = git("show", f"{onto}:{path}")
        ours[path] = base[path] if merged == a else json_merge.puzzle_text(puzzle_schema.order(merged))
    parent2 = commit_with(parent, base, moves)
    return parent2, commit_with(commit, ours, moves, parent2)


if __name__ == "__main__":
    print(*follow(*sys.argv[1:4]))
