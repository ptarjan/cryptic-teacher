#!/usr/bin/env python3
"""heap_note: the parent's own account of its memory."""
import json
import os
import tempfile
import types

import _path  # puts tools/ on sys.path
import heap_note
import sys
import tempfile
import types

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import heap_note  # noqa: E402


def test_biggest_counts_one_level_down_and_shared_once():
    a, b = types.ModuleType("a"), types.ModuleType("b")
    a.memo = {1: [0] * 50, 2: "a long string is no container"}
    b.same = a.memo
    b.small = [1, 2]
    assert heap_note.biggest({"a": a, "b": b}) == [(52, "a.memo"), (2, "b.small")]


def test_note_is_written_once_per_interval():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "heap.jsonl")
        heap_note._LAST[0] = None
        assert heap_note.note(path, now=1000.0)
        assert not heap_note.note(path, now=1001.0)
        assert heap_note.note(path, now=1000.0 + heap_note.EVERY)
        rows = [json.loads(line) for line in open(path)]
        assert len(rows) == 2 and rows[0]["blocks"] > 0 and rows[0]["biggest"]


if __name__ == "__main__":
    test_biggest_counts_one_level_down_and_shared_once()
    test_note_is_written_once_per_interval()
    print("ok")
