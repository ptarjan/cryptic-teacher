import os
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import dir_cache  # noqa: E402


def fold(acc, line):
    k, v = line.split(b"=")
    acc[k] = v


class SharedFold(unittest.TestCase):
    def test_threads_share_one_acc_and_a_reader_keeps_its_own_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "l")
            with open(p, "wb") as f:
                f.write(b"a=1\n")
            first = dir_cache.appended(p, dict, fold, shared=True)
            got = []
            t = threading.Thread(target=lambda: got.append(dir_cache.appended(p, dict, fold, shared=True)))
            t.start()
            t.join()
            self.assertIs(got[0], first)
            with open(p, "ab") as f:
                f.write(b"b=2\n")
            second = dir_cache.appended(p, dict, fold, shared=True)
            self.assertEqual(sorted(second), [b"a", b"b"])
            self.assertEqual(sorted(first), [b"a"])
            os.environ["CT_SHARED_FOLDS"] = "0"
            try:
                got.clear()
                t = threading.Thread(target=lambda: got.append(dir_cache.appended(p, dict, fold, shared=True)))
                t.start()
                t.join()
                self.assertIsNot(got[0], second)
            finally:
                del os.environ["CT_SHARED_FOLDS"]


if __name__ == "__main__":
    unittest.main()
