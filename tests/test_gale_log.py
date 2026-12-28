#!/usr/bin/env python3
"""tools/gale_log.py: a Gale log asked by key says what a parse of the whole log says, and the log itself is read once,
then only where it grew. Synthetic logs in a temp dir; nothing is asked of Gale."""
import builtins
import contextlib
import datetime
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _path  # puts tools/ on sys.path
import gale_docs
import gale_fetch
import gale_inbox
import gale_log


def entry(n, **more):
    return {"doc": f"D{n}", "title": f"Crossword No. {n:,}", "page": n % 40, "records": [f"R{n}" * 20], "matcher": 8, **more}


class Reads:
    """The bytes read of `path` through Python's own files."""

    def __init__(self, path):
        self.path, self.bytes = str(path), 0

    def __enter__(self):
        real, me = io.open, self

        class Counted(io.FileIO):
            def readinto(self, b):
                n = super().readinto(b)
                me.bytes += n or 0
                return n

            def readall(self):
                out = super().readall()
                me.bytes += len(out)
                return out

        def opened(file, mode="r", *a, **k):
            if str(file) != me.path or set(mode) & set("wa+"):
                return real(file, mode, *a, **k)
            raw = io.BufferedReader(Counted(os.fspath(file)))
            return raw if "b" in mode else io.TextIOWrapper(raw, encoding="utf-8")
        self.patches = [mock.patch.object(builtins, "open", opened), mock.patch.object(io, "open", opened)]
        for p in self.patches:
            p.start()
        return self

    def __exit__(self, *_):
        for p in self.patches:
            p.stop()


class LogTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.log = self.dir / "docs.json"
        for name, value in (("SMALL", 0), ("BEHIND", 2000)):
            p = mock.patch.object(gale_log, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.log.write_text(json.dumps({f"TTDA/{n:04d}": entry(n) for n in range(300)}, indent=0, sort_keys=True))
        self.size = self.log.stat().st_size

    def same(self):
        """The log by key is the log parsed whole, asked every way."""
        held, whole = gale_docs.load(self.log), gale_log.read_log(self.log)[0]
        self.assertIsInstance(held, gale_log.Rows)
        self.assertEqual(dict(held.items()), whole)
        self.assertEqual((set(held), len(held), bool(held)), (set(whole), len(whole), bool(whole)))
        self.assertEqual({k: held[k] for k in whole}, whole)
        self.assertEqual(sorted(gale_log.under(held, "STHA/")), sorted((k, e) for k, e in whole.items() if k.startswith("STHA/")))
        self.assertEqual(gale_log.briefs(self.log), {k: gale_log.brief(e) for k, e in whole.items() if "doc" in e})
        self.assertIsNone(held.get("none/such"))
        return held

    def test_read_once_then_only_what_was_added(self):
        with Reads(self.log) as r:
            gale_docs.load(self.log)
        self.assertGreaterEqual(r.bytes, self.size)
        self.same()
        gale_docs.keep("STHA/mephisto/1961-01-01", {"why": "x"}, self.log)
        gale_docs.keep("TTDA/0001", {"why": "gone"}, self.log)   # found before, a miss now
        with Reads(self.log) as r:
            held = gale_docs.load(self.log)
            self.assertEqual((held["TTDA/0001"], held["TTDA/0002"]), ({"why": "gone"}, entry(2)))
            gale_log.briefs(self.log)
            gale_log.lines(self.log)
        self.assertLess(r.bytes, self.size / 5)
        self.same()
        for n in range(40):   # past BEHIND: the copy moves on
            gale_docs.keep(f"TGRH/{n}", entry(n, others=[entry(n + 1)]), self.log)
        self.assertEqual(self.same().lines, 42)
        self.assertFalse(gale_docs.load(self.log).new)

    def test_a_fold_by_this_code_is_not_read_again(self):
        gale_docs.load(self.log)
        for n in range(5):
            gale_docs.keep(f"TGRH/{n}", entry(n), self.log)
        whole = gale_log.read_log(self.log)[0]
        self.assertFalse(gale_docs.compact(self.log, 6))
        self.assertTrue(gale_docs.compact(self.log, 5))
        with Reads(self.log) as r:
            self.assertEqual(dict(gale_docs.load(self.log).items()), whole)
        self.assertLess(r.bytes, self.size / 5)
        self.assertEqual((self.same().lines, gale_docs.compact(self.log, 1)), (0, False))

    def test_a_log_rewritten_by_older_code_is_copied_again(self):
        gale_docs.load(self.log)
        gale_docs.keep("TGRH/1", entry(1), self.log)
        gale_docs.load(self.log)
        docs = gale_log.read_log(self.log)[0]
        tmp = self.log.with_suffix(".tmp")   # an older checkout's compact
        tmp.write_text(json.dumps(docs, indent=0, sort_keys=True))
        tmp.replace(self.log)
        self.assertEqual(self.same()["TGRH/1"], entry(1))
        self.log.write_text(json.dumps({"A": entry(1)}))
        self.same()

    def test_a_torn_line_is_skipped_and_the_next_one_read(self):
        gale_docs.load(self.log)
        with open(self.log, "a") as f:
            f.write('\n{"_key": "TORN", "_val": {"doc"')
        self.assertNotIn("TORN", self.same())
        gale_docs.keep("NEXT", entry(7), self.log)
        self.assertEqual(self.same()["NEXT"], entry(7))

    def test_a_copy_nobody_can_use_costs_the_parse_and_no_row(self):
        gale_docs.load(self.log)
        whole = gale_log.read_log(self.log)[0]
        gale_log.copy_path(self.log).write_bytes(b"no database" * 999)
        self.same()   # made again
        with mock.patch.object(gale_log, "_connect", side_effect=gale_log.sqlite3.OperationalError("disk I/O error")), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(gale_docs.load(self.log), whole)
            before = self.log.read_bytes()
            self.assertEqual(self.log.read_bytes(), before)

    def test_no_log_and_a_small_one(self):
        self.assertEqual((gale_docs.load(self.dir / "none"), gale_log.briefs(self.dir / "none")), ({}, {}))
        self.assertEqual(gale_log.lines(self.dir / "none"), 0)
        with mock.patch.object(gale_log, "SMALL", 1 << 20):
            self.assertIsInstance(gale_docs.load(self.log), dict)
        self.assertFalse(gale_log.copy_path(self.log).exists())

    def test_the_mephisto_export_reads_only_its_own_keys(self):
        for n in range(3):
            gale_docs.keep(f"STHA/mephisto/1961-01-0{n + 1}", entry(n, kind="mephisto"), self.log)
            gale_docs.keep(f"STHA/mephisto-solution/1961-01-0{n + 1}", entry(n, kind="mephisto-solution"), self.log)
        out = self.dir / "mephisto.json"
        with mock.patch.object(gale_log.Rows, "items", side_effect=AssertionError("the whole index was read")):
            self.assertTrue(gale_docs.export_mephisto(cache=self.log, out=out))
        self.assertEqual(len(json.loads(out.read_text())["entries"]), 6)

    def test_a_start_of_the_downloader_reads_neither_log_whole_again(self):
        fetched = self.dir / "fetched.json"
        fetched.write_text(json.dumps({f"D{n}": {"at": gale_fetch.iso(1000 + n), "date": "2000-01-01", "file": "x"} for n in range(300)}))
        gale_docs.load(self.log), gale_docs.load(fetched)   # each copied by an earlier run
        gale_docs.keep("D999", {"at": gale_fetch.iso(9999), "date": "2000-01-02", "file": "y"}, fetched)
        with Reads(self.log) as docs, Reads(fetched) as got, \
                mock.patch.object(gale_fetch, "FETCHED", fetched), \
                mock.patch.object(gale_inbox, "SET_ASIDE", self.dir / "none"), \
                mock.patch.object(gale_inbox, "edition_history", lambda: []):
            for log in (fetched, self.log):
                gale_docs.compact(log)
            self.assertEqual(len(gale_fetch.noted_since(fetched, 1100)), 201)
            self.assertEqual(len(gale_docs.placed(self.log)), 300)
            self.assertTrue({"D1", "D999"} <= gale_fetch.have_docs())
        self.assertLess(docs.bytes, self.size / 5)
        self.assertLess(got.bytes, fetched.stat().st_size / 5)


class TickTest(unittest.TestCase):
    """A tick due to render with nothing moved since the last render reads none of what the page is made of."""

    def test_nothing_moved_renders_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            page, made = d / "Checklist.html", []
            files = {n: d / n for n in ("docs", "fetched", "limits", "aside", "editions", "ledger")}
            for f in files.values():
                f.write_text("{}")
            day, trees = [datetime.date(2026, 12, 28)], ["puzzles", "code"]
            inputs = gale_inbox.page_inputs

            def due(force=False):
                if page.exists():
                    os.utime(page, (1, 1))
                made.clear()
                gale_inbox._sync_locked(io.StringIO(), force)
                self.assertGreater(page.stat().st_mtime, 1)   # rendered or looked at: not due for an hour
                return len(made)
            with mock.patch.multiple(
                    gale_inbox, CHECKLIST=page, PAGE_INPUTS=d / "inputs", FETCHED=files["fetched"], LIMITS=files["limits"],
                    SET_ASIDE=files["aside"], publish_mephisto=lambda **k: False, publish=lambda **k: False,
                    last_render=lambda: page.stat().st_mtime if page.exists() else 0,
                    checklist=lambda: made.append(1) or "page", page_inputs=lambda: inputs(day[0]),
                    trees=lambda: list(trees)), \
                    mock.patch.object(gale_docs, "CACHE", files["docs"]), \
                    mock.patch.object(gale_inbox.archive_coverage, "LEDGERS", [files["ledger"]]), \
                    mock.patch.object(gale_inbox.media_manifest, "path", lambda name: files["editions"]):
                self.assertEqual((due(), due(), due(force=True), due()), (1, 0, 1, 0))
                for name, f in files.items():
                    with open(f, "a") as out:
                        out.write("\n")
                    self.assertEqual((name, due(), due()), (name, 1, 0))
                day[0] += datetime.timedelta(days=1)   # the page counts the day's downloads
                self.assertEqual((due(), due()), (1, 0))
                for n in (0, 1):   # a puzzle filed, the code changed
                    trees[n] += " moved"
                    self.assertEqual((due(), due()), (1, 0))
                with mock.patch.object(gale_inbox, "trees", lambda: None):   # git cannot say
                    self.assertEqual((due(), due()), (1, 1))


if __name__ == "__main__":
    unittest.main()
