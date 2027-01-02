#!/usr/bin/env python3
# Who lands a cloud result, home or a GitHub runner (tools/cloud_landings.py), both sides against a real origin:
#   - off is the default, and nothing is offered then;
#   - a result offered to the runner waits at home until the ledger says what became of it;
#   - one it published ends as landed without coming home, and stays leased until this tree has it;
#   - one it left comes home and is landed there, as is every one when the setting goes back or the runner is silent;
#   - of a runner's "landed" and home's taking back at once, only one stands, and home follows it;
#   - the runner takes only jobs home lent, once, and none near the end of their leases;
#   - what only home can check is said before anything is published;
#   - a ledger that cannot be read or written takes no poll down and gives home nothing, and reading it writes no ref.
#
#     python3 tests/test_cloud_landings.py
import contextlib
import io
import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / "tools")]
import cloud_burn as cb
import cloud_landings as cl
import cloud_why
import failed_inputs
import solve_misses
import test_cloud_burn as t

PLAIN = ("100644", b"{}")


class Ledger(t.Origin):
    def setUp(self):
        super().setUp()
        self.started, self.logs = [], []
        ledger = mock.patch.object(failed_inputs, "LEDGER", self.dir / "failed.json")
        ledger.start()
        self.addCleanup(ledger.stop)
        for thing, name, value in ((cl, "start_workflow", lambda: self.started.append(1)),
                                   (solve_misses, "keep_log", lambda pid, src: self.logs.append((pid, Path(src).read_text())))):
            patch = mock.patch.object(thing, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def offered(self, batch, *pids, until=None):
        """A batch out, its results the runner's to land first."""
        cl.set_land("cloud")
        until = until or time.time() + 3600
        self.lend(batch, *pids, until=until)
        rec = cb.batches()[batch]
        cb._save(batch, {**rec, "land": "cloud"})
        cl.offer(batch, cb.jobs_of(rec), until)

    def says(self, lead, what, batch="batch-a"):
        cl.change(lambda ledger: cl.settle(ledger, batch, lead, what, "why"))

    def home(self):
        return sorted(p.name for p in (cb.root() / "in").glob("[a-z]*"))

    def runner(self):
        """The runner's own state folder, for the length of a with."""
        return mock.patch.dict(os.environ, {"CT_CLOUD_DIR": str(self.dir / "runner" / "cloud")})

    def broken(self, verb, stderr="error: cannot lock ref\nfatal: gone\n"):
        """git failing at `verb` on the ledger's branch, in two lines, whoever asks."""
        real, stack = cb.git, contextlib.ExitStack()

        def git(*args, **kw):
            if args[0] == verb and any(cl.BRANCH in a for a in args):
                raise subprocess.CalledProcessError(1, ["git", verb], stderr=stderr)
            return real(*args, **kw)

        def bring(*_):
            raise subprocess.CalledProcessError(1, ["git", verb], stderr=stderr)
        stack.enter_context(mock.patch.object(cb, "git", git))
        if verb == "fetch":
            stack.enter_context(mock.patch.object(cb, "bring", bring))
        return stack

    def polled(self, **kw):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            cb.poll(**kw)
        return said.getvalue()

    def test_a_ledger_that_cannot_be_read_leaves_the_results_where_they_are(self):
        self.offered("batch-a", "times-1")
        self.push("batch-a", {"times-1": t.result(base=self.base)}, "all\n\nCloud-Report: cw-1")
        later = time.time() + cl.WAIT_S + 5
        with self.broken("fetch"):
            self.assertIn("error: cannot lock ref fatal: gone", self.polled())
            self.polled(now=later)
        self.assertEqual((self.home(), cb.batches()["batch-a"].get("closed")), ([], None))
        self.assertTrue(cb.holds("times-1", "batch-a"))
        self.says("times-1", "landed")   # the runner had published it all along
        self.polled(now=later)
        self.assertEqual(self.home(), [])
        self.assertEqual((cb.root() / "published").read_text(), "times-1\n")

    def test_the_wait_runs_while_the_ledger_cannot_be_read(self):
        self.offered("batch-a", "times-1")
        self.push("batch-a", {"times-1": t.result(base=self.base)})
        with self.broken("fetch"):
            self.polled()
        self.polled(now=time.time() + cl.WAIT_S + 5)
        self.assertEqual(self.home(), ["times-1"])

    def test_a_ledger_that_cannot_be_written_gives_home_nothing(self):
        self.offered("batch-a", "times-1")
        self.push("batch-a", {"times-1": t.result(base=self.base)})
        later = time.time() + cl.WAIT_S + 5
        self.polled()
        with self.broken("push", "fatal: the remote hung up\n"):
            self.assertIn("could not be taken back", self.polled(now=later))
        self.assertEqual(self.home(), [])
        self.polled(now=later)
        self.assertEqual(self.home(), ["times-1"])

    def test_reading_the_ledger_writes_no_ref(self):
        self.offered("batch-a", "times-1")
        self.says("times-1", "home")   # written again, then read
        refs = self.git("for-each-ref")
        self.assertEqual(cl.read()[0]["batch-a"]["done"]["times-1"]["what"], "home")
        self.assertEqual(self.git("for-each-ref"), refs)

    def test_off_is_the_default(self):
        self.assertFalse(cl.at_cloud())
        self.lend("batch-a", "times-1")
        self.push("batch-a", {"times-1": t.result(base=self.base)})
        cb.poll()
        self.assertEqual(self.home(), ["times-1"])
        self.assertEqual(self.git("ls-remote", "origin", f"refs/heads/{cl.BRANCH}"), "")

    def test_a_result_waits_for_the_runner_and_what_it_published_is_not_landed_again(self):
        ok = t.result(base=self.base)
        self.offered("batch-a", "times-1", "times-2", "times-3")
        self.assertEqual(self.started, [1])
        self.push("batch-a", {"times-1": ok, "times-2": ok, "times-3": ok}, "all\n\nCloud-Report: cw-1")
        cb.poll()
        self.assertEqual((self.home(), cb.batches()["batch-a"].get("closed")), ([], None))   # reported, not dealt with
        self.assertIn("3 back/h", cb.status())   # the cloud has answered, whoever lands them
        self.says("times-1", "landed")
        self.says("times-2", "home")
        cb.poll()
        self.assertEqual(self.home(), ["times-2"])
        self.assertIn("3 back/h, 1 landed/h", cb.status())
        self.assertEqual(cloud_why.why(cb.root() / "in" / "times-2", "times-2", 0, None), "left by the runner: why")
        self.assertEqual((cb.root() / "published").read_text(), "times-1\n")
        self.assertEqual(self.logs, [("times-1", "done")])
        self.assertFalse(cb.batches()["batch-a"].get("closed"))   # times-3 still waits
        self.says("times-3", "landed")
        cb.poll()
        self.assertTrue(cb.batches()["batch-a"]["closed"])
        self.assertEqual(cl.read()[0], {})

    def test_a_published_puzzle_stays_leased_until_this_tree_has_it(self):
        self.offered("batch-a", "times-1")
        self.push("batch-a", {"times-1": t.result(base=self.base)})
        self.says("times-1", "landed")
        cb.poll()
        cb.poll()
        self.assertTrue(cb.leased("times-1"))
        path = self.repo / "puzzles" / "times" / "1900" / "times-1.json"
        path.parent.mkdir(parents=True)
        path.write_text("{}")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "synced")
        cb.poll()
        self.assertFalse(cb.leased("times-1"))
        self.assertEqual(json.loads((cb.root() / "landed.json").read_text()), {})

    def test_one_whose_preamble_alone_has_arrived_stays_leased(self):
        path = self.repo / "puzzles" / "times" / "1900" / "times-1.json"
        path.parent.mkdir(parents=True)

        def commit(**puzzle):
            path.write_text(json.dumps({"id": "times-1", **puzzle}))
            self.git("add", "-A")
            self.git("commit", "-q", "-m", "synced")
            return self.git("rev-parse", "HEAD").strip()
        base = commit()
        self.offered("batch-a", "times-1")
        self.push("batch-a", {"times-1": t.result(base=base.encode())})
        self.says("times-1", "landed")
        cb.poll()
        commit(preambleGrants=[])
        cb.poll()
        self.assertTrue(cb.leased("times-1"))
        commit(preambleGrants=[], entries=[])
        cb.poll()
        self.assertFalse(cb.leased("times-1"))

    def test_results_at_home_are_offered_to_the_runner_again(self):
        ok = t.result(base=self.base)
        pids = [f"times-{n}" for n in range(1, cl.SPARE + 4)]
        self.offered("batch-a", *pids)
        self.push("batch-a", dict.fromkeys(pids, ok), "all\n\nCloud-Report: cw-1")
        for p in pids:
            self.says(p, "home")
        cb.poll()
        self.assertEqual((self.home(), cl.read()[0]), (pids, {}))
        for n, p in enumerate(pids):
            os.utime(cb.root() / "in" / p / "base", (n, n))
        (cb.root() / "in" / pids[-1] / "landing").write_text("1 it is being landed\n")
        with self.broken("push", "fatal: the remote hung up\n"), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cl.offer_again(9), [])
        self.assertEqual(self.home(), pids)
        self.assertEqual(cl.offer_again(9), pids[-2:-4:-1])
        self.assertEqual(self.home(), sorted({*pids} - {*pids[-3:-1]}))
        self.assertEqual([j["ids"] for j in cl.read()[0]["batch-a"]["jobs"]], [[p] for p in pids[-2:-4:-1]])
        cb.poll()
        self.assertTrue(cb.batches()["batch-a"]["again"])   # both wait for the runner
        self.says(pids[-2], "landed")
        self.says(pids[-3], "home")
        cb.poll()
        self.assertEqual(self.home(), sorted({*pids} - {pids[-2]}))
        self.assertEqual((cb.root() / "published").read_text(), pids[-2] + "\n")
        self.assertNotIn("again", cb.batches()["batch-a"])
        self.assertEqual(cl.read()[0], {})

    def test_home_asks_for_the_scan_of_a_published_puzzle_by_the_clues_its_run_read(self):
        import scan_queue
        path = self.repo / "puzzles" / "times" / "1900" / "times-1.json"
        path.parent.mkdir(parents=True)
        for text in ("as read", "as corrected"):   # the published file, synced before home asks
            path.write_text(json.dumps({"id": "times-1", "entries": [{"number": 1, "direction": "across", "clue": {"text": text}}]}))
            self.git("add", "-A")
            self.git("commit", "-q", "-m", text)
        base, asked = self.git("rev-parse", "HEAD~1").strip(), []
        with mock.patch.object(scan_queue, "request_reread", lambda puzzle, clues, why, one: asked.append((puzzle["id"], clues, why))):
            cl.request_rereads({"times-1": ["printedClue"], "times-2": ["lostClue"]}, base)
        self.assertEqual([(pid, [c for _, c in clues], why) for pid, clues, why in asked], [("times-1", ["as read"], ["printedClue"])])

    def test_home_lands_them_when_the_runner_is_silent(self):
        self.offered("batch-a", "times-1")
        self.push("batch-a", {"times-1": t.result(base=self.base)})
        cb.poll()
        cb.poll(now=time.time() + cl.NUDGE_S + 5)
        self.assertEqual(self.home(), [])
        self.assertEqual(self.started, [1, 1])   # started again for one that waits
        cb.poll(now=time.time() + cl.WAIT_S + 5)
        self.assertEqual(self.home(), ["times-1"])
        self.assertEqual(cb.batches()["batch-a"].get("closed"), None)

    def test_a_runner_that_is_only_behind_keeps_its_queue_while_it_can_take_it(self):
        self.offered("batch-a", "times-1", "times-2")
        ok = t.result(base=self.base)
        self.push("batch-a", {"times-1": ok, "times-2": ok})
        began, wait = time.time(), cl.WAIT_S + 5
        cb.poll(now=began)
        cl.change(lambda ledger: cl.settle(ledger, "batch-a", "times-1", "landed", at=int(began + wait - 60)))
        cb.poll(now=began + wait)
        self.assertEqual(self.home(), [])
        cb.poll(now=cb.batches()["batch-a"]["until"] - cl.MARGIN_S + 5)   # the runner takes none of it from here on
        self.assertEqual(self.home(), ["times-2"])

    def test_the_runner_says_when_it_judged(self):
        self.offered("batch-a", "times-1")
        self.push("batch-a", {"times-1": t.result(base=self.base)})
        left = self.dir / "turn" / "left"
        left.mkdir(parents=True)
        (left / "times-1").write_text("a page image\n")
        new, branch, _ = cl.verdicts(self.dir / "turn").split()
        self.git("push", "-q", "-f", "origin", f"{new}:refs/heads/{branch}")
        self.assertAlmostEqual(cl.read()[0]["batch-a"]["done"]["times-1"]["at"], time.time(), delta=60)

    def test_one_sent_back_to_be_solved_is_said_to_be(self):
        self.offered("batch-a", "times-1", "times-2")
        self.push("batch-a", {p: t.result(base=self.base) for p in ("times-1", "times-2")})
        for sub, names in (("passed", ("times-1", "times-2")), ("reopened", ("times-2",))):
            (self.dir / "turn" / sub).mkdir(parents=True)
            for name in names:
                (self.dir / "turn" / sub / name).write_text(name + "\n")
        new, branch, _ = cl.verdicts(self.dir / "turn").split()
        self.git("push", "-q", "-f", "origin", f"{new}:refs/heads/{branch}")
        cb.poll()
        self.assertEqual((cb.root() / "published").read_text(), "times-1\ntimes-2 reopened\n")

    def test_home_lands_them_when_the_setting_goes_back(self):
        self.offered("batch-a", "times-1")
        self.push("batch-a", {"times-1": t.result(base=self.base)})
        cb.poll()
        self.assertEqual(self.home(), [])
        cl.set_land("home")
        cb.poll()
        self.assertEqual(self.home(), ["times-1"])
        self.assertEqual(cl.read()[0]["batch-a"]["done"]["times-1"]["what"], "home")

    def test_a_batch_that_never_reached_the_ledger_is_homes(self):
        self.offered("batch-a", "times-1")
        cl.forget(["batch-a"])
        self.push("batch-a", {"times-1": t.result(base=self.base)})
        with self.broken("push", "fatal: the remote hung up\n"):
            self.assertIn("could not be offered", self.polled())
        self.assertEqual(self.home(), [])
        cb.poll(now=time.time() + cl.WAIT_S + 60)
        self.assertEqual(self.home(), ["times-1"])

    def test_an_offer_that_did_not_get_through_is_made_again_at_the_next_poll(self):
        with self.broken("push", "fatal: the remote hung up\n"), contextlib.redirect_stdout(io.StringIO()):
            self.offered("batch-a", "times-1", "times-2")
        self.assertEqual((cl.read()[0], self.started), ({}, []))
        self.polled()
        self.assertEqual(cl.read()[0], {})   # its session has pushed nothing yet
        self.push("batch-a", {"times-1": t.result(base=self.base)})
        self.polled()
        self.assertEqual([j["ids"] for j in cl.read()[0]["batch-a"]["jobs"]], [["times-1"], ["times-2"]])
        self.assertEqual((self.home(), self.started), ([], [1]))
        with self.runner():
            self.assertEqual(cl.claim(5), ["times-1"])

    def test_a_push_that_times_out_is_made_again_within_a_bound(self):
        real, tries, waits = cb.git, [], []

        def slow(fails, arrives=False):
            def git(*args, **kw):
                if args[0] != "push":
                    return real(*args, **kw)
                tries.append(args)
                if len(tries) > fails:
                    return real(*args, **kw)
                if arrives:
                    real(*args, **kw)
                raise subprocess.TimeoutExpired("git push", 300)
            tries.clear()
            waits.clear()
            return mock.patch.object(cb, "git", git)
        said = io.StringIO()
        # Its own clock: subprocess polls a slow exit through the shared time.sleep.
        clock = mock.Mock(wraps=cb.time, sleep=waits.append)
        with mock.patch.object(cb, "time", clock), contextlib.redirect_stdout(said):
            with slow(len(cb.PUSH_WAITS)):
                self.offered("batch-a", "times-1")
            self.assertEqual((waits, said.getvalue()), (list(cb.PUSH_WAITS), ""))
            with slow(1, arrives=True):   # it had got there, and is not written twice
                self.offered("batch-b", "times-2")
            self.assertEqual((sorted(cl.read()[0]), said.getvalue()), (["batch-a", "batch-b"], ""))
            with slow(99):
                self.offered("batch-c", "times-3")
            self.assertEqual(len(tries), len(cb.PUSH_WAITS) + 1)
        self.assertIn("batch-c could not be offered", said.getvalue())
        self.assertNotIn("batch-c", cl.read()[0])

    def test_of_two_at_once_one_stands(self):
        self.offered("batch-a", "times-1")
        self.push("batch-a", {"times-1": t.result(base=self.base)})
        passed = self.dir / "turn" / "passed"
        passed.mkdir(parents=True)
        (passed / "times-1").write_text("times-1\n")
        new, branch, old = cl.verdicts(self.dir / "turn").split()   # the runner is about to push this
        cl.set_land("home")
        cb.poll()                                                   # and home takes it back first
        with self.assertRaises(subprocess.CalledProcessError):
            self.git("push", "-q", f"--force-with-lease=refs/heads/{branch}:{old}", "origin", f"{new}:refs/heads/{branch}")
        self.assertEqual(cl.settled(["times-1"]), ["times-1"])
        self.assertEqual(self.home(), ["times-1"])
        # The other way round: the runner's stands, and home's taking back finds it there.
        self.offered("batch-b", "times-2")
        self.says("times-2", "landed", "batch-b")
        self.assertEqual(cl.take_back("batch-b", ["times-2"])["times-2"]["what"], "landed")

    def test_the_runner_takes_what_was_lent_once(self):
        ok = t.result(base=self.base)
        with self.runner():
            self.assertIsNone(cl.claim(9))
        self.offered("batch-a", "times-1", "times-2", "times-3", "times-4")
        self.push("batch-a", {"times-1": ok, "times-2": {**ok, "evil.py": ("100644", b"x")}, "times-9": ok,
                              "times-3": {**ok, "rc": ("100644", b"1")}, "times-4": {**ok, "withdrawn.txt": PLAIN}})
        self.push("batch-x", {"times-7": ok})   # home sent no such batch
        with self.runner():
            self.assertEqual(cl.claim(9), ["times-1"])
            left = {p.name: p.read_text() for p in (self.dir / "runner" / "left").iterdir()}
            self.assertEqual(sorted(left), ["times-2", "times-3", "times-4"])
            self.assertIn("refused: evil.py", left["times-2"])
            self.assertIn("took its work back", left["times-4"])
            self.says("times-1", "landed")
            for lead in left:
                self.says(lead, "home")
            self.assertIsNone(cl.claim(9))

    def test_one_with_a_blog_post_is_left_to_home_unread(self):
        ledger = {"batch-a": {"jobs": [{"ids": ["times-1"], "solve": True, "post": ["times-1"]}],
                              "until": int(time.time()) + 9999, "done": {}}}
        cl.change(lambda held: held.update(ledger))
        self.push("batch-a", {"times-1": t.result(base=self.base)})
        with self.runner():
            self.assertEqual(cl.claim(9), [])
            self.assertIn("blog post at home", (self.dir / "runner" / "left" / "times-1").read_text())
            self.assertFalse((cb.root() / "in" / "times-1").exists())

    def test_the_runner_takes_nothing_near_the_end_of_a_lease(self):
        self.offered("batch-a", "times-1", until=time.time() + cl.MARGIN_S - 5)
        self.push("batch-a", {"times-1": t.result(base=self.base)})
        with self.runner():
            self.assertIsNone(cl.claim(9))

    def test_a_turn_takes_no_more_than_its_share(self):
        ok = t.result(base=self.base)
        self.offered("batch-a", "times-1", "times-2", "times-3")
        self.push("batch-a", dict.fromkeys(("times-1", "times-2", "times-3"), ok))
        with self.runner():
            self.assertEqual(cl.claim(2), ["times-1", "times-2"])


class Pictures(unittest.TestCase):
    def test_a_result_read_with_its_page_picture_is_homes_to_judge(self):
        self.assertIn("page picture", cl.bring({"ids": ["times-1"], "solve": True, "picture": ["times-1"]}, {}))


class Needs(unittest.TestCase):
    def ask(self, made, lights=("1a",), channel=None, misread=(), committed=()):
        import annotate_check
        import fetch_puzzle
        import provenance
        import puzzle_io
        import second_look
        import validate_annotations
        puzzle = {"id": "times-1", "source": {"retrievedFrom": channel}}
        with mock.patch.object(fetch_puzzle, "resolve_puzzle", lambda pid: pid), \
             mock.patch.object(puzzle_io, "read_puzzle_file", lambda path: puzzle), \
             mock.patch.multiple(second_look, settle=lambda p: (p, []), definition_lights=lambda p: list(lights),
                                 prompt_text=lambda p, e: "the text", made_calls=lambda path: made), \
             mock.patch.object(provenance, "OCR_CHANNELS", {"scan"}), \
             mock.patch.object(validate_annotations, "committed_entries", lambda path: committed), \
             mock.patch.object(annotate_check, "misread", lambda path: ([], list(misread))):
            return cl.needs("asked", ["times-1"])

    def test_a_second_look_not_made_is_homes(self):
        self.assertEqual(self.ask({"the text": {"reply": "[]"}}), ([], {}))
        self.assertEqual(self.ask({}, lights=()), ([], {}))
        self.assertIn("second look", self.ask({})[0][0])
        self.assertIn("second look", self.ask({"the text": {"failed": "a timeout"}})[0][0])

    def test_a_scan_to_read_again_is_asked_for_by_home_after(self):
        made = {"the text": {"reply": "[]"}}
        self.assertEqual(self.ask(made, channel="scan"), ([], {}))
        self.assertEqual(self.ask(made, channel="feed", misread=["lostClue"]), ([], {}))
        self.assertEqual(self.ask(made, channel="scan", misread=["lostClue"]), ([], {"times-1": ["lostClue"]}))
        self.assertIn("lostClue", self.ask(made, channel="scan", misread=["lostClue"], committed=None)[0][0])


if __name__ == "__main__":
    unittest.main()
