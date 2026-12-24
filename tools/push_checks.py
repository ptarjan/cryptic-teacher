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
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLES = ("source_clue_wrong", "source_answer_wrong")
#: The commit judged.
HEAD = "HEAD"


def git(*args, **how):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=True, **how).stdout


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


def ledger_problems(base, first, changed):
    """What the rows this push answers for say wrong at HEAD that they did not at `base`; `first` is the commit
    its own edits start from."""
    import _source_rows
    import sharded_table

    ids = {Path(p).stem for p in changed if p.startswith("puzzles/") and p.endswith(".json")}
    shards = {f"tools/data/{table}/{sharded_table.shard_of(pid)}.json" for table in TABLES for pid in ids}
    edited_shards = [p for p in changed if any(p.startswith(f"tools/data/{t}/") for t in TABLES)]
    read = {rev: {p: json.loads(b) for p, b in blobs(rev, shards | set(edited_shards)).items()}
            for rev in (HEAD, base, first)}
    misfiled = [{f"{p.split('/')[2]} {key}: filed in shard {Path(p).stem}, not its own"
                 for p in edited_shards for key in read[rev].get(p, {})
                 if sharded_table.shard_of(key) != Path(p).stem} for rev in (HEAD, base)]
    # A row only moved to another shard is not an edit: all of a table is not judged again when it is re-cut.
    before = {(p.split("/")[2], key): row for p, rows in read[first].items() for key, row in rows.items()}
    keys = {(p.split("/")[2], key) for p, rows in read[HEAD].items() for key, row in rows.items()
            if key.split("/")[0] in ids or (p in edited_shards and before.get((p.split("/")[2], key)) != row)}
    new_misfiled = misfiled[0] - misfiled[1]
    if not keys:
        return sorted(new_misfiled)
    pids = {key.split("/")[0] for _, key in keys}
    paths = puzzle_paths(HEAD, pids)

    def judged(rev):
        files = blobs(rev, paths.values())
        rows_by = {}
        for path, rows in read[rev].items():
            table = path.split("/")[2]
            for key, row in rows.items():
                if (table, key) in keys:
                    rows_by.setdefault((table, key.split("/")[0]), []).append((key.split("/")[1], tuple(row)))
        problems = set()
        for (table, pid), rows in rows_by.items():
            puzzle = json.loads(files[paths[pid]]) if paths.get(pid) in files else None
            rule = _source_rows.clue_problems if table == "source_clue_wrong" else _source_rows.answer_problems
            problems.update(f"{table} {p}" for p in rule(pid, rows, puzzle))
        return problems

    return sorted(new_misfiled | (judged(HEAD) - judged(base)))


def main(argv):
    base = argv[0] if argv else "origin/master"
    commits = git("rev-list", f"{base}..{HEAD}", text=True).split()
    if not commits:
        return 0
    log = git("log", "--no-merges", "--no-renames", "--name-only", "--format=", f"{base}..{HEAD}", text=True)
    changed = sorted(set(log.split("\n")) - {""})
    py = sorted(blobs(HEAD, [p for p in changed if p.endswith(".py")]))
    tests = [p for p in py if p.startswith("tests/test_") and p.count("/") == 1]
    sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools")]
    bad = noqa_problems(py) if py else []
    bad += uncalled_problems(tests) if tests else []
    if any(p.startswith(("puzzles/", *(f"tools/data/{t}/" for t in TABLES))) for p in changed):
        bad += ledger_problems(base, f"{commits[-1]}^", changed)
    for problem in bad:
        print(f"push_checks: {problem}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
