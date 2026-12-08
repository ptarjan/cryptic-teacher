"""Papers planned together (plan_parallel) give the plan one at a time gave, and fix_reasons.due leaves unasked only the
reasons whose due() is False anyway for a row read at or after their cutoff; the plan's CPU seconds are in its stats line.

    python3 tests/test_plan_parallel.py
"""
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import _path  # puts tools/ on sys.path
import edition_queue as eq
import file_archive_org_puzzles as fa
import fix_reasons
import plan_parallel


class Batch(unittest.TestCase):
    def test_answers_come_back_by_key_whatever_the_order_they_ran_in(self):
        with mock.patch.object(plan_parallel, "memory_ok", lambda: True):
            keys = ["a", "b", "c", "d"]
            batch = plan_parallel.Batch(keys, lambda k: k.upper(), order=["d", "c", "b", "a"], width=3, spacing=0)
            self.assertEqual([batch.result(k) for k in keys], ["A", "B", "C", "D"])

    def test_no_more_than_width_at_once_and_all_start_when_memory_allows(self):
        live, peak, lock = [0], [0], threading.Lock()

        def fn(key):
            with lock:
                live[0] += 1
                peak[0] = max(peak[0], live[0])
            time.sleep(0.3)
            with lock:
                live[0] -= 1
            return key
        with mock.patch.object(plan_parallel, "memory_ok", lambda: True):
            batch = plan_parallel.Batch(list("abcdef"), fn, width=3, spacing=0)
            for k in "abcdef":
                batch.result(k)
        self.assertEqual(peak[0], 3)

    def test_one_at_a_time_while_the_memory_gate_says_short(self):
        live, peak, lock = [0], [0], threading.Lock()

        def fn(key):
            with lock:
                live[0] += 1
                peak[0] = max(peak[0], live[0])
            time.sleep(0.1)
            with lock:
                live[0] -= 1
            return key
        batch = plan_parallel.Batch(list("abc"), fn, width=3, may_start=lambda: False, spacing=0)
        self.assertEqual([batch.result(k) for k in "abc"], list("abc"))
        self.assertEqual(peak[0], 1)

    def test_an_error_is_raised_at_its_paper_and_nothing_later_starts(self):
        started = []

        def fn(key):
            started.append(key)
            if key == "a":
                raise ZeroDivisionError(key)
            return key
        batch = plan_parallel.Batch(list("abc"), fn, width=1, spacing=0)
        with self.assertRaises(ZeroDivisionError):
            batch.result("a")
        time.sleep(0.5)
        self.assertEqual(started, ["a"])

    def test_largest_first_and_the_remembered_seconds(self):
        self.assertEqual(plan_parallel.largest_first(["a", "b", "c", "d"], {"a": 5, "c": 50, "d": 50}), ["b", "c", "d", "a"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "secs.json"
            self.assertEqual(plan_parallel.recall(path), {})
            plan_parallel.remember({"gale": 600.0, "ft": 400.0}, path)
            plan_parallel.remember({"gale": 650.0}, path)
            self.assertEqual(plan_parallel.recall(path), {"gale": 650.0, "ft": 400.0})


class SamePlan(unittest.TestCase):
    """eq._plan over a few papers with each paper's own plan stood in for: together or one at a time, the same lists and notes."""

    def make(self, width):
        keys = ["gale", "ft", "times", "telegraph"]
        delay = {"gale": 0.4, "ft": 0.1, "times": 0.3, "telegraph": 0.0}

        def planned_paper(key, cache, reread, asked, stamps, out=None):
            time.sleep(delay[key])
            if out is not None:
                out.append(f"plan {key}: noted")
            scans = [{"rel": f"{key}/s{i}", "rank": 2, "paper": key, "kind": "scan", "reason": "r"} for i in range(2)]
            reads = [{"rel": f"{key}/r{i}", "rank": 1 + i % 2, "paper": key, "kind": "read", "reason": "r"} for i in range(3)]
            return scans, reads
        patches = [
            mock.patch.object(eq, "planned_paper", planned_paper),
            mock.patch.object(eq, "per_paper", lambda: True),
            mock.patch.object(eq, "ledger_held", lambda *a, **k: False),
            mock.patch.object(eq, "blanket_rereads", lambda: True),
            mock.patch.object(eq, "hold_refusal_rereads", lambda s, r, out=None: (s, r)),
            mock.patch.object(eq, "hold_low_yield_eras", lambda s, r, out=None: (s, r)),
            mock.patch.object(eq.solution_serving, "tag", lambda s, r: (s, r)),
            mock.patch.object(eq, "by_urgency", lambda units, **kw: [t[3]["rel"] for t in sorted(units, key=lambda t: t[:3])]),
            mock.patch.object(eq, "fixing_needs", lambda *a, **k: frozenset()),
            mock.patch.object(eq, "solution_needs", lambda *a, **k: frozenset()),
            mock.patch.object(eq.vlm_reader, "unconfigured", lambda: False),
            mock.patch.object(plan_parallel, "WIDTH", width),
            mock.patch.object(plan_parallel, "SPACING", 0),
            mock.patch.object(plan_parallel, "memory_ok", lambda: True),
            mock.patch.object(plan_parallel, "remember", lambda *a, **k: None),
            mock.patch.object(plan_parallel, "recall", lambda *a, **k: {"gale": 600.0, "times": 300.0}),
        ]
        return keys, patches

    def run_plan(self, width):
        keys, patches = self.make(width)
        out = []
        for p in patches:
            p.start()
        try:
            got = eq._plan(keys, Path("/nowhere"), None, out, asked={}, stamps={})
        finally:
            for p in reversed(patches):
                p.stop()
        return got, out

    def test_together_gives_the_plan_one_at_a_time_gave(self):
        alone = self.run_plan(1)
        together = self.run_plan(3)
        self.assertEqual(alone[0], together[0])
        self.assertEqual(alone[1], together[1])  # the notes too, in the papers' own order
        self.assertEqual([n for n in together[1] if n.startswith("plan ")],
                         ["plan gale: noted", "plan ft: noted", "plan times: noted", "plan telegraph: noted"])


class Cutoffs(unittest.TestCase):
    def test_a_guard_is_found_only_where_it_is_plain(self):
        def guarded(row):
            import file_archive_org_puzzles as fa
            rel = str((row or {}).get("edition") or "")
            if not rel or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(STAMP)):
                return False
            return True

        def anded(row):
            return bool(row) and fa.scan_queue.read_before(row, fa.scan_queue.when(STAMP))

        def asked_first(row):
            if row.get("a"):
                return True
            if not fa.scan_queue.read_before(row, fa.scan_queue.when(STAMP)):
                return False
            return True

        def rebound(row):
            row = other(row)
            if not fa.scan_queue.read_before(row, fa.scan_queue.when(STAMP)):
                return False
            return True

        def returns_true(row):
            if not fa.scan_queue.read_before(row, fa.scan_queue.when(STAMP)):
                return True
            return False

        for fn in (guarded, anded, asked_first, rebound, returns_true):
            fn.__globals__["STAMP"] = "2026-12-01T00:00:00+00:00"
        self.assertEqual(fix_reasons._guard_stamp(guarded), "2026-12-01T00:00:00+00:00")
        self.assertEqual(fix_reasons._guard_stamp(anded), "2026-12-01T00:00:00+00:00")
        self.assertIsNone(fix_reasons._guard_stamp(asked_first))  # a statement before the guard may return True
        self.assertIsNone(fix_reasons._guard_stamp(rebound))
        self.assertIsNone(fix_reasons._guard_stamp(returns_true))

    def test_read_since_is_read_before_negated(self):
        cut = fa.scan_queue.when("2026-12-01T00:00:00+00:00")
        self.assertFalse(fix_reasons.read_since({}, cut))
        self.assertFalse(fix_reasons.read_since({"readAt": "2026-11-30T23:59:59+00:00"}, cut))
        self.assertTrue(fix_reasons.read_since({"readAt": "2026-12-01T00:00:00+00:00"}, cut))
        self.assertFalse(fix_reasons.read_since(None, cut))

    def test_every_guarded_reason_is_false_for_a_row_read_after_its_cutoff(self):
        row = {"edition": "GaleTimes1950UKEnglish/1950-01-02", "inputs": "x", "filesHash": "x", "readAt": "2999-01-01T00:00:00+00:00",
               "verdicts": [{"number": 7, "id": "times-7", "wrote": True, "complete": True}]}
        for r in fix_reasons.registered().values():
            if r.text in fix_reasons.cutoffs():
                self.assertFalse(r.due(row), r.text)

    def test_due_answers_the_same_with_and_without_the_cutoff_shortcut(self):
        rows = [{"edition": "GaleTimes1950UKEnglish/1950-01-02", "inputs": "x", "filesHash": "x", "readAt": at,
                 "verdicts": [{"number": 7, "id": "times-7", "wrote": True, "complete": True}]}
                for at in ("2999-01-01T00:00:00+00:00", "2026-11-01T00:00:00+00:00", "2026-12-05T20:00:00+00:00")]
        rows.append({"edition": "GaleFT2001UKEnglish/2001-03-05", "inputs": "y"})
        rows.append({})
        for row in rows:
            with mock.patch.object(fix_reasons, "cutoffs", lambda: {}):
                want = fix_reasons.due(row)
            self.assertEqual(fix_reasons.due(row), want, row)
        self.assertTrue(fix_reasons.cutoffs())


class Stats(unittest.TestCase):
    def test_cpu_seconds_are_in_the_stats_line_and_each_childs_note(self):
        st = eq.process_stats()
        self.assertGreater(st["cpu"], 0)
        with mock.patch.object(eq, "_CHILD_STATS", [("x", {**st, "secs": 3.0, "cpu": 2.5, "loaded": 100})]):
            notes = []
            line = eq.plan_stats(time.monotonic(), notes)
        self.assertRegex(line, r"\d+s wall, \d+s cpu$")
        self.assertIn("3s wall, ", notes[0])
        self.assertIn("s cpu)", notes[0])

    def test_caches_are_saved_whole_when_papers_run_alone(self):
        with mock.patch.object(plan_parallel, "_TOGETHER", [False]), mock.patch.object(eq, "save_caches") as save:
            eq.save_caches_merged({})
        save.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
