#!/usr/bin/env python3
# The cloud batches' leases, choice of puzzles and intake (tools/cloud_burn.py):
#   - a puzzle is lent to one batch at a time, however many ask at once;
#   - a lease that ends gives its puzzle back to the queue, and a result that comes after is left;
#   - only a puzzle that needs no look at its page image, no blog post, private file or home network is lent;
#   - a bag is leased, sent, taken home and given back whole, and never cut to the batch's size;
#   - a long stretch the cloud cannot do does not stop the picks behind it, whoever refused it;
#   - a result with anything but a run's own files in it is refused and its puzzle given back;
#   - home may start only what the cloud cannot take, and everything when the record says the cloud takes nothing;
#   - off is the default, and a session that will not start gives its puzzles back.
#
#     python3 tests/test_cloud_burn.py
import argparse
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))
import annotate_check
import apply_annotations
import cloud_burn as cb
import cloud_pictures
import cloud_why
import clue_bag
import clue_cutoff
import clues_only
import corroborate
import failed_inputs
import gitio
import kept_fill
import launch_checks
import post_index
import prereset_plan
import provenance
import puzzle_io
import puzzle_paths
import read_preamble

BASE = "a" * 40
SID = "01234567-89ab-cdef-0123-456789abcdef"


def solve(pid):
    return {"ids": [pid], "solve": True}


def hints(*pids):
    return {"ids": list(pids), "solve": False}


def result(**more):
    files = {"rc": b"0\n", "sid": SID.encode(), "by": b"claude-opus-5-6\n", "model": b"opus\n", "effort": b"medium\n",
             "base": BASE.encode(), "log": b"done", "fill.json": b"{}", "ann.json": b"{}"}
    files.update({k.replace("__", "."): v for k, v in more.items()})
    return {k: ("100644", v) for k, v in files.items() if v is not None}


class Case(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        env = mock.patch.dict(os.environ, {"CT_CLOUD_DIR": str(self.dir / "cloud"),
                                           "CT_MAIN_CHECKOUT": str(self.dir / "main")})   # what is kept goes here
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("CT_BURN_RUNS", None)
        cb.root().mkdir()
        ledger = mock.patch.object(failed_inputs, "LEDGER", self.dir / "failed_inputs.json")
        ledger.start()
        self.addCleanup(ledger.stop)
        # No puzzle here is on file: file_mark must not list the real folders for it.
        unfiled = mock.patch.object(puzzle_paths, "find_listed", lambda pid: None)
        unfiled.start()
        self.addCleanup(unfiled.stop)
        out = contextlib.redirect_stdout(io.StringIO())
        self.said = out.__enter__()
        self.addCleanup(out.__exit__, None, None, None)

    def pick(self, batch, size, queue, home=(), refused=(), now=None, tails=None, cold=(), looks=None, ahead=(), blank=()):
        """A pick with the puzzles' files stubbed. `tails`, {id: clues due}, are hinted puzzles short of a few,
        those of `blank` of an answer too."""
        tails = tails or {}

        def home_only(pid):
            if looks is not None:
                looks.append(pid)
            return "home" if pid in home else None
        with mock.patch.object(cb, "home_only", home_only), \
             mock.patch.object(cb, "solves", lambda pid: pid not in tails or pid in blank), \
             mock.patch.object(cb, "cold_held", lambda ids: set(cold) & set(ids)), \
             mock.patch.object(cb, "refused_at_home", lambda ids: set(refused) & set(ids)), \
             mock.patch.object(cb, "unpushed", lambda: set(ahead)), \
             mock.patch.object(clue_bag, "rows_now", lambda ids: {p: {"id": p} for p in ids if p in tails}), \
             mock.patch.object(clue_bag, "ledger_skipped", lambda only: set()), \
             mock.patch.object(clue_bag, "row_is_tail", lambda row: bool(row) and tails[row["id"]] <= clue_bag.MAX_DUE), \
             mock.patch.object(clue_bag, "row_outdated", lambda row: False), \
             mock.patch.object(clue_bag, "lacks_answer", lambda pid: pid in blank), \
             mock.patch.object(clue_bag, "tail_due", lambda pid, row, runs, resume: tails[pid]):
            return cb.pick(batch, size, queue, now=now)

    def home(self, queue, only=(), looks=None):
        """What home may start, with the cloud's setting on and the puzzles' files stubbed."""
        def home_only(pid):
            if looks is not None:
                looks.append(pid)
            return "home" if pid in only else None
        cb.main(["batches", "2", "4"])
        with mock.patch.object(cb, "home_only", home_only):
            return cb.home(queue)

    def lend(self, batch, *ids, until=None, jobs=None):
        until = until or time.time() + 999
        jobs = jobs or [solve(p) for p in ids]
        with cb.locked():
            for j in jobs:
                for p in j["ids"]:
                    self.assertTrue(cb._take(p, batch, until))
                    cb._write_lease(p, batch, until, j["ids"][0])
            cb._save(batch, {"ids": [p for j in jobs for p in j["ids"]], "jobs": jobs, "at": 0, "until": int(until)})

    def freed(self):
        path = cb.root() / "freed"
        return path.read_text().split() if path.exists() else []


class Why(Case):
    """A not-landed row says why, from the first of the run's withdrawal, a hint refusal, the failure ledger,
    the discards log and the run's own end."""

    def setUp(self):
        super().setUp()
        self.ledger, self.discards = self.dir / "ledger.json", self.dir / "discards.log"
        for patch in (mock.patch.object(failed_inputs, "LEDGER", self.ledger),
                      mock.patch.object(cb, "discards_log", lambda: self.discards)):
            patch.start()
            self.addCleanup(patch.stop)

    def settled(self, pid="times-1", job=None, **files):
        job = job or solve(pid)
        self.lend("batch-a", jobs=[job])
        cb.log("sent", "batch-a", pid)
        cb.store(job, {rel.replace("__", "."): data for rel, data in files.items()})
        cb.settle("not-landed", [pid])
        return cb.log_rows()[-1]["why"]

    def test_a_withdrawal_comes_first(self):
        self.discards.write_text(f"2099-01-01 00:00:00 times-1 #1 [c] something else\n")
        why = self.settled(rc=b"0", withdrawn__txt=b"1-down has no clean\nparse\n")
        self.assertEqual(why, f"{failed_inputs.WITHDRAWN} 1-down has no clean parse")
        self.assertEqual(cloud_why.cause(why), "the run withdrew its own work")

    def test_the_ledger_and_the_discards_log_count_only_since_the_send(self):
        self.ledger.write_text(json.dumps({"solve": {"times-1": {"date": "2000-01-01T00:00:00+00:00", "reason": "old"}}}))
        self.discards.write_text("2000-01-01 00:00:00 times-1 #1 [c] old too\n")
        self.assertEqual(self.settled(rc=b"1", log=b"started\nReached max turns\n\n"), "exit 1: Reached max turns")

    def test_the_ledger_then_the_discards_log(self):
        self.discards.write_text("2099-01-01 00:00:00 times-1 #1 [c] 2A does not parse\n")
        self.assertEqual(self.settled(rc=b"0"), "2A does not parse")
        self.ledger.write_text(json.dumps({"solve": {"times-1": {"date": "2099-01-01T00:00:00+00:00",
                                                                "reason": "only 1 of 28 clues"}}}))
        self.assertEqual(self.settled(rc=b"0"), "only 1 of 28 clues")

    def test_what_did_not_land_is_kept_before_the_result_goes(self):
        self.settled(rc=b"1", fill__json=b'{"1-across": "X"}', ann__json=b'{"1-across": {}}')
        kept = self.dir / "main" / ".failed_fills"
        self.assertEqual((kept / "times-1.json").read_bytes(), b'{"1-across": "X"}')
        self.assertEqual((kept / "times-1.ann.json").read_bytes(), b'{"1-across": {}}')

    def test_a_refusal_of_the_hints_is_kept(self):
        job = hints("times-1")
        self.lend("batch-a", jobs=[job])
        cb.store(job, {"rc": b"0"})
        with mock.patch.object(cb, "put_hints", lambda *a: "a correction it filed\nis refused"):
            cb.apply_hints(cb.root() / "in" / "times-1", ["times-1"])
        cb.settle("not-landed", ["times-1"])
        self.assertEqual(cb.log_rows()[-1]["why"], "hints refused: a correction it filed is refused")

    def test_landing_cuts_no_page_picture(self):
        import annotate_check
        with mock.patch.object(cb, "_put_hints", lambda *a: repr(annotate_check.PICTURES)):
            self.assertEqual(cb.put_hints("times-1", cb.root(), "", False), "False")
        self.assertTrue(annotate_check.PICTURES)

    def test_a_puzzle_with_a_clue_or_two_due_shares_a_session_and_one_with_none_hinted_takes_its_own(self):
        import prereset_plan
        rows = {"times-1": {"id": "times-1", "unannotated": 2}, "times-2": {"id": "times-2", "unannotated": 28}}
        with mock.patch.object(prereset_plan, "fresh_rows_of", lambda ids: rows):
            self.assertEqual(cb.whole(["times-1", "times-2", "times-3"]), {"times-2"})
        # A row the runner's facts hold is not read here.
        asked = []
        with mock.patch.object(cb, "FACTS", {p: {"row": r} for p, r in rows.items()}), \
             mock.patch.object(prereset_plan, "fresh_rows_of", lambda ids: asked.extend(ids) or {}):
            self.assertEqual(cb.whole(["times-1", "times-2", "times-3"]), {"times-2"})
        self.assertEqual(asked, ["times-3"])


class Leases(Case):
    def test_two_batches_never_share_a_puzzle_and_keep_the_order(self):
        queue = [f"times-{n}" for n in range(30)]
        a, b = self.pick("batch-a", 10, queue), self.pick("batch-b", 10, queue)
        self.assertEqual((a, b), (queue[:10], queue[10:20]))
        self.assertTrue(all(cb.leased(p) for p in a + b))
        self.assertFalse(cb.leased("times-20"))

    def test_one_winner_when_many_ask_at_once(self):
        code = ("import sys, time; sys.path.insert(0, sys.argv[1]); import cloud_burn as cb\n"
                "time.sleep(max(0, float(sys.argv[3]) - time.time()))\n"
                "won = 0\n"
                "for n in range(40):\n"
                "    with cb.locked():\n"
                "        won += cb._take(f'times-{n}', sys.argv[2], time.time() + 99)\n"
                "print(won)")
        start = str(time.time() + 1)
        runs = [subprocess.Popen([sys.executable, "-c", code, str(TOOLS), f"batch-{i}", start], stdout=subprocess.PIPE,
                                 text=True) for i in range(6)]
        self.assertEqual(sum(int(r.communicate()[0]) for r in runs), 40)

    def test_an_ended_lease_frees_the_puzzle(self):
        self.lend("batch-a", "times-1", until=time.time() - 1)
        self.assertFalse(cb.leased("times-1"))
        self.assertEqual(self.pick("batch-b", 1, ["times-1"]), ["times-1"])
        self.assertTrue(cb.holds("times-1", "batch-b"))

    def test_a_result_at_home_holds_the_puzzle_past_its_lease(self):
        self.lend("batch-a", "times-1", until=time.time() - 1)
        cb.store(solve("times-1"), {"rc": b"0"})
        self.assertTrue(cb.leased("times-1"))
        self.assertFalse(cb.end_expired("times-1"))
        cb.settle("landed", ["times-1"])
        self.assertFalse(cb.leased("times-1"))

    def test_a_bags_result_holds_each_until_it_is_settled(self):
        self.lend("batch-a", jobs=[hints("times-1", "times-2")], until=time.time() - 1)
        self.assertFalse(cb.leased("times-2"))
        cb.store(hints("times-1", "times-2"), {"rc": b"0"})
        self.assertTrue(cb.leased("times-1") and cb.leased("times-2"))
        cb.settle("moved", ["times-1"])
        self.assertEqual((cb.leased("times-1"), cb.leased("times-2")), (False, True))
        self.assertEqual((cb.root() / "in" / "times-1" / "ids").read_text().split(), ["times-2"])
        cb.settle("landed", ["times-2"])
        self.assertFalse(cb.leased("times-2") or (cb.root() / "in" / "times-1").exists())

    def test_a_lease_that_does_not_read_is_held(self):
        self.lend("batch-a", "times-1")
        (cb.root() / "lease" / "times-1").write_text("")
        self.assertTrue(cb.leased("times-1"))

    def test_the_command_says_free_only_by_its_own_status(self):
        self.lend("batch-a", "times-1")
        self.assertEqual((cb.main(["leased", "times-1"]), cb.main(["leased", "times-2"])), (0, 3))


class Choice(Case):
    def test_off_by_default(self):
        self.assertEqual(cb.setting()[0], 0)
        self.assertEqual(cb.status(), "")
        cb.main(["batches", "2", "4"])
        self.assertEqual(cb.setting(), (2, 4))
        (cb.root() / "batches").write_text("many\n")
        self.assertEqual(cb.setting()[0], 0)

    def test_home_puzzles_stay(self):
        queue = [f"times-{n}" for n in range(8)]
        (self.dir / "runs").mkdir()
        (self.dir / "runs" / "times-7.sid").touch()   # stopped at home: resumed there
        with mock.patch.dict(os.environ, {"CT_BURN_RUNS": str(self.dir / "runs")}):
            got = self.pick("batch-a", 8, queue, home={"times-0"}, refused={"times-1"})
        self.assertEqual(got, queue[2:7])
        self.assertFalse(cb.leased("times-1") or cb.leased("times-0") or cb.leased("times-7"))

    def test_a_puzzle_master_does_not_have_yet_waits_for_the_push(self):
        queue = [f"times-{n}" for n in range(4)]
        self.assertEqual(self.pick("batch-a", 3, queue, ahead={"times-1"}), ["times-0", "times-2", "times-3"])
        self.assertFalse(cb.leased("times-1"))
        self.assertEqual(self.home(["times-1"])[2], {})   # still the cloud's, not home's
        self.assertEqual(self.pick("batch-b", 1, ["times-1"]), ["times-1"])

    def test_too_few_are_not_worth_a_session(self):
        self.assertEqual(self.pick("batch-a", 20, ["times-1", "times-2"]), [])
        self.assertFalse(cb.leased("times-1"))
        self.assertEqual(self.pick("batch-a", 2, ["times-1", "times-2"]), ["times-1", "times-2"])

    def test_a_puzzle_that_did_not_land_goes_again_and_rests_after_some_times(self):
        now, sent = time.time(), lambda *at: [cb.log("sent", "batch-a", "times-1") for _ in at]
        sent(1)
        cb.log("not-landed", "batch-a", "times-1")
        self.assertEqual(self.pick("batch-b", 1, ["times-1", "times-2"]), ["times-1"])
        cb.main(["free", "batch-b", "times-1"])
        sent(2, 3)
        self.assertEqual(self.pick("batch-c", 1, ["times-1", "times-2"]), ["times-2"])
        self.assertEqual(self.home(["times-1", "times-3"]), ("own", 0, {"times-1": cb.RESTING}))
        self.assertEqual(self.pick("batch-d", 1, ["times-1"], now=now + cb.REST_DAY_S + 60), ["times-1"])
        cb.log("landed", "batch-a", "times-1")   # and is due again
        self.assertEqual(self.home(["times-1"])[2], {})

    def test_a_bag_is_leased_whole_in_the_queues_order(self):
        tails = {f"times-{n}": 9 for n in range(2, 8)} | {"times-8": 25}
        queue = ["times-1", "times-2", "times-90", "times-3", "times-4", "times-5", "times-6", "times-8"]
        got = self.pick("batch-a", 3, queue, tails=tails, home={"times-3"})
        # Four tails of 9 clues reach the bag's 30: past the 3 asked for, and not cut.
        bag = ["times-2", "times-4", "times-5", "times-6"]
        self.assertEqual(got, ["times-1", *bag])
        self.assertEqual(cb.batches()["batch-a"]["jobs"], [solve("times-1"), hints(*bag)])
        self.assertTrue(all(cb.holds(p, "batch-a") for p in got))
        # A puzzle with more due than a bag takes is a session of its own.
        self.assertEqual(self.pick("batch-b", 1, queue, tails=tails), ["times-90"])
        self.assertEqual(self.pick("batch-c", 1, ["times-8", "times-7"], tails=tails), ["times-8"])
        self.assertEqual(cb.batches()["batch-c"]["jobs"], [hints("times-8")])

    def test_a_puzzle_whose_answer_was_sent_back_is_hinted_in_a_bag_and_solved_alone(self):
        tails = {"times-2": 1, "times-3": 9}
        self.assertEqual(self.pick("batch-a", 2, ["times-2", "times-3"], tails=tails, blank=["times-2"]),
                         ["times-2", "times-3"])
        self.assertEqual(cb.batches()["batch-a"]["jobs"], [hints("times-2", "times-3")])
        with mock.patch.object(cb, "LEAST", 1):
            self.assertEqual(self.pick("batch-b", 1, ["times-4"], tails={"times-4": 1}, blank=["times-4"]), ["times-4"])
        self.assertEqual(cb.batches()["batch-b"]["jobs"], [solve("times-4")])

    def test_a_bag_keeps_the_rest_when_one_is_refused_or_held(self):
        tails = {f"times-{n}": 5 for n in range(1, 5)}
        self.lend("batch-x", "times-2")
        got = self.pick("batch-a", 1, sorted(tails), tails=tails, refused={"times-1"})
        self.assertEqual((got, cb.batches()["batch-a"]["jobs"]), (["times-3", "times-4"], [hints("times-3", "times-4")]))
        self.assertTrue(cb.holds("times-2", "batch-x"))

    def test_a_bag_of_a_few_clues_waits_while_whole_puzzles_are_queued(self):
        tails = {"times-2": 2, "times-4": 3, "times-7": 9}
        queue = ["times-1", "times-2", "times-3", "times-4", "times-5", "times-6"]
        self.assertEqual(self.pick("batch-a", 4, queue, tails=tails), ["times-1", "times-3", "times-5", "times-6"])
        self.assertFalse(cb.leased("times-2") or cb.leased("times-4"))   # still the burn's
        # Once enough have gathered they go, as one bag.
        got = self.pick("batch-b", 4, ["times-2", "times-4", "times-7", "times-8"], tails={**tails, "times-7": 10})
        self.assertEqual(cb.batches()["batch-b"]["jobs"], [hints("times-2", "times-4", "times-7"), solve("times-8")])
        self.assertEqual(got, ["times-2", "times-4", "times-7", "times-8"])

    def test_a_small_bag_goes_when_only_tails_remain_or_it_was_asked_for(self):
        tails = {"times-2": 2, "times-4": 3, "times-6": 2, "times-7": 3}
        self.assertEqual(self.pick("batch-a", 2, ["times-2", "times-4"], tails=tails), ["times-2", "times-4"])
        with mock.patch.object(clue_bag, "asked_for", lambda rows: {"times-7"}):
            self.assertEqual(self.pick("batch-b", 2, ["times-6", "times-7", "times-5"], tails=tails),
                             ["times-6", "times-7"])

    def test_a_long_stretch_of_home_puzzles_does_not_starve_the_cloud(self):
        queue = [f"times-{n}" for n in range(200)]
        home, looks = set(queue[:150]), []
        with mock.patch.object(cb, "LOOK", 60):
            got = [self.pick(f"batch-{n}", 5, queue, home=home, looks=looks) for n in range(3)]
        self.assertEqual(got, [[], [], queue[150:155]])
        self.assertEqual(len(looks), len(set(looks)), "one ruled out is not read again")

    def test_a_slow_disk_does_not_cut_a_pick_short_of_a_batch(self):
        # 2026-12-27: every pick was out of its 240 s with fewer than a batch needs, gave them back and sent nothing.
        queue, clock = [f"times-{n}" for n in range(30)], [0]

        def slow():
            clock[0] += cb.LOOK_S / 4
            return clock[0]
        with mock.patch.object(cb.time, "monotonic", slow):
            got = self.pick("batch-a", 20, queue)
        self.assertGreaterEqual(len(got), 7)   # what LONGEST_S has time for, past LOOK_S and the LEAST
        self.assertLess(len(got), 20)

    def test_what_the_launch_refuses_does_not_stand_in_the_way(self):
        # 2026-12-23: the same ten, refused by the launch checks, were leased and given back at every pick.
        queue = [f"times-{n}" for n in range(40)]
        self.assertEqual(self.pick("batch-a", 5, queue, refused=set(queue[:12]), cold=set(queue[12:20])), queue[20:25])
        self.assertFalse(any(cb.leased(p) for p in queue[:20]))
        with mock.patch.object(cb, "LOOK", 6):
            self.assertEqual(self.pick("batch-b", 5, queue, refused=set(queue[:12])), queue[25:30])

    def test_too_few_for_a_batch_go_as_a_small_one_once_they_have_waited(self):
        few, mark = ["times-1", "times-2", "times-3"], cb.root() / "few"
        self.assertEqual(self.pick("batch-a", 20, few, home={"times-3"}), [])
        self.assertEqual(self.home([*few, "times-4"], only={"times-3"}), ("own", 0, {"times-3": "home"}))
        self.assertEqual(self.pick("batch-a", 20, few), [])
        mark.write_text(f"{time.time() - cb.FEW_S - 1}\n")
        with mock.patch.object(cb, "LOOK", 2):   # a pick that did not see the whole queue does not know
            self.assertEqual(self.pick("batch-b", 20, ["times-5", "times-6", "times-7"]), [])
        self.assertEqual(self.pick("batch-c", 20, few), ["times-1", "times-2"])
        self.assertFalse(mark.exists())
        self.assertEqual(self.pick("batch-d", 20, ["times-8"]), [])   # the next few wait their time
        self.pick("batch-e", 20, [f"times-{n}" for n in range(10, 20)])
        self.assertFalse(mark.exists())

    def test_what_an_older_burn_left_for_home_as_too_few_is_the_clouds(self):
        (cb.root() / "home_only.json").write_text(json.dumps({"times-1": [int(time.time() + 999), cb.TOO_FEW, cb.RULE]}))
        self.assertEqual(self.home(["times-1"])[2], {})

    def test_nothing_due_is_refused_as_at_the_launch(self):
        lines = [("times-1", "path", "p"), ("times-2", "quickset", "why"), ("times-3", "path", "p")]
        with mock.patch.object(launch_checks, "lines_for", lambda ids: lines), \
             mock.patch.object(annotate_check, "nothing_due_id", lambda pid: int(pid == "times-3")):
            self.assertEqual(cb.refused_at_home(["times-1", "times-2", "times-3"]), {"times-2", "times-3"})

    def test_a_page_on_disk_is_not_opened_to_keep_its_puzzle_home(self):
        import scan_crop
        opened = []
        with mock.patch.object(scan_crop, "has_gale_doc", lambda p: True), \
             mock.patch.object(scan_crop, "held_page", lambda pid, puzzle: self.dir / "page.pdf"), \
             mock.patch.object(annotate_check, "no_page_image", lambda p: opened.append(p)):
            self.assertTrue(cb.page_held("times-1", {}))
        self.assertEqual(opened, [])

    def why(self, puzzle, **more):
        path = self.dir / "p.json"
        path.write_text("{}")
        said = {"posts": False, "no_image": True, "path": path, **more}
        with mock.patch.object(puzzle_paths, "find", lambda pid: said["path"]), \
             mock.patch.object(puzzle_io, "read_puzzle_file", lambda p: puzzle), \
             mock.patch.object(corroborate, "needs_posts", lambda pid: said["posts"]), \
             mock.patch.object(post_index, "entries", lambda posts: {}), \
             mock.patch.object(annotate_check, "no_page_image", lambda p: said["no_image"]), \
             mock.patch.object(cb, "page_unasked", (lambda p: False) if said["no_image"] else cb.page_unasked), \
             mock.patch.dict(os.environ, {"CT_MAIN_CHECKOUT": str(self.dir)}):
            return cb.home_only("times-1")

    def test_what_is_lent(self):
        plain = {"entries": [{"clue": {"text": "x"}}]}
        self.assertIsNone(self.why(plain))
        self.assertIn("blog", self.why(plain, posts=True))   # the index does not read
        with mock.patch.object(corroborate, "may_have_post", lambda pid: True), \
             mock.patch.object(corroborate, "_posts", {"ids": {"times-1": [7]}}):
            with mock.patch.object(cb, "solves", lambda pid: False):
                self.assertIsNone(self.why(plain))   # its result is compared with the post here
            # One that lacks answers is home's only while the reader of its post would fill it.
            import apply_blog_answers
            filed = {**plain, "id": "independent-1"}
            with mock.patch.object(cb, "solves", lambda pid: True):
                with mock.patch.object(apply_blog_answers, "would_file", lambda p: True):
                    self.assertEqual(self.why(filed), cb.POST_GIVES)
                with mock.patch.object(apply_blog_answers, "would_file", lambda p: False):
                    self.assertIsNone(self.why(filed))   # tried: it gives no more
                # The runner that has the post tried it: none is opened here.
                with mock.patch.object(apply_blog_answers, "would_file", side_effect=AssertionError("a post is opened")):
                    for gives, want in ((True, cb.POST_GIVES), (False, None)):
                        with mock.patch.object(cb, "FACTS", {"times-1": {"solves": True, "post": gives, "page_unasked": True, "scan": False}}):
                            self.assertEqual(cb.home_only("times-1"), want)
                # Nothing is told by an older copy than the one the runner judged: git's copy of that one is read, and
                # without it the puzzle waits for the tree, which is not remembered.
                for said, gives, want in (({"page_unasked": True, "scan": False}, False, None),
                                          ({"page_unasked": True, "scan": False}, True, cb.BEHIND),
                                          ({"post": False, "page_unasked": False, "scan": True}, False, cb.PAGE)):
                    read = []
                    with mock.patch.object(cb, "FACTS", {"times-1": {"solves": True, "blob": "newer", **said}}), \
                         mock.patch.object(cb, "blob_here", lambda pid: "older"), \
                         mock.patch.object(cb, "git", lambda *a: json.dumps({"id": "independent-1", "new": a[-1]})), \
                         mock.patch.object(cb, "page_held", lambda pid, p: read.append(p["new"]) or True), \
                         mock.patch.object(apply_blog_answers, "would_file", lambda p: read.append(p["new"]) or gives):
                        self.assertEqual(self.why(filed, no_image=want != cb.PAGE), want, said)
                    self.assertEqual(read, ["newer"], said)
                gone = mock.patch.object(cb, "git", side_effect=subprocess.CalledProcessError(128, "git"))
                for said in ({"post": True, "page_unasked": True, "scan": False}, {"page_unasked": True, "scan": False},
                             {"post": False, "page_unasked": False, "scan": True}):
                    with mock.patch.object(cb, "FACTS", {"times-1": {"solves": True, "blob": "newer", **said}}), \
                         mock.patch.object(cb, "blob_here", lambda pid: "older"), gone, \
                         mock.patch.object(apply_blog_answers, "would_file", side_effect=AssertionError("an old copy is read")):
                        self.assertEqual(self.why(filed), cb.BEHIND, said)
                with mock.patch.object(cb, "FACTS", {"times-1": {"solves": True, "blob": "newer", "post": True}}), \
                     mock.patch.object(cb, "blob_here", lambda pid: "older"):
                    whose = cb.Whose()
                    self.assertEqual(whose.ask("times-1"), cb.BEHIND)
                    whose.save()
                    self.assertIsNone(cb.Whose().known("times-1"))
        self.assertIsNone(self.why({"entries": [{"annotation": {}}, {"annotation": {"x": 1}, "solution": "A"}]}))
        # A preamble nobody has read is read by the batch; a second reading, asked for here, is home's.
        report = {**plain, "preambleReport": {"from": "blog", "text": "Read me", "url": "https://x.test"}}
        ask = self.dir / "times-1.ask"
        with mock.patch.object(read_preamble, "ask_path", lambda pid: ask):
            for puzzle in ({**plain, "preamble": "Read me"}, {**plain, "preamble": "Read me", "preambleGrants": []}, report):
                self.assertIsNone(self.why(puzzle))
            ask.write_text("{}")
            self.assertEqual(self.why({**plain, "preamble": "Read me", "preambleGrants": []}), cb.UNREAD_PREAMBLE)
        self.assertTrue(self.why(plain, path=None))
        fills = self.dir / ".failed_fills"   # an earlier run's fill goes with it (push_kept)
        fills.mkdir()
        (fills / "times-1.json").write_text("{}")
        (fills / "times-1.reuse").write_text("asked\n")
        with mock.patch.object(kept_fill, "current", lambda pid: "asked"):
            self.assertIsNone(self.why(plain))

    def test_one_pick_fills_several_batches(self):
        with mock.patch.object(cb, "pick", lambda batch, size, queue: (self.lend(batch, *queue[:size]), queue[:size])[1]):
            got = cb.pick_many("batch-a", 3, 2, [f"times-{n}" for n in range(1, 6)])
        self.assertEqual(got, [("batch-a", ["times-1", "times-2"]), ("batch-a-b", ["times-3", "times-4"]), ("batch-a-c", ["times-5"])])
        self.assertTrue(cb.holds("times-5", "batch-a-c") and cb.holds("times-1", "batch-a"))
        self.assertEqual({b: r["ids"] for b, r in cb.batches().items()}, dict(got))

    def test_one_with_a_page_image_is_lent_only_while_nothing_asks_for_a_look_at_it(self):
        def why(first=None, **more):
            clues = ("Animal in the garden running wild (6)", "Quiet study is put away (4)", "Small bird left after tea (5)")
            entries = [{"number": n, "direction": "across", "clue": {"text": text[:-4], "enumeration": text[-2]}}
                       for n, text in enumerate(clues, 1)]
            entries[0].update(first or {})
            return self.why({"id": "times-1", "series": "times", "entries": entries, **more}, no_image=False)
        self.assertIsNone(why())
        self.assertIsNone(why({"annotation": {"x": 1}}))
        self.assertIn("page image", why({"clue": {"text": ""}}) or "")
        begun = {"solution": "ANIMAL"}
        for first in ({"annotationWithheld": {"why": "garbled"}},
                      {"alsoLeads": [{"clue": {"text": "x"}, "annotationWithheld": {"why": "garbled"}}]}):
            self.assertIsNone(why(first), first)   # all of it is still to be solved: the damaged clue goes along
            self.assertIn("page image", why({**begun, **first}) or "", first)
        with mock.patch.object(provenance, "set_aside", lambda puzzle: ["1-across"]):
            self.assertIn("page image", why() or "")
        with mock.patch.object(clue_cutoff, "suspects", lambda puzzle: {"1-across": "cut short"}):
            self.assertIsNone(why())
            self.assertIn("page image", why(begun) or "")

    def test_a_solve_away_from_the_page_is_told_which_clues_may_be_misprinted(self):
        import solve_packet
        entries = [{"number": n, "direction": "across", "length": 4, "clue": {"text": text}, **more} for n, text, more in (
            (1, "Animal in", {}), (2, "Small bird", {"annotationWithheld": {"why": "the clue is garbled"}}), (3, "Quiet study", {}))]
        puzzle = {"id": "times-1", "name": "Times 1", "dimensions": {"cols": 9, "rows": 9}, "entries": entries}
        with mock.patch.object(clue_cutoff, "suspects", lambda puzzle: {"1-across": "it stops short"}), \
             mock.patch.object(solve_packet, "crossing_map", lambda entries: {}):
            self.assertNotIn("misprinted", solve_packet.packet(puzzle))   # at home the page is opened
            with mock.patch.dict(os.environ, {annotate_check.SCAN_AT_HOME_ENV: "times-1"}):
                said = solve_packet.packet(puzzle)
        self.assertIn("2 clue(s) below may be misprinted", said)
        self.assertEqual(said.count("    may be misprinted: "), 2)
        self.assertIn("may be misprinted: it stops short", said)

    def test_a_clue_withheld_away_from_its_page_is_due_again_at_home(self):
        self.lend("batch-a", jobs=[solve("times-1"), hints("times-2", "times-3")])
        said = []

        def run(cmd, **_):
            said.append(Path(cmd[-1]).read_text())
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        with mock.patch.dict(os.environ, {"CT_CLOUD_WORKER": "cloud_worker"}), \
             mock.patch.object(cb, "has_page_image", lambda pid: pid != "times-3"):
            self.assertTrue(cb.send("batch-a", ["times-1", "times-2", "times-3"], run))
        self.assertIn("RUN opus medium scan:times-1,times-2 times-1 hint:times-2,times-3\n", said[0])
        plain = {"withheld": "no word of the clue defines the answer"}
        ann = json.dumps({"1-across": {"withheld": "garbled"}, "2-down": {"def": "x"}, "3-down": None, "4-down": plain}).encode()
        solo, bag = cb.batches()["batch-a"]["jobs"]
        cb.store(solo, {"rc": b"0", "ann.json": ann})
        cb.store(bag, {"rc": b"0", "ann/times-2.json": ann, "ann/times-3.json": ann})
        there = cb.root() / "in"
        self.assertEqual((there / "times-2" / "scan").read_text(), "times-2\n")
        self.assertEqual((there / "times-2" / "ann" / "times-3.json").read_bytes(), ann)
        for file in (there / "times-1" / "ann.json", there / "times-2" / "ann" / "times-2.json"):
            got = json.loads(file.read_text())
            entry = {"number": 1, "direction": "across", "clue": {"text": "Grbled"}}
            note = puzzle_io.withheld_note(entry=entry, **apply_annotations.take_withheld(file, got)["1-across"])
            self.assertEqual(note, {"why": "garbled", "clue": "Grbled", "recheck": puzzle_io.RECHECK_SCAN})
            self.assertEqual(got, {"1-across": None, "2-down": {"def": "x"}, "3-down": None, "4-down": None})
            self.assertNotIn("recheck", json.loads(file.read_text())["4-down"])   # a page cannot mend it: withheld, as at home
            entry["annotationWithheld"] = note
            self.assertTrue(puzzle_io.withheld_recorded(entry))
            self.assertFalse(puzzle_io.withheld_stands(entry))
            with mock.patch.object(annotate_check, "refused_due", lambda puzzle: {}):
                self.assertIn("Open the scan first", annotate_check.recheck_view({"id": "times-1", "entries": [entry]}, None)["1-across"])

    def test_one_held_as_its_clues_alone_is_lent_when_its_record_is_all_a_solve_reads(self):
        def why(record, **more):
            with mock.patch.object(clues_only, "read", lambda pid: record):
                return self.why(None, path=None, **more)

        def book(by, series="book", **more):
            return {"id": f"{series}-9062", "series": series, "number": 9062, "source": {"acquiredBy": by}, "clues": {}, **more}
        self.assertIsNone(why(book("tools/acquire_book.py")))
        self.assertIsNone(why(book("tools/acquire_book.py", cluesUnplaced=True, preamble="Enter them jigsaw-wise")))
        self.assertIn("kept at home", why(book("tools/fetch_nation.py", "nation")))   # rebuilt from its saved page
        self.assertIn("kept at home", why(book("tools/genius_puzzles.py", "genius", cluesUnplaced=True)))   # its PDF's grid
        self.assertIn("blog", why(book("tools/acquire_book.py"), posts=True))
        self.assertIn("page image", why(book("tools/acquire_book.py"), no_image=False))
        self.assertEqual(why(None), "no file")

    def test_the_cold_hold_is_asked_of_one_held_as_its_clues_alone(self):
        with mock.patch.object(puzzle_paths, "find_listed", lambda pid: pid == "times-1" or None), \
             mock.patch.object(clues_only, "find", lambda pid: pid == "book-1" or None), \
             mock.patch.object(prereset_plan, "cold_held_many", lambda ids: list(ids)):
            self.assertEqual(cb.cold_held(["times-1", "book-1", "gone-1"]), {"times-1", "book-1"})

    def test_a_series_with_blog_posts_is_lent_when_the_read_index_names_none_of_the_puzzle(self):
        def may(pid, entries, ids):
            with mock.patch.object(post_index, "entries", lambda posts: entries), \
                 mock.patch.object(corroborate, "_posts", {}), \
                 mock.patch.object(corroborate, "_fifteensquared_index", lambda: ids):
                return corroborate.may_have_post(pid)
        read, ids = {"7": ["t", "l", "s"]}, {"independent-1": [7]}
        self.assertFalse(may("independent-2", read, ids))
        self.assertTrue(may("independent-1", read, ids))
        self.assertTrue(may("independent-2", {}, ids))   # no manifest, or an empty one
        self.assertTrue(may("independent-2", read, {}))
        self.assertFalse(may("times-1", {}, {}))

        def broken(posts):
            raise ValueError("torn")
        with mock.patch.object(post_index, "entries", broken):
            self.assertTrue(corroborate.may_have_post("independent-2"))
        with mock.patch.object(corroborate, "may_have_post", lambda pid: False):
            self.assertIsNone(self.why({"entries": []}, posts=True))

    def test_what_was_remembered_under_another_rule_is_asked_again(self):
        until = time.time() + 999
        (cb.root() / "home_only.json").write_text(json.dumps({"times-1": [until, "old"], "times-2": [until, "now", cb.RULE, ""],
                                                              "times-3": [until, "unmarked", cb.RULE]}))
        self.assertEqual([cb.Whose().known(p) for p in ("times-1", "times-2", "times-3")], [None, "now", None])

    def test_what_is_remembered_holds_while_the_file_is_as_it_was(self):
        path = self.dir / "times-1.json"
        path.write_text("{}")
        with mock.patch.object(puzzle_paths, "find_listed", lambda pid: path):
            whose = cb.Whose()
            with mock.patch.object(cb, "home_only", lambda pid: "why"):
                whose.ask("times-1")
            whose.save()
            self.assertEqual(cb.Whose().known("times-1"), "why")
            blob = cb.file_mark("times-1")
            self.assertEqual(blob, "9e26dfeeb6e641a33dae4961196235bdb965b21b")   # git's own for these bytes
            for named, said in ((blob, "why"), ("another", None)):   # the runner's facts name the same blob
                with mock.patch.object(cb, "FACTS", {"times-1": {"blob": named}}):
                    self.assertEqual(cb.Whose().known("times-1"), said)
            path.write_text('{"filled": 1}')
            self.assertIsNone(cb.Whose().known("times-1"))

    def test_an_unread_preamble_is_asked_about_again_within_the_hour(self):
        whose = cb.Whose()
        for pid, why in (("times-3", cb.UNREAD_PREAMBLE), ("times-4", "it has a page image to read")):
            with mock.patch.object(cb, "home_only", lambda pid, why=why: why):
                whose.ask(pid)
        self.assertLessEqual(whose.memo["times-3"][0], whose.now + cb.REFUSED_S)
        self.assertGreater(whose.memo["times-4"][0], whose.now + cb.REFUSED_S)

    def test_a_page_image_is_a_certain_no_only_when_the_pages_were_asked(self):
        import downloads
        import edition_commit
        import scan_crop
        from provenance import OCR_CHANNELS
        read = {"id": "times-1", "entries": [], "source": {"retrievedFrom": min(OCR_CHANNELS)}}
        for off, away, crop, want in ((False, True, True, True), (True, False, False, True), (True, False, True, False),
                                      (True, True, False, False)):
            with mock.patch.object(edition_commit, "off_a_scan", lambda p, off=off: off), \
                 mock.patch.object(scan_crop, "has_gale_doc", lambda p: False), \
                 mock.patch.object(downloads, "share_unreachable", lambda away=away: away), \
                 mock.patch.object(scan_crop, "can_crop", lambda pid, crop=crop: crop):
                self.assertIs(annotate_check.no_page_image(read), want, (off, away, crop))


class Home(Case):
    """What the burn may start at home, and when that is everything."""

    def test_home_starts_what_the_cloud_cannot_take_and_nothing_else(self):
        queue = [f"times-{n}" for n in range(9)]
        (self.dir / "runs").mkdir()
        (self.dir / "runs" / "times-3.sid").touch()
        cb.log("sent", "batch-z", "times-4")   # it came back undone: the cloud's again
        cb.log("not-landed", "batch-z", "times-4")
        cb.log("sent", "batch-z", "times-5")   # landed, and a clue of it is due again: any batch's
        cb.log("landed", "batch-z", "times-5")
        cb.log("sent", "batch-z", "times-6")   # changed at home while it was out: the cloud's run did not fail
        cb.log("moved", "batch-z", "times-6")
        looks = []
        with mock.patch.dict(os.environ, {"CT_BURN_RUNS": str(self.dir / "runs")}):
            for _ in range(2):
                got = self.home(queue, only={"times-1"}, looks=looks)
                self.assertEqual(got, ("own", 0, {"times-1": "home", "times-3": cb.BEGUN}))
            self.assertEqual(sorted(looks), [p for p in queue if p != "times-3"], "each read once")
            # The count is by the same rule, and a pick takes what it calls the cloud's.
            self.assertEqual(cb.count(queue), {"": 7, "home": 1, cb.BEGUN: 1})
            self.assertEqual(self.pick("batch-a", 9, queue, home={"times-1"}), [f"times-{n}" for n in (0, 2, 4, 5, 6, 7, 8)])

    def test_home_hears_why_and_the_log_once_an_hour(self):
        cb.main(["batches", "2", "4"])
        whose = cb.Whose()
        whose.note(["times-1", "times-2"], "it has a page image to read", 99)
        whose.note(["times-3"], cb.REFUSES, 99)
        whose.note(["times-4"], "", 99)
        whose.save()
        for want in ("cloud: 3 of 4 ready puzzles are home's; 2: it has a page image to read; 1: " + cb.REFUSES, ""):
            self.said.truncate(0), self.said.seek(0)
            with mock.patch.object(sys, "stdin", io.StringIO("times-1 times-2 times-3 times-4")), mock.patch.object(cb, "use_facts"), \
                 mock.patch.object(cb, "whole", lambda ids: {"times-2"} & set(ids)), contextlib.redirect_stderr(io.StringIO()) as err:
                cb.main(["home"])
            self.assertEqual(self.said.getvalue().splitlines(), ["own 0", "times-1", "times-2 whole", "times-3 refused"])
            self.assertEqual(err.getvalue().strip(), want)

    def test_the_status_counts_the_batches_that_make_up_for_home(self):
        cb.main(["batches", "3"])
        (cb.root() / "extra").write_text("2\n")
        self.assertEqual((cb.wanted(), cb.status()), (5, "0 of 5 batches out, 0 puzzles there, 0 back/h, 0 landed/h"))
        (cb.root() / "extra").write_text("3\n")
        self.assertEqual((cb.wanted(), cb.status()),
                         (6, "0 of 6 batches out, 0 puzzles there, 0 back/h, 0 landed/h, the most the setting allows"))
        cb.main(["batches", "0"])
        self.assertEqual(cb.wanted(), 0)

    def test_a_session_that_would_not_start_is_tried_again_and_ever_later(self):
        now = time.time()
        for n, wait in enumerate((cb.RETRY_S, 2 * cb.RETRY_S, 4 * cb.RETRY_S, cb.REST_S, cb.REST_S)):
            for pid in ("times-1", "times-2"):   # one batch, whatever it held
                cb.log("freed", f"batch-{n}", pid, why="not sent")
            self.assertTrue(cb.resting(now + wait - 5), n)
            self.assertFalse(cb.resting(now + wait + 5), n)
        cb.log("sent", "batch-9", "times-1")
        self.assertFalse(cb.resting(now))

    def test_what_there_was_no_time_to_read_is_told(self):
        with mock.patch.object(cb, "HOME_S", -1):
            self.assertEqual(self.home(["times-1", "times-2"], only={"times-2"}), ("own", 2, {}))
        self.assertEqual(self.home(["times-1", "times-2"], only={"times-2"}), ("own", 0, {"times-2": "home"}))

    def batches(self, *took, now=100_000):
        """A log of batches sent a minute apart, each first back after so many seconds (None: nothing yet)."""
        for n, secs in enumerate(took):
            for what, at in (("sent", now + n * 60), ("home", secs and now + n * 60 + secs)):
                if at:
                    with mock.patch.object(time, "time", lambda at=at: at):
                        cb.log(what, f"batch-{n}", f"times-{n}")

    def test_the_setting_alone_gives_home_everything(self):
        self.assertIn("setting", cb.not_taking())
        self.assertEqual(cb.home(["times-1"])[0], "all")
        cb.main(["batches", "2"])
        self.assertEqual(cb.not_taking(), "")   # nothing on record against it
        self.assertEqual(cb.home([])[0], "own")
        cb.log("sent", "batch-a", "times-1")
        cb.log("freed", "batch-b", "times-2", why="not sent")
        self.assertIn("not start", cb.not_taking())
        self.assertEqual(self.home(["times-1"]), ("own", 0, {}))   # said, and what waits for the cloud goes on waiting
        self.assertIn("the cloud takes no work: the last", cb.status())
        cb.log("sent", "batch-c", "times-3")
        self.assertEqual(cb.not_taking(), "")
        cb.main(["pick-failed", "batch-d"])
        self.assertIn("not start", cb.not_taking())

    def test_a_batch_that_brings_nothing_is_said_until_one_does(self):
        cb.main(["batches", "2"])
        self.batches(100, 200, 100, 100, 100, None)   # the last sent at 100300; three times 200 s is its limit
        cb.note_poll(True, 100_300 + 600)
        self.assertEqual(cb.not_taking(), "")
        cb.note_poll(True, 100_300 + 601)
        self.assertIn("batch-5 brought nothing", cb.not_taking())
        cb.log("sent", "batch-6", "times-6")   # one more that may do no better says nothing yet
        self.assertIn("batch-5 brought nothing", cb.not_taking())
        cb.log("home", "batch-6", "times-6")
        self.assertEqual(cb.not_taking(), "")

    def test_silence_nobody_listened_to_is_none(self):
        cb.main(["batches", "2"])
        self.batches(100, 100, 100, 100, 100, None)
        self.assertEqual(cb.not_taking(), "")   # the burn was paused: its branches were never looked at
        cb.note_poll(True, 100_310)
        self.assertEqual(cb.not_taking(), "")
        cb.note_poll(False, 100_310 + 301)
        self.assertIn("could not be read", cb.not_taking())
        cb.note_poll(True, 100_310 + 302)
        self.assertIn("batch-5", cb.not_taking())

    def test_with_little_to_go_by_a_batch_has_its_whole_time(self):
        cb.main(["batches", "2"])
        self.batches(100, None)
        cb.note_poll(True, 100_060 + 3600)
        self.assertEqual(cb.not_taking(), "")
        cb.note_poll(True, 100_061 + cb.HOURS * 3600)
        self.assertIn("batch-1", cb.not_taking())

    def test_a_batch_given_back_whole_is_one_that_brought_nothing(self):
        cb.main(["batches", "2"])
        self.batches(100, None)
        cb.log("freed", "batch-1", "times-1", why="its run was cut off")
        self.assertIn("batch-1", cb.not_taking())


class Page(unittest.TestCase):
    def test_a_puzzle_is_the_clouds_until_a_clue_asks_for_its_page(self):
        import puzzle_io

        def puzzle(**second):
            return {"id": "times-1", "entries": [
                {"number": n, "direction": "across", "length": 5, "clue": {"text": text, "enumeration": "5"}, **more} for n, text, more in (
                    (1, "Bird seen at sea on Tuesday", {"annotation": {}}), (2, "Tree that some of us hear about", second))]}

        def held(why, **more):
            return {puzzle_io.WITHHELD: {"why": why, "clue": "Tree", **more}}
        whole = [{k: v for k, v in e.items() if k != "annotation"} for e in puzzle(**held("the clue is cut short"))["entries"]]
        self.assertTrue(cb.page_unasked({**puzzle(), "entries": whole}))
        for want, second in ((True, {}), (True, held("no wordplay gives the K")), (True, held("no answer yet", recheck="its solve is still to come")),
                             (False, held("the clue is cut short")), (False, held("no wordplay", recheck=puzzle_io.RECHECK_SCAN))):
            self.assertEqual(cb.page_unasked(puzzle(**second)), want, second)


class Pictures(Case):
    """A puzzle that reads its page is lent only where the setting says so, with the pictures of that page."""

    def remember(self, *ids, why=cb.PAGE):
        whose = cb.Whose()
        whose.note(ids, why, 9999)
        whose.save()

    def send(self, *ids, cut=lambda pid: ["a.png"], sync=lambda: 1):
        """What send answers, and the tasks it started."""
        said = []

        def run(cmd, **_):
            said.append(Path(cmd[-1]).read_text())
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        self.lend("batch-a", *ids)
        with mock.patch.dict(os.environ, {"CT_CLOUD_WORKER": "cloud_worker"}), \
             mock.patch.object(cb, "has_page_image", lambda pid: True), \
             mock.patch.multiple(cloud_pictures, pictures=cut, sync=sync):
            return cb.send("batch-a", list(ids), run), said

    def test_it_is_off_until_set_for_some_or_all(self):
        self.remember("times-1", "times-2")
        self.remember("times-3", why=cb.BEGUN)

        def whose():
            return [cb.Whose().known(f"times-{n}") for n in (1, 2, 3)]
        self.assertEqual(whose(), [cb.PAGE, cb.PAGE, cb.BEGUN])
        cb.main(["pictures", "times-1"])
        self.assertEqual(whose(), [cb.NOT_CUT, cb.PAGE, cb.BEGUN])
        cb.main(["pictures", "all"])
        self.assertEqual(whose(), [cb.NOT_CUT, cb.NOT_CUT, cb.BEGUN])
        cb.main(["pictures", "off"])
        self.assertEqual(whose(), [cb.PAGE, cb.PAGE, cb.BEGUN])

    def test_a_pick_takes_only_what_is_cut_already(self):
        """2026-12-29: two batches cut their own, 64 puzzles, and nothing else went to the cloud for 17 minutes."""
        def cut(pid):
            with (self.dir / "asked").open("a") as f:   # a cut is a process of its own
                f.write(f"{pid}\n")
            path = self.dir / f"{pid}.png"
            path.write_bytes(b"")
            return [] if pid == "times-2" else [path]
        def asked():
            return sorted((self.dir / "asked").read_text().split())
        ids = ["times-1", "times-2", "times-3", "times-4"]
        self.remember(*ids[:3])
        self.remember("times-4", why="")
        cb.main(["pictures", "all"])
        self.lend("batch-z", "times-3")
        with mock.patch.object(cloud_pictures, "pictures", cut):
            self.assertEqual(cb.cut_pictures(ids), 1)
            self.assertEqual(asked(), ["times-1", "times-2"])   # not one that is out, nor one that needs none
            self.assertEqual([cb.Whose().known(p) for p in ids], ["", cb.NO_PICTURE, cb.NOT_CUT, ""])
            self.assertEqual(cb.cut_pictures(ids), 0)
            (self.dir / "times-1.png").unlink()   # cleared away to make room
            self.assertEqual(cb.Whose().known("times-1"), cb.NOT_CUT)
            self.assertEqual(cb.cut_pictures(ids), 1)
        self.assertEqual(asked(), ["times-1", "times-1", "times-2"])

    def test_what_code_alone_makes_ready_is_no_run_here(self):
        """2026-12-29: 77 puzzles waited for answers their cached posts gave, and each could go only through a run here."""
        import apply_blog_answers
        asked = []

        def file_cached(pids, log):
            asked.extend(pids)
            if pids == ["times-3"]:
                raise ValueError("a damaged post")
            return [] if pids == ["times-2"] else pids
        ids = [f"times-{n}" for n in range(1, 7)]
        self.remember(*ids[:4], why=cb.POST_GIVES)
        self.remember("times-5", why="")
        self.remember("times-6", why=cb.BEGUN)
        self.lend("batch-z", "times-4")
        # All of them in one go, however long it takes: each start of it costs minutes on a busy disk.
        with mock.patch.object(apply_blog_answers, "file_cached", file_cached), mock.patch.object(cb, "HOME_S", -1), \
             contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(list(cb.file_posts(ids)), ["times-1"])
        self.assertEqual(asked, ["times-1", "times-2", "times-3"])
        self.assertEqual([cb.Whose().known(p) for p in ids[1:3]], [cb.POST_UNFILED] * 2)
        self.assertEqual([cb.KINDS.get(why) for why in (cb.POST_GIVES, cb.NOT_CUT, cb.BEHIND, cb.POST_UNFILED)], ["waits"] * 3 + [None])

    def test_the_session_is_told_whose_pictures_it_has(self):
        self.remember("times-1")
        cb.main(["pictures", "all"])
        ok, [brief] = self.send("times-1", "times-2")
        self.assertTrue(ok)
        self.assertIn("RUN opus medium scan:times-2 picture:times-1 times-1 times-2\n", brief)
        self.assertIn("1. /home/user/cryptic-teacher/tools/cloud_run.sh start", brief)   # it starts in the folder above
        self.assertEqual([j.get("picture") for j in cb.batches()["batch-a"]["jobs"]], [["times-1"], None])
        self.assertEqual(cloud_pictures.wanted(), ["times-1"])
        cb.settle("landed", ["times-1"])
        self.assertEqual(cloud_pictures.wanted(), [])

    def test_one_that_cannot_be_cut_is_homes_and_the_rest_go(self):
        self.remember("times-1")
        cb.main(["pictures", "all"])
        ok, [brief] = self.send("times-1", "times-2", cut=lambda pid: [])
        self.assertTrue(ok)
        self.assertNotIn("times-1", brief)
        self.assertFalse(cb.leased("times-1"))
        self.assertEqual(cb.Whose().known("times-1"), cb.NO_PICTURE)

    def test_a_batch_whose_pictures_cannot_be_sent_starts_no_session(self):
        def refused():
            raise cloud_pictures.NotPrivate("it reads public")
        self.remember("times-1")
        cb.main(["pictures", "all"])
        self.assertEqual(self.send("times-1", "times-2", sync=refused), (False, []))
        self.assertFalse(cb.leased("times-1") or cb.leased("times-2") or cb.batches())
        self.assertEqual(cb.Whose().known("times-1"), cb.NO_PICTURE)
        self.assertIn("it reads public", self.said.getvalue())

    def sync(self, answer, **how):
        """The git commands of a sync when GitHub answers `answer` about the repository."""
        ran = []

        def run(cmd, **kw):
            ran.append(cmd)
            if "push" in cmd:
                return SimpleNamespace(returncode=0, stdout="", stderr="")
            return subprocess.run(cmd, **kw)
        got = SimpleNamespace(returncode=0 if answer else 1, stdout=json.dumps(answer), stderr="")
        with mock.patch.object(gitio, "gh", lambda args, **_: got), \
             mock.patch.object(cloud_pictures, "pictures", lambda pid: [self.dir / f"{pid}.png"]):
            try:
                cloud_pictures.sync(run, **how)
            except cloud_pictures.NotPrivate:
                pass
        return [c for c in ran if "push" in c]

    def test_only_a_repository_that_reads_private_is_pushed_to(self):
        name = "someone/pages"
        private = {"full_name": name, "private": True, "visibility": "private"}
        (self.dir / "times-1.png").write_bytes(b"\x89PNG one")
        self.lend("batch-a", jobs=[{**solve("times-1"), "picture": ["times-1"]}, solve("times-2")])
        self.assertEqual(self.sync(private), [])   # home's file names no repository
        (cb.root() / "pictures-repo").write_text(name + "\n")
        for answer in ({}, {**private, "private": False}, {**private, "visibility": "public"}, {"full_name": name},
                       {**private, "full_name": "ptarjan/cryptic-teacher"}):
            self.assertEqual(self.sync(answer), [])
        [push] = self.sync(private)
        self.assertEqual(push[-2], f"https://github.com/{name}.git")
        self.assertEqual(self.sync(private), [])   # nothing changed

        def held():
            return subprocess.run(["git", "--git-dir", str(cb.root() / "sources.git"), "ls-tree", "-r", "--name-only", "master"],
                                  capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(held(), ["pictures/times-1.png"])
        cb.settle("landed", ["times-1"])
        self.assertEqual(len(self.sync(private)), 1)   # what landed is taken out, of the history too
        self.assertEqual(held(), [])
        self.assertEqual(subprocess.run(["git", "--git-dir", str(cb.root() / "sources.git"), "rev-list", "--count", "master"],
                                        capture_output=True, text=True, check=True).stdout.strip(), "1")


class Sending(Case):
    def send(self, rc):
        said = []

        def run(cmd, **_):
            said.append((cmd, Path(cmd[-1]).read_text()))
            return SimpleNamespace(returncode=rc, stdout="", stderr="no routine")
        with mock.patch.dict(os.environ, {"CT_CLOUD_WORKER": "cloud_worker", "CT_MAIN_CHECKOUT": "/repo"}):
            return cb.send("batch-a", ["times-1", "times-2"], run), said

    def test_a_session_gets_its_ids_and_nothing_of_home(self):
        self.lend("batch-a", "times-1", "times-2", until=time.time() + 60)
        ok, [(cmd, brief)] = self.send(0)
        self.assertTrue(ok)
        self.assertEqual(cmd[:4], ["cloud_worker", "send", "--repo", "/repo"])
        self.assertIn("--guarded", cmd)
        self.assertIn("start batch-a RUN opus medium times-1 times-2\n", brief)
        self.assertNotIn(str(Path.home()), brief)
        self.assertNotRegex(brief, r"@|/data|/Users|/Volumes")
        self.assertGreater(cb.lease_of("times-1")[0], time.time() + cb.HOURS * 3600 - 60)

    def test_a_batch_with_kept_work_says_so_and_one_not_sent_leaves_no_branch(self):
        dropped = []
        with mock.patch.object(cb, "push_kept", lambda batch, ids: True), mock.patch.object(cb, "drop_kept", dropped.append):
            self.lend("batch-a", "times-1", "times-2", until=time.time() + 60)
            _, [(_, brief)] = self.send(1)
            self.assertEqual(dropped, ["batch-a"])
            self.lend("batch-a", "times-1", "times-2", until=time.time() + 60)
            self.assertTrue(self.send(0)[0])
        self.assertIn("start batch-a RUN opus medium kept times-1 times-2\n", brief)
        self.assertEqual(dropped, ["batch-a"])
        self.assertTrue(cb.batches()["batch-a"]["kept"])

    def test_a_batch_whose_kept_work_cannot_be_pushed_waits_for_the_next_pick(self):
        dropped = []

        def stalled(batch, ids):
            raise subprocess.TimeoutExpired("git push", 300)
        self.lend("batch-a", "times-1", "times-2", until=time.time() + 60)
        with mock.patch.object(cb, "push_kept", stalled), mock.patch.object(cb, "drop_kept", dropped.append):
            self.assertEqual(self.send(0), (False, []))   # no session is started
        self.assertEqual(dropped, ["batch-a"])
        self.assertFalse(cb.leased("times-1") or cb.leased("times-2") or cb.batches())
        cb.main(["batches", "2"])
        self.assertEqual(cb.not_taking(), "")   # home does not take everything for it
        self.assertEqual(self.pick("batch-b", 1, ["times-1"]), ["times-1"])

    def test_a_bag_is_one_word_of_the_task_and_comes_under_its_first(self):
        self.lend("batch-a", jobs=[hints("times-3", "times-1", "times-2"), hints("times-4"), solve("times-5")])
        said = []

        def run(cmd, **_):
            said.append(Path(cmd[-1]).read_text())
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        with mock.patch.dict(os.environ, {"CT_CLOUD_WORKER": "cloud_worker"}):
            # The pool started times-3 meanwhile: the rest go without it.
            self.assertTrue(cb.send("batch-a", ["times-1", "times-2", "times-4", "times-5"], run))
        self.assertIn(" hint:times-1,times-2 hint:times-4 times-5\n", said[0])
        self.assertIn(": 4 crossword puzzles", said[0])
        self.assertEqual([cb.lead_of(f"times-{n}") for n in (1, 2, 4, 5)], ["times-1", "times-1", "times-4", "times-5"])

    def test_a_puzzle_with_no_blog_post_is_named_to_the_session_and_the_landing(self):
        self.lend("batch-a", "independent-1", "independent-2")
        said = []

        def run(cmd, **_):
            said.append(Path(cmd[-1]).read_text())
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        with mock.patch.dict(os.environ, {"CT_CLOUD_WORKER": "cloud_worker"}), \
             mock.patch.object(corroborate, "may_have_post", lambda pid: pid == "independent-2"):
            self.assertTrue(cb.send("batch-a", ["independent-1", "independent-2"], run))
        # The session is to wait for no post of either; that home has one of the second is for the landing.
        self.assertIn("RUN opus medium no-post:independent-1,independent-2 independent-1 independent-2\n", said[0])
        jobs = cb.batches()["batch-a"]["jobs"]
        self.assertEqual([j.get("post") for j in jobs], [None, ["independent-2"]])
        for job in jobs:
            cb.store(job, {"rc": b"0"})
        self.assertEqual([(cb.root() / "in" / f"independent-{n}" / "nopost").read_text() for n in (1, 2)],
                         ["independent-1\n", ""])

    def test_one_with_a_blog_post_is_homes_once_a_result_did_not_pass(self):
        with mock.patch.object(corroborate, "may_have_post", lambda pid: pid == "independent-2"):
            def known():
                return [cb.Whose().known(p) for p in ("independent-1", "independent-2")]
            for pid in ("independent-1", "independent-2"):
                cb.log("sent", "batch-a", pid)
                cb.log("not-landed", "batch-a", pid)
            self.assertEqual(known(), [None, cb.POST_HOME])
            cb.log("landed", "batch-b", "independent-2")
            self.assertEqual(known(), [None, None])

    def test_the_sessions_model_is_off_until_set_and_can_be_for_one_batch(self):
        def sent():
            self.lend("batch-a", "times-1", "times-2")
            _, [(cmd, brief)] = self.send(0)
            cb.settle("landed", ["times-1", "times-2"])
            self.assertIn("RUN opus medium", brief)   # the runs keep their own
            return cmd[cmd.index("--hours") + 2:cmd.index("--guarded")]
        self.assertEqual(sent(), [])
        cb.main(["session", "claude-haiku-5-5", "once"])
        self.assertEqual([sent(), sent()], [["--model", "claude-haiku-5-5"], []])
        cb.main(["session", "claude-haiku-5-5"])
        self.assertEqual([sent(), sent()], [["--model", "claude-haiku-5-5"]] * 2)
        self.assertEqual(cb.main(["session", "haiku"]), 2)
        cb.main(["session", "off"])
        self.assertEqual(sent(), [])

    def test_one_that_does_not_start_gives_them_back_and_rests(self):
        self.lend("batch-a", "times-1", "times-2")
        self.assertFalse(self.send(1)[0])
        self.assertEqual(self.freed(), ["times-1", "times-2"])
        self.assertFalse(cb.leased("times-1") or cb.batches())
        self.assertEqual(self.pick("batch-b", 1, ["times-9"]), [])
        self.assertEqual(self.pick("batch-b", 1, ["times-1"], now=time.time() + cb.REST_S + 9), ["times-1"])


class Intake(Case):
    def refused(self, files, job=None):
        with self.assertRaises(cb.Refused) as said:
            cb.read_result(job or solve("times-1"), files)
        return str(said.exception)

    def test_a_runs_own_files_are_taken(self):
        shard = min(cb.own_shards("times-1"))
        got = cb.read_result(solve("times-1"), {**result(), shard: ("100644", b"{}")})
        self.assertEqual(got[shard], b"{}")
        # What does not parse is the applier's to refuse, as a local run's is.
        self.assertEqual(cb.read_result(solve("times-1"), result(fill__json=b"{"))["fill.json"], b"{")

    def test_a_reading_of_its_own_preamble_is_taken(self):
        plain = ("100644", b"[]")
        for job in (solve("times-1"), hints("times-1", "times-2")):
            files = {**result(**({} if job["solve"] else {"fill__json": None, "ann__json": None})), "grants/times-1.json": plain}
            self.assertEqual(cb.read_result(job, files)["grants/times-1.json"], b"[]")
            self.assertIn("grants/times-3.json is not a file", self.refused({**files, "grants/times-3.json": plain}, job))

    def test_a_bags_files_are_taken_and_no_one_elses(self):
        bag, plain = hints("times-1", "times-2"), ("100644", b"{}")
        files = {**result(fill__json=None, ann__json=None), "ann/times-1.json": plain, "ann/times-2.json": plain,
                 "withdrawn/times-2.txt": plain, max(cb.own_shards("times-2")): plain}
        files["asked"] = ("100644", b"[]")
        self.assertEqual(set(cb.read_result(bag, files)), set(files))
        self.assertIn("ann/times-3.json is not a file", self.refused({**files, "ann/times-3.json": plain}, bag))
        # Its answers are held: a run on it has no fill to bring.
        self.assertIn("fill.json is not a file", self.refused({**files, "fill.json": plain}, bag))
        self.assertIn("no author", self.refused({k: v for k, v in files.items() if k != "by"}, bag))

    def test_anything_else_is_not(self):
        plain = ("100644", b"{}")
        for rel in ("files/puzzles/times/1900/times-1.json", "rows/tools/source_rows.py", "../x", "rows/../../x",
                    "tools/x.py"):
            self.assertIn("not a file a run leaves", self.refused({**result(), rel: plain}), rel)
        shard = min(cb.own_shards("times-1"))
        self.assertIn("not JSON", self.refused({**result(), shard: ("100644", b"{")}))
        self.assertIn("no plain file", self.refused({**result(), "log": ("120000", b"/etc/passwd")}))
        self.assertIn("no author", self.refused(result(by=None)))
        self.assertIn("by does not read", self.refused(result(by=b"somebody\n")))
        self.assertIn("base does not read", self.refused(result(base=b"--output=x")))
        self.assertIn("no rc", self.refused(result(rc=None)))
        self.assertIn("bytes", self.refused(result(log=b"x" * (cb.MOST_BYTES + 1))))
        self.assertIn("files", self.refused({**result(), **{f"x{n}": plain for n in range(50)}}))


class Origin(Case):
    """A real origin, and the branch as tools/cloud_run.sh pushes it."""

    def setUp(self):
        super().setUp()
        self.origin, self.repo = self.dir / "origin", self.dir / "repo"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "master", str(self.origin)], check=True)
        subprocess.run(["git", "clone", "-q", str(self.origin), str(self.repo)], check=True, capture_output=True)
        self.git("commit", "-q", "--allow-empty", "-m", "master")
        self.git("push", "-q", "origin", "HEAD:refs/heads/master")
        self.base = self.git("rev-parse", "HEAD").strip().encode()
        os.environ["CT_MAIN_CHECKOUT"] = str(self.repo)   # restored by Case's patch of the environment
        patch = mock.patch.object(cb, "REPO", self.repo)
        patch.start()
        self.addCleanup(patch.stop)

    def git(self, *args, **kw):
        return subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=x", "-c", "user.email=x@example.com", *args],
                              check=True, capture_output=True, text=True, **kw).stdout

    def push(self, batch, held, message="a result"):
        """The branch as one parentless commit of {pid: files}."""
        index = {**os.environ, "GIT_INDEX_FILE": str(self.dir / f"index-{len(held)}-{time.time_ns()}")}
        rows = ""
        for pid, files in held.items():
            for rel, (mode, data) in files.items():
                src = self.dir / "blob"
                src.write_bytes(data)
                rows += f"{mode} {self.git('hash-object', '-w', str(src)).strip()}\tresults/{pid}/{rel}\n"
        self.git("update-index", "--add", "--index-info", input=rows, env=index)
        tree = self.git("write-tree", env=index).strip()
        commit = self.git("commit-tree", tree, "-m", message).strip()
        self.git("push", "-q", "-f", "origin", f"{commit}:refs/heads/{cb.BRANCH}{batch}")

    def heads(self):
        return self.git("ls-remote", "origin", f"refs/heads/{cb.BRANCH}*").split()


class Files(Origin):
    """An origin with puzzle files."""

    def file(self, pid, **entry):
        path = self.repo / "puzzles" / "times" / "1900" / f"{pid}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"id": pid, "entries": [{"number": 1, "direction": "across", **entry}]}))

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "files")
        return self.git("rev-parse", "HEAD").strip()


class There(Files):
    """What master has already of a result's puzzles."""

    def master(self, **files):
        """Master as another has moved it, and this tree left where it was."""
        here = self.git("rev-parse", "HEAD").strip()
        for name, entry in files.items():
            self.file(name.replace("_", "-"), **entry)
        there = self.commit()
        self.git("push", "-q", "origin", f"{there}:refs/heads/master")
        self.git("reset", "-q", "--hard", here)
        cb.note_master(there)

    def test_answers_and_hints_master_has_are_not_landed(self):
        for pid in ("times-1", "times-2", "times-3", "times-4"):
            self.file(pid)
        base = self.commit()
        self.assertEqual(cb.there("solve", base, ["times-1"]), {})   # no poll has noted master
        self.master(times_1={"solution": "A"}, times_4={"solution": "A"})
        self.assertEqual(cb.there("solve", base, ["times-1", "times-2", "times-9"]), {"times-1": "moved"})
        with mock.patch.object(annotate_check, "nothing_due", lambda puzzle: True):
            self.assertEqual(cb.there("hint", base, ["times-3", "times-4"]), {"times-4": "landed"})
        with mock.patch.object(annotate_check, "nothing_due", lambda puzzle: False):
            self.assertEqual(cb.there("hint", base, ["times-4"]), {})
        path = self.repo / "puzzles" / "times" / "1900" / "times-1.json"
        self.assertNotIn("solution", path.read_text())   # this tree is as it was

    def test_one_this_tree_holds_as_its_clues_alone_is_there_once_master_filed_it(self):
        self.file("times-1")   # the series has a folder here; times-5 has no file in it
        base = self.commit()
        self.master(times_5={"solution": "A"}, times_6={})
        self.assertEqual(cb.there("solve", base, ["times-5", "times-6", "times-7"]), {"times-5": "moved"})

    def test_a_poll_notes_master(self):
        self.lend("batch-a", "times-1")
        cb.poll()
        self.assertEqual((cb.root() / "master").read_text().strip(), self.base.decode())


class Readings(Files):
    """What tells a preamble's reading from any other change of a puzzle, in the session and at home."""

    def put(self, pid, **top):
        path = self.repo / "puzzles" / "times" / "1900" / f"{pid}.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), **top}))

    def test_the_session_keeps_the_readings_it_committed_and_no_other(self):
        for pid in ("times-1", "times-2", "times-3"):
            self.file(pid)
        self.put("times-3", preambleGrants=[])   # read before the batch began
        base = self.commit()
        self.put("times-1", preambleGrants=[{"grants": ["noDefinition"], "words": "as it says"}])
        self.commit()
        self.put("times-2", preambleGrants=[])   # what a hint run writes is not committed
        cb.main(["keep-readings", str(self.dir / "read"), base, "times-1", "times-2", "times-3", "book-1"])
        self.assertEqual({p.name: json.loads(p.read_text()) for p in (self.dir / "read").iterdir()},
                         {"times-1.json": [{"grants": ["noDefinition"], "words": "as it says"}]})

    def test_a_reading_alone_moves_no_clue(self):
        for pid in ("times-1", "times-2", "times-3"):
            self.file(pid)
        base = self.commit()
        self.put("times-1", preambleGrants=[])
        self.file("times-2", clue={"text": "Mended"})
        self.put("times-2", preambleGrants=[])
        self.commit()
        self.assertEqual([cb.main(["read-since", base, p]) for p in ("times-1", "times-2", "times-3", "times-9")], [0, 1, 1, 1])

    def result_on(self, base, kind, pid):
        folder = self.dir / "in" / f"{kind}-{pid}"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "base").write_text(base + "\n")
        (folder / "kind").write_text(kind + "\n")
        return folder

    def test_another_s_hints_leave_hints_standing_and_nothing_else_does(self):
        for pid in ("times-1", "times-2", "times-3"):
            self.file(pid)
        base = self.commit()
        # A script writes one hint on times-1; times-2 has its clue mended too; times-3 is as it was read.
        self.file("times-1", annotation={"definition": "x"}, annotationWithheld=None)
        self.put("times-1", annotatedBy=[{"model": "script"}])
        self.file("times-2", clue={"text": "Mended"}, annotation={"definition": "x"})
        now = self.commit()
        fits = {(kind, p): cb.main(["still-about", str(self.result_on(base, kind, p)), p])
                for kind in ("hint", "bag", "solve") for p in ("times-1", "times-2")}
        self.assertEqual(fits, {("hint", "times-1"): 0, ("bag", "times-1"): 0, ("solve", "times-1"): 1,
                                ("hint", "times-2"): 1, ("bag", "times-2"): 1, ("solve", "times-2"): 1})
        # The same, asked in the cloud before a model is paid for: a job goes on while one of its puzzles still fits.
        self.assertEqual([cb.main(["outdated", kind, base, now, *ids]) for kind, *ids in (
            ("solve", "times-1"), ("hint", "times-2"), ("hint", "times-2", "times-3"), ("solve", "times-3"), ("solve", "times-9"))],
            [0, 0, 1, 1, 1])


class Unpushed(Origin):
    def test_what_waits_in_the_batched_push_is_not_on_master(self):
        # The tree that made it was reset to master meanwhile, so the waiting push alone knows of it (2026-12-31).
        path = self.repo / "puzzles" / "times" / "times-1.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("1")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "times-1")
        self.git("update-ref", "refs/push-batch/tip", "HEAD")
        self.git("reset", "-q", "--hard", "origin/master")
        self.assertEqual(cb.unpushed(), {"times-1"})
        self.git("push", "-q", "origin", "refs/push-batch/tip:refs/heads/master")
        self.git("fetch", "-q", "origin")
        self.assertEqual(cb.unpushed(), set())

    def test_only_what_master_does_not_hold_yet(self):
        def commit(name, text):
            path = self.repo / "puzzles" / "times" / f"{name}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
            self.git("add", "-A")
            self.git("commit", "-q", "-m", name)
        self.assertEqual(cb.unpushed(), set())
        commit("times-1", "1")
        commit("times-2", "2")
        self.assertEqual(cb.unpushed(), {"times-1", "times-2"})
        # A push replays a commit onto master, so master holds times-1 under a commit of its own, and more besides.
        self.git("checkout", "-q", "-b", "there", "origin/master")
        commit("times-3", "3")
        commit("times-1", "1")
        self.git("push", "-q", "origin", "HEAD:refs/heads/master")
        self.git("checkout", "-q", "-")
        self.assertEqual(cb.unpushed(), {"times-2"})


class Poll(Origin):
    def test_results_come_home_bad_ones_go_back(self):
        ok = result(base=self.base)
        self.lend("batch-a", "times-1", "times-2", "times-3", "times-4")
        self.push("batch-a", {
            "times-1": ok, "times-2": {**ok, "evil.py": ("100644", b"x")},
            "times-3": {**ok, "rc": ("100644", b"1"), "log": ("100644", b"You've hit your weekly limit")},
            "times-9": ok})   # never lent to this batch
        cb.poll()
        self.assertEqual(sorted(p.name for p in (cb.root() / "in").glob("[a-z]*")), ["times-1"])
        self.assertEqual(self.freed(), ["times-2", "times-3"])
        self.assertTrue(cb.leased("times-1") and cb.leased("times-4"))
        cb.settle("landed", ["times-1"])
        self.push("batch-a", {"times-1": ok}, "3 of 4\n\nCloud-Run: cw-1\nCloud-Report: cw-1")
        cb.poll()
        self.assertFalse((cb.root() / "in" / "times-1").exists())
        self.assertEqual(self.freed(), ["times-2", "times-3", "times-4"])
        self.assertIn("1 landed/h", cb.status())
        import burn_review
        self.assertTrue(burn_review.CLOUD.search("cloud " + cb.status()))   # the review reads this line
        self.assertTrue(self.heads())
        cb.poll(now=time.time() + cb.KEEP_BRANCH_S + 60)
        self.assertEqual((self.heads(), cb.batches()), ([], {}))
        self.assertTrue(self.git("ls-remote", "origin", "refs/heads/master"))

    def test_a_spent_branch_leaves_what_did_not_land_at_home(self):
        ok = result(base=self.base, fill__json=b'{"1-across": "X"}', ann__json=b'{"1-across": {}}',
                    withdrawn__txt=b"cannot be filed")
        self.lend("batch-a", jobs=[solve("times-1"), solve("times-2")])
        self.push("batch-a", {"times-1": ok, "times-2": ok}, "all\n\nCloud-Report: cw-1")
        cb.poll()
        cb.settle("landed", ["times-1"])
        cb.settle("not-landed", ["times-2"])
        cb.poll()
        cb.poll(now=time.time() + cb.KEEP_BRANCH_S + 60)
        self.assertEqual(self.heads(), [])
        kept = self.repo / ".failed_fills"
        self.assertEqual(sorted(p.name for p in kept.iterdir()),
                         ["times-2.ann.json", "times-2.json", "times-2.withdrawn.txt"])
        self.assertEqual((kept / "times-2.json").read_bytes(), b'{"1-across": "X"}')
        kept_fill.keep(kept, "times-2", ".json", b"{}")   # one with fewer answers does not replace it
        self.assertEqual((kept / "times-2.json").read_bytes(), b'{"1-across": "X"}')

    def test_what_a_cut_off_run_left_is_kept_and_goes_out_with_the_next_batch(self):
        fill, ann = b'{"1-across": "TURF"}', b'{"1-across": {"def": "Grass"}}'
        cut = result(base=self.base, rc=b"1", log=b"You've hit your weekly limit", fill__json=fill, ann__json=ann)
        self.lend("batch-a", "times-1", "times-2")
        self.push("batch-a", {"times-1": cut, "times-2": {**cut, "fill.json": ("100644", b"{}"), "ann.json": ("100644", b"{}")}})
        with mock.patch.object(kept_fill, "current", lambda pid: "asked"):
            cb.poll()
            self.assertEqual(self.freed(), ["times-1", "times-2"])
            kept = self.repo / ".failed_fills"
            self.assertEqual(sorted(p.name for p in kept.iterdir()), ["times-1.ann.json", "times-1.json", "times-1.reuse"])
            with mock.patch.object(corroborate, "may_have_post", lambda pid: True):   # it may quote the post
                self.assertFalse(cb.push_kept("batch-d", ["times-1"]))
                self.assertEqual([cb.Whose().known(p) for p in ("times-1", "times-2")], [cb.POST_HOME, None])
            with mock.patch.object(corroborate, "may_have_post", lambda pid: False):
                self.assertTrue(cb.push_kept("batch-b", ["times-1", "times-2"]))
                self.assertFalse(cb.push_kept("batch-c", ["times-2"]))
        self.git("fetch", "-q", "origin", f"+refs/heads/{cb.KEPT}batch-b:refs/y")
        self.assertEqual(self.git("ls-tree", "--name-only", "refs/y").split(), ["times-1.ann.json", "times-1.json", "times-1.reuse"])
        self.assertEqual(self.git("show", "refs/y:times-1.json").encode(), fill)
        cb.drop_kept("batch-b")
        self.assertFalse(self.git("ls-remote", "origin", f"refs/heads/{cb.KEPT}*"))
        kept_fill.spent("times-1", kept)   # it landed: a redo of its clues starts afresh
        self.assertEqual(sorted(p.name for p in kept.iterdir()), ["times-1.ann.json", "times-1.json"])

    def test_a_bag_comes_home_or_goes_back_as_one(self):
        ok = {**result(base=self.base, fill__json=None, ann__json=None), "ann/times-1.json": ("100644", b"{}")}
        self.lend("batch-a", jobs=[hints("times-1", "times-2"), hints("times-3", "times-4"), hints("times-5", "times-6")])
        self.push("batch-a", {"times-1": ok, "times-3": {**ok, "rc": ("100644", b"1")},
                              "times-6": ok}, "all\n\nCloud-Report: cw-1")   # a bag comes under its first id only
        cb.poll()
        self.assertEqual([p.name for p in (cb.root() / "in").glob("[a-z]*")], ["times-1"])
        self.assertEqual((cb.root() / "in" / "times-1" / "ids").read_text().split(), ["times-1", "times-2"])
        self.assertEqual((cb.root() / "in" / "times-1" / "kind").read_text(), "bag\n")
        self.assertEqual(self.freed(), ["times-3", "times-4", "times-5", "times-6"])
        self.assertTrue(cb.leased("times-2"))

    def test_a_batch_that_fell_silent_gives_back_what_it_left(self):
        self.lend("batch-a", "times-1", "times-2", until=time.time() + 9000)
        self.push("batch-a", {"times-1": result(base=self.base)})
        now = time.time()
        cb.poll(now=now)
        cb.poll(now=now + cb.SILENT_S - 5)
        self.assertEqual(self.freed(), [])
        cb.poll(now=now + cb.SILENT_S + 5)
        self.assertEqual(self.freed(), ["times-2"])
        self.assertTrue(cb.batches()["batch-a"]["closed"])

    def test_a_cut_off_batch_is_closed_by_its_script_and_its_usage_still_counts(self):
        ok = result(base=self.base, ann__json=b'{"1-across": {}}')
        self.lend("batch-a", "times-1", "times-2")
        self.push("batch-a", {"times-1": ok}, "1 of 2\n\nCloud-Run: cw-1\nCloud-Report: cw-1")
        cb.poll()
        self.assertEqual(self.freed(), ["times-2"])
        said = lambda: [r["usage"][0]["output"] for r in cb.log_rows() if r["event"] == "usage"]
        self.assertEqual(said(), [])
        self.push("batch-a", {"times-1": ok}, "1 of 2\n\nCloud-Usage: m input=1 cache_read=2 cache_5m=3 cache_1h=4 output=5\n"
                                              "Cloud-Run: cw-1\nCloud-Report: cw-1")
        cb.poll()
        cb.poll()
        self.assertEqual(said(), [5])

    def test_a_withdrawn_puzzle_is_not_sent_again_until_it_changes_or_is_cleared(self):
        ids = ["times-1", "times-2", "times-3"]
        rows = {"times-1": {"reason": failed_inputs.WITHDRAWN + " no clean parse", "puzzle": "as it is"},
                "times-2": {"reason": failed_inputs.WITHDRAWN + " no clean parse", "puzzle": "as it was"},
                "times-3": {"reason": "annotate_check.py: 1-down refused", "puzzle": "as it is"}}
        failed_inputs.LEDGER.write_text(json.dumps({"annotate": rows}))
        with mock.patch.object(failed_inputs, "input_hash", lambda pid, held=None: "as it is"):
            self.assertEqual(self.home(ids)[2], {"times-1": cb.WITHDREW})
            self.assertEqual(cb.KINDS[cb.WITHDREW], "resting")   # so it leaves the burn's queue
            self.assertEqual(self.pick("batch-a", 2, ids), ["times-2", "times-3"])
            del rows["times-1"]
            failed_inputs.LEDGER.write_text(json.dumps({"annotate": rows}))
            self.assertEqual(self.pick("batch-b", 1, ids), ["times-1"])

    def test_what_a_limit_left_undone_is_the_clouds_again(self):
        for n in range(cb.TRIES + 1):
            for p in ("times-1", "times-2"):
                cb.log("sent", f"batch-{n}", p)
            with cb.locked():
                for p, why in (("times-1", cb.CUT_OFF), ("times-2", "refused: a link")):
                    self.assertTrue(cb._take(p, f"batch-{n}", time.time() + 999))
                    cb._give_back(f"batch-{n}", [p], why)
            self.assertEqual([cb.Whose().known(p) for p in ("times-1", "times-2")], [None, None])
            self.assertEqual(cb.Whose().resting("times-1"), n + 1 >= cb.TRIES)
        self.assertEqual((cb.root() / "again").read_text().split(), ["times-1", "times-2"] * (cb.TRIES + 1))

    def test_blocked_output_is_a_refusal_and_not_a_cut_off_run(self):
        words = b"x" * 9 + b"\nAPI Error: Output blocked by content filtering policy\n"
        blocked = result(rc=b"1", log=words, fill__json=None, ann__json=None)
        jobs = [solve("times-1"), hints("times-2", "times-3"), solve("times-4")]
        cut = result(rc=b"1", log=b"API Error: 529 overloaded", fill__json=None, ann__json=None)
        self.lend("batch-a", jobs=jobs)
        said = []
        with mock.patch.object(failed_inputs, "input_hash", lambda pid, held=None: "as it is"), \
             mock.patch.object(failed_inputs, "committed", lambda pid: None), \
             mock.patch.object(failed_inputs, "code_version", lambda *a: "code"):
            for job, files in zip(jobs, (blocked, blocked, cut)):
                said.append(cb.take_result("batch-a", job, files, lambda blob: blob))
            self.assertEqual(said, [failed_inputs.REFUSAL, failed_inputs.REFUSAL, cb.CUT_OFF])
            rows = json.loads(failed_inputs.LEDGER.read_text())["annotate"]
            # A bag under its first puzzle alone, as at home.
            self.assertEqual({p: r["reason"] for p, r in rows.items()},
                             dict.fromkeys(("times-1", "times-2"), failed_inputs.REFUSAL))
            whose = cb.Whose()
            self.assertEqual([whose.known(p) for p in ("times-1", "times-2")], [cb.WITHDREW] * 2)
            self.assertNotEqual(whose.known("times-4"), cb.WITHDREW)
        ended = {r["id"]: r["said"] for r in cb.log_rows() if r["event"] == "ended"}
        self.assertIn("content filtering policy", ended["times-1"])
        self.assertIn("529 overloaded", ended["times-4"])

    def test_a_changed_file_or_a_clear_by_hand_ends_the_rest(self):
        resting = lambda: cb.Whose().resting("times-1")
        clear = lambda *more: failed_inputs.cmd_clear(argparse.Namespace(
            kind="annotate", ids=["times-1"], reason=None, all=False, auto=bool(more)))
        for n in range(cb.TRIES):
            cb.log("sent", f"batch-{n}", "times-1", mark="as it was")
        with mock.patch.object(cb, "blob_here", lambda pid: "as it was"):
            self.assertTrue(resting())
            clear("--auto")   # a program's own: no repair
            self.assertTrue(resting())
        with mock.patch.object(cb, "blob_here", lambda pid: "repaired"):
            self.assertFalse(resting())
            # The runner's fact is of the old file still: a try counts on either.
            with mock.patch.object(cb, "FACTS", {"times-1": {"blob": "as it was"}}):
                self.assertTrue(resting())
        with mock.patch.object(cb, "blob_here", lambda pid: "as it was"):
            clear()   # with no ledger row, as after runs cut off
            self.assertFalse(resting())

    def test_a_try_logged_with_no_mark_counts_on_any_file(self):
        for n in range(cb.TRIES):
            cb.log("sent", f"batch-{n}", "times-1")
        with mock.patch.object(cb, "blob_here", lambda pid: "repaired"):
            self.assertTrue(cb.Whose().resting("times-1"))

    def test_a_dead_batch_gives_its_puzzles_back_and_a_late_result_is_left(self):
        self.lend("batch-a", "times-1", "times-2", until=time.time() - 1)
        cb.poll()
        self.assertEqual(self.freed(), ["times-1", "times-2"])
        self.assertTrue(cb.batches()["batch-a"]["closed"])
        self.push("batch-a", {"times-1": result(base=self.base)})
        cb.poll()
        self.assertFalse((cb.root() / "in" / "times-1").exists())

    def test_a_result_is_left_when_another_batch_holds_the_puzzle(self):
        self.lend("batch-a", "times-1")
        with cb.locked():
            cb._drop("times-1", "batch-a")
        self.lend("batch-b", "times-1")
        self.push("batch-a", {"times-1": result(base=self.base)})
        cb.poll()
        self.assertFalse((cb.root() / "in" / "times-1").exists())
        self.assertTrue(cb.holds("times-1", "batch-b"))


class Reads(Files):
    """What one poll starts and reads: 2026-12-29 the home server's disk was busy with the same files read again."""

    def ran(self, do):
        """The git commands `do` starts, but for those of another program's own."""
        real, cmds = subprocess.Popen.__init__, []

        def popen(this, args, *more, **how):
            cmds.append([a for a in args if isinstance(a, str)])
            real(this, args, *more, **how)
        with mock.patch.object(subprocess.Popen, "__init__", popen):
            do()
        return [c for c in cmds if c[0] == "git"]

    def test_one_fetch_brings_every_batch_and_a_poll_with_nothing_new_makes_none(self):
        ids = [f"times-{n}" for n in range(1, 13)]
        for pid in ids:
            self.file(pid)
        self.base = self.commit().encode()
        self.git("push", "-q", "origin", "HEAD:refs/heads/master")
        for batch, held in (("batch-a", ids[:1]), ("batch-b", ids[1:7]), ("batch-c", ids[7:])):
            self.lend(batch, *held)
            self.push(batch, {p: result(base=self.base) for p in held})
        # A commit neither this clone nor its idea of master has.
        other = self.dir / "other"
        subprocess.run(["git", "clone", "-q", str(self.origin), str(other)], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(other), "-c", "user.name=x", "-c", "user.email=x@example.com", "commit", "-q",
                        "--allow-empty", "-m", "more"], check=True)
        subprocess.run(["git", "-C", str(other), "push", "-q", "origin", "HEAD:refs/heads/master"], check=True)
        few = self.ran(cb.poll)
        self.assertEqual(sorted(p.name for p in (cb.root() / "in").glob("[a-z]*")), sorted(ids))
        self.assertTrue(cb.have((cb.root() / "master").read_text().strip()))
        self.assertEqual(len([c for c in few if "fetch-pack" in c or "fetch" in c]), 1, few)
        self.assertEqual(self.git("rev-parse", "origin/master"), self.base.decode() + "\n")   # no ref of the clone's moved
        # A result has nine files: one git reads them all, so their number starts no more.
        self.assertLess(len(few), 30, few)
        again = self.ran(cb.poll)
        self.assertLess(len(again), 15, again)
        self.push("batch-a", {ids[0]: result(base=self.base)}, "1 of 1\n\nCloud-Run: cw-1\nCloud-Report: cw-1")
        cb.poll()
        self.assertTrue(cb.batches()["batch-a"].get("closed"))

    def test_a_batch_whose_ref_is_gone_is_fetched_though_its_record_has_seen_the_head(self):
        self.lend("batch-a", "times-1")
        self.push("batch-a", {"times-1": result(base=self.base)})
        head = self.git("ls-remote", "origin", f"refs/heads/{cb.BRANCH}batch-a").split()[0]
        with cb.locked():
            cb._save("batch-a", {**cb.batches()["batch-a"], "sha": head, "land": "cloud"})
        self.assertEqual(self.git("for-each-ref", cb.REF), "")
        cb.poll()
        self.assertEqual([p.name for p in (cb.root() / "in").glob("[a-z]*")], ["times-1"])

    def test_a_fetch_that_fails_as_one_is_made_for_each(self):
        self.lend("batch-a", "times-1")
        self.push("batch-a", {"times-1": result(base=self.base)})
        with mock.patch.object(cb, "bring", side_effect=OSError("no room")):
            cb.poll()
        self.assertEqual([p.name for p in (cb.root() / "in").glob("[a-z]*")], ["times-1"])

    def test_the_locks_a_killed_poll_left_do_not_stop_the_next(self):
        self.lend("batch-a", "times-1")
        self.push("batch-a", {"times-1": result(base=self.base)})
        cb.poll()
        cb.settle("landed", ["times-1"])
        self.lend("batch-b", "times-2")
        self.push("batch-b", {"times-2": result(base=self.base)})
        for lock in (self.repo / ".git" / cb.REF / "batch-b.lock", cb.root() / "refs.git" / "refs" / "heads" / cb.BRANCH / "x.lock",
                     cb.root() / "refs.git" / "refs" / "heads" / "master.lock"):
            lock.parent.mkdir(parents=True, exist_ok=True)
            lock.touch()
            os.utime(lock, (time.time() - 60, time.time() - 60))
        with contextlib.redirect_stderr(io.StringIO()):
            cb.poll()
        self.assertEqual([p.name for p in (cb.root() / "in").glob("[a-z]*")], ["times-2"])
        self.assertEqual([*(self.repo / ".git" / "refs").rglob("*.lock"), *(cb.root() / "refs.git").rglob("*.lock")], [])

    def test_what_this_head_lacks_is_asked_of_it_once(self):
        self.file("times-1")
        self.file("times-2")
        base = self.commit()
        cb._replace(cb.root() / "landed.json", json.dumps({"times-1": base, "times-2": base}))
        for pid in ("times-1", "times-2"):
            with cb.locked():
                cb._take(pid, cb.LANDED, time.time() + 999)
        first, second = self.ran(cb.release_landed), self.ran(cb.release_landed)
        self.assertEqual([sum("diff-tree" in c for c in cmds) for cmds in (first, second)], [1, 0])
        self.file("times-1", solution="A")
        self.commit()
        cb.release_landed()
        self.assertEqual(json.loads((cb.root() / "landed.json").read_text()), {"times-2": base})
        self.assertFalse(cb.leased("times-1"))

    def test_the_steps_before_a_pick_read_only_the_puzzles_that_wait_for_them(self):
        """999 files a minute each, to find none of theirs."""
        ids = [f"times-{n}" for n in range(1, 40)]
        cb.main(["pictures", "all"])
        opened = []
        with mock.patch.object(cb, "blob_here", lambda pid: opened.append(pid) or "b"):
            whose = cb.Whose()
            whose.note(ids[:3], cb.POST_GIVES, 999)
            whose.note(ids[3:5], cb.PAGE, 999)
            whose.note(ids[5:30], "", 999)   # and the rest was never asked about
            whose.save()
            for why, theirs in ((cb.POST_GIVES, ids[:3]), (cb.NOT_CUT, ids[3:5])):
                opened.clear()
                self.assertEqual(list(cb.Whose().those(ids, why)), theirs)
                self.assertEqual(opened, theirs)
                self.assertEqual([p for p in ids if cb.Whose().known(p) == why], theirs)   # as asked of each


class Pack(Case):
    def test_only_its_own_shards_leave(self):
        own = min(cb.own_shards("times-1"))
        for rel in (own, "rows/tools/source_rows.py", "rows/tools/data/other.json", "fill.json"):
            (self.dir / "out" / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.dir / "out" / rel).write_text("{}")
        cb.pack(self.dir / "out", "times-1")
        left = sorted(p.relative_to(self.dir / "out").as_posix() for p in (self.dir / "out").rglob("*") if p.is_file())
        self.assertEqual(left, sorted([own, "fill.json"]))


class Nightly(Case):
    """Which puzzles daily_update.sh runs itself."""

    def ask(self, ids, burn=True, why="", done=(), cloud=""):
        runs = self.dir / "main" / ".ct-runs" / "prereset_backfill"
        runs.mkdir(parents=True, exist_ok=True)
        (runs / ".queue").write_text("cryptic-1\ncryptic-2\n")
        with mock.patch.object(annotate_check, "nothing_due_id", lambda p: int(p in done)), \
             mock.patch.object(cb, "not_taking", lambda: cloud), \
             mock.patch.object(cb, "home_only", lambda p: why or None), \
             mock.patch.object(cb, "RESUME_DIR", self.dir), \
             mock.patch.dict(os.environ), \
             contextlib.redirect_stderr(io.StringIO()):
            return cb.nightly(ids, burn)

    def test_the_burns_queue_is_left_to_it_and_the_rest_runs_here(self):
        self.assertEqual(self.ask(["cryptic-1", "cryptic-3"]), ["cryptic-3"])

    def test_home_runs_all_of_it_without_the_cloud_or_the_burn(self):
        ids = ["cryptic-1", "cryptic-3"]
        self.assertEqual(self.ask(ids, cloud="the cloud's setting is 0"), ids)
        self.assertEqual(self.ask(ids, burn=False), ids)

    def test_what_is_homes_stays_and_what_has_nothing_due_goes(self):
        self.assertEqual(self.ask(["cryptic-1", "cryptic-2"], why="it has a page image to read", done=["cryptic-2"]),
                         ["cryptic-1"])


if __name__ == "__main__":
    unittest.main()
