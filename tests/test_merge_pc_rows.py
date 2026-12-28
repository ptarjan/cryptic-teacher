"""The gaming PC's ledger rows are added to the ledgers here once, whole, byte for byte, and never so that an older
read becomes the standing one (tools/merge_pc_rows.py). Everything is scratch files under a temp dir."""
import contextlib
import hashlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _path  # puts tools/ on sys.path
import merge_pc_rows as pc
import scan_queue

OLD, MID, NEW = "2026-12-01T00:00:00+00:00", "2026-12-10T00:00:00+00:00", "2026-12-20T00:00:00+00:00"
FIRST = "filed.20261225T165302.jsonl"


def row(edition, at=None, *ids, **more):
    out = {"edition": edition, "scan": {}, **more}
    if at:
        out["readAt"] = at
        out["verdicts"] = [{"id": i} for i in ids]
    return json.dumps(out) + "\n"


class MergeTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        tmp = Path(d.name)
        self.drop = tmp / "_from_pc"
        self.drop.mkdir()
        self.ledger = tmp / "filed.jsonl"
        self.state = tmp / "state" / "pc-merged.json"
        self.ledgers = {"filed": self.ledger, "filed-gale": tmp / "filed-gale.jsonl"}
        # sources() and source_of read the scratch ledger alone, and keep nothing outside the temp dir
        for target, value in ((scan_queue.LEDGERS, {"archive": self.ledger, "trove": tmp / "none.jsonl"}),):
            p = mock.patch.dict(target, value, clear=True)
            p.start()
            self.addCleanup(p.stop)

    def drop_file(self, text, name=FIRST, sum_of=None):
        (self.drop / name).write_text(text)
        digest = hashlib.sha256((sum_of or text).encode()).hexdigest()
        (self.drop / (name + ".sha256")).write_text(f"{digest}  {name}\n")

    def tick(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            problems = pc.tick(self.drop, self.ledgers, self.state)
        return problems, out.getvalue()

    def standing(self, edition):
        return scan_queue.ledger_rows(self.ledger, "edition")[edition]

    def test_appends_the_files_bytes_once_and_leaves_out_rows_already_there(self):
        held, new = row("A/1", OLD, "times-1"), row("A/2", NEW, "times-2")
        self.ledger.write_text(held)
        self.drop_file(held + new)
        problems, log = self.tick()
        self.assertEqual(problems, [])
        self.assertEqual(self.ledger.read_text(), held + new)
        self.assertIn(f"merged {FIRST} -> filed.jsonl: 1 rows added, 1 skipped", log)
        self.assertTrue((self.drop / FIRST).exists())
        self.assertEqual(self.tick()[1], "")
        self.assertEqual(self.ledger.read_text(), held + new)

    def test_an_older_read_does_not_become_the_standing_one(self):
        newer = row("A/1", NEW, "times-1")
        self.ledger.write_text(newer)
        older = row("A/1", OLD, "times-1", scan={"old": 1})
        self.drop_file(older)
        self.tick()
        self.assertEqual(self.ledger.read_text(), newer + older + newer)
        self.assertEqual(self.standing("A/1")["readAt"], NEW)

    def test_a_row_with_no_read_time_does_not_displace_a_read_one_but_a_rescan_of_it_does(self):
        read = row("A/1", MID, "times-1")
        self.ledger.write_text(read)
        rescanned = row("A/2", MID, "times-2", scan={"again": 1})
        self.drop_file(row("A/1") + row("A/3") + rescanned)
        self.ledger.write_text(read + row("A/2", MID, "times-2"))
        self.tick()
        self.assertEqual(self.standing("A/1")["readAt"], MID)
        self.assertEqual(self.standing("A/2")["scan"], {"again": 1})
        self.assertNotIn("readAt", self.standing("A/3"))

    def test_an_older_read_of_another_edition_does_not_take_a_puzzle(self):
        a, b = row("A/1", OLD, "times-1"), row("B/1", NEW, "times-1")
        self.ledger.write_text(a + b)
        self.drop_file(row("A/1", OLD, "times-1", scan={"again": 1}))
        self.tick()
        self.assertEqual(scan_queue.source_of("times-1")[1], "B/1")
        self.assertEqual(scan_queue.sources()["times-1"][1], "B/1")
        self.assertEqual(self.standing("A/1")["scan"], {"again": 1})

    def test_bringing_one_puzzle_back_keeps_its_editions_later_row_standing(self):
        first, later = row("B/1", NEW, "times-1"), row("B/1", NEW, "times-2", scan={"later": 1})
        self.ledger.write_text(first + later)
        self.drop_file(row("A/1", OLD, "times-1"))
        self.tick()
        self.assertEqual(scan_queue.source_of("times-1")[1], "B/1")
        self.assertEqual(self.standing("B/1")["scan"], {"later": 1})

    def test_rows_out_of_order_within_a_file_leave_the_newest_standing(self):
        self.ledger.write_text("")
        self.drop_file(row("A/1", NEW, "times-1") + row("A/1", OLD, "times-1"))
        self.tick()
        self.assertEqual(self.standing("A/1")["readAt"], NEW)

    def test_a_file_that_fails_adds_nothing_and_is_reported_once(self):
        held = row("A/1", OLD, "times-1")
        self.ledger.write_text(held)
        good = row("A/2", NEW, "times-2")
        for text, sum_of, why in ((good, good + "x", "sha256"),
                                  (good + row("A/3").rstrip("\n"), None, "no newline")):
            self.drop_file(text, sum_of=sum_of)
            problems, log = self.tick()
            self.assertEqual(len(problems), 1, why)
            self.assertIn(why, problems[0])
            self.assertIn("FAILED " + FIRST, log)
            self.assertEqual(self.tick()[0], [], why)
            self.assertEqual(self.ledger.read_text(), held, why)
        self.drop_file(good)
        self.tick()
        self.assertEqual(self.ledger.read_text(), held + good)

    def test_a_line_that_is_no_row_is_set_aside_and_holds_back_no_other(self):
        self.ledger.write_text("")
        good, later = row("A/1", NEW, "times-1"), row("A/2", NEW, "times-2")
        bad = ['{"date": "2008-10-07"}\n', "{torn\n", '{"edition": "A/3"}\n', row("A/4", "yesterday")]
        self.drop_file(bad[0] + good + "".join(bad[1:]) + later)
        problems, _ = self.tick()
        self.assertEqual(self.ledger.read_text(), good + later)
        self.assertEqual((self.drop / (FIRST + ".bad")).read_text(), "".join(bad))
        self.assertEqual(len(problems), 1)
        self.assertIn("4 lines that are no ledger row (first: line 1: no edition)", problems[0])
        self.assertEqual(self.tick(), ([], ""))

    def test_a_file_waits_for_its_sum(self):
        self.ledger.write_text("")
        (self.drop / FIRST).write_text(row("A/1", OLD, "times-1"))
        problems, log = self.tick()
        self.assertEqual(problems, [])
        self.assertIn("waiting for", log)
        os.utime(self.drop / FIRST, (0, 0))
        self.assertIn(f"no {FIRST}.sha256", self.tick()[0][0])
        self.assertEqual(self.ledger.read_text(), "")

    def test_each_file_goes_to_the_ledger_of_its_name(self):
        self.ledger.write_text("")
        self.ledgers["filed-gale"].write_text("")
        self.drop_file(row("A/1", OLD, "times-1"))
        self.drop_file(row("G/1", OLD, "times-2"), name="filed-gale.20261225T165304.jsonl")
        self.tick()
        self.assertIn('"A/1"', self.ledger.read_text())
        self.assertIn('"G/1"', self.ledgers["filed-gale"].read_text())

    def test_a_run_that_dies_mid_write_adds_no_row_twice(self):
        held = row("A/1", NEW, "times-1")
        rows = [row("A/2", NEW, "times-2"), row("A/1", OLD, "times-1"), row("A/3", NEW, "times-3")]
        real = os.write
        for cut in (len(rows[0]) - 1, len(rows[0]), len(rows[0]) + len(rows[1]), len(rows[0]) + len(rows[1]) + 7):
            self.ledger.write_text(held)
            self.state.unlink(missing_ok=True)
            self.drop_file("".join(rows))
            calls = []

            def dies(fd, data):
                if calls:
                    raise OSError("died")
                calls.append(1)
                return real(fd, bytes(data[:cut]))

            with mock.patch.object(scan_queue.os, "write", dies):
                self.assertIn("deferred", self.tick()[1], cut)
            self.tick()
            lines = self.ledger.read_text().splitlines(keepends=True)
            for r in rows:
                self.assertEqual(lines.count(r), 1, (cut, r))
            self.assertEqual(self.standing("A/1")["readAt"], NEW, cut)
            self.assertEqual(self.standing("A/3")["readAt"], NEW, cut)

    def test_past_its_time_the_other_files_wait_for_the_next_tick(self):
        self.ledger.write_text("")
        later = "filed.20261226T010101.jsonl"
        self.drop_file(row("A/1", OLD, "times-1"))
        self.drop_file(row("A/2", OLD, "times-2"), later)
        with mock.patch.object(pc, "MERGE_S", 0):
            said = self.tick()[1]
            self.assertIn("the rest at the next tick", said)
            self.assertEqual(self.ledger.read_text(), row("A/1", OLD, "times-1"))
            self.assertIn(f"merged {later}", self.tick()[1])  # one a tick at the least
        self.assertEqual(self.ledger.read_text(), row("A/1", OLD, "times-1") + row("A/2", OLD, "times-2"))

    def test_a_run_that_dies_before_its_record_adds_nothing_again(self):
        self.ledger.write_text(row("A/1", NEW, "times-1"))
        self.drop_file(row("A/1", OLD, "times-1"))
        self.tick()
        after = self.ledger.read_text()
        self.state.write_text(json.dumps({"pending": {FIRST: {"sizeBefore": len(row("A/1", NEW, "times-1"))}}}))
        self.assertIn("0 rows added, 1 skipped", self.tick()[1])
        self.assertEqual(self.ledger.read_text(), after)


class TickTest(unittest.TestCase):
    def test_the_hourly_tick_merges_even_while_the_pass_is_held(self):
        import corpus_queue
        ran = []
        with mock.patch.object(pc, "tick", lambda: ran.append("merge") or ["bad file"]), \
                mock.patch.object(corpus_queue, "wake", lambda text, dry: ran.append(text)), \
                mock.patch.object(corpus_queue, "tick", lambda dry, chained: ran.append("tick")):
            corpus_queue.main(["tick"])
            self.assertEqual(ran, ["merge", "bad file", "tick"])
            ran.clear()
            corpus_queue.main(["tick", "--dry-run"])
            self.assertEqual(ran, ["tick"])


if __name__ == "__main__":
    unittest.main()
