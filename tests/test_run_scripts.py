#!/usr/bin/env python3
# Does tools/run_scripts.py start the scripts that read the index only once it is built, and as soon as it is?
#
#     python3 tests/test_run_scripts.py
#
# In a made-up repo of a few one-line scripts, whose "index" is a file a slow build command writes: a script that reads
# it starts after the build and before the scripts that do not are through; one that needed it and was not listed runs
# again; a script that fails, a failed build, a dirty tree and a script that never ran each fail the run.
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from _check import detailed_below as check, fails

REPO = Path(__file__).resolve().parent.parent


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "repo"
        (root / "tools").mkdir(parents=True)
        (root / "tests").mkdir()
        for name in ("run_scripts.py", "part_checkout.py", "gitio.py"):
            shutil.copy(REPO / "tools" / name, root / "tools")
        (root / ".gitignore").write_text("built\norder\n")
        (root / "index.html").write_text("page")
        say = 'echo "$(basename "$0" .sh) ${CT_INDEX_BUILDING:-0}" >> order\n'
        for name, body in {
                "quick": say, **{f"nice{i}": "nice >> order\n" for i in (1, 2, 3)}, "slow": say + "sleep 4\n", "last": say, "reads": say + "test -f built\n",
                "unlisted": say + "test -f built\n", "bad": say + "echo 'FAIL: by design'; exit 3\n",
                "litters": say + "touch litter\n", "restamps": say + "echo x >> index.html\n",
                "build": "sleep 1; echo stamped > index.html; touch built; echo built >> order\n",
                "nobuild": "echo 'Error: no index'; exit 2\n"}.items():
            (root / "tests" / f"{name}.sh").write_text(body)
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run([*git, "init", "-q", "."], cwd=root, check=True)
        subprocess.run([*git, "add", "."], cwd=root, check=True)
        subprocess.run([*git, "commit", "-qm", "x"], cwd=root, check=True)

        def go(early, late=None, build="build", jobs=2):
            """(exit status, output, the order things ran in)."""
            subprocess.run(["git", "checkout", "-q", "."], cwd=root, check=True)
            for name in ("built", "order", "litter"):
                (root / name).unlink(missing_ok=True)
            more = []
            if late is not None:
                (Path(tmp) / "late").write_text("".join(f"tests/{n}.sh\n" for n in late))
                more = ["--late", str(Path(tmp) / "late"), "--build", f"bash tests/{build}.sh"]
            env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_ACTIONS", "CT_INDEX_BUILDING")}
            r = subprocess.run([sys.executable, "tools/run_scripts.py", "--jobs", str(jobs), *more], cwd=root, env=env,
                               input="".join(f"tests/{n}.sh\n" for n in early), text=True, capture_output=True)
            order = (root / "order").read_text().split("\n")[:-1] if (root / "order").exists() else []
            return r.returncode, r.stdout + r.stderr, order

        rc, out, order = go(["quick", "bad"])
        check("without an index, a failing script fails the run and is named with why",
              rc == 1 and "  - tests/bad.sh\n      FAIL: by design" in out and len(order) == 2, out)
        rc, out, order = go(["slow", "last"], ["reads"], jobs=2)
        check("a listed script starts once the index is built, ahead of the ones that do not read it",
              rc == 0 and order == ["slow 1", "built", "reads 0", "last 0"], f"{order}\n{out}")
        rc, out, order = go(["unlisted"], [])
        check("a script that needed the index and was not listed runs again after it, and is named",
              rc == 0 and order == ["unlisted 1", "built", "unlisted 0"]
              and "tests/unlisted.sh failed without the index and passes with it" in out, f"{order}\n{out}")
        rc, out, order = go(["nice1", "nice2"], ["nice3"], jobs=1)
        base = int(subprocess.run(["nice"], capture_output=True, text=True).stdout)
        check("the first script of each list keeps its share of the cores, the others step back",
              rc == 0 and sorted(order) == sorted([str(base), str(base), str(base + 5), "built"]), f"{order}\n{out}")
        rc, out, order = go(["bad"], [])
        check("one that fails both times fails the run", rc == 1 and order == ["bad 1", "built", "bad 0"], f"{order}\n{out}")
        rc, out, order = go(["quick"], ["reads"], build="nobuild")
        check("a failed build fails the run, says why, and starts nothing that reads the index",
              rc == 1 and "(the index build)" in out and "Error: no index" in out and order[0].startswith("quick")
              and not any(x.startswith("reads") for x in order), f"{order}\n{out}")
        (root / "tools" / "reindex.js").write_text("exports.checked = () => { throw new Error('reads as stale: by design'); };")
        subprocess.run([*git, "add", "."], cwd=root, check=True)
        rc, out, order = go(["quick"], ["reads"])
        check("an index that reads as stale once built fails the run, and nothing builds it again",
              rc == 1 and "Error: reads as stale: by design" in out and not any(x.startswith("reads") for x in order), f"{order}\n{out}")
        (root / "tools" / "reindex.js").write_text("exports.checked = () => ({});")
        subprocess.run([*git, "add", "."], cwd=root, check=True)
        rc, out, _ = go(["litters"], [])
        check("a script that leaves a file behind fails the run", rc == 1 and "left the working tree dirty" in out, out)
        rc, out, _ = go([], ["restamps"])
        check("a script that edits the page the build stamped fails the run", rc == 1 and "changed index.html" in out, out)
        rc, out, _ = go([], ["reads"])
        check("the build's own stamp on the page does not", rc == 0, out)
        (root / "tests" / "odd.rb").write_text("")
        subprocess.run([*git, "add", "."], cwd=root, check=True)
        r = subprocess.run([sys.executable, "tools/run_scripts.py"], cwd=root, input="tests/odd.rb\n", text=True,
                           capture_output=True)
        check("a script that could not be started fails the run", r.returncode == 1 and "never ran" in r.stdout,
              r.stdout + r.stderr)
        r = subprocess.run([sys.executable, "tools/run_scripts.py"], cwd=root, input="", text=True, capture_output=True)
        check("no scripts at all fails the run", r.returncode != 0, r.stdout + r.stderr)
    if fails:
        sys.exit(f"{len(fails)} failed")
    print("ok")


if __name__ == "__main__":
    main()
