#!/usr/bin/env python3
# What a GitHub runner answers of the burn's puzzles (tools/burn_facts.py), and a pick that goes by it:
#   - an old file, or none, is not gone by, and home reads the puzzles as before;
#   - a puzzle that master has changed since it was judged is not lent on the old answer;
#   - a pick by the facts opens no puzzle file and leaves what the launch would refuse;
#   - the runner's workflow goes on after a lost runner, before its last answers are too old.
#
#     python3 tests/test_burn_facts.py
import contextlib
import gzip
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import yaml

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

    def at_hand(self, facts, **whole):
        lists = {"priority": [], "oldest": [], "wanted": [], "unlinked": [], "left": {}, "unread": [], **whole}
        return burn_facts.Judged({"commit": "c", "at": time.time(), "whole": lists}, facts)

    def test_a_file_without_the_lists_of_a_plan_is_not_planned_by(self):
        with mock.patch.object(burn_facts, "fetch"):
            self.assertIsNone(burn_facts.at_hand())
            for head, want in (({}, False), ({"whole": {}}, True), ({"whole": {}, "at": time.time() - burn_facts.OLD_S - 60}, False)):
                with gzip.open(cb.root() / burn_facts.FILE, "wt") as f:
                    f.write(json.dumps({"commit": "c", "at": time.time(), **head}) + "\n" + f"times-1\t{json.dumps(judged('times-1'))}\n")
                self.assertEqual(burn_facts.at_hand() is not None, want)
            with gzip.open(cb.root() / burn_facts.FILE, "wt") as f:
                f.write(json.dumps({"commit": "c", "at": time.time() - burn_facts.OLD_S + 60, "whole": {}}) + "\n")
            self.assertIsNone(burn_facts.at_hand(burn_facts.START_S))   # too old by the time a plan reads it

    def test_old_facts_are_waited_for_until_the_runner_has_long_been_silent(self):
        import gitio
        with mock.patch.object(burn_facts, "fetch"), mock.patch.object(gitio, "start_workflow", return_value="") as start:
            (cb.root() / burn_facts.FILE).unlink(missing_ok=True)
            self.assertFalse(burn_facts.waits())   # never heard from: home reads
            for age, want in ((0, False), (burn_facts.OLD_S + 60, True), (burn_facts.SILENT_S + 60, False)):
                with gzip.open(cb.root() / burn_facts.FILE, "wt") as f:
                    f.write(json.dumps({"commit": "c", "at": time.time() - age, "whole": {}}) + "\n")
                self.assertEqual(burn_facts.waits(), want, age)
            start.assert_called_once_with("burn-facts.yml", burn_facts.REPO)   # asked for once, not at every look

    def test_a_post_the_runner_has_not_got_is_asked_of_home(self):
        import apply_blog_answers
        import media_manifest
        with tempfile.TemporaryDirectory() as listed, mock.patch.object(media_manifest, "DIR", Path(listed)):
            self.assertIsNone(burn_facts.post_gives({"id": "independent-1", "number": 1}))   # a runner with no list of posts
            media_manifest.path("posts-fifteensquared").touch()
            for pid, found, gives, want in (("independent-1", [{}], True, True), ("independent-1", [{}], False, False),
                                            ("independent-1", [], False, None), ("times-1", [{}], True, None)):
                with mock.patch.object(apply_blog_answers, "cache_records", lambda p, found=found: found), \
                     mock.patch.object(apply_blog_answers, "would_file", lambda p, gives=gives: gives):
                    self.assertIs(burn_facts.post_gives({"id": pid}), want, (pid, found, gives))

    def test_a_copy_is_judged_as_home_would(self):
        rows = {"times-1": {}, "times-2": {"hasSolutions": True}, "times-3": {}, "times-4": {}}
        fact = {"like": ["times-4", "times-1", "times-2", "times-3"]}
        burn_facts.settle_copies("book-9", fact, rows, {"times-1", "times-3"})   # times-4 is unsolved and never queued
        self.assertEqual(fact, {"like": ["times-1"], "like_of": "times-2"})
        self.assertEqual(self.at_hand({"book-9": fact}).copy_of("book-9", lambda o: True), "times-1")
        self.assertEqual(self.at_hand({"book-9": fact}).copy_of("book-9", lambda o: False), "times-2")
        cold = [{"id": "book-9", "series": "book"}, {"id": "times-1", "series": "times"}]
        held = self.at_hand({"book-9": {"like": ["times-1"]}, "times-1": {"like": ["book-9"]}})
        copies = {}
        self.assertEqual([p["id"] for p in prereset_plan.without_copies(cold, cold, judged=held, copies=copies)], ["times-1"])
        self.assertEqual(copies, {"book-9": "times-1"})

    def test_only_what_is_here_and_on_master_as_judged_may_join(self):
        held = self.at_hand({p: judged(p) for p in ("times-1", "times-2", "times-3", "times-4")})
        blobs = {"HEAD:puzzles/times-2.json": "b2", "origin/master:puzzles/times-3.json": "b2", "HEAD:puzzles/times-4.json": "b2"}
        with mock.patch.object(burn_facts, "_blobs", lambda names: [blobs.get(n, "b1") for n in names]), \
             mock.patch.object(cb, "unpushed", set):
            held.settle({"times-4"})
        self.assertEqual(list(held.facts), ["times-1", "times-4"])   # times-4 is queued: its place is still asked
        with mock.patch.object(burn_facts, "_git", side_effect=subprocess.CalledProcessError(1, "git")), \
             mock.patch.object(cb, "unpushed", set):
            held.settle({"times-4"})
        self.assertEqual(list(held.facts), ["times-4"])

    def test_a_puzzle_with_nothing_left_leaves_the_queue(self):
        held = self.at_hand({"times-1": judged("times-1")}, unread=["times-2"])
        at = {f"times-{n}": burn_facts.REPO / "puzzles" / f"times-{n}.json" for n in (3, 4, 5, 8)}
        blobs = {"HEAD:puzzles/times-4.json": "b2", "HEAD:puzzles/times-8.json": None}
        with mock.patch.object(burn_facts, "_blobs", lambda names: [blobs.get(n, "b1") for n in names]), \
             mock.patch.object(cb, "unpushed", lambda: {"times-5"}), mock.patch.object(puzzle_paths, "find_listed", at.get), \
             mock.patch("clues_only.find", lambda pid: None), mock.patch("renamed_ids.read", lambda path: {"times-6": "guardian-6", "times-8": "guardian-8"}):
            # times-6 is renamed, and times-8, whose old file only the tree still has; times-7 has no file here and no
            # new id, as while the tree moves
            self.assertEqual(held.finished([f"times-{n}" for n in range(1, 9)]), {"times-3", "times-6", "times-8"})

    def test_the_cover_is_the_one_made_off_the_files(self):
        import indicator_cover
        unlinked = [["anagram", "wild", 5], ["hidden", "in", 3], ["reversal", "back", 9]]
        facts = {"a": {"covers": [["hidden", "in"]]}, "b": {"covers": [["anagram", "wild"], ["reversal", "back"]]},
                 "c": {}, "d": {"links": [["reversal", "back"]]}}   # d is hinted in part, and not in this queue
        order, picks, weight = indicator_cover.plan_judged(["c", "a", "b"], [], unlinked, facts)
        self.assertEqual((order, [p for p, _ in picks]), (["b", "a", "c"], ["b", "a"]))
        self.assertEqual(weight, {("anagram", "wild"): 5, ("hidden", "in"): 3})

    def test_the_gate_goes_by_the_judged_clues(self):
        import clue_cutoff
        cut = {"times-1": {"found": {"1-across": "cut"}, "spliced": {}, "texts": {"1-across": "x"}, "ocr": False, "channel": None}}
        with mock.patch.object(puzzle_paths, "find_listed", side_effect=AssertionError("a file is looked for")):
            self.assertEqual(clue_cutoff.gate(["times-1", "times-2"], judged=cut), {"times-1": {"1-across": "cut"}})

    def test_a_lost_runner_is_followed_by_the_next(self):
        jobs = yaml.safe_load((TOOLS.parent / ".github/workflows/burn-facts.yml").read_text(encoding="utf-8"))["jobs"]
        judge, after = jobs["judge"], jobs["next"]
        loop = next(int(m.group(1)) for s in judge["steps"] if (m := re.search(r'"\$SECONDS" -lt (\d+)', s.get("run", ""))))
        self.assertLessEqual(loop + 20 * 60, judge["timeout-minutes"] * 60)
        self.assertLess((judge["timeout-minutes"] + after["timeout-minutes"]) * 60, burn_facts.OLD_S)
        self.assertEqual((after["needs"], after["if"]), ("judge", "${{ !cancelled() && needs.judge.outputs.broke != '1' }}"))
        self.assertIn("gh workflow run burn-facts.yml", after["steps"][-1]["run"])

    @unittest.skipUnless(Path("/proc/meminfo").exists(), "the runner is Linux")
    def test_the_commit_says_what_the_runner_has_left(self):
        self.assertRegex(burn_facts.room(), r"^Free on the runner: \d+ MB of memory, \d+ MB of disk$")


if __name__ == "__main__":
    unittest.main()
