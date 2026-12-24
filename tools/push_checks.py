#!/usr/bin/env python3
"""The checks tools/push_checked.sh runs on the files its unpushed commits change, before it pushes them.

    python3 tools/push_checks.py [BASE]     # BASE default origin/master; exit 1 names what would turn CI red

Each is a CI test's own rule, asked of those files alone, at HEAD (the causes that turned master red most often in
the week to 2026-12-24, tools/ci_reds.py):

  * no lint suppression comment in a changed .py (tools/no_noqa.sh, as tests/test_no_noqa.sh asks it);
  * a changed tests/test_*.py calls the tests it defines (tests/test_tests_are_called.py);
  * the SOURCE_CLUE_WRONG and SOURCE_ANSWER_WRONG rows of a changed puzzle, and the rows added or edited, hold
    against the puzzle file and sit in their own shard (tests/_source_rows.py). Only what BASE did not already
    have wrong is refused.

    python3 tools/push_checks.py --hold BASE TIP     # tools/push_puzzle_commit.sh, at each push

Refuses nothing: the scan filer and the hint burn would stall on a failed push, and drop or set aside the commit.
The row check alone, of TIP against BASE, in the repo it is run in. A row the push adds or edits that does not
hold is taken back to what BASE has, by a commit on top of TIP (the commits themselves are left as they are, so
their trees still know them as published). A row nobody edited, whose puzzle the push changed from under it, is
only named: the puzzle is finished work and the row a correction, so neither is taken out. Prints the commit to
push, then a line per row held or named.
"""
import collections
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLES = ("source_clue_wrong", "source_answer_wrong")
#: The commit judged.
HEAD = "HEAD"
#: The repository git is asked: this file's own, but for --hold, which is run in the pusher's.
REPO = ROOT
#: A row that says wrong: what, the row as judged, the row BASE has (either None when absent), and its shard.
Fault = collections.namedtuple("Fault", "problems row was shard")


def git(*args, **how):
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, check=True, **how).stdout


def blobs(rev, paths):
    """{path: bytes} of those of `paths` that commit `rev` holds, read by one git."""
    paths = sorted(paths)
    out = git("cat-file", "--batch", input="".join(f"{rev}:{p}\n" for p in paths).encode())
    held, at = {}, 0
    for path in paths:
        end = out.index(b"\n", at)
        head, at = out[at:end].split(), end + 1
        if head[-1] == b"missing":
            continue
        size = int(head[-1])
        held[path], at = out[at:at + size], at + size + 1
    return held


def noqa_problems(py):
    done = subprocess.run(["bash", "tools/no_noqa.sh", HEAD, *py], cwd=ROOT, check=False, capture_output=True, text=True)
    return [] if done.returncode == 0 else [done.stdout.strip() or done.stderr.strip()]


def uncalled_problems(tests):
    import test_tests_are_called
    out = []
    for path, source in blobs(HEAD, tests).items():
        if dead := test_tests_are_called.uncalled(source.decode("utf-8")):
            out.append(f"{path}: nothing calls {', '.join(dead)}; end it with "
                       '`if __name__ == "__main__": _calls.run(globals())` (tests/_calls.py)')
    return out


def puzzle_paths(rev, ids):
    """{puzzle id: its path in `rev`} for those of `ids` that have one file there."""
    found = {}
    for series in sorted({pid.rsplit("-", 1)[0] for pid in ids}):
        for name in git("ls-tree", "-r", "--name-only", rev, f"puzzles/{series}/", text=True).splitlines():
            found[name.rsplit("/", 1)[-1].removesuffix(".json")] = name
    return {pid: found[pid] for pid in ids if pid in found}


def ledger_faults(base, first, changed, head):
    """(misfiled, {(table, "puzzle/entry"): Fault}): what the rows a push answers for say wrong at `head` that they
    did not at `base`; `first` is the commit its own edits start from."""
    import sharded_table

    ids = {Path(p).stem for p in changed if p.startswith("puzzles/") and p.endswith(".json")}
    shards = {f"tools/data/{table}/{sharded_table.shard_of(pid)}.json" for table in TABLES for pid in ids}
    edited_shards = [p for p in changed if any(p.startswith(f"tools/data/{t}/") for t in TABLES)]
    read = {rev: {p: json.loads(b) for p, b in blobs(rev, shards | set(edited_shards)).items()}
            for rev in (head, base, first)}
    misfiled = [{f"{p.split('/')[2]} {key}: filed in shard {Path(p).stem}, not its own"
                 for p in edited_shards for key in read[rev].get(p, {})
                 if sharded_table.shard_of(key) != Path(p).stem} for rev in (head, base)]
    # A row only moved to another shard is not an edit: all of a table is not judged again when it is re-cut.
    at = {rev: {(p.split("/")[2], key): (p, row) for p, rows in read[rev].items() for key, row in rows.items()}
          for rev in (head, base, first)}
    keys = {k for k, (p, row) in at[head].items()
            if k[1].split("/")[0] in ids or (p in edited_shards and at[first].get(k, (None, None))[1] != row)}
    new_misfiled = misfiled[0] - misfiled[1]
    if not keys:
        return new_misfiled, {}
    import _source_rows

    pids = {key.split("/")[0] for _, key in keys}

    def judged(rev):
        # Its own paths: a puzzle the push deleted or renamed is still there at `base`.
        paths = puzzle_paths(rev, pids)
        files = blobs(rev, paths.values())
        puzzles = {pid: json.loads(files[path]) for pid, path in paths.items() if path in files}
        problems = {}
        for table, key in keys & at[rev].keys():
            pid, eid = key.split("/")
            rule = _source_rows.clue_problems if table == "source_clue_wrong" else _source_rows.answer_problems
            if found := rule(pid, [(eid, tuple(at[rev][table, key][1]))], puzzles.get(pid)):
                problems[table, key] = set(found)
        return problems

    now, had = judged(head), judged(base)
    return new_misfiled, {k: Fault(sorted(found), at[head][k][1], at[base].get(k, (None, None))[1], at[head][k][0])
                          for k, problems in now.items() if (found := problems - had.get(k, set()))}


def ledger_problems(base, first, changed):
    """The rows' new faults at HEAD, one line each."""
    misfiled, faults = ledger_faults(base, first, changed, HEAD)
    return sorted(misfiled | {f"{table} {p}" for (table, _), f in faults.items() for p in f.problems})


def hold(base, tip):
    """(the commit to push for `tip`, what was held out of it, what goes out wrong), the last two one line each."""
    changed = git("diff-tree", "-r", "--no-renames", "--name-only", base, tip, text=True).split("\n")
    changed = [p for p in changed if p]
    misfiled, faults = ledger_faults(base, base, changed, tip)
    held = {k: f for k, f in faults.items() if f.row != f.was}
    lines = [f"{table} {p}" for (table, _), f in sorted(held.items()) for p in f.problems]
    push = tip
    if held:
        import legacy_table

        shards = {f.shard: json.loads(blobs(tip, [f.shard])[f.shard]) for f in held.values()}
        for (_, key), f in held.items():
            if f.was is None:
                del shards[f.shard][key]
            else:
                shards[f.shard][key] = f.was
        message = (f"Hold {len(held)} correction row(s) their puzzle files do not show\n\n" + "\n".join(lines))
        push = git("commit-tree", legacy_table.write_rows(tip, shards), "-p", tip, "-m", message, text=True).strip()
        # A held row put back to BASE's may still be wrong of the puzzle as pushed: that one only gets named.
        misfiled, faults = ledger_faults(base, base, changed, push)
    wrong = sorted(misfiled | {f"{table} {p}" for (table, _), f in faults.items() for p in f.problems})
    return push, lines, wrong


def main(argv):
    global REPO
    sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools")]
    if argv[:1] == ["--hold"]:
        REPO = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                                   check=True).stdout.strip())
        push, held, wrong = hold(*argv[1:3])
        print("\n".join([push, *(f"held: {line}" for line in held), *(f"on master: {line}" for line in wrong)]))
        return 0
    base = argv[0] if argv else "origin/master"
    commits = git("rev-list", f"{base}..{HEAD}", text=True).split()
    if not commits:
        return 0
    log = git("log", "--no-merges", "--no-renames", "--name-only", "--format=", f"{base}..{HEAD}", text=True)
    changed = sorted(set(log.split("\n")) - {""})
    py = sorted(blobs(HEAD, [p for p in changed if p.endswith(".py")]))
    tests = [p for p in py if p.startswith("tests/test_") and p.count("/") == 1]
    bad = noqa_problems(py) if py else []
    bad += uncalled_problems(tests) if tests else []
    if any(p.startswith(("puzzles/", *(f"tools/data/{t}/" for t in TABLES))) for p in changed):
        bad += ledger_problems(base, f"{commits[-1]}^", changed)
    for problem in bad:
        print(f"push_checks: {problem}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
