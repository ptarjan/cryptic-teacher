#!/usr/bin/env python3
# Does tools/tls_puzzles.py --latest pass over a quiz in the crossword category and take the newest numbered crossword?
#
#     python3 tests/test_tls_latest.py
import tempfile
from pathlib import Path

import _path  # puzzles tools/ on sys.path
import tls_puzzles as t


def run(titles, held):
    """(exit code, log lines) of latest() on a listing of `titles`, with the numbers in `held` already filed."""
    rows = [{"title": {"rendered": x}, "content": {"rendered": ""}, "date": "2026-12-20", "link": ""} for x in titles]
    said = []
    with tempfile.TemporaryDirectory() as d:
        for n in held:
            (Path(d) / f"{n}.json").write_text("{}")
        kept = t.http_fetch.polite_get, t.puzzle_path
        t.http_fetch.polite_get = lambda *a, **k: rows
        t.puzzle_path = lambda series, n: Path(d) / f"{n}.json"
        try:
            return t.latest(log=said.append), said
        finally:
            t.http_fetch.polite_get, t.puzzle_path = kept


quiz = "The TLS Winter Quiz 2026"
assert run([quiz, "TLS Crossword 1630", "TLS Crossword 1629"], {1630})[0] == 3, "the crossword under the quiz is held"
rc, said = run([quiz, "TLS Crossword 1630", "TLS Crossword 1629"], {1629})
assert rc == 1 and said[-1] == "TLS 1630: no crossword image in the article", said    # it went on to 1630
assert run(["TLS Crossword 1630"], {1630})[0] == 3
rc, said = run([quiz], set())
assert rc == 1 and "no crossword number" in said[-1], "a listing with no crossword is still a failure"
print("ok")
