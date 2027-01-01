"""Lights that are the squares each man of a printed chess game stands on in turn (`chessGame`, Listener 3486).

"Clues are in two groups, representing White and Black in the game of chess annotated below. Each clue is associated with a piece or
pawn that moves at least once in the game ... Each answer is to be entered on the board in accordance with the sequence of squares
occupied by the piece it represents. For example, the first letter of the answer to the White Queen's clue should be entered in
square d1, the second in e1, the third in c3 and so on."

The page prints the whole game, so its lights are played out from it: one light for each man that moves, its first square the one it
starts the game on. Which clue is which man's is the solver's to find: each side's clue lines are `among` that side's lights. A game
typed wrong is refused: each move has to be one that exactly one man of the side to play can make, a check printed at a move has to
be one and a check given has to be printed (but at the last move, where the game breaks off), the man the preamble tells of has to
stand on the squares it names, and each side has to have as many clues as men that move."""
import re

SAYS = re.compile(r"\bEach clue is associated with a piece or pawn that moves at least once in the game\b")
EXAMPLE = re.compile(r"\banswer to the (White|Black) (King|Queen)'s clue should be entered in square ([a-h][1-8]), the second in ([a-h][1-8]), "
                     r"the third in ([a-h][1-8])\b")
GAME = re.compile(r"\bTHE GAME (1 .*)$")
BELOW = re.compile(r"\bentered in the line below the board\b")
MOVE = re.compile(r"([KQRBN]?)([a-h]??)(x?)([a-h]?[1-8])(\+?)")    # "ex4": the rank alone of the square a pawn takes on
SIDES, MEN = ("White", "Black"), {"K": "king", "Q": "queen", "R": "rook", "B": "bishop", "N": "knight", "P": "pawn"}
EDGES = {"left": {"labels": [*"87654321"]}, "bottom": {"labels": [*"abcdefgh"]}}
LINE = {"kind": "lines", "rows": [["", ""]]}


def plain(preamble):
    return " ".join((preamble or "").replace("\u2019", "'").split())


def said(preamble):
    """Whether the preamble says each clue is a man's that moves in the printed game."""
    return bool(SAYS.search(plain(preamble)))


def name(square):
    return "abcdefgh"[square[0]] + str(square[1] + 1)


def start():
    """{(file, rank) from 0: [side, man, [the squares it has stood on]]} as a game begins."""
    return {(x, y): [side, man, [(x, y)]] for side, rank, pawns in ((0, 0, 1), (1, 7, 6))
            for y, men in ((rank, "RNBQKBNR"), (pawns, "P" * 8)) for x, man in enumerate(men)}


def reaches(board, here, there, takes):
    """Whether the man at `here` goes to `there` by its own move, past no other man."""
    side, man, _ = board[here]
    dx, dy = there[0] - here[0], there[1] - here[1]
    if man == "P":
        ahead = -1 if side else 1
        if takes:
            return abs(dx) == 1 and dy == ahead
        return dx == 0 and (dy == ahead or dy == 2 * ahead and here[1] == (6 if side else 1) and (here[0], here[1] + ahead) not in board)
    if man == "N":
        return sorted((abs(dx), abs(dy))) == [1, 2]
    if man == "K":
        return max(abs(dx), abs(dy)) == 1
    if not (man in "RQ" and 0 in (dx, dy) or man in "BQ" and abs(dx) == abs(dy)):
        return False
    far = max(abs(dx), abs(dy))
    return not any((here[0] + dx // far * i, here[1] + dy // far * i) in board for i in range(1, far))


def checked(board, side):
    """Whether the king of `side` stands in check."""
    king = next(at for at, man in board.items() if man[:2] == [side, "K"])
    return any(man[0] != side and reaches(board, at, king, True) for at, man in board.items())


def moved(board, here, there):
    """`board` with the man at `here` on `there`."""
    return {**{at: man for at, man in board.items() if at not in (here, there)}, there: board[here]}


def played(preamble):
    """([(side, man, [its squares in turn])] of the men that move in the printed game, None), or (None, why): White's first, each
    side's pieces from the a-file and then its pawns."""
    found = GAME.search(plain(preamble))
    if not found:
        return None, "the preamble prints no game"
    words, turns = found.group(1).split(), []
    for at in range(0, len(words), 3):
        number, *moves = words[at:at + 3]
        if number != str(at // 3 + 1) or not moves:
            return None, f"move {at // 3 + 1} is not printed as one"
        turns += moves
    board = start()
    men = [man for side in (0, 1) for man in sorted((m for m in board.values() if m[0] == side), key=lambda m: (m[1] == "P", m[2][0][0]))]
    for turn, move in enumerate(turns):
        side, called = turn % 2, f"move {turn // 2 + 1} of {SIDES[turn % 2]}, {move}"
        read = MOVE.fullmatch(move)
        if not read:
            return None, f"{called}: not a move as chess writes one"
        man, file, takes, square, check = read.groups()
        ends = [(x, int(square[-1]) - 1) for x in range(8) if len(square) == 1 or "abcdefgh"[x] == square[0]]
        ways = [(here, there) for here, one in board.items() for there in ends
                if one[:2] == [side, man or "P"] and (not file or "abcdefgh"[here[0]] == file)
                and (there in board) == bool(takes) and (there not in board or board[there][0] != side)
                and reaches(board, here, there, bool(takes)) and not checked(moved(board, here, there), side)]
        if len(ways) != 1:
            return None, f"{called}: {len(ways) or 'no'} ways to make it"
        (here, there), = ways
        board = moved(board, here, there)
        board[there][2].append(there)
        gives = checked(board, 1 - side)
        if gives != bool(check) and (check or turn < len(turns) - 1):
            return None, f"{called}: it {'gives a check it does not print' if gives else 'prints a check it does not give'}"
    men = [(side, man, squares) for side, man, squares in men if len(squares) > 1]
    told = EXAMPLE.search(plain(preamble))
    if told:
        side, man = SIDES.index(told.group(1)), "KQ"[told.group(2) == "Queen"]
        if not any(one[:2] == (side, man) and [name(s) for s in one[2][:3]] == [*told.groups()[2:]] for one in men):
            return None, f"the {told.group(1)} {told.group(2)} does not stand on the squares the preamble names"
    return men, None


def laid(rows, edges, lines, preamble):
    """({"entries", "blank" (the squares no man that moves stands on), "offGrid", "figures"}, None) of the page whose .grid is `rows`, its `edgeLabels` `edges` and its clues `lines`; or
    (None, why)."""
    if rows != ["." * 8] * 8 or edges != EDGES:
        return None, "the grid is not a board of 8 by 8 open squares named a-h below and 1-8 up the left"
    men, why = played(preamble)
    if why:
        return None, why
    heads = [(at, line["heading"]) for at, line in enumerate(lines) if line.get("heading")]
    if [head.capitalize() for _, head in heads] != [*SIDES] or heads[0][0]:
        return None, "the clues are not in two groups headed White and Black"
    counts = [heads[1][0], len(lines) - heads[1][0]]
    if (want := [sum(man[0] == side for man in men) for side in (0, 1)]) != counts:
        return None, f"{counts[0]} and {counts[1]} clues for the {want[0]} and {want[1]} men that move"
    entries = []
    for n, (side, man, squares) in enumerate(men, 1):
        cells = [{"x": x, "y": 7 - y} for x, y in squares]
        entries.append({"number": n, "direction": "across", "label": f"{SIDES[side]} {MEN[man]} {name(squares[0])}", "route": " ".join(map(name, squares)),
                        "position": cells[0], "length": len(cells), "cells": cells, "clue": {"lines": []}, "solution": None})
    lights = [[f"{n}-across" for n, man in enumerate(men, 1) if man[0] == side] for side in (0, 1)]
    stood = {square for _, _, squares in men for square in squares}
    blank = ["".join("." if (x, y) in stood else "s" for x in range(8)) for y in range(7, -1, -1)]
    return {"entries": entries, **({"blank": blank} if "s" in "".join(blank) else {}), "offGrid": [{**line, "among": lights[at >= counts[0]]} for at, line in enumerate(lines)],
            **({"figures": [LINE]} if BELOW.search(plain(preamble)) else {})}, None


def puzzle_of(built, rows, edges, lines, preamble):
    """(the puzzle `built` (file_gale_listener.build) with the men's squares for lights, None), or (None, why it is held)."""
    body, why = laid(rows, edges, lines, preamble)
    if why:
        return None, f"held: chess game: {why}"
    return {**{k: v for k, v in built.items() if k != "unnumberedRuns"}, "chessGame": True, "lightPaths": "listed", "noNumbers": True,
            "looseClues": True, "sharedLights": True, "edgeLabels": edges, **body}, None


def faults(puzzle, rows):
    """What is wrong with the lights of a puzzle that says `chessGame`, `rows` its .grid, or with one that does not and should."""
    told = said(puzzle.get("preamble"))
    if told != (puzzle.get("chessGame") is True):
        return ["chess game: the preamble says each clue is a man's that moves in its game, so the puzzle says chessGame" if told else
                "chessGame is for a page whose preamble says each clue is a man's that moves in its game"]
    if not told:
        return []
    blank = puzzle.get("blank") or ["." * 8] * 8    # its squares are printed open, and the grid has them black
    page = ["".join("." if "s" in pair else pair[0] for pair in zip(*two)) for two in zip(rows, blank)]
    body, why = laid(page, puzzle.get("edgeLabels"), puzzle.get("offGrid") or [], puzzle["preamble"])
    squares = lambda lights: [[e.get(key) for key in ("number", "direction", "label", "route", "cells")] for e in lights or ()]
    if not why and (squares(body["entries"]) != squares(puzzle.get("entries"))
                    or [line["among"] for line in body["offGrid"]] != [line.get("among") for line in puzzle["offGrid"]]
                    or body.get("blank") != puzzle.get("blank")
                    or any(figure not in (puzzle.get("figures") or ()) for figure in body.get("figures", ()))):
        why = "the lights, the lines' `among`, the `blank` squares or the line below the board are not those the game and the preamble tell of"
    return [f"chess game: {why}"] if why else []
