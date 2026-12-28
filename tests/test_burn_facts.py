#!/usr/bin/env python3
# What a GitHub runner answers of the burn's puzzles (tools/burn_facts.py), and a pick that goes by it:
#   - an old file, or none, is not gone by, and home reads the puzzles as before;
#   - a puzzle that master has changed since it was judged is not lent on the old answer;
#   - a pick by the facts opens no puzzle file and leaves what the launch would refuse.
#
#     python3 tests/test_burn_facts.py
import contextlib
import gzip
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))
import burn_facts
import cloud_burn as cb
import clue_bag
import corroborate
import kept_fill
import prereset_plan
import puzzle_paths
import read_preamble


def judged(pid, **more):
    return {"path": f"puzzles/{pid}.json", "blob": "b1", "refused": [], "solves": False, "due": None, "blank": False, "partial": False,
            "done": False, "page_unasked": True, "scan": False, "row": {"id": pid, "series": "times", "hasSolutions": True}, **more}


class Facts(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        env = mock.patch.dict(os.environ, {"CT_CLOUD_DIR": str(Path(d.name) / "cloud")})
        env.start()
        self.addCleanup(env.stop)
        cb.root().mkdir()
        self.addCleanup(setattr, cb, "FACTS", None)
        said = contextlib.redirect_stderr(io.StringIO())
        said.__enter__()
        self.addCleanup(said.__exit__, None, None, None)

    def load(self, facts, ids, at=None, blobs=None):
        """burn_facts.load of `facts` written at `at`, where master has `blobs` (b1 unless named)."""
        with gzip.open(cb.root() / burn_facts.FILE, "wt") as f:
            f.write(json.dumps({"commit": "c", "at": at or time.time()}) + "\n")
            f.writelines(f"{pid}\t{json.dumps(fact)}\n" for pid, fact in facts.items())

        def git(*args, data=None):
            return "".join((blobs or {}).get(name, "b1") + "\n" for name in data.split())
        with mock.patch.object(burn_facts, "_git", git):
            return burn_facts.load(ids)

    def test_only_what_is_asked_for_and_still_so_on_master(self):
        facts = {p: judged(p) for p in ("times-1", "times-2", "times-3")}
        got = self.load(facts, ["times-1", "times-2", "times-9"], blobs={"origin/master:puzzles/times-2.json": "b2"})
        self.assertEqual(got, {"times-1": facts["times-1"]})

    def test_old_facts_and_no_facts_are_none(self):
        self.assertIsNone(burn_facts.load(["times-1"]))
        self.assertIsNone(self.load({"times-1": judged("times-1")}, ["times-1"], at=time.time() - burn_facts.OLD_S - 60))
        with mock.patch.object(burn_facts, "_git", side_effect=subprocess.CalledProcessError(1, "git")):
            self.assertIsNone(burn_facts.load(["times-1"]))

    def test_a_pick_by_the_facts_opens_no_puzzle_file(self):
        facts = [judged("times-1", solves=True), judged("times-2", refused=["gridcut"]), judged("times-3", done=True),
                 judged("times-4", page_unasked=False, scan=False), judged("times-5"), judged("times-7", record=True, solves=True),
                 judged("times-8", record=False, solves=True), judged("times-9")]
        cb.FACTS = {f["row"]["id"]: f for f in facts}

        def opened(*args):
            raise AssertionError(f"a puzzle file is looked for: {args}")
        with mock.patch.object(puzzle_paths, "find", opened), mock.patch.object(puzzle_paths, "find_listed", opened), \
             mock.patch.object(prereset_plan, "unsolved", opened), mock.patch.object(clue_bag, "rows_now", opened), \
             mock.patch.object(prereset_plan, "cold_held_many", lambda ids, rows: []), \
             mock.patch.object(clue_bag, "ledger_skipped", lambda only: set()), \
             mock.patch.object(clue_bag, "asked_for", lambda rows: set()), \
             mock.patch.object(clue_bag, "row_is_tail", lambda row: False), \
             mock.patch.object(clue_bag, "row_outdated", lambda row: False), \
             mock.patch.object(kept_fill, "kept", lambda pid: False), \
             mock.patch.object(corroborate, "may_have_post", lambda pid: False), \
             mock.patch.object(read_preamble, "ask_path", lambda pid: Path(os.devnull) / pid), \
             mock.patch.object(cb, "unpushed", set):
            # times-6 has no fact: it waits for the next ones, and is not noted as home's.
            got = cb.pick("batch-a", 5, [f"times-{n}" for n in range(1, 10)])
        self.assertEqual(got, ["times-1", "times-4", "times-5", "times-7", "times-9"])
        self.assertEqual(cb.batches()["batch-a"]["jobs"], [{"ids": [p], "solve": p in ("times-1", "times-7")} for p in got])
        self.assertIsNone(cb.Whose().known("times-6"))

    def test_a_bag_is_made_of_the_clues_the_runner_counted(self):
        cb.FACTS = {p: judged(p, due=n) for p, n in (("times-1", 4), ("times-2", 3), ("times-3", None))}
        with mock.patch.object(clue_bag, "ledger_skipped", lambda only: set()), \
             mock.patch.object(clue_bag, "asked_for", lambda rows: {"times-1"}), \
             mock.patch.object(clue_bag, "row_is_tail", lambda row: bool(row)):
            bag = cb.bagger(cb.root(), list(cb.FACTS))
            self.assertEqual(bag("times-1", ["times-2", "times-3"], lambda pid: True), (["times-1", "times-2"], False))


if __name__ == "__main__":
    unittest.main()
