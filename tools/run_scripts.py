#!/usr/bin/env python3
"""Run test scripts side by side on this runner's cores, each in a scratch TMPDIR.

    printf '%s\n' tests/test_a.py tests/test_b.sh ... | python3 tools/run_scripts.py [--jobs N] [--probe OUT]

The fast tier of tests.yml: scripts that run on fixtures alone, in a checkout
that has no puzzle corpus. They are independent of each other (each writes only
inside its own TMPDIR, which is a directory of its own here), so N of them run
at once; the corpus tier's serial loop is the opposite and stays in the
workflow. (tests.yml's corpus tier runs here too, with --late and --build below.)
Each script's output is printed as one `::group::` when it ends, with
its seconds and CPU seconds, so a failure's log is whole and the slow scripts are visible. The
exit status is 1 when any failed, with each named on a FAILED line, and the
tree is checked once at the end: a script that left a tracked or untracked file
behind fails the run, as the corpus tier's per-script check does.

--probe OUT is for finding scripts that could join the tier: nothing fails the
run, and OUT gets the scripts that passed, one per line. A script that fails
here needs something this checkout lacks (the corpus, the index, the pages).

--light FILE is for the fast tier's checkout, which has only the puzzles FILE (tests/light_puzzles.txt) names. A sweep
of the corpus would pass on those few, so a script that lists a folder of them fails the run. FILE's `lists:` lines
name the scripts that may; they run in a copy of the checkout, so that the folders the others are watched by are not theirs.
"""
import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import part_checkout

ROOT = Path(__file__).resolve().parent.parent
RUNNERS = {".sh": ["bash"], ".py": ["python3", "-u"], ".js": ["node"]}
TIMEOUT_SECONDS = 600
RUNNING, RUNNING_LOCK = set(), threading.Lock()
#: Called with the lock held as each script ends, while RUNNING still has it: main() takes in what was opened till then.
ENDING = []


# How far a shard's other scripts step back for its heaviest, which sets when it ends, and for the
# index build: six at a time on four cores, the heaviest took half as long again as alone.
STEP_BACK = 5


class Counted(subprocess.Popen):
    """A child whose CPU seconds, with those of every process it waited for, are kept when it is reaped (`cpu`)."""
    cpu = 0.0

    def _try_wait(self, wait_flags):
        try:
            pid, status, use = os.wait4(self.pid, wait_flags)
        except ChildProcessError:
            return self.pid, 0
        if pid == self.pid:
            self.cpu = use.ru_utime + use.ru_stime
        return pid, status


def run(item, building=False, lead=True, root=ROOT):
    """(item, exit status, seconds, output) for one script; `building` while the index is being built
    beside it, `lead` for one that keeps its full share of the cores, `root` the checkout it runs in."""
    script = item.split(" ")[0]
    cmd = RUNNERS[Path(script).suffix] + [script]
    env = dict(os.environ)
    if not lead:
        cmd = ["nice", "-n", str(STEP_BACK), *cmd]
    if " " in item:
        env["CI_SLICE"] = item.split(" ", 1)[1]
    if building:
        env["CT_INDEX_BUILDING"] = "1"  # tools/reindex.js: fail, never start a second build
    began = time.monotonic()
    with RUNNING_LOCK:
        RUNNING.add(item)
    with tempfile.TemporaryDirectory(prefix="fast-") as scratch:
        env["TMPDIR"] = scratch
        with Counted(cmd, cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                     stderr=subprocess.PIPE, text=True, errors="replace") as child:
            try:
                out, err = child.communicate(timeout=TIMEOUT_SECONDS)
                status, out = child.returncode, out + err
            except subprocess.TimeoutExpired as late:
                child.kill()
                status = 124
                out = f"timed out after {TIMEOUT_SECONDS}s\n{(late.stdout or b'').decode(errors='replace')}"
    with RUNNING_LOCK:
        for hear in ENDING:
            hear()
        RUNNING.discard(item)
    return item, status, time.monotonic() - began, child.cpu, out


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


def tree_state(building=False, root=ROOT):
    # While the index builds beside the scripts, index.html (the one tracked file the build
    # restamps) changes under them; everything else the build writes is ignored by git.
    cmd = ["git", "status", "--porcelain"] + (["--", ".", ":!index.html"] if building else [])
    return subprocess.run(cmd, cwd=root, capture_output=True, text=True).stdout


class Turns:
    """Which script a free worker runs next.

    `early` scripts do not read the index and run from the start. `late` ones wait for it, and go
    first once it is there. An early script that fails while the index is still being built has given
    no verdict (it may have needed it): it runs again after the build, and a script that really
    fails fails that time too. One worker's core is left to the build while it runs."""

    def __init__(self, early, late, build=None):
        self.early, self.late = list(early), list(late)
        self.lead = {*self.early[:1], *self.late[:1]}   # each list is heaviest first
        self.building, self.broken = build is not None, False
        self.log, self.page = "", None   # the build's output, and index.html as the build left it
        self.again = set()
        self.running = 0                 # scripts at work
        self.unsure = 0                  # of those, ones started before the build was done
        self.turn = threading.Condition()
        if build:
            threading.Thread(target=self._build, args=(build,), daemon=True).start()

    def _build(self, command):
        began = time.monotonic()
        try:
            done = subprocess.run(command, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, errors="replace")
            status, out = done.returncode, done.stdout
        except OSError as err:
            status, out = 127, str(err)
        if status == 0:
            try:
                os.environ.update(index_checked())
            except StaleIndex as err:
                status, out = 1, f"{out.rstrip()}\nError: {err}"
        with self.turn:
            self.log = f"::group::the index build ({time.monotonic() - began:.0f}s, exit {status})\n{out.rstrip()}\n::endgroup::"
            self.page = page_bytes()
            self.building, self.broken = False, status != 0
            self.turn.notify_all()

    def take(self, jobs):
        """(script, started while building), or None when there is nothing more to run."""
        with self.turn:
            while True:
                room = self.running < jobs - 1 or jobs == 1 or not self.building
                ready = self.late if not self.building and not self.broken and self.late else self.early
                if ready and room:
                    self.running += 1
                    self.unsure += self.building
                    return ready.pop(0), self.building
                if not self.building and not self.unsure and not ready:
                    return None
                self.turn.wait()

    def ended(self, item, building, status):
        """Whether that run was the script's verdict; if not, it runs again after the build."""
        with self.turn:
            self.running -= 1
            self.unsure -= building
            retry = bool(building and status and item not in self.again)
            if retry:
                self.again.add(item)
                self.late.append(item)
            self.turn.notify_all()
            return not retry


class StaleIndex(Exception):
    """The index just built does not read as current."""


def index_checked():
    """tools/reindex.js checked(): the index just built, asked once whether it is current, for every script after.
    One that is not fails the build: each script would build it again under the others, and the one-puzzle index of
    reindex.js scoped() replaced it while the browser tests read it (run 52250423415)."""
    if not (ROOT / "tools" / "reindex.js").is_file():
        return {}   # a test's made-up repo
    ask = "process.stdout.write(JSON.stringify(require('./tools/reindex.js').checked({ must: true })))"
    done = subprocess.run(["node", "-e", ask], cwd=ROOT, capture_output=True, text=True)
    if done.returncode:
        said = [x for x in done.stderr.splitlines() if x.startswith("Error: ")]
        raise StaleIndex(said[0].removeprefix("Error: ") if said else done.stderr.strip()[-500:])
    return json.loads(done.stdout)


def core_seconds():
    """(busy, idle, waiting on the disk) core-seconds of this machine since it started; None where /proc has no such file."""
    try:
        now = [int(x) / os.sysconf("SC_CLK_TCK") for x in Path("/proc/stat").read_text().split("\n", 1)[0].split()[1:9]]
    except OSError:
        return None
    return sum(now) - now[3] - now[4], now[3], now[4]


def page_bytes():
    page = ROOT / "index.html"
    return page.read_bytes() if page.exists() else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--probe", metavar="OUT")
    # tests.yml's corpus tier: --build COMMAND makes the index beside the scripts on stdin, which do
    # not read it; the ones in FILE (tests/needs_index.txt) start as soon as it is made.
    ap.add_argument("--late", metavar="FILE")
    ap.add_argument("--build", metavar="COMMAND")
    ap.add_argument("--light", metavar="FILE")
    args = ap.parse_args()
    if bool(args.late) != bool(args.build):
        ap.error("--late and --build go together")
    items = [line.strip() for line in sys.stdin if line.strip()]
    late = [x.strip() for x in Path(args.late).read_text(encoding="utf-8").splitlines() if x.strip()] if args.late else []
    if not items and not late:
        sys.exit("run_scripts: no scripts on stdin: a job that runs nothing would pass for nothing")
    corpus = ROOT / "puzzles"
    had_corpus = corpus.exists()
    before = tree_state(bool(args.build))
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
    # A checkout with some of the puzzles (tools/part_checkout.py): the others are names alone, and a script that opened
    # one read no puzzle, whatever it then said. The kernel's word is taken while the scripts run and as each ends, always
    # under the lock that RUNNING changes under, so that the one that did it is among those named.
    absent, trips = part_checkout.watch_light(ROOT) if args.light else part_checkout.watch(ROOT), {}
    may_list, roots, aside = set(), [ROOT], None
    if args.light:
        rows = Path(args.light).read_text(encoding="utf-8").splitlines()
        scripts = {row.removeprefix("lists: ") for row in rows if row.startswith("lists: ")}
        may_list = {item for item in items if item.split(" ")[0] in scripts}
    if may_list:
        aside = tempfile.TemporaryDirectory(prefix="light-")
        roots.append(Path(aside.name) / ROOT.name)
        # git may still be packing in the background: a pack it has not finished is gone before it can be copied
        shutil.copytree(ROOT, roots[1], symlinks=True, ignore=shutil.ignore_patterns("tmp_pack_*", "tmp_idx_*", "tmp_rev_*"))
        absent.opened()   # by the copying

    def hear():
        for folder in absent.opened():
            trips.setdefault(folder, set()).update(RUNNING - may_list)

    def listener():
        while not stop.is_set():
            if absent.waiting(0.1):
                with RUNNING_LOCK:
                    hear()

    ear = threading.Thread(target=listener, daemon=True)
    if absent:
        ENDING.append(hear)
        ear.start()
    turns, say = Turns(items, late, args.build and shlex.split(args.build)), threading.Lock()

    def work():
        while got := turns.take(args.jobs):
            item, building = got
            status = 1
            try:
                _, status, secs, cpu, out = run(item, building, item in turns.lead, roots[item in may_list])
            finally:  # the turn is given back even when the run itself raised (counted below as never run)
                verdict = turns.ended(item, building, status)
            with say:
                note = "" if verdict else ", failed before the index: run again after it"
                print(f"::group::{item} ({secs:.0f}s, exit {status}, cpu {cpu:.1f}s{note})")
                print(out.rstrip()[-20000:])
                print("::endgroup::", flush=True)
                if not verdict:
                    continue
                (passed if status == 0 else failed).append(item)
                if status == 0 and item in turns.again:
                    print(f"::warning::{item} failed without the index and passes with it: list it in tests/needs_index.txt")
                if status:
                    why[item] = why_failed(out)

    began, cores = time.monotonic(), core_seconds()
    workers = [threading.Thread(target=work) for _ in range(args.jobs)]
    for one in workers:
        one.start()
    for one in workers:
        one.join()
    print(f"({len(passed) + len(failed)} script(s) in {time.monotonic() - began:.0f}s, {args.jobs} at a time)")
    if cores:  # idle cores while scripts still wait their turn: they sleep, and --jobs is too low
        print("(core-seconds meanwhile: {:.0f} busy, {:.0f} idle, {:.0f} waiting on the disk)".format(
            *(b - a for a, b in zip(cores, core_seconds()))))
    lost = sorted({*items, *late} - {*passed, *failed} - ({*turns.late} if turns.broken else set()))
    failed += [f"{item} (never ran to an end: see the error above)" for item in lost]
    if args.build:
        print(turns.log)
        if turns.broken:
            failed.append("(the index build)")
            why["(the index build)"] = why_failed(turns.log) + [f"not run without it: {len(turns.late)} script(s)"]
        elif page_bytes() != turns.page:
            failed.append("(a script changed index.html after the index build)")
    stop.set()
    if absent:
        ear.join()
        hear()   # what a process that outlived its script did
        said = {}   # a sweep opens every folder: one line for all that the same scripts may have opened
        for folder, scripts in sorted(trips.items()):
            said.setdefault((", ".join(sorted(scripts)) or "unknown", None if args.light else folder), []).append(folder)
        for (scripts, _), folders in said.items():
            item = (f"({folders[0]}/ was listed{f', and {len(folders) - 1} more' * (len(folders) > 1)}: a sweep of the few puzzles that are here)"
                    if args.light else f"(a puzzle of {folders[0]}/ was opened and is not checked out)")
            failed.append(item)
            why[item] = [f"running then: {scripts}",
                         "a script that needs the corpus belongs in tests/corpus_tier.txt" if args.light else
                         f"say in {part_checkout.TABLE} what the script reads, or take its line out"]
        print(f"(absent puzzles are watched: {len(absent.folders)} folders, {len(trips)} opened)")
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
    after = next((state for root in roots if (state := tree_state(bool(args.build), root)) != before), before)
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
    print(f"{len(passed)} script(s) passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
