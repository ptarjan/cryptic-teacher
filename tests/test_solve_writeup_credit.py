#!/usr/bin/env python3
# A model's solve that finishes a write-up's partial key leaves the write-up's answers credited to the
# write-up (solutions.graded), never listed as printed by the paper (solutions.printed).
#
#     python3 tests/test_solve_writeup_credit.py
#
# independent-6829, 6967 and 7003 (12-24) landed with fifteensquared's answers under `printed`, and
# 6414 and 6732 with them under both, which puzzle_integrity refused.
import _path  # puts tools/ on sys.path
import contextlib
import copy
import io
import json
import os
import sys
import tempfile
from pathlib import Path
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import apply_blog_answers as B
import apply_solution
import fetch_puzzle
import provenance
import puzzle_paths
from groups import entry_id

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


source = fetch_puzzle.read_puzzle_file(puzzle_paths.find("book-8001"))
ANSWERS = {entry_id(e): e["solution"] for e in source["entries"]}
IDS = list(ANSWERS)
PRINTED, BLOG, OURS = IDS[:5], IDS[5:-4], IDS[-4:]
POST = {"blog": "fifteensquared", "url": "https://fifteensquared.net/2009/03/27/a-post/", "date": "2009-03-27"}


def fill_of(puzzle):
    """The published answers as a solver's fill: in clue order, each with a definition."""
    def one(e):
        defs = (e.get("annotation") or {}).get("definitions") or []
        word = defs[0]["text"] if defs else e["clue"]["text"].split()[0].strip(",.;:!?")
        return {"answer": ANSWERS[entry_id(e)], "definition": word}
    return {entry_id(e): one(e) for e in puzzle["entries"]}


def seeded(solutions, blank):
    puzzle = copy.deepcopy(source)
    for e in puzzle["entries"]:
        if entry_id(e) in blank:
            e.pop("solution")
            e.pop("annotation", None)
    puzzle["solutions"] = solutions
    return puzzle


def solve(before):
    """The file apply_solution leaves when a model's fill lands on `before`."""
    with tempfile.TemporaryDirectory() as scratch:
        puzzle_paths.PUZZLE_DIR = Path(scratch) / "puzzles"
        path = puzzle_paths.file_for(before)
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(before))
        fill = Path(scratch) / "fill.json"
        fill.write_text(json.dumps(fill_of(source)))
        sys.argv = ["apply_solution.py", before["id"], "--fill", str(fill), "--model", "test", "--no-reindex"]
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            try:
                apply_solution.main()
            except SystemExit as err:
                print(said.getvalue(), file=sys.__stdout__)
                raise AssertionError(f"the solve was refused: {err}")
        return json.loads(puzzle_paths.find(before["id"]).read_text())


real_dir = puzzle_paths.PUZZLE_DIR

# A write-up's partial key, some of its lights read off the print by eye.
partial = seeded({"origin": "writeup", **POST, "check": "c", "partial": OURS,
                  "hand": {i: "2026-12-24" for i in PRINTED}}, OURS)
got = solve(partial)["solutions"]
check("the solve is the model's", got["origin"] == "model" and "blog" not in got)
check("printed holds only the lights the print gave", sorted(got["printed"]) == sorted(PRINTED))
check("the write-up's lights stay credited to it", got["graded"] == {i: "fifteensquared" for i in BLOG})
check("the post is still cited", got["url"] == POST["url"] and "write-up of 2009-03-27" in got["check"])
check("the count of printed answers agrees", f"agrees with the {len(PRINTED)} answers the paper printed" in got["check"])
done = solve(partial)
check("provenance passes", provenance.check(done) == [])
changed = {**ANSWERS, BLOG[0]: "Q" * len(ANSWERS[BLOG[0]])}
check("a later fill may not change a write-up's answer",
      any(f.startswith(f"{BLOG[0]}: the write-up (fifteensquared) gave") for f in
          apply_solution.check_printed(done, changed)))
check("and may change one of ours", apply_solution.check_printed(done, {**ANSWERS, OURS[0]: "Q"}) == [])

# The blog tool's file marks no light and holds no hand read: every answer it holds is the blog's.
got = solve(seeded({"origin": "writeup", **POST, "check": "c", "partial": OURS}, OURS))["solutions"]
check("a post that answered every held light leaves nothing printed",
      "printed" not in got and sorted(got["graded"]) == sorted(PRINTED + BLOG)
      and "the paper printed" not in got["check"])

# A printed partial is filed as before.
got = solve(seeded({"origin": "published"}, BLOG + OURS))["solutions"]
check("a printed partial lists the paper's answers as printed", sorted(got["printed"]) == sorted(PRINTED))
check("with no write-up named", "graded" not in got and "url" not in got
      and got["check"].endswith(f"agrees with the {len(PRINTED)} answers the paper printed"))

puzzle_paths.PUZZLE_DIR = real_dir

# The blog tool marks the lights it filled when the file already held some, so those stay the paper's.
wrote = {}
real_write, B.write_puzzle_file = B.write_puzzle_file, lambda path, puzzle: wrote.update(puzzle=puzzle)
try:
    B.write(None, seeded({"origin": "published"}, BLOG + OURS), {"link": POST["url"], "date": POST["date"], **POST},
            {i: ANSWERS[i] for i in PRINTED + BLOG})
finally:
    B.write_puzzle_file = real_write
check("the post is the write-up only of the lights it filled",
      provenance.writeup_answers(wrote["puzzle"]) == {i: "fifteensquared" for i in BLOG})

raise SystemExit(1 if fails else 0)
