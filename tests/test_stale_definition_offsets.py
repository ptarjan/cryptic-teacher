#!/usr/bin/env python3
# annotate_check mends a definition's stale `at` when its text occurs once in the
# clue, and refuses (naming the clue) when it occurs more than once.
#
#     python3 tests/test_stale_definition_offsets.py
import copy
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
    written = []
    with mock.patch.object(C, "read_puzzle_file", return_value=p), \
            mock.patch.object(C.fetch_puzzle, "write_puzzle_file", side_effect=lambda *a: written.append(a)):
        out = C.mend_stale_definition_offsets("x")
    return out, written


p = puzzle("Cat in Kingston duty-free? (4)", "in Kingston duty-free?", 33)
(mended, refused), written = run(p)
check("once: mended", len(mended) == 1 and not refused and written)
check("once: at now points at the text", p["entries"][0]["annotation"]["definitions"][0]["at"] == 4)

p = puzzle("Cat in Kingston duty-free? (4)", "in Kingston duty-free?", 4)
(mended, refused), written = run(p)
check("correct at: nothing done, nothing written", not mended and not refused and not written)

p = puzzle("Big cat and little cat (4)", "cat", 0)
before = copy.deepcopy(p)
(mended, refused), written = run(p)
check("twice: refused, naming the clue", not mended and len(refused) == 1 and "1-across" in refused[0])
check("twice: file untouched", p == before and not written)

raise SystemExit(1 if fails else 0)
