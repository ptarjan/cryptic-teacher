#!/usr/bin/env python3
"""Fold the puzzles a push files with the copies of them pushed meanwhile, before it goes out.

    python3 tools/push_fold.py BASE TIP SINCE
    python3 tools/push_fold.py --arrived BASE TIP ASKED    # exit 1: master filed a copy from ASKED to BASE

Two trees can each file one side of one puzzle (a Canberra Times reprint, its Guardian original): neither saw the
other's file when it filed (puzzle_write.check_not_copy), the two never conflict, and both on master turn the
integrity audit red (NEARDUP). Both push paths, tools/push_checked.sh and tools/push_puzzle_commit.sh, ask this of the
commits they are about to push: BASE is the master commit they sit on, TIP the last of them, SINCE the master commit
they were made on. It works on git objects: no working tree is read or written.

Only the puzzle files TIP changed since BASE and master changed from SINCE to BASE are looked at. The clue index
(clue_index.of_blobs) names the pairs sharing their clues, by the audit's own measure, and each is settled as filing
settles it, in a scratch folder holding the two files and their table rows alone:

  * one puzzle the audit allows twice (integrity_audit.one_puzzle) is left;
  * a reprint folds into its original (puzzle_write.held_reprint_folds, fold_held_reprint), in a commit on TIP. A fold
    that would lose a clue, an answer or a hint, or leave the original failing a check, is not made;
  * any other pair would turn master red, so TIP's one of the two is held out: put back as BASE has it, its rows with it.

Prints the commit to push (TIP itself when there was nothing to settle), then "held: <why>" for each puzzle held out.
"""
import contextlib
import json
import sys
import tempfile
from pathlib import Path

import gitio
import push_record

TOOLS = Path(__file__).resolve().parent
#: What a fold may write, of a scratch folder's files: shims and lock files are not the repo's.
KEPT = {".json", ".jsonl", ".blog"}


def git(*args):
    return gitio.out(*args, repo=push_checks().REPO)


def push_checks():
    sys.path[:0] = [p for p in (str(TOOLS.parent / "tests"), str(TOOLS)) if p not in sys.path]
    import push_checks as module
    return module


def puzzles_changed(old, new):
    """{path: git blob sha} of the puzzle files `new` holds that `old` does not hold alike."""
    out = {}
    for line in git("diff-tree", "-r", "--no-renames", "--diff-filter=d", old, new, "--", "puzzles/").splitlines():
        meta, path = line.split("\t", 1)
        if path.endswith(".json"):
            out[path] = meta.split()[3]
    return out


def made_on(base, tip, since):
    """The master commit the commits BASE..TIP were made on: SINCE, or an older one where a commit was written before
    SINCE was on master (its tree was rebased since)."""
    wrote = min(map(int, git("log", "--format=%at", f"{base}..{tip}").split()), default=None)
    if wrote is None or wrote >= int(git("log", "-1", "--format=%ct", since)):
        return since
    return git("rev-list", "-1", f"--before={wrote}", base).strip() or since


def arrived(base, tip, asked):
    """The pairs of a puzzle TIP files and one master changed from ASKED, where this was last asked of the same change,
    to BASE."""
    ours = {Path(p).stem for p in puzzles_changed(base, tip)}
    return [pair for pair in pairs(base, tip, asked, made=False)[0] if not {pair[0], pair[1]} <= ours]


def pairs(base, tip, since, made=True):
    """[(id TIP files, id sharing its clues, "N of M clues")], and {id: path} of the files looked at."""
    checks = push_checks()
    ours = puzzles_changed(base, tip)
    if not ours:
        return [], {}
    theirs = {p: sha for p, sha in puzzles_changed(made_on(base, tip, since) if made else since, base).items() if p not in ours}
    if len(ours) + len(theirs) < 2:
        return [], {}
    import clue_index

    def keys(rev):
        return {Path(p).stem: found for p, data in checks.blobs(rev, ours).items()
                if (found := clue_index._parse(data)[1])}

    # A hint or an answer added to a puzzle makes no copy of it: only one filed, or its clues reworded, is asked.
    now, had = keys(tip), keys(base)
    asked = {pid: found for pid, found in now.items() if had.get(pid) != found}
    if not asked:
        return [], {}
    files = {**theirs, **ours}
    index = clue_index.of_blobs(files, lambda shas: gitio.blobs(shas, repo=checks.REPO))
    found, seen = [], set()
    for pid, clues in sorted(asked.items()):
        for other, shared, mine, _ in index.matches(pid, clues):
            if frozenset((pid, other)) not in seen:
                seen.add(frozenset((pid, other)))
                found.append((pid, other, f"{shared} of {mine} clues"))
    return found, {Path(p).stem: p for p in files}


def table_paths(pids):
    """The repo's paths of every table file that may hold a row of the puzzles `pids`."""
    import puzzle_rows
    import reprint_rows
    import sharded_table

    shards = {sharded_table.shard_of(pid) for pid in pids}
    out = {*reprint_rows.REKEYED, "tools/annotation_backlog.json"}
    for name in (*puzzle_rows.TABLES, *puzzle_rows.CARRIED):
        if sharded_table.sharded(name):
            out |= {f"tools/data/{name}/{shard}.json" for shard in shards}
        else:
            out.add(f"tools/data/{name}.json")
    return out | {f"tools/data/{puzzle_rows.QUEUE}/{shard}.json" for shard in shards}


@contextlib.contextmanager
def scratch(rev, paths):
    """A folder holding `paths` as `rev` has them, with every module a fold goes by pointed at it."""
    import clue_index
    import puzzle_paths
    import puzzle_write
    import reprint_rows
    import shape_queue
    import sharded_table

    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        held = push_checks().blobs(rev, paths)
        for path, data in held.items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_bytes(data)
        data = root / "tools" / "data"
        (data / "shape_reannotate").mkdir(parents=True, exist_ok=True)
        points = [(puzzle_paths, "PUZZLE_DIR", root / "puzzles"), (reprint_rows, "ROOT", root),
                  (sharded_table, "DATA", data), (shape_queue, "PATH", data / "shape_reannotate"),
                  (puzzle_write, "_CLUE_INDEX", None), (puzzle_write, "_CLUE_INDEX_DIR", None)]
        kept = [(module, name, getattr(module, name)) for module, name, _ in points]
        try:
            for module, name, value in points:
                setattr(module, name, value)
            # The two puzzles' own index, not the corpus's.
            puzzle_write._CLUE_INDEX = clue_index.ClueIndex.build()
            puzzle_write._CLUE_INDEX_DIR = (puzzle_paths.PUZZLE_DIR, True)
            yield root, held
        finally:
            for module, name, value in kept:
                setattr(module, name, value)


def written(root, held):
    """{path: bytes, or None where it is gone} of what a fold changed in the scratch folder `root` made of `held`."""
    now = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file() and p.suffix in KEPT}
    return {p: now.get(p) for p in sorted(held.keys() | now.keys()) if now.get(p) != held.get(p)}


def why_not(original, copy):
    """Why the reprint `copy` is not folded into `original`, where held_reprint_folds says no."""
    import reprints

    if named := reprints.original_of(copy):
        return f"it names {named} as its original"
    if why := reprints.mismatch(original, copy, reprints.answer_slack(original, copy)):
        return f"not one print: {why}"
    return f"its clues and date ({copy.get('date')}, against {original.get('date')}) do not prove it a reprint"


def new_problems(base, commit, path):
    """What the puzzle at `path` has wrong in `commit` that it did not in `base`, by the checks a push goes through."""
    import apply_solution
    import provenance

    checks = push_checks()
    return (checks.schema_problems(base, [path], commit) + checks.annotation_problems(base, [path], commit)
            + checks.date_problems(base, [path], commit)
            + checks.puzzle_problems(base, [path], lambda puzzle: provenance.check(puzzle, apply_solution.hint_proves), commit))


def settle(base, tip, a, b, paths):
    """(commit, why): the commit holding `a` and `b` folded (`tip` itself where the audit allows the two), or
    (None, why they cannot be)."""
    import integrity_audit
    import puzzle_paths
    import puzzle_rows
    import puzzle_write
    import reprints
    from puzzle_io import read_puzzle_file

    files = {p for pid in (a, b) for p in (paths[pid], str(Path(paths[pid]).with_suffix(".blog")))}
    with scratch(tip, files | table_paths((a, b))) as (root, held):
        if integrity_audit.one_puzzle(a, b):
            return tip, None
        for oid, rid in ((a, b), (b, a)):
            if not rid.startswith("canberra-") or not oid.startswith("cryptic-"):
                continue   # held_reprint_folds' two series
            dest, copy_at = puzzle_paths.find(oid), puzzle_paths.find(rid)
            original, copy = read_puzzle_file(dest), read_puzzle_file(copy_at)
            if puzzle_write.held_reprint_folds(original, rid) is None:
                return None, why_not(original, copy)
            light = push_checks().blobs(tip, [puzzle_rows.LIGHT_TABLE]).get(puzzle_rows.LIGHT_TABLE, b"").decode()
            if rid in puzzle_rows.light_ids(light):
                return None, f"SOURCE_LIGHT_WRONG in {puzzle_rows.LIGHT_TABLE} keys {rid}: rekey it by hand"
            if why := puzzle_write.fold_held_reprint(rid, copy_at, dest):
                return None, why
            now = puzzle_paths.find(oid)
            folded = read_puzzle_file(now)
            if gone := reprints.lost(copy, folded) + reprints.lost(original, folded):
                return None, f"the fold lost {', '.join(gone)}"
            commit = push_checks().commit_files(tip, written(root, held), f"Fold {rid} into {oid}, which it reprints")
            if bad := new_problems(base, commit, now.relative_to(root).as_posix()):
                return None, f"folded, {'; '.join(bad)}"
            return commit, None
    return None, "neither is a reprint that folds into the other"


def hold_out(base, tip, pid, message):
    """A commit on `tip` with the puzzle `pid`, and its table rows, as `base` has them."""
    import reapply_annotation

    checks = push_checks()
    changed = git("diff-tree", "-r", "--no-renames", "--name-only", base, tip, "--", "puzzles/", "clues_only/").splitlines()
    files = checks.as_base_has(base, changed, {pid})
    rows = reapply_annotation.origin_rows(base, base, tip, tip, lambda key: key.split("/", 1)[0] == pid)
    there = checks.blobs(base, rows)
    files.update((p, text.encode("utf-8") if json.loads(text) or p in there else None) for p, text in rows.items())
    return checks.commit_files(tip, files, message)


def newest(tip, paths):
    """The rule for which of two puzzles TIP files both of is held out: the reprint, else the later printed."""
    import reprints
    import series as series_meta

    def rank(pid):
        puzzle = json.loads(push_checks().blobs(tip, [paths[pid]])[paths[pid]])
        return series_meta.parse_id(pid)[0] in reprints.ORIGINALS, puzzle.get("date") or "", pid
    return rank


def fold(base, tip, since):
    """(the commit to push for `tip`, [why each puzzle held out of it is])."""
    met, paths = pairs(base, tip, since)
    filed = {Path(p).stem for p in puzzles_changed(base, tip)} if met else set()
    push, gone, held = tip, set(), []
    for a, b, share in met:
        if gone & {a, b}:
            continue
        try:
            commit, why = settle(base, push, a, b, paths)
        except (Exception, SystemExit) as err:   # a writer's refusal, or a fault in the fold: the pair stays apart
            commit, why = None, f"the fold failed: {type(err).__name__}: {err}"
        if commit == push:
            continue
        if commit:
            folded = {a, b} - {Path(p).stem for p in git("ls-tree", "--name-only", commit, paths[a], paths[b]).splitlines()}
            print(f"push_fold: folded {' and '.join(sorted(folded))} into {' and '.join(sorted({a, b} - folded))}, "
                  "filed by another tree meanwhile", file=sys.stderr)
            push, gone = commit, gone | folded
            continue
        out = max({a, b} & filed, key=newest(push, paths))
        other = b if out == a else a
        line = f"{out}: {share} are {other}'s, filed meanwhile, and the two cannot be folded: {why}"
        push = hold_out(base, push, out, f"Hold {out}, a copy of {other} that cannot be folded\n\n{line}")
        gone.add(out)
        held.append(line)
    return push, held


def main(argv):
    look = argv[:1] == ["--arrived"]
    argv = argv[look:]
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    import yield_cpu

    yield_cpu.own_share()
    push_record.start("push_fold")
    push_record.phase("copies")
    push_checks().REPO = Path(gitio.out("rev-parse", "--show-toplevel").strip())
    base, tip, since = (gitio.out("rev-parse", "--verify", f"{rev}^{{commit}}").strip() for rev in argv)
    if look:
        found = arrived(base, tip, since)
        push_record.finish("what arrived")
        for mine, other, shared in found:
            print(f"push_fold: {mine} and {other}, pushed meanwhile, share {shared}")
        return 1 if found else 0
    # Only the answer goes to stdout, whatever the modules a fold runs print.
    with contextlib.redirect_stdout(sys.stderr):
        push, held = fold(base, tip, since)
        push_record.finish("the push")
    print("\n".join([push, *(f"held: {line}" for line in held)]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
