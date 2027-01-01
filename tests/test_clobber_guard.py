#!/usr/bin/env python3
# CI says when a pushed commit put files back to an older version; ordinary commits pass.
#
#     python3 tests/test_clobber_guard.py
#
# Rebuilds b5f290e9f9e (2026-12-23) in a scratch repo: a tree behind master does
# `git reset --soft origin/master` and commits its old index. tools/clobber_guard.py
# over that push must exit red naming the files, and the commands it prints must
# restore them and leave the real change. Then the ordinary commits: a redo of one
# puzzle, ledgers and .blog pages going back, `git revert`, a promotion, a move.
# And where the history is too short to judge, it says so.
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import clobber_guard as G
from _check import detailed_below as check, fails

tmp = tempfile.mkdtemp()
os.environ.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")

def run(*a):
    return subprocess.run(a, capture_output=True, text=True)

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

def guard(*a):
    return run(sys.executable, f"{ROOT}/tools/clobber_guard.py", *a)

def passes(name, before):
    r = guard(before, "HEAD")
    check(name, r.returncode == 0, r.stdout + r.stderr)

git("init", "-q", "--bare", f"{tmp}/origin.git")
git("--git-dir", f"{tmp}/origin.git", "symbolic-ref", "HEAD", "refs/heads/master")
git("--git-dir", f"{tmp}/origin.git", "config", "uploadpack.allowFilter", "true")      # as GitHub does
git("clone", "-q", f"{tmp}/origin.git", f"{tmp}/work")
os.chdir(f"{tmp}/work")
git("symbolic-ref", "HEAD", "refs/heads/master")
os.makedirs("tools")
# Stands in for the push the printed commands end with.
open("tools/push_checked.sh", "w").write("#!/bin/sh\ngit push -q origin HEAD:master\n")
os.chmod("tools/push_checked.sh", 0o755)
commit("seed", {"code/a.py": "a0\n", "code/own.py": "1\n2\n3\n4\n5\n",
                "puzzles/p0.json": "clues\n", "puzzles/p1.json": "clues\n",
                "puzzles/p0.blog": "old page\n", "tools/data/ledger.json": "[]\n"})
base = git("rev-parse", "HEAD")

# Master moves on: code, two annotations, a new puzzle.
commit("fix a", {"code/a.py": "a1\n"})
commit("Annotate 2 puzzles", {"puzzles/p0.json": "annotated\n", "puzzles/p1.json": "annotated\n",
                              "puzzles/p0.blog": "new page\n", "tools/data/ledger.json": "[1]\n"})
commit("File p9", {"puzzles/p9.json": "clues\n"})
git("push", "-q", "origin", "HEAD:master")
tip = git("rev-parse", "HEAD")
passes("ordinary commits pass", base)

# A tree still at `base` edits its own file, then reset --soft onto the new master, and pushes.
git("checkout", "-q", "-B", "stale", base)
open("code/own.py", "w").write("1\n2\nmine\n4\n5\n")
git("add", "code/own.py")
git("reset", "-q", "--soft", tip)
git("commit", "-q", "-m", "my small change")
git("push", "-q", "origin", "HEAD:master")
stale = git("rev-parse", "HEAD")

r = guard(tip, stale)
check("the stale commit is red", r.returncode == G.RED, r.stdout + r.stderr)
check("it names the commit, the files and what each undoes", stale[:11] in r.stdout and "code/a.py" in r.stdout
      and "puzzles/p9.json" in r.stdout and "fix a" in r.stdout, r.stdout)
check("ledgers and .blog pages are not counted", "ledger.json" not in r.stdout and "p0.blog" not in r.stdout, r.stdout)
check("it restored nothing itself", git("rev-parse", "HEAD") == stale and not git("status", "--porcelain", "code"))

# The same through --fetch, the form CI runs, and over a range that holds the reverted commits too.
r = guard("--fetch", f"file://{tmp}/origin.git", tip, stale)
check("--fetch is red too", r.returncode == G.RED and "code/a.py" in r.stdout, r.stdout + r.stderr)
r = guard(base, stale)
check("so is a range that holds what was undone", r.returncode == G.RED, r.stdout + r.stderr)

# The restore, as printed.
r = guard(tip, stale)
steps = [s for s in re.findall(r"^    (git [^#\n]*|tools/push_checked\.sh)", r.stdout, re.M)
         if "sparse-checkout" not in s]      # for a sparse tree, which this is not
done = run("bash", "-ec", "\n".join(steps))
check("the printed commands run", done.returncode == 0 and len(steps) == 4, done.stderr + str(steps))
git("fetch", "-q", "origin", "master")
check("they restore everything but the real change", git("diff", "--name-only", tip, "origin/master").split()
      == ["code/own.py", "puzzles/p0.blog", "tools/data/ledger.json"], git("diff", "--stat", tip, "origin/master"))
passes("and the restoring commit passes", stale)

# Ordinary commits.
at = git("rev-parse", "HEAD")
commit("Redo p0", {"puzzles/p0.json": "clues\n"})
passes("one puzzle back to its bare clues passes", at)
at = git("rev-parse", "HEAD")
commit("Ledger as before", {"tools/data/ledger.json": "[1]\n"})
passes("a ledger going back passes", at)
at = git("rev-parse", "HEAD")
commit("a change", {"code/a.py": "a2\n"})
git("revert", "--no-edit", "HEAD")
passes("git revert passes", at)
at = git("rev-parse", "HEAD")
commit("a2 again", {"code/a.py": "a2\n"})
r = guard(at, "HEAD")
check("an unannounced return to old bytes is red", r.returncode == G.RED, r.stdout)
git("commit", "-q", "--amend", "-m", "Restore a2")
passes("a subject starting Restore passes", at)
at = git("rev-parse", "HEAD")
commit("Two puzzles at once", {"puzzles/p1.json": "clues\n"}, drop=["puzzles/p9.json"])
r = guard(at, "HEAD")
check("two puzzles put back are red (one of them a filed one deleted)", r.returncode == G.RED, r.stdout)
at = git("rev-parse", "HEAD")
commit("hold two books", {"clues_only/bk/bk-1.json": "1\n", "clues_only/bk/bk-2.json": "2\n",
                          "puzzles/x/1970/x-1.json": "x1\n", "puzzles/x/1970/x-2.json": "x2\n"})
commit("Promote two books", {"puzzles/bk/bk-1.json": "1 hinted\n", "puzzles/bk/bk-2.json": "2 hinted\n"},
       drop=["clues_only/bk/bk-1.json", "clues_only/bk/bk-2.json"])
passes("a promotion removing recently added clues-only files passes", at)
at = git("rev-parse", "HEAD")
commit("Re-date two", {"puzzles/x/1971/x-1.json": "x1\n", "puzzles/x/1971/x-2.json": "x2\n"},
       drop=["puzzles/x/1970/x-1.json", "puzzles/x/1970/x-2.json"])
passes("recently added puzzles moved to another year pass", at)

# A file a recent commit added: renamed with edits it passes (9086ade84f1), deleted it is red.
body = "".join(f"line {i} of a fix\n" for i in range(20))
commit("add a fix", {"code/20261231_fix.py": body, "code/helper.py": "helper\n" * 9})
git("push", "-q", "-f", "origin", "HEAD:master")
at = git("rev-parse", "HEAD")
commit("Rename the fix", {"code/20261223_fix.py": body.replace("line 3 ", "row 3 ")}, drop=["code/20261231_fix.py"])
git("push", "-q", "origin", "HEAD:master")
passes("a recently added file renamed with edits passes", at)
r = guard("--fetch", f"file://{tmp}/origin.git", at, git("rev-parse", "HEAD"))
check("also through --fetch, which has to ask for the blobs", r.returncode == 0, r.stdout + r.stderr)
at = git("rev-parse", "HEAD")
commit("Tidy", {"code/note.py": "nothing like it\n"}, drop=["code/helper.py"])
r = guard(at, "HEAD")
check("a plain deletion of a recently added file is red", r.returncode == G.RED and "code/helper.py" in r.stdout,
      r.stdout + r.stderr)
commit("an ordinary last commit", {"code/note.py": "still nothing like it\n"})      # judged again below

# A branch merges master and is pushed to master: the old tip is the merge's second parent (b45b6b84a0e).
fork = git("rev-parse", "HEAD")
commit("master work", {"code/m.py": "m1\n"})
commit("master work again", {"code/m.py": "m2\n", "code/n.py": "n1\n"})
old_tip = git("rev-parse", "HEAD")
git("checkout", "-q", "-B", "side", fork)
commit("side work", {"code/side.py": "s\n"})
git("merge", "-q", "--no-edit", old_tip)
merged = git("rev-parse", "HEAD")
commit("after the merge", {"code/side.py": "s2\n"})
passes("a push whose old tip is a second parent is judged, and passes", old_tip)
git("push", "-q", "-f", "origin", "HEAD:master")
r = guard("--fetch", f"file://{tmp}/origin.git", old_tip, git("rev-parse", "HEAD"))
check("also through --fetch", r.returncode == 0, r.stdout + r.stderr)
# The same merge, resolved by keeping the branch's old files: what master had done is rolled back.
git("checkout", "-q", "-B", "bad", merged + "^1")
git("merge", "-q", "--no-commit", "--no-ff", "-s", "ours", old_tip)
git("commit", "-q", "-m", "Merge master")
bad = git("rev-parse", "HEAD")
r = guard(old_tip, bad)
check("a merge that drops what master had is red", r.returncode == G.RED and "code/m.py" in r.stdout
      and f"git checkout {old_tip[:11]} -- code/m.py" in r.stdout, r.stdout + r.stderr)
git("checkout", "-q", "-B", "elsewhere", fork)
unmerged = commit("never merged", {"code/u.py": "u\n"})
r = guard(unmerged, merged)
check("a start that is no ancestor is not judged", r.returncode == G.BLIND, r.stdout + r.stderr)
git("checkout", "-q", "-B", "master", merged)

# Too short a history is said, not passed.
git("push", "-q", "-f", "origin", "HEAD:master")
git("clone", "-q", "--depth=2", f"file://{tmp}/origin.git", f"{tmp}/shallow")
os.chdir(f"{tmp}/shallow")
r = guard("HEAD~1", "HEAD")
check("a shallow clone too short to judge says so", r.returncode == G.BLIND and "cannot see" in r.stdout, r.stdout)
r = guard(base, "HEAD")
check("so does a start that is not there", r.returncode == G.BLIND, r.stdout)
r = guard("0" * 40, "HEAD")
check("and the zero id", r.returncode == G.BLIND, r.stdout)
G.WINDOW, G.DEPTHS = 3, (2, 9)
said = io.StringIO()
with contextlib.redirect_stdout(said):
    rc = G.main(["", "--fetch", f"file://{tmp}/origin.git", git("rev-parse", "HEAD~1"), git("rev-parse", "HEAD")])
check("--fetch deepens until the window is there", rc == 0, said.getvalue())
G.DEPTHS = (2, 3)
with contextlib.redirect_stdout(said):
    rc = G.main(["", "--fetch", f"file://{tmp}/origin.git", git("rev-parse", "HEAD~1"), git("rev-parse", "HEAD")])
check("and says so when the deepest fetch is not enough", rc == G.BLIND, said.getvalue())

# A commit titled "File <id>" holds that puzzle.
os.chdir(f"{tmp}/work")      # the cases above end in the shallow clone
git("checkout", "-q", "master")
before = git("rev-parse", "HEAD")
commit("File times-7: the burn", {"puzzles/times/2000/times-7.json": "clues\n"})
commit("File times-9's kept answers", {"code/k.py": "k\n"})
passes("a filed puzzle, and a title that files none", before)
before = git("rev-parse", "HEAD")
commit("File times-11", {"clues_only/times/times-11.json": "clues\n"})
passes("a puzzle filed clues-only", before)
before = git("rev-parse", "HEAD")
commit("File times-8", {"clues_only/times-8.json": "clues\n"})
r = guard(before, "HEAD")
check("a File commit without its puzzle is red", r.returncode == G.RED and '"File times-8"' in r.stdout, r.stdout + r.stderr)
commit("add the file", {"puzzles/times/2000/times-8.json": "clues\n"})
passes("unless a later commit of the push adds it", before)

for name in ("check.yml", "tests.yml"):
    check(f"{name} runs it", "clobber_guard.py --fetch" in open(f"{ROOT}/.github/workflows/{name}").read())

shutil.rmtree(tmp, ignore_errors=True)
sys.exit(1 if fails else 0)
