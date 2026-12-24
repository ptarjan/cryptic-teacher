#!/usr/bin/env python3
# tools/pending_clears.py: a pending line runs only when both test workflows succeeded on one
# commit holding its fix and the burn tree has it; it never loses a line or clears twice.
#
#     python3 tests/test_pending_clears.py
import _path  # puts tools/ on sys.path
import contextlib, io, json, os, subprocess, tempfile
from pathlib import Path
import pending_clears

fails = 0
def check(name, ok, got=""):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f"\n    got: {got}"))
    fails += not ok

def git(d, *args):
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    return subprocess.run(["git", "-C", str(d), *args], capture_output=True, text=True,
                          check=True, env=env).stdout.strip()

tmp = tempfile.TemporaryDirectory()
d = Path(tmp.name)
os.environ["HOME"] = str(d)   # json_merge.locked keeps its lock files under HOME

repo, burn = d / "repo", d / "burn"
git(d, "init", "-q", str(repo))
shas = []
for n in range(3):
    git(repo, "commit", "-qm", str(n), "--allow-empty")
    shas.append(git(repo, "rev-parse", "HEAD"))
old, fix, tip = shas
git(d, "clone", "-q", str(repo), str(burn))

# A gh that answers each workflow from runs.json, as `run list --json` would.
(d / "bin").mkdir()
(d / "bin" / "gh").write_text(
    "#!/usr/bin/env python3\nimport json, sys\n"
    f"runs = json.load(open({str(d / 'runs.json')!r}))\n"
    "print(json.dumps(runs[sys.argv[sys.argv.index('--workflow') + 1]]))\n")
(d / "bin" / "gh").chmod(0o755)
os.environ["PATH"] = f"{d / 'bin'}{os.pathsep}{os.environ['PATH']}"

def run_of(sha, conclusion="success", event="push"):
    return {"headSha": sha, "event": event, "conclusion": conclusion}

def ci(fast, full):
    (d / "runs.json").write_text(json.dumps({"fast-tests.yml": fast, "tests.yml": full}))

pending, ledger = d / "pending.txt", d / "ledger.json"

def reset(text, hold=()):
    pending.write_text(text)
    row = {"puzzle": "x", "reason": "r"}
    table = {i: dict(row, **({"hold": True} if i in hold else {})) for i in ("aa-1", "aa-2", "aa-3")}
    ledger.write_text(json.dumps({"annotate": table, "solve": {"aa-1": row, "aa-4": row}}))

def held():
    return sorted(json.loads(ledger.read_text())["annotate"])

def left():
    return [x.split() for x in pending.read_text().splitlines() if x.strip()]

def go(*extra):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = pending_clears.main(["--pending", str(pending), "--burn-tree", str(burn),
                                    "--ledger", str(ledger), "--repo", str(repo), *extra])
    return code, out.getvalue()

LINE = f"{fix[:10]} aa-1 aa-2\n"
BOTH = ([run_of(tip)], [run_of(tip)])

def untouched(name, fast, full, say):
    reset(LINE)
    ci(fast, full)
    code, out = go()
    check(name, code == 0 and say in out and pending.read_text() == LINE and len(held()) == 3, out)

untouched("a burn-only green proves nothing", [], [], '"Run the fast test scripts" or "Run the test scripts"')
untouched("a cancelled run proves nothing", [run_of(tip)], [run_of(tip, "cancelled")], '"Run the test scripts"')
untouched("one workflow is not enough", [], [run_of(tip)], '"Run the fast test scripts"')
untouched("a pull request's run proves nothing", [run_of(tip, event="pull_request")], [run_of(tip)], "waiting")
untouched("a green before the fix proves nothing", [run_of(old)], [run_of(old)], "waiting")
untouched("greens on two commits prove nothing", [run_of(fix)], [run_of(tip)], "on one commit")

git(burn, "checkout", "-q", old)
untouched("a sha not in the burn tree waits", *BOTH, "burn tree does not have it")
git(burn, "checkout", "-q", tip)

ci(*BOTH)
reset(LINE + f"{fix} aa-3 aa-4\n", hold=("aa-3",))
code, out = go("--dry-run")
check("a dry run writes nothing", code == 0 and "would clear" in out and len(held()) == 3 and len(left()) == 2, out)
code, out = go()
check("ready lines are cleared, held rows too", code == 0 and held() == [] and left() == [], out)
check("a held row and a missing one are named", "aa-3: cleared (was held)" in out
      and "aa-4: cleared (no annotate row, its solve row is left)" in out, out)
check("solve rows are not freed", sorted(json.loads(ledger.read_text())["solve"]) == ["aa-1", "aa-4"])
code, out = go()
check("a second run does nothing", code == 0 and "nothing pending" in out, out)

real = pending_clears.clear

reset(LINE)
pending_clears.clear = lambda led, pid: pid != "aa-1" and real(led, pid)
code, out = go()
check("a failed clear keeps its id on its line", code == 1 and left() == [[fix[:10], "aa-1"]]
      and held() == ["aa-1", "aa-3"], out)

LATE = f"{tip[:10]} aa-3\n"
def appending(led, pid):
    if pid == "aa-1":
        with open(pending, "a") as f:
            f.write(LATE)
    return real(led, pid)
reset(LINE)
pending_clears.clear = appending
code, out = go()
check("a line appended during the run survives", code == 0 and left() == [LATE.split()] and held() == ["aa-3"],
      pending.read_text() + out)
pending_clears.clear = real

reset(f"{fix} --all\n")
code, out = go()
check("an option is never taken for an id", len(held()) == 3 and left() == [[fix, "--all"]], out)

reset(LINE)
ledger.unlink()
code, out = go()
check("a missing ledger keeps every line", code == 2 and pending.read_text() == LINE, out)

reset(LINE)
(d / "runs.json").write_text("not json")
code, out = go()
check("a failed run lookup keeps every line", code == 1 and pending.read_text() == LINE, out)

tmp.cleanup()
raise SystemExit(1 if fails else 0)
