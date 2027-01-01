#!/usr/bin/env python3
"""The `chessboard` way of an open grid (chess_lights): each line starts on its chess piece's home square and makes three of that
piece's moves, and two lines use every square. The board is Listener 1533's, whose one line goes in backwards, with clues and
answers made up round its consonants."""
import _path  # puts tools/ on sys.path
import apply_solution
import chess_lights
import kept_letters
import open_grid
import source_rows
from _check import want_got_args as check, fails

source_rows.counts_altered = lambda pid, preamble, *a: {"across": {"fewer"}, "down": {"fewer"}, "changed": None, "most": None}
ONLY = "White Q.R. is the only piece which passes twice over any square, and "
SAID = ("From the word so defined, the vowels A, E, I, O, U, and Y are removed, leaving in each case four consonants which are entered in "
        "order on the chess-board on the square proper to the piece named and three consecutive moves appropriate to it: there is no castling, "
        "and pawns move only on their own file. Each square is eventually used for the same letter by two pieces. "
        + ONLY + "the light for Black Q.R. is to be entered in reverse.")
MEN = ("Q.R", "Q.Kt", "Q.B", "Q", "K", "K.B", "K.Kt", "K.R")
LABELS = [*MEN, *(f"{man}.P" for man in MEN)] * 2
BOARD = ["TDRDCLNR", "DNNSBPDD", "LKNSTSRM", "MTDSRTRM", "STTNTSKR", "NLRLNTNG", "DPCBSMTS", "PBNTRTTS"]
#: The column and the row of each letter's square, for White's pieces and pawns and then Black's.
PATHS = ("07 77 37 32|17 25 06 27|27 05 50 61|37 30 70 07|47 46 55 56|57 66 22 40|67 55 76 57|77 67 62 12|"
         "06 04 03 02|16 15 14 13|26 25 24 23|36 35 34 33|46 45 44 43|56 54 53 52|66 65 64 63|76 75 74 73|"
         "00 10 16 26|10 02 21 00|20 42 60 71|30 32 62 17|40 51 42 31|50 72 36 47|60 41 20 01|70 72 12 11|"
         "01 03 04 05|11 13 14 15|21 22 23 24|31 33 34 35|41 43 44 45|51 52 53 54|61 63 64 65|71 73 74 75").split("|")
WORDS = ["".join(BOARD[int(at[1])][int(at[0])] for at in path.split()) for path in PATHS]


def refusals(said=SAID, moved=(), answers=(), whole=(), board=None, labels=None):
    """What is said of the board with the paths `moved`, the letters entered `answers` and the answers `whole` changed, each {line: new}."""
    paths, words = {**dict(enumerate(PATHS, 1)), **dict(moved)}, {**dict(enumerate(WORDS, 1)), **dict(answers)}
    # An answer of ten letters round each line's consonants, in the order its clue has them: line 17's goes in backwards.
    froms = {k: f"A{''.join(ch + 'E' for ch in (word[::-1] if k == 17 else word))}Y" for k, word in words.items()} | dict(whole)
    lines = [{**({"heading": "WHITE" if k < 16 else "BLACK"} if k % 16 == 0 else {}), "label": label,
              "clue": {"text": "A clue", "enumeration": "10"}} for k, label in enumerate(labels or LABELS)]
    page = {"id": "x-1", "preamble": said, "dimensions": {"cols": 8, "rows": 8}, "lightPaths": "line", "openGrid": {"way": "chessboard"},
            "looseClues": True, "squareLabels": [[""] * 8] * 8, "entries": open_grid.row_entries(["." * 8] * 8), "offGrid": lines}
    fill = {**{f"{k}-across": {"answer": row} for k, row in enumerate(board or BOARD, 1)},
            **{f"{k}-offgrid": {"answer": words[k], "from": froms[k], "path": " ".join(f"{at[0]},{at[1]}" for at in paths[k].split())}
               for k in paths}}
    _, why = apply_solution.loose_fill(page, fill)
    return why + apply_solution.check_off_grid(page, {k: v["answer"] for k, v in fill.items()}, {k: v["from"] for k, v in fill.items() if "from" in v})


def refused(name, got, says):
    check(f"refused: {name}", True, any(says in why for why in got) or got)


check("the right board passes", [], refusals())
refused("a wrong answer, whose letter the other piece on its square does not have", refusals(answers={2: "BRTN"}), "line 2: BRTN does not read along")
refused("a path that is no move of its piece, though its letters read", refusals(moved={2: "17 43 06 27"}), "does not go from the square of White QKt")
refused("a line that starts away from its man's square", refusals(moved={7: "44 55 76 57"}), "does not go from the square of White KKt")
refused("a line laid over other squares of the same letters", refusals(moved={21: "40 51 42 32"}), "two different pieces use each square")
refused("the one other board these words make, where Black's Queen goes back too",
        refusals(board=[*BOARD[:3], "MTDNRTRM", "STTLTSKR", "NLRSNTNG", *BOARD[6:]],
                 moved={1: "07 77 37 35", 12: "36 34 33 32", 20: "30 35 62 17", 28: "31 32 33 34"}), "no other goes back over its squares")
refused("either board, where the page does not say which piece goes back", refusals(SAID.replace(ONLY, "")), "in more than one way")
refused("an answer that is not the clue's length", refusals(whole={3: "ANNELID"}), "its clue counts 10")
refused("the line in reverse, entered forwards", refusals(whole={17: "ATEDEPECEY"}), "is entered as CPDT, by the letters the preamble keeps, in reverse")
refused("any other line in reverse", refusals(whole={18: "ATENELEDEY"}), "is entered as TNLD, by the letters the preamble keeps, not as DLNT")
refused("a page that does not say a pawn keeps to its file", refusals(SAID.replace("own file", "way")), "does not say that a pawn keeps to its file")
refused("a list that names a man twice", refusals(labels=[*LABELS[:15], "Q.P"] * 2), "not one for each of the 32 men")

for said, gone in ((SAID, "AEIOUY"), ("From the word clued the vowels are deleted, leaving four consonants.", "AEIOU"),
                   ("The vowels are to be read first.", None), ("From the word clued the vowels are counted.", None)):
    check(f"the letters that go by {said[:45]!r}", gone and set("ABCDEFGHIJKLMNOPQRSTUVWXYZ") - set(gone),
          kept_letters.stated({"openGrid": True, "preamble": said}))

# Listener 2140: the letters go in the order in which a later word of the clue first has them.
NAOS = {"clue": {"text": "A Greek temple, at Monte Cassino?"}, "alteration": {"from": "NAOS"}}
check("the order is the later word's", None, chess_lights.misordered({**NAOS, "solution": "ASNO"}))
for wrong in ("NAOS", "ASON"):
    check(f"refused: {wrong}, another order", True, "in the order its letters first appear" in (chess_lights.misordered({**NAOS, "solution": wrong}) or ""))
check("refused: an order with no answer given", True, "as `from`" in chess_lights.misordered({"clue": NAOS["clue"], "solution": "ASNO"}))

# Listener 687: each piece of a board without pawns makes two lights, each by a double move to the square its label names.
DOUBLED = ("Imagine the board set for a game without pawns. Each piece traces the course of two lights by making (on each occasion) a double "
           "move; the squares reached at the end of these double moves are indicated. No piece ever moves along its first rank. The Kt's "
           "diagonal step may either precede or follow his straight step.")
check("a rook goes up and along", ("White QR", [((0, 7), (0, 6), (0, 5), (1, 5), (2, 5), (3, 5), (4, 5), (5, 5))]), chess_lights.double_routes("White", "1. QR to KB3"))
check("Black counts from the top", (0, 2), chess_lights.double_routes("Black", "QR to QB3")[1][0][2])
check("a bishop's first move ends on the square named", [((2, 0), (1, 1), (2, 2))], [way for way in chess_lights.double_routes("Black", "5. QB to QB3. (via Kt2)")[1] if way[1] == (1, 1)])
check("a knight's move goes over one of two squares", {(1, 6), (2, 6), (0, 6)}, {way[1] for way in chess_lights.double_routes("White", "QKt to QKt5")[1]})
check("no such piece", None, chess_lights.double_routes("White", "QP to QB3"))
TWICE = [("QR to KB3", "8"), ("QR to QB2", "4"), ("QKt to QB4", ""), ("QKt to K4", "5"), ("QB to QB3. (via Kt2)", "3"), ("QB to Q4", "4"), ("Q to KB6", "6"),
         ("Q to K4", "4"), ("K to KB3", "3"), ("K to KB3", "3"), ("KB to KB3", "3"), ("KB to KR5", "5"), ("KKt to KB4", "5"), ("KKt to KR4", "5"), ("KR to KB3", "5"),
         ("KR to Q2", "6")]


def doubled(lines=TWICE, said=DOUBLED):
    off = [{**({"heading": side} if not k else {}), "label": f"{k + 1}. {name}", "clue": {"text": "x", **({"enumeration": count} if count else {})}}
           for side in ("Black", "White") for k, (name, count) in enumerate(lines)]
    return {"preamble": said, "openGrid": {"way": "doublemoves"}, "dimensions": {"cols": 8, "rows": 8}, "offGrid": off,
            "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 8} for y in range(8)]}


check("two lights for each piece", [], open_grid.doublemoves_faults(doubled()))
for told, page in (("does not say that the board is set without pawns", doubled(said=DOUBLED.replace("without pawns", ""))),
                   ("line 1: no double move of Black QR to there goes over (7) squares", doubled([("QR to KB3", "7"), *TWICE[1:]])),
                   ("is no piece of White or Black", doubled([("QP to KB3", "7"), *TWICE[1:]])),
                   ("not two for each of the 16 pieces", doubled([("KR to Q2", "6"), *TWICE[1:]]))):
    check(f"refused: {told}", True, told in " ".join(open_grid.doublemoves_faults(page)))
LAID = doubled()
for entry in LAID["entries"]:
    entry["solution"] = "Z" * 8
for item, ways in zip(LAID["offGrid"], chess_lights.double_lines(LAID)[1]):
    item.update(solution="Z" * len(ways[0]), path=" ".join(f"{x},{y}" for x, y in ways[0]))
check("no line's path or word is wrong", False, any(f"line {k}: " in why for k in range(1, 33) for why in open_grid.doublemoves_faults(LAID)))
LAID["offGrid"][0]["path"] = "0,0 1,0 2,0 3,0 4,0 5,0 5,1 5,2"
check("refused: a way along the first rank", True, "line 1: the `path` of ZZZZZZZZ is no double move" in " ".join(open_grid.doublemoves_faults(LAID)))

if fails:
    raise SystemExit(len(fails))
print("all chess-board checks passed")
