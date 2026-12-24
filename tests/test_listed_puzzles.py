#!/usr/bin/env python3
# The steps the list filers share: tools/file_blog_puzzles.py build_listed and
# put, and tools/file_cryptonite.py grouped.
#
#     python3 tests/test_listed_puzzles.py
#
# Hand-built fixtures; nothing reads or writes the corpus.
import collections
import datetime
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_blog_puzzles as fbp
import file_cryptonite as fc

# A 5x5 with blocks at (1,1) (1,3) (3,1) (3,3): 1a 1d 2d 3d 4a 5a.
GRID = (".....", ".#.#.", ".....", ".#.#.", ".....")
WORDS = {(1, "across"): "ABCDE", (1, "down"): "AFINQ", (2, "down"): "CGKOS",
         (3, "down"): "EHMPU", (4, "across"): "IJKLM", (5, "across"): "QRSTU"}


def test_build_listed_sets_source_and_origin():
    entries = [{"number": n, "direction": d, "answer": w, "enumeration": "5", "clue": "Some words here (5)"}
               for (n, d), w in sorted(WORDS.items())]
    puzzle, why = fbp.build_listed("times", 1, datetime.date(2001, 1, 2), "https://example.org/x",
                                   "x", entries, GRID, "unknown")
    assert why is None, why
    assert puzzle["source"] == {"url": "https://example.org/x"}
    assert puzzle["solutions"] == {"origin": "unknown"}
    assert puzzle["id"] == "times-1"


def test_put_returns_the_refusal_and_passes_the_dry_run_on():
    seen = []

    def writer(path, puzzle, generator=None, dry_run=False):
        seen.append((generator, dry_run))
        if puzzle.get("bad"):
            raise ValueError("no")

    was, fbp.write_puzzle_file = fbp.write_puzzle_file, writer
    try:
        assert fbp.put("p", {}, "tool", write=False) is None
        assert fbp.put("p", {"bad": True}) == "no"
    finally:
        fbp.write_puzzle_file = was
    assert seen == [("tool", True), (None, False)], seen


def test_grouped_reads_once_and_leaves_quick_rows_out():
    def row(publisher, quick=False, number="1"):
        day = datetime.datetime(2001, 1, 2, tzinfo=datetime.UTC)
        return {"publisher": publisher, "sub_publisher": "", "date": int(day.timestamp() * 1000),
                "number": number, "orientation": "across", "clue": "c", "answer": "a",
                "enumeration": "(1)", "quick": quick}

    with tempfile.TemporaryDirectory() as tmp:
        parts = {"train": [row("Telegraph")], "val": [row("Times")], "test": [row("Times", True, "2")]}
        for part, rows in parts.items():
            Path(tmp, f"cryptonite-{part}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        day, skipped = datetime.date(2001, 1, 2), collections.Counter()
        groups, dated = fc.grouped(tmp, skipped)
        assert sorted(groups) == [("telegraph", day), ("times", day)], groups
        assert len(groups[("times", day)]) == 1 and dated["times"] == {day}
        assert sum(skipped.values()) == 1, skipped
        Path(tmp, "cryptonite-train.jsonl").unlink()        # the second read is the cache's
        assert sorted(fc.grouped(tmp)[0]) == sorted(groups)


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
    print("ok")
