#!/usr/bin/env python3
# Does a worktree get only the puzzle years it asks for (tools/tree_puzzles.py), lose them again when its worker has
# left (--shrink, tree_sweep.shrink_idle), and is a whole paper refused there (tools/local_guard.py) while the
# scheduled jobs, which widen their trees from inside scripts, go on as before?
#
#     python3 tests/test_tree_puzzles.py
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import _path  # puts tools/ on sys.path
import tree_puzzles as tp
import tree_sweep
from _check import got_want_wanted_line as check, fails

TOOLS = Path(__file__).resolve().parent.parent / "tools"
for key, value in (("GIT_CONFIG_NOSYSTEM", "1"), ("GIT_CONFIG_GLOBAL", os.devnull), ("GIT_AUTHOR_NAME", "t"),
                   ("GIT_AUTHOR_EMAIL", "t@t"), ("GIT_COMMITTER_NAME", "t"), ("GIT_COMMITTER_EMAIL", "t@t")):
    os.environ[key] = value


def git(d, *args):
    done = subprocess.run(["git", "-C", str(d), *args], check=False, capture_output=True, text=True)
    if done.returncode:   # a `worktree add` failed once in CI (run 52792663562), and what git said was lost
        raise SystemExit(f"git {' '.join(args)}: exit {done.returncode}: {done.stderr.strip()}")
    return done.stdout.strip()


def tool(d, *args):
    r = subprocess.run([sys.executable, str(TOOLS / "tree_puzzles.py"), *args], cwd=d, capture_output=True, text=True,
                       check=False)
    return r.returncode, (r.stdout + r.stderr).strip()


def held(tree):
    return sorted(p.stem for p in (tree / "puzzles").rglob("*.json"))


def hook(command, cwd):
    """What the Bash hook says of `command` in `cwd`: its reason, or "" when it lets it by."""
    said = subprocess.run([sys.executable, str(TOOLS / "local_guard.py")], capture_output=True, text=True, check=True,
                          input=json.dumps({"tool_name": "Bash", "cwd": str(cwd), "tool_input": {"command": command}})).stdout
    return json.loads(said)["hookSpecificOutput"]["permissionDecisionReason"] if said else ""


with tempfile.TemporaryDirectory() as t:
    t = Path(t).resolve()
    main = t / "main"
    git(t, "init", "-q", "-b", "master", str(main))
    for name in ("times/1998/times-1", "times/1999/times-2", "azed/1998/azed-1", "azed/1999/azed-2"):
        f = main / "puzzles" / f"{name}.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(name + "\n")
    (main / "tools").mkdir()
    (main / "tools" / "a.py").write_text("a\n")
    (main / ".gitignore").write_text("*.lock\n")
    git(main, "add", ".")
    git(main, "commit", "-q", "-m", "x")

    def worktree(name, *how):
        tree = main / ".claude" / "worktrees" / name
        git(main, "worktree", "add", "-q", "--detach", "--no-checkout", str(tree))
        git(tree, "sparse-checkout", "set", *(how or ("--cone", "tools")))
        git(tree, "reset", "-q", "--hard")
        return tree

    # 1 and 2, in both of git's kinds of sparse set
    for name, how in (("agent-cone", ()), ("agent-patterns", ("--no-cone", "/*", "!/puzzles/"))):
        tree = worktree(name, *how)
        before = git(tree, "sparse-checkout", "list")
        check(f"{name} starts with no puzzles", held(tree), [])
        check("a puzzle's year is added and named, asked from a folder inside", tool(tree / "tools", "times-1"),
              (0, "added puzzles/times/1998"))
        check("and nothing else of its paper", held(tree), ["times-1"])
        check("one there already is not said to be added", tool(tree, "times-1"), (0, "already here"))
        check("several at once", tool(tree, "times-1", "azed-2"), (0, "added puzzles/azed/1999"))
        rc, said = tool(tree, "times-1", "times-77", "azed-1", "nonsense")
        check("unknown ids are an error naming them", (rc, "times-77 nonsense" in said, "azed-1" in said), (1, True, False))
        check("which adds nothing", held(tree), ["azed-2", "times-1"])
        check("a year for a new puzzle", tool(tree, "--year", "times/2026"), (0, "added puzzles/times/2026"))
        check("a paper is no year", tool(tree, "--year", "times")[0], 1)
        check("nor is a paper HEAD lacks", tool(tree, "--year", "tmies/2026")[0], 1)

        puzzle = tree / "puzzles/times/1998/times-1.json"
        new = tree / "puzzles/times/2026/times-3.json"
        puzzle.write_text("edited\n")
        rc, said = tool(tree, "--shrink")
        check("--shrink refuses an edit, naming it", (rc, "puzzles/times/1998/times-1.json" in said), (1, True))
        git(tree, "add", "puzzles")
        rc, said = tool(tree, "--shrink")
        check("and a staged one", (rc, "puzzles/times/1998/times-1.json" in said), (1, True))
        git(tree, "reset", "-q", "--hard")
        puzzle.unlink()
        rc, said = tool(tree, "--shrink")
        check("and a deleted one", (rc, "puzzles/times/1998/times-1.json" in said), (1, True))
        git(tree, "checkout", "-q", "--", "puzzles")
        new.parent.mkdir(parents=True)
        new.write_text("new\n")
        rc, said = tool(tree, "--shrink")
        check("and an untracked one", (rc, "puzzles/times/2026/times-3.json" in said, new.exists()), (1, True, True))
        new.unlink()
        (tree / "tools" / "a.py").write_text("edited\n")
        check("--shrink drops every puzzle folder", tool(tree, "--shrink")[0], 0)
        check("and nothing else", (held(tree), git(tree, "sparse-checkout", "list"), git(tree, "status", "--porcelain")),
              ([], before, "M tools/a.py"))
        check("a second one has nothing to do", tool(tree, "--shrink"), (0, "no puzzles/ folder here to drop"))

    tree = main / ".claude/worktrees/agent-cone"
    git(tree, "checkout", "-q", "--", "tools")
    everything = held(main)
    rc, said = tool(main, "--shrink")
    check("--shrink refuses the main checkout", (rc, "main checkout" in said, held(main)), (1, True, everything))
    git(main, "sparse-checkout", "set", "--cone", "puzzles/times")
    rc, said = tool(main, "--shrink")
    check("a sparse one too", (rc, "main checkout" in said, held(main)), (1, True, ["times-1", "times-2"]))
    git(main, "sparse-checkout", "disable")
    check("a whole worktree is told that it is whole", "not a sparse checkout" in tool(main, "times-1")[1], True)

    # a narrowing cut short: the files gone, git's index not told
    tp.add(tree, ["times-1"])
    shutil.rmtree(tree / "puzzles")
    mark = tp.git_dirs(tree)[0] / tp.MARK
    mark.touch()
    check("a narrowing cut short is finished by the next", tool(tree, "--shrink"), (0, "dropped puzzles/times/1998"))
    check("and leaves no deletions", (git(tree, "status", "--porcelain"), mark.exists()), ("", False))
    tp.add(tree, ["times-1"])
    lock = tp.git_dirs(tree)[0] / "index.lock"
    lock.touch()
    check("a narrowing git refuses is an error", tool(tree, "--shrink")[0], 1)
    check("that leaves no mark when no file went", (mark.exists(), held(tree)), (False, ["times-1"]))
    lock.unlink()

    # 3: the hook
    for command in ("git sparse-checkout add puzzles", "git sparse-checkout add puzzles/", "git sparse-checkout set tools puzzles/times",
                    "git sparse-checkout add /puzzles/times/", "git sparse-checkout add 'puzzles/times/*'",
                    "git sparse-checkout add puzzles/times/1998 puzzles/azed 2>&1 | tail -3", "git sparse-checkout disable",
                    "cd tools && git sparse-checkout add puzzles/times", "bash -c 'git sparse-checkout disable'",
                    "for p in times azed; do git sparse-checkout add puzzles/$p; done", "timeout 60 git sparse-checkout add puzzles/times"):
        check(f"refused in a worktree: {command}", "tools/tree_puzzles.py" in hook(command, tree), True)
        check("but not in the main checkout", hook(command, main), "")
    for command in (f"git -C {tree} sparse-checkout add puzzles/times", f"cd {tree}; git sparse-checkout disable",
                    "git worktree add -q ../new && cd ../new && git sparse-checkout add puzzles/times"):
        check(f"refused from the main checkout: {command.replace(str(t), '')}", "tree_puzzles.py" in hook(command, main), True)
    for command in ("git sparse-checkout add puzzles/times/1998", "git sparse-checkout add tools docs", "git sparse-checkout list",
                    "git sparse-checkout set --no-cone '/*' '!/puzzles/'", "python3 tools/tree_puzzles.py times-1",
                    "git commit -m 'no more; git sparse-checkout add puzzles'",
                    "git commit -F - <<'EOF'\nx\ngit sparse-checkout disable\nEOF"):
        check(f"let by: {command!r}", hook(command, tree), "")

    # the scheduled jobs set their trees from inside scripts, which no hook sees
    jobs = [f for f in sorted(TOOLS.glob("*.sh")) if re.search(r'^\. .*/nightly_worktree\.sh"', f.read_text(), re.MULTILINE)]
    check("the jobs that source nightly_worktree.sh are found", len(jobs) > 5, True)
    # (coverage.sh is refused for its weight, as it was: only the sparse rule is asked here)
    check("each is let by", [f.name for f in [*jobs, TOOLS / "nightly_worktree.sh"]
                             if "tree_puzzles" in hook(f"CT_SPARSE='tools puzzles' bash tools/{f.name}", tree)], [])
    script = (TOOLS / "nightly_worktree.sh").read_text()
    lines = [re.search(r"sparse-checkout (?:set --cone \.claude \$CT_SPARSE|disable)", line) for line in script.splitlines()]
    sets = [m.group(0) for m in lines if m]
    check("nightly_worktree.sh sets and widens its tree itself", len(sets), 2)
    (t / "job.sh").write_text("CT_SPARSE='tools puzzles'\n" + "".join(f"git {s}\nls puzzles\n" for s in sets))
    check("a job's script with those lines is let by", hook(f"bash {t}/job.sh", tree), "")
    ran = subprocess.run(["bash", str(t / "job.sh")], cwd=tree, capture_output=True, text=True, check=False)
    check("and gets every puzzle", (ran.returncode, held(tree)), (0, everything))

    # 4: the hourly sweep
    git(tree, "sparse-checkout", "set", "--cone", "tools")
    busy, pool = worktree("agent-busy"), t / "pool-1"
    git(main, "worktree", "add", "-q", "--detach", str(pool))
    git(pool, "sparse-checkout", "set", "--cone", "tools")
    job, leased = worktree("job"), worktree("leased")
    for d in (tree, busy, pool, job, leased):
        tp.add(d, ["times-1"])
    (busy / "tools" / "a.py").write_text("edited\n")
    (tp.git_dirs(job)[0] / tree_sweep.STAMP).touch()
    (main / ".leased.tree.lock").touch()
    logs = []
    check("a tree used within the hour keeps its puzzles", tree_sweep.shrink_idle(main, log=logs.append), [])
    later = time.time() + 2 * 3600
    check("an idle one loses them, wherever it is", sorted(tree_sweep.shrink_idle(main, log=logs.append, now=later)),
          ["agent-cone", "pool-1"])
    check("one with work in it, a job's and the main checkout do not",
          [held(d) for d in (tree, pool, busy, job, leased, main)], [[], [], ["times-1"], ["times-1"], ["times-1"], everything])
    check("the log says which and why", sorted(logs), [
        "tree_sweep: agent-cone is idle, dropped puzzles/times/1998",
        "tree_sweep: not shrinking agent-busy: it has uncommitted work",
        "tree_sweep: pool-1 is idle, dropped puzzles/times/1998"])
    # A run killed with its whole process group (`timeout`) while git is writing the files leaves each one whole.
    tree = worktree("agent-killed")
    started, info = t / "writing", main / ".git" / "info"
    info.mkdir(exist_ok=True)
    (info / "attributes").write_text("puzzles/** filter=slow\n")
    git(main, "config", "filter.slow.smudge", f"touch '{started}'; sleep 1; cat")
    run = subprocess.Popen([sys.executable, str(TOOLS / "tree_puzzles.py"), "times-1", "azed-2"], cwd=tree,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    wait_until = time.time() + 30
    while not started.exists() and time.time() < wait_until:
        time.sleep(0.02)
    os.killpg(run.pid, signal.SIGTERM)
    run.wait()
    written = lambda: [f.read_text() if f.exists() else None for f in
                       (tree / "puzzles/times/1998/times-1.json", tree / "puzzles/azed/1999/azed-2.json")]
    want = ["times/1998/times-1\n", "azed/1999/azed-2\n"]
    while written() != want and time.time() < wait_until:
        time.sleep(0.1)
    check("a killed run does not empty a puzzle", (run.returncode, written()), (-signal.SIGTERM, want))
    git(main, "config", "--unset", "filter.slow.smudge")

    check("a narrowing has far longer than one took", tree_sweep.SHRINK_LIMIT_S >= 600, True)

print("TREE PUZZLES PASSED" if not fails else f"{len(fails)} check(s) failed")
sys.exit(1 if fails else 0)
