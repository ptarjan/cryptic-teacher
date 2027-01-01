#!/usr/bin/env python3
"""The empty squares of an open grid whose number the page gives: in the preamble's words (Listener 3595: "includes 22 blank
squares") or in the message its clues' first letters spell (Listener 3624: GRID HAS SEVEN BLANKS). The grids are made up."""
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import apply_solution
import full_squares
import hidden_messages
import open_grid
import preamble_grants
import puzzle_io
import puzzle_schema
import solve_packet
from _check import want_got_args as check, fails

SAID = "The grid includes 2 blank squares, one or more of which may precede, interrupt or follow an answer."
GRANT = [{"grants": ["fullSquares"], "words": "includes 2 blank squares", "count": 2}]


#  C A . T     CAT and ORE jump an empty square; COW, ARE and TED go down
#  O R . E
#  W E W D
def page(**top):
    lines = [("CAT", "Pet (3)"), ("ORE", "Rock (3)"), ("COW", "Animal (3)"), ("ARE", "Live (3)"), ("TED", "Boy (3)")]
    return {"id": "x-1", "number": 1, "preamble": SAID, "preambleGrants": GRANT, "fullSquares": [], "dimensions": {"cols": 4, "rows": 3}, "lightPaths": "line",
            "openGrid": {"way": "either"}, "looseClues": True, "squareLabels": [[""] * 4] * 3, "entries": open_grid.row_entries(["...."] * 3),
            "offGrid": [{"clue": {"text": text[:-4], "enumeration": "3"}} for _, text in lines],
            "solutions": {"origin": "unsolved"}, "source": {}, **top}


FILL = {"1-across": "C/A//T", "2-across": "O/R//E", "3-across": "WEWD", **{f"{k}-offgrid": w for k, w in enumerate(("CAT", "ORE", "COW", "ARE", "TED"), 1)}}


def run(puzzle, **changed):
    """What --check-only says of the fill, with the write gate's own checks left out."""
    fill = {k: {"answer": v, "definition": "x"} for k, v in {**FILL, **{k.strip("_") + "-across": v for k, v in changed.items()}}.items()}
    out = io.StringIO()
    with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(out):
        at = Path(folder) / "fill.json"
        at.write_text(json.dumps(fill))
        stubs = {"resolve_puzzle": lambda n: folder, "read_puzzle_file": lambda path: puzzle,
                 "write_puzzle_file": lambda *a, **k: folder, "check_sources": lambda *a, **k: []}
        held, argv = {name: getattr(apply_solution, name) for name in stubs}, sys.argv
        for name, stub in stubs.items():
            setattr(apply_solution, name, stub)
        sys.argv = ["apply_solution.py", "x-1", "--fill", str(at), "--check-only"]
        try:
            apply_solution.main()
        except SystemExit as e:
            print(e.code, file=out)
        finally:
            sys.argv = argv
            for name, was in held.items():
                setattr(apply_solution, name, was)
    return out.getvalue()


said = run(page())
check("the squares left empty are named in what passes", (True, True), ("REJECTED" not in said or said, "(2, 0) empty, (2, 1) empty" in said or said))


def listed(**changed):
    p = page()
    fill = {**FILL, **{k.strip("_") + "-across": v for k, v in changed.items()}}
    laid = {f"{e['number']}-across": full_squares.laid(p, e, fill[f"{e['number']}-across"], str) for e in p["entries"]}
    squares, why = full_squares.worked_out(p, laid)
    for e in p["entries"]:
        e.update(solution="".join(laid[f"{e['number']}-across"]), split="/".join(laid[f"{e['number']}-across"]))
        if all(laid[f"{e['number']}-across"]):
            del e["split"]
    return squares, why or full_squares.problems({**p, "fullSquares": squares})


check("a fill with as many as the preamble says files them", ([{"x": 2, "y": 0, "empty": True}, {"x": 2, "y": 1, "empty": True}], []), listed())
check("refused: one more", ["fullSquares: 3 squares listed, the preamble says 2"], listed(_3="W/E//D")[1])
check("refused: one fewer", ["fullSquares: 1 squares listed, the preamble says 2"], listed(_1="CART")[1])
check("the solver is told how many", True, "By the page 2 squares hold no letter" in " ".join(solve_packet.line_lines(page())))

# The number in the message: TWO, the first letters of the clues whose answers go in as they are.
TOLD = "The remaining clues are normal and their first letters give additional information."
QUOTED = [{"grants": ["fullSquares"], "words": "TWO BLANKS", "count": 2}]
LINES = ["Tree", "Unit", "West", "Oddly", "Bird", "Lamp", "Ant", "Nil", "Knot", "Sea"]


def spelt(message="TWO BLANKS", altered=(1,), solved=True):
    lines = [{"clue": {"text": text}, **({"solution": "X"} if solved else {}), **({"alteration": {"from": "XY"}} if k in altered else {})}
             for k, text in enumerate(LINES)]
    puzzle = {"id": "x-1", "preamble": TOLD, "openGrid": {"way": "either"}, "offGrid": lines, "entries": [],
              "preambleGrants": [{**QUOTED[0], "words": message}], "messages": [{"text": message, "kind": "clue", "order": "clues"}]}
    check(f"a grant may quote the message {message}", [], preamble_grants.problems(puzzle))
    return hidden_messages.quoted_line_problems(puzzle)


def refused(name, got, says):
    check(f"refused: {name}", True, any(says in why for why in got) or got)


check("the message is the unaltered clues' first letters", [], spelt())
check("and on an unsolved puzzle some clues', in order", [], spelt(altered=(), solved=False))
refused("letters the clues do not begin with", spelt("SIX BLANKS", (), False), "is not spelt by first letters of the clues in order")
refused("a fill that alters one of its clues", spelt(altered=(1, 2)), "those begin TOBLANKS")
refused("a fill that leaves another as it is", spelt(altered=()), "those begin TUWOBLANKS")



def slid(message, across=9, down=9):
    lines = [{**({"heading": head} if not k else {}), "clue": {"text": "x"}} for head, n in (("Across", across), ("Down", down)) for k in range(n)]
    return hidden_messages.quoted_line_problems({"id": "x-1", "preamble": "Extra letters.", "openGrid": {"way": "plain"}, "offGrid": lines, "entries": [
        ], "preambleGrants": [{**QUOTED[0], "words": message}], "messages": [{"text": message, "kind": "extra", "direction": "across", "order": "clues"}]})


check("a message of extra letters has one from each clue of its list (Listener 3813)", [], slid("TWO BLANKS", 9, 3))
refused("a clue too many for it", slid("TWO BLANKS", 10, 9), "has 9 letters, and 10 clues across")
bare = {**page(), "fullSquares": [{"x": x, "y": 0, "empty": True} for x in range(4)]}
bare["entries"] = [{**bare["entries"][0], "split": "///"}]
check("a row left wholly empty is filed with its strokes and no solution", [], [why for why in full_squares.problems(bare) if "split" in why])
check("and not with a letter in them", 1, len([why for why in full_squares.problems({**bare, "entries": [{**bare["entries"][0], "split": "/A//"}]}) if "split" in why]))


# A row left wholly empty, filed as a writer files it: its strokes and no `solution`, which no file holds as "". Every
# reader takes that form (full_squares.bare): the put-back of a solve's squares (filed_by_fill, Listener 2761's 29
# across), the checks of a complete grid, and the fill read back off the file. An entry with neither has no answer.
def filed(grid, count, **fill):
    """The page with `grid` solved as apply_solution files it, beside the page as it was."""
    was = page(preambleGrants=[{**GRANT[0], "count": count}], squareLabels=[[""] * 4] * len(grid), entries=open_grid.row_entries(grid),
               dimensions={"cols": 4, "rows": len(grid)})
    now = {**was, "entries": [apply_solution.with_split(was, e, fill[f"r{e['number']}"]) for e in was["entries"]]}
    laid = {f"{e['number']}-across": full_squares.laid(was, e, fill[f"r{e['number']}"], str) for e in was["entries"]}
    squares, why = full_squares.worked_out(was, laid)
    check(f"the fill proves {count} empty squares", None, why or None)
    return was, puzzle_schema.prune({**now, "fullSquares": squares})


was, now = filed(["...."] * 4, 6, r1="C/A//T", r2="O/R//E", r3="WEWD", r4="///")
bare_row = now["entries"][3]
check("the empty row's form on file", (False, "///"), ("solution" in bare_row, bare_row["split"]))
check("it holds nothing in each square", ["", "", "", ""], full_squares.parts(bare_row))
check("the squares are the solve's own, so they are not put back", True, full_squares.filed_by_fill(was, now))
check("the file is sound", [], full_squares.problems(now))
check("it is answered", (True, True), (full_squares.answered(now), puzzle_io.puzzle_is_solved({**now, "offGrid": []})))
check("and is read back as the fill gave it", "///", full_squares.as_filled(now, bare_row))
unanswered = {**now, "entries": [*now["entries"][:3], {k: v for k, v in bare_row.items() if k != "split"}]}
check("refused: with no strokes the row has no answer", (False, False, None),
      (full_squares.answered(unanswered), full_squares.filed_by_fill(was, unanswered), full_squares.as_filled(unanswered, unanswered["entries"][3])))
check("refused: a fill that leaves the row out", True, "4-across: no answer given" in apply_solution.check_fill(
    was, {f"{n}-across": w for n, w in enumerate(("C/A//T", "O/R//E", "WEWD"), 1)})[2])

# A row of one square has no stroke to keep: a file says it is empty only by listing its square (Listener 3674).
one = {"number": 4, "direction": "across", "position": {"x": 0, "y": 3}, "length": 1, "clue": {"lines": []}}
others = now["fullSquares"][:2]
single_row = {**now, "entries": [*now["entries"][:3], one], "fullSquares": [*others, {"x": 0, "y": 3, "empty": True}]}
unlisted = {**single_row, "fullSquares": others}
check("a listed row of one square is answered", (True, [""], "/"),
      (full_squares.answered(single_row), full_squares.rows(single_row)["4-across"], full_squares.as_filled(single_row, one)))
check("refused: an unlisted one has no answer", (False, [], None), (
    full_squares.answered(unlisted), full_squares.rows(unlisted)["4-across"], full_squares.as_filled(unlisted, one)))

if fails:
    raise SystemExit(len(fails))
print("all open-grid blank checks passed")
