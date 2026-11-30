#!/usr/bin/env python3
"""Run test scripts side by side on this runner's cores, each in a scratch TMPDIR.

    printf '%s\n' tests/test_a.py tests/test_b.sh ... | python3 tools/run_scripts.py [--jobs N] [--probe OUT]

The fast tier of tests.yml: scripts that run on fixtures alone, in a checkout
that has no puzzle corpus. They are independent of each other (each writes only
inside its own TMPDIR, which is a directory of its own here), so N of them run
at once; the corpus tier's serial loop is the opposite and stays in the
workflow. Each script's output is printed as one `::group::` when it ends, with
its seconds, so a failure's log is whole and the slow scripts are visible. The
exit status is 1 when any failed, with each named on a FAILED line, and the
tree is checked once at the end: a script that left a tracked or untracked file
behind fails the run, as the corpus tier's per-script check does.

--probe OUT is for finding scripts that could join the tier: nothing fails the
run, and OUT gets the scripts that passed, one per line. A script that fails
here needs something this checkout lacks (the corpus, the index, the pages).
"""
import argparse
import concurrent.futures
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNNERS = {".sh": ["bash"], ".py": ["python3", "-u"], ".js": ["node"]}
TIMEOUT_SECONDS = 600


def run(item):
    """(item, exit status, seconds, output) for one script."""
    script = item.split(" ")[0]
    cmd = RUNNERS[Path(script).suffix] + [script]
    env = dict(os.environ)
    if " " in item:
        env["CI_SLICE"] = item.split(" ", 1)[1]
    began = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="fast-") as scratch:
        env["TMPDIR"] = scratch
        try:
            done = subprocess.run(cmd, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                                  text=True, errors="replace", timeout=TIMEOUT_SECONDS)
            status, out = done.returncode, done.stdout + done.stderr
        except subprocess.TimeoutExpired as err:
            status = 124
            out = f"timed out after {TIMEOUT_SECONDS}s\n{(err.stdout or b'').decode(errors='replace')}"
    return item, status, time.monotonic() - began, out


def tree_state():
    """git status, less the placeholder this runner puts where the corpus would be."""
    out = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout
    return "".join(line + "\n" for line in out.splitlines() if line != "?? puzzles")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--probe", metavar="OUT")
    args = ap.parse_args()
    items = [line.strip() for line in sys.stdin if line.strip()]
    if not items:
        sys.exit("run_scripts: no scripts on stdin: a job that runs nothing would pass for nothing")
    corpus = ROOT / "puzzles"
    # Where the corpus would be there is a file, so a script that wants a
    # puzzles/ directory (reads it, or makes one) fails in its own log, by its
    # own name, instead of finding an empty directory a neighbour made and
    # reading no puzzles. It is removed before the tree is checked.
    placeholder = not corpus.exists()
    if placeholder:
        corpus.write_text("no puzzle corpus in this checkout (the fast test tier)\n", encoding="utf-8")
    before = tree_state()
    failed, passed = [], []
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            for item, status, secs, out in pool.map(run, items):
                print(f"::group::{item} ({secs:.0f}s, exit {status})")
                print(out.rstrip()[-20000:])
                print("::endgroup::", flush=True)
                (passed if status == 0 else failed).append(item)
    finally:
        if placeholder and corpus.is_file():
            corpus.unlink()
    if args.probe:
        Path(args.probe).write_text("".join(f"{i}\n" for i in passed), encoding="utf-8")
        print(f"probe: {len(passed)} script(s) pass without the corpus, {len(failed)} need it:")
        for item in failed:
            print(f"  needs: {item}")
        return 0
    after = tree_state()
    if after != before:
        print("the scripts left the working tree changed:")
        print(after)
        failed.append("(a script left the working tree dirty)")
    if failed:
        print(f"FAILED: {len(failed)}")
        for item in failed:
            print(f"  - {item}")
        return 1
    print(f"{len(items)} script(s) passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
