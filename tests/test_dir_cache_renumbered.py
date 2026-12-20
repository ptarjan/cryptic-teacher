"""The share numbers an unmoved ledger afresh: its local copy and its fold carry on from where they were (dir_cache)."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import dir_cache  # noqa: E402


def lines(keys):
    return b"".join(json.dumps({"key": k, "pad": "x" * 40}).encode() + b"\n" for k in keys)


def renumber(path, data):
    """`path` holding `data` as another file (a new inode), as a remembered-again file of the share looks."""
    Path(f"{path}.tmp").write_bytes(data)
    os.replace(f"{path}.tmp", path)


class RenumberedTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = d.name
        self.ledger = os.path.join(self.dir, "filed.jsonl")
        Path(self.ledger).write_bytes(lines("abc"))

    def test_copy_takes_only_the_appended_bytes(self):
        with mock.patch.object(dir_cache, "MIRRORS", os.path.join(self.dir, "mirrors")):
            local = dir_cache.mirrored(self.ledger)
            before = os.stat(local).st_ino
            renumber(self.ledger, lines("abcd"))
            self.assertEqual(dir_cache.mirrored(self.ledger), local)
            self.assertEqual(Path(local).read_bytes(), lines("abcd"))
            self.assertEqual(os.stat(local).st_ino, before)  # appended to, not copied again
            renumber(self.ledger, lines("bcdefg"))  # a row dropped, longer than before: other bytes at the copy's end
            self.assertEqual(Path(dir_cache.mirrored(self.ledger)).read_bytes(), lines("bcdefg"))

    def test_fold_takes_only_the_appended_lines(self):
        seen = []

        def fold(acc, raw):
            key = json.loads(raw)["key"]
            seen.append(key)
            acc[key] = 1

        dir_cache.appended(self.ledger, dict, fold)
        renumber(self.ledger, lines("abcd"))
        self.assertEqual(list(dir_cache.appended(self.ledger, dict, fold)), list("abcd"))
        self.assertEqual(seen, list("abcd"))
        renumber(self.ledger, lines("bcdefg"))
        self.assertEqual(list(dir_cache.appended(self.ledger, dict, fold)), list("bcdefg"))


if __name__ == "__main__":
    unittest.main()
