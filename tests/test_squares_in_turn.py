#!/usr/bin/env python3
# Squares that hold 1, 2, 3 ... in turn, the 1 printed like an I, and clues that each yield a whole row or column (tools/squares_in_turn.py,
# open_grid.whole_lines, tools/hand_answers.py --grids: Listener 3160).
#
#     python3 tests/test_squares_in_turn.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy
import json
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import hand_answers as H
import open_grid
import provenance
import puzzle_paths
import squares_in_turn as S
from _check import indented as check, fails

page = json.loads(puzzle_paths.find("listener-3160").read_text(encoding="utf-8"))
for held in page["entries"] + page["offGrid"]:
    held.pop("solution", None), held.pop("split", None)
page.pop("fullSquares", None)
page.update(digits=True, solutions={"origin": "unsolved"}, preambleGrants=[
    {"grants": ["fullSquares"], "words": "our first eleven appear in the field in normal order"}])
ROWS = ("DRAGI2MANLIKE OERARIELEOGAM ETIGONSFGOYIM 3PLEUCHRR4IRE SO5RSHREOPENT TERMINUSCULAR ITERNE6COBOLO "
        "NAVIGATORSWOP GTHORPERNE7AE LAW8ATDEEPEN9 ERGOTIEDATERA SETAEDESSERUT SPERSED**OYES").split()
MULTI = [[13, 8, "10"], [13, 9, "11"]]
squares = {(x, y): ch for y, row in enumerate(ROWS) for x, ch in enumerate(row)} | {(7, 12): "10", (8, 12): "11"}

check("eleven numbers are said to be in turn", S.stated(page) == 11)
check("only by the words a grant quotes", S.stated({**page, "preambleGrants": []}) is None)
check("and where figures are entered", S.stated({**page, "digits": False}) is None)
check("the one I before the 2 is the 1", S.settled(page, squares)[0][4, 0] == "1" and S.settled(page, squares)[1] == (4, 0))
check("no other I is", sum(ch == "I" for ch in S.settled(page, squares)[0].values()) == sum(ch == "I" for ch in squares.values()) - 1)
check("a 1 read as one is no change", S.settled(page, {**squares, (4, 0): "1"})[1:] == (None, None))
check("two I's before the 2 are refused", "2 hold an I" in S.settled(page, {**squares, (0, 0): "I"})[2])
check("and none", "0 hold an I" in S.settled(page, {**squares, (4, 0): "L"})[2])
check("another number missing is", "hold 2 4 5" in S.settled(page, {**squares, (0, 3): "E"})[2])
check("so are two out of turn", "in turn" in S.settled(page, {**squares, (0, 3): "4", (9, 3): "3"})[2])
check("and a twelfth", "in turn" in S.settled(page, {**squares, (12, 12): "12"})[2])
check("a page with no such words is left alone", S.settled({**page, "preambleGrants": []}, squares) == (squares, None, None))

lines = open_grid.whole_lines(page)
check("each clue has a whole row or column", len(lines) == 26 and lines["1-offgrid"] == tuple((x, 0) for x in range(13))
      and lines["26-offgrid"] == tuple((12, y) for y in range(13)))
check("only as the preamble says", open_grid.whole_lines({**page, "preamble": page["preamble"].replace("yields a line of", "yields some")}) == {})
check("for as many clues as it says", open_grid.whole_lines({**page, "preamble": page["preamble"].replace("twenty-six", "twenty-five")}) == {})
check("and where they all name their own", open_grid.whole_lines({**page, "offGrid": page["offGrid"][:-1] + [
    {**page["offGrid"][-1], "label": "12"}]}) == {})
barred = [["." for _ in range(13)] for _ in range(13)]
barred[3][3] = "r"
check("a page with a bar printed has none", open_grid.whole_lines({**page, "bars": ["".join(row) for row in barred]}) == {})


def filed(rows=ROWS, multi=MULTI, of=page):
    """(the file as written, what refused it) of the page from two readers and a third."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "listener-3160.json"
        path.write_text(json.dumps(of), encoding="utf-8")
        for reader in "abc":
            (Path(folder) / reader).mkdir()
            (Path(folder) / reader / "3160.json").write_text(json.dumps({"grids": [
                {"number": "3160", "caption": "SOLUTION CROSSWORD NO 3160", "grid": list(rows), "multi": multi}]}))
        find, wrote = puzzle_paths.find, {}
        write, H.write_puzzle_file = H.write_puzzle_file, lambda _, puzzle: wrote.update(puzzle)
        puzzle_paths.find = lambda _: path
        try:
            out = H.apply_grids(folder, [("listener-3160", "1992-08-15", "https://example.org/solution")], write=True)
        finally:
            puzzle_paths.find, H.write_puzzle_file = find, write
        return wrote, out["refused"]


solved, why = filed()
check("the page is filed", why == [])
said = [item["solution"] for item in solved["offGrid"]]
check("each clue answered by its row or column", (said[0], said[12], said[13], said[20]) == (
    "DRAG12MANLIKE", "SPERSED1011OYES", "DOE3STINGLESS", "ALFRESCOREDS10"))
check("the square of the 1 is listed", solved["solutions"]["figures"] == [{"x": 4, "y": 0, "read": "I"}])
check("the written page has no fault", S.faults(solved) == [] and open_grid.edge_faults(solved) == [])
check("nor one with the 1 printed as such", "figures" not in filed(["DRAG12MANLIKE", *ROWS[1:]])[0]["solutions"])
wrong = copy.deepcopy(solved)
wrong["solutions"]["figures"][0]["x"] = 5
check("a list of another square is a fault", "the one square" in "".join(S.faults(wrong)))
check("and a list on a page that has no numbers in turn", S.faults({**solved, "preambleGrants": []}) != [])
check("and one on answers no paper printed", any("solutions.figures" in f for f in provenance.check(
    {**solved, "solutions": {**solved["solutions"], "origin": "model"}})))
check("a page with none of the words still wants its clues' answers", "no answer given" in filed(
    of={**page, "preamble": page["preamble"].replace("yields a line of", "yields some")})[1][0][1])
print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
