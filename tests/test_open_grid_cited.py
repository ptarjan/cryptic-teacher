#!/usr/bin/env python3
"""An `openGrid` page whose clues print the square of each letter of their answers (`cited`): a made-up 4x3 page, and one
change breaks each check."""
import copy

import _path  # puts tools/ on sys.path
import file_typed_pages as typed
import full_squares
import groups
import open_grid

SAID = "In the clues, a square is denoted by two letters: its column's, then its row's."


def page():
    """Two lines, sharing the square AX. The last row's squares are named by no clue."""
    def row(n, split):      # a row as a fill files it: its letters, and what each square holds
        return {"number": n, "direction": "across", "position": {"x": 0, "y": n - 1}, "length": 4, "clue": {"lines": []},
                "solution": split.replace("/", ""), "split": split}

    def line(label, text, count, answer):
        return {"label": label, "clue": {"text": text, "enumeration": count}, "solution": answer}
    entries = [row(n, split) for n, split in ((1, "C/A//T"), (2, "/W//"), (3, "///"))]
    return {"preamble": SAID, "lightPaths": "line", "looseClues": True, "openGrid": {"way": "cited"},
            "squareLabels": [[""] * 4 for _ in range(3)], "dimensions": {"cols": 4, "rows": 3},
            "edgeLabels": {"top": {"labels": list("ABCD")}, "right": {"labels": list("XYZ")}},
            "offGrid": [line("1", "Pet. AX, BX, DX", "3", "CAT"), line("2", "AX, BY; Farm animal", "2", "CW")], "entries": entries}


def solved():
    p = page()
    for item in p["offGrid"]:
        item["path"] = open_grid.cited_path(p, item)
    return p


def faults(change):
    p = solved()
    change(p)
    return " | ".join(open_grid.faults(p))


def test_the_printed_references_are_the_squares_and_the_page_may_leave_others_empty():
    p = solved()
    assert [item["path"] for item in p["offGrid"]] == ["0,0 1,0 3,0", "0,0 1,1"]
    assert open_grid.faults(p) == []
    assert full_squares.fill_finds(p)
    assert open_grid.cited_path(p, {"clue": {"text": "0303, 0100. Aim"}}) is None       # three columns along is the last; there is no fourth row
    assert open_grid.printed_refs({"clue": {"text": "An OK word, TV set"}}) == []


def test_a_list_parted_by_full_stops_may_stand_in_brackets():
    for text in ("AY. FN. FP.", "Pipe. (AY. FN. FP.)"):     # Listener 1410
        assert open_grid.printed_refs({"clue": {"text": text}}) == ["AY", "FN", "FP"]
    assert open_grid.CITES_SAID.search("(Each word is clued by its individual letters, e.g., GT would mean the centre square.)")


def test_a_short_word_after_the_list_is_none_of_its_squares():
    """Listener 1522: the clue's own first word may be a capital and a small letter, as no reference before it is."""
    for text in ("LS, LX, EX. It's an extra", "LS, LX, EX. We hear of it", "LS, LX, EX. Isle"):
        assert open_grid.printed_refs({"clue": {"text": text}}) == ["LS", "LX", "EX"], text
    assert open_grid.printed_refs({"clue": {"text": "An extra (LS, LX, EX)"}}) == ["LS", "LX", "EX"]
    assert open_grid.printed_refs({"clue": {"text": "0413, 0510. 12 of them"}}) == ["0413", "0510"]


ENDS_SAID = ("Each square is identified by a reference number of two digits, the first denoting the line and the second the column in which it "
             "occurs. They are clued by the reference numbers of the squares containing respectively their first and last digits.")


def ends_page():
    """3 from the end of row 1 back to its start, one square, and one aslant upwards."""
    p = page()
    p.update(preamble=ENDS_SAID, openGrid={"way": "cited", "firstLast": True})
    del p["edgeLabels"]
    rows = ("C/A/T/S", "/W/E/", "O///")
    for e, split in zip(p["entries"], rows):
        e.update(solution=split.replace("/", ""), split=split)
    p["offGrid"] = [{"label": n, "clue": {"text": text, "enumeration": count}, "solution": answer}
                    for n, text, count, answer in (("A", "14,11", "4", "STAC"), ("B", "=\u221a(X-A\u00b2) 13,13", "1", "T"), ("C", "31, 13", "3", "OWT"))]
    for item in p["offGrid"]:
        item["path"] = open_grid.cited_path(p, item)
    return p


def test_a_clue_may_name_its_first_and_last_squares_alone():
    """Listener 1049: "17,15" is row 1 from column 7 to column 5."""
    p = ends_page()
    assert [item["path"] for item in p["offGrid"]] == ["3,0 2,0 1,0 0,0", "2,0", "0,2 1,1 2,0"]
    assert open_grid.cited_page_faults(p) == [] and open_grid.faults(p) == [], open_grid.faults(p)
    for text in ("14,21", "15,11", "41,11", "Pet", "14"):        # not in line, two off the grid, and no two squares
        assert open_grid.cited_path(p, {"clue": {"text": text}}) is None, text


def test_first_and_last_squares_are_held_to_the_page():
    for change, says in ((lambda p: p.update(preamble=SAID), "`firstLast` is of a preamble"),
                         (lambda p: p.update(preamble=ENDS_SAID.replace("the line and", "the column and")), "`firstLast` is of a preamble"),
                         (lambda p: p["offGrid"][0]["clue"].update(enumeration="3"), "lists 4 squares and counts 3"),
                         (lambda p: p["offGrid"][0]["clue"].update(text="14,21"), "no two squares in a straight line"),
                         (lambda p: p["offGrid"][0].update(path="0,0 1,0 2,0 3,0"), "are not in the squares its clue prints"),
                         (lambda p: p["offGrid"][0].update(solution="STAR"), "the grid does not hold letters [4]"),
                         (lambda p: p.update(openGrid=True), "with `firstLast`")):
        p = ends_page()
        change(p)
        assert says in " | ".join(open_grid.faults(p) + open_grid.cited_page_faults(p)), (says, open_grid.faults(p))


def test_the_rows_may_have_small_letters():
    """Listener 1586: "Gb" is column G and row b."""
    p = page()
    p["preamble"] = ("It is achieved by entering the individual letters of each light in accordance with the biliteral indication "
                     "and the direction of the arrows.")
    p["edgeLabels"]["right"]["labels"] = list("xyz")
    for item, text in zip(p["offGrid"], ("Pet (Ax, Bx, Dx)", "Farm animal (Ax, By)")):
        item["clue"]["text"] = text
    assert open_grid.cited_page_faults(p) == [] and open_grid.cited_path(p, p["offGrid"][0]) == "0,0 1,0 3,0"


def test_a_letter_must_stand_where_its_reference_says():
    assert "not in the squares its clue prints" in faults(lambda p: p["offGrid"][0].update(path="0,0 1,0 2,0"))
    assert "does not hold letters [3]" in faults(lambda p: p["offGrid"][0].update(solution="CAB"))
    assert "for 2 letters" in faults(lambda p: p["offGrid"][0].update(solution="CA"))
    assert "prints Q at 3,0" in faults(lambda p: p.update(marked=[{"x": 3, "y": 0, "text": "Q"}]))


def test_a_misprinted_reference_leaves_one_square_to_the_path_which_keeps_the_half_that_names_one():
    def misprint(p, path):
        p["offGrid"][0]["clue"]["text"] = "Pet. AX, BX, DA"     # column D, no row A
        assert open_grid.cited_path(p, p["offGrid"][0]) is None
        p["offGrid"][0]["path"] = path
        return open_grid.faults(p)
    assert misprint(solved(), "0,0 1,0 3,0") == []
    assert "not in the squares" in " | ".join(misprint(solved(), "0,0 1,0 2,0"))


def test_a_printed_solution_gives_each_line_the_letters_of_its_squares():
    """Listeners 1495, 1522, 1653: the grid alone, with no list of answers."""
    held = {(0, 0): "C", (1, 0): "A", (2, 0): "", (3, 0): "T", (0, 1): "", (1, 1): "W", (2, 1): "", (3, 1): ""}
    p = page()
    assert open_grid.cited_answers(p, held) == ({"1-offgrid": ("CAT", "0,0 1,0 3,0"), "2-offgrid": ("CW", "0,0 1,1")}, None)
    assert "names every square" in open_grid.cited_answers(p, held, {"1-offgrid": "CAT"})[1]
    assert "not one letter each" in open_grid.cited_answers(p, {**held, (1, 1): ""})[1]
    assert "names no clue line" in open_grid.cited_answers(p, held, {"9-offgrid": "CAT"})[1]
    p["offGrid"][0]["clue"]["text"] = "Pet. AX, BX, DA"     # column D, no row A
    assert "--lines must give its answer" in open_grid.cited_answers(p, held)[1]
    assert open_grid.cited_answers(p, held, {"1-offgrid": "CAT"})[0]["1-offgrid"] == ("CAT", "0,0 1,0 3,0")
    assert "0 squares hold the B" in open_grid.cited_answers(p, held, {"1-offgrid": "CAB"})[1]
    assert "2 squares hold the T" in open_grid.cited_answers(p, {**held, (3, 1): "T"}, {"1-offgrid": "CAT"})[1]
    assert "not COT" in open_grid.cited_answers(p, held, {"1-offgrid": "COT"})[1]


def test_figures_may_count_the_rows_from_the_foot_and_the_unlisted_squares_are_black():
    """Listener 1539, a map of a made-up suburb."""
    p = page()
    p["preamble"] = "Answers to clues are to be entered in squares listed; squares not listed are to be blacked in."
    p["openGrid"]["northing"] = True
    for item, text in zip(p["offGrid"], ("0002, 0102, 0302 Pet", "0002, 0101 Farm animal")):
        item["clue"]["text"] = text
    assert open_grid.cited_page_faults(p) == [] and open_grid.faults(p | {"offGrid": [
        {**item, "path": open_grid.cited_path(p, item)} for item in p["offGrid"]]}) == []
    assert open_grid.cited_path(p, p["offGrid"][0]) == "0,0 1,0 3,0"
    assert open_grid.blacked(p) == {(x, y) for x in range(4) for y in range(3)} - {(0, 0), (1, 0), (3, 0), (1, 1)}
    assert open_grid.blacked({**p, "preamble": SAID}) == set()
    p["offGrid"][0]["clue"]["text"] = "AX, BX, DX Pet"
    assert "of references in figures" in open_grid.cited_page_faults(p)[0]


def test_the_page_must_say_so_and_one_that_does_must_be_filed_so():
    assert "does not say that the clues name the squares" in faults(lambda p: p.update(preamble="Answers go in any way."))
    assert "lists 3 squares and counts 4" in faults(lambda p: p["offGrid"][0]["clue"].update(enumeration="4"))
    assert "prints no list of squares" in faults(lambda p: p["offGrid"][0]["clue"].update(text="Pet"))
    assert "the way is `cited`" in faults(lambda p: p.update(openGrid={"way": "either"}))


def test_where_the_preamble_blacks_in_the_unlisted_squares_they_hold_nothing():
    black = "Answers to clues are to be entered in squares listed; squares not listed are to be blacked in."

    def filled(p):
        p["preamble"] = black
        p["entries"][2].update(solution="E", split="E///")
    assert "has them blacked in" in faults(filled)
    assert faults(lambda p: p.update(preamble=black)) == ""
    assert faults(lambda p: p["entries"][2].update(solution="E", split="E///")) == ""


def test_a_diagram_with_no_number_is_filed_only_where_every_line_names_its_squares():
    lines = [{key: v for key, v in line.items() if key != "solution"} for line in page()["offGrid"]]
    body, why = typed.open_puzzle(["...."] * 3, {}, {}, SAID, ("a square is denoted by two letters", "cited"), [lines, lines])
    assert why is None and [line["label"] for line in body["offGrid"]] == ["1", "2"]
    p = {**page(), **body}
    assert open_grid.cited_page_faults(p) == []
    p["offGrid"] = [p["offGrid"][0], {**p["offGrid"][1], "clue": {"text": "Farm animal", "enumeration": "2"}}]
    assert "prints no list of squares" in open_grid.cited_page_faults(p)[0]
    assert "not one printed number" in typed.open_puzzle(
        ["...."] * 3, {(0, 0): 1}, {}, SAID, ("a square is denoted by two letters", "cited"), [lines, lines])[1]


def test_an_unsolved_page_owes_no_letters():
    p = page()
    for row in (*p["entries"], *(item for _, item in groups.off_grid(p))):
        row.pop("solution")
    assert open_grid.faults(copy.deepcopy(p)) == []


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
