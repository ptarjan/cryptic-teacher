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
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

os.environ["CT_JOBS"] = "1"
os.chdir(Path(__file__).resolve().parent.parent)
import _path  # puts tools/ on sys.path
import blog_store
import budget
import clue_index
import clues_only
import code_reach
import fetch_puzzle
import puzzle_write
import puzzle_io
import indicator_cover
import plan_rows
import prereset_plan
import puzzle_paths
import puzzle_schema
import puzzle_tags
import row_cache
import showcase
from _check import silent_noted_what_got_want as check, fails


# --- what a row is keyed on ---
reached = code_reach.reach("plan_rows", {"plan_row"}, opaque=row_cache.opaque_for("plan_rows", {"plan_row"}))
check("no data file keys the rows (each is rewritten by some daily job)",
      row_cache.keyed_inputs("plan_rows", {"plan_row"}), ([], []))
check("the hint evaluator, the solvers' picks and the style bands do not either",
      {module for module, _ in reached} & {"wordplay", "wordplay_parse", "wordplay_values", "wordplay_check",
                                       "solver_pick", "nice_clue", "style_profile"}, set())
check("the view is not read", ("annotation", "view_puzzle") in reached, False)

# --- a corpus of real puzzles ---
IDS = ("cyclops-820", "cryptic-24331", "timesjumbo-1423", "cryptic-23801")
real = [fetch_puzzle.resolve_puzzle(pid) for pid in IDS]
for p in real:
    check(f"{p.stem}: the raw file states the facts its view does",
          showcase.printed_facts(puzzle_io.read_puzzle_file(p)),
          showcase.printed_facts(puzzle_io.read_puzzle_view(p)))
# --- the cover reads the posts of the puzzles it is asked about, and of no other ---
lexicon = json.loads(indicator_cover.INDICATORS.read_text(encoding="utf-8"))
posts = {pid: blog_store.row_of_id(pid) for pid in IDS}
opened, read_post = [], blog_store.read
blog_store.read = lambda path: opened.append(path.stem) or read_post(path)
check("a post's pairs are those its clues' indicators give", indicator_cover.blog_pairs(lexicon, [*IDS, "none-1"]),
      {pid: got for pid, post in posts.items() if post and (got := set().union(
          *(indicator_cover.entry_pairs(lexicon, f.get("indicators")) for f in post["entries"].values())))})
check("and no other post is opened", sorted(opened), sorted(pid for pid, post in posts.items() if post))
blog_store.read = read_post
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
    full = [showcase.facts(puzzle_io.read_puzzle_view(p), m) for p, m in zip(files, index["puzzles"])]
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

    # --- within one plan a row read for the showcase is not read from the store again for the cover ---
    asked, cached_map = [], row_cache.cached_map
    row_cache.cached_map = lambda name, fn, paths, **kw: asked.append(len(paths)) or cached_map(name, fn, paths, **kw)
    with puzzle_paths.holding():
        plan_rows.rows(files[:3])
        check("the cover's pairs are the same off the rows a plan has read", indicator_cover.linked_pairs(lex), linked)
    check("which reads the one row it had not", asked, [3, 1])
    indicator_cover.linked_pairs(lex)
    check("and nothing is held once the plan is over", asked, [3, 1, len(files)])
    row_cache.cached_map = cached_map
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

key = code_reach.text_key
code_reach.text_key = lambda *a, **k: "other code"
check("a change to the row's own code has every row made again", run()[1], sorted(IDS))
code_reach.text_key = key

# --- a planner killed while it reads the corpus has left an order ---
index_rows = [{"id": f"cryptic-{n}", "series": "cryptic", "date": f"2020-01-{n:02}", "hasSolutions": True}
              for n in range(1, 9)]
early, given = tmp / "early", [r["id"] for r in index_rows]
stubs = {"index_rows": lambda *a: index_rows, "fresh_rows": lambda rows: rows, "clues_only_rows": lambda *a, **k: [],
         "small_series": list, "finish_off_series": list, "tagged_puzzles": dict, "tried_before": set,
         "requested": lambda rows: ["cryptic-2"], "reread_pending": set}


class Killed(Exception):
    pass


def killed():
    raise Killed(early.read_text(encoding="utf-8").split())


held = {name: getattr(prereset_plan, name) for name in (*stubs, "showcase_wanted", "FEW")}
stdin, index_reader = sys.stdin, puzzle_write.clue_index
os.environ["CT_PLAN_EARLY"] = str(early)
puzzle_write.clue_index = dict
try:
    for name, stub in {**stubs, "showcase_wanted": killed}.items():
        setattr(prereset_plan, name, stub)
    sys.stdin, said = io.StringIO("\n".join(given)), io.StringIO()
    with contextlib.redirect_stdout(said):   # a short queue: neither pass over the corpus is made
        prereset_plan.cover_first(["cryptic-1"])
    check("a short queue is ordered off the index alone", sorted(said.getvalue().split()), sorted(given))
    prereset_plan.FEW = 3   # two go first, and six are left to order
    sys.stdin = io.StringIO("\n".join(given))
    prereset_plan.cover_first(["cryptic-1"])
    left = None
except Killed as err:
    left = err.args[0]
finally:
    sys.stdin, puzzle_write.clue_index = stdin, index_reader
    del os.environ["CT_PLAN_EARLY"]
    for name, was in held.items():
        setattr(prereset_plan, name, was)
check("the order left before the rows are read holds every id once", sorted(left or []), sorted(given))
check("with the cut-offs first, then the hand requests", (left or [])[:2], ["cryptic-1", "cryptic-2"])

# --- a held record filed or removed between the listing and the read drops out ---
folder = tmp / "clues_only" / "book"
folder.mkdir(parents=True)
kept_path, gone_path = folder / "book-1.json", folder / "book-2.json"
kept_path.write_text(json.dumps({"id": "book-1", "series": "book", "clues": {}}), encoding="utf-8")
held = {name: getattr(prereset_plan, name) for name in ("held_dir", "held_rows_cached", "_held_row")}
files_of, cold = clues_only.files, clues_only.cold_solvable
try:
    prereset_plan.held_dir = lambda: tmp / "clues_only"
    prereset_plan.held_rows_cached = lambda *a: [{"id": "book-1"}, {"id": "book-2"}]
    check("the planner leaves out the row whose record is gone, not the rest",
          [r["id"] for r in prereset_plan.clues_only_rows(index=clue_index.ClueIndex())], ["book-1"])
    check("a record that is gone reads as none", clues_only.read("book-2", tmp / "clues_only"), None)
    prereset_plan.held_rows_cached = held["held_rows_cached"]
    clues_only.files = lambda root=None: [kept_path, gone_path]
    clues_only.cold_solvable = lambda record: True
    prereset_plan._held_row = lambda record: {"id": record["id"]}
    check("nor does listing the held rows stop on it",
          prereset_plan.held_rows_cached(tmp / "clues_only", tmp / "held-rows.json"), [{"id": "book-1"}])
    check("nor the solve queue", [r["id"] for r in clues_only.solvable(tmp / "clues_only")], ["book-1"])
finally:
    clues_only.files, clues_only.cold_solvable = files_of, cold
    for name, was in held.items():
        setattr(prereset_plan, name, was)

if fails:
    sys.exit("test_plan_rows FAILED:\n  " + "\n  ".join(fails))
print("test_plan_rows: ok")
