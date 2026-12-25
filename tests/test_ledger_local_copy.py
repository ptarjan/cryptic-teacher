"""A ledger on the media share is read off its copy on the local disk (dir_cache.local_copy): opened on the share only
when its size or mtime moved, and then only for the bytes appended."""
import builtins
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _path  # puts tools/ on sys.path
import dir_cache
import downloads
import scan_crop
import scan_queue


def row(edition, *ids):
    return json.dumps({"edition": edition, "verdicts": [{"id": i, "wrote": True} for i in ids]}) + "\n"


class LocalCopyTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        tmp = Path(d.name)
        self.share = tmp / "share"
        self.share.mkdir()
        self.ledger = self.share / "filed.jsonl"
        self.ledger.write_text(row("A/1", "times-1") + row("A/2", "times-2"))
        for target, name, value in (
                (dir_cache, "MIRRORS", str(tmp / "mirrors")),
                (downloads, "on_media", lambda p: str(p).startswith(str(self.share))),
                (scan_queue, "LEDGERS", {"archive": self.ledger, "trove": tmp / "none.jsonl"}),
                (scan_queue, "REQUESTS", tmp / "own.jsonl"),
                (scan_queue, "SHARED_REQUESTS", self.share / "requests.jsonl")):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.dict(os.environ, {"CT_LEDGER_INDEX_DIR": str(tmp / "index"), "SCAN_LINE_INDEX_DIR": str(tmp)})
        p.start()
        self.addCleanup(p.stop)
        scan_queue.SHARED_REQUESTS.write_text('{"id": "times-1", "requestedAt": "2026-10-01"}\n')
        self.fresh()

    def fresh(self):
        """As a new process: nothing held in memory."""
        for held in (scan_queue._PARSED, scan_queue._KEPT, scan_queue._LINE_INDEX, scan_queue._SHARED_KEPT,
                     scan_crop._INDEXES, dir_cache._READ):
            held.clear()

    def opened(self, fn):
        """(fn(), the files of the share it opened)."""
        seen, real = [], builtins.open

        def spy(p, *a, **k):
            if str(p).startswith(str(self.share)):
                seen.append(Path(p).name)
            return real(p, *a, **k)
        with mock.patch.object(builtins, "open", spy):
            return fn(), seen

    def readers(self):
        return {
            "source_of": scan_queue.source_of("times-2")[1],
            "sources": sorted(scan_queue.sources()),
            "ledger_rows": sorted(scan_queue.ledger_rows(self.ledger, "edition")),
            "each_row": len(list(scan_queue.each_row(self.ledger))),
            "jsonl_rows": len(scan_queue.jsonl_rows(self.ledger)),
            "requests": len(scan_queue._lists()[1]),
            "crop": len(scan_crop._rows_for_id(self.ledger, "times-2")),
            "streamed": len(list(scan_crop._rows_naming(self.ledger, "times-2"))),
            "fold": len(dir_cache.appended(self.ledger, dict, lambda acc, line: acc.update({line: 1}))),
        }

    def test_an_unmoved_ledger_is_never_opened_on_the_share(self):
        first, seen = self.opened(self.readers)
        self.assertEqual(sorted(seen), ["filed.jsonl", "requests.jsonl"])  # each copied once, by its first reader
        self.fresh()
        again, seen = self.opened(self.readers)
        self.assertEqual((again, seen), (first, []))
        self.assertEqual(first["sources"], ["times-1", "times-2"])
        self.assertEqual(first["source_of"], "A/2")

    def test_an_append_goes_to_the_original_and_sends_only_its_own_bytes(self):
        self.readers()
        copy = Path(dir_cache.local_copy(self.ledger))
        inode = copy.stat().st_ino
        with mock.patch.object(scan_queue, "vlm_guard", lambda what: None), \
                mock.patch.object(scan_queue, "stamp", lambda ledger: None), \
                mock.patch.object(scan_queue, "lock_path", lambda ledger: copy.with_suffix(".held")):
            scan_queue.append(self.ledger, [json.loads(row("A/3", "times-3"))])
        self.assertIn("A/3", self.ledger.read_text())
        sent, real = [], dir_cache._read_some
        with mock.patch.object(dir_cache, "_read_some", lambda fh, n: sent.append(real(fh, n)) or sent[-1]):
            self.assertEqual(scan_queue.source_of("times-3")[1], "A/3")
        self.assertEqual(b"".join(sent).decode(), row("A/3", "times-3"))
        self.assertEqual(copy.stat().st_ino, inode)
        self.assertEqual(copy.read_bytes(), self.ledger.read_bytes())

    def test_a_rewrite_of_the_same_length_is_copied_again(self):
        copy = Path(dir_cache.local_copy(self.ledger))
        st = self.ledger.stat()
        self.ledger.write_text(row("B/1", "times-1") + row("A/2", "times-2"))
        os.utime(self.ledger, ns=(st.st_atime_ns, st.st_mtime_ns + 60 * 10 ** 9))
        dir_cache.local_copy(self.ledger)
        self.assertEqual(copy.read_bytes(), self.ledger.read_bytes())

    def test_an_mtime_that_settles_late_sends_nothing(self):
        dir_cache.local_copy(self.ledger)
        st = self.ledger.stat()
        os.utime(self.ledger, ns=(st.st_atime_ns, st.st_mtime_ns + 10 ** 9))
        with mock.patch.object(dir_cache, "_read_some", side_effect=AssertionError("read again")):
            dir_cache.local_copy(self.ledger)
        self.assertEqual(self.opened(lambda: dir_cache.local_copy(self.ledger))[1], [])

    def test_what_rewrites_a_ledger_reads_the_original(self):
        with mock.patch.object(dir_cache, "local_copy", side_effect=AssertionError("read off a copy")):
            self.assertEqual(len(scan_queue.jsonl_rows(self.ledger, original=True)), 2)
            self.assertEqual(len(scan_queue.ledger_rows(self.ledger, "edition", original=True)), 2)

    def test_a_missing_ledger_and_one_off_the_share(self):
        self.assertEqual(scan_queue.jsonl_rows(self.share / "none.jsonl"), [])
        self.assertEqual(dir_cache.local_copy("/elsewhere/filed.jsonl"), "/elsewhere/filed.jsonl")


if __name__ == "__main__":
    unittest.main()
