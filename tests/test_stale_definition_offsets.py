#!/usr/bin/env python3
# annotate_check mends a definition's stale `at` when its text occurs once in the
# clue, and refuses (naming the clue) when it occurs more than once.
#
#     python3 tests/test_stale_definition_offsets.py
import contextlib
import copy
import io
from unittest import mock

import _path  # puts tools/ on sys.path
import annotate_check as C

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def puzzle(clue, text, at):
    return {"id": "t-1", "entries": [{"number": 1, "direction": "across", "clue": {"text": clue},
            "annotation": {"definitions": [{"text": text, "at": at}]}}]}


def run(p):
    written, out = [], io.StringIO()
    with mock.patch.object(C, "read_puzzle_file", return_value=p), \
            mock.patch.object(C.fetch_puzzle, "write_puzzle_file", side_effect=lambda *a: written.append(a)), \
            contextlib.redirect_stdout(out):
        issues = C.applied_mends("x", "x")
    return issues, out.getvalue(), written


p = puzzle("Cat in Kingston duty-free? (4)", "in Kingston duty-free?", 33)
issues, said, written = run(p)
check("once: mended", "set to the one place it occurs in x: 1-across" in said and not issues and written)
check("once: at now points at the text", p["entries"][0]["annotation"]["definitions"][0]["at"] == 4)

p = puzzle("Cat in Kingston duty-free? (4)", "in Kingston duty-free?", 4)
issues, said, written = run(p)
check("correct at: nothing done, nothing written", not said and not issues and not written)

p = puzzle("Big cat and little cat (4)", "cat", 0)
before = copy.deepcopy(p)
issues, said, written = run(p)
check("twice: refused, naming the clue", issues == ["1 definition offset(s) not at their text"] and "1-across" in said)
check("twice: file untouched", p == before and not written)

raise SystemExit(1 if fails else 0)
