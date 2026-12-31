"""A page whose every numbered clue is two, for two lights a half-turn apart (tools/paired_pages.py, on the shape of Listener 3197),
and the lettered clues whose answers go in squares that make no light (tools/line_squares.py)."""
import copy

import _calls
import _path  # puts tools/ on sys.path
import file_gale_listener as fgl
import line_squares
import paired_pages
import puzzle_integrity
import puzzle_schema
import settled_grid

ROWS = ["...", "...", "bbb", "bbb", "...", "...", "..."]
NUMBERS = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4, (2, 0): 5, (4, 0): 6, (4, 1): 7, (4, 2): 8, (5, 0): 9, (6, 0): 10}
PREAMBLE = ("Each numbered clue is really two clues side by side to the two answers for the spaces symmetrically opposite each other. "
            "Either answer may be clued first. The lettered clues are all of three letters, and are to be entered in jumbled form vertically in "
            "the three consecutive squares of which the appropriate lettered square is the central one.")
PAIRS = {"1-across": 10, "4-across": 9, "5-across": 6, "1-down": 8, "2-down": 7, "3-down": 6}
CLUES = {key: {"text": f"({key.split('-')[0]}, {other}) A thing and thing {key}", "enumeration": "3;3"} for key, other in PAIRS.items()}
LETTERED = [{**({} if k else {"heading": "LETTERED CLUES (3)"}), "label": c, "clue": {"text": f"The {c} word"}} for k, c in enumerate("ABC")]
MARKED = [{"x": x, "y": 3, "text": c} for x, c in enumerate("ABC")]


def filed(clues=CLUES, preamble=PREAMBLE, loose=LETTERED, marked=MARKED, numbers=NUMBERS):
    laid = {"id": "listener-9999", "number": 9999, "name": "Made up", "date": "2000-01-01", "source": {"url": "u"}, "clues": {}}
    puzzle, why = paired_pages.puzzle_of(fgl.build(laid, ROWS), copy.deepcopy(clues), ROWS, copy.deepcopy(loose), numbers, preamble, marked)
    return puzzle and {**puzzle, "marked": copy.deepcopy(marked)}, why


def test_each_double_clue_is_a_line_for_two_lights_in_either_order():
    p, why = filed()
    assert why is None, why
    assert [(i["label"], i["among"], i["answers"]) for i in p["offGrid"][:6]] == [
        (f"{k.split('-')[0]}, {n}", [k, f"{n}-{k.split('-')[1]}"], 2) for k, n in PAIRS.items()]
    assert p["offGrid"][0]["clue"] == {"text": "A thing and thing 1-across", "enumeration": "3;3"}
    read = {k: {"text": c["text"].split(") ")[1], "enumeration": "3;3", "group": [k, f"{PAIRS[k]}-{k.split('-')[1]}"]} for k, c in CLUES.items()}
    assert filed(clues=read)[0] == p, "the label read off as the clue's group files the same"
    assert len(p["entries"]) == 12 and all(e["clue"] == {"lines": []} for e in p["entries"])
    assert p["unclued"] == [{"cells": [{"x": x, "y": 3} for x in range(3)]}]
    assert p["offGrid"][7]["cells"] == [{"x": 1, "y": y} for y in (2, 3, 4)] and p["offGrid"][7]["jumbled"] is True
    assert puzzle_integrity.loose_faults(p) == []
    assert not [why for why in puzzle_schema.validate(puzzle_schema.order(p)) if "offGrid" in str(why)]


def test_what_the_page_does_not_say_holds_it():
    for why, said in (("either order", {"preamble": PREAMBLE.replace("Either answer may be clued first. ", "")}),
                      ("counts [3, 4]", {"clues": {**CLUES, "1-across": {**CLUES["1-across"], "enumeration": "3;4"}}}),
                      ("not opposite", {"clues": {**CLUES, "1-across": {**CLUES["1-across"], "text": "(1, 9) A thing"}}}),
                      ("no clue names", {"clues": {k: c for k, c in CLUES.items() if k != "3-down"}}),
                      ("lettered clues AB", {"loose": LETTERED[:2]}),
                      ("in which squares", {"preamble": PREAMBLE.replace("vertically", "somewhere")})):
        p, held = filed(**said)
        assert p is None and why in held, (why, held)


def test_a_lines_own_squares_are_held_to_its_letter_and_count():
    p, _ = filed()
    letters = {(x, y): "CAT"[y - 2] for x in range(3) for y in (2, 3, 4)}
    white = {(x, y) for x in range(3) for y in range(7)}

    def faults(**change):
        items = copy.deepcopy(p["offGrid"])
        items[6].update(change)
        return line_squares.faults(p, items, white, letters)
    assert faults() == [] and faults(solution="ACT") == []
    down = [{"x": 0, "y": y} for y in range(7)]
    assert "hold CAT" in faults(solution="DOG")[0] and "middle" in faults(cells=down[3:6])[0]
    assert "one run" in faults(cells=[down[2], down[4], down[3]])[0] and "beside among" in faults(among=["1-across", "2-down"])[0]
    assert "middle" in faults(label="B")[0] and "no white square" in faults(cells=[{"x": 0, "y": y} for y in (6, 7, 8)])[0]


def test_the_settled_grid_holds_each_half_to_its_own_light():
    lights = settled_grid.lights_named(ROWS, NUMBERS, {(3, 0, "across")}, set(CLUES))
    typed = {k: (c["text"], c["enumeration"]) for k, c in CLUES.items()}
    assert set(paired_pages.unfolded(typed, lights)) == set(lights) - {"r4c1-across"}
    typed["1-across"] = (typed["1-across"][0], "3;4")
    assert paired_pages.unfolded(typed, lights)["1-across"][1] == "3;4", "a count that fits neither light stays, and is refused"


if __name__ == "__main__":
    _calls.run(globals())
