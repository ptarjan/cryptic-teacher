#!/usr/bin/env python3
# Does the re-plan's row of a puzzle file (tools/plan_rows.py) stand through every edit that does not
# change it, and never through one that does?
#
#     python3 tests/test_plan_rows.py
#
# The burn's re-plan has minutes, and its showcase picks and indicator cover went unused while the rows they
# read were voided daily: by any hint rule, by the solvers' picks and by the clue counts in indicators.json.
# A scratch corpus of real puzzles is mapped here, counting the files read. The store is scratch.
import atexit
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

os.environ["CT_JOBS"] = "1"
os.chdir(Path(__file__).resolve().parent.parent)
import _path  # puts tools/ on sys.path
import budget
import code_reach
import fetch_puzzle
import indicator_cover
import plan_rows
import puzzle_paths
import puzzle_schema
import puzzle_tags
import row_cache
import showcase

fails = []


def check(what, got, want):
    if got != want:
        fails.append(f"{what}: got {got!r}, want {want!r}")


# --- what a row is keyed on ---
reached = code_reach.reach("plan_rows", {"plan_row"}, opaque=row_cache.opaque_for("plan_rows", {"plan_row"}))
check("no data file keys the rows (each is rewritten by some daily job)",
      row_cache.keyed_inputs("plan_rows", {"plan_row"}), ([], []))
check("the hint evaluator, the solvers' picks and the style bands do not either",
      {module for module, _ in reached} & {"wordplay", "solver_pick", "nice_clue", "style_profile"}, set())
check("the view is not read", ("annotation", "view_puzzle") in reached, False)

# --- a corpus of real puzzles ---
IDS = ("cyclops-820", "cryptic-24331", "timesjumbo-1423", "cryptic-23801")
real = [fetch_puzzle.resolve_puzzle(pid) for pid in IDS]
for p in real:
    check(f"{p.stem}: the raw file states the facts its view does",
          showcase.printed_facts(fetch_puzzle.read_puzzle_file(p)),
          showcase.printed_facts(fetch_puzzle.read_puzzle_view(p)))
tmp = Path(tempfile.mkdtemp())
atexit.register(shutil.rmtree, tmp, True)
puzzle_paths.PUZZLE_DIR = tmp / "puzzles"
row_cache.STORE = tmp / "rows.sqlite"
row_cache.KEEP_NEWEST = False
files = []
for p in real:
    f = puzzle_paths.PUZZLE_DIR / "2020" / "01" / p.name
    f.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(p, f)
    files.append(f)

read, read_file = [], plan_rows.read_puzzle_file


def counted(path):
    read.append(path.stem)
    return read_file(path)


plan_rows.read_puzzle_file = counted


def run():
    """(the rows, the puzzles whose file was read for them)."""
    read.clear()
    rows = plan_rows.rows(files)
    return rows, sorted(read)


def direct():
    """The rows made with no store."""
    return [plan_rows.plan_row(p) for p in files]


# --- a deadline part way keeps what was made ---
row_cache.BATCH, os.environ["CT_DEADLINE"] = 2, "0"
try:
    run()
    stopped = False
except budget.Stopped:
    stopped = True
check("past the deadline a cold fill stops part way", (stopped, sorted(read)), (True, sorted(IDS[:2])))
check("the next goes on from there", run()[1], sorted(IDS[2:]))
del os.environ["CT_DEADLINE"]
row_cache.BATCH = 1024
rows, made = run()
check("until none is left to make", made, [])
check("rows off the store are the rows the files give", rows, direct())

# --- one read serves both questions ---
index = {"puzzles": [{"id": pid, "hasSolutions": True} for pid in IDS]}
all_files = puzzle_paths.puzzle_files
puzzle_paths.puzzle_files = indicator_cover.puzzle_files = lambda *a: files


def linked_directly(lex, paths):
    return indicator_cover.entry_pairs(lex, [i for p in paths for _, _, ann in puzzle_schema.annotations(read_file(p))
                                             for i in indicator_cover.stored_indicators(ann)])


try:
    read.clear()
    facts = showcase.corpus_facts(index)
    lex = json.loads(indicator_cover.INDICATORS.read_text(encoding="utf-8"))
    linked = indicator_cover.linked_pairs(lex)
    check("the showcase's facts and the cover's pairs read no file the rows hold", read, [])
    full = [showcase.facts(fetch_puzzle.read_puzzle_view(p), m) for p, m in zip(files, index["puzzles"])]
    check("the facts are those the page build gathers, but the marks",
          facts, [{k: v for k, v in f.items() if k != "marks"} for f in full])
    check("the linked pairs are those the annotations' indicators give", linked, linked_directly(lex, files))
    check("(and there are some)", bool(linked), True)

    # --- the lexicon moves: the same rows, the new answer ---
    gone_type, gone_key = min(linked)
    less = {t: {k: n + 1 for k, n in d.items() if (t, k) != (gone_type, gone_key)} for t, d in lex.items()}
    again = indicator_cover.linked_pairs(less)
    check("a lexicon with other counts and a word gone reads no file again", read, [])
    check("and is answered from the new lexicon", again, linked_directly(less, files))
    check("(which does not link the word gone)", (gone_type, gone_key) in again, False)
    check("a queued puzzle's indicators are left out", indicator_cover.linked_pairs(lex, set(IDS[1:])),
          linked_directly(lex, files[:1]))
finally:
    puzzle_paths.puzzle_files = indicator_cover.puzzle_files = all_files

# --- an edit that changes a row has it made again, and that row alone ---
doc = json.loads(files[1].read_text(encoding="utf-8"))
doc["preamble"] = "A message appears in the perimeter; clues are thematic."
files[1].write_text(json.dumps(doc), encoding="utf-8")
rows, made = run()
check("an edited puzzle alone is read again", made, [IDS[1]])
check("and its row is the new file's", rows, direct())
check("(its tags moved)", "special-rules" in rows[1]["facts"]["tags"], True)

ninas = puzzle_tags.blogged_ninas()
bare = next(pid for pid in IDS if pid not in ninas)
puzzle_tags.blogged_ninas = lambda: ninas | {bare}
rows, made = run()
check("a nina found in a puzzle has that puzzle alone read again", made, [bare])
check("and its row says so", "hidden-message" in rows[IDS.index(bare)]["facts"]["tags"], True)

key = code_reach.key
code_reach.key = lambda *a, **k: "other code"
check("a change to the row's own code has every row made again", run()[1], sorted(IDS))
code_reach.key = key

if fails:
    sys.exit("test_plan_rows FAILED:\n  " + "\n  ".join(fails))
print("test_plan_rows: ok")
