#!/usr/bin/env python3
# Does one difficulty row, from one view of a puzzle, give both parts?
#
#     python3 tests/test_difficulty_one_row.py
#
# The history row and the clue row each viewed every puzzle file (the history
# pass took 240s of a cold build). difficulty_row() views a file once and
# returns (history part, clue part); history() and all_scores() read their
# part off one pass over the rows. Synthetic puzzles, so nothing reads the
# corpus, the lexicon or wordnet:
#   - the history part is history_part() of the view, the clue part clue_part()
#   - a dated puzzle has both, an undated one has no history part and still a clue part
#   - a file is read once for both parts
#   - the deps of a row are its blog facts, found by the id in the clue part
#   - history_of() counts earlier days only, from rows alone, undated rows left out
#   - all_scores() maps the rows once, and hands those rows to history_of()
import _path  # puts tools/ on sys.path
import os
import sys
from pathlib import Path

os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import difficulty as D

fails = 0


def check(name, ok, detail=""):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else "\n    " + detail))
    fails += not ok


def puzzle(pid, date, words):
    entries = [{"number": i + 1, "position": {"x": 0, "y": i}, "direction": "across", "length": len(w),
                "solution": w, "clue": {"text": f"Clue {i}", "separators": []}}
               for i, w in enumerate(words)]
    out = {"id": pid, "series": "cryptic", "number": int(pid.split("-")[1]), "entries": entries}
    if date:
        out["date"] = date
    return out


PUZZLES = {
    "a.json": puzzle("cryptic-1", "2020-01-01", ["CAT", "DOG"]),
    "b.json": puzzle("cryptic-2", "2020-01-02", ["CAT", "FISH"]),
    "c.json": puzzle("cryptic-3", None, ["CAT", "BIRD"]),
}
reads = []


def view(path):
    reads.append(Path(path).name)
    return PUZZLES[Path(path).name]


D.read_puzzle_view = view
D.puzzle_blog_definitions = lambda pid: {}
D.clue_parts = lambda puz, rank: {"id": puz["id"]}
D._RANK = {}

# One view gives both parts, each as the part function gives it.
for name, puz in PUZZLES.items():
    reads.clear()
    row = D.difficulty_row(Path(name))
    check(f"{puz['id']}: one read of the file", reads == [name], str(reads))
    check(f"{puz['id']}: the history part is history_part() of the view", row[0] == D.history_part(puz))
    check(f"{puz['id']}: the clue part is clue_part() of the view", row[1] == D.clue_part(puz))
    check(f"{puz['id']}: the clue part names the puzzle", row[1] == (puz["id"], False, {"id": puz["id"]}))
check("a dated puzzle has a history part", D.difficulty_row(Path("a.json"))[0][1] == "cryptic-1")
check("an undated puzzle has no history part", D.difficulty_row(Path("c.json"))[0] is None)
check("an undated puzzle still has a clue part", D.difficulty_row(Path("c.json"))[1][0] == "cryptic-3")

# The deps are the puzzle's blog facts, whether or not it is dated.
D.blog_fact_hashes = lambda: {"cryptic-1": "h1", "cryptic-3": "h3"}
check("deps of a dated row", D.difficulty_row_deps(Path("a.json"), D.difficulty_row(Path("a.json"))) == "h1")
check("deps of an undated row", D.difficulty_row_deps(Path("c.json"), D.difficulty_row(Path("c.json"))) == "h3")
check("deps of a row with no blog facts", D.difficulty_row_deps(Path("b.json"), D.difficulty_row(Path("b.json"))) is None)

# history_of() reads the rows alone and leaves out an undated puzzle.
rows = [D.difficulty_row(Path(n)) for n in ("b.json", "c.json", "a.json")]
reads.clear()
hist = D.history_of(rows)
check("history_of() reads no file", reads == [])
check("history_of() names the dated puzzles only", sorted(hist) == ["cryptic-1", "cryptic-2"], str(sorted(hist)))
check("history_of() is the same whatever order the rows come in",
      D.history_of(list(reversed(rows))) == hist)

# all_scores() maps the rows once and gives them to history_of().
calls, given = [], []
D.puzzle_files = lambda: [Path(n) for n in PUZZLES]


def fake_map(name, fn, paths, **kw):
    calls.append((name, fn.__name__))
    return [fn(p) for p in paths]


D.row_cache.cached_map = fake_map
real_history_of = D.history_of
D.history_of = lambda r, wanted=None: given.append(list(r)) or real_history_of(r, wanted)
D.load_baseline = lambda: {}
D.load_comments = lambda: {}
D.rate = lambda raw, bars, base: {"index": 1.0, "band": "b", "basis": []}
D.with_history = lambda parts, fam: parts
D.blend = lambda *a: None
D.band_of = lambda *a: "b"
D.history.cache_clear()
out = D.all_scores()
check("all_scores() maps the difficulty rows once", calls == [("difficulty", "difficulty_row")], str(calls))
check("all_scores() hands history_of() those rows, once",
      len(given) == 1 and sorted(r[1][0] for r in given[0]) == ["cryptic-1", "cryptic-2", "cryptic-3"], str(given))
check("all_scores() rates every puzzle with a clue part", sorted(out) == ["cryptic-1", "cryptic-2", "cryptic-3"], str(sorted(out)))

sys.exit(1 if fails else 0)
