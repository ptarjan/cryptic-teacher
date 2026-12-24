#!/usr/bin/env python3
# The cloud batches' leases, choice of puzzles and intake (tools/cloud_burn.py):
#   - a puzzle is lent to one batch at a time, however many ask at once;
#   - a lease that ends gives its puzzle back to the queue, and a result that comes after is left;
#   - only a cold solve that needs no page image, blog post, private file or home network is lent;
#   - a result with anything but a run's own files in it is refused and its puzzle given back;
#   - off is the default, and a session that will not start gives its puzzles back.
#
#     python3 tests/test_cloud_burn.py
import contextlib
import io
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
import cloud_burn as cb
import corroborate
import fetch_puzzle
import prereset_plan
import puzzle_paths

BASE = "a" * 40
SID = "01234567-89ab-cdef-0123-456789abcdef"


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
        env = mock.patch.dict(os.environ, {"CT_CLOUD_DIR": str(self.dir / "cloud")})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("CT_BURN_RUNS", None)
        cb.root().mkdir()
        out = contextlib.redirect_stdout(io.StringIO())
        self.said = out.__enter__()
        self.addCleanup(out.__exit__, None, None, None)

    def pick(self, batch, size, queue, home=(), refused=(), now=None):
        with mock.patch.object(cb, "home_only", lambda pid: "home" if pid in home else None), \
             mock.patch.object(cb, "refused_at_home", lambda ids: set(refused)):
            return cb.pick(batch, size, queue, now=now)

    def lend(self, batch, *ids, until=None):
        until = until or time.time() + 999
        with cb.locked():
            for p in ids:
                self.assertTrue(cb._take(p, batch, until))
            cb._save(batch, {"ids": list(ids), "at": 0, "until": int(until)})

    def freed(self):
        path = cb.root() / "freed"
        return path.read_text().split() if path.exists() else []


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
        cb.store("times-1", {"rc": b"0"})
        self.assertTrue(cb.leased("times-1"))
        self.assertFalse(cb.end_expired("times-1"))
        cb.settle("times-1", "landed")
        self.assertFalse(cb.leased("times-1"))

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

    def test_too_few_are_not_worth_a_session(self):
        self.assertEqual(self.pick("batch-a", 20, ["times-1", "times-2"]), [])
        self.assertFalse(cb.leased("times-1"))
        self.assertEqual(self.pick("batch-a", 2, ["times-1", "times-2"]), ["times-1", "times-2"])

    def test_a_puzzle_is_sent_once(self):
        cb.log("sent", "batch-a", "times-1")
        self.assertEqual(self.pick("batch-b", 1, ["times-1", "times-2"]), ["times-2"])

    def why(self, puzzle, **more):
        path = self.dir / "p.json"
        path.write_text("{}")
        said = {"unsolved": True, "posts": False, "no_image": True, "path": path, **more}
        with mock.patch.object(puzzle_paths, "find", lambda pid: said["path"]), \
             mock.patch.object(fetch_puzzle, "read_puzzle_file", lambda p: puzzle), \
             mock.patch.object(prereset_plan, "unsolved", lambda pid: said["unsolved"]), \
             mock.patch.object(corroborate, "needs_posts", lambda pid: said["posts"]), \
             mock.patch.object(annotate_check, "no_page_image", lambda p: said["no_image"]), \
             mock.patch.dict(os.environ, {"CT_MAIN_CHECKOUT": str(self.dir)}):
            return cb.home_only("times-1")

    def test_what_is_lent(self):
        plain = {"entries": [{"clue": {"text": "x"}}]}
        self.assertIsNone(self.why(plain))
        self.assertIn("page image", self.why(plain, no_image=False))
        self.assertIn("blog", self.why(plain, posts=True))
        self.assertIn("published", self.why(plain, unsolved=False))
        self.assertIn("partly hinted", self.why({"entries": [{"annotation": {}}, {"annotation": {"x": 1}}]}))
        self.assertIn("preamble", self.why({**plain, "preamble": "Read me"}))
        self.assertIsNone(self.why({**plain, "preamble": "Read me", "preambleGrants": {}}))
        self.assertTrue(self.why(plain, path=None))
        (self.dir / ".failed_fills").mkdir()
        (self.dir / ".failed_fills" / "times-1.reuse").touch()
        self.assertIn("kept at home", self.why(plain))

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
        self.assertIn("start batch-a RUN opus medium times-1 times-2\n", brief)
        self.assertNotIn(str(Path.home()), brief)
        self.assertNotRegex(brief, r"@|/data|/Users|/Volumes")
        self.assertGreater(cb.lease_of("times-1")[0], time.time() + cb.HOURS * 3600 - 60)

    def test_one_that_does_not_start_gives_them_back_and_rests(self):
        self.lend("batch-a", "times-1", "times-2")
        self.assertFalse(self.send(1)[0])
        self.assertEqual(self.freed(), ["times-1", "times-2"])
        self.assertFalse(cb.leased("times-1") or cb.batches())
        self.assertEqual(self.pick("batch-b", 1, ["times-9"]), [])
        self.assertEqual(self.pick("batch-b", 1, ["times-1"], now=time.time() + cb.REST_S + 9), ["times-1"])


class Intake(Case):
    def refused(self, files):
        with self.assertRaises(cb.Refused) as said:
            cb.read_result("times-1", files)
        return str(said.exception)

    def test_a_runs_own_files_are_taken(self):
        shard = min(cb.own_shards("times-1"))
        got = cb.read_result("times-1", {**result(), shard: ("100644", b"{}")})
        self.assertEqual(got[shard], b"{}")
        # What does not parse is the applier's to refuse, as a local run's is.
        self.assertEqual(cb.read_result("times-1", result(fill__json=b"{"))["fill.json"], b"{")

    def test_anything_else_is_not(self):
        plain = ("100644", b"{}")
        for rel in ("files/puzzles/times/1900/times-1.json", "rows/tools/fetch_puzzle.py", "../x", "rows/../../x",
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


class Poll(Case):
    """Against a real origin: the branch as tools/cloud_run.sh pushes it."""

    def setUp(self):
        super().setUp()
        self.origin, self.repo = self.dir / "origin", self.dir / "repo"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "master", str(self.origin)], check=True)
        subprocess.run(["git", "clone", "-q", str(self.origin), str(self.repo)], check=True, capture_output=True)
        self.git("commit", "-q", "--allow-empty", "-m", "master")
        self.git("push", "-q", "origin", "HEAD:refs/heads/master")
        self.base = self.git("rev-parse", "HEAD").strip().encode()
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
        cb.settle("times-1", "landed")
        self.push("batch-a", {"times-1": ok}, "3 of 4\n\nCloud-Run: cw-1\nCloud-Report: cw-1")
        cb.poll()
        self.assertFalse((cb.root() / "in" / "times-1").exists())
        self.assertEqual(self.freed(), ["times-2", "times-3", "times-4"])
        self.assertIn("1 landed/h", cb.status())
        self.assertTrue(self.heads())
        cb.poll(now=time.time() + cb.KEEP_BRANCH_S + 60)
        self.assertEqual((self.heads(), cb.batches()), ([], {}))
        self.assertTrue(self.git("ls-remote", "origin", "refs/heads/master"))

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


class Pack(Case):
    def test_only_its_own_shards_leave(self):
        own = min(cb.own_shards("times-1"))
        for rel in (own, "rows/tools/fetch_puzzle.py", "rows/tools/data/other.json", "fill.json"):
            (self.dir / "out" / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.dir / "out" / rel).write_text("{}")
        cb.pack("times-1", self.dir / "out")
        left = sorted(p.relative_to(self.dir / "out").as_posix() for p in (self.dir / "out").rglob("*") if p.is_file())
        self.assertEqual(left, sorted([own, "fill.json"]))


if __name__ == "__main__":
    unittest.main()
