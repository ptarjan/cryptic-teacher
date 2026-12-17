import json
import os
import tempfile
import unittest
from unittest import mock

import _path  # puts tools/ on sys.path
import dir_cache


def fold(acc, line):
    row = json.loads(line)
    acc[row["edition"]] = row


def rows(n):
    return [{"edition": f"item/{i}", "verdicts": [{"id": f"t-{i}", "n": i, "ratio": 0.5, "ok": True, "x": None}],
             "scan": {"box": [i, 2, 3.25, 4]}} for i in range(n)]


class DenseFold(unittest.TestCase):
    """A fold made whole from the ledger is built again from one pickle of it (12-17: 450 MB cold against 193 MB,
    filed.jsonl); equal in every way a reader can tell."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.ledger = os.path.join(self.dir.name, "filed.jsonl")
        with open(self.ledger, "wb") as f:
            for r in rows(300):
                f.write(json.dumps(r).encode() + b"\n")
        dir_cache._READ.clear()

    def tearDown(self):
        dir_cache._READ.clear()
        self.dir.cleanup()

    def cold(self, **env):
        with mock.patch.object(dir_cache, "DENSE_MIN", 1), mock.patch.dict(os.environ, env):
            return dir_cache.appended(self.ledger, dict, fold, shared=True, compact_rows=True)

    def test_same_rows_same_order_as_plain_fold(self):
        want = {}
        with open(self.ledger, "rb") as f:
            for line in f:
                fold(want, line)
        plain = self.cold(CT_DENSE_FOLD="0")
        self.assertEqual(want, plain)
        dir_cache._READ.clear()
        dense = self.cold()
        self.assertEqual(list(want), list(dense))
        self.assertEqual(want, dense)
        self.assertIsNot(plain, dense)

    def test_the_acc_kept_is_the_one_returned_and_grows_on(self):
        got = self.cold()
        self.assertIs(dir_cache._READ[(self.ledger, fold, None)][3], got)
        with open(self.ledger, "ab") as f:
            f.write(json.dumps({"edition": "item/new", "scan": 1}).encode() + b"\n")
        again = dir_cache.appended(self.ledger, dict, fold, shared=True, compact_rows=True)
        self.assertEqual(len(again), 301)
        self.assertEqual(list(again)[-1], "item/new")

    def test_strings_stay_shared(self):
        got = self.cold()
        keys = {id(k) for r in got.values() for k in r["verdicts"][0]}
        self.assertEqual(len(keys), 5)

    def test_not_for_a_small_ledger_a_set_or_a_fold_not_asking_for_it(self):
        with mock.patch.object(dir_cache, "DENSE_MIN", 1 << 40), \
                mock.patch.object(dir_cache, "_dense_blob", side_effect=AssertionError("rebuilt")):
            dir_cache.appended(self.ledger, dict, fold, shared=True, compact_rows=True)
        dir_cache._READ.clear()
        self.assertIsNone(dir_cache._dense_blob({"a"}))
        self.assertIsNone(dir_cache._dense_blob([1]))
        self.assertIsNone(dir_cache._dense_blob({"a": lambda: 1}))
        with mock.patch.object(dir_cache, "DENSE_MIN", 1), \
                mock.patch.object(dir_cache, "_dense_blob", side_effect=AssertionError("rebuilt")):
            dir_cache.appended(self.ledger, dict, fold, shared=True)  # compact_rows off: left as folded

    def test_a_kept_fold_is_not_rebuilt(self):
        keep = (os.path.join(self.dir.name, "kept"), "code")
        with mock.patch.object(dir_cache, "DENSE_MIN", 1), mock.patch.object(dir_cache, "KEEP_EVERY", 1):
            dir_cache.appended(self.ledger, dict, fold, keep=keep, shared=True, compact_rows=True)
        dir_cache._READ.clear()
        with mock.patch.object(dir_cache, "DENSE_MIN", 1), \
                mock.patch.object(dir_cache, "_dense_blob", side_effect=AssertionError("rebuilt")):
            got = dir_cache.appended(self.ledger, dict, fold, keep=keep, shared=True, compact_rows=True)
        self.assertEqual(len(got), 300)


if __name__ == "__main__":
    unittest.main()
