#!/usr/bin/env python3
# A few queued ids cost their own rows, and get the answers a pass over the whole corpus gives:
#   - tools/index_store.py: an id's row is the index's as the file is now, the index parsed once each time it moves,
#     by one process while the others wait for it;
#   - prereset_plan.fresh_rows_of(ids) is fresh_rows(index_rows()) for those ids, with the saved state and without;
#   - failed_inputs.skipped(only=) judges the records of those ids alone.
#
#     python3 tests/test_index_store.py
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ["CT_HOLD_FILE"] = os.devnull   # no live hold in the expected lists
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import failed_inputs
import index_store
import prereset_plan
import puzzle_paths


def row(n, **more):
    return {"id": f"quiptic-{n}", "series": "quiptic", "annotated": False, "hasSolutions": True, **more}


class IndexStore(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.index = self.dir / "puzzles" / "index.json"
        self.index.parent.mkdir()
        self.parsed = []
        real = index_store._rows

        def parse(path):
            self.parsed.append(path)
            return real(path)
        for patch in (mock.patch.object(index_store, "STORE_DIR", self.dir / "store"),
                      mock.patch.object(index_store, "_rows", parse)):
            patch.start()
            self.addCleanup(patch.stop)

    def write(self, rows, unlisted=()):
        tmp = self.index.with_suffix(".tmp")
        tmp.write_text(json.dumps({"puzzles": rows, "unlisted": list(unlisted)}))
        os.replace(tmp, self.index)

    def test_rows_are_the_index_as_it_is_now(self):
        self.assertEqual(index_store.rows_of(self.index, ["quiptic-1"]), {})
        self.assertEqual(self.parsed, [])
        self.write([row(1), row(2)], [row(3, clues=1)])
        ids = ["quiptic-3", "quiptic-1", "quiptic-9"]
        want = {"quiptic-3": row(3, clues=1), "quiptic-1": row(1)}
        self.assertEqual(index_store.rows_of(self.index, ids), want)
        self.assertEqual(index_store.rows_of(self.index, ids), want)
        self.assertEqual(len(self.parsed), 1)
        self.write([row(1, annotated=True)])
        self.assertEqual(index_store.rows_of(self.index, ids), {"quiptic-1": row(1, annotated=True)})
        self.assertEqual(len(self.parsed), 2)

    def test_the_rows_are_read_a_part_at_a_time(self):
        """Whole, 130,000 of them were most of a plan's 780 MB."""
        import io
        idx = {"clueTypes": {"n": [1, 2.5]}, "puzzles": [row(1, name='é"\\\\]}', difficulty={"score": 1.25e3}), row(22)], "words": [],
               "unlisted": [row(3, year=1900)], "z": 120}
        want = [(True, r) for r in idx["puzzles"]] + [(False, r) for r in idx["unlisted"]]
        for size in (1, 2, 3, 7, 50, 1 << 20):
            for text in (json.dumps(idx), json.dumps(idx, indent=1, ensure_ascii=False) + "\n"):
                class Parts(io.StringIO):
                    def read(self, n=-1, size=size):
                        return super().read(size)
                with mock.patch.object(index_store, "open", lambda *a, text=text, **k: Parts(text), create=True):
                    self.assertEqual(list(index_store._rows(self.index)), want)
        for bad in ("", "[]", '{"puzzles":[{"id":"a-1"}', '{"puzzles":[{"id":"a-1"} 2]}'):
            self.index.write_text(bad)
            with self.assertRaises(ValueError):
                list(index_store._rows(self.index))

    def test_a_picker_gets_every_listed_row_less_the_bulk(self):
        with self.assertRaises(FileNotFoundError):
            index_store.listed_rows(self.index)
        self.assertEqual(self.parsed, [])
        self.write([row(2, difficulty={"score": 3}, style="quick"), row(1)], [row(3)])
        self.assertEqual(index_store.listed_rows(self.index), [row(2, style="quick"), row(1)])
        self.assertEqual(index_store.rows_of(self.index, ["quiptic-2"])["quiptic-2"]["difficulty"], {"score": 3})
        self.assertEqual(len(self.parsed), 1)

    def test_many_at_once_parse_it_once(self):
        self.write([row(n) for n in range(50)])
        got = []
        ts = [threading.Thread(target=lambda: got.append(index_store.rows_of(self.index, ["quiptic-7"]))) for _ in range(6)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        self.assertEqual(got, [{"quiptic-7": row(7)}] * 6)
        self.assertEqual(len(self.parsed), 1)

    def test_a_damaged_store_is_made_again(self):
        self.write([row(1)])
        index_store.STORE_DIR.mkdir()
        index_store.store_path(self.index).write_text("no database, and long enough to be read as one" * 40)
        with mock.patch("sys.stderr"):
            self.assertEqual(index_store.rows_of(self.index, ["quiptic-1"]), {"quiptic-1": row(1)})
        self.assertEqual(index_store.rows_of(self.index, ["quiptic-1"]), {"quiptic-1": row(1)})
        self.assertEqual(len(self.parsed), 1)

    def test_fresh_rows_of_is_the_whole_pass_for_those_ids(self):
        tree = self.index.parent
        year = tree / "quiptic" / "2001"
        year.mkdir(parents=True)
        for n in (1, 2, 3, 4, 6):
            (year / f"quiptic-{n}.json").write_text("{}")
        self.write([row(n) for n in (1, 2, 3, 5)])   # 4 and 6 are filed since, 5 has no file

        def git(*a):
            subprocess.run(["git", "-C", str(self.dir), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                           check=True, capture_output=True)
        git("init", "-q")
        git("add", "puzzles/quiptic")
        git("commit", "-q", "-m", "one")
        now = self.index.stat().st_mtime
        for n in (1, 2, 3):
            os.utime(year / f"quiptic-{n}.json", (now - 100, now - 100))
        ids = [f"quiptic-{n}" for n in (1, 2, 4, 5, 6, 9)]
        state = self.dir / "state.json"

        def row_of(f):
            return row(int(Path(f).stem.split("-")[1]), text=Path(f).read_text())

        def both():
            few = prereset_plan.fresh_rows_of(ids, self.index, row_of, state)
            whole = {r["id"]: r for r in prereset_plan.fresh_rows(prereset_plan.index_rows(self.index), self.index, None,
                                                                 row_of, state)}
            self.assertEqual(few, {i: whole[i] for i in ids if i in whole})
            return few
        with mock.patch.object(puzzle_paths, "PUZZLE_DIR", tree), mock.patch.dict(prereset_plan._INDEXES, clear=True):
            got = both()   # no state yet: each id's file is looked at
            self.assertEqual(sorted(got), ["quiptic-1", "quiptic-2", "quiptic-4", "quiptic-6"])
            self.assertNotIn("text", got["quiptic-1"])
            both()         # the state the whole pass left
            (year / "quiptic-1.json").write_text('{"a": 1}')
            (year / "quiptic-3.json").write_text('{"a": 1}')
            (year / "quiptic-6.json").unlink()
            git("commit", "-q", "-am", "two")
            got = both()
            self.assertEqual(got["quiptic-1"]["text"], '{"a": 1}')
            self.assertNotIn("quiptic-6", got)
            (year / "quiptic-6.json").write_text('{"b": 1}')
            git("add", "puzzles/quiptic")
            git("commit", "-q", "-m", "three")
            self.assertEqual(both()["quiptic-6"]["text"], '{"b": 1}')

    def test_a_row_read_for_one_pick_is_kept_for_the_next_while_its_file_stands(self):
        file, kept, asked = self.dir / "a-1.json", self.dir / "kept.json", []

        def rows(built=1):
            return prereset_plan.read_rows_kept([file], kept, built, lambda f: asked.append(f) or {"id": "a-1", "is": f.read_text()})

        def put(text, age):
            file.write_text(text)
            os.utime(file, (time.time() - age,) * 2)
        put("one", 100)
        self.assertEqual((rows(), rows()), ([{"id": "a-1", "is": "one"}],) * 2)
        self.assertEqual(len(asked), 1)
        put("two", 90)
        self.assertEqual(rows()[0]["is"], "two")
        rows(built=2)   # another index
        self.assertEqual(len(asked), 3)
        with mock.patch.object(prereset_plan, "READ_AGAIN_SECS", 0):
            rows(built=2)
        self.assertEqual(len(asked), 4)
        kept.write_text("torn")
        rows()
        self.assertEqual(len(asked), 5)
        put("three", 0)   # just written: another write in the same instant would look the same
        rows()
        rows()
        self.assertEqual(len(asked), 7)

    def test_a_record_in_its_cooldown_is_held_without_reading_the_code(self):
        rec = {"puzzle": "h", "code": "old", "reason": "x"}
        ages = {"a-1": 0.5, "a-2": 2}
        with mock.patch.object(failed_inputs, "input_hash", lambda pid: "h"), \
             mock.patch.object(failed_inputs, "code_version", lambda kind, pid, reason: self.asked.append(pid) or self.code), \
             mock.patch.object(failed_inputs, "code_age_days", lambda r: ages[r["id"]]):
            for self.code, held in (("old", ["a-1", "a-2"]), ("new", ["a-1"])):
                self.asked = []
                data = {"solve": {i: {**rec, "id": i} for i in ages}}
                self.assertEqual(failed_inputs.skipped(data, "solve"), held)
                self.assertEqual(self.asked, ["a-2"])

    def test_only_the_ids_asked_about_are_judged(self):
        judged = []

        def due(kind, pid, rec):
            judged.append(pid)
            return rec["due"]
        data = {"solve": {"a-1": {"due": False}, "a-2": {"due": True}, "a-3": {"due": False}}}
        with mock.patch.object(failed_inputs, "due", due):
            self.assertEqual(failed_inputs.skipped(data, "solve", ["a-2", "a-3", "a-9"]), ["a-3"])
            self.assertEqual(sorted(judged), ["a-2", "a-3"])
            self.assertEqual(failed_inputs.skipped(data, "solve"), ["a-1", "a-3"])


if __name__ == "__main__":
    unittest.main()
