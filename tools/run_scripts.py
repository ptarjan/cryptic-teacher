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
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNNERS = {".sh": ["bash"], ".py": ["python3", "-u"], ".js": ["node"]}
TIMEOUT_SECONDS = 600
RUNNING, RUNNING_LOCK = set(), threading.Lock()


def run(item):
    """(item, exit status, seconds, output) for one script."""
    script = item.split(" ")[0]
    cmd = RUNNERS[Path(script).suffix] + [script]
    env = dict(os.environ)
    if " " in item:
        env["CI_SLICE"] = item.split(" ", 1)[1]
    began = time.monotonic()
    with RUNNING_LOCK:
        RUNNING.add(script)
    with tempfile.TemporaryDirectory(prefix="fast-") as scratch:
        env["TMPDIR"] = scratch
        try:
            done = subprocess.run(cmd, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                                  text=True, errors="replace", timeout=TIMEOUT_SECONDS)
            status, out = done.returncode, done.stdout + done.stderr
        except subprocess.TimeoutExpired as err:
            status = 124
            out = f"timed out after {TIMEOUT_SECONDS}s\n{(err.stdout or b'').decode(errors='replace')}"
    with RUNNING_LOCK:
        RUNNING.discard(script)
    return item, status, time.monotonic() - began, out


#: A line of a failed script's output that names what failed.
FAIL_LINE = re.compile(r"^\s*(?:FAIL(?!S \d|ED: \d)|not ok\b|✗|##\[error\]|\w*(?:Error|Exception)\b)", re.M)


def why_failed(out, most=15):
    """The lines that say why a script failed, for the summary at the log's end: its FAIL lines
    and the exceptions that ended it, else its last lines."""
    lines = out.rstrip().splitlines()
    hits = [x for x in lines if FAIL_LINE.match(x)] or lines[-5:]
    more = [f"... and {len(hits) - most} more"] if len(hits) > most else []
    return [x.strip()[:400] for x in hits[:most]] + more


def annotate(item, lines):
    """Name a failed script and why on the run's page (an ::error annotation, at most ten a step): the
    log needs a GitHub login to read, an annotation does not."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    text = "\n".join([item, *lines]).replace("%", "%25").replace("\r", "").replace("\n", "%0A")
    print(f"::error::{text}")


def tree_state(early=False):
    # While the index builds beside the scripts, index.html (the one tracked file the build
    # restamps) changes under them; everything else the build writes is ignored by git.
    cmd = ["git", "status", "--porcelain"] + (["--", ".", ":!index.html"] if early else [])
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True).stdout


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--probe", metavar="OUT")
    # tests.yml's corpus tier builds the index beside the scripts that do not read it
    # (tests/needs_index.txt lists the ones that do). --early FILE is that first pass: a
    # failing script is not a verdict, it is listed in FILE to run again once the index is
    # built (a script that really fails fails the second time too).
    # --rerun FILE is the second pass's side of it: a script from that list that passes now
    # but failed early needs the index and is not in tests/needs_index.txt.
    ap.add_argument("--early", metavar="FILE")
    ap.add_argument("--rerun", metavar="FILE")
    args = ap.parse_args()
    if args.early:
        os.environ["CT_INDEX_BUILDING"] = "1"  # tools/reindex.js: fail, never start a second build
    items = [line.strip() for line in sys.stdin if line.strip()]
    rerun = set(Path(args.rerun).read_text(encoding="utf-8").split("\n")) - {""} if args.rerun else set()
    if args.early and not items:
        Path(args.early).write_text("", encoding="utf-8")
        return 0
    if not items:
        sys.exit("run_scripts: no scripts on stdin: a job that runs nothing would pass for nothing")
    corpus = ROOT / "puzzles"
    had_corpus = corpus.exists()
    before = tree_state(bool(args.early))
    failed, passed, why = [], [], {}
    # A script that makes a puzzles/ directory in a checkout that has none lets
    # every script after it read an empty corpus and pass. Which one did it
    # is not knowable from the directory, so a watcher notes who was running
    # when it first appeared.
    stop, seen = threading.Event(), []

    def watch():
        while not stop.is_set():
            if not had_corpus and corpus.exists() and not seen:
                with RUNNING_LOCK:
                    seen.extend(sorted(RUNNING))
            stop.wait(0.02)

    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for item, status, secs, out in pool.map(run, items):
            note = ", failed before the index: run again after it" if args.early and status else ""
            print(f"::group::{item} ({secs:.0f}s, exit {status}{note})")
            print(out.rstrip()[-20000:])
            print("::endgroup::", flush=True)
            (passed if status == 0 else failed).append(item)
            if status == 0 and item in rerun:
                print(f"::warning::{item} failed without the index and passes with it: list it in tests/needs_index.txt")
            if status:
                why[item] = why_failed(out)
    stop.set()
    if not args.probe and not had_corpus and corpus.exists():
        print("puzzles/ appeared in a checkout that has none, so later scripts read an empty corpus. "
              f"Running when it appeared: {', '.join(seen) or 'unknown'}")
        failed.append(f"(puzzles/ was created by one of: {', '.join(seen) or 'unknown'})")
    if args.probe:
        Path(args.probe).write_text("".join(f"{i}\n" for i in passed), encoding="utf-8")
        print(f"probe: {len(passed)} script(s) pass without the corpus, {len(failed)} need it:")
        for item in failed:
            print(f"  needs: {item}")
        return 0
    if args.early:
        Path(args.early).write_text("".join(f"{i}\n" for i in failed if not i.startswith("(")), encoding="utf-8")
        failed = [i for i in failed if i.startswith("(")]
        print("failures above are run again after the index is built")
    after = tree_state(bool(args.early))
    if after != before:
        print("the scripts left the working tree changed:")
        print(after)
        failed.append("(a script left the working tree dirty)")
    if failed:
        print(f"FAILED: {len(failed)}")
        for item in failed:
            print(f"  - {item}")
            for line in why.get(item, ()):
                print(f"      {line}")
            annotate(item, why.get(item, ()))
        return 1
    print(f"{len(items)} script(s) passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
