#!/usr/bin/env python3
# Lights played out from a printed chess game, one for each man that moves, and a game typed wrong is refused (chess_game).
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _calls
import chess_game
import puzzle_integrity

SAID = ("Each clue is associated with a piece or pawn that moves at least once in the game. For example, the first letter of the answer to "
        "the Black Queen\u2019s clue should be entered in square d8, the second in d5, the third in a5 and so on. The conclusion should be "
        "entered in the line below the board. THE GAME ")
GAME = "1 e4 d5 2 ex5 Qxd5 3 Nc3 Qa5 4 Nb5 Qxb5 5 Bxb5+"
ROWS = ["." * 8] * 8
LINES = [{"heading": "WHITE", "clue": {"text": "One"}}, {"clue": {"text": "Two"}}, {"clue": {"text": "Three"}},
         {"heading": "BLACK", "clue": {"text": "Four"}}, {"clue": {"text": "Five"}}]


def built(game=GAME, rows=ROWS, edges=chess_game.EDGES, lines=LINES, said=SAID):
    return chess_game.puzzle_of({"preamble": said + game, "unnumberedRuns": []}, rows, edges, lines, said + game)


def test_the_lights():
    puzzle, why = built()
    assert why is None, why
    assert [(e["label"], e["route"]) for e in puzzle["entries"]] == [
        ("White knight b1", "b1 c3 b5"), ("White bishop f1", "f1 b5"), ("White pawn e2", "e2 e4 d5"),
        ("Black queen d8", "d8 d5 a5 b5"), ("Black pawn d7", "d7 d5")]
    assert puzzle["entries"][3]["cells"][:2] == [{"x": 3, "y": 0}, {"x": 3, "y": 3}]
    assert puzzle["offGrid"][2]["among"] == ["1-across", "2-across", "3-across"]
    assert puzzle["offGrid"][3]["among"] == ["4-across", "5-across"]
    assert puzzle["figures"] == [{"kind": "lines", "rows": [["", ""]]}] and puzzle["chessGame"] is True
    assert puzzle["blank"][0] == "sss.ssss" and puzzle["blank"][3] == "..s.ssss"
    black = [row.replace("s", "#") for row in puzzle["blank"]]
    assert chess_game.faults(puzzle, black) == [] == chess_game.faults(puzzle, ROWS)
    assert chess_game.faults({**puzzle, "blank": ["." * 8] * 8}, black)


def test_a_grey_square_no_man_reaches():
    puzzle = {**built()[0], "id": "test-1", "dimensions": {"cols": 8, "rows": 8}}
    assert puzzle["blank"][0][:2] == "ss"

    def said(marked, blank=puzzle["blank"]):
        flags = []
        puzzle_integrity.check_extra_cells({**puzzle, "blank": blank, "marked": marked}, flags)
        return [why for _, _, why in flags]

    for shade in (True, "unsure"):
        assert said([{"x": 1, "y": 0, "shaded": shade}]) == []
    refused = ["marked square (1, 0) is not a white square", "the blank cell (1, 0) is marked"]
    for keys in ({}, {"shaded": True, "text": "*"}, {"circle": True}, {"shaded": True, "stroke": "/"}):
        assert said([{"x": 1, "y": 0, **keys}]) == refused, keys
    paper = ["so" + puzzle["blank"][0][2:], *puzzle["blank"][1:]]
    assert said([{"x": 1, "y": 0, "shaded": True}], paper) == refused


def test_a_game_typed_wrong():
    for game, says in ((GAME.replace("Qxd5", "Qxd4"), "no ways"), (GAME.replace("Nc3", "Nd4"), "no ways"), (GAME.replace("Qa5", "Qa5+"), "does not give"),
                       (GAME[:-1] + " c6", "does not print"), (GAME + " c6", "clues for the"), (GAME.replace("3 Nc3", "4 Nc3"), "move 3"),
                       ("1 a4 b5 2 c4 a6 3 x5", "2 ways"), (GAME.replace("Nb5", "0-0"), "not a move")):
        puzzle, why = built(game)
        assert puzzle is None and says in why, (game, why)


def test_the_man_the_preamble_tells_of():
    assert "does not stand" in built(said=SAID.replace("a5", "a6"))[1]


def test_the_last_check_may_go_unprinted():
    assert built(GAME[:-1])[1] is None


def test_a_pinned_man_may_not_move():
    assert "no ways" in built("1 e4 e5 2 d4 Bb4+ 3 Nc3 a6 4 Nd5")[1]


def test_a_page_typed_wrong():
    assert "a board" in built(rows=["." * 7 + "#"] + ROWS[1:])[1]
    assert "a board" in built(edges={**chess_game.EDGES, "left": {"labels": [*"12345678"]}})[1]
    assert "clues for the" in built(lines=LINES[:-1])[1]
    assert "two groups" in built(lines=[{"clue": {"text": "No head"}}, *LINES])[1]


def test_faults():
    puzzle, _ = built()
    for change in (lambda p: p["entries"][0]["cells"].reverse(), lambda p: p["offGrid"][0].pop("among"), lambda p: p.pop("figures"),
                   lambda p: p.pop("chessGame"), lambda p: p.update(preamble="Another puzzle."), lambda p: p["entries"].pop()):
        bad = copy.deepcopy(puzzle)
        change(bad)
        assert len(chess_game.faults(bad, ROWS)) == 1
    assert chess_game.faults({"preamble": "Another puzzle."}, ROWS) == []


if __name__ == "__main__":
    _calls.run(globals())
