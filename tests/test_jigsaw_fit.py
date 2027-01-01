#!/usr/bin/env python3
# Does a jigsaw held as its clues alone become a filed puzzle once answered?
#
#     python3 tests/test_jigsaw_fit.py
#
# A small synthetic jigsaw: a 7x7 blocked grid of random letters (four rows,
# four columns), its eight lights' answers given as one unnumbered list, two of
# them read as one linked 14-letter answer so it must split across two lights.
# tools/jigsaw_fit.py must find that grid and no other; the clues-only record
# (cluesUnplaced, a preamble, clues.unplaced) must be queued by solvable(); its
# packet must show the preamble and the flat list; tools/apply_solution.py must
# refuse a wrong answer and file the right ones, in a scratch tree, as a
# puzzle with positions, numbered, `cluesUnplaced` kept, the linked answer a
# leader and its "See N", and the clues-only copy gone.
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import contextlib
import io
import json
import random
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import apply_solution
import clues_only
import jigsaw_fit
import puzzle_paths
import solve_packet

fails = []
rng = random.Random(7)
N = 7
letters = [[rng.choice("ABCDEFGHIJKLMNOPRSTUVWY") if y % 2 == 0 or x % 2 == 0 else "#"
            for x in range(N)] for y in range(N)]
truth = ["".join(r) for r in letters]
rows_ = [truth[y] for y in range(0, N, 2)]
cols_ = ["".join(truth[y][x] for y in range(N)) for x in range(0, N, 2)]
# rows 0 and 6 read as one linked answer
linked = rows_[0] + rows_[3]
answers = [cols_[2], linked, rows_[1], cols_[0], rows_[2], cols_[3], cols_[1]]

# 1. The fitter: the one grid, up to its transpose.
grid, placed, why = jigsaw_fit.fit(answers, N, N)
transposed = ["".join(r[x] for r in truth) for x in range(N)]
if grid not in (truth, transposed):
    fails.append(f"fit found {grid} ({why}), want\n" + "\n".join(truth))
parts = sorted(p[1] for p in placed or [] if p[0] == 1)
if parts != [0, 1]:
    fails.append(f"the linked answer went in as parts {parts}, want a leader and a continuation")
# A wrong answer fits nowhere.
if jigsaw_fit.fit(["Q" * N] + answers[1:], N, N)[0] is not None:
    fails.append("a wrong answer fitted a grid")
# Too few answers for a grid with two of every light: no grid.
if jigsaw_fit.fit(answers[:-1], N, N)[0] is not None:
    fails.append("a list one answer short fitted a grid")

record = {"id": "book-8060", "number": 8060, "series": "book", "name": "Penguin book 8 No 60", "year": 1990,
          "preamble": "Solve the clues and fit the solutions into the diagram jigsaw-wise, "
                      "wherever they will go.",
          "cluesUnplaced": True, "dimensions": {"cols": N, "rows": N},
          "source": {"url": "https://archive.org/details/example",
                     "acquiredBy": "tools/acquire_book.py", "acquiredOn": "2026-10-12"},
          "clues": {"unplaced": [
              {"clue": {"text": f"Synthetic clue number {i}",
                        "enumeration": "7,7" if len(a) == 14 else str(len(a))},
               "length": len(a)} for i, a in enumerate(answers, 1)]}}


def apply(pid, fill, scratch, check_only=False):
    path = Path(scratch) / "fill.json"
    path.write_text(json.dumps(fill))
    sys.argv = ["apply_solution.py", pid, "--fill", str(path), "--model", "test",
                "--no-reindex"] + (["--check-only"] if check_only else [])
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            apply_solution.main()
    except SystemExit as err:
        return err.code or 0, out.getvalue()
    return 0, out.getvalue()


with tempfile.TemporaryDirectory() as scratch:
    puzzle_paths.PUZZLE_DIR = Path(scratch) / "puzzles"
    clues_only.DIR = Path(scratch) / "clues_only"
    held = clues_only.write(record)

    # 2. Queued, and its packet is the jigsaw's.
    if [r["id"] for r in clues_only.solvable()] != ["book-8060"]:
        fails.append(f"solvable() = {[r['id'] for r in clues_only.solvable()]}, want the jigsaw")
    packet = solve_packet.clues_only_packet(clues_only.read("book-8060"))
    if "JIGSAW" not in packet or "jigsaw-wise" not in packet or '"unplaced"' not in packet:
        fails.append(f"the packet is not the jigsaw's:\n{packet}")

    fill = {"unplaced": [{"answer": a, "definition": "Synthetic"} for a in answers]}
    # 3. The across/down shape, and a wrong answer: refused, nothing written.
    code, said = apply("book-8060", {"across": fill["unplaced"], "down": []}, scratch)
    if code == 0 or "unplaced" not in said:
        fails.append(f"an across/down fill for a jigsaw was not refused: {said}")
    wrong = json.loads(json.dumps(fill))
    wrong["unplaced"][0]["answer"] = "Q" * N
    code, said = apply("book-8060", wrong, scratch)
    if code == 0 or not held.exists() or any(puzzle_paths.PUZZLE_DIR.rglob("*.json")):
        fails.append(f"a wrong jigsaw fill was applied: {said}")

    # 4. Filed: positions, cluesUnplaced, the linked group, clues-only gone.
    code, said = apply("book-8060", fill, scratch)
    filed = list(puzzle_paths.PUZZLE_DIR.rglob("book-8060.json"))
    if code != 0 or not filed:
        fails.append(f"the jigsaw was not filed: {said}")
    else:
        puzzle = json.loads(filed[0].read_text())
        if not puzzle.get("cluesUnplaced") or not puzzle.get("preamble"):
            fails.append("the filed jigsaw lost cluesUnplaced or its preamble")
        if len(puzzle["entries"]) != 8 or not all("position" in e for e in puzzle["entries"]):
            fails.append(f"the filed jigsaw has {len(puzzle['entries'])} entries, want 8 placed")
        groups = [e["group"] for e in puzzle["entries"] if e.get("group")]
        if len(groups) != 1 or len(groups[0]) != 2:
            fails.append(f"the linked answer filed as groups {groups}, want one pair")
        if any(e.get("solution") in (None, "") for e in puzzle["entries"]):
            fails.append("the filed jigsaw has an unanswered light")
        if held.exists():
            fails.append("the clues-only copy was not removed")
        if "_parts" in puzzle:
            fails.append("the builder's part map leaked into the puzzle file")

# A Trove page's jigsaw held with its printed diagram has a builder, so it can be solved.
trove = {**record, "id": "canberra-881019", "series": "canberra", "grid": ["." * N] * N,
         "source": {**record["source"], "acquiredBy": "tools/file_trove_puzzles.py"}}
if clues_only.builder(trove) is not clues_only._printed_jigsaw_build:
    fails.append("a Trove jigsaw with its diagram has no builder")

# A perimetrical jigsaw: two grids hold these answers, and which way is across is anyone's guess, until the
# edge is given.
if [len(r) for r in jigsaw_fit.rings("A" * 8, 5, 5)] != [8, 8] or len(jigsaw_fit.rings("A" * 16, 5, 5)) != 1:
    fails.append("the edge's letters are not laid on every square or every second one")
if jigsaw_fit.rings("A" * 9, 5, 5):
    fails.append("nine letters were laid round a 16-square edge")
if sorted(jigsaw_fit.rings("ABCDEFGH", 5, 5)[1]) != [1, 3, 5, 9, 15, 19, 21, 23]:
    fails.append("every second edge square from beside the corner is wrong")
# Book 9116, whose edge is HERE WE COME GATHERING NUTS IN MAY.
NUTS = ("ADZE ALTHOUGH ANGELO CLOSET DIOR DUST EFFORT EGURGITATE ERIE GATEAU HOWDYEDO IGNITRON ILLUSAGE MEASLY NAAMAN "
        "NORRIS REDSKY SEAPIG SERVINGMEN SPOONERISM SPRUCING STAGECOACH TAHITI TANAISTE TAVERN THECLA WARNINGS YOURSELF")
rows, placed, why = jigsaw_fit.fit(NUTS.split(), 15, 15, ring="HEREWECOMEGATHERINGNUTSINMAY")
if why or rows[0] != "#H#E#R#E#W#E#C#" or rows[1] != "YOURSELF#ANGELO" or len(placed) != 28:
    fails.append(f"the perimetrical jigsaw came out as {why or rows}")
if jigsaw_fit.fit(NUTS.split(), 15, 15, ring="HEREWECOMEGATHERINGNUTSINMAR")[0] is not None:
    fails.append("a grid was taken whose edge does not read the line")
said = {"preamble": "Around the perimeter, beginning at the top left and going clockwise, goes (3,2) a line (4)."}
if clues_only.perimeter(said, {"perimeter": "the ax fell"}) != ("THEAXFELL", None):
    fails.append("the perimeter's words did not read by the preamble's counts")
if not clues_only.perimeter(said, {"perimeter": "the axe fell"})[1]:
    fails.append("a perimeter against the preamble's counts was taken")
if not clues_only.perimeter({"preamble": "Alphabetical Jigsaw."}, {"perimeter": "the ax fell"})[1]:
    fails.append("a perimeter no preamble speaks of was taken")

# ftcryptic-5398's "4,10,5" is a light a word, three of them: only `deep` cuts an answer twice, and only at its counts.
TRIPLE = ["....", ".##.", ".##.", ".###"]      # a 4 across, a 4 down and a 3 down
TRIPLE_WORDS, TRIPLE_CUTS = ["PLUMPEARMAN"], {0: {4, 8}}
if jigsaw_fit.fit_grid(TRIPLE_WORDS, TRIPLE, cuts=TRIPLE_CUTS)[0] is not None:
    fails.append("an answer was cut twice unasked")
three, why = jigsaw_fit.fit_grid(TRIPLE_WORDS, TRIPLE, cuts=TRIPLE_CUTS, deep=True)
if why or sorted((part, w, x, y, d) for _, part, w, x, y, d in three) != [
        (0, "PLUM", 0, 0, "across"), (1, "PEAR", 0, 0, "down"), (2, "MAN", 3, 0, "down")]:
    fails.append(f"a three-light answer came out as {why or three}")
if jigsaw_fit.fit_grid(TRIPLE_WORDS, TRIPLE, cuts={0: {4}}, deep=True)[0] is not None:
    fails.append("an answer was cut off its counts")

for f in fails:
    print("FAIL", f)
print(f"test_jigsaw_fit: {len(fails)} failure(s)")
sys.exit(1 if fails else 0)
