#!/usr/bin/env python3
"""The `tours` way of an open grid (knight_tours): two knights each go round the whole grid, and the answers of a list, one after
another, are the letters of one tour. The board is one of six by six, with two tours that lie on themselves turned half round, made
letters and words cut out of them; the cube has sides of two squares."""
import sys

import _path  # puts tools/ on sys.path
import apply_solution
import knight_tours
import open_grid
from _check import want_got_args as check, fails

SAID = ("Two knights, starting where indicated at 1, make independent closed tours of the grid, each knight visiting each square once only. "
        "The moves of each tour give 180 degree symmetry to the halves of the grid and consecutively spell out the answers to their "
        "respective clues, finishing one move from the start.")
SIX = {(x, y) for x in range(6) for y in range(6)}


def symmetric(moves, turn, start, skip=0):
    """A closed tour from `start` of which the second half is the first turned: the `skip`-th that a search by fewest ways on finds."""
    half, found = len(moves) // 2, [skip]

    def grow(path, used):
        if len(path) == half:
            if turn[start] in moves[path[-1]]:
                found[0] -= 1
                return path if found[0] < 0 else None
            return None
        for to in sorted(moves[path[-1]] - used, key=lambda sq: (len(moves[sq] - used), sq)):
            if out := grow([*path, to], used | {to, turn[to]}):
                return out
        return None
    first = grow([start], {start, turn[start]})
    return first + [turn[sq] for sq in first]


MOVES, TURNS = knight_tours.board(SIX, (6, 6), None)
TOURS = [symmetric(MOVES, TURNS[0], (0, 0)), symmetric(MOVES, TURNS[0], (0, 0), 3)]
BOARD = ["SATIRE", "OLENDU", "PCHAGM", "TIRNES", "BAOLWY", "FEDKIT"]
CUT = (5, 4, 6, 3, 5, 4, 5, 4)


def page(said=SAID, **changed):
    """The unsolved page: each tour is cut into eight lines, whose first squares print their numbers."""
    marks = {}
    lines = []
    for under, tour in zip(("", "\u0332"), TOURS):
        at = 0
        for n, size in enumerate(CUT, 1):
            marks.setdefault(tour[at], []).append(f"{n}{under}")
            lines.append({"label": f"{n}{under}", "clue": {"text": "A clue", "enumeration": str(size)}})
            at += size
    return {"id": "x-1", "preamble": said, "dimensions": {"cols": 6, "rows": 6}, "lightPaths": "line", "openGrid": {"way": "tours"},
            "looseClues": True, "squareLabels": [[""] * 6] * 6, "entries": open_grid.row_entries(["." * 6] * 6), "offGrid": lines,
            "marked": [{"x": x, "y": y, "text": " ".join(names)} for (x, y), names in sorted(marks.items())], **changed}


def refusals(held=None, tours=TOURS, board=BOARD, answers=()):
    """What is said of the page filled along `tours`, with the `answers` changed, {line: new}."""
    held, fill, k = held or page(), {f"{n}-across": {"answer": row} for n, row in enumerate(board, 1)}, 0
    for tour in tours:
        at = 0
        for size in CUT:
            run, at, k = tour[at:at + size], at + size, k + 1
            fill[f"{k}-offgrid"] = {"answer": dict(answers).get(k) or "".join(board[y][x] for x, y in run), "path": " ".join(f"{x},{y}" for x, y in run)}
    return apply_solution.loose_fill(held, fill)[1]


def ways(found):
    """How many ways round a search found, in words."""
    return "not settled" if found is None else ("no way", "one way", "several ways")[len(found)]


def refused(name, got, says):
    check(f"refused: {name}", True, any(says in why for why in got) or got)


check("the tours are two", True, set(map(frozenset, zip(TOURS[0], TOURS[0][1:]))) != set(map(frozenset, zip(TOURS[1], TOURS[1][1:]))))
check("the page passes unsolved", [], open_grid.faults(page()))
check("the right fill passes", [], refusals())
refused("a wrong answer", refusals(answers={2: "ZZZZ"}), "line 2: ZZZZ does not read along")
refused("a wrong letter, which the other knight reads too", refusals(board=["SATIRE", "OLENDU", "PCHAGM", "TIRNES", "BAOLWY", "FEDKIX"],
                                                                   answers={k: "".join(BOARD[y][x] for x, y in TOURS[0][a:b]) for k, a, b in
                                                                            ((1, 0, 5), (2, 5, 9), (3, 9, 15), (4, 15, 18), (5, 18, 23), (6, 23, 27), (7, 27, 32), (8, 32, 36))}),
        "does not read along")
refused("a tour run from a square that is not its number's", refusals(tours=[TOURS[0][1:] + TOURS[0][:1], TOURS[1]]), "does not start at its number")
SWAPPED = [*TOURS[0][:2], TOURS[0][3], TOURS[0][2], *TOURS[0][4:]]
refused("a step that is no knight's move", refusals(tours=[SWAPPED, TOURS[1]]), "no knight's move")
TWICE = TOURS[0][:2] + TOURS[0][:1] + TOURS[0][3:]
refused("a square come to twice", refusals(tours=[TWICE, TOURS[1]]), "knight 1")
lone = next(move for move in ((a, b) for a in sorted(SIX) for b in sorted(MOVES[a])) if not any(
    frozenset(move) in {frozenset(step) for step in zip(tour, tour[1:] + tour[:1])} for tour in TOURS))
drawn = [{"points": [[x + .5, y + .5] for x, y in lone], "width": "thin"}]
refused("a drawn move that neither knight makes", refusals(page(drawn=drawn)), "neither knight makes the move the page draws")
made = [{"points": [[x + .5, y + .5] for x, y in TOURS[1][4:6]], "width": "thin"}]
check("a drawn move of a tour passes", [], refusals(page(drawn=made)))

# A page that says its drawn moves are of a third closed tour, a quotation's (2868), is held to that one, and not to the knights'.
OWN = SAID + " These {} letters are part of a {}-letter second leg of a couplet, which is inscribed in the grid on its own independent closed knight tour."
check("a drawn move of a third tour the preamble tells of passes", [], refusals(page(OWN.format(2, 8), drawn=drawn)))
refused("  one of more letters than the drawn moves touch", refusals(page(OWN.format(3, 8), drawn=drawn)), "the drawn moves touch 2 squares")
refused("  one of an odd length, which no closed tour has", refusals(page(OWN.format(2, 7), drawn=drawn)), "no closed tour of 7 squares")
fork = [{"points": [[x + .5, y + .5] for x, y in ((2, 2), to)], "width": "thin"} for to in ((0, 1), (0, 3), (1, 0))]
refused("  three drawn moves from one square", refusals(page(OWN.format(4, 8), drawn=fork)), "not pieces of one tour")

# The answers alone say how each knight went, where they go round in one way only.
LETTERS = {(x, y): ch for y, row in enumerate(BOARD) for x, ch in enumerate(row)}
WORDS, PATHS, k = {}, {}, 0
for tour in TOURS:
    at = 0
    for size in CUT:
        run, at, k = tour[at:at + size], at + size, k + 1
        WORDS[f"{k}-offgrid"], PATHS[f"{k}-offgrid"] = "".join(LETTERS[sq] for sq in run), " ".join(f"{x},{y}" for x, y in run)
check("the answers lie along the tours", (PATHS, None), knight_tours.lay(page(), LETTERS, WORDS, open_grid.cube_laid))
check("one wrong letter: no way round", (None, "the answers of knight 1 go round the grid in no way"),
      knight_tours.lay(page(), LETTERS, {**WORDS, "2-offgrid": "Z" + WORDS["2-offgrid"][1:]}, open_grid.cube_laid))
check("a letter too few", "the answers of knight 2 have 35 letters, and the grid 36 squares",
      knight_tours.lay(page(), LETTERS, {**WORDS, "16-offgrid": WORDS["16-offgrid"][1:]}, open_grid.cube_laid)[1])
check("a word that could go two ways is not settled", "several ways", ways(knight_tours.tours_of("A" * 36, {0: (0, 0)}, dict.fromkeys(SIX, "A"), MOVES, TURNS)))

for name, words in (("closed tours", "make independent closed tours"), ("every square", "each knight visiting each square once only"),
                    ("the order", "consecutively spell out"), ("the end", "finishing one move from the start")):
    refused(f"a preamble that does not say {name}", open_grid.faults(page(SAID.replace(words, "go"))), "the preamble does not say")
refused("a preamble that speaks of degrees and not of the half-turn", open_grid.faults(page(SAID.replace("180 degree", "90 degree"))), "half-turn")
# One that says nothing of a turn passes, as 2579's, and its tours are then any closed ones: their price is that of the whole way round.
SILENT = SAID.replace("give 180 degree symmetry to the halves of the grid and consecutively", "consecutively")
check("a preamble silent about the symmetry is not refused", [], knight_tours.page_faults(page(SILENT), open_grid.cube_laid))


def price(said):
    """The bits of both tours of the right fill, on a page whose preamble is `said`."""
    held, k = page(said), 0
    for tour in TOURS:
        at = 0
        for size in CUT:
            run, at = tour[at:at + size], at + size
            held["offGrid"][k] |= {"solution": "".join(BOARD[y][x] for x, y in run), "path": " ".join(f"{x},{y}" for x, y in run)}
            k += 1
    faults, *_, total = knight_tours.laid(held, {(x, y): BOARD[y][x] for x, y in SIX}, open_grid.cube_laid)
    return [] if faults else total


def starts(tour):
    """The square of each step of `tour` at which a line starts, None at the others."""
    return [sq if at in {sum(CUT[:k]) for k in range(len(CUT))} else None for at, sq in enumerate(tour)]


check("  and its tours are priced over the whole way round", sum(knight_tours.bits(MOVES, [], starts(tour)) for tour in TOURS), price(SILENT))
check("  which is more than half of it, turned", True, price(SILENT) > price(SAID))

# Pages whose two tours are one pattern (Listeners 2512, 2579, 2868): the second here is the first turned over, left to right.
TWIN_SAID = {
    2512: "Two knights, starting where indicated at 1 & 1, make independent and symmetrical closed tours of the grid, visiting each square once only and "
          "finishing one move away from the starting square. The symmetry of each tour is such as would give complete identity to the halves of the "
          "design if one half was turned through 180 degrees. The tours are identical, though one has been reversed and superimposed on the other. On "
          "tour, each spells out the answers to its respective clues.",
    2579: "Two knights, starting where indicated at 1- & -1, make identical but opposite diagonal closed tours of the grid, each visiting each square "
          "once only, progressively spelling out the answers to their respective clues.",
    2868: "Two knights, 1- & -1, make identical but diagonally opposite closed tours of the grid, each tour spelling out the answers to their respective "
          "clues, starting where indicated at 1- & -1 and finishing, in each case, one knight move away from each individual start. The symmetry of each "
          "tour is such as to give 180 degree identity to its halves.",
    2776: "Two Knights, 1- and -1, make identical but diagonally opposite closed tours of the grid, each tour spelling out the answers to their "
          "respective clues, starting where indicated at 1- and -1 and finishing in each case, one move from their starts. The symmetry of each tour "
          "is such as to give 180 deg identify to its halves."}
for n, words in TWIN_SAID.items():
    check(f"the words of Listener {n}", [], open_grid.faults(page(words)))
    refused(f"{n}: two tours that are not one pattern", refusals(page(words)), "not one pattern")
refused("degrees said in words that are not known, short or long", open_grid.faults(page(TWIN_SAID[2776].replace("identify to its halves", "of turn"))), "half-turn symmetry")
check("turning over and back", [(1, 2)] * 8, [knight_tours.turned(knight_tours.turned((1, 2), way, 6, 6), way if way < 4 else (4, 6, 5, 7)[way - 4], 6, 6)
                                             for way in range(8)])
check("a raised dot parts one knight's number from the other's", [(0, 9), (1, 2)], knight_tours.names("9\u00b72", True))


def without(held, *texts):
    """The page with the numbers of `texts` not printed."""
    for mark in held["marked"]:
        mark["text"] = " ".join(name for name in mark["text"].split() if name not in texts)
    held["marked"] = [mark for mark in held["marked"] if mark["text"]]
    return held


check("a start that neither knight's numbers print, as 2579's nineteenth", [], open_grid.faults(without(page(TWIN_SAID[2579]), "3", "3\u0332")))
check("  the filled page", [], [why for why in refusals(without(page(TWIN_SAID[2579]), "3", "3\u0332")) if "number" in why])
refused("a start that one knight's numbers lack", open_grid.faults(without(page(TWIN_SAID[2579]), "3")), "3 of knight 1")
refused("a start that neither prints where the page promises them", open_grid.faults(without(
    page(TWIN_SAID[2579] + " Numbers in the squares indicate where answers to each of the respective clues begin."), "3", "3\u0332")), "3 of knight 1")
refused("a page that speaks of degrees and not of each tour's half-turn", open_grid.faults(page(TWIN_SAID[2868].replace("its halves", "all"))), "half-turn")

held = page()
refused("a number that no clue has", open_grid.faults({**held, "marked": [*held["marked"][:-1], {**held["marked"][-1], "text": held["marked"][-1]["text"] + " 9"}]}),
        "a number that is not one clue's")
refused("a clue whose number no square prints", open_grid.faults({**held, "marked": held["marked"][1:]}), "a number that is not one clue's")
refused("a page with a list of one knight only", open_grid.faults({**held, "offGrid": held["offGrid"][:8]}), "its clues are not")
refused("a tour page of a grid with no middle", open_grid.faults(page(dimensions={"cols": 6, "rows": 7})), "no full rectangle")

# A cube: a knight's moves over its edges, and its three half-turns.
NET = {(x, y) for x, y in ((1, 0), (0, 1), (1, 1), (2, 1), (1, 2), (1, 3))}
SIDE = 3
squares = {(fx * SIDE + i, fy * SIDE + j) for fx, fy in NET for i in range(SIDE) for j in range(SIDE)}
cube, turns = knight_tours.board(squares, (9, 12), open_grid.cube_laid(NET))
check("a move on the cube goes back too", True, all(a in cube[b] for a in cube for b in cube[a]))
check("a move inside a side is a move of the flat grid", True, (5, 4) in cube[3, 3] and (4, 5) in cube[3, 3] and (4, 4) not in cube[3, 3])
check("a move over an edge the net shows whole", True, (4, 2) in cube[3, 4] and (5, 2) in cube[4, 4])
check("a half-turn of the cube keeps every move", True, all({turn[b] for b in cube[a]} == cube[turn[a]] for turn in turns for a in cube))
check("each half-turn undoes itself", True, all(turn[turn[sq]] == sq for turn in turns for sq in cube))
check("a side goes to itself or to the opposite one", [(4, 4), (4, 10), (4, 10)], sorted(turn[4, 4] for turn in turns))

check("the walks of one move", 2, knight_tours.walks(MOVES, [(0, 0), None]))
check("the walks to a square and back", 1, knight_tours.walks(MOVES, [(0, 0), (1, 2), (0, 0)]))
check("no walk to where no move goes", 0, knight_tours.walks(MOVES, [(0, 0), (1, 1)]))
check("names, underlined", [(0, 1), (1, 1)], knight_tours.names("1 1\u0332", False))
check("names, by the dash", [(0, 31), (1, 24)], knight_tours.names("31\u201324", True))
check("a year is no name", None, knight_tours.names("19", True))

sys.exit(1 if fails else 0)
