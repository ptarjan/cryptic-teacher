import json
import os
import pickle
import tempfile
import unittest
from unittest import mock

import _path  # puts tools/ on sys.path
import dir_cache


def row_of(n):
    return {"edition": f"item/{n}", "readAt": f"2026-12-05T10:00:{n % 60:02d}", "filesHash": "h" * 40 + str(n),
            "verdicts": [{"id": f"times-{n}", "number": 20000 + n, "answered": True, "blank": [], "ratio": 0.5}],
            "scan": {"puzzles": [{"number": 20000 + n, "box": [10, 20, 300, 400]}], "solutions": []}}


def fold(acc, line):
    row = json.loads(line)
    acc[row["edition"]] = row


def lines_of(rows):
    return b"".join(json.dumps(r).encode() + b"\n" for r in rows)


def key_objects(acc):
    """{key text: the set of ids of the objects used for it} over every dict of every row."""
    out = {}

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                out.setdefault(k, set()).add(id(k))
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    for row in acc.values():
        walk(row)
    return out


class Compact(unittest.TestCase):
    def test_equal_in_value_and_atoms_shared(self):
        a = json.loads(json.dumps({"k": ["xyz" + "1", 100000 + 1, 5, None, True, 1.5], "n": {"k": "xyz1"}}))
        b = dir_cache.compact(a, {})
        self.assertEqual(a, b)
        self.assertIsNot(a, b)
        self.assertIs(b["k"][0], b["n"]["k"])  # the equal strings are one object
        self.assertEqual([type(x) for x in b["k"]], [type(x) for x in a["k"]])
        self.assertIs(next(iter(b["n"])), next(iter(b)))  # and so are the keys

    def test_compacted_tells_a_copy_per_row_from_shared_keys(self):
        rows = {f"e{i}": json.loads(json.dumps(row_of(i))) for i in range(5)}
        self.assertFalse(dir_cache.compacted(rows))
        memo = {}
        shared = {k: dir_cache.compact(v, memo) for k, v in rows.items()}
        self.assertTrue(dir_cache.compacted(shared))
        self.assertTrue(dir_cache.compacted({}))
        self.assertTrue(dir_cache.compacted({"a": 1}))


class Folded(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.ledger = os.path.join(self.dir.name, "filed.jsonl")
        self.keep = (os.path.join(self.dir.name, "kept"), "fold source")
        dir_cache._READ.clear()
        self.addCleanup(dir_cache._READ.clear)

    def write(self, rows, mode="wb"):
        with open(self.ledger, mode) as f:
            f.write(lines_of(rows))

    def test_rows_are_the_same_with_and_without_compaction_and_share_their_keys(self):
        self.write([row_of(i) for i in range(30)])
        plain = dir_cache.appended(self.ledger, dict, fold, shared=True)
        self.assertGreater(max(len(v) for v in key_objects(plain).values()), 1)
        dir_cache._READ.clear()
        got = dir_cache.appended(self.ledger, dict, fold, shared=True, compact_rows=True)
        self.assertEqual(got, plain)
        self.assertEqual({k: len(v) for k, v in key_objects(got).items()}, {k: 1 for k in key_objects(got)})
        self.assertEqual(got["item/7"]["verdicts"][0]["number"], 20007)

    def test_a_line_appended_later_is_folded_and_shared_and_the_reader_before_keeps_its_acc(self):
        self.write([row_of(i) for i in range(5)])
        first = dir_cache.appended(self.ledger, dict, fold, shared=True, compact_rows=True)
        before = dict(first)
        self.write([row_of(5), {**row_of(2), "readAt": "later"}], "ab")
        second = dir_cache.appended(self.ledger, dict, fold, shared=True, compact_rows=True)
        self.assertEqual(sorted(second), [f"item/{i}" for i in range(6)])
        self.assertEqual(second["item/2"]["readAt"], "later")
        self.assertEqual(first, before)  # the acc handed out before is unchanged
        self.assertIs(second["item/0"], first["item/0"])  # an untouched row is the same object
        self.assertEqual(len(key_objects({"a": second["item/5"], "b": second["item/2"]})["edition"]), 1)

    def test_a_partial_last_line_waits_and_blank_lines_are_skipped(self):
        with open(self.ledger, "wb") as f:
            f.write(lines_of([row_of(1)]) + b"\n   \n" + json.dumps(row_of(2)).encode())
        got = dir_cache.appended(self.ledger, dict, fold, shared=True, compact_rows=True)
        self.assertEqual(sorted(got), ["item/1"])
        with open(self.ledger, "ab") as f:
            f.write(b"\n")
        got = dir_cache.appended(self.ledger, dict, fold, shared=True, compact_rows=True)
        self.assertEqual(sorted(got), ["item/1", "item/2"])

    def test_a_kept_fold_of_per_row_copies_is_compacted_and_written_again(self):
        self.write([row_of(i) for i in range(40)])
        raw = {}
        with open(self.ledger, "rb") as f:
            for line in f:
                fold(raw, line)
        self.assertFalse(dir_cache.compacted(raw))
        path = dir_cache._keep_path(self.keep, self.ledger)
        size = os.path.getsize(self.ledger)
        with open(self.ledger, "rb") as f:
            f.seek(size - 64)
            tail = f.read()
        dir_cache._keep_save(path, (os.stat(self.ledger).st_ino, size, tail, raw))
        old_size = os.path.getsize(path)
        got = dir_cache.appended(self.ledger, dict, fold, keep=self.keep, shared=True, compact_rows=True)
        self.assertEqual(got, raw)
        self.assertTrue(dir_cache.compacted(got))
        with open(path, "rb") as f:
            saved = pickle.load(f)
        self.assertTrue(dir_cache.compacted(saved[3]))
        self.assertEqual(saved[3], raw)
        self.assertLess(os.path.getsize(path), old_size)
        # and a process that starts on the rewritten file takes it as it is, folding only what is appended
        dir_cache._READ.clear()
        self.write([row_of(99)], "ab")
        again = dir_cache.appended(self.ledger, dict, fold, keep=self.keep, shared=True, compact_rows=True)
        self.assertEqual(len(again), 41)
        self.assertEqual(again["item/3"], raw["item/3"])

    def test_the_kept_tail_is_the_last_64_bytes_of_what_was_consumed(self):
        self.write([row_of(i) for i in range(3)])
        with mock.patch.object(dir_cache, "KEEP_EVERY", 1):
            dir_cache.appended(self.ledger, dict, fold, keep=self.keep, shared=True, compact_rows=True)
        with open(dir_cache._keep_path(self.keep, self.ledger), "rb") as f:
            _, done, tail, _ = pickle.load(f)
        with open(self.ledger, "rb") as f:
            whole = f.read()
        self.assertEqual(done, len(whole))
        self.assertEqual(tail, whole[-64:])
        # a short append: the tail joins the bytes before it
        small = os.path.join(self.dir.name, "small.jsonl")
        with open(small, "wb") as f:
            f.write(b'{"edition": "a"}\n')
        dir_cache.appended(small, dict, fold, shared=True)
        with open(small, "ab") as f:
            f.write(b'{"edition": "b"}\n')
        dir_cache.appended(small, dict, fold, shared=True)
        self.assertEqual(dir_cache._READ[(small, fold, None)][2], b'{"edition": "a"}\n{"edition": "b"}\n')

    def test_off_by_the_environment(self):
        self.write([row_of(i) for i in range(10)])
        with mock.patch.dict(os.environ, {"CT_COMPACT_ROWS": "0"}):
            got = dir_cache.appended(self.ledger, dict, fold, shared=True, compact_rows=True)
        self.assertGreater(max(len(v) for v in key_objects(got).values()), 1)


if __name__ == "__main__":
    unittest.main()
