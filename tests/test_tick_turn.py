#!/usr/bin/env python3
"""A starved tick leaves its work for the next one, never for good (tools/tick_turn.py); and the Gale tick folds a
ledger the share has numbered afresh from where it stopped (gale_inbox.ledger_summary)."""
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _path  # puts tools/ on sys.path
import dir_cache
import gale_inbox
import tick_turn


class TurnTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.stamp = Path(d.name) / "stamp"
        self.out = io.StringIO()

    def turn(self, why, later=0):
        at = self.stamp.stat().st_mtime if self.stamp.exists() else 1e9
        return tick_turn.turn(self.stamp, at + later, lambda: why, self.out)

    def test_room_starts_and_says_nothing(self):
        self.assertTrue(self.turn(None))
        self.assertEqual((self.stamp.exists(), self.out.getvalue()), (False, ""))

    def test_starved_is_put_off_and_said_once(self):
        self.assertFalse(self.turn("processor time"))
        self.assertFalse(self.turn("processor time", 600))
        self.assertEqual(self.out.getvalue().count("\n"), 1)
        self.assertTrue(self.turn(None, 660))
        self.assertFalse(self.stamp.exists())

    def test_starved_too_long_starts_all_the_same(self):
        self.turn("memory")
        self.assertFalse(self.turn("memory", tick_turn.PUT_OFF_MAX - tick_turn.EARLY - 1))
        self.assertTrue(self.turn("memory", tick_turn.PUT_OFF_MAX - 20))  # the timer fired on time, asked sooner
        self.assertFalse(self.stamp.exists())  # the next one starved waits its own turn

    def test_share(self):
        def clock(step):
            t = [0.0]

            def read():
                t[0] += step
                return t[0]
            return read
        self.assertTrue(tick_turn.share_got(clock(0.01), clock(0.01)))
        self.assertFalse(tick_turn.share_got(clock(0.001), clock(0.1)))

    def test_what_is_short(self):
        self.assertEqual(tick_turn.why_not(lambda: True, lambda: False), "memory")
        self.assertEqual(tick_turn.why_not(lambda: False, lambda: True), "processor time")
        self.assertIsNone(tick_turn.why_not(lambda: True, lambda: True))


class LedgerSummaryTest(unittest.TestCase):
    def test_a_renumbered_ledger_is_not_read_again(self):
        with tempfile.TemporaryDirectory() as d:
            ledger, cache = Path(d) / "filed.jsonl", Path(d) / "sum.pickle"

            def rows(keys):
                return b"".join(json.dumps({"edition": f"i/{k}", "filesHash": k}).encode() + b"\n" for k in keys)

            def write(keys):
                Path(f"{ledger}.tmp").write_bytes(rows(keys))
                os.replace(f"{ledger}.tmp", ledger)  # another inode, as on the share

            def summary():
                seen = []
                real = json.loads
                with mock.patch.object(dir_cache, "MIRRORS", None), \
                        mock.patch.object(gale_inbox.json, "loads", lambda s: seen.append(1) or real(s)):
                    return sorted(gale_inbox.ledger_summary([ledger], cache)), len(seen)

            write("abc")
            self.assertEqual(summary(), (["i/a", "i/b", "i/c"], 3))
            write("abc")
            self.assertEqual(summary(), (["i/a", "i/b", "i/c"], 0))
            write("abcd")
            self.assertEqual(summary(), (["i/a", "i/b", "i/c", "i/d"], 1))
            write("xy")  # shorter: another ledger
            self.assertEqual(summary(), (["i/x", "i/y"], 2))


if __name__ == "__main__":
    unittest.main()
