#!/usr/bin/env python3
# The one filler of the audit's cross-puzzle cache (tools/integrity_audit.py _fill_turn), by processes of their own on
# a small scratch corpus, each file read written down:
#   - two runs that both find the rows missing read each file once between them, and come to the same findings;
#   - a run killed while it fills, its forked readers still there, does not keep the lock, and what it stored is used;
#   - a run that waited its bound reads what it needs itself;
#   - a run that finds nothing missing takes no lock.
#
#     python3 tests/test_integrity_fill.py
import collections
import fcntl
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
#: Enough that parallel.pmap forks its readers for each of two batches of BATCH.
PUZZLES, BATCH = 290, 140

RUN = """
import os, sys, time
from datetime import date
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import integrity_audit as ia, puzzle_paths
d, wait, slow, batch = Path(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), int(sys.argv[5])
puzzle_paths.PUZZLE_DIR = d / "puzzles"
ia.CACHE, ia.FILL_WAIT_S, ia.FILL_LOOK_S, ia.BATCH = d / "integrity-rows.sqlite", wait, 0.05, batch
real = ia._summary
def counted(path):
    with open(d / "reads", "a") as f:
        f.write(f"{path.stem}\\n")
    time.sleep(slow)
    return real(path)
ia._summary = counted
files = ia.listing()
paths = ia.published(files)
flags, copies = ia.audit(files, paths, date(2026, 9, 25), only={paths[0]})
print(len(paths), sorted(flags), copies)
"""


class Fill(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        folder = self.dir / "puzzles" / "times" / "2000"
        folder.mkdir(parents=True)
        for n in range(1000, 1000 + PUZZLES):
            entries = [{"number": i, "direction": "across", "position": {"x": 0, "y": 2 * i}, "length": 5, "solution": None,
                        "clue": {"text": f"Clue {i} of the puzzle numbered {n}", "enumeration": "5"}} for i in range(1, 6)]
            (folder / f"times-{n}.json").write_text(json.dumps(
                {"id": f"times-{n}", "number": n, "series": "times", "name": f"Times {n}", "year": 2000,
                 "dimensions": {"cols": 15, "rows": 15}, "source": {"url": "https://example.com"}, "entries": entries}))

    def start(self, wait=60, slow=0.01, batch=4000):
        run = subprocess.Popen([sys.executable, "-c", RUN, str(TOOLS), str(self.dir), str(wait), str(slow), str(batch)],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True,
                               env={**os.environ, "CT_JOBS": "2"})
        self.addCleanup(self.end, run)
        return run

    @staticmethod
    def end(run):
        try:
            os.killpg(run.pid, signal.SIGKILL)   # a killed run's readers too
        except ProcessLookupError:
            pass
        run.stdout.close()
        run.stderr.close()
        run.wait()

    def done(self, run):
        # Not communicate(): a killed run's readers hold its pipes.
        out, err = run.communicate(timeout=120)
        self.assertEqual(run.returncode, 0, err)
        return out, err

    def reads(self):
        path = self.dir / "reads"
        return collections.Counter(path.read_text().split()) if path.exists() else collections.Counter()

    def until(self, ready):
        end = time.monotonic() + 60
        while not ready():
            self.assertLess(time.monotonic(), end, "it never came to that")
            time.sleep(0.02)

    def lock(self):
        return list(self.dir.glob("integrity-rows-*.lock"))

    def test_two_runs_read_each_file_once(self):
        runs = [self.start(), self.start()]
        said = [self.done(run) for run in runs]
        self.assertEqual(said[0][0], said[1][0])
        self.assertTrue(said[0][0].startswith(f"{PUZZLES} "))
        reads = self.reads()
        self.assertEqual((len(reads), set(reads.values())), (PUZZLES - 1, {1}))   # all but the one it judges

    def test_a_killed_run_lets_go_and_leaves_what_it_stored(self):
        first = self.start(slow=0.02, batch=BATCH)
        self.until(lambda: sum(self.reads().values()) > BATCH + 5)   # in its second batch
        os.kill(first.pid, signal.SIGSTOP)   # held there with its lock: on a busy machine it could end before the second looks
        second = self.start()
        self.until(lambda: "waiting for another run" in second.stderr.readline())
        os.kill(first.pid, signal.SIGKILL)   # it alone: its forked readers live on
        self.done(second)
        reads = self.reads()
        self.assertEqual(len(reads), PUZZLES - 1)
        self.assertGreaterEqual(sum(n == 1 for n in reads.values()), BATCH, "the stored batch is not read again")

    def test_a_wait_has_an_end(self):
        self.done(self.start())
        [lock] = self.lock()
        for path in self.dir.glob("integrity-rows-*.sqlite"):
            path.unlink()
        (self.dir / "reads").unlink()
        with open(lock, "a") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            _, err = self.done(self.start(wait=0.3))
        self.assertIn("reading what is missing here too", err)
        self.assertEqual(sum(self.reads().values()), PUZZLES - 1)

    def test_nothing_missing_takes_no_lock(self):
        self.done(self.start())
        [lock] = self.lock()
        lock.unlink()
        (self.dir / "reads").unlink()
        self.done(self.start())
        self.assertEqual((self.lock(), sum(self.reads().values())), ([], 0))


if __name__ == "__main__":
    unittest.main()
