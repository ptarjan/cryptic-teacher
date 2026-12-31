#!/usr/bin/env python3
# Does one round of the hint line's repeated steps open only the puzzles it is about?
#
#     python3 tests/test_round_reads.py
#
# 2026-12-29: 82 GB read in 16 hours on the home server, most of it the same files again. `posts` and `cut` read the
# whole queue once a minute each to find none of theirs. Every step here is the real program over the real corpus, with
# a runner's facts (tools/burn_facts.py) of the queue at hand; what it opens under puzzles/ and clues_only/ is counted.
import gzip
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import puzzle_paths
import shape_queue

#: Puzzle files a step may open besides those it handles.
FEW = 5
QUEUED = 80
#: Runs the program argv[2:] and writes the puzzle files it opens to argv[1]. The tree it reads is the checkout the other
#: test scripts are running in, so it may not write the redo list there: a plan drops the rows that are done, which
#: there are whenever hints have just landed, and a test beside this one saw the list change under it.
WATCH = r"""
import re, runpy, sys
out, seen = sys.argv[1], set()
def hook(event, args):
    if event == "open" and re.search(r"(^|/)(puzzles|clues_only)/.*-\d[^/]*\.json$", str(args[0])):
        seen.add(str(args[0]).rsplit("/", 1)[1].removesuffix(".json"))
    elif event == "open" and str(args[0]).endswith("/puzzles/index.json"):
        seen.add("index.json")
sys.addaudithook(hook)
sys.argv = sys.argv[2:]
sys.path.insert(0, sys.argv[0].rsplit("/", 1)[0])
import shape_queue
shape_queue.save_all = lambda rows: None
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
finally:
    with open(out, "w") as f:
        f.write("\n".join(sorted(seen)))
"""


def blob(path):
    import hashlib
    data = path.read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


class Round(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = tempfile.TemporaryDirectory()
        cls.addClassCleanup(d.cleanup)
        cls.dir = Path(d.name)
        # Those on the redo list are asked after by every plan (shape_queue.puzzle_ids), queued or not.
        cls.redo = {r["id"].partition("#")[0] for r in shape_queue.rows()}
        files = [p for p in sorted((ROOT / "puzzles" / "times").glob("19*/times-*.json")) if p.stem not in cls.redo]
        cls.files = {p.stem: p for p in files[::max(1, len(files) // QUEUED)][:QUEUED]}
        cls.queue = "".join(f"{i}\n" for i in cls.files)
        cls.cloud = cls.dir / "cloud"
        cls.cloud.mkdir()
        commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        whole = {"priority": [], "oldest": [], "unlinked": [], "left": {}, "blank": [], "wanted": [], "unread": []}
        with gzip.open(cls.cloud / "facts.jsonl.gz", "wt", encoding="utf-8") as f:
            f.write(json.dumps({"commit": commit, "at": time.time(), "whole": whole}) + "\n")
            for pid, path in cls.files.items():
                row = {"id": pid, "series": "times", "date": f"{path.parent.name}-01-01", "annotated": False, "hasSolutions": True}
                fact = {"path": str(path.relative_to(ROOT)), "refused": [], "solves": False, "due": None, "partial": False, "blank": False,
                        "done": False, "page_unasked": True, "scan": False, "again": False, "apart": False, "reread": False,
                        "counts": [30, 30], "blob": blob(path), "row": row}
                f.write(f"{pid}\t{json.dumps(fact)}\n")
        (cls.cloud / "batches").write_text("2 40\n")
        (cls.cloud / "pictures").write_text("all\n")
        # As the burn's memo stands after its first round: every puzzle asked about, none waiting for a step.
        import cloud_burn
        (cls.cloud / "home_only.json").write_text(json.dumps(
            {pid: [int(time.time()) + 9999, "", cloud_burn.RULE, blob(path)] for pid, path in cls.files.items()}))
        cls.env = {**os.environ, "HOME": str(cls.dir / "home"), "CT_CLOUD_DIR": str(cls.cloud), "CT_WORKTREE_ROOT": str(cls.dir),
                   "CT_BURN_RUNS": str(cls.dir / "runs"), "CT_HOLD_FILE": os.devnull, "CT_REREAD_PENDING": os.devnull,
                   "GIT_TERMINAL_PROMPT": "0", "TMPDIR": str(cls.dir / "tmp")}   # the prune's stamp and pruned ids too
        for name in ("home", "runs", "tmp"):
            (cls.dir / name).mkdir()
        # The release state is made again every six hours, by a pass over what the media disk's lists say: as it is between.
        subprocess.run([sys.executable, "-c", "import sys, json, time; sys.path.insert(0, 'tools'); import solutions_wanted as s; "
                        "p = s.state_path(); p.parent.mkdir(parents=True, exist_ok=True); "
                        "p.write_text(json.dumps({'at': time.time(), 'sig': s.rules_sig(), 'mostly': {}}))"],
                       cwd=ROOT, env=cls.env, check=True)

    def opened(self, *command, stdin=""):
        out = self.dir / "opened"
        done = subprocess.run([sys.executable, "-c", WATCH, str(out), str(ROOT / "tools" / command[0]), *command[1:]], cwd=ROOT,
                              env=self.env, input=stdin, capture_output=True, text=True, timeout=300)
        self.assertEqual(done.returncode, 0, done.stderr[-3000:])
        return set(out.read_text().split()), done

    def test_the_minutes_steps_open_none_of_a_queue_that_waits_for_nothing(self):
        for step in ("posts", "cut", "status", "poll"):
            with self.subTest(step):
                self.assertLessEqual(len(self.opened("cloud_burn.py", step, stdin=self.queue)[0]), FEW)

    def test_the_gate_opens_no_more_than_the_queue(self):
        got, _ = self.opened("cloud_burn.py", "home", stdin=self.queue)
        self.assertLessEqual(len(got - set(self.files)), FEW, got)

    def test_the_launch_checks_open_their_window_and_its_neighbours(self):
        window = list(self.files)[:10]
        got, _ = self.opened("launch_checks.py", stdin="\n".join(window))
        # Whether a puzzle's answers are its neighbour's is told by the neighbours: the few numbers beside it.
        near = {f"times-{int(p.split('-')[1]) + d}" for p in window for d in range(-10, 11)}
        self.assertLessEqual(len(got - near), FEW, got)

    def test_a_plan_opens_none_of_what_the_runner_read(self):
        prefix = self.dir / "plan"
        ids = list(self.files)
        prefix.with_suffix(".in").write_text("\n".join(ids[:-5]))
        prefix.with_suffix(".held").write_text("\n".join(ids[:-5]))
        got, done = self.opened("prereset_plan.py", "--replan", str(prefix), "")
        self.assertEqual(set(prefix.with_suffix(".out").read_text().split()), set(ids), done.stderr[-3000:])   # the five join it
        self.assertLessEqual(len(got - self.redo), FEW, got)
        self.assertNotIn("index.json", got)

    def test_a_queued_record_the_facts_lack_has_the_store_asked_and_no_corpus_listed(self):
        """One such id opened the whole clue index: a list of every file, a row of each."""
        from unittest import mock

        import clue_index
        import clues_only
        import prereset_plan
        import puzzle_write
        with mock.patch.object(clues_only, "read", lambda pid, *_: {"id": pid, "series": "times"}), \
             mock.patch.object(prereset_plan, "_held_row", lambda record: dict(record)), \
             mock.patch.object(clues_only, "copy_of", lambda record, index: index), \
             mock.patch.object(puzzle_write, "clue_index", side_effect=AssertionError("the whole index is opened")), \
             mock.patch.object(clue_index, "covered", return_value=clue_index.ClueIndex()), \
             mock.patch.object(puzzle_write, "_DRY_INDEX", None), mock.patch.object(puzzle_write, "_CLUE_INDEX", None):
            self.assertEqual(prereset_plan.clues_only_rows_of(["times-1"]), [])


if __name__ == "__main__":
    unittest.main()
