#!/usr/bin/env python3
# A push that puts files back to an older version is refused; ordinary pushes are not.
#
#     python3 tests/test_clobber_guard.py
#
# Rebuilds b5f290e9f9e (2026-12-23) in a scratch clone: a tree behind master does
# `git reset --soft origin/master` and commits its old index. tools/push_checked.sh
# and tools/push_puzzle_commit.sh must push nothing, and the recovery commands in
# the refusal must publish the real change alone. Then the legitimate pushes: a
# redo of one puzzle, ledgers and .blog pages going back, `git revert`, CLOBBER_OK.
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

fails = 0
def check(name, ok, said=""):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok or not said else "\n" + said))
    fails += not ok

tmp = tempfile.mkdtemp()
os.environ.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                  GIT_COMMITTER_EMAIL="t@t", PUSH_NOW="1", PUSH_BATCH_FLUSHER="0")
for name in ("CLOBBER_OK", "GITHUB_ACTIONS", "CI_WAIT"):
    os.environ.pop(name, None)

def run(*a, **env):
    return subprocess.run(a, capture_output=True, text=True, env=dict(os.environ, **env))

def git(*a):
    r = run("git", *a)
    if r.returncode:
        sys.exit(f"git {' '.join(a)}: {r.stderr}")
    return r.stdout.strip()

def commit(msg, files, drop=()):
    for name, text in files.items():
        os.makedirs(os.path.dirname(name), exist_ok=True)
        open(name, "w").write(text)
    for name in drop:
        os.remove(name)
    git("add", "-A", *[d for d in ("puzzles", "clues_only", "code", "tools/data") if os.path.isdir(d)])
    git("commit", "-q", "-m", msg)
    return git("rev-parse", "HEAD")

def published():
    git("fetch", "-q", "origin", "master")
    return git("rev-parse", "origin/master")

def push(msg=None, **env):
    return run("tools/push_checked.sh", *(["-m", msg] if msg else []), **env)

def passes(name, r):
    check(name, r.returncode == 0 and published() == git("rev-parse", "HEAD"), r.stderr)

git("init", "-q", "--bare", f"{tmp}/origin.git")
git("--git-dir", f"{tmp}/origin.git", "symbolic-ref", "HEAD", "refs/heads/master")
git("clone", "-q", f"{tmp}/origin.git", f"{tmp}/work")
os.chdir(f"{tmp}/work")
git("symbolic-ref", "HEAD", "refs/heads/master")
os.makedirs("tools")
for tool in ("push_checked.sh", "push_puzzle_commit.sh", "clobber_guard.py", "yield_cpu.sh"):
    shutil.copy(f"{ROOT}/tools/{tool}", "tools/")
commit("seed", {"code/a.py": "a0\n", "code/own.py": "1\n2\n3\n4\n5\n",
                "puzzles/p0.json": "clues\n", "puzzles/p1.json": "clues\n",
                "puzzles/p0.blog": "old page\n", "tools/data/ledger.json": "[]\n"})
git("push", "-q", "origin", "HEAD:master")
base = git("rev-parse", "HEAD")

# Master moves on: code, two annotations, a new puzzle.
commit("fix a", {"code/a.py": "a1\n"})
commit("Annotate 2 puzzles", {"puzzles/p0.json": "annotated\n", "puzzles/p1.json": "annotated\n",
                              "puzzles/p0.blog": "new page\n", "tools/data/ledger.json": "[1]\n"})
commit("File p9", {"puzzles/p9.json": "clues\n"})
git("push", "-q", "origin", "HEAD:master")
tip = git("rev-parse", "HEAD")

# A tree still at `base` edits its own file, then reset --soft onto the new master.
git("checkout", "-q", "-B", "stale", base)
open("code/own.py", "w").write("1\n2\nmine\n4\n5\n")
git("add", "code/own.py")
git("reset", "-q", "--soft", "origin/master")

r = push("my small change")
check("push_checked.sh refuses the stale commit", r.returncode == 4 and r.stdout.startswith("FAILED"), r.stderr)
check("nothing reached origin", published() == tip)
check("it names the files and the commit undone", "code/a.py" in r.stderr and "puzzles/p9.json" in r.stderr
      and "fix a" in r.stderr, r.stderr)
check("ledgers and .blog pages are not counted", "ledger" not in r.stderr and ".blog" not in r.stderr, r.stderr)

p = run("tools/push_puzzle_commit.sh", git("rev-parse", "HEAD"))
check("push_puzzle_commit.sh refuses it too", p.returncode == 4, p.stderr)
check("nothing reached origin, nor the batch",
      published() == tip and run("git", "rev-parse", "-q", "--verify", "refs/push-batch/tip").returncode != 0)

# The recovery, as printed.
steps = re.findall(r"^    ((?:git |mine=)[^#\n]*)", r.stderr, re.M)
done = run("bash", "-ec", "\n".join(steps))
check("the printed recovery runs", done.returncode == 0 and len(steps) == 6, done.stderr + str(steps))
passes("and the recovered commit pushes", push())
check("with the real change alone", git("diff", "--name-only", tip, "HEAD") == "code/own.py")

# Legitimate pushes.
commit("Redo p0", {"puzzles/p0.json": "clues\n"})
passes("one puzzle back to its bare clues passes", push())
commit("Ledger and page as before", {"tools/data/ledger.json": "[]\n", "puzzles/p0.blog": "old page\n"})
passes("a ledger and a cached page going back pass", push())
commit("a change", {"code/a.py": "a2\n"})
passes("an ordinary edit passes", push())
git("revert", "--no-edit", "HEAD")
passes("git revert passes", push())
commit("a2 again", {"code/a.py": "a2\n"})
r = push()
check("an unannounced roll-forward to old bytes is refused", r.returncode == 4, r.stderr)
passes("CLOBBER_OK=1 lets it through", push(CLOBBER_OK="1"))
commit("Two puzzles at once", {"puzzles/p1.json": "clues\n"}, drop=["puzzles/p9.json"])
r = push()
check("two puzzles put back are refused (one of them a filed one deleted)", r.returncode == 4, r.stderr)
git("commit", "-q", "--amend", "-m", "Restore two puzzles")
passes("a subject starting Restore passes", push())

commit("hold two books", {"clues_only/bk/bk-1.json": "1\n", "clues_only/bk/bk-2.json": "2\n",
                          "puzzles/x/1970/x-1.json": "x1\n", "puzzles/x/1970/x-2.json": "x2\n"})
passes("new clues-only files and puzzles pass", push())
commit("Promote two books", {"puzzles/bk/bk-1.json": "1 hinted\n", "puzzles/bk/bk-2.json": "2 hinted\n"},
       drop=["clues_only/bk/bk-1.json", "clues_only/bk/bk-2.json"])
passes("a promotion removing recently added clues-only files passes", push())
commit("Re-date two", {"puzzles/x/1971/x-1.json": "x1\n", "puzzles/x/1971/x-2.json": "x2\n"},
       drop=["puzzles/x/1970/x-1.json", "puzzles/x/1970/x-2.json"])
passes("recently added puzzles moved to another year pass", push())

sys.exit(1 if fails else 0)
