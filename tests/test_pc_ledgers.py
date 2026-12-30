"""Ledger rows cross between the ledgers here, the share's old copies and the PC's mirror with none lost
(tools/pc_ledgers.py). The mirror's shell commands run here, on scratch files under a temp dir."""
import contextlib
import hashlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _path  # puts tools/ on sys.path
import pc_ledgers
import scan_queue

FILED = "filed.jsonl"


def row(n, at="2026-12-10T00:00:00+00:00"):
    return json.dumps({"edition": f"A/{n}", "scan": {}, "readAt": at}) + "\n"


def sh(command, data=None):
    return subprocess.run(["sh", "-c", command], input=data or b"", capture_output=True, check=True).stdout


class ExchangeTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        tmp = Path(d.name)
        self.here, self.share, self.pc = tmp / "here", tmp / "share", tmp / "pc"
        self.state = tmp / "state" / "pc-ledgers.json"
        for folder in (self.here, self.share):
            folder.mkdir()
            (folder / FILED).write_text(row(1) + row(2))
        self.mirror = pc_ledgers.Mirror(str(self.pc), sh)
        for patch in (mock.patch.dict(scan_queue.LEDGERS, {"archive": self.here / FILED}, clear=True),
                      mock.patch.object(scan_queue, "REQUESTS", tmp / "requests.jsonl"),
                      mock.patch.object(pc_ledgers, "QUIET", 2)):
            patch.start()
            self.addCleanup(patch.stop)

    def tick(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return pc_ledgers.tick(self.mirror, self.here, self.share, self.state)

    def lines(self, path):
        return sorted(set(path.read_text().splitlines(True)))

    def append(self, path, text):
        with open(path, "a") as f:
            f.write(text)

    def pc_drop(self, text, name="filed.20261230T160000.jsonl"):
        drop = self.pc / "archive_org_editions" / "_from_pc"
        drop.mkdir(parents=True, exist_ok=True)
        (drop / name).write_text(text)
        (drop / (name + ".sha256")).write_text(hashlib.sha256(text.encode()).hexdigest() + "\n")

    def mirrored(self):
        return self.pc / "archive_org_editions" / FILED

    def test_rows_of_every_side_reach_the_others_and_the_share_is_let_go(self):
        self.append(self.share / FILED, row(3))  # a process begun before the move
        self.append(self.here / FILED, row(4))
        self.assertEqual(self.tick(), [])
        every = [row(1), row(2), row(3), row(4)]
        self.assertEqual(self.lines(self.here / FILED), every)
        self.assertEqual(self.lines(self.share / FILED), every)
        self.assertEqual(self.mirrored().read_bytes(), (self.here / FILED).read_bytes())

        self.pc_drop(row(5))  # the PC now reads the mirror
        self.assertEqual(self.tick(), [])
        self.assertEqual(self.lines(self.here / FILED), every + [row(5)])
        self.assertEqual(self.lines(self.share / FILED), every)  # no longer fed
        self.assertEqual(self.mirrored().read_bytes(), (self.here / FILED).read_bytes())

        self.tick()
        self.tick()
        self.assertIn("retired", json.loads(self.state.read_text()))
        self.append(self.share / FILED, row(6))
        self.tick()
        self.assertNotIn(row(6), self.lines(self.here / FILED))

    def test_a_same_length_change_is_sent(self):
        self.tick()
        good = self.mirrored().read_bytes()
        self.mirrored().write_bytes(good.replace(b"A/1", b"A/9"))
        self.tick()
        self.assertEqual(self.mirrored().read_bytes(), good)

    def test_the_trove_ledger_comes_whole_from_the_mirror(self):
        here = self.here.parent / "_manifests" / "trove-filed.live.jsonl"
        theirs = self.pc / "_manifests" / "trove-filed.live.jsonl"
        self.tick()
        self.assertTrue(theirs.parent.is_dir())  # for the PC to write into
        self.assertFalse(here.exists())
        for text in ('{"article": "1"}\n', '{"article": "2"}\n'):  # rewritten, the same length
            theirs.write_text(text)
            os.utime(theirs, (1_700_000_000, 1_700_000_000))
            self.tick()
            self.assertEqual(here.read_text(), text)
            self.assertEqual(here.stat().st_mtime, 1_700_000_000)

        def torn(command, data=None):
            out = sh(command, data)
            return out[:-1] if command.startswith("cat ") else out

        theirs.write_text('{"article": "3"}\n')
        with self.assertRaises(OSError):
            pc_ledgers.fetch_file(pc_ledgers.Mirror(str(self.pc), torn), "_manifests/trove-filed.live.jsonl", here)
        self.assertEqual(here.read_text(), '{"article": "2"}\n')

    def test_a_rewritten_share_ledger_is_reported_once_and_not_taken(self):
        self.tick()
        (self.share / FILED).write_text(row(7) + row(8) + row(9))
        self.assertEqual(len(self.tick()), 1)
        self.assertEqual(self.tick(), [])
        self.assertNotIn(row(7), self.lines(self.here / FILED))


if __name__ == "__main__":
    unittest.main()
