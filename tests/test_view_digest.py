#!/usr/bin/env python3
# The index, difficulty and card rows are keyed on the digest of each puzzle's view, not on the code
# that makes the view (tools/view_digest.py, row_cache.VIEWED): does a hint-code edit remake exactly the
# rows whose view it changed?
#
#     python3 tests/test_view_digest.py
#
# A scratch corpus of three files, a stand-in view (read_puzzle_view) and stand-in code keys: an edit to
# the view's code that changes no view remakes no row, one that changes one puzzle's view remakes that
# puzzle's row alone, an edit to the row function remakes every row. Then the real maps: view_puzzle's
# code (the hint evaluator) is out of their keys, other code they reach is not, and a digest is the same
# in processes of different hash seeds.
import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

os.environ["CT_JOBS"] = "1"
os.chdir(Path(__file__).resolve().parent.parent)
import _path  # puts tools/ on sys.path
import code_reach
import integrity_audit
import puzzle_io
import puzzle_paths
import row_cache
import view_digest
from _check import silent_noted_what_got_want as check, fails


tmp = Path(tempfile.mkdtemp())
atexit.register(shutil.rmtree, tmp, True)
puzzle_paths.PUZZLE_DIR = tmp / "puzzles"
row_cache.STORE = tmp / "rows.sqlite"
row_cache.KEEP_NEWEST = False
files = []
for name in ("a-1", "b-2", "c-3"):
    f = puzzle_paths.PUZZLE_DIR / "2020" / "01" / f"{name}.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"id": name}))
    files.append(f)

# What the view says of each puzzle, and the code keys of the row function and of the view's code.
VIEW = {"a-1": {"id": "a-1", "hint": "x"}, "b-2": {"id": "b-2", "hint": "y"}, "c-3": {"id": "c-3", "hint": "z"}}
CODE = {"row_cache": "row v1", "view_digest": "view v1"}
viewed, made = [], []
real_key, real_view = code_reach.text_key, puzzle_io.read_puzzle_view
code_reach.text_key = lambda module, *a, **k: CODE[module if isinstance(module, str) else module.__name__]
puzzle_io.read_puzzle_view = lambda path: viewed.append(path.stem) or dict(reversed(list(VIEW[path.stem].items())))
row_cache.VIEWED = row_cache.VIEWED | {("row_cache", "parse")}


def parse(path):
    made.append(path.stem)
    return {"id": path.stem, "hint": puzzle_io.read_puzzle_view(path)["hint"]}


def run():
    made.clear()
    viewed.clear()
    rows = row_cache.cached_map("row_cache", parse, files)
    return [r["hint"] for r in rows], sorted(made)


check("a cold map makes every row", run(), (["x", "y", "z"], ["a-1", "b-2", "c-3"]))
check("a warm map makes none", run(), (["x", "y", "z"], []))

CODE["view_digest"] = "view v2"
check("an edit to the view's code that changes no view remakes no row", run(), (["x", "y", "z"], []))
check("(every view was made again, once, for its digest)", sorted(viewed), ["a-1", "b-2", "c-3"])

CODE["view_digest"] = "view v3"
VIEW["b-2"] = {"id": "b-2", "hint": "changed"}
check("an edit that changes one puzzle's view remakes that puzzle's row alone", run(),
      (["x", "changed", "z"], ["b-2"]))
check("and a map after it makes none", run(), (["x", "changed", "z"], []))

CODE["row_cache"] = "row v2"
check("an edit to the row function remakes every row", run(), (["x", "changed", "z"], ["a-1", "b-2", "c-3"]))

# A digest does not depend on the order a view's keys were made in.
a = view_digest.digest_of({"x": [1, {"b": 1, "a": 2}], "y": "é"})
check("a digest ignores key order", view_digest.digest_of({"y": "é", "x": [1, {"a": 2, "b": 1}]}), a)
check("but not a value", view_digest.digest_of({"y": "é", "x": [1, {"a": 2, "b": 2}]}) != a, True)

code_reach.text_key, puzzle_io.read_puzzle_view = real_key, real_view

# The real maps: the view's code is out of their keys. wordplay.py is reached only through view_puzzle, so
# none of it may be in a row's key, nor any annotation definition view_puzzle alone reaches.
WORDPLAY = ("wordplay", "wordplay_parse", "wordplay_values", "wordplay_check")
for module, fn in sorted(row_cache.VIEWED - {("row_cache", "parse")}):
    roots = {fn}
    opaque = row_cache.opaque_for(module, roots)
    check(f"{module}.{fn}: view_puzzle is opaque", "annotation.view_puzzle" in opaque, True)
    reach = code_reach.reach(module, roots, opaque=opaque)
    # The integrity checks walk an annotation's tree themselves, with the one helper that reads an op's parts.
    direct = ["parts_of"] if module == "puzzle_integrity" else []
    check(f"{module}.{fn}: no wordplay definition but those it calls itself in the key",
          sorted(n for m, n in reach if m in WORDPLAY), direct)
    check(f"{module}.{fn}: annotation.view is not in the key", ("annotation", "view") in reach, False)

# The disputed square's proof (row_cache.DISPUTED_PROOF) runs the evaluator: its code is out of the integrity rows' key, and in the
# deps of the rows of the puzzles that have one, so an edit to a hint rule has those proofs asked again and no other row made.
FILE_ROW = ("puzzle_integrity", {"_file_row"})
opaque = row_cache.opaque_for(*FILE_ROW)
PROOF = {tuple(name.split(".")) for name in row_cache.DISPUTED_PROOF}
check("the proof is out of the integrity rows' key", sorted(PROOF & set(code_reach.reach(*FILE_ROW, opaque=opaque))), [])
without = [d for d in opaque if d not in row_cache.DISPUTED_PROOF]
check("(it is reached, but for that)", PROOF <= set(code_reach.reach(*FILE_ROW, opaque=without)), True)
check("and by check_provenance alone, which asks it of a disputed square and nothing else",
      sorted(PROOF & set(code_reach.reach(*FILE_ROW, opaque=[*without, "puzzle_integrity.check_provenance"]))), [])
check("the evaluator is in the proof's own key", ("annotation", "view") in code_reach.reach("apply_solution", {"hint_proves"}), True)
plain = {"id": "times-1", "number": 1, "entries": [], "solutions": {"origin": "published"}}
real_view, real_findings, real_code = integrity_audit.read_puzzle_view, integrity_audit._findings, row_cache.code_for
real_map, real_min = row_cache.cached_map, integrity_audit.ROW_CACHE_MIN
try:
    integrity_audit._findings = lambda path, puzzle: ([], (puzzle["id"],))
    row_of = {}
    for what, solutions in (("plain", {}), ("disputed", {"disputed": {"x": 0, "y": 0}})):
        integrity_audit.read_puzzle_view = lambda path, more=solutions: {**plain, "solutions": {**plain["solutions"], **more}}
        row_of[what] = integrity_audit._file_row(Path("times-1.json"))
    rule = ["v1"]
    row_cache.code_for = lambda module, fn: f"{module}.{fn} {rule[0]}"
    asked = []
    row_cache.cached_map = lambda name, fn, paths, deps=None, **k: asked.append(deps) or []
    integrity_audit.ROW_CACHE_MIN = 0
    integrity_audit._judge(["p"])
    deps_at = {}
    for rule[0] in ("v1", "v2"):
        row_cache._disputed_code[0] = None
        deps_at[rule[0]] = {what: asked[0](None, row) for what, row in row_of.items()}
    check("an edit to the proof's code remakes the row of a puzzle with a disputed square",
          deps_at["v1"]["disputed"] != deps_at["v2"]["disputed"], True)
    check("and no other", deps_at["v1"]["plain"], deps_at["v2"]["plain"])
finally:
    integrity_audit.read_puzzle_view, integrity_audit._findings, row_cache.code_for = real_view, real_findings, real_code
    row_cache.cached_map, integrity_audit.ROW_CACHE_MIN = real_map, real_min
    row_cache._disputed_code[0] = None

# The digest of a real puzzle is the same in processes of different hash seeds (sets, dicts of sets).
real = sorted(Path("puzzles").resolve().glob("*/*/*-[0-9]*.json"))
sample = real[::max(1, len(real) // 40)]
if sample:
    script = ("import sys, json; sys.path.insert(0, 'tools'); import view_digest, fetch_puzzle; "
              "print(json.dumps([view_digest.digest_row(__import__('pathlib').Path(p)) for p in sys.argv[1:]]))")
    got = []
    for seed in ("1", "2"):
        out = subprocess.run([sys.executable, "-c", script, *map(str, sample)], capture_output=True, text=True,
                             env={**os.environ, "PYTHONHASHSEED": seed})
        got.append(out.stdout if out.returncode == 0 else out.stderr[-500:])
    check("digests of real puzzles under two hash seeds", got[0] == got[1], True)
    check("(and are digests)", len(json.loads(got[0])), len(sample))

for f in fails:
    print("FAIL", f)
print("ok" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
