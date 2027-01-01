#!/usr/bin/env python3
# Pages whose every word goes round one shape, worked out from a few numbers a reader types (tools/reel_boards.py: Listeners 2376,
# 2830 and 1655), nests read either way (3186), and round pages that are one spiral (2892, 3055) or whose rings a black square
# cuts (3018), and lights round shaded hexagons (3050): a right page is laid, and each wrong row, fill or board is refused.
#
#     python3 tests/test_reel_boards.py
import copy
import os
import sys

import _calls
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import cube
import file_typed_pages
import puzzle_integrity
import reel_boards
import ring_lights
import tiled_pages
import typed_boards

CLOCKWISE = "The word is to be entered clockwise in the four segments abutting the numbered square."
EITHER = "Words are entered running clockwise or anticlockwise about their numbered square, starting anywhere around the ring."
BENT = "Each word is to be entered clockwise, and the letters on either side of each common side of two adjoining cells are the same."
NEST = "The remainder is entered in order in clockwise or anti-clockwise fashion around it, beginning in any of the surrounding spaces."
HEADS = ["Corners (7 letters)", "Edges (8 letters)", "Centre (9 letters)"]
NOT_ROUND = "do not go once round"


def laid(names, preamble, row):
    page = {"clues": {name: {"clue": "A clue", "enum": None} for name in names}, "labels": {}, "preamble": preamble}
    body, why = tiled_pages.tiled_puzzle({"a": page, "b": page}, {"shape": "tiles", **row})
    return body and {"id": "listener-1", "preamble": preamble, **body}, why


def faults(puzzle):
    flags = []
    puzzle_integrity.check_paths(puzzle, flags)
    return [str(f) for f in [*flags, *puzzle_integrity.board_faults(puzzle), *(cube.board_faults(puzzle) if "edgesMatch" in puzzle else [])]]


def take(e, cells, letters):
    e["cells"] = [{"x": x, "y": y} for x, y in cells]
    e["position"], e["solution"] = dict(e["cells"][0]), "".join(letters[at] for at in cells)


def filled(puzzle, turn=1):
    """`puzzle` with a letter in each cell, the same in cells that meet, every word read its `turn`th allowed way; and the letters."""
    puzzle, letters = copy.deepcopy(puzzle), {}
    meets = {tuple(a): tuple(b) for pair in puzzle.get("edgesMatch") or () for a, b in (pair, pair[::-1])}
    for e in puzzle["entries"]:
        for c in e["cells"]:
            at = c["x"], c["y"]
            letters.setdefault(at, letters.get(meets.get(at)) or chr(65 + len(letters) % 26))
    for e in puzzle["entries"]:
        ways = ring_lights.ways([(c["x"], c["y"]) for c in e["cells"]], ring_lights.rule_of(puzzle))
        take(e, ways[turn % len(ways)], letters)
    return puzzle, letters


def refused(puzzle, cells, says=NOT_ROUND):
    """Whether a fill whose first word is entered in `cells` is refused."""
    wrong, letters = filled(puzzle)
    take(wrong["entries"][0], cells, letters)
    return any(says in f for f in faults(wrong))


def test_pinwheels():
    lights = reel_boards.pinwheels([2, 2])[1]
    puzzle, why = laid(lights, CLOCKWISE, {"pinwheels": [2, 2]})
    assert why is None and faults(puzzle) == [], (why, puzzle and faults(puzzle))
    assert {e["length"] for e in puzzle["entries"]} == {5} and puzzle["startHidden"]["way"] == "clockwise"
    for turn in (0, 3, 7):
        assert faults(filled(puzzle, turn)[0]) == []
    *ring, hub = lights["1"]
    assert not refused(puzzle, [*ring, hub]) and not refused(puzzle, [ring[0], hub, *ring[1:]])
    assert refused(puzzle, [*ring[::-1], hub]), "a word entered anticlockwise"
    assert refused(puzzle, [ring[0], ring[2], ring[1], ring[3], hub]), "a word that hops over the square"


def test_wrong_pinwheels_are_held():
    lights = reel_boards.pinwheels([2, 2])[1]
    assert "held" in laid(lights, CLOCKWISE, {"pinwheels": [1, 2]})[1], "rows that do not stand over one another"
    assert "held" in laid(list(lights)[1:], CLOCKWISE, {"pinwheels": [2, 2]})[1], "a clue too few"
    assert "held" in laid(lights, "Enter the words.", {"pinwheels": [2, 2]})[1], "a preamble that says nothing of it"


def test_halved():
    lights = reel_boards.halved([3, 3])[1]
    puzzle, why = laid(lights, EITHER, {"halved": [3, 3], "headings": HEADS})
    assert why is None and faults(puzzle) == [], (why, puzzle and faults(puzzle))
    assert [len(g["lights"]) for g in puzzle["clueGroups"]] == [4, 4, 1]
    assert sorted(e["length"] for e in puzzle["entries"]) == [7] * 4 + [8] * 4 + [9]
    for turn in (0, 5, -1):
        assert faults(filled(puzzle, turn)[0]) == [], "either way round"
    ring = ring_lights.clockwise(lights["1"][:-1], ring_lights.rule_of(puzzle))
    assert refused(puzzle, [ring[0], ring[2], ring[1], *ring[3:], lights["1"][-1]]), "a word that turns back"
    for heads in (HEADS[:2], ["Corners (6 letters)", *HEADS[1:]]):
        assert "headings" in laid(lights, EITHER, {"halved": [3, 3], "headings": heads})[1]


def test_honeycomb():
    _, lights, met = reel_boards.honeycomb([8, 4])
    puzzle, why = laid(lights, BENT, {"honeycomb": [8, 4]})
    assert why is None and faults(puzzle) == [], (why, puzzle and faults(puzzle))
    assert len(puzzle["edgesMatch"]) == len(met) and puzzle["board"]["seam"] == [12.8, 6.4]
    right, _ = filled(puzzle)
    assert faults(right) == [], "a light goes on over the edge of the board"
    wrong = copy.deepcopy(right)
    e = wrong["entries"][0]
    e["solution"] = ("Z" if e["solution"][0] != "Z" else "Y") + e["solution"][1:]
    assert any("over a bar or a thick line" in f for f in faults(wrong)), "two letters either side of a thick line"
    assert refused(puzzle, [(c["x"], c["y"]) for c in right["entries"][0]["cells"]][::-1]), "a word entered anticlockwise"
    wide, flat = copy.deepcopy(puzzle), copy.deepcopy(puzzle)
    wide["board"]["seam"] = [12.8, 9.6]
    del flat["board"]["seam"]
    assert any("`seam`" in f for f in faults(wide)), "a board that is not as deep as it says"
    assert faults(flat), "a board whose edges do not meet"
    assert "held" in laid(lights, BENT, {"honeycomb": [6, 4]})[1], "columns that do not meet"


def test_nests_go_either_way():
    names, row = ["1", "2", "3", "4"], {"net": "crossed", "embedded": True, "size": [5, 5]}
    puzzle, why = laid(names, NEST, row)
    assert why is None and faults(puzzle) == [] and "way" not in puzzle["startHidden"], (why, puzzle and faults(puzzle))
    for turn in (0, 9, -1):
        assert faults(filled(puzzle, turn)[0]) == []
    assert refused(puzzle, [(1, 0), (1, 2), (2, 1), (0, 1), (1, 1)]), "a word that goes across its nest"
    assert "clockwise" in laid(names, "Enter them round it.", row)[1]


#: Three rings of six squares in one line, cut after the square before 5 and the one before 7.
SPIRAL = {"shape": "round", "spiral": True, "rings": [6, 6, 6], "centre": {"deep": 1},
          "numbers": {"0": [1, 2, 3, 4, 5, 6], "1": [4]}, "bars": {"0": [5], "1": [4]}}


def spiral(**changes):
    names = ("1", "1-2", "2", "3", "4", "5", "5-2", "6", "7")
    return typed_boards.round_puzzle({name: ("A clue", None) for name in names}, {**SPIRAL, **changes})


def across(puzzle, number):
    return next(e for e in puzzle["entries"] if (e["number"], e["direction"]) == (number, "across"))


def test_a_spiral_runs_on_into_the_next_ring():
    body, why = spiral()
    assert why is None, why
    assert [(c["x"], c["y"]) for c in across(body, 5)["cells"]] == [(4, 0), (5, 0), (0, 1), (1, 1), (2, 1)]
    puzzle = {"id": "listener-1", "preamble": "", **body}
    assert faults(puzzle) == [], faults(puzzle)
    flat, jump = copy.deepcopy(puzzle), copy.deepcopy(puzzle)
    del flat["board"]["spiral"]
    assert faults(flat), "the same lights on rings that close on themselves"
    across(jump, 5)["cells"][2:] = [{"x": x, "y": 2} for x in range(3)]
    assert faults(jump), "a light that misses a ring"


def test_wrong_spirals_are_held():
    for changes in ({"rings": [6, 6, 3]}, {"black": {"0": [2]}}, {"unclued": [1]}, {"bars": {"0": [1]}}, {"turned": [0, 1, 0]},
                    {"bars": {"0": [5]}}):
        assert spiral(**changes)[0] is None, changes


def test_a_black_square_ends_a_word_round_its_ring():
    assert len(typed_boards.ring_lights("......", 0, list(range(6)), {3})[0]["cells"]) == 5, "a ring without numbers is cut at its bars alone"
    (cut,) = typed_boards.ring_lights("......", 0, list(range(6)), {3}, stops={3})
    assert [c["x"] for c in cut["cells"]] == [3, 4, 5, 0, 1]
    grid = {"rings": [6, 6, 6], "numbers": {"0": [1, 2, 4, 5, 6]}, "black": {"0": [3]}}
    lights, _, why = typed_boards.barred_round(grid, ["......"] * 3, {"shape": "round"}, {0: {3}})
    assert why is None and (lights["3"], lights["3-2"]) == ([3, 0, "across", 5], [3, 0, "down", 3]), (why, lights)
    grid["numbers"] = {"0": [1, 2, 5, 6]}
    assert "no number is printed" in typed_boards.barred_round(grid, ["......"] * 3, {"shape": "round"}, {0: {3}})[2]


def test_a_number_with_a_small_letter():
    assert typed_boards.MARKED_NUMBER.fullmatch("13e")[1] == "13"
    for name in ("13ee", "e13", "13E"):
        assert not typed_boards.MARKED_NUMBER.fullmatch(name), name


def test_a_table_beside_a_paragraph_is_no_difference_between_readers():
    table = {"after": "as below.", "rows": [list("BOXIN"), list("GDAYC")], "boxed": True}
    before, after = "Use a square, as below. BOXIN GDAYC Accents are ignored.", "Use a square, as below. Accents are ignored. B O X I N G D A Y C"
    answers = {"one": {"preamble": before}, "two": {"preamble": after}, "three": {"clues": {}}}
    out = file_typed_pages.untabled_answers(answers, table)
    assert {out[name]["preamble"] for name in ("one", "two")} == {"Use a square, as below. Accents are ignored."}, out
    assert out["three"] is answers["three"] and answers["one"]["preamble"] == before
    other = {"preamble": "Use a square, as below. BOXIN GDAYS"}
    assert file_typed_pages.untabled_answers({"one": other}, table)["one"] is other, "words that are not the table's stay"


def test_a_count_that_ends_in_its_words_stays_in_the_clue():
    for count in ("25: 4 words", "5, two words"):
        assert file_typed_pages.in_the_words(("A familiar pair", count)) == (f"A familiar pair ({count})", None)
    assert file_typed_pages.in_the_words(("A familiar pair", "25")) == ("A familiar pair", "25")


def coded_page(**changed):
    """Two sectors of five lettered squares, two lights to each, and one clue with no number; its second reader typed the
    headings of the lists after the preamble."""
    clues = {"n": {"clue": "Crazed animal in a hurry", "enum": "3;2"}, "s": {"clue": "Stop it going up", "enum": "2;3"},
             "unnumbered-1": {"clue": "Fastens", "enum": "4"}}
    page = {"clues": clues, "labels": {"n": "N: eab cd", "s": "S: da bec"}, "preamble": "Answers go in letter by letter."}
    grid = {"rings": [4, 4, 2], "sectors": ["N", "S"], "coded": ["ab", "cd", "e"], "bars": {"0": [1, 3]},
            "headings": ["HALVES", "RING 2"], "hub": "SUN", **changed}
    return {"one": page, "two": {**page, "preamble": page["preamble"] + " HALVES RING 2"}}, grid


def test_lights_spelled_out_by_the_letters_of_one_sector():
    typed, grid = coded_page()
    body, why = typed_boards.board_puzzle(typed, [grid, grid])
    assert why is None, why
    assert body["lightPaths"] == "listed" and body["preamble"] == "Answers go in letter by letter."
    assert body["squareLabels"] == [["Na", "Nb", "Sa", "Sb"], ["Nc", "Nd", "Sc", "Sd"], ["Ne", "", "Se", ""]]
    assert [(e["route"], e["clue"]["lines"]) for e in body["entries"]] == [("Ne Na Nb", [1]), ("Nc Nd", [1]), ("Sd Sa", [2]), ("Sb Se Sc", [2])]
    assert body["entries"][0]["cells"] == [{"x": 0, "y": 2}, {"x": 0, "y": 0}, {"x": 1, "y": 0}]
    assert [(line.get("heading"), line.get("label"), line.get("answers")) for line in body["offGrid"]] == [
        ("HALVES", "N", 2), (None, "S", 2), ("RING 2", None, None)]
    assert body["bars"][0] == ".r.r" and [len(u["cells"]) for u in body["unclued"]] == [4, 4, 2]


def test_coded_lights_that_do_not_fill_their_sector_are_held():
    for changed, said in (({"coded": ["ab", "cd", "a"]}, "a letter for each square"), ({"sectors": ["N", "E"]}, "sector E"),
                          ({"headings": ["HALVES"]}, "`headings` are two"), ({"wraps": True}, "says nothing of wraps")):
        typed, grid = coded_page(**changed)
        body, why = typed_boards.board_puzzle(typed, [grid, grid])
        assert body is None and said in why, why
    for reader, labels, said in (("one", {"n": "N: eab ca", "s": "S: da bec"}, "sector N one list"), (None, {"n": "N: eab ca", "s": "S: da bec"}, "fill each"),
                                 (None, {"n": "N: ea bcd", "s": "S: da bec"}, "clue N counts")):
        typed, grid = coded_page()
        typed = {name: {**t, "labels": labels} if reader in (None, name) else t for name, t in typed.items()}
        body, why = typed_boards.board_puzzle(typed, [grid, grid])
        assert body is None and said in why, why


def paragraph_page(said=None, **changed):
    """Two groups of three radii over three rings, the outermost with four squares and a word of two round each side."""
    words = ("Groups of three radial entries contain, in no particular order, one unclued member of a set reading inwards and the "
             "jumbled answers to two clues. Ring 1 reads clockwise, ring 2 anticlockwise.")
    clues = {"1": {"clue": "Sit up. Run off", "enum": None}, "2": {"clue": "Eat in. Go by", "enum": None},
             "1-2": {"clue": "Not out", "enum": None}, "2-2": {"clue": "A bird and a fish", "enum": None}}
    page = {"clues": clues, "labels": {}, "preamble": said or words}
    grid = {"rings": [6, 6, 2], "black": {"0": [3, 6]}, "paragraphs": True, "headings": ["RADIALS", "RINGS"], **changed}
    return {"one": page, "two": page}, grid


def test_groups_of_radii_clued_by_the_paragraph():
    typed, grid = paragraph_page()
    body, why = typed_boards.board_puzzle(typed, [grid, grid])
    assert why is None, why
    assert body["blank"] == ["..o..o", "......", "......"]
    rings = [e for e in body["entries"] if e["direction"] == "across"]
    assert [(e["position"]["x"], e["length"], e["chain"]) for e in rings] == [(0, 2, "open"), (3, 2, "open"), (5, 6, "open")]
    assert [c["x"] for c in rings[2]["cells"]] == [5, 4, 3, 2, 1, 0]
    radii = {(e["position"]["x"], e["position"]["y"]): e for e in body["entries"] if e["direction"] == "down"}
    assert sorted(radii) == [(0, 0), (1, 0), (2, 1), (3, 0), (4, 0), (5, 1)] and radii[2, 1]["cells"] == [{"x": 2, "y": 1}, {"x": 0, "y": 2}]
    first = [f"{radii[at]['number']}-down" for at in ((0, 0), (1, 0), (2, 1))]
    assert [(x.get("heading"), x["label"], x.get("answers"), x.get("spare")) for x in body["offGrid"]] == [
        ("RADIALS", "1", 2, 1), (None, "2", 2, 1), ("RINGS", "1", None, None), (None, "2", None, None)]
    assert body["offGrid"][0]["among"] == first and [d["words"] for d in body["drawn"]] == ["1", "2"]
    assert puzzle_integrity.among_faults(body, body["offGrid"]) == [] and puzzle_integrity.no_number_faults(body) == []
    silent = {**body, "preamble": "Solve the clues."}
    assert "the preamble says nothing" in str(puzzle_integrity.among_faults(silent, body["offGrid"]))
    three = [{**body["offGrid"][0], "spare": 2}, *body["offGrid"][1:]]
    assert "not one for each of 3" in str(puzzle_integrity.among_faults(body, three))
    bare = [{k: v for k, v in line.items() if k != "spare"} for line in body["offGrid"]]
    assert "not one for each of 3" in str(puzzle_integrity.among_faults(body, bare))
    lost = {**body, "entries": [*body["entries"], {**body["entries"][-1], "number": 99}]}
    assert "not in one group" in str(puzzle_integrity.no_number_faults(lost))


def test_paragraphs_the_preamble_does_not_explain_are_held():
    ways = "Ring 1 reads clockwise, ring 2 anticlockwise."
    groups = "Groups of three radial entries contain one unclued word and the jumbled answers to two clues."
    for said, changed, why_not in ((ways, {}, "how many radii"), (groups, {}, "which way"), (groups.replace("three", "four") + ways, {}, "how many radii"),
                                   (groups + "Ring 1 reads clockwise, ring 3 anticlockwise.", {}, "paragraphs are not one"),
                                   (None, {"headings": ["RADIALS"]}, "`headings` are two"), (None, {"bars": {"0": [1]}}, "says nothing of bars"),
                                   (None, {"black": {"1": [3]}}, "segment 3 is no radius"), (None, {"black": {"2": [2]}}, "begins at segment 2")):
        typed, grid = paragraph_page(said, **changed)
        body, why = typed_boards.board_puzzle(typed, [grid, grid])
        assert body is None and why_not in why, why


# Two lists of clues: each numbered answer, changed, is a lettered one, which goes round a shaded hexagon whose number may not be printed (Listener 2877).
CHANGED = {"shape": "hex", "lines": [[2, ". . . . ."], [1, ". * . 2 . ."], [2, ". . . . ."]]}
CHANGED_SAYS = ("The answer to each numbered clue must be anagrammatised, and one letter changed, to give another six-letter word which satisfies one of "
                "the lettered clues. This second word is to be entered in the diagram at the position given by the number of the first clue. Running "
                "clockwise around the outside of the diagram will appear an appropriate quotation.")
CHANGED_CLUES = {name: ("A clue", None) for name in ("1", "2", "a", "b")}


def test_lettered_answers_round_numbers():
    body, why = typed_boards.six_sided_puzzle(CHANGED_CLUES, CHANGED, CHANGED_SAYS)
    assert why is None, why
    assert [(e["number"], e.get("unnumbered")) for e in body["entries"]] == [(2, None), (3, True)]
    page = {**body, "preamble": CHANGED_SAYS}
    assert ring_lights.lettered_faults(page) == [] and ring_lights.outside_faults(page)
    assert ring_lights.outside_faults(ring_lights.with_outside(page, page)) == []
    assert puzzle_integrity.NOT_ENTERED.search(CHANGED_SAYS) and puzzle_integrity.no_number_faults(page) == []
    lines = page["offGrid"]
    assert "notEntered" in ring_lights.lettered_faults({**page, "offGrid": [{**lines[0], "notEntered": False}, *lines[1:]]})[0]
    assert "lettered ones" in ring_lights.lettered_faults({**page, "offGrid": lines[:-1]})[0]
    for clues, grid, why_not in (({k: v for k, v in CHANGED_CLUES.items() if k != "b"}, CHANGED, "lettered ones"),
                                 ({**CHANGED_CLUES, "a": ("A clue", "7")}, CHANGED, "do not go round"),
                                 (CHANGED_CLUES, {**CHANGED, "lines": [[2, ". . . . ."], [1, ". * . 9 . ."], [2, ". . . . ."]]}, "not each one clue's")):
        body, why = typed_boards.six_sided_puzzle(clues, grid, CHANGED_SAYS)
        assert body is None and why_not in why, why


# Lights round shaded hexagons: one numbered with its start drawn, one with no number that a thick side cuts, and one with none (Listener 3050).
SHADED = {"shape": "hex", "lines": [[2, ". . . . . ."], [1, ". 2 . * . * ."], [2, ". . . . . ."]], "bars": [[1, 3, 0, 2]], "shortRings": True,
          "starts": {"2": [2, 1, "anticlockwise"]}}
SHADED_CLUES = {"1": ("First", "7"), "2": ("Second", "6"), "3": ("Third", "5")}
START_SHOWN = "The starting cell and direction of entry is indicated for this light."


def shaded_page():
    body, why = typed_boards.six_sided_puzzle(SHADED_CLUES, SHADED)
    assert why is None, why
    return {"id": "listener-1", **body, "preamble": START_SHOWN}


def shaded_page_faults(puzzle):
    return [*ring_lights.spell_faults(puzzle), *puzzle_integrity.no_number_faults(puzzle),
            *(why for e in puzzle["entries"] for why in ring_lights.light_faults(puzzle, e, None if e.get("unnumbered") else str(e["number"])))]


def test_lights_round_shaded_hexagons_are_laid():
    body = shaded_page()
    paths = {ring_lights.entry_id(e): ring_lights.groups.cells(e) for e in body["entries"]}
    assert paths == {"2-across": [(1, 2), (2, 1), (2, 0), (1, 0), (0, 1), (0, 2)], "3-across": [(4, 0), (4, 1), (3, 2), (2, 2), (2, 1)],
                     "4-across": [(5, 0), (6, 0), (6, 1), (5, 2), (4, 2), (4, 1)]}, paths
    assert body["startHidden"] == {"squares": "light", "told": ["2-across"], "open": ["3-across"]}, body["startHidden"]
    assert [(line["label"], line["among"]) for line in body["offGrid"]] == [("1", ["4-across"]), ("3", ["3-across"])], body["offGrid"]
    rule = ring_lights.rule_of(body)
    assert [len(ring_lights.ways(cells, ring_lights.rule_for(rule, eid))) for eid, cells in paths.items()] == [1, 2, 12]
    assert shaded_page_faults(body) == [], shaded_page_faults(body)
    assert ring_lights.ringed(body) == {(1, 1), (3, 1), (5, 1)}, ring_lights.ringed(body)


def test_a_light_that_does_not_close_is_read_from_either_end():
    body = shaded_page()
    cut = body["entries"][1]
    along = ring_lights.groups.cells(cut)
    ring_lights.set_cells(cut, along[::-1])
    assert "from one of its ends" in str(shaded_page_faults(body))
    cut["solution"] = "ABCDE"
    assert shaded_page_faults(body) == [] and ring_lights.unlaid(body, cut) == along, shaded_page_faults(body)


def test_what_a_page_says_of_its_starts_is_held_to():
    body = shaded_page()
    for rule, preamble, says in ((body["startHidden"], "Go round.", "startHidden.told"),
                                 ({"squares": "light", "told": ["2-across"], "open": ["4-across"]}, START_SHOWN, "startHidden.open"),
                                 ({"squares": "light", "told": ["2-across"], "open": []}, START_SHOWN, "startHidden.open"),
                                 ({**body["startHidden"], "way": "clockwise"}, START_SHOWN, "startHidden.open")):
        found = ring_lights.spell_faults({**body, "startHidden": rule, "preamble": preamble})
        assert says in str(found), (rule, found)


def test_shaded_hexagons_that_do_not_fit_their_clues_are_held():
    for clues, grid, says in (({**SHADED_CLUES, "3": ("Third", "6")}, SHADED, "do not fill"),
                              ({"1": SHADED_CLUES["1"], "3": SHADED_CLUES["3"]}, SHADED, "no clue is typed"),
                              ({**SHADED_CLUES, "2": ("Second", "5")}, SHADED, "not as long"),
                              (SHADED_CLUES, {**SHADED, "starts": {"2": [0, 5, "clockwise"]}}, "does not begin"),
                              (SHADED_CLUES, {**SHADED, "shortRings": False}, "do not fill")):
        body, why = typed_boards.six_sided_puzzle(clues, grid)
        assert body is None and says in why, why


QUOTED = "When completed, an appropriate quotation plus its author's name will appear around the outside of the diagram."


def test_the_edge_of_a_board_of_hexagons_is_walked_clockwise():
    seven = {(1, 0), (2, 0), (0, 1), (1, 1), (2, 1), (0, 2), (1, 2)}
    assert ring_lights.outline(seven) == [(1, 0), (2, 0), (2, 1), (1, 2), (0, 2), (0, 1)], ring_lights.outline(seven)
    assert ring_lights.outline(seven - {(1, 1)}) == ring_lights.outline(seven)   # a hole is no part of the outside
    for none in (set(), {(0, 0), (1, 0), (2, 0)}, seven | {(6, 6)}, seven | {(3, 1), (4, 1)}):
        assert ring_lights.outline(none) is None, none


def test_a_quotation_round_the_outside_is_an_unclued_light():
    body = shaded_page()
    page = {**body, "preamble": f"{START_SHOWN} {QUOTED}"}
    assert ring_lights.outside_faults(body) == [] and "no unclued light is that edge" in str(ring_lights.outside_faults(page))
    laid = {**page, **ring_lights.with_outside(page, body), "preamble": page["preamble"]}
    edge = ring_lights.groups.cells(laid["unclued"][0])
    assert len(edge) == 14 and edge[:3] == [(1, 0), (2, 0), (3, 0)] and ring_lights.outside_faults(laid) == [], edge
    for wrong in (edge[1:], edge[::-1], edge[1:] + edge[:1]):
        page["unclued"] = [{"cells": [{"x": x, "y": y} for x, y in wrong]}]
        assert ring_lights.outside_faults(page), wrong


if __name__ == "__main__":
    _calls.run(globals())
