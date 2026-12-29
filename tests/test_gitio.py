#!/usr/bin/env python3
"""tools/gitio.py: each caller keeps its own failure mode, blobs() reads `cat-file --batch`, live_checkout() is the
main checkout from any worktree, gh() retries.

    python3 tests/test_gitio.py
"""
import ast
import io
import os
import subprocess
import tempfile
from pathlib import Path

import _calls
import _path  # puts tools/ on sys.path

import clobber_guard
import cloud_burn
import daily_units
import failed_inputs
import gitio
import gitlog_cache
import hot_reload
import legacy_table
import learn_postproc
import merge_held_rows
import own_rows
import page_cache
import part_checkout
import push_checks
import reapply_annotation
import renamed_ids
import requeue_drift
import resolve_promotion_conflict
import tree_sweep

ROOT = Path(__file__).resolve().parent.parent
#: A git command that fails in any repository and prints nothing.
BAD = ("rev-parse", "--verify", "-q", "no-such-ref")

#: Calls that hand those words to a subprocess.run given to them as an argument.
STAND_INS = {"cloud_burn.py run", "cloud_pictures.py run", "first_issue.py run", "run_scripts.py Counted"}
#: Each behaviour, and the callers that have it.
FAILURES = {
    "raises": {
        "gitio.out": lambda: gitio.out(*BAD),
        "gitlog_cache": lambda: gitlog_cache._git(None, *BAD),
        "push_checks": lambda: push_checks.git(*BAD),
        "page_cache": lambda: page_cache._git(*BAD),
        "learn_postproc": lambda: learn_postproc.git(*BAD),
        "reapply_annotation": lambda: reapply_annotation.git(*BAD),
        "clobber_guard": lambda: clobber_guard.git(str(ROOT), *BAD),
        "legacy_table": lambda: legacy_table.git(*BAD),
        "resolve_promotion_conflict": lambda: resolve_promotion_conflict.git(*BAD),
        "own_rows": lambda: own_rows.git(*BAD),
        "part_checkout": lambda: part_checkout.git(*BAD),
        "cloud_burn": lambda: cloud_burn.git(*BAD),
    },
    "empty": {
        "daily_units": lambda: daily_units.git(*BAD),
        "learn_postproc check=False": lambda: learn_postproc.git(*BAD, check=False),
    },
    "none": {
        "gitio.out check=False": lambda: gitio.out(*BAD, check=False),
        "tree_sweep": lambda: tree_sweep._git(ROOT, *BAD),
        "hot_reload": lambda: hot_reload.git(ROOT, *BAD),
        "merge_held_rows": lambda: merge_held_rows.git(*BAD),
        "failed_inputs": lambda: failed_inputs._git(ROOT, *BAD),
        "resolve_promotion_conflict.blob": lambda: resolve_promotion_conflict.blob("no-such-ref", "x"),
    },
    "result": {
        "gitio.run": lambda: gitio.run(*BAD),
        "requeue_drift": lambda: requeue_drift._git(*BAD),
    },
    "exits": {
        "renamed_ids": lambda: renamed_ids._git(ROOT, *BAD),
    },
}


def outcome(call):
    try:
        got = call()
    except subprocess.CalledProcessError:
        return "raises"
    except SystemExit:
        return "exits"
    if isinstance(got, subprocess.CompletedProcess):
        return "result" if got.returncode else "succeeded"
    return {None: "none", "": "empty"}.get(got, got)


def test_each_caller_keeps_its_failure():
    got = {name: outcome(call) for rows in FAILURES.values() for name, call in rows.items()}
    assert got == {name: want for want, rows in FAILURES.items() for name in rows}


def test_a_git_that_cannot_start_or_in_time_raises(monkeypatch):
    for error in (FileNotFoundError("git"), subprocess.TimeoutExpired("git", 1)):
        def fail(*a, error=error, **k):
            raise error
        monkeypatch.setattr(subprocess, "run", fail)
        for call in (lambda: gitio.out("x"), lambda: gitio.out("x", check=False), lambda: gitio.run("x")):
            try:
                call()
            except type(error):
                continue
            raise AssertionError(f"{type(error).__name__} was swallowed")
        assert hot_reload.git(ROOT, "x") is None  # the one caller that takes both as "cannot say"


def commit(repo, name, text):
    (repo / name).parent.mkdir(parents=True, exist_ok=True)
    (repo / name).write_text(text)
    gitio.out("add", "-A", repo=repo)
    gitio.out("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", name, repo=repo)


def made(folder):
    folder.mkdir(parents=True)
    gitio.out("init", "-q", repo=folder)
    return folder


def test_blobs(tmp_path):
    repo = made(tmp_path / "r")
    commit(repo, "a b.txt", "two\nlines\n")
    commit(repo, "d/empty", "")
    oid = gitio.out("rev-parse", "HEAD:a b.txt", repo=repo).strip()
    specs = ["HEAD:a b.txt", "HEAD:no such file", "HEAD:d/empty", "HEAD:d", "HEAD:missing", oid, "nope:x",
             "HEAD~1:a b.txt"]
    text = b"two\nlines\n"
    assert gitio.blobs(specs, repo=repo) == [text, None, b"", None, None, text, None, text]
    held = gitio.Blobs(repo)
    assert [held.get(s) for s in specs] == [text, None, b"", None, None, text, None, text]
    held.close()
    assert held.proc.returncode == 0
    gone = gitio.Blobs(repo)
    gone.proc.stdin.close()
    gone.proc.wait()
    gone.proc.stdin = io.BytesIO()
    assert gone.get(specs[0]) is None, "a git that has gone holds nothing"
    gone.proc.stdout.close()
    assert gitio.blobs([], repo=tmp_path / "nowhere") == []
    try:
        gitio.blobs(["HEAD:x"], repo=tmp_path / "nowhere")
    except subprocess.CalledProcessError:
        return
    raise AssertionError("a failed cat-file is not an empty answer")


def test_live_checkout(tmp_path, monkeypatch):
    monkeypatch.setattr(os, "environ", {k: v for k, v in os.environ.items() if k != "CT_MAIN_CHECKOUT"})
    main = made(tmp_path / "main").resolve()
    commit(main, "tools/x", "x")
    tree = tmp_path.resolve() / "tree"
    gitio.out("worktree", "add", "-q", "--detach", str(tree), repo=main)
    plain = tmp_path.resolve() / "plain"
    plain.mkdir()
    for where in (main, main / "tools", tree, tree / "tools"):
        assert gitio.live_checkout(where) == main, where
    assert gitio.live_checkout(plain) == plain
    try:
        gitio.live_checkout(plain, strict=True)
    except subprocess.CalledProcessError:
        pass
    else:
        raise AssertionError("strict: git's refusal is raised")
    os.environ["CT_MAIN_CHECKOUT"] = str(plain)
    assert gitio.live_checkout(tree) == plain


class Done:
    def __init__(self, code, err=""):
        self.returncode, self.stdout, self.stderr = code, "out", err


def test_gh(monkeypatch):
    import re
    waits, answers = [], []

    def fake(argv, **how):
        got = answers.pop(0)
        if hasattr(how["stdout"], "write"):
            how["stdout"].write("part")
        if got is None:
            raise subprocess.TimeoutExpired(argv, 1)
        return got

    monkeypatch.setattr(subprocess, "run", fake)
    monkeypatch.setattr(gitio.time, "sleep", waits.append)
    transient = re.compile("again")
    for given, tried, slept, code in (([Done(0)], 1, [], 0), ([Done(1), None, Done(0)], 3, [5, 20], 0),
                                      ([Done(1), Done(1), Done(2)], 3, [5, 20], 2)):
        answers[:], waits[:] = given, []
        assert gitio.gh(["x"], (5, 20)).returncode == code and waits == slept and not answers, tried
    answers[:], waits[:] = [Done(1, b"again"), Done(1, "no"), Done(0)], []
    assert gitio.gh(["x"], (5, 20), transient).returncode == 1 and waits == [5]
    answers[:], waits[:] = [None, None], []
    try:
        gitio.gh(["x"], (0,))
    except subprocess.TimeoutExpired:
        pass
    else:
        raise AssertionError("the last timeout is raised")
    answers[:], waits[:] = [None, Done(0)], []
    out = io.StringIO()
    gitio.gh(["x"], (0,), stdout=out)
    assert out.getvalue() == "part", "a new try starts the file afresh"


def test_packs_are_indexed_together_past_the_limit():
    with tempfile.TemporaryDirectory() as name:
        repo = Path(name)
        objects = repo / ".git" / "objects"
        me = ("-c", "user.name=x", "-c", "user.email=x@example.com", "-c", "commit.gpgsign=false",
              "-c", "maintenance.auto=false")   # a commit's own upkeep merges packs in some git versions

        def packs(n):
            for _ in range(n):
                gitio.out(*me, "commit", "-q", "--allow-empty", "-m", f"commit {len(list(objects.glob('pack/*.pack')))}", repo=repo)
                # a pack made by hand: what `git repack` does to an index of packs is its version's own affair
                gitio.out("pack-objects", "-q", str(objects / "pack" / "pack"), input=gitio.out("rev-parse", "HEAD", repo=repo), repo=repo)
        gitio.out("init", "-q", str(repo))
        packs(3)
        assert len(gitio.loose_packs(objects)) == 3
        assert gitio.index_packs(repo, most=3) == "" and not (objects / "pack" / "multi-pack-index").exists()
        assert gitio.index_packs(repo, most=2) == "" and not gitio.loose_packs(objects)
        packs(1)
        held = sorted(p.name for p in objects.glob("pack/*"))
        assert len(list(objects.glob("pack/*.pack"))) == 4, f"nothing is repacked: {held}"
        assert len(gitio.loose_packs(objects)) == 1, f"the index covers the first three: {held}"
        (objects / "pack" / "multi-pack-index.lock").touch()
        assert "lock" in gitio.index_packs(repo, most=0), "a failure is said, not raised"
    assert gitio.index_packs(repo) == "", "no clone there"


def test_no_caller_clashes_with_gitio_output():
    """run() sets stdout, stderr and text itself. A caller may give its own of each. `capture_output` on top of them,
    or text as `stdin=` (it is `input=`), fails only when that line runs, often through a helper that forwards its
    keywords, so no call in tools/ may pass either. `stdin=` is left to subprocess and to a helper that names it."""
    assert gitio.run("--version", stdout=None, stderr=None).stdout is None
    assert isinstance(gitio.out("--version", text=False), bytes)
    assert gitio.out("--version", encoding="utf-8", errors="replace").startswith("git")
    bad = []
    for path in sorted((ROOT / "tools").glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        named = {f.name for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)
                 and "stdin" in [a.arg for a in (*f.args.args, *f.args.kwonlyargs)]}
        for call in (c for c in ast.walk(tree) if isinstance(c, ast.Call)):
            func = ast.unparse(call.func)
            if func.startswith("subprocess.") or f"{path.name} {func}" in STAND_INS:
                continue
            keys = {k.arg for k in call.keywords}
            if "capture_output" in keys or ("stdin" in keys and func not in named):
                bad.append(f"{path.name}:{call.lineno}")
    assert not bad, bad


def test_a_thin_fetch_never_makes_a_full_clone_shallow():
    with tempfile.TemporaryDirectory() as tmp:
        far, full, cut = (Path(tmp) / n for n in ("far", "full", "cut"))
        who = ("-c", "user.name=t", "-c", "user.email=t@t")
        gitio.out("init", "-q", str(far))
        for n in "ab":
            gitio.out(*who, "commit", "-q", "--allow-empty", "-m", n, repo=far)
        gitio.out("clone", "-q", far.as_uri(), str(full))
        gitio.out("clone", "-q", "--depth=1", far.as_uri(), str(cut))
        assert gitio.thin(full) == []
        assert "--depth=1" in gitio.thin(cut)


if __name__ == "__main__":
    _calls.run(globals())
