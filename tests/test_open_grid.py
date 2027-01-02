#!/usr/bin/env python3
"""A grid whose answers run a way the solver finds (`openGrid`), and a chain whose words' squares the page leaves open: the
made-up 4x4 page files, and one change breaks each check."""
import copy
import json
import random
from collections import Counter

import _path  # puts tools/ on sys.path
import apply_annotations
import apply_solution
import built_grid
import file_typed_pages as typed
import full_squares
import groups
import open_grid
import place_lines
import provenance
import puzzle_integrity
import puzzle_io
import puzzle_paths
import puzzle_schema
import puzzle_tags
import solve_packet
import typed_boards

ROWS = ["....", ".r#.", "....", "...."]
LETTERS = ["TARC", "OP.E", "DINS", "GEMS"]


def page():
    clues = {"1": ("Vehicle, from its end", "4"), "2-down": ("Creature", None), "2-down-2": ("Fool", None)}
    numbers = {(0, 3): 1, (2, 0): 2}
    body, why = typed.open_puzzle(ROWS, numbers, clues, "Lights may run any way.", ("may run any way", "straight"))
    assert why is None
    return {"dimensions": {"cols": 4, "rows": 4}, **body}


def solved():
    p = page()
    for e in p["entries"]:
        x, y = e["position"]["x"], e["position"]["y"]
        e["solution"] = LETTERS[y][x:x + e["length"]]
    for item, answer in zip(p["offGrid"], ("CRAT", "DOTG", "DINS")):
        item["solution"] = answer
    return p


def test_the_rows_are_the_entries_and_the_clues_keep_their_names():
    p = page()
    assert [(e["position"]["y"], e["position"]["x"], e["length"]) for e in p["entries"]] == [
        (0, 0, 4), (1, 0, 2), (1, 3, 1), (2, 0, 4), (3, 0, 4)]
    assert [(i.get("heading"), i["label"]) for i in p["offGrid"]] == [(None, "1"), ("Down", "2"), (None, "2")]
    assert open_grid.faults(p) == [] == open_grid.faults(solved())


def test_the_packet_shows_where_the_page_prints_its_numbers_and_its_bars():
    p = {**page(), "id": "made-1", "name": "Made up"}
    said = solve_packet.packet(p)
    plan = said.split("THE GRID AS PRINTED")[1].splitlines()[1:11]
    assert plan == [
        "       0   1   2   3",
        "     +---+---+---+---+",
        "   0 | .   .   .   1 |",
        "     +   +   +   +   +",
        "   1 | .   . | #   . |",
        "     +   +   +   +   +",
        "   2 | 2   .   .   . |",
        "     +   +   +   +   +",
        "   3 | .   .   .   . |",
        "     +---+---+---+---+"]
    assert "BARS RIGHT OF these squares (column,row from 0): 1,1\n" in said and "BARS UNDER" not in said
    p["bars"] = [".r..", "....", "+...", "...."]
    said = solve_packet.packet(p)
    assert "   2 | 2 | .   .   . |\n     +---+   +   +   +\n" in said
    assert "BARS RIGHT OF these squares (column,row from 0): 1,0 0,2\n" in said and "BARS UNDER these squares (column,row from 0): 0,2\n" in said
    assert "PRINTED IN" not in "\n".join(solve_packet.number_lines({**p, "squareLabels": [[""] * 4] * 4}))


def test_the_packet_says_that_lights_are_traced_from_their_numbers_and_that_its_rows_are_no_lights():
    p = {**page(), "id": "made-1", "name": "Made up", "openGrid": {"way": "touching"}}
    p["bars"] = ["....", "..b.", "....", "...."]
    said = solve_packet.packet(p)
    assert "THE LIGHTS ARE TRACED" in said and "the bars drawn there" in said and "no reason to withdraw" in said
    assert "you may give every line's \"path\"" in said and "tools/place_lines.py made-1" in said
    assert "2-across  2A (2) [squares 0,1 to 1,1: a row of the grid, no light of its own]" in said and "one of the lines above" not in said
    del p["bars"]
    plan = solve_packet.packet(p).split("PRINTED IN THE SQUARES")[1].splitlines()[1:6]
    assert [row.split() for row in plan] == [["0", "1", "2", "3"], ["0:", *"...1"], ["1:", *"..#."], ["2:", *"2..."], ["3:", *"...."]]
    # a page that prints no number has nothing to trace from
    assert "TRACED" not in solve_packet.packet({**p, "openGrid": {"way": "either"}, "squareLabels": [[""] * 4] * 4})


MAZE = ["CAT", "OXE", "DEN"]


def maze():
    """Three squares by three, a wall right of the middle one: CATEN winds round it, and COD goes down the side."""
    names = [["1", "", ""], ["", "", ""], ["", "2", ""]]
    line = lambda name, count: {"label": name, "clue": {"text": "Any", "enumeration": count}}
    return {"id": "made-3", "dimensions": {"cols": 3, "rows": 3}, "lightPaths": "line", "openGrid": {"way": "touching"}, "looseClues": True,
            "squareLabels": names, "bars": ["...", ".r.", "..."], "entries": open_grid.row_entries(["...", "...", "..."]),
            "offGrid": [line("1a", "5"), line("1b", "3"), line("2", "4")], "solutions": {"origin": "unsolved"}}


TRACES = {"1-offgrid": ("CATEN", "0,0 1,0 2,0 2,1 2,2"), "2-offgrid": ("COD", "0,0 0,1 0,2"), "3-offgrid": ("EXOD", "1,2 1,1 0,1 0,2")}


def traces(**other):
    return {cid: {"answer": word, "definition": "Any", "path": path} for cid, (word, path) in {**TRACES, **{
        f"{name[1:]}-offgrid": said for name, said in other.items()}}.items()}


def test_a_fill_of_traced_paths_alone_gives_the_rows():
    fill, why = apply_solution.trace_rows(maze(), traces())
    assert why == [] and [fill[f"{k}-across"] for k in (1, 2, 3)] == MAZE and fill["1-offgrid"]["answer"] == "CATEN"
    p = maze()
    p["bars"] = ["...", "...", "..."]
    assert apply_solution.loose_fill(p, fill)[1] == [] and not any("path" in item for item in p["offGrid"])
    # a fill with rows of its own is left alone, and so is one of a grid of ordinary lights
    rows = {**traces(), "1-across": "CAT"}
    assert apply_solution.trace_rows(maze(), rows) == (rows, [])
    plain = {"entries": [], "id": "x"}
    assert apply_solution.trace_rows(plain, rows) == (rows, [])


def test_a_traced_path_is_held_to_the_page_and_to_the_other_paths():
    def why(p=None, **other):
        fill = traces(**other)
        got, said = apply_solution.trace_rows(p or maze(), fill)
        assert got is fill
        return " / ".join(said)
    assert "through a bar or aslant" in why(_3=("EXEN", "1,2 1,1 2,1 2,2"))
    assert "through a bar or aslant" in why(_3=("EO", "1,2 0,1"))
    assert "do not touch" in why(_2=("CD", "0,0 0,2"))
    assert "uses a square twice" in why(_2=("COC", "0,0 0,1 0,0"))
    assert "does not start at its number, 0,0" in why(_2=("OD", "0,1 0,2"))
    assert "2 squares for 3 letters" in why(_2=("COD", "0,0 0,1"))
    assert "leaves the grid at 0,3" in why(_2=("CODE", "0,0 0,1 0,2 0,3"))
    assert "is not squares as column,row" in why(_2=("COD", "a1 a2 a3"))
    assert "puts B at 0,1, where 2-offgrid [1b] has O" in why(_3=("EXBD", "1,2 1,1 0,1 0,2"))
    assert "no line runs through these squares (column,row): 1,1" in why(_3=("ED", "1,2 0,2"))
    p = traces()
    del p["2-offgrid"]["path"]
    assert "2-offgrid [1b]: no path" in apply_solution.trace_rows(maze(), p)[1][0]
    # a page whose rows a path does not give
    assert "give each row's letters" in why({**maze(), "openGrid": {"way": "snooker"}})


def test_a_page_of_two_ways_may_leave_open_which_a_line_goes():
    letters = {(x, y): ch for y, row in enumerate(("TAC", "ABS", "CXD")) for x, ch in enumerate(row)}
    goes = lambda word, start: open_grid.reads(letters, (3, 3), start, word, "own")
    assert goes("CAT", (0, 2)) and goes("CBC", (0, 2)) and goes("TAS", (0, 0)) and goes("CABS", (2, 0))
    assert not goes("DBA", (2, 2)) and not goes("CXB", (0, 2))     # up with a bend; along, and then up
    p, why = typed.open_puzzle(["...", "...", "..."], {(2, 0): 1, (0, 0): 2}, {"1": ("Pet", "3"), "2": ("Try", "3")},
                               "Snakes go in any direction except upwards.", ("in any direction except upwards", "own"))
    p = {"id": "made-4", "dimensions": {"cols": 3, "rows": 3}, **p}
    assert why is None and open_grid.faults(p) == [] and not any("way" in item for item in p["offGrid"])
    assert "which the list does not say" in " ".join(solve_packet.line_lines(p))
    p["offGrid"][0]["way"] = "up"
    assert "or none has" in open_grid.faults(p)[0]
    p["offGrid"][1]["way"] = "down"
    assert open_grid.faults(p) == [] and "which the list does not say" not in " ".join(solve_packet.line_lines(p))


def test_the_paths_of_a_bending_line_are_listed_up_to_a_limit():
    nine = {(x, y) for x in range(3) for y in range(3)}
    assert open_grid.bent_runs("touching", (0, 0), 2, nine) == [[(0, 0), (1, 1)], [(0, 0), (0, 1)], [(0, 0), (1, 0)]]
    assert open_grid.bent_runs("touching", (0, 0), 2, nine, ["r..", "...", "..."]) == [[(0, 0), (0, 1)]]
    assert open_grid.bent_runs("own", (1, 1), 2, nine, end=(0, 0)) == [[(1, 1), (0, 0)]]
    assert len(open_grid.bent_runs("own", (1, 1), 1, nine)) == 1
    wide = {(x, y) for x in range(12) for y in range(12)}
    assert open_grid.bent_runs("touching", (5, 5), 9, wide) is None
    assert len(open_grid.bent_runs("touching", (5, 5), 9, wide, fits=lambda k, sq: sq == (5 + min(k, 6), 5) or k > 6 and sq == (11, k - 1))) == 1


def test_a_line_reads_from_its_number_the_way_the_page_says():
    p = solved()
    p["offGrid"][2]["solution"] = "DIP"
    assert "does not read from its number" in open_grid.faults(p)[0]
    p["openGrid"] = {"way": "touching"}   # D, I, P bends; D, O, T, G goes on over an edge
    p["offGrid"][1]["solution"] = "DOT"
    assert open_grid.faults(p) == []


def test_one_number_heads_a_row_and_its_diagonals():
    words = "Diagonals run where they fit."
    clues = {"1": ("One", "4"), "2-down": ("Two", "3"), "5": ("Five", "4"), "5-diagonal": ("Slant", "3"), "5-diagonal-2": ("Slope", "2"),
             "7-diagonal": ("Aslant", "2")}
    body, why = typed.open_puzzle(["...."] * 4, {(0, 0): 1, (0, 1): 2, (2, 0): 5, (3, 3): 7}, clues, words, ("run where they fit", "heading"))
    assert why is None
    assert [(i.get("heading"), i["label"]) for i in body["offGrid"]] == [
        ("Across", "1"), (None, "5"), ("Down", "2"), ("Diagonal", "5"), (None, "5"), (None, "7")]
    p = {"dimensions": {"cols": 4, "rows": 4}, "preamble": words, **body}
    assert open_grid.faults(p) == [] and [i["label"] for i in open_grid.free_lines(p)] == ["5", "5", "7"]
    _, why = typed.open_puzzle(["...."] * 4, {(0, 0): 1, (0, 1): 2, (2, 0): 5}, {**clues, "9": ("Nine", "4")}, words, ("run where they fit", "heading"))
    assert "not one printed number with a clue" in why


def test_loose_lines_stand_alone_where_no_reader_typed_a_clue_list():
    lines = [{"label": str(n), "clue": {"text": text, "enumeration": "4"}} for n, text in enumerate(("One", "Two"), 1)]
    rows, told, says = [".r.r", "+.br", "..r."], ("fill the shapes", ""), "Answers fill the shapes."
    body, why = typed.open_puzzle(rows, {}, {}, says, told, [lines, lines])
    assert why is None and [i["clue"]["text"] for i in body["offGrid"]] == ["One", "Two"]
    other = {"1": ("One", "4"), "2": ("Too", "4")}
    assert "are not the clues as typed" in typed.open_puzzle(rows, {}, other, says, told, [lines, lines])[1]
    assert "differ on the clue lines" in typed.open_puzzle(rows, {}, {}, says, told, [lines, lines[:1]])[1]
    assert "one alone typed them" in typed.open_puzzle(rows, {}, {}, says, told, [lines])[1]


def test_a_list_keeps_numbers_that_the_diagram_does_not_print():
    lines = [{"label": str(n), "clue": {"text": text, "enumeration": "4"}} for n, text in enumerate(("One", "Two"), 1)]
    clues, told = {"1": ("One", "4"), "2": ("Two", "4")}, ("fill the shapes", "")
    rows = [".r.r", "+.br", "..r."]    # the outlines of the shapes
    body, why = typed.open_puzzle(rows, {}, clues, "Answers fill the shapes.", told, [lines, lines])
    assert why is None and body["openGrid"] is True and [i["label"] for i in body["offGrid"]] == ["1", "2"] and body["bars"] == rows
    assert open_grid.faults({"dimensions": {"cols": 4, "rows": 3}, "preamble": "Answers fill the shapes.", **body}) == []
    # keys alone may be numbers a reader forgot to type in their squares
    assert "not one printed number with a clue" in typed.open_puzzle(rows, {}, clues, "Answers fill the shapes.", told)[1]


def test_a_line_of_a_maze_goes_through_no_wall_and_never_slantwise():
    letters = {(x, y): ch for y, row in enumerate(("CA", "XT")) for x, ch in enumerate(row)}

    def goes(answer, *bars):
        return open_grid.reads(letters, (2, 2), (0, 0), answer, "touching", bars or None)
    assert goes("CAT") and goes("CT") and goes("CAT", "..", "r.")
    assert not goes("CT", "..", "..") and not goes("CAT", "r.", "..") and not goes("CAT", ".b", "..") and not goes("CAT", ".+", "..")


def test_two_lettered_clues_start_at_one_printed_number():
    clues = {"1a": ("Vehicle, from its end", "4"), "1b": ("Creature", None), "2": ("Fool", None)}
    body, why = typed.open_puzzle(ROWS, {(0, 3): 1, (2, 0): 2}, clues, "Lights may run any way.", ("may run any way", "touching"))
    assert why is None and [item["label"] for item in body["offGrid"]] == ["1a", "1b", "2"]


def test_a_plain_page_prints_nothing_in_its_grid_and_a_line_reads_the_way_of_its_list():
    p = {"dimensions": {"cols": 4, "rows": 4}, "lightPaths": "line", "openGrid": {"way": "plain"}, "looseClues": True,
         "squareLabels": [[""] * 4 for _ in range(4)], "entries": open_grid.row_entries(["...."] * 4),
         "offGrid": [{"heading": "Across", "clue": {"text": "Fish"}}, {"heading": "Down", "clue": {"text": "Trinkets"}},
                     {"clue": {"text": "Points"}}]}
    assert open_grid.faults(p) == []
    for e, row in zip(p["entries"], ("GARS", "EXXE", "MIXW", "SXXN")):
        e["solution"] = row
    for item, answer in zip(p["offGrid"], ("GARS", "GEMS", "SEWN")):
        item["solution"] = answer
    assert open_grid.faults(p) == []
    p["offGrid"][2]["solution"] = "GARS"     # an across answer in the Down list
    assert open_grid.faults(p) == ["openGrid: line 3: GARS does not read down in the grid"]
    p["squareLabels"][0][0] = "1"
    assert "prints no number" in open_grid.faults(p)[0]
    p["squareLabels"][0][0], p["offGrid"][0]["heading"] = "", "Clues"
    assert "neither an Across nor a Down" in open_grid.faults(p)[0]


def test_a_grid_the_page_does_not_print_is_built_on_a_sheet_sized_by_its_clues():
    said = "Solvers will need to construct the grid, which is composed of squares touching along common sides."

    def told(page):
        return " ".join(open_grid.faults(page))

    def built(rows, answers):
        return filled(p, [["" if ch == " " else ch for ch in row] for row in rows], answers)
    lines = [{"clue": {"text": f"Clue {k}"}, **({"heading": "Across"} if k == 0 else {"heading": "Down"} if k == 4 else {})} for k in range(8)]
    sheet, why = typed.built_rows([], {}, lines)
    assert why is None and sheet == ["...."] * 4
    body, why = typed.open_puzzle(sheet, {}, {}, said, ("Solvers will need to construct the grid", "plain built"), settled=lines)
    assert why is None, why
    p = {"dimensions": {"cols": 4, "rows": 4}, "preamble": said, **body}
    assert p["openGrid"] == {"way": "plain", "built": True} and "bars" not in p and open_grid.faults(p) == []
    # nothing of the grid the solution shows can be filed: not its size, nor its bars, nor a black square
    small, _ = typed.open_puzzle(["..."] * 3, {}, {}, said, ("Solvers will need to construct the grid", "plain built"), settled=lines)
    assert "is not its own" in told({**p, **small, "dimensions": {"cols": 3, "rows": 3}})
    assert "so it has no bars" in told({**p, "bars": ["r..."] + ["...."] * 3})
    assert "has the solver construct the grid" in told({**p, "preamble": "Solvers should complete the grid."})
    assert "takes no `wraps`" in told({**p, "openGrid": {**p["openGrid"], "wraps": True}})
    assert open_grid.faults({**p, "openGrid": {"way": "either", "built": True}}) == ["openGrid either: takes no `built`"]
    assert "a reader typed one" in typed.built_rows([], {"a": sheet}, lines)[1] and "our reader finds one" in typed.built_rows([{"fit": {"rows": ["...", ".r."]}}], {}, lines)[1]
    times = {"fit": {"rows": ["..#", "..."], "printed": [[0, 0, 1]]}}      # the blocked crossword beside it on the paper's page
    assert typed.built_rows([times], {}, lines) == (sheet, None) and typed.built_rows([{"fit": {"rows": ["..#", "..."]}}], {}, lines)[0] is None
    assert "not all in an Across and a Down list" in typed.built_rows([], {}, lines[:4])[1]
    # a built grid of three rows and three columns, whose downs go on over its own edge and not the sheet's
    answers = ["TAR", "OPE", "DIN", "TA", "ODT", "NRE", "PI", "NR"]
    assert open_grid.faults(built(["TAR ", "OPE ", "DIN ", "    "], answers)) == []
    assert "NRE does not read down" in told(built(["TAR ", "OPE ", "DIM ", "    "], ["TAR", "OPE", "DIM", *answers[3:]]))
    assert "RTA does not read across" in told(built(["TAR ", "OPE ", "DIN ", "    "], ["RTA", *answers[1:]]))
    assert "do not all touch" in told(built(["TAR ", "OPE ", "DIN ", "   S"], answers))
    assert "empty squares inside it: [(1, 1)]" in told(built(["TAR ", "O E ", "DIN ", "    "], ["TAR", "DIN", "DIN", "TA", "ODT", "NRE", "RE", "NR"]))


def test_the_grid_a_solver_builds_may_be_a_strip_with_a_half_turn():
    # two rows of six squares round the strip, three to a side: an across answer goes off the front on to the back, and a down one over the edge
    answers = [("ABCD", "across"), ("EF", "across"), ("JKL", "across"), ("GHI", "across"), ("BKEH", "down"), ("DGAJ", "down")]
    made = built_grid.strip(answers)
    assert made and made[0] == {"long": 3, "deep": 2, "halfTurn": True} and [built_grid.path(run) for run in made[2]] == [
        "0,0 1,0 2,0 0,2", "1,2 2,2", "0,1 1,1 2,1", "0,3 1,3 2,3", "1,0 1,1 1,2 1,3", "0,2 0,3 0,0 0,1"]
    assert not built_grid.strip([*answers[:4], ("BKHE", "down"), answers[5]]), "a down answer that reads nowhere"
    assert not built_grid.strip([*answers[:4], answers[5], answers[4]]), "down answers out of their order"
    assert not built_grid.strip([*answers[:3], ("GH", "across"), *answers[4:]]), "a row not filled"
    assert not built_grid.strip([("ABC", "across"), ("DEF", "across"), ("JKL", "across"), ("GHI", "across"), *answers[4:]]), "no answer goes round the end"
    said = "Solvers will need to construct the grid, which is composed of squares touching along common sides. The three unclued across entries (fully checked six-letter words) are related."
    heads = {0: "ACROSS", 4: "DOWN"}
    page = {"dimensions": {"cols": 4, "rows": 4}, "preamble": said, "openGrid": {"way": "plain", "built": True}, "looseClues": True, "lightPaths": "line",
            "squareLabels": [[""] * 4 for _ in range(4)], "entries": open_grid.row_entries(["...."] * 4),
            "offGrid": [{**({"heading": heads[k]} if k in heads else {}), "clue": {"text": f"Clue {k}"}} for k in range(6)]}

    def told(change, of):
        puzzle = json.loads(json.dumps(of))
        change(puzzle)
        return " ".join(open_grid.faults(puzzle))
    assert open_grid.faults(page) == []
    assert "an unsolved page has none" in told(lambda p: p["openGrid"].update(strip=made[0]), page), "the shape is the solver's to find"
    assert "only a solved `strip`" in told(lambda p: p["offGrid"][0].update(path="0,0 1,0 2,0 0,2"), page)
    solved = filled(page, [[made[1].get((x, y), "") for x in range(4)] for y in range(4)], [word for word, _ in answers])
    assert "does not read" in " ".join(open_grid.faults(solved)), "a flat grid does not hold them"
    solved["openGrid"] = {**page["openGrid"], "strip": made[0]}
    for item, run in zip(solved["offGrid"], made[2]):
        item["path"] = built_grid.path(run)
    assert open_grid.faults(solved) == [], open_grid.faults(solved)
    assert "fill a strip of" in told(lambda p: p["openGrid"]["strip"].update(long=6), solved)
    assert "line 1: its `path` is not where ABCD lies" in told(lambda p: p["offGrid"][0].update(path="0,0 1,0 2,0 0,1"), solved)
    assert "line 6: its `path`" in told(lambda p: p["offGrid"][5].pop("path"), solved)
    assert "do not fill one strip" in told(lambda p: p["offGrid"][4].update(solution="BKEA"), solved)
    assert "squares that do not hold what the strip has" in told(lambda p: p["entries"][0].update(solution="ABX", split="A/B/X/"), solved)
    # an unclued line that the preamble says is fully checked has a down line through each of its squares
    assert "no down line crosses some squares of line 2" in told(lambda p: p["offGrid"][1]["clue"].update(text="Unclued"), solved)


def test_an_answer_of_a_plain_page_that_wraps_goes_on_at_the_start_of_its_row_or_column():
    p = named(["....", "....", "...."], {}, {"1-across": None, "2-across": None, "1-down": None}, "plain wraps")
    assert p["openGrid"] == {"way": "plain", "wraps": True} and open_grid.faults(p) == []
    rows = ["RSGA", "TEXN", "ILEO"]
    assert open_grid.faults(filled(p, rows, ["GARS", "TEX", "GXE"])) == []
    assert open_grid.faults(filled(p, rows, ["GARS", "TEX", "EGX"])) == []
    assert "GARS does not read across" in open_grid.faults({**filled(p, rows, ["GARS", "TEX", "EGX"]), "openGrid": {"way": "plain"}})[0]
    assert "GARSG does not read across" in open_grid.faults(filled(p, rows, ["GARSG", "TEX", "GXE"]))[0]   # more than once round
    barred = {**p, "bars": ["r...", "....", "...."]}
    assert "GARS does not read" in open_grid.faults(filled(barred, rows, ["GARS", "TEX", "GXE"]))[0]
    assert "at the start of the same row" in solve_packet.open_way(p) and "start of the same row" not in solve_packet.open_way(
        {**p, "openGrid": {"way": "plain"}})
    assert open_grid.faults({**p, "openGrid": {"way": "string", "wraps": True}}) == ["openGrid string: takes no `wraps`"]


def test_an_answer_of_an_inwards_page_reads_away_from_the_edge_it_begins_at():
    p = {**blank("either", "AB", "DC", "EFG", "HD"), "openGrid": open_grid.typed_way("either inwards")}
    p["offGrid"] += [{"clue": {"text": "A clue"}} for _ in range(8)]    # the twelve ends of two rows and four columns
    assert p["openGrid"] == {"way": "either", "inwards": True}
    for k, word in enumerate(("ABCD", "EFGH")):    # DC from the right edge, HD from the bottom one
        p["entries"][k]["solution"] = word
    assert open_grid.faults(p) == []
    def told(*words):
        return open_grid.faults({**p, "offGrid": [{"clue": {"text": "A clue"}, **({"solution": word} if word else {})}
                                                    for word in (*words, *[None] * (12 - len(words)))]})
    assert told("BC") == ["openGrid: line 1: BC does not read inwards from an edge"]    # a run of the row, but from no end of it
    assert told("DC", "DCB") == ["openGrid: line 2: DCB does not read inwards from an edge where no other answer begins"]
    assert told("D", "DCB") == []    # D leaves the end of the row to the other answer and begins at the top of its column
    short = open_grid.faults({**p, "offGrid": p["offGrid"][:-1]})
    assert short == ["openGrid: 11 answers that read inwards, where 2 rows and 4 columns have 12 ends"]
    assert open_grid.faults({**p, "openGrid": {"way": "plain", "inwards": True}}) == ["openGrid plain: takes no `inwards`"]
    assert "leftwards from the right" in solve_packet.open_way(p)
    assert "leftwards from the right" not in solve_packet.open_way({**p, "openGrid": {"way": "either"}})


def blank(way, *words):
    return {"dimensions": {"cols": 4, "rows": 2}, "lightPaths": "line", "openGrid": {"way": way}, "looseClues": True,
            "squareLabels": [[""] * 4 for _ in range(2)], "entries": open_grid.row_entries(["...."] * 2),
            "offGrid": [{"clue": {"text": "A clue"}, "solution": word} for word in words]}


def test_a_line_that_is_never_entered_needs_no_way_through_the_grid():
    p = blank("either", "GARS", "AX", "ZZZ")
    p["offGrid"][2]["notEntered"] = True
    for e, row in zip(p["entries"], ("GARS", "EXXE")):
        e["solution"] = row
    assert open_grid.faults(p) == []
    said = "Block-letter answers, split in twos, / Provide locations for their clues;"    # Listener 2361
    assert puzzle_integrity.NOT_ENTERED.search(said)


def test_answers_split_in_twos_say_where_the_lines_after_them_start():
    """Listener 2361: WHELKS starts the three lines after it at column H row W, column E row L and column K row S."""
    p = json.loads(puzzle_paths.find("listener-2361").read_text(encoding="utf-8"))
    grid = {(e["position"]["x"] + i, e["position"]["y"]): ch for e in p["entries"] for i, ch in enumerate(e["solution"])}

    def said(**with_):
        return open_grid.crossed_faults({**p, **with_}, grid)
    assert said() == []
    # without the preamble's words any square may start a line, and the same fill is not proved
    assert "too few to prove" in said(preamble="The block-letter answers are not to be entered.")[0]
    # a head misread, or put with another's lines, does not name their squares
    for first, fifth in (("WHELKR", "MAJLIS"), ("MAJLIS", "WHELKS")):
        lines = copy.deepcopy(p["offGrid"])
        lines[0]["solution"], lines[4]["solution"] = first, fifth
        assert "does not say where the 3 lines after it start" in said(offGrid=lines)[0]
    # which clues are heads is as printed, in block letters, and never the fill's choice
    lines = copy.deepcopy(p["offGrid"])
    lines[0]["clue"]["text"] = lines[0]["clue"]["text"].lower()
    assert "in block letters" in said(offGrid=lines)[0]
    assert "does not name each apart" in said(edgeLabels={})[0]
    # a line moved off the square its head names
    lines = copy.deepcopy(p["offGrid"])
    next(item for item in lines if item["solution"] == "LEER")["path"] = "10,5 10,6 10,7 10,8"
    assert open_grid.split_starts({**p, "offGrid": lines})[2] == [
        "openGrid: WHELKS, split in twos, does not say where the 3 lines after it start"]


def test_an_empty_page_whose_list_says_no_way_takes_a_line_either_way():
    p = blank("either", "GARS", "AX")
    assert open_grid.faults({**blank("either", None), "offGrid": [{"clue": {"text": "Fish"}}]}) == []
    for e, row in zip(p["entries"], ("GARS", "EXXE")):
        e["solution"] = row
    assert open_grid.faults(p) == []
    p["offGrid"][1]["solution"] = "XA"
    assert open_grid.faults(p) == ["openGrid: line 2: XA does not read across or down in the grid"]
    p["offGrid"][1]["solution"] = "AX"
    p["squareLabels"] = [["1", "2", "3", "4"], ["5", "6", "7", "8"]]
    assert open_grid.faults(p) == []
    p["squareLabels"][1][3] = ""
    assert "prints no number" in open_grid.faults(p)[0]
    p["squareLabels"] = [[""] * 4 for _ in range(2)]
    p["offGrid"][0]["heading"] = "Across"
    assert "says which way" in open_grid.faults(p)[0]
    assert "neither an Across nor a Down" in open_grid.faults(blank("plain", "GARS"))[0]


def reversed_line():
    """A solved empty page whose second line, TAR, the preamble has go in backwards."""
    p = {**blank("either", "GARS", "TAR"), "id": "made-1", "preamble": "The answer to every second clue must be reversed."}
    for item in p["offGrid"]:
        item["clue"] = {"text": "Sailor from rat returning"}
    for e, row in zip(p["entries"], ("GARS", "RATE")):
        e["solution"] = row
    p["offGrid"][1].update(solution="RAT", alteration={"from": "TAR", "steps": [{"op": "reversal"}]})
    return p


def test_a_hint_for_a_line_explains_the_clues_own_word_and_a_withheld_one_keeps_its_reason():
    p = reversed_line()
    hint = {"definitions": [{"text": "Sailor", "at": 0}],
            "wordplay": {"op": "reversal", "indicators": [{"text": "returning", "at": 16}], "parts": [{"words": "rat", "at": 12}]}}
    errors = []
    apply_annotations.apply_also(p, {"1-offgrid": None, "2-offgrid": hint}, errors, {"1-offgrid": {"why": "cut short"}})
    assert errors == [] and p["offGrid"][1]["annotation"]
    assert p["offGrid"][0][puzzle_io.WITHHELD]["why"] == "cut short"
    assert puzzle_io.unannotated(p) == [] and puzzle_io.withheld_clues(p) == {"1-offgrid": "cut short"}
    p["offGrid"][0]["clue"] = {"text": "Mended"}
    assert [cid for cid, _ in puzzle_io.unannotated(p)] == ["1-offgrid"]


def test_an_op_the_preamble_signs_is_marked_on_a_line_as_on_a_light():
    """Listener 1931: a page of lines whose preamble says that clues lead to anagrams, with no word that signals one."""
    for clues, signed in ((None, True), (["2-offgrid"], True), (["1-offgrid"], False)):
        p, errors = reversed_line(), []
        p["offGrid"][1] = {"clue": {"text": "Rat for a sailor"}, "solution": "TAR"}
        p["preambleGrants"] = [{"grants": ["anagram"], **({"clues": clues} if clues else {})}]
        hint = {"definitions": [{"text": "sailor", "at": 10}], "wordplay": {"op": "anagram", "parts": [{"words": "Rat", "at": 0}]}}
        apply_annotations.apply_also(p, {"2-offgrid": hint}, errors)
        assert errors == [] and p["offGrid"][1]["annotation"]["wordplay"].get("device", False) is signed


def test_a_page_that_says_no_way_and_prints_no_number_is_held_to_the_paths_its_lines_state():
    p = {**blank("either", "GARS", "GE"), "openGrid": True}
    assert open_grid.faults({**p, "offGrid": [{"clue": {"text": "Fish"}}]}) == []
    for e, row in zip(p["entries"], ("GARS", "EXXE")):
        e["solution"] = row
    assert open_grid.faults(p) == []
    p["offGrid"][0]["path"], p["offGrid"][1]["path"] = "0,0 1,0 2,0 3,0", "0,0 1,1"
    assert "line 2 GE: does not read" in open_grid.faults(p)[0]
    p["offGrid"][1]["path"] = "0,0 0,1"
    assert any("no line runs through" in fault for fault in open_grid.faults(p))
    assert any("too few to prove a fill" in fault for fault in open_grid.faults(p))


def test_a_page_with_no_number_keeps_the_bars_and_blocks_it_prints_and_no_line_runs_over_one():
    clues = {"unnumbered-across-1": ("Fish", None), "unnumbered-across-2": ("Cut", None), "unnumbered-down-1": ("As", None)}
    told = ("bars have been omitted", "plain")
    body, why = typed.open_puzzle([".r..", "..#."], {}, clues, "Two bars have been omitted.", told)
    p = {"dimensions": {"cols": 4, "rows": 2}, **body}
    assert why is None and p["bars"] == [".r..", "...."] and open_grid.faults(p) == []
    assert [(i.get("heading"), i.get("label")) for i in p["offGrid"]] == [("Across", None), (None, None), ("Down", None)]
    assert [e["length"] for e in p["entries"]] == [2, 2, 2, 1]
    for e, letters in zip(p["entries"], ("GA", "RS", "EX", "O")):
        e["solution"] = letters
    for item, answer in zip(p["offGrid"], ("GA", "RS", "GE")):
        item["solution"] = answer
    assert open_grid.faults(p) == []
    for answer in ("GARS", "EXO"):  # over the bar, and over the block
        p["offGrid"][0]["solution"] = answer
        assert open_grid.faults(p) == [f"openGrid: line 1: {answer} does not read across in the grid"]


def test_a_list_with_no_numbers_may_stand_beside_a_numbered_one_where_no_way_is_said():
    rows, numbers, said = ["....", "...."], {(0, 0): 1, (0, 2): 2}, "The entries go on elsewhere."
    clues = {"1": ("Fish", "4"), "2": ("Cut", "2"), "unnumbered-1": ("As", None)}
    lines = [{"label": "1", "clue": {"text": "Fish", "enumeration": "4"}}, {"label": "2", "clue": {"text": "Cut", "enumeration": "2"}},
             {"heading": "Two letters", "clue": {"text": "As"}}]
    body, why = typed.open_puzzle(rows, numbers, clues, said, ("entries go on elsewhere", ""), [lines, lines])
    assert why is None and body["openGrid"] is True and body["offGrid"] == lines, why
    assert open_grid.faults({"dimensions": {"cols": 4, "rows": 2}, **body}) == []
    body, why = typed.open_puzzle(rows, numbers, {**clues, "unnumbered-1": ("Is", None)}, said,
                                  ("entries go on elsewhere", ""), [lines, lines])
    assert body is None and "not the clues as typed" in why


def test_a_page_with_no_number_names_no_clue_and_may_leave_the_way_open():
    told = ("must deduce the rule", "")
    body, why = typed.open_puzzle(["..", ".."], {}, {"unnumbered-1": ("One", "2")}, "Solvers must deduce the rule.", told)
    p = {"dimensions": {"cols": 2, "rows": 2}, **body}
    assert why is None and p["openGrid"] is True and open_grid.faults(p) == [] and puzzle_tags.has_tag(
        puzzle_tags.tags({**p, "preamble": ""}), "blank-grid")
    assert "not one printed number" in typed.open_puzzle(
        ["..", ".."], {}, {"1": ("One", "2")}, "Solvers must deduce the rule.", told)[1]
    assert "not one printed number" in typed.open_puzzle(
        ["..", ".."], {(0, 0): 1}, {"unnumbered-1": ("One", "2")}, "Solvers must deduce the rule.", told)[1]


def test_each_titled_group_of_a_list_may_have_numbers_of_its_own_where_the_grid_prints_none():
    def filed(*labels):
        lines = [{**({"heading": f"Group {i}"} if i % 2 else {}), "label": n, "clue": {"text": f"Clue {i}"}}
                 for i, n in enumerate(labels, 1)]
        clues = {f"unnumbered-{i}": (f"Clue {i}", None) for i in range(1, len(labels) + 1)}
        return lines, typed.open_puzzle(["...", "..."], {}, clues, "Shapes must be found.", ("must be found", "either"), [lines, lines])

    lines, (body, why) = filed("1", "2", "1", "2")
    assert why is None and body["offGrid"] == lines and open_grid.faults({"dimensions": {"cols": 3, "rows": 2}, **body}) == []
    # any names the list has are its own: the way says that no square prints them
    lines, (body, why) = filed("1", "2", "3", "K")
    assert why is None and body["offGrid"] == lines


def named(rows, numbers, keys, way, **more):
    """A page whose clues are `keys`, {name: count}, filed under `way`."""
    clues = {k: (f"Clue {k}", count) for k, count in keys.items()}
    body, why = typed.open_puzzle(rows, numbers, clues, "Where they go is for you to find.", ("for you to find", way))
    assert why is None, why
    return {"dimensions": {"cols": len(rows[0]), "rows": len(rows)}, **body, **more}


def filled(p, rows, answers):
    """`p` with `rows` in its grid (a list of squares, or a string of them) and `answers` on its lines."""
    p = copy.deepcopy(p)
    for e in p["entries"]:
        x, y = e["position"]["x"], e["position"]["y"]
        laid = list(rows[y])[x:x + e["length"]]
        e["solution"] = "".join(laid)
        if any(len(part) != 1 for part in laid):
            e["split"] = "/".join(laid)
    for item, answer in zip(p["offGrid"], answers, strict=True):
        item["solution"] = answer
    return p


def test_a_clue_keeps_a_name_no_square_prints_and_what_the_squares_print_is_marked():
    p = named(["...", "..."], {(0, 2): 1, (1, 0): "K"}, {"1-across": "3", "K-across": None, "2-down": "2"}, "plain")
    assert [(i.get("heading"), i["label"]) for i in p["offGrid"]] == [("Across", "1"), (None, "K"), ("Down", "2")]
    assert not any(map(any, p["squareLabels"])) and open_grid.faults(p) == []
    assert p["marked"] == [{"x": 2, "y": 0, "text": "1"}, {"x": 0, "y": 1, "text": "K"}]
    assert open_grid.faults(filled(p, ["CAT", "ODE"], ["CAT", "ODE", "AD"])) == []
    # an unnamed list beside stray numbers, and a second look at the marks that agrees or not
    assert "marked" in named(["..", ".."], {(0, 0): 2}, {"unnumbered-1": "2"}, "either")
    assert typed.both_marked([{"x": 2, "y": 0, "text": "1"}, {"x": 1, "y": 1, "shaded": True}], p["marked"])[0] == [
        {"x": 2, "y": 0, "text": "1"}, {"x": 0, "y": 1, "text": "K"}, {"x": 1, "y": 1, "shaded": True}]
    assert "another text" in typed.both_marked([{"x": 2, "y": 0, "text": "7"}], p["marked"])[1]


def test_a_count_that_is_a_letter_or_words_stays_in_the_clue():
    p = named(["..", ".."], {}, {"1-across": "m", "2-across": "2; twice"}, "plain")
    assert [i["clue"] for i in p["offGrid"]] == [{"text": "Clue 1-across (m)"}, {"text": "Clue 2-across (2; twice)"}]


def test_the_words_of_an_eye_row_say_the_order_the_wrap_and_the_two_diagrams():
    assert open_grid.typed_way("") is True and open_grid.typed_way("plain") == {"way": "plain"}
    assert open_grid.typed_way("edge any across=0,0,9,9 down=10,0,9,9") == {
        "way": "edge", "order": "any", "across": [0, 0, 9, 9], "down": [10, 0, 9, 9]}
    assert open_grid.typed_way("edge first wraps") == {"way": "edge", "order": "first", "wraps": True}
    for bad in ("edge", "edge any printed", "edge any round", "sideways", "plain any"):
        body, why = typed.open_puzzle([".."], {}, {"1": ("x", None)}, "As you find.", ("As you", bad))
        assert body is None and why.startswith("held: "), bad


EDGED = {"edgeLabels": {"bottom": {"labels": ["A", "B", "C"]}, "right": {"labels": ["Z", "Y"]}}}


def test_rows_and_columns_are_named_by_their_first_squares_on_a_page_with_no_bars():
    numbers = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 2}      # 2 heads the second row and the second column
    clues = {"1-across": "2", "2-across": "2", "1-down": "2", "2-down": "2", "3-down": "2"}
    p = named(["...", "..."], numbers, clues, "edge printed")
    assert open_grid.faults(p) == []
    assert "3 across names no one row or column" in open_grid.faults({**p, "offGrid": [
        *p["offGrid"][:1], {"label": "3", "clue": {"text": "x"}}, *p["offGrid"][1:]]})[0]


def test_a_starred_number_is_a_second_clue_at_its_square():
    lines = typed.open_lines({"25-across": ("One", "3"), "25*-across-2": ("Two", "3")})
    assert [(i.get("heading"), i["label"]) for i in lines] == [("Across", "25"), (None, "25*")]
    p = headed(SMALL, AT, [("Across", "1", "CAT"), (None, "3", "DOG"), (None, "3*", "DO"), *SMALL_LINES[2:]])
    assert open_grid.starts(p)["3*"] == [(0, 2)] and not any("lines at" in why for why in open_grid.faults(p))


def test_lines_are_named_by_the_letter_at_the_edge_and_share_no_square():
    p = named(["...", "..."], {}, {"A": "2", "B": "2", "C": "2", "Y": None, "Z": "1", "Z-2": "2"}, "edge any", **EDGED)
    assert [i["label"] for i in p["offGrid"]] == ["A", "B", "C", "Y", "Z", "Z"] and open_grid.faults(p) == []
    answers = ["AN", "TO", "ED", "NOD", "E", "AT"]
    assert open_grid.faults(filled(p, ["ATE", "NOD"], answers)) == []
    ordered = {**p, "openGrid": {"way": "edge", "order": "printed"}}
    assert open_grid.faults(filled(ordered, ["ATE", "NOD"], answers)) == ["openGrid: Z across: E AT do not read in ATE"]
    assert open_grid.faults(filled(p, ["ATE", "NOD"], [*answers[:4], "TE", "AT"])) == ["openGrid: Z across: TE AT do not read in ATE"]
    assert open_grid.faults({**p, "offGrid": p["offGrid"][1:]}) == ["openGrid edge: A down has no clue"]
    assert "names no one row or column" in open_grid.faults({**p, "offGrid": [*p["offGrid"], {"label": "Q", "clue": {"text": "x"}}]})[0]
    assert "`order` is one of" in open_grid.faults({**p, "openGrid": {"way": "edge"}})[0]
    assert puzzle_tags.has_tag(puzzle_tags.tags({**p, "preamble": ""}), "blank-grid")
    # a square the page has left empty is read past
    assert open_grid.faults(filled(p, [["A", "", "T"], "NOD"], ["AN", "O", "TD", "NOD", "A", "T"])) == []


def test_each_row_has_one_square_where_its_answers_clash_and_both_letters_go_in():
    """Listener 4019: every row and column is its answers end to end, one letter of each clash read across and the other down."""
    words = "Each row contains exactly one cell where crossing entries clash; these cells occur with 180-degree symmetry"
    p = named(["...", "...", "..."], {}, dict.fromkeys("ABCZYX", "3"), "edge any wraps",
              edgeLabels={"bottom": {"labels": ["A", "B", "C"]}, "right": {"labels": ["Z", "Y", "X"]}})
    p = {**p, "preamble": f"{words}. Both letters must be entered.", "openGrid": {**p["openGrid"], "rowClash": {"words": words, "reads": "C.G. PNON"}}}
    assert open_grid.faults(p) == []
    names = [i["label"] for i in p["offGrid"]]

    def told(rows=(["CG", "A", "T"], ["O", "PN", "E"], ["A", "D", "ON"]), page=p, **new):
        answers = {"Z": "CAT", "Y": "OPE", "X": "ADO", "A": "AGO", "B": "AND", "C": "TEN", **new}
        return " | ".join(open_grid.faults(filled(page, rows, [answers[n] for n in names])))
    assert told() == ""
    assert "OPE across do not fill" not in told(A="AGE") and "AGE down do not fill CG/O/A" in told(A="AGE")
    assert "ACO down do not fill CG/O/A" in told(A="ACO")            # both answers would read the same letter of the clash
    assert "clashes read GCPNON" in told((["GC", "A", "T"], ["O", "PN", "E"], ["A", "D", "ON"]))
    assert "has one square of two different letters in each row" in told((["CG", "A", "T"], ["O", "P", "E"], ["A", "D", "ON"]))
    assert "not the same turned half round" in told((["C", "AX", "T"], ["O", "PN", "E"], ["A", "D", "ON"]))
    assert "quotes the preamble's words" in told(page={**p, "preamble": "Both letters must be entered."})
    # and the squares of two letters are worked out from a fill
    laid = {"1-across": ["CG", "A", "T"], "2-across": ["O", "PN", "E"], "3-across": ["A", "D", "ON"]}
    grant = {**p, "preambleGrants": [{"grants": ["fullSquares"], "words": "Both letters must be entered"}]}
    assert full_squares._left_empty(grant, laid) == ([{"x": 0, "y": 0, "holds": "CG"}, {"x": 1, "y": 1, "holds": "PN"}, {"x": 2, "y": 2, "holds": "ON"}], None)
    assert "takes several letters" in full_squares._left_empty({**grant, "openGrid": {"way": "edge", "order": "any", "wraps": True}}, laid)[1]


def test_a_label_counts_the_bars_of_its_line_and_says_whether_it_is_entered_in_reverse():
    """Listener 3372: the printed bars stand beside those to add, and the first clues are to strokes drawn across each other."""
    loose = [{"label": "(i)", "clue": {"text": "Two words"}},
             *({"label": f"{name} [{n}]{rev}", "clue": {"text": name, "enumeration": count}} for name, n, rev, count in (
                 ("1", 0, "", "3"), ("2", 1, " (rev)", "2;1"), ("3", 0, "", "3"), ("a", 1, "", "1;2"), ("b", 0, "", "3"), ("c", 1, " (rev)", "2;1")))]
    assert typed.bars_printed("edge printed bars-counted", False, True)
    body, why = typed.open_puzzle(["r..", "...", ".r."], {}, {}, "Add bars.", ("Add bars", "edge printed bars-counted crosses"), settled=loose)
    assert why is None and body["bars"] == ["r..", "...", ".r."]
    p = {"dimensions": {"cols": 3, "rows": 3}, **body, "barsToAdd": True, "preamble": "Add bars.",
         "edgeLabels": {"top": {"labels": ["1", "2", "3"]}, "left": {"labels": ["a", "b", "c"]}},
         "drawn": [{"points": [[0.5, 0.5], [2.5, 2.5]]}, {"points": [[2.25, 0.75], [0.75, 2.25]]}]}
    assert open_grid.faults(p) == []
    rows, right = ["ABC", "DEF", "GHI"], ["AEIGEC", "ADG", "HEB", "CFI", "ABC", "DEF", "IHG"]
    assert open_grid.faults(filled(p, rows, right)) == []
    assert "BEH does not fill BEH in reverse" in open_grid.faults(filled(p, rows, [*right[:2], "BEH", *right[3:]]))[0]
    assert "do not read along the strokes" in open_grid.faults(filled(p, rows, ["AEICEF", *right[1:]]))[0]
    changed = lambda k, **more: {**p, "offGrid": [{**line, **more} if i == k else line for i, line in enumerate(p["offGrid"])]}
    assert "counts 0 bars, and 1 are printed" in open_grid.faults(changed(4, label="a [0]"))[0]
    assert "come to 2, and its line has 3" in open_grid.faults(changed(5, clue={"text": "b", "enumeration": "2"}))[0]
    assert "says no count of bars" in open_grid.faults(changed(5, label="b"))[0]
    assert "two strokes `drawn` across each other" in open_grid.faults({**p, "drawn": p["drawn"][:1]})[0]


def test_an_edge_page_counts_the_squares_where_its_answers_clash():
    """Listener 4252: "seven blank cells and three cells containing clashes", an across answer reading one letter of each clash and a down one the other."""
    words = "have two blank cells and two cells containing clashes"
    p = named(["...", "...", "..."], {}, dict.fromkeys("ABCZYX"), "edge any",
              edgeLabels={"bottom": {"labels": ["A", "B", "C"]}, "right": {"labels": ["Z", "Y", "X"]}})
    names = [i["label"] for i in p["offGrid"]]
    p = {**p, "preamble": f"The initial grid will {words}. Then more.", "openGrid": {"way": "edge", "order": "any", "clashes": {"words": words}}}
    assert open_grid.faults(p) == []

    def told(rows=(["CG", "A", "T"], ["O", "PN", "E"], ["", "D", ""]), page=p, **new):
        answers = {"Z": "CAT", "Y": "OPE", "X": "D", "A": "GO", "B": "AND", "C": "TE", **new}
        return " | ".join(open_grid.faults(filled(page, rows, [answers[n] for n in names])))
    assert told() == ""
    assert "A down: GE does not read in CG/O/, through one letter of each clash" in told(A="GE")
    assert "read the same letter of a clash" in told(A="CO")
    assert told(Y="PE") == ""
    assert "Y across: E does not read in O/PN/E, through one letter of each clash" in told(Y="E")     # nothing shows the clash
    assert "counts 2 squares where two letters clash, and the grid has them at (0, 0) CG" in told((["CG", "A", "T"], ["O", "P", "E"], ["", "D", ""]))
    assert "counts 2 squares" in told((["CG", "A", "TT"], ["O", "PN", "E"], ["", "D", ""]))
    assert "quotes the preamble's words" in told(page={**p, "preamble": "The initial grid will have one blank cell."})
    assert "end at the edges" in told(page={**p, "openGrid": {**p["openGrid"], "wraps": True}})
    laid = {"1-across": ["CG", "A", "T"], "2-across": ["O", "PN", "E"], "3-across": ["", "D", ""]}
    grant = {**p, "preambleGrants": [{"grants": ["fullSquares"], "count": 4, "words": words}]}
    assert full_squares._left_empty(grant, laid) == ([{"x": 0, "y": 0, "holds": "CG"}, {"x": 1, "y": 1, "holds": "PN"}, {"x": 0, "y": 2, "empty": True},
                                                        {"x": 2, "y": 2, "empty": True}], None)
    assert full_squares._left_empty({**grant, "openGrid": True}, laid)[1]       # a page that says only that its grid is open


def test_a_row_of_one_square_and_a_row_all_empty_may_be_given_as_empty():
    """Listener 3674: single squares that no answer enters are rows of their own."""
    rows = [{"number": n, "direction": "across", "position": {"x": x, "y": y}, "length": length, "clue": {"lines": []}}
            for n, x, y, length in ((1, 0, 0, 3), (2, 0, 1, 1), (3, 1, 1, 2))]
    p = {"openGrid": True, "dimensions": {"cols": 3, "rows": 2}, "entries": rows}
    gaps = lambda fill: [m for m in apply_solution.check_fill(p, fill)[2] if "no answer" in m or "no letters" in m]
    for one in ("", "/"):
        assert gaps({"1-across": "CAT", "2-across": one, "3-across": "/"}) == []
    assert gaps({"1-across": "CAT", "3-across": "AT"}) == ["2-across: no answer given"]
    assert gaps({"1-across": "", "2-across": "A", "3-across": "AT"}) == ["1-across: no answer given"]
    filed = {**p, "entries": [{**rows[0], "solution": "CAT"}, rows[1], {**rows[2], "solution": "AT"}]}
    assert not puzzle_io.puzzle_is_solved(filed)
    assert puzzle_io.puzzle_is_solved({**filed, "fullSquares": [{"x": 0, "y": 1, "empty": True}]})


def test_lines_are_named_by_what_their_first_square_prints_and_end_at_a_bar():
    keys = {"1-across": "2,1", "4-across": "3", **{f"{n}-down": "2" for n in (1, 2, 3)}}
    p = named(["...", "..."], {(0, 0): 1, (0, 1): 2, (0, 2): 3, (1, 0): 4}, keys, "edge printed")
    assert p["squareLabels"] == [["1", "2", "3"], ["4", "", ""]] and "marked" not in p and open_grid.faults(p) == []
    assert open_grid.faults(filled(p, ["ATE", "NOD"], ["ATE", "NOD", "AN", "TO", "ED"])) == []
    assert open_grid.faults(filled(p, ["ATE", "NOD"], ["EAT", "NOD", "AN", "TO", "ED"])) == ["openGrid: 1 across: EAT does not read in ATE"]
    # rows named at the left, and a line down from the small letter in a square, to the bar under it
    loose = [{"heading": "Rows", "label": "1", "clue": {"text": "One"}}, {"label": "2", "clue": {"text": "Two"}},
             {"label": "3", "clue": {"text": "Three"}}, {"heading": "Down (prime)", "label": "a", "clue": {"text": "Four"}}]
    clues = {f"unnumbered-{k}": (item["clue"]["text"], None) for k, item in enumerate(loose, 1)}
    body, why = typed.open_puzzle(["..", ".b", ".."], {(0, 1): "a"}, clues, "In order.", ("In order", "edge printed"), [loose, loose])
    p = {"dimensions": {"cols": 2, "rows": 3}, **body, "edgeLabels": {"left": {"labels": ["1", "2", "3"]}}}
    assert why is None and open_grid.faults(p) == []
    assert open_grid.edge_lines(p)[3][2] == [(1, 0), (1, 1)]
    assert open_grid.faults(filled(p, ["12", "34", "56"], ["12", "34", "56", "24"])) == []
    assert open_grid.faults(filled(p, ["12", "34", "56"], ["12", "34", "56", "46"])) == ["openGrid: a down: 46 does not read in 24 "]


def test_a_square_name_with_no_clue_passes_only_where_the_page_says_so_and_another_clue_mentions_it():
    loose = [{"heading": "Down", "label": "a", "clue": {"text": "Prime"}}, {"label": "b", "clue": {"text": "2a - p"}}]
    clues = {f"unnumbered-{k}": (item["clue"]["text"], None) for k, item in enumerate(loose, 1)}
    body, why = typed.open_puzzle(["...", "..."], {(0, 0): "a", (0, 1): "b", (0, 2): "p"}, clues, "In order.", ("In order", "edge printed"), [loose, loose])
    p = {"dimensions": {"cols": 3, "rows": 2}, **body}
    assert why is None
    missing = ["openGrid edge: p down has no clue"]
    assert open_grid.faults({**p, "preamble": "In order."}) == missing
    told = {**p, "preamble": "No entry clued directly or mentioned in another clue begins with zero."}
    assert open_grid.faults(told) == []
    # a letter that is part of a word, or that no clue has, is still a clue the page lost
    p["offGrid"][1]["clue"] = {"text": "2a - up"}
    assert open_grid.faults(told) == missing


def test_a_number_and_a_letter_in_the_first_square_name_its_row_and_its_column():
    at = {(0, 0): "1 A", (0, 1): "B", (0, 2): "C", (1, 0): 2}
    keys = {"1-across": "2", "2-across": "3", "A-down": "2", "B-down": "2", "C-down": "2"}
    p = named([".r.", "..."], at, keys, "edge printed whole")
    assert p["squareLabels"][0] == ["1 A", "B", "C"] and open_grid.faults(p) == []
    assert [squares for _, _, squares, _ in open_grid.edge_lines(p)][::2] == [[(0, 0), (1, 0), (2, 0)], [(0, 0), (0, 1)], [(2, 0), (2, 1)]]
    lost = named([".r.", "..."], at, {k: v for k, v in keys.items() if k != "A-down"}, "edge printed whole")
    assert open_grid.faults(lost) == ["openGrid edge: A down has no clue"]
    # both names of one kind, a gap in the numbers, letters out of order, or the pair in another square
    for odd in ({(0, 1): 3}, {(1, 0): "D"}, {(1, 0): 3}, {(0, 2): "B"}, {(1, 1): "3 E"}, {(0, 0): 1, (0, 1): "1 B"}):
        assert open_grid.faults({**p, "squareLabels": typed.print_labels([".r.", "..."], {**at, **odd})}), odd


def test_unclued_lines_the_preamble_does_not_name_are_declared_and_counted():
    keys = {f"{n}-down": "2" for n in "ac"} | {"1-across": "2"}
    edges = {"top": {"labels": [*"abcd"]}, "left": {"labels": ["1", "2"]}}
    told = "The unclued columns each contain two words; the unclued across entry is a surname."

    def held(preamble, way, keys=keys):
        return open_grid.faults({**named(["...."] * 2, {}, keys, way), "edgeLabels": edges, "preamble": preamble})
    assert held(told, "edge any") == ["openGrid edge: 2 across has no clue", "openGrid edge: b down has no clue", "openGrid edge: d down has no clue"]
    whole = "edge any unclued-across=2 unclued-down=b,d"
    assert held(told, whole) == [] and held(told.replace("The unclued", "The two unclued"), whole) == []
    # a clue lost in typing is a line the page did not declare
    assert "those with no clue are b, c, d" in held(told, whole, {"a-down": "2", "1-across": "2"})[0]
    assert "those with no clue are b, d" in held(told, "edge any unclued-across=2 unclued-down=b,c,d")[0]
    # as many as the preamble says: its number, one, or more than one
    assert "2 unclued down, and the preamble says 'The three unclued columns'" in held(told.replace("The unclued", "The three unclued"), whole)[0]
    assert "2 unclued down" in held(told.replace("columns each contain", "column contains"), whole)[0]
    assert "1 unclued across" in held(told.replace("entry is", "entries are"), whole)[0]
    assert "says nothing of unclued lines down" in held("The unclued across entry is a surname.", whole)[0]
    assert "No clue is given to column b, d." in "\n".join(
        solve_packet.line_lines({**named(["...."] * 2, {}, keys, whole), "edgeLabels": edges, "preamble": told}))
    for wrong in ("edge any unclued-down=", "edge any unclued-down=b, unclued-down=d", "edge any unclued-down=b unclued-down=d"):
        try:
            open_grid.typed_way(wrong)
        except ValueError:
            continue
        raise AssertionError(wrong)


def test_the_rows_of_a_torus_are_counted_and_a_second_clue_is_of_another_row():
    keys = {f"{n}-across{more}": "2" for n in (1, 2, 3) for more in ("", "-2")} | {f"{n}-down": "3" for n in range(1, 6)}
    p = named(["....."] * 3, {}, keys, "edge first wraps")
    assert open_grid.faults(p) == []
    rows = ["ZABCY", "EFGHI", "KLMNO"]
    downs = ["KZE", "AFL", "BGM", "CHN", "OYI"]     # two of them go on over the edge
    assert open_grid.faults(filled(p, rows, ["AB", "IE", "GH", "NO", "LM", "YZ", *downs])) == []
    # the answer cut by the edge is not the first clue's, and a second one is not of its own row
    assert open_grid.faults(filled(p, rows, ["YZ", "IE", "GH", "NO", "LM", "AB", *downs])) == ["openGrid: 1 across: YZ does not read in ZABCY"]
    assert open_grid.faults(filled(p, rows, ["AB", "YZ", "GH", "NO", "LM", "IE", *downs])) == ["openGrid: 1 across: YZ reads in no other row left for it"]
    flat = {**p, "openGrid": {"way": "edge", "order": "first"}}
    assert "KZE does not read" in open_grid.faults(filled(flat, rows, ["AB", "IE", "GH", "NO", "LM", "YZ", *downs]))[0]
    said = "\n".join(solve_packet.line_lines(p))
    assert "2. [1] Clue 1-across-2 (2) -- a row other than 0,0 to 4,0" in said and "goes on over the edge" in said


def test_one_list_names_its_columns_and_the_other_no_row():
    loose = [{"heading": "ACROSS", "clue": {"text": "One"}}, {"clue": {"text": "Two"}},
             *({**({"heading": "DOWN"} if k == 0 else {}), "label": n, "clue": {"text": f"Clue {k}", "enumeration": "2"}}
               for k, n in enumerate(("8", "8", "9", "9")))]
    clues = {f"unnumbered-{k}": (item["clue"]["text"], item["clue"].get("enumeration")) for k, item in enumerate(loose, 1)}
    preamble = "Two clues to a column, except column 7, which is unclued. Complete the grid using bars and black squares."
    body, why = typed.open_puzzle(["...", "...", ".b.", "..."], {(0, 0): 7, (0, 1): 8, (0, 2): 9}, clues, preamble,
                                  ("Two clues to a column", "edge any plain=across whole"), [loose, loose])
    assert why is None, why
    p = {"dimensions": {"cols": 3, "rows": 4}, **body, "preamble": preamble, "blocksToAdd": True}
    assert p["openGrid"] == {"way": "edge", "order": "any", "plain": "across", "whole": True} and "marked" not in p
    assert open_grid.faults(p) == [] and puzzle_integrity.added_blocks_faults(p) == []
    assert open_grid.edge_lines(p)[2][2] == [(1, 0), (1, 1), (1, 2), (1, 3)]
    rows = [["C", "A", "T"], ["A", "N", "O"], ["R", "I", ""], ["S", "T", "O"]]
    assert open_grid.faults(filled(p, rows, ["CAT", "AN", "NI", "A", "TO", "O"])) == []
    assert "TAC does not read across" in open_grid.faults(filled(p, rows, ["TAC", "AN", "NI", "A", "TO", "O"]))[0]
    assert "8 down: IT A do not read" in open_grid.faults(filled(p, rows, ["CAT", "AN", "IT", "A", "TO", "O"]))[0]     # over the printed bar
    assert "9 down: TOO" in open_grid.faults(filled(p, rows, ["CAT", "AN", "NI", "A", "TOO", "O"]))[0]     # over a black square
    assert open_grid.faults({**p, "preamble": "Two clues to a column."}) == ["openGrid edge: 7 down has no clue"]
    assert "each answer reads across somewhere" in solve_packet.edge_said(p)
    assert "no other list" in open_grid.faults({**p, "offGrid": p["offGrid"][:2]})[0]


RAN_ON = {**{f"{n}-across{more}": None for n, more in ((1, ""), (1, "-2"), (3, ""))}, **{f"{n}-down": None for n in (1, 2, 3, 4)}}


def test_an_answer_that_does_not_fit_its_row_goes_on_at_the_start_of_the_next():
    p = named(["...."] * 3, {}, RAN_ON, "edge printed runs-on")
    assert p["openGrid"] == {"way": "edge", "order": "printed", "runsOn": True} and open_grid.faults(p) == []     # none begins in row 2
    rows, downs = ["CATS", "EVEN", "THEN"], ["CET", "AVH", "TEE", "SNN"]
    solved = filled(p, rows, ["CAT", "SEVEN", "THEN", *downs])
    assert open_grid.faults(solved) == []
    assert open_grid.faults(filled(p, rows, ["CAT", "SEVEN", "THEN", "CETA", "VH", "TEE", "SNN"])) == []     # a column runs on too
    assert "1 across: SEVEN CAT do not read on" in open_grid.faults(filled(p, rows, ["SEVEN", "CAT", "THEN", *downs]))[0]
    assert "3 across" in open_grid.faults(filled(p, rows, ["CAT", "SEVEN", "EVEN", *downs]))[0]     # begins in the row before
    assert "3 across" in open_grid.faults(filled(p, rows, ["CAT", "SEVENTH", "THEN", *downs]))[0]     # its squares are taken
    either = {**p, "openGrid": {**p["openGrid"], "order": "any"}}
    assert open_grid.faults(filled(either, rows, ["SEVEN", "CAT", "THEN", *downs])) == []
    assert "do not read on" in open_grid.faults(filled({**p, "openGrid": {"way": "edge", "order": "printed", "wraps": True, "runsOn": True}},
                                                       rows, ["CAT", "SEVEN", "THENC", *downs]))[0]     # over the end, on to a full square
    assert "none goes past the last" in solve_packet.edge_said(p)
    assert "whole rows and columns" in open_grid.faults({**p, "openGrid": {"way": "edge", "order": "first", "runsOn": True}})[0]
    # one square left empty, and the last row run on to the first
    keys = {"1-across": None, "2-across": None, "2-across-2": None, "1-down": None, "2-down": None, "3-down": None}
    q = named(["..."] * 2, {}, keys, "edge printed runs-on wraps")
    assert open_grid.faults(filled(q, [["N", "A", "T"], ["O", "", "O"]], ["AT", "O", "ON", "NO", "A", "TO"])) == []
    assert "1 across: NAT do not read on" in open_grid.faults(filled(q, [["N", "A", "T"], ["O", "", "O"]], ["NAT", "O", "ON", "NO", "A", "TO"]))[0]


def test_the_rows_of_one_diagram_and_the_columns_of_the_next_are_clued():
    keys = {"1-across": None, "1-across-2": None, "2-across": None, "2-across-2": None, "1-down": None, "2-down": None}
    p = named(["..#..", "..#.."], {}, keys, "edge any across=0,0,2,2 down=3,0,2,2")
    assert open_grid.faults(p) == [] and [e["length"] for e in p["entries"]] == [2, 2, 2, 2]
    assert open_grid.faults(filled(p, ["AB#CD", "EF#GH"], ["B", "A", "E", "F", "CG", "DH"])) == []
    assert open_grid.faults(filled(p, ["AB#CD", "EF#GH"], ["B", "C", "E", "F", "CG", "DH"])) == ["openGrid: 1 across: B C do not read in AB"]
    p["openGrid"]["down"] = [4, 0, 2, 2]
    assert "is not in the grid" in open_grid.faults(p)[0]
    assert "columns clued are those of the 2 by 2" in solve_packet.edge_said(named(["..#.."], {}, {"1-down": None}, "edge any down=3,0,2,2"))


def test_a_square_the_solver_blacks_out_stops_an_answer():
    p = {**named(["..."] * 3, {}, {"1-across": "2", "2-down": "3"}, "plain"), "blocksToAdd": True, "fullSquares": []}
    fill = {"1-across": "A/T/", "2-across": "S/O/E", "3-across": "/P/"}
    squares, why = apply_solution.find_squares(p, fill, {})
    assert not why and squares == [{"x": x, "y": y, "empty": True} for x, y in ((2, 0), (0, 2), (2, 2))]
    done = {**filled(p, [["A", "T", ""], "SOE", ["", "P", ""]], ["AT", "TOP"]), "fullSquares": squares}
    assert open_grid.faults(done) == [] == full_squares.problems(done)
    assert "full-squares" not in puzzle_tags.tags({**done, "preamble": ""})
    gap = filled(p, [["A", "", "T"], "SOE", ["", "P", ""]], ["AT", "OP"])
    assert open_grid.faults(gap) == ["openGrid: line 1: AT does not read across in the grid"]
    del gap["blocksToAdd"]      # an empty square is read past
    assert open_grid.faults(gap) == []
    assert "no answer runs over it" in "\n".join(solve_packet.line_lines(p))


def test_a_daily_page_of_a_blank_diagram(tmp_path):
    """ftcryptic-8340, a carte blanche: numbered lines with no count, and no block or number printed."""
    said = "Solvers are invited to fill in the blanks as well as the answers; the grid looks the same if turned through 180 degrees."
    told = ("Solvers are invited to fill in the blanks as well as the answers", "plain")
    grid = {"id": "ftcryptic-1", "dimensions": {"cols": 3, "rows": 3}, "entries": [
        {"number": n, "direction": "across", "position": {"x": 0, "y": y}, "length": 3} for y, n in enumerate((1, 4, 5))]}
    folders = {n: tmp_path / n for n in ("one", "two")}
    for folder in folders.values():
        folder.mkdir()
        (folder / "x.txt").write_text("\n")
        (folder / "x.loose").write_text("# ACROSS\n- [1] Pet\n- [3] Spoil\n# DOWN\n- [1] Taxi\n- [2] Stretch\n")
        (folder / "x.note.txt").write_text(f"preamble: {said}\n")
    p, why = typed.daily_open(grid, folders, {}, "x", told)
    assert why is None, why
    p["blocksToAdd"] = True
    assert p["openGrid"] == {"way": "plain"} and p["preamble"] == said and [i["label"] for i in p["offGrid"]] == ["1", "3", "1", "2"]
    assert open_grid.faults(p) == [] and puzzle_integrity.added_blocks_faults(p) == [] and open_grid.HALF_TURN.search(said)
    short = {**grid, "entries": [{**grid["entries"][0], "length": 2}, *grid["entries"][1:]]}
    assert "prints a block" in typed.daily_open(short, folders, {}, "x", told)[1]
    (folders["two"] / "x.loose").write_text("# ACROSS\n- [1] Pat\n- [3] Spoil\n# DOWN\n- [1] Taxi\n- [2] Stretch\n")
    assert typed.daily_open(grid, folders, {}, "x", told)[0] is None
    (folders["one"] / "x.txt").write_text("A 1 Pet (3)\n")
    assert typed.daily_open(grid, folders, {}, "x", told) is None


def test_the_preamble_says_by_itself_that_squares_are_blacked_out():
    import puzzle_integrity
    import source_rows
    page = named(["..."] * 3, {}, {"1-across": "2", "2-down": "3"}, "either")
    for said, want in (("Blocks as well as bars are used in this puzzle.", True), ("Solvers must draw bars, shade in or blacken all unfilled cells.", True),
                       ("Blocks and bars are printed.", False), ("Shade the cells of the name.", False), ("Black out the name in the finished grid.", False)):
        p = {**page, "preamble": said}
        assert source_rows.blocks_stated(p) is want, said
        assert bool(puzzle_integrity.added_blocks_faults(p)) is want and not (want and puzzle_integrity.added_blocks_faults({**p, "blocksToAdd": True}))
    plain = {k: v for k, v in page.items() if k != "openGrid"}
    assert not source_rows.blocks_stated({**plain, "preamble": "Blocks as well as bars are used in this puzzle."})     # its lights are printed
    letters = {(0, 0): "A", (1, 0): "T", (2, 0): "", (0, 1): "S"}
    said = "Draw bars, shade in or blacken all unfilled cells."
    assert open_grid.UNUSED.search(said) and open_grid.unread_letters({**page, "blocksToAdd": True}, letters, [({"solution": "AT"}, "across")]) == [(0, 1)]


def test_a_diagram_that_is_the_same_upside_down_pairs_its_black_squares():
    said = "Blocks as well as bars are used, but the final diagram is symmetrical, appearing the same when rotated through 180 degrees."
    p = {**named(["..."] * 3, {}, {"1": "2", "2": "3"}, "either"), "blocksToAdd": True, "fullSquares": [], "preamble": said}
    assert open_grid.faults(filled(p, [["", "A", "T"], "SOE", ["R", "P", ""]], ["AT", "AOP"])) == []
    odd = filled(p, [["", "A", "T"], "SOE", ["", "P", "R"]], ["AT", "AOP"])
    assert open_grid.faults(odd) == ["openGrid: the page's diagram is the same upside down, and the squares left empty at [(0, 0), (0, 2)] face a letter"]
    assert open_grid.faults({**odd, "preamble": "Blocks as well as bars are used."}) == []


def test_the_letters_of_a_word_add_up_to_the_cards_its_label_names():
    lines = [{"label": "2S-D", "clue": {"text": "He"}}, {"label": "H1-2", "clue": {"text": "said"}}]
    clues = {"unnumbered-1": ("He", None), "unnumbered-2": ("said", None)}
    body, why = typed.open_puzzle(["." * 13] * 4, {}, clues, "Each word adds up.", ("adds up", "sum"), [lines, lines])
    p = {"dimensions": {"cols": 13, "rows": 4}, **body, "edgeLabels": {"left": {"labels": ["S", "H", "D", "C"]}}}
    assert why is None and p["digits"] is True and p["fullSquares"] == [] and open_grid.faults(p) == []
    assert open_grid.cited_squares(p, "2S-D") == [(1, 0), (1, 1), (1, 2)] and open_grid.cited_squares(p, "S9-14") is None
    suit = ["A", "K", "Q", "J", "10", "9", "8", "7", "6", "5", "4", "3", "2"]
    second = [suit[-1], *suit[:-1]]                         # 2, A, K ...
    third = ["K", "3", *(c for c in suit if c not in "K3")]
    rows = [suit, second, third, suit]                      # column 2 holds K, A and 3: 41; row H opens 2, A: 22
    done = filled(p, rows, ["TU", "V"])
    done["fullSquares"], why = apply_solution.find_squares(p, {f"{y + 1}-across": "/".join(row) for y, row in enumerate(rows)}, {})
    assert not why and len(done["fullSquares"]) == 4 and open_grid.faults(done) == [] == full_squares.problems(done)
    done["offGrid"][1]["solution"] = "W"
    assert open_grid.faults(done) == ["openGrid: H1-2: W is 23, and its cards are 22"]
    assert "not the 13 cards" in open_grid.faults(filled(p, [suit, suit, suit, ["A", "A", *suit[2:]]], ["TU", "V"]))[0]
    assert "names no squares" in open_grid.faults({**p, "offGrid": [{"label": "2S-X", "clue": {"text": "x"}}]})[0]


def test_running_text_names_the_squares_whose_cards_add_up_to_its_missing_words():
    suit = ["A", "K", "Q", "J", "10", "9", "8", "7", "6", "5", "4", "3", "2"]
    rows = [suit, [suit[-1], *suit[:-1]], ["K", "3", *(c for c in suit if c not in "K3")], suit]
    text = "He 2S-D the ace, H1-2 a 3-0 break, and 2S-D again."
    # in the schema's order of keys, so the filled copy below validates as a file would
    p = {"looseClues": True, "lightPaths": "line", "openGrid": {"way": "sum"}, "squareLabels": [[""] * 13 for _ in range(4)],
         "dimensions": {"cols": 13, "rows": 4}, "fullSquares": [], "runningClues": True,
         "edgeLabels": {"left": {"labels": ["S", "H", "D", "C"]}}, "digits": True, "entries": open_grid.row_entries(["." * 13] * 4),
         "offGrid": [{"heading": "Play", "noAnswer": True, "clue": {"text": text}}]}
    assert open_grid.text_cites(p) == ["2S-D", "H1-2"] and open_grid.faults(p) == []

    def told(words, said=text):
        done = copy.deepcopy(p)
        done["offGrid"][0]["clue"]["text"] = said
        for e, row in zip(done["entries"], rows):
            e["solution"], e["split"] = "".join(row), "/".join(row)
        done["fullSquares"] = [{"x": row.index("10"), "y": y, "holds": "10"} for y, row in enumerate(rows)]
        done["openGrid"] = {"way": "sum", **({"words": words} if words is not None else {})}
        return open_grid.faults(done)

    assert told({"2S-D": "TU", "H1-2": "V"}) == []
    assert told({"2S-D": "TU", "H1-2": "W"}) == ["openGrid: H1-2: W is 23, and its cards are 22"]
    for words in (None, {"2S-D": "TU"}, {"2S-D": "TU", "H1-2": "V", "H1-3": "V"}, {"2S-D": "TU", "H1-2": 22}):
        assert "a word in capitals for each name" in told(words)[0]
    for bad in ("He 2S-X it", "He S9-14 it", "He 25-D it", "He S5 it"):
        faulty = copy.deepcopy(p)
        faulty["offGrid"][0]["clue"]["text"] = bad
        assert "names no squares" in open_grid.faults(faulty)[0], bad
    assert "of a solved page" in open_grid.faults({**p, "openGrid": {"way": "sum", "words": {"2S-D": "TU", "H1-2": "V"}}})[0]
    assert "no line has a label" in open_grid.faults({**p, "offGrid": [{**p["offGrid"][0], "label": "2S-D"}]})[0]

    # a fill gives them by the name and "-word", in any order
    fill = {"H1-2-word": {"answer": "V"}, "2S-D-word": "tu", **{f"{k}-across": "/".join(row) for k, row in enumerate(rows, 1)}}
    solved = copy.deepcopy(p)
    assert apply_solution.loose_fill(solved, fill)[1] == [] and set(fill) == {f"{k}-across" for k in range(1, 5)}
    assert solved["openGrid"] == {"way": "sum", "words": {"2S-D": "TU", "H1-2": "V"}}
    assert [m for m in puzzle_schema.validate(solved) if "openGrid" in m] == []
    assert any("openGrid" in m for m in puzzle_schema.validate({**solved, "openGrid": {"way": "sum", "words": {"2S-D": "tu"}}}))
    assert "for each name" in apply_solution.loose_fill(copy.deepcopy(p), {**fill, "2S-D-word": "TU"})[1][0]
    unsaid = {k: v for k, v in p.items() if k != "runningClues"}
    assert "2S-D-word: only the squares" in apply_solution.loose_fill(unsaid, {**fill, "2S-D-word": "TU"})[1][0]
    assert "Give each of the 2 words by its label, \"2S-D-word\"" in solve_packet.open_way(p)


def test_a_line_of_a_string_reads_on_from_row_to_row_and_from_column_to_column():
    body, why = typed.open_puzzle(["...", "..."], {(0, 0): 1, (1, 2): 2}, {"unnumbered-1": ("A", None), "unnumbered-2": (
        "B", None)}, "Each row is joined to the next.", ("joined to the next", "string"))
    p = {"dimensions": {"cols": 3, "rows": 2}, **body}
    assert why is None and p["squareLabels"] == [["1", "", ""], ["", "", "2"]] and open_grid.faults(p) == []
    for e, letters in zip(p["entries"], ("ABC", "DEF")):
        e["solution"] = letters
    for item, answer in zip(p["offGrid"], ("BCDE", "DBE")):
        item["solution"] = answer
    assert open_grid.faults(p) == []
    p["offGrid"][0]["solution"] = "FA"
    assert open_grid.faults(p) == ["openGrid: line 1: FA does not read across or down in the grid"]


def test_a_string_leaves_out_a_row_and_a_column_cut_off_and_takes_two_letters_that_are_read_both_ways():
    body, why = typed.open_puzzle(["#bb", "r..", "r.."], {}, {f"unnumbered-{n}": ("A", None) for n in range(1, 4)},
                                  "Each row is joined to the next.", ("joined to the next", "string"))
    p = {"dimensions": {"cols": 3, "rows": 3}, "preambleGrants": [{"grants": ["fullSquares"], "words": "joined"}], **body}
    assert why is None and open_grid.faults(p) == []
    at = {(e["position"]["x"], e["position"]["y"]): e for e in p["entries"]}
    for (x, y), word, split in (((1, 0), "XY", None), ((0, 1), "P", None), ((1, 1), "ABC", "AB/C"), ((0, 2), "Q", None),
                                  ((1, 2), "DE", None)):
        at[x, y].update({"solution": word, **({"split": split} if split else {})})
    assert open_grid.strung(p) == {"across": [(1, 1), (2, 1), (1, 2), (2, 2)], "down": [(1, 1), (1, 2), (2, 1), (2, 2)]}
    for item, answer in zip(p["offGrid"], ("ABC", "DE", "ABDCE")):
        item["solution"] = answer
    assert open_grid.faults(p) == []
    laid = {"1-across": ["X", "Y"], "2-across": ["P"], "3-across": ["AB", "C"], "4-across": ["Q"], "5-across": ["D", "E"]}
    assert full_squares.worked_out(p, laid) == ([{"x": 1, "y": 1, "holds": "AB"}], None)
    p["offGrid"][0]["solution"] = "PABC"                    # the P is in the column cut off
    assert "line 1: PABC does not read" in open_grid.faults(p)[-1]
    p["offGrid"][0]["solution"] = "BC"                      # half of the pair
    assert "that no line runs through both across and down: [(1, 1)]" in open_grid.faults(p)[0]


def test_the_words_of_a_cyclic_line_go_round_it_from_any_square():
    rows = ("TCA", "GOD")       # rings of three one-letter words down would say nothing: the rows alone are read here

    def line(label, answer, **more):
        return {**more, "label": label, "clue": {"text": "x"}, "solution": answer}
    p = {"dimensions": {"cols": 3, "rows": 2}, "lightPaths": "line", "openGrid": {"way": "cyclic"}, "looseClues": True,
         "squareLabels": [[""] * 3] * 2, "edgeLabels": {"left": {"labels": ["A", "B"]}},
         "entries": [{**e, "solution": row} for e, row in zip(open_grid.row_entries(["..."] * 2), rows)],
         "offGrid": [line("A", "CAT", heading="Across"), line("B1", "O"), line("B2", "D"), line("B3", "G")]}
    assert open_grid.faults(p) == []
    p["offGrid"][0]["label"] = "AR"     # the words, not the letters of a word, stand in reverse: C, A, T as T, A, C
    assert open_grid.faults(p) == ["openGrid: AR across: C A T does not go round TCA"]
    p["offGrid"][0]["solution"] = "TAC"
    assert open_grid.faults(p) == []
    p["offGrid"][1]["solution"], p["offGrid"][2]["solution"] = "D", "O"
    assert open_grid.faults(p) == ["openGrid: B1 across: D O G does not go round GOD"]
    p["offGrid"][3]["label"] = "C3"
    assert open_grid.faults(p) == ["openGrid cyclic: C3 across names no line by the letter at its edge",
                                   "openGrid cyclic: B across has not its three clues, or one line for them all"]


def test_a_line_of_a_dial_reads_under_the_arrow_once_its_discs_are_turned():
    def line(label, answer, **more):
        return {**more, "label": label, "clue": {"text": "x"}, "solution": answer}
    p = {"dimensions": {"cols": 4, "rows": 3}, "lightPaths": "line", "openGrid": {"way": "dial"}, "looseClues": True,
         "board": {"shape": "round", "arrow": True}, "squareLabels": [[""] * 4] * 3, "entries": [
             {**e, "solution": row.replace("/", ""), "split": row}
             for e, row in zip(open_grid.row_entries(["...."] * 3), ("C/D/O/B", "A/O//U", "T/N/E/G"))],
         "offGrid": [line("Already set", "CAT"), line("1R 1R 1R", "BUG"), line("2L 2L 2L", "DON"), line("5L 1L 1R", "OT")]}
    assert open_grid.faults(p) == [] == puzzle_integrity.board_faults(p)
    p["offGrid"][1]["label"] = "1L 1R 1R"
    assert open_grid.faults(p)[0] == "openGrid: line 2: BUG is not under the arrow, which shows DUG"
    p["offGrid"][1]["label"] = "1R 1R"
    assert open_grid.faults(p) == ["openGrid dial: line 2: 2 turns for 3 discs"]
    p["offGrid"][1]["label"] = "one right"
    assert open_grid.faults({**p, "board": {"shape": "round"}}) == [
        "openGrid dial: the discs are a round board with an arrow, each of as many squares",
        "openGrid dial: line 2: 'one right' is not a list of turns"]


def test_squares_left_empty_are_filed_from_the_rows_and_read_past():
    p = {**blank("either", "GAS", "SE"), "fullSquares": [], "preamble": "Leave some squares empty",
         "preambleGrants": [{"grants": ["fullSquares"], "words": "Leave some squares empty"}]}
    rows = {"1-across": "G/A//S", "2-across": "EXXE"}
    squares, why = apply_solution.find_squares(p, rows, {})
    assert squares == [{"x": 2, "y": 0, "empty": True}] and not why
    assert "does not read" in str(open_grid.faults({**p, "offGrid": [{"clue": {}, "solution": "GAXS"}], "entries": [
        apply_solution.with_split(p, e, rows[f"{e['number']}-across"]) for e in p["entries"]]}))
    p["fullSquares"] = squares
    p["entries"] = [apply_solution.with_split(p, e, rows[f"{e['number']}-across"]) for e in p["entries"]]
    assert open_grid.faults(p) == [] == full_squares.problems(p)
    assert apply_solution.find_squares({**p, "fullSquares": []}, {**rows, "2-across": "E/XX/X/E"}, {})[1]


def headed(rows, numbers, lines, way="heading", **options):
    """A page of ordinary lights that prints no bars: `rows` the letters of each row ("CA/T": a square between two strokes),
    `numbers` {(column, row): number}, `lines` (heading or None, number, answer)."""
    parts = [row.split("/") if "/" in row else list(row) for row in rows]
    names = [[str(numbers.get((x, y), "")) for x in range(len(parts[0]))] for y in range(len(rows))]
    p = {"dimensions": {"cols": len(parts[0]), "rows": len(rows)}, "lightPaths": "line", "looseClues": True,
         "openGrid": {"way": way, **options}, "squareLabels": names, "entries": open_grid.row_entries(["." * len(parts[0])] * len(rows)),
         "offGrid": [{**({"heading": at} if at else {}), "label": n, "clue": {"text": "A clue", "enumeration": str(len(answer))},
                      "solution": answer} for at, n, answer in lines]}
    for e, row in zip(p["entries"], parts):
        e["solution"] = "".join(row)
        if any(len(part) != 1 for part in row):
            e["split"] = "/".join(row)
    return p


SMALL = ("CATS", "OXAP", "DOGY", "EXSX")
AT = {(0, 0): 1, (3, 0): 2, (0, 2): 3}
SMALL_LINES = [("Across", "1", "CAT"), (None, "3", "DOG"), ("Down", "1", "CODE"), (None, "2", "SPYX")]


def test_a_heading_line_goes_the_way_of_its_list_and_no_other():
    assert open_grid.faults(headed(SMALL, AT, SMALL_LINES)) == [] == puzzle_integrity.loose_faults(headed(SMALL, AT, SMALL_LINES))
    for k, answer in ((1, "GOD"), (2, "CATS"), (3, "SC"), (0, "CATSO")):     # back, across, over the edge, on to the next row
        p = headed(SMALL, AT, SMALL_LINES)
        p["offGrid"][k]["solution"] = answer
        assert open_grid.faults(p) == [f"openGrid: {p['offGrid'][k]['label']}: {answer} does not read from its number in the grid"]
    twice = headed(SMALL, AT, [*SMALL_LINES[:2], (None, "3", "DO"), *SMALL_LINES[2:]])
    assert "2 lines at 3 across" in open_grid.faults(twice)[0]
    over = headed(SMALL, {**AT, (1, 0): 4}, [*SMALL_LINES[:2], (None, "4", "ATS"), *SMALL_LINES[2:]])
    assert open_grid.faults(over) == ["openGrid: 1 and 4 run across over one square"]
    assert "winding" not in puzzle_tags.tags({**headed(SMALL, AT, SMALL_LINES), "preamble": ""})
    assert "takes no `stops`" in open_grid.faults(headed(SMALL, AT, SMALL_LINES, stops=True))[0]


def test_a_heading_line_stops_at_a_printed_bar():
    p = headed(SMALL, AT, SMALL_LINES)
    p["bars"] = ["..r.", "....", "....", "...."]
    assert not any("does not read" in why for why in open_grid.faults(p))
    p["bars"] = [".r..", "b...", "....", "...."]
    said = open_grid.faults(p)
    assert any("1: CAT does not" in why for why in said) and any("1: CODE does not" in why for why in said)


def test_a_heading_page_whose_list_has_no_headings_takes_a_line_either_way():
    lines = [(None, n, answer) for _, n, answer in SMALL_LINES]
    assert open_grid.faults(headed(SMALL, AT, lines)) == []
    p = headed(SMALL, AT, lines)
    p["offGrid"][2]["solution"] = "CATS"
    assert open_grid.faults(p) == ["openGrid: 1: CAT and CATS run the same way from one number"]
    assert "3 lines at 1" in open_grid.faults(headed(SMALL, AT, [*lines, (None, "1", "CA")]))[0]


def test_bars_named_last_in_a_long_list_of_things_to_put_in_are_bars_to_add():
    long = "Insert every small number, the right way up and in the usual corner of the square that it belongs to, as well as {}."
    assert puzzle_integrity.added_bars_faults({"barsToAdd": True, "preamble": long.format("bars")}) == []
    assert puzzle_integrity.added_bars_faults({"barsToAdd": True, "preamble": long.format("letters")})


def test_a_page_that_prints_no_preamble_may_leave_its_bars_to_be_added():
    page = {"barsToAdd": True, "noPreamble": True}    # Listener 3094
    assert puzzle_integrity.added_bars_faults(page) == []
    assert puzzle_integrity.added_bars_faults({"barsToAdd": True})
    assert puzzle_integrity.added_bars_faults({**page, "preamble": "Every answer must be reversed."})


def test_a_line_that_stops_does_not_go_on_over_an_edge():
    # 3 reads back along its row, on over the edge
    for way in ("cardinal", "straight"):
        lines = [(None, "3", "DYGO"), (None, "1", "CODE")]
        assert open_grid.faults(headed(SMALL, AT, lines, way)) == []
        assert open_grid.faults(headed(SMALL, AT, lines, way, stops=True)) == [
            "openGrid: 3: DYGO does not read from its number in the grid"]
    assert open_grid.runs("straight", (0, 0), 3, (4, 4), True) == [
        [(0, 0), (1, 0), (2, 0)], [(0, 0), (0, 1), (0, 2)], [(0, 0), (1, 1), (2, 2)]]
    assert "not past an edge" in solve_packet.open_way(headed(SMALL, AT, lines, "straight", stops=True))


def test_a_line_reads_a_square_of_two_letters_and_past_one_left_empty_where_the_preamble_grants_them():
    words = "Some squares take two letters"
    p = {**headed(("C/AR/T/S", "O/X//P", "D/O/G/Y", "E/X/S/X"), AT, [("Across", "1", "CART"), (None, "3", "DOG"), ("Down", "1", "CODE"),
                                                                      (None, "2", "SPYX")]),
         "preamble": words, "preambleGrants": [{"grants": ["fullSquares"], "words": words}], "fullSquares": []}
    assert open_grid.faults(p) == [] and not open_grid.placeable(p)
    rows = {f"{e['number']}-across": e.get("split") or e["solution"] for e in p["entries"]}
    squares, why = apply_solution.find_squares(p, rows, {})
    assert squares == [{"x": 1, "y": 0, "holds": "AR"}, {"x": 2, "y": 1, "empty": True}] and not why
    assert full_squares.problems({**p, "fullSquares": squares}) == []
    assert not open_grid.placeable({**headed(SMALL, AT, SMALL_LINES), "blocksToAdd": True})     # a count is not of squares there
    p["offGrid"][0]["solution"] = "CAR"     # a line ends with a whole square, not in the middle of one
    assert open_grid.faults(p) == []
    p["offGrid"][0]["solution"] = "CA"
    assert "1: CA does not read" in open_grid.faults(p)[0]
    p = headed(("C/A/T/SO", "O/X/A/P", "D/O/G/Y", "E/X/S/X"), AT, SMALL_LINES[:3])
    assert "no line runs through to show it: [(3, 0)]" in open_grid.faults(p)[0]


def test_the_numbers_a_diagram_leaves_out_go_along_the_rows_in_turn():
    lines = [("Across", "1", "CAT"), (None, "4", "DOG"), ("Down", "1", "CODE"), (None, "2", "TAGS"), (None, "3", "SPYX")]
    p = headed(SMALL, {(0, 0): 1, (0, 2): 4}, lines, unprinted=True)
    assert open_grid.faults(p) == [] and open_grid.in_order(p, {(x, y): ch for y, row in enumerate(SMALL) for x, ch in enumerate(row)}) == (
        {1: (0, 0), 2: (2, 0), 3: (3, 0), 4: (0, 2)}, None)
    assert "none or two such numbers printed" in open_grid.faults(headed(SMALL, {(0, 0): 1, (0, 2): 4}, lines))[0]
    swapped = copy.deepcopy(p)
    swapped["offGrid"][3]["solution"], swapped["offGrid"][4]["solution"] = "SPYX", "TAGS"
    assert "3 has no square after" in open_grid.faults(swapped)[0]
    lost = copy.deepcopy(p)
    lost["offGrid"][3]["solution"] = "TANS"
    assert open_grid.faults(lost) == ["openGrid: 2: TANS does not read from one square of the grid"]
    assert "2 has no square after" in open_grid.faults(headed(SMALL, {(3, 3): 1, (0, 2): 4}, lines, unprinted=True))[0]
    assert "prints some" in open_grid.faults(headed(SMALL, {}, lines, unprinted=True))[0]
    assert "along the rows in turn" in solve_packet.open_way(p) and not open_grid.placeable(p)
    # four directions: 2 goes down, 3 back along the top row, 4 up
    turned = headed(SMALL, {(0, 0): 1, (0, 3): 4}, [("Across", "1", "CAT"), (None, "3", "STAC"), ("Down", "2", "TAGS"), (None, "4", "EDOC")],
                    "cardinal", stops=True, unprinted=True)
    assert open_grid.faults(turned) == []


FULL = ("ABCDE", "FGHIJ", "KLMNO", "PQRST", "UVWXY")


def starred(*paths):
    """FULL, a line across each row from its number, and lines named a, b ... along `paths`."""
    p = headed(FULL, {(0, y): y + 1 for y in range(5)}, [("Across" if not y else None, str(y + 1), row) for y, row in enumerate(FULL)]
               + [("Set A" if not k else None, "abcdefgh"[k], "".join(FULL[y][x] for x, y in run)) for k, run in enumerate(paths)])
    for item, run in zip(p["offGrid"][5:], paths):
        item["path"] = " ".join(f"{x},{y}" for x, y in run)
    return p


COLUMNS = [[(x, y) for y in range(5)] for x in range(5)]


def test_a_line_of_a_heading_page_with_no_number_states_its_squares_and_proves_them():
    p = starred(*COLUMNS)
    assert [item["label"] for item in open_grid.free_lines(p)] == ["a", "b", "c", "d", "e"] and open_grid.faults(p) == []
    said = solve_packet.open_way(p)
    assert "The lines a, b, c, d, e start at no number" in said and '"path"' in said
    p["offGrid"][5]["path"] = "0,0 0,1 0,2 0,3 1,3"
    assert "a AFKPU: does not read along its path" in open_grid.faults(p)[0]
    del p["offGrid"][5]["path"]
    assert "its path has 0 squares" in open_grid.faults(p)[0]
    one = starred(COLUMNS[0])
    assert any("too few to prove a fill" in why for why in open_grid.faults(one))
    p = starred(*COLUMNS)
    p["offGrid"][0]["path"] = "0,0 1,0 2,0 3,0 4,0"     # one that reads from its number states none
    assert "states no rule" in open_grid.faults(p)[0]


def test_lines_that_start_at_printed_marks_pay_for_which_mark_alone():
    """Listener 4059: "Asterisks indicate the starting points for the Set 1 answers, but those for Set 2 answers must be deduced"."""
    words = "Asterisks indicate the starting points for the Set A answers"

    def page(**change):
        p = starred(*COLUMNS)
        return {**p, "preamble": f"{words}.", "marked": [{"x": x, "y": 0, "text": "*"} for x in range(5)],
                "openGrid": {"way": "heading", "starred": {"heading": "Set A", "mark": "*", "words": words}}, **change}
    asked, kept = [], open_grid.unproved
    try:
        open_grid.unproved = lambda names, laid, total, own, *rest: asked.append((total, own)) or kept(names, laid, total, own, *rest)
        assert open_grid.faults(page()) == [] == open_grid.faults(page(openGrid={"way": "heading"}))
    finally:
        open_grid.unproved = kept
    (marked, own), (free, each) = asked
    assert round(free - marked, 6) == round(5 * open_grid.log2(25) - open_grid.log2(120), 6) and round(each[0] - own[0], 6) == round(open_grid.log2(25), 6)
    assert "one line at each" in solve_packet.open_way(page())
    assert "5 lines under 'Set A', and 1 squares print '*'" in open_grid.faults(page(marked=[{"x": 0, "y": 0, "text": "*"}]))[0]
    assert "starts at 0,0, which prints no '*'" in open_grid.faults(page(marked=[{"x": x, "y": 1, "text": "*"} for x in range(5)]))[0]
    assert "by words of its preamble" in open_grid.faults(page(preamble="Another."))[0]
    p = page()
    p["offGrid"][6]["path"] = p["offGrid"][5]["path"]
    assert any("which prints no '*' of its own" in why for why in open_grid.faults(p))


def test_a_line_takes_part_of_a_full_square_where_the_clues_count_squares():
    """Listener 3451: HOLY WAR and RAWHEAD cross at HOLYHEAD, "for the number of squares given in parentheses"."""
    words = "Dots should be placed in squares which are required to contain more than one letter"

    def page(across=("HOLYWAR", "4"), down=("RAWHEAD", "4"), said=f"They run for the number of squares given in parentheses. {words}."):
        lines = [{"label": "1", "clue": {"text": "x", "enumeration": across[1]}, "solution": across[0]},
                 {"label": "2", "clue": {"text": "y", "enumeration": down[1]}, "solution": down[0]}]
        return {"preamble": said, "openGrid": {"way": "cardinal", "partSquares": words}, "dimensions": {"cols": 5, "rows": 5},
                "squareLabels": [["1" if (x, y) == (0, 3) else "2" if (x, y) == (0, 0) else "" for x in range(5)] for y in range(5)],
                "offGrid": lines, "entries": []}
    letters = {(0, 3): "HOLYHEAD", (1, 3): "W", (2, 3): "A", (3, 3): "R", (0, 0): "R", (0, 1): "A", (0, 2): "W"}
    assert open_grid.part_faults(page(), letters) == [] == open_grid.laid_faults(page(), letters)
    assert "over 7 squares" in open_grid.part_faults(page(across=("HOLYWAR", "7")), letters)[0]
    assert "not every letter of which a line takes" in open_grid.part_faults(page(), {**letters, (0, 3): "HOLYHEADS"})[0]
    assert "holds WAX by one line, which may be cut another way" in open_grid.part_faults(page(across=("HOLYWAXAR", "4")), {**letters, (1, 3): "WAX"})[0]
    assert open_grid.cuts({(1, 0): "E"}, [(0, 0), (1, 0), (2, 0)], "CARMEN") == 1 < open_grid.cuts({(2, 0): "N"}, [(0, 0), (1, 0), (2, 0)], "CARMEN")
    assert "counts squares" in open_grid.part_faults(page(said=words), letters)[0]
    assert "no count" in open_grid.part_faults(page(across=("HOLYWAR", None)), letters)[0]


def test_full_squares_hold_a_list_where_the_clues_count_letters():
    """Listener 3638: every president has one square, and a line may take part of a name."""
    words = "squares need to accommodate several letters, comprising all members (no duplicates) of a famous list"
    names = sorted(open_grid.MEMBERS["presidents"])

    def page(**change):
        return {"preamble": f"37 {words}.", "openGrid": {"way": "cardinal", "partSquares": words}, "dimensions": {"cols": 37, "rows": 1},
                "preambleGrants": [{"words": words, "grants": ["fullSquares"]}], "squareLabels": [[str(k) for k in range(1, 38)]],
                "offGrid": [{"label": str(k), "clue": {"text": "x", "enumeration": str(len(name))}, "solution": name}
                            for k, name in enumerate(names, 1)], "entries": [], "lightPaths": "line", "looseClues": True, **change}
    letters = {(x, 0): name for x, name in enumerate(names)}
    assert open_grid.part_page_faults(page()) == [] == open_grid.part_faults(page(), letters)
    assert "36 members of a list of 37" in open_grid.part_faults(page(), {**letters, (0, 0): "BUSH"})[0]
    assert "no member of the list" in open_grid.part_faults(page(), {**letters, (0, 0): "GORE"})[0]
    short = page()
    short["offGrid"][0]["solution"] = names[0][:-1]
    assert "not every letter of which a line takes" in open_grid.part_faults(short, letters)[0]
    short["offGrid"][0]["solution"] = "ZEBRA"
    assert "does not read from its number in the grid" in open_grid.part_faults(short, letters)[0]
    for wrong in (page(preamble="Another."), page(openGrid={"way": "either", "partSquares": words}),
                  page(openGrid={"way": "cardinal", "partSquares": "squares need to accommodate several letters"})):
        assert "`partSquares` is of a `cardinal` page" in open_grid.part_page_faults(wrong)[0]
        assert any("`partSquares` is of" in why for why in open_grid.faults(wrong))
    assert "goes with a `fullSquares` grant" in open_grid.part_page_faults(page(preambleGrants=[]))[0]


def test_two_lines_make_each_body_between_them():
    """Listener 3634: a line across and a line down each take part of a body, and the bodies stand in order from the Sun."""
    words = "drawing the various bodies, the relative positions of which can be confirmed with compasses"
    at = {"PLUTO": (11, 0), "NEPTUNE": (9, 1), "URANUS": (6, 2), "JUPITER": (3, 5), "EARTH": (3, 7), "SATURN": (8, 7), "VENUS": (1, 8),
          "MARS": (5, 8), "MERCURY": (2, 10), "SUN": (0, 11)}
    letters, answers = {sq: body for body, sq in at.items()}, ["UNX", "QS"]
    letters |= {(1, 11): "X", (0, 10): "Q"}
    for body, (x, y) in at.items():
        if body != "SUN":
            cut = {"VENUS": 1, "URANUS": 3, "NEPTUNE": 3}.get(body, 2)     # XUR reads in SATURN too, and XNE at both ends of NEPTUNE
            below = "Z" if body == "URANUS" else "Q"      # NUSQ reads in VENUS too
            letters |= {(x - 1, y): "X", (x, y + 1): below}
            answers += ["X" + body[:cut], body[cut:] + below]

    def page(answers=answers, **change):
        return {"preamble": f"Solvers finish by {words}.", "openGrid": {"way": "either", "partSquares": words}, "dimensions": {"cols": 12, "rows": 12},
                "preambleGrants": [{"words": words, "grants": ["fullSquares"]}], "entries": [],
                "offGrid": [{"label": str(k), "clue": {"text": "x", "enumeration": str(len(a))}, "solution": a} for k, a in enumerate(answers)], **change}
    assert open_grid.part_page_faults(page()) == [] == open_grid.split_faults(page(), letters)
    assert "holds SUN, which no two lines" in open_grid.split_faults(page(["NX", *answers[1:]]), letters)[0]
    assert "ZEBRA does not read across or down" in open_grid.split_faults(page(["ZEBRA", *answers[1:]]), letters)[0]
    swapped = {**letters, at["MARS"]: "EARTH", at["EARTH"]: "MARS"}
    assert "in the order of their orbits" in open_grid.split_faults(page(), swapped)[0]
    assert "`partSquares` is of" in open_grid.part_page_faults(page(openGrid={"way": "cardinal", "partSquares": words}))[0]


def test_a_label_that_prints_each_square_of_a_line_leaves_nothing_to_choose():
    """Listener 2459: "B 7.6.9.1.8" is the column, then the row of each letter in turn."""
    edges = {"top": {"labels": list("ABC")}, "left": {"labels": ["1", "2", "3"]}}

    def page(path="1,0 1,2 1,1", label="B 1.3.2"):
        return {"preamble": "", "squareLabels": [[""] * 3 for _ in range(3)], "dimensions": {"cols": 3, "rows": 3}, "lightPaths": "line",
                "looseClues": True, "openGrid": True, "edgeLabels": edges,
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 3, "clue": {"lines": []},
                             "solution": ch, "split": f"/{ch}/"} for y, ch in enumerate("CTA")],
                "offGrid": [{"label": label, "clue": {"text": "x"}, "solution": "CAT", "path": path}]}
    assert open_grid.printed_path(page(), page()["offGrid"][0]) == [(1, 0), (1, 2), (1, 1)]
    assert open_grid.printed_path(page(), page(label="B 1.3")["offGrid"][0]) is None        # a row short: the fill lays it
    assert open_grid.printed_path(page(), page(label="D 1.3.2")["offGrid"][0]) is None      # no such column
    assert open_grid.faults(page()) == []
    assert any("squares its label prints" in why for why in open_grid.faults(page(label="B 1.2.3")))


def test_a_label_that_names_barred_lights_leaves_nothing_to_choose():
    """Listener 782: "14A, 32U, 3D" is the light across from 14, the one down from 32 backwards, then the one down from 3."""
    marks = {(0, 0): "1", (1, 0): "2", (2, 0): "3", (0, 1): "4", (0, 2): "5"}
    rows = ["CAT", "DOG", "EMU"]

    def page(lines=(("1A, 2D", "CATAOM"), ("(b)\u2020 5B, 3U", "UMEUGT"), ("1D", "CDE")),
             paths=("0,0 1,0 2,0 1,0 1,1 1,2", "2,2 1,2 0,2 2,2 2,1 2,0", "0,0 0,1 0,2")):
        return {"preamble": "", "squareLabels": [[""] * 3 for _ in range(3)], "dimensions": {"cols": 3, "rows": 3}, "lightPaths": "line",
                "looseClues": True, "openGrid": {"ownNames": True, "lightRefs": True}, "bars": ["..."] * 3,
                "marked": [{"x": x, "y": y, "text": name} for (x, y), name in marks.items()],
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 3, "clue": {"lines": []},
                             "solution": row} for y, row in enumerate(rows)],
                "offGrid": [{"label": label, "clue": {"text": "x", "enumeration": ",".join(["3"] * (len(word) // 3))},
                             "solution": word, "path": path} for (label, word), path in zip(lines, paths)]}
    puzzle = page()
    assert open_grid.names_lights(puzzle)
    for item in puzzle["offGrid"]:
        assert open_grid.printed_path(puzzle, item) == [tuple(map(int, sq.split(","))) for sq in item["path"].split()]
    assert open_grid.faults(puzzle) == []
    # an altered answer is still refused: a letter its crossing contradicts, and one letter too few
    assert open_grid.faults(page(lines=(("1A, 2D", "CATBOM"), ("(b)\u2020 5B, 3U", "UMEUGT"), ("1D", "CDE"))))
    assert open_grid.faults(page(lines=(("1A, 2D", "CATAO"), ("(b)\u2020 5B, 3U", "UMEUGT"), ("1D", "CDE"))))
    # so is a line run elsewhere than its label prints, even one that spells the same letters
    assert any("squares its label prints" in why for why in open_grid.faults(page(lines=(("4A, 2D", "CATAOM"), ("(b)\u2020 5B, 3U", "UMEUGT"), ("1D", "CDE")))))
    # and a label that names no light of the diagram is never left to the fill
    odd = page(lines=(("9A, 2D", "CATAOM"), ("(b)\u2020 5B, 3U", "UMEUGT"), ("1D", "CDE")))
    assert not open_grid.names_lights(odd)
    assert any("`lightRefs`" in why for why in open_grid.faults(odd))


def test_a_clue_that_is_its_lights_in_brackets_is_answered_by_the_grid():
    """Listener 943: "[6a-12d]" is answered by those lights end to end, and "See 6a" has no answer of its own."""
    rows = ["CAT", "DOA", "EMC"]
    held = {(x, y): ch for y, row in enumerate(rows) for x, ch in enumerate(row)}

    def page(*lines):
        return {"squareLabels": [[""] * 3 for _ in rows], "openGrid": {"ownNames": True}, "bars": ["..."] * 3,
                "marked": [{"x": x, "y": y, "text": name} for x, y, name in ((0, 0, "1"), (1, 0, "2"), (2, 0, "3"), (0, 1, "4"), (0, 2, "5"))],
                "offGrid": [{**({"label": label} if label else {}), "clue": {"text": text}} for label, text in lines]}
    given = page((None, "[1a-2d]"), ("2d", "See 1a"), (None, "[5b-3u-4a]"), ("3u", "See 5b."))
    given["offGrid"][1]["group"] = ["2-offgrid", "4-offgrid"]       # two pointers once taken for one answer
    puzzle = open_grid.as_light_refs(given)
    assert puzzle["openGrid"] == {"ownNames": True, "lightRefs": True}
    assert [item.get("noAnswer") for item in puzzle["offGrid"]] == [None, True, None, True] and "group" not in puzzle["offGrid"][1]
    assert open_grid.light_refs_answers(puzzle, held) == (
        {"1-offgrid": "CATAOM", "3-offgrid": "CMECATDOA"},
        {"1-offgrid": "0,0 1,0 2,0 1,0 1,1 1,2", "3-offgrid": "2,2 1,2 0,2 2,2 2,1 2,0 0,1 1,1 2,1"}, None)
    # a light is the same as another only where the grid has it so
    same = open_grid.as_light_refs(page((None, "[1a]"), ("3d", "Same as 1a")))
    assert same["offGrid"][1]["noAnswer"] and "TAC" in open_grid.light_refs_answers(same, held)[2]
    assert open_grid.light_refs_answers(same, {**held, (0, 0): "T", (2, 0): "T", (2, 1): "A", (2, 2): "T"})[0] == {"1-offgrid": "TAT"}
    # a pointer at a line that does not run through its light, a light the diagram has not, or words: no such page
    for lines in (((None, "[1a]"), ("2d", "See 1a")), ((None, "[1a-9d]"),), ((None, "[1a]"), (None, "Feline"))):
        assert open_grid.as_light_refs(page(*lines)) is None


def stepping_page(headings=("ADDITION", "SUBTRACTION"), labels=("1,1", "1,2R", "1,3", "1,4", "1,1-2"), top=("1(2)", "2(2)", "3(3)", "4(1)"),
                  example="'addition 1, 1' will be entered in 1, 1; 3, 4; 2, 2; 4, 3", **change):
    """A page like Listener 1929's, unsolved: four lines add the increments from the first column, and one takes them away from 1,1."""
    first = {0: headings[0], 4: headings[1]}
    return {"preamble": "The positions of subsequent letters are derived by the addition or subtraction of the appropriate increments (x\u2032, y\u2032). "
                        f"A four-lettered {example} respectively. R = reversed.",
            "squareLabels": [[""] * 4 for _ in range(4)], "dimensions": {"cols": 4, "rows": 4}, "lightPaths": "line", "looseClues": True, "openGrid": True,
            "edgeLabels": {"top": {"labels": list(top)}, "left": {"labels": ["1(3)", "2(1)", "3(2)", "4(2)"]}},
            "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 4, "clue": {"lines": []}, "solution": row}
                        for y, row in enumerate(("ABCD", "EFGH", "IJKL", "MNOP"))],
            "offGrid": [{**({"heading": first[k]} if first.get(k) else {}), "label": label, "clue": {"text": "x"}} for k, label in enumerate(labels)], **change}


STEPPED_TOLD = {"1-offgrid": "AOFL", "2-offgrid": "PBKE", "3-offgrid": "ICNH", "4-offgrid": "MGJD", "5-offgrid": "AGD"}
STEPPED_LAID = {"1-offgrid": ("AOFL", "0,0 2,3 1,1 3,2"), "2-offgrid": ("EKBP", "0,1 2,2 1,0 3,3"), "3-offgrid": ("ICNH", "0,2 2,0 1,3 3,1"),
                "4-offgrid": ("MGJD", "0,3 2,1 1,2 3,0"), "5-offgrid": ("AGD", "0,0 2,1 3,0")}


def stepped_page(**change):
    """stepping_page with its answers filed."""
    page = stepping_page(**change)
    for (cid, item), word in zip(open_grid.off_grid(page), STEPPED_TOLD.values()):
        run, path = STEPPED_LAID[cid]
        item.update(solution=run, path=path, **({"alteration": {"from": word, "steps": [{"op": "reversal"}]}} if run != word else {}))
    return page


def test_answers_step_about_the_grid_by_the_increments_at_its_edges():
    """Listener 1929: a label gives the first square and the increments of each square's column and row the next, whichever way its list goes."""
    letters = {(k % 4, k // 4): ch for k, ch in enumerate("ABCDEFGHIJKLMNOP")}

    def why(told=None, **change):
        return open_grid.stepped_lines(stepping_page(**change), letters, {**STEPPED_TOLD, **(told or {})})[1]
    assert open_grid.stepped_lines(stepping_page(), letters, STEPPED_TOLD) == (STEPPED_LAID, None)
    # the answers
    assert "AOFK does not read along the increments from 1,1, where the solution has AOFL" in why({"1-offgrid": "AOFK"})
    assert "5-offgrid: AOF does not read" in why({"5-offgrid": "AOF"})                  # what the increments added would spell
    assert "EKBP does not read backwards" in why({"2-offgrid": "EKBP"})                 # as entered, where the label has R
    assert "HNCI does not read along" in why({"3-offgrid": "HNCI"})                     # reversed, where it has none
    assert "runs through 1 squares of the printed solution: [(3, 0)]" in why({"4-offgrid": "MGJ", "5-offgrid": "AG"})
    # what the page prints
    assert "no `heading`" in why(headings=(None, "SUBTRACTION")) and "no `heading`" in why(headings=("Addition or subtraction", "SUBTRACTION"))
    assert "5-offgrid: AGD does not read" in why(headings=("ADDITION", None))           # the list above it runs on
    assert "1-offgrid: AOFL does not read" in why(headings=("SUBTRACTION", "ADDITION"))
    assert "preamble's example" in why(top=("1(2)", "2(2)", "3(3)", "4(2)"), example="'addition 4, 1' will be entered in 4, 1; 1, 4; 3, 2; 2, 3")
    assert "preamble's example" in why(example="'subtraction 1, 1' will be entered in 1, 1; 3, 4; 2, 2; 4, 3")
    assert "for each of 4 at the top" in why(top=("1(2)", "2(2)", "3(3)")) and "at the top" in why(top=("1(2)", "3(3)", "2(2)", "4(1)"))
    assert "for each of 4 at the left" in why(edgeLabels={"top": stepping_page()["edgeLabels"]["top"]})
    assert "names no first square" in why(labels=("5,1", "1,2R", "1,3", "1,4", "1,1")) and "names no first square" in why(labels=("A", "1,2R", "1,3", "1,4", "1,1"))
    assert "that of 2 lines" in why(labels=("1,1", "1,2R", "1,3", "1,4", "1,1"))
    assert "does not count" in why(labels=("1,1", "1,2R", "1,3", "1,4", "1,1-3")) and "does not count" in why(labels=("1,1-2", "1,2R", "1,3", "1,4", "1,1"))
    assert why(labels=("1,1", "1,2R", "1,3", "1,4", "1,2-2"), told={"5-offgrid": "ECH"}) is None       # counted by the square, not by the R


def test_a_line_filed_on_a_page_of_increments_keeps_to_them():
    def wrong(k, **keys):
        page = stepped_page()
        page["offGrid"][k] = {key: value for key, value in {**page["offGrid"][k], **keys}.items() if value is not None}
        return open_grid.faults(page)
    assert open_grid.faults(stepping_page()) == [] == open_grid.faults(stepped_page())
    assert any("not the squares the increments lead to" in one for one in wrong(4, path="0,0 2,3 1,1"))
    assert any("not the squares the increments lead to" in one for one in wrong(4, path=None))
    assert wrong(0, solution="AOFK") != []                                              # the square holds another letter
    back = {"from": "HNCI", "steps": [{"op": "reversal"}]}
    assert any("where its label has R" in one for one in wrong(2, alteration=back))
    assert any("where its label has R" in one for one in wrong(1, alteration=None))
    assert any("where its label has R" in one for one in wrong(1, alteration={"from": "PBKF", "steps": [{"op": "reversal"}]}))
    assert any("no `heading`" in one for one in open_grid.faults(stepped_page(headings=(None, None))))
    plain = stepped_page(preamble="R = reversed.")                                      # the page's words are what lets its lines step
    assert not open_grid.steps_by_edges(plain) and open_grid.faults(plain) != []


def test_an_endless_chain_goes_round_the_one_track_its_bars_draw():
    """Listener 2459: links that overlap by two or three letters, every other one from the square its label names."""
    edges = {"top": {"labels": list("ABCD")}, "left": {"labels": ["1", "2"]}}

    def page(words=("ABCD", "EFGH", "CDEF", "GHAB"), paths=("0,0 1,0 2,0 3,0", "3,1 2,1 1,1 0,1", "2,0 3,0 3,1 2,1", "1,1 0,1 0,0 1,0"), **change):
        return {"preamble": "An endless chain of links overlapping by two or three letters.", "squareLabels": [[""] * 4 for _ in range(2)],
                "dimensions": {"cols": 4, "rows": 2}, "lightPaths": "line", "looseClues": True, "openGrid": True, "edgeLabels": edges, "bars": [".bb.", "...."],
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 4, "clue": {"lines": []}, "solution": row}
                            for y, row in enumerate(("ABCD", "HGFE"))],
                "offGrid": [{**({"label": label} if label else {}), "clue": {"text": "x"}, "solution": word, "path": path}
                            for label, word, path in zip(("1A", "2D", None, None), words, paths)], **change}
    track = [(0, 0), (1, 0), (2, 0), (3, 0), (3, 1), (2, 1), (1, 1), (0, 1)]
    assert open_grid.barred_track(page()) == track
    assert open_grid.barred_track(page(preamble="")) is None
    assert open_grid.barred_track(page(bars=[".b..", "...."])) is None      # a square open on three sides
    assert open_grid.barred_track(page(bars=[".r..", ".r.."])) is None      # two tracks
    assert open_grid.faults(page()) == []
    letters, told = dict(zip(track, "ABCDEFGH")), {f"{k}-offgrid": word for k, word in enumerate(("ABCD", "EFGH", "CDEF", "GHAB"), 1)}
    assert open_grid.track_lines(page(), letters, told) == ({f"{k}-offgrid": one["path"] for k, one in enumerate(page()["offGrid"], 1)}, None)
    assert "does not read along the track" in open_grid.track_lines(page(), letters, {**told, "1-offgrid": "BCDE"})[1]     # not from 1A
    assert "in 0 ways" in open_grid.track_lines(page(), letters, {**told, "3-offgrid": "DEF"})[1]                         # overlaps by one
    short = page(words=("ABCD", "EFGH", "DEF", "GHAB"), paths=("0,0 1,0 2,0 3,0", "3,1 2,1 1,1 0,1", "3,0 3,1 2,1", "1,1 0,1 0,0 1,0"))
    assert any("overlap by 1 letters" in why for why in open_grid.faults(short))
    moved = page(words=("BCDE", "EFGH", "CDEF", "GHAB"), paths=("1,0 2,0 3,0 3,1", "3,1 2,1 1,1 0,1", "2,0 3,0 3,1 2,1", "1,1 0,1 0,0 1,0"))
    assert any("does not start at the square its label names" in why for why in open_grid.faults(moved))


def test_two_fills_of_one_grid_put_a_letter_each_in_every_square():
    """Listener 1486: two solutions of one design, each clue's answers its light in the one and in the other."""
    said = ("The puzzle, when the 'blacks' have been filled in, is symmetrical about the centre. There are two solutions; the 'design' is the same for "
            "each solution, and the letters of the lights of each solution are to be entered respectively on the bottom right and top left of the "
            "diagonals of the squares. The clues are in sequence, starting with those across and finishing with those down.")
    answers = ["CATDOG", "TENGUN", "COTDIG", "TINGIN"]
    rows = ["CD/AO/TG", "OI//II", "TG/EU/NN"]

    def page(answers=answers, rows=rows, **change):
        lines = [{"label": "abcdef"[k], "answers": 2, "clue": {"text": "x"}, "solution": word, "alsoAnswers": [{}]} for k, word in enumerate(answers)]
        return {"preamble": said, "dimensions": {"cols": 3, "rows": 3}, "lightPaths": "line", "looseClues": True, "openGrid": {"way": "either", "twoFills": True},
                "preambleGrants": [{"words": "There are two solutions", "grants": ["fullSquares"]}], "fullSquares": [], "squareLabels": [[""] * 3] * 3,
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 3, "clue": {"lines": []},
                             **({"solution": row.replace("/", ""), "split": row} if rows else {})} for y, row in enumerate(rows or [""] * 3)],
                "offGrid": lines, **change}
    assert open_grid.faults(page()) == [] == open_grid.faults(page(rows=None))
    assert "line 2: GUNTEN is not the two letters" in open_grid.faults(page(["CATDOG", "GUNTEN", *answers[2:]]))[0]     # the fills changed over
    assert "line 1: COTDIG is not" in open_grid.faults(page([answers[2], answers[1], answers[0], answers[3]]))[0]
    assert "leave 4 lights for 3 clues" in open_grid.faults(page(answers[:3]))[0]
    assert "hold one letter" in open_grid.faults(page(rows=["CD/AO/TG", "OI//I", "TG/EU/NN"]))[0]
    assert "not symmetrical" in open_grid.faults(page(rows=["CD/AO/TG", "//II", "TG/EU/NN"]))[0]
    for wrong in (page(preamble="There are two solutions."), page(openGrid={"way": "plain", "twoFills": True})):
        assert any("`twoFills` is of an `either` page" in why for why in open_grid.faults(wrong))
    assert any("goes with a `fullSquares` grant" in why for why in open_grid.faults(page(preambleGrants=[])))
    once = page()
    del once["offGrid"][1]["alsoAnswers"]
    assert any("lines [2]" in why for why in open_grid.faults(once))

    both = page(preamble=said.replace("bottom right and top left", "top left and bottom right").replace(" and finishing with those down", ", and all have something in common"))
    assert open_grid.faults(both) == []


def test_the_blacks_of_two_fills_are_read_off_the_printed_solution():
    """Listener 1530: the grid is printed blank, and its solution's blacks place both answers of every clue."""
    page = {"openGrid": {"way": "either", "twoFills": True}, "dimensions": {"cols": 3, "rows": 3}, "offGrid": [{"clue": {"text": "x"}} for _ in range(4)]}
    grid = ["***", "*#*", "***"]
    assert open_grid.two_fill_blacks(page, [grid, grid]) == {(1, 1)}
    assert open_grid.two_fill_blacks(page, [grid, ["***", "***", "***"]]) == set()          # two readers see other blacks
    assert open_grid.two_fill_blacks(page, [["#**", "***", "***"]] * 2) == set()            # not symmetrical
    assert open_grid.two_fill_blacks({**page, "offGrid": page["offGrid"][:3]}, [grid] * 2) == set()    # a light without a clue
    assert open_grid.two_fill_blacks({**page, "openGrid": {"way": "either"}}, [grid] * 2) == set()
    held = dict(zip([(x, y) for y in range(3) for x in range(3)], ["CD", "AO", "TG", "OI", "", "II", "TG", "EU", "NN"]))
    assert open_grid.two_fill_answers(page, held) == {"1-offgrid": "CATDOG", "2-offgrid": "TENGUN", "3-offgrid": "COTDIG", "4-offgrid": "TINGIN"}


def test_each_answer_fills_a_row_in_the_one_order_that_reads_answers_down():
    """Listener 1604: the list gives no order, and three columns that read answers leave one."""
    said = ("If the horses were arranged in a certain way one of the names appeared reading downwards in a column between 1 and 1, another between 2 and 2 "
            "and another between 3 and 3. There is also an anagram of the full name beginning at the beginning of a word or ending at the end of one.")
    laid = [("TEN", 2, "a net for fish"), ("BIT", 0, "a bait, Tib"), ("ICE", 1, "nice old man")]

    def page(laid=laid, rows=("BIT", "ICE", "TEN"), **change):
        return {"preamble": said, "dimensions": {"cols": 3, "rows": 3}, "lightPaths": "line", "looseClues": True, "openGrid": {"way": "rows"},
                "squareLabels": [["1", "", ""], ["2", "", ""], ["3", "", ""]],
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 3, "clue": {"lines": []}, "solution": row}
                            for y, row in enumerate(rows)],
                "offGrid": [{"label": str(k), "clue": {"text": text}, "solution": word, "path": f"0,{y} 1,{y} 2,{y}"}
                            for k, (word, y, text) in enumerate(laid, 1)], **change}

    def wrong(**change):
        return [why for why in open_grid.faults(page(**change)) if "openGrid rows" in why]

    assert wrong() == []
    assert open_grid.mixed_in("BIT", "a bit") and open_grid.mixed_in("BIT", "orb it") and not open_grid.mixed_in("BIT", "habits")
    assert "does not say" in wrong(preamble=said.replace("downwards", "upwards"))[0] and "does not say" in wrong(preamble=said.split(". ")[0])[0]
    assert "not in the grid" in wrong(preamble=said.replace("3 and 3", "3 and 4"))[0]
    assert "takes no" in wrong(openGrid={"way": "rows", "odd": 1})[0]
    assert "holds no anagram of ICE" in wrong(laid=[*laid[:2], ("ICE", 1, "a cold thing")])[0]
    assert "is not a whole row" in wrong(laid=[*laid[:2], ("ICE", 0, "nice old man")])[0]
    assert "is not what row 2 reads" in wrong(laid=[*laid[:2], ("ICY", 1, "nice old man")])[0]
    assert "no answer reads down" in wrong(laid=[("TEN", 1, "a net"), laid[1], ("ICE", 2, "nice")], rows=("BIT", "TEN", "ICE"))[0]
    assert open_grid.row_orders(["BIT", "ICE", "TEN"], [(1, 1), (2, 2), (3, 3)]) == 1
    assert open_grid.row_orders(["AAA", "AAA"], [(1, 1)]) == 0 and open_grid.row_orders(["AA", "AA"], [(1, 1)]) == 2


def test_a_grid_that_is_not_shown_is_built_from_its_clues():
    """Listener 4230: the page prints Grid A alone, and ten clues build Grid B."""
    across, down = ["SAE", "ONS", "NATES", "IZARD", "CHEST"], ["TONIC", "INA", "AVERS", "EMS", "TAE"]
    assert open_grid.built_grids(across, down) == [(("TISAE", "ONSVM", "NATES", "IZARD", "CHEST"), (
        (2, 0), (0, 1), (0, 2), (0, 3), (0, 4), (0, 0), (1, 0), (3, 0), (4, 0), (2, 2)))]
    assert not open_grid.built_grids(["ONS", "SAE", *across[2:]], down) and not open_grid.built_grids([*across[:4], "CHEAT"], down)
    assert len(open_grid.built_grids(["AA", "AA"], ["AA", "AA"])) == 1 and len(open_grid.built_grids(["AAA", "AA", "AA"], ["AAA", "AA", "AA"])) == 2

    def page(said="Only Grid A is shown. Grid B must be constructed from its clues (normal and in the usual order).", answers=(across, down), **first):
        lines = [{"heading": "Grid A", "clue": {"text": "x"}, **first}]
        for title, words in zip(("Across", "Down"), answers):
            lines += [{"clue": {"text": "x"}, "notEntered": True, "solution": word} for word in words]
            lines[-len(words)]["heading"] = f"Grid B {title}"
        return {"preamble": said, "openGrid": {"apart": "Grid B"}, "offGrid": lines}

    assert open_grid.apart_faults(page()) == []
    assert "does not say" in open_grid.apart_faults(page(said="Only Grid A is shown."))[0]
    assert "and no others" in open_grid.apart_faults(page(notEntered=True))[0]
    assert "build no grid" in open_grid.apart_faults(page(answers=(down, across)))[0]
    assert open_grid.apart_faults({"preamble": "", "openGrid": True, "offGrid": []}) == []


def test_each_light_bends_once_and_ends_where_the_next_begins():
    """Listener 1430: a chain of lights from number to number, each with one bend, in a list of no order."""
    said = ("Every light changes direction once and only once. The last letter of each light is the initial letter of the next one. Numbers in the "
            "diagram indicate where lights start and finish. Clues are not in order, except the first one which begins at square 1.")
    laid = [("CAT", "0,0 1,0 2,1"), ("ELK", "1,2 0,1 1,1"), ("TOE", "2,1 2,2 1,2")]

    def page(laid=laid, rows=((0, "CA"), (0, "LKT"), (1, "EO")), **change):
        return {"preamble": said, "dimensions": {"cols": 3, "rows": 3}, "lightPaths": "line", "looseClues": True, "openGrid": {"way": "bends"},
                "squareLabels": [["1", "", ""], ["", "4", "2"], ["", "3", ""]],
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": x, "y": y}, "length": len(row), "clue": {"lines": []},
                             **({"solution": row} if laid else {})} for y, (x, row) in enumerate(rows)],
                "offGrid": [{"label": str(k), "clue": {"text": "x"}, "solution": word, "path": path} for k, (word, path) in enumerate(laid, 1)]
                or [{"label": "1", "clue": {"text": "x"}}], **change}

    def wrong(p):
        return [why for why in open_grid.faults(p) if "openGrid bends" in why]
    assert open_grid.faults(page(laid=())) == [] == wrong(page())
    assert any("too few to prove" in why for why in open_grid.faults(page()))       # three short words prove nothing
    for words in ("once and only once", "start and finish", "the initial letter of"):
        assert "the preamble does not say that" in wrong(page(laid=(), preamble=said.replace(words, "")))[0]
    assert "at which printed number" in wrong(page(laid=(), preamble=said.replace("square 1", "square 9")))[0]
    assert "takes no `stops`" in "".join(open_grid.faults(page(laid=(), openGrid={"way": "bends", "stops": True})))
    assert "starts at 2, and the preamble has it start at 1" in wrong(page(laid=[laid[2], laid[0], laid[1]]))[0]
    assert "no one chain" in wrong(page(laid=laid[:2]))[0]
    assert "with one bend" in wrong(page(laid=[laid[0], ("KTO", "1,1 2,1 2,2"), laid[2]]))[0]       # it ends at no number
    assert "does not read along" in wrong(page(laid=[laid[0], ("EEK", laid[1][1]), laid[2]]))[0]
    # Its rows are worked out from the paths alone, and no line need start at the square of its label: line 2's is not at 2.
    words, paths = ({f"{k}-offgrid": one[i] for k, one in enumerate(laid, 1)} for i in (0, 1))
    bare = page(laid=(), offGrid=[{"label": str(k), "clue": {"text": "x"}} for k in (1, 2, 3)])
    assert open_grid.rows_traced(bare, words, paths) == ({1: "CA", 2: "LKT", 3: "EO"}, None)
    assert "no line runs through 2,0" in wrong(page(rows=((0, "CAB"), (0, "LKT"), (1, "EO"))))[0]
    assert "no line starts or finishes at 5" in wrong(page(squareLabels=[["1", "5", ""], ["", "4", "2"], ["", "3", ""]]))[0]
    size = (3, 3)
    assert sorted(open_grid.bent_once((0, 0), 3, {(2, 1)}, size)) == [[(0, 0), (1, 0), (2, 1)], [(0, 0), (1, 1), (2, 1)]]
    assert open_grid.bent_once((0, 0), 3, {(2, 2)}, size) == []       # straight on is no bend
    assert open_grid.one_trail([(1, 2), (2, 1), (1, 3)], 1) and not open_grid.one_trail([(1, 2), (3, 4)], 1)
    assert not open_grid.one_trail([(1, 2), (3, 4), (4, 3)], 1)


def test_a_walk_covers_each_square_twice_and_stands_still_twice():
    """Listener 2614: a path from each corner, one of them to the X in the middle."""
    said = ("Starting in each corner is a potential path to the treasure trove marked X. Only one path leads to the real treasure. You may move in any "
            "direction (except diagonally) at any time. You must stand still twice but at all other times must keep moving. Each square, apart from "
            "the central one, is covered exactly twice.")
    laid = [("ABBX", "0,0 1,0 1,0 1,1"), ("CCE", "2,0 2,0 2,1"), ("HEHG", "2,2 2,1 2,2 1,2"), ("FGF", "0,2 1,2 0,2"), ("DAD", "0,1 0,0 0,1")]

    def page(laid=laid, rows=("ABC", "DXE", "FGH"), **change):
        return {"preamble": said, "dimensions": {"cols": 3, "rows": 3}, "lightPaths": "line", "looseClues": True, "openGrid": {"way": "walk"},
                "squareLabels": [["1", "", "2"], ["5", "", ""], ["4", "", "3"]],
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 3, "clue": {"lines": []},
                             **({"solution": row} if laid else {})} for y, row in enumerate(rows)],
                "offGrid": [{"label": str(k), "clue": {"text": "x"}, "solution": word, "path": path} for k, (word, path) in enumerate(laid, 1)]
                or [{"label": str(k), "clue": {"text": "x"}} for k in range(1, 6)], **change}

    def wrong(p):
        return " ".join(why for why in open_grid.faults(p) if "openGrid walk" in why)
    assert open_grid.faults(page(laid=())) == []
    assert "too few to prove walks" in wrong(page()) and "stands still" not in wrong(page()) and "covers" not in wrong(page())
    for words in ("Starting in each", "Only one path", "(except diagonally)", "stand still twice", "covered exactly twice"):
        assert "the preamble does not say that" in wrong(page(laid=(), preamble=said.replace(words, "")))
    assert "takes no `stops`" in wrong(page(laid=(), openGrid={"way": "walk", "stops": True}))
    assert "not the numbers that the grid prints" in wrong(page(laid=(), squareLabels=[["1", "", "2"], ["", "", ""], ["4", "", "3"]]))
    assert "starting in a corner" in wrong(page(laid=(), squareLabels=[["1", "2", ""], ["5", "", ""], ["4", "", "3"]]))
    assert "does not go from its number" in wrong(page(laid=[*laid[:4], ("ADD", "0,0 0,1 0,1")]))
    assert "does not read along" in wrong(page(laid=[*laid[:4], ("DAB", laid[4][1])]))
    assert "is no walk" in wrong(page(laid=[laid[0], ("CCD", "2,0 2,0 0,1"), *laid[2:]]))
    assert "stands still 1 times" in wrong(page(laid=[laid[0], ("CE", "2,0 2,1"), *laid[2:]]))
    assert "exactly twice" in wrong(page(laid=[laid[0], ("CE", "2,0 2,1"), *laid[2:]]))
    assert "ends on the X" in wrong(page(laid=[("ABB", "0,0 1,0 1,0"), *laid[1:]]))
    grid = {(x, y) for x in range(3) for y in range(3)}
    assert open_grid.walk_ways((0, 0), 2, [(1, 1)], grid) == 2 and open_grid.walk_ways((0, 0), 2, grid, grid) == 6
    assert open_grid.walk_ways((0, 0), 1, [(1, 1)], grid) == 0


def test_a_cube_has_the_same_letters_where_its_faces_meet():
    """Listener 2165: numbered diagonals, and a lettered word's letters in each face's other squares."""
    said = ("The numbered clues relate to the diagonal lights. To complete each face of the spread-eagled cube forming the diagram, solvers must use the "
            "letters of the word which forms the solution to the relevant lettered clue. Adjacent border letters of neighbouring faces are the same.")
    faces = [(1, 0), (0, 1), (1, 1), (2, 1), (1, 2), (1, 3)]
    white = {(5 * a + i, 5 * b + j) for a, b in faces for i in range(5) for j in range(5) if i in (1, 3) or j in (1, 3)}
    marked, lines = [], []
    for k, (a, b) in enumerate(faces):
        for n, ((i, j), dx) in enumerate((((1, 0), 1), ((3, 0), -1), ((0, 1), 1), ((4, 1), -1)), 4 * k + 1):
            marked.append({"x": 5 * a + i, "y": 5 * b + j, "text": str(n)})
            lines.append((str(n), [(5 * a + i + dx * m, 5 * b + j + m) for m in range(4)]))
        lines.append(("ABCDEF"[k], [(5 * a + i, 5 * b + j) for j in (1, 3) for i in (1, 3)]))

    def page(solved=True, lines=lines, other=(), **change):
        letters = {sq: "A" for sq in white} | dict(other)
        entries = []
        for y in range(20):
            for x in range(15):
                if (x, y) in white and (x - 1, y) not in white:
                    run = [(u, y) for u in range(x, next(u for u in range(x, 16) if (u, y) not in white))]
                    entries.append({"number": len(entries) + 1, "direction": "across", "position": {"x": x, "y": y}, "length": len(run),
                                    "clue": {"lines": []}, **({"solution": "".join(letters[sq] for sq in run)} if solved else {})})
        return {"preamble": said, "dimensions": {"cols": 15, "rows": 20}, "lightPaths": "line", "looseClues": True, "openGrid": {"way": "cube"},
                "squareLabels": [[""] * 15 for _ in range(20)], "marked": marked, "entries": entries,
                "offGrid": [{"label": name, "clue": {"text": "x"}, **({"solution": "".join(letters[sq] for sq in run),
                                                                       "path": " ".join(f"{x},{y}" for x, y in run)} if solved else {})}
                            for name, run in lines], **change}

    def wrong(p):
        return " ".join(open_grid.faults(p))
    assert wrong(page(solved=False)) == "" == wrong(page())
    for words in ("diagonal", "spread-eagled", "Adjacent border"):
        assert "the preamble does not say that" in wrong(page(solved=False, preamble=said.replace(words, "")))
    assert "takes no `ownNames`" in wrong(page(solved=False, openGrid={"way": "cube", "ownNames": True}))
    assert "is not `marked` once" in wrong(page(solved=False, marked=marked[1:]))
    assert "of another face" in wrong(page(solved=False, lines=[line for line in lines if line[0] != "A"]))
    assert "its numbers and then one letter" in wrong(page(solved=False, lines=lines[:-1]))
    back = [("1R", lines[0][1][::-1]), *lines[1:]]
    assert wrong(page(lines=back)) == ""
    assert "no diagonal across its face to its number" in wrong(page(lines=[("1R", lines[0][1]), *lines[1:]]))
    assert "no diagonal across its face from its number" in wrong(page(lines=[("1", back[0][1]), *lines[1:]]))
    assert "different letters" in wrong(page(other={(6, 0): "B"}))
    assert "does not complete its face" in wrong(page(lines=[*lines[:4], ("A", lines[4][1][:3]), *lines[5:]]))
    mixed = {(6, 1): "B", (8, 1): "B"}      # no order of ABBA makes a word of the face's lights
    assert "another order of BBAA" in wrong(page(other=mixed))
    assert open_grid.cube_edges(set(faces[:5]), 5) is None
    assert open_grid.cube_edges({(x, y) for x in range(3) for y in range(2)}, 5) is None
    groups = open_grid.cube_edges(set(faces), 5)
    assert sorted(Counter(map(len, groups)).items()) == [(2, 36), (3, 8)]


def test_a_cube_may_take_the_heart_of_an_eight_letter_answer_or_the_rest():
    """Listener 2316, as its solution was printed: each face is completed by letters heartlessly or heartily provided."""
    said = ("Numbered clues relate to diagonal lights; each clues two eight-letter words (three hyphenated) and the light is a word which is common to both. "
            "The faces of the spread-eagled cube are completed by the letters heartlessly or heartily provided by the eight-letter solutions to the "
            "appropriate lettered clues. Adjacent border letters of neighbouring faces are the same.")
    faces = [((1, 0), ".M.G. FEELS .R.A. MEINT .L.S.", "ENCIRCLE", "ENLE"), ((0, 1), ".F.M. GREET .E.E. KENTS .D.S.", "RECREATE", "RETE"),
             ((1, 1), ".L.S. TEEMS .A.A. SPILT .S.T.", "COMPLETE", "MPLE"), ((2, 1), ".T.S. SWEPT .A.E. TIRES .N.D.", "WINDPIPE", "WIPE"),
             ((1, 2), ".S.T. SHEWN .E.E. DREAD .D.K.", "WHEATEAR", "WHAR"), ((1, 3), ".D.K. KEIRS .N.E. GIANT .M.G.", "RESTRAIN", "REIN")]
    letters = {(5 * a + i, 5 * b + j): ch for (a, b), rows, *_ in faces for j, row in enumerate(rows.split()) for i, ch in enumerate(row) if ch != "."}
    marked, lines = [], []
    for k, ((a, b), _, whole, word) in enumerate(faces):
        for n, ((i, j), dx) in enumerate((((1, 0), 1), ((3, 0), -1), ((0, 1), 1), ((4, 1), -1)), 4 * k + 1):
            run = [(5 * a + i + dx * m, 5 * b + j + m) for m in range(4)]
            marked.append({"x": run[0][0], "y": run[0][1], "text": str(n)})
            lines.append({"label": str(n), "clue": {"text": "x"}, "solution": "".join(letters[sq] for sq in run), "path": " ".join(f"{x},{y}" for x, y in run)})
        held, run = {(5 * a + i, 5 * b + j): letters[5 * a + i, 5 * b + j] for i in (1, 3) for j in (1, 3)}, []
        for ch in word:
            run.append(next(sq for sq, have in held.items() if have == ch and sq not in run))
        lines.append({"label": "ABCDEF"[k], "clue": {"text": "x"}, "solution": word, "path": " ".join(f"{x},{y}" for x, y in run),
                      "alteration": {"from": whole, "steps": [{"op": "deletion"}]}})
    entries = []
    for x, y in sorted(letters, key=lambda sq: sq[::-1]):
        if (x - 1, y) not in letters:
            run = "".join(letters[u, y] for u in range(x, next(u for u in range(x, 16) if (u, y) not in letters)))
            entries.append({"number": len(entries) + 1, "direction": "across", "position": {"x": x, "y": y}, "length": len(run), "clue": {"lines": []}, "solution": run})
    page = {"preamble": said, "dimensions": {"cols": 15, "rows": 20}, "lightPaths": "line", "looseClues": True, "openGrid": {"way": "cube"},
            "squareLabels": [[""] * 15 for _ in range(20)], "marked": marked, "entries": entries, "offGrid": lines}
    assert open_grid.faults(page) == []
    assert "does not say that a lettered clue's letters" in " ".join(open_grid.faults({**page, "preamble": said.replace("heartlessly or heartily ", "")}))
    for whole in ("ENLECIRC", "ENLE"):
        odd = [*lines[:4], {**lines[4], "alteration": {"from": whole, "steps": [{"op": "deletion"}]}}, *lines[5:]]
        assert "line 5: ENLE is neither the heart" in " ".join(open_grid.faults({**page, "offGrid": odd}))
    # The fill's "from" reaches the line, so the check has the eight letters to measure.
    fill = {f"{e['number']}-{e['direction']}": {"answer": e["solution"]} for e in entries}
    for i, line in enumerate(lines, 1):
        fill[f"{i}-offgrid"] = {"answer": line["solution"], "path": line["path"],
                                **({"from": line["alteration"]["from"]} if "alteration" in line else {})}
    bare = {**page, "entries": [{**e, "solution": None} for e in entries],
            "offGrid": [{k: v for k, v in line.items() if k in ("label", "clue")} for line in lines]}
    assert apply_solution.loose_fill(copy.deepcopy(bare), fill)[1] == []
    unsaid = {k: {key: v for key, v in given.items() if key != "from"} for k, given in fill.items()}
    assert "line 5: ENLE is neither the heart" in " ".join(apply_solution.loose_fill(bare, unsaid)[1])


def test_lights_run_on_over_the_folds_of_a_cube():
    """Listener 3124: each clue names the square where its light starts, and the solver finds which way it runs."""
    faces = {(1, 0), (0, 1), (1, 1), (2, 1), (1, 2), (1, 3)}

    def run(square, step, n):
        return open_grid.fold_run(faces, 3, square, step, n)
    assert run((5, 3), (1, 0), 2) == [(5, 3), (6, 3)]
    assert run((8, 3), (1, 0), 5) == [(8, 3), (5, 11), (4, 11), (3, 11), (0, 3)]
    assert run((3, 0), (0, -1), 3) == [(3, 0), (3, 11), (3, 10)]
    assert run((5, 0), (1, 0), 3) == [(5, 0), (8, 3), (8, 4)]
    assert run((5, 1), (1, 1), 3) == [(5, 1), (6, 3), (5, 4)]
    assert run((7, 4), (1, -1), 3) is None      # a corner of the cube, with no face beyond it in the net
    assert run((1, 4), (1, -1), 3) == [(1, 4), (2, 3), (3, 2)]      # and one where the net goes straight on, corner to corner
    assert run((5, 2), (1, 1), 4) == [(5, 2), (6, 3), (7, 4), (8, 5)]
    assert run((3, 3), (-1, -1), 2) is None and run((3, 2), (-1, 1), 4) == [(3, 2), (2, 3), (1, 4), (0, 5)]
    said = ("The diagram represents a jumbled Rubik Cube. The six colours are clued in the order in which the faces must be read. The number of "
            "different colours the light passes through and the sum of their values is given for each clue. Lights begin in the squares indicated, "
            "their direction of entry must be decided by cross checking. Lights are 1, 2, 3 or 4 letters in length in the ratio (1:1:36:1).")
    white = {(3 * a + i, 3 * b + j) for a, b in faces for i in range(3) for j in range(3)}
    corners = [(3 * a, 3 * b) for a, b in sorted(faces)]
    lights = ([("Horizontal", (x, y + j), (1, 0), 3) for x, y in corners for j in range(3)] + [("Horizontal", (4, 4), (1, 0), 1)]
              + [("Vertical", (x + i, y), (0, 1), 3) for x, y in corners for i in range(3)]
              + [("Diagonal", (4, 4), (1, -1), 2), ("Diagonal", (5, 1), (1, 1), 4)])

    def listed(lights):
        lines, under = [], None
        for title, (x, y), step, n in lights:
            label = f"{'abcdefghi'[x]}{y + 1}"
            lines.append({**({"heading": title} if title != under else {}), "label": label, "starts": {"x": x, "y": y}, "clue": {"text": "x (1,7)"},
                          "solution": "A" * n, "path": " ".join(f"{u},{v}" for u, v in run((x, y), step, n))})
            under = title
        return lines
    lines = listed(lights)
    colours = [{**({"heading": "The Colours"} if not k else {}), "clue": {"text": "x"}, "solution": "RED"} for k in range(6)]

    def page(lines=(*lines, *colours), solved=True, **change):
        entries = []
        for y in range(12):
            for x in range(9):
                if (x, y) in white and (x - 1, y) not in white:
                    n = next(u for u in range(x, 10) if (u, y) not in white) - x
                    entries.append({"number": len(entries) + 1, "direction": "across", "position": {"x": x, "y": y}, "length": n,
                                    "clue": {"lines": []}, **({"solution": "A" * n} if solved else {})})
        return {"preamble": said, "dimensions": {"cols": 9, "rows": 12}, "lightPaths": "line", "looseClues": True, "openGrid": {"way": "folds"},
                "edgeLabels": {"top": {"labels": [*"abcdefghi"]}, "left": {"labels": [str(n) for n in range(1, 13)]}},
                "squareLabels": [[""] * 9 for _ in range(12)], "entries": entries,
                "offGrid": [item if solved else {k: v for k, v in item.items() if k not in ("solution", "path")} for item in lines], **change}

    def wrong(**change):
        return " ".join(open_grid.faults(page(**change)))

    def other(k, **change):
        return [*lines[:k], {**lines[k], **change}, *lines[k + 1:], *colours]
    assert wrong() == "" == wrong(solved=False)
    # a light of one square lies where its clue says, so no other need cross it; any longer light still has to be crossed
    moved = {("Horizontal", (3, 4)): (4, 3), ("Vertical", (4, 3)): (3, 4), ("Diagonal", (4, 4)): (1, 4)}
    alone = listed([(title, moved.get((title, at), at), step, n) for title, at, step, n in lights])
    assert wrong(lines=[*alone, *colours]) == ""
    for words in ("Rubik Cube", "in the squares indicated", "sum of their values"):
        assert "the preamble does not say that" in wrong(solved=False, preamble=said.replace(words, ""))
    assert "how many lights" in wrong(solved=False, preamble=said.replace("in the ratio", "about"))
    assert "39 clues of lights, and the preamble counts 40" in wrong(solved=False, preamble=said.replace("1:36", "2:36"))
    assert "5 clues of no light" in wrong(solved=False, lines=[*lines, *colours[:5]])
    assert "count colours" in wrong(solved=False, lines=other(0, clue={"text": "x", "enumeration": "1,7"}))
    assert "ends in two figures" in wrong(solved=False, lines=other(0, clue={"text": "x"}))
    assert "do not make it the squares" in wrong(solved=False, lines=other(0, starts={"x": 4, "y": 4}))
    assert "under none of the lists" in wrong(solved=False, lines=[*lines, *colours[:5], lines[1]])
    assert "fewer squares than colours" in wrong(lines=other(0, clue={"text": "x (4,7)"}))
    aslant = " ".join(f"{u},{v}" for u, v in run((0, 3), (1, 1), 3))
    assert "no run from its square by a step of its list" in wrong(lines=other(0, path=aslant))
    assert "the preamble says" in wrong(preamble=said.replace("(1:1:36:1)", "(1:2:35:1)"))
    assert "takes no `ownNames`" in wrong(solved=False, openGrid={"way": "folds", "ownNames": True})


def test_paths_by_a_kings_moves_join_the_two_squares_their_clues_name():
    """Listener 3279: a clue under Across or Down names the first square of its light, and any other the two ends of a path."""
    said = ("These are entered along a path through the grid, the ends of which are two knight\u2019s moves part and indicated in the clue labels; "
            "each move along the path is to an adjacent cell, horizontally, vertically or diagonally.")
    lines = [{"heading": "2K", "label": "a1-d4", "starts": {"x": 0, "y": 0}, "ends": {"x": 3, "y": 3}, "path": "0,0 1,1 2,2 3,3"}]
    lines += [{**({"heading": "Across"} if not y else {}), "label": f"a{y + 1}", "starts": {"x": 0, "y": y},
               "path": " ".join(f"{x},{y}" for x in range(4))} for y in range(4)]
    lines += [{**({"heading": "Down"} if not x else {}), "label": f"{'abcd'[x]}1", "starts": {"x": x, "y": 0},
               "path": " ".join(f"{x},{y}" for y in range(4))} for x in range(4)]
    lines = [{**item, "clue": {"text": "x"}, "solution": "AAAA"} for item in lines]

    def wrong(lines=lines, solved=True, **change):
        page = {"preamble": said, "dimensions": {"cols": 4, "rows": 4}, "lightPaths": "line", "looseClues": True, "openGrid": {"way": "kings"},
                "edgeLabels": {"top": {"labels": [*"abcd"]}, "left": {"labels": [*"1234"]}}, "squareLabels": [[""] * 4 for _ in range(4)],
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 4, "clue": {"lines": []},
                             **({"solution": "AAAA"} if solved else {})} for y in range(4)],
                "offGrid": [item if solved else {k: v for k, v in item.items() if k not in ("solution", "path")} for item in lines], **change}
        return " ".join(open_grid.faults(page))

    def other(k, **change):
        return [*lines[:k], {**lines[k], **change}, *lines[k + 1:]]
    assert wrong() == "" == wrong(solved=False)
    for words in ("indicated in the clue labels", "or diagonally"):
        assert "the preamble does not say that" in wrong(solved=False, preamble=said.replace(words, ""))
    assert "not two knight's moves apart" in wrong(solved=False, lines=other(0, label="a1-d3", ends={"x": 3, "y": 2}))
    assert "no path of 3 squares" in wrong(solved=False, lines=other(0, clue={"text": "x", "enumeration": "3"}))
    assert "its light has 4 squares" in wrong(solved=False, lines=other(1, clue={"text": "x", "enumeration": "5"}))
    assert "the two ends of its path" in wrong(solved=False, lines=other(1, label="a1-d4", ends={"x": 3, "y": 3}))
    assert "no light runs across" in wrong(solved=False, lines=other(1, label="b1", starts={"x": 1, "y": 0}))
    assert "does not touch" in wrong(lines=other(0, path="0,0 1,1 1,3 3,3"))
    assert "does not go from" in wrong(lines=other(0, path="0,0 1,1 2,2 2,3"))
    assert "is not the light from its square" in wrong(bars=[".r..", "....", "....", "...."])
    assert "takes no" in wrong(solved=False, openGrid={"way": "kings", "ownNames": True})
    assert open_grid.king_ways((4, 4), (0, 0), (3, 3), 4) == 1 and open_grid.king_ways((4, 4), (0, 0), (2, 0), 3) == 2


def test_lists_entered_by_methods_of_their_own_are_priced_apart():
    p = starred(*COLUMNS)
    p["offGrid"][8]["heading"] = "Set B"
    asked, kept = [], open_grid.path_choices
    try:
        open_grid.path_choices = lambda lines, size: asked.append(len(lines)) or kept(lines, size)
        assert open_grid.faults({**p, "preamble": "Bars go in."}) == [] and asked == [5]
        open_grid.faults({**p, "preamble": "Two sets with different methods of entry."})
        assert asked == [5, 3, 2]
    finally:
        open_grid.path_choices = kept


def test_a_fill_gives_the_paths_of_the_lines_with_no_number():
    p = starred(*COLUMNS)
    fill = {f"{k}-offgrid": {"answer": item.pop("solution"), "definition": "A clue", **({"path": item.pop("path")} if "path" in item else {})}
            for k, item in enumerate(p["offGrid"], 1)}
    for e, row in zip(p["entries"], FULL):
        fill[f"{e['number']}-across"] = {"answer": row}
        del e["solution"]
    bare = {cid: {k: v for k, v in given.items() if k != "path"} for cid, given in fill.items()}
    assert "give each line's" in apply_solution.loose_fill(copy.deepcopy(p), bare)[1][0]
    assert apply_solution.loose_fill(p, fill)[1] == [] and p["offGrid"][5]["path"] == "0,0 0,1 0,2 0,3 0,4" and "path" not in p["offGrid"][0]


def test_a_heading_page_is_filed_with_its_options_and_the_numbers_only_one_side_has():
    rows, said = ["....", "....", "....", "...."], "Bars are left out."

    def filed(way, numbers, clues, loose=()):
        body, why = typed.open_puzzle(rows, numbers, clues, said, ("are left out", way), loose)
        return why or open_grid.faults({"dimensions": {"cols": 4, "rows": 4}, **body}) or body
    clues = {"1-across": ("Pet", "3"), "3-across": ("Hound", "3"), "1-down": ("Cipher", "4"), "2-down": ("Agents", "4")}
    p = filed("heading", {(0, 0): 1, (0, 3): 2, (2, 0): 3}, clues)
    assert p["openGrid"] == {"way": "heading"} and [(i.get("heading"), i["label"]) for i in p["offGrid"]] == [
        ("Across", "1"), (None, "3"), ("Down", "1"), (None, "2")]
    assert "['3']" in filed("heading", {(0, 0): 1, (0, 3): 2}, clues)
    assert "[4]" in filed("heading", {(0, 0): 1, (0, 3): 2, (2, 0): 3, (3, 0): 4}, clues).replace("'", "")
    p = filed("heading unprinted", {(0, 0): 1, (2, 2): 9}, clues)
    assert p["openGrid"] == {"way": "heading", "unprinted": True} and p["squareLabels"][2][2] == "9"
    assert filed("cardinal stops unprinted", {(0, 0): 1}, clues)["openGrid"] == {"way": "cardinal", "stops": True, "unprinted": True}
    assert "no way an open grid is read" in filed("heading stops", {(0, 0): 1}, clues)
    # answers that run on along one line: the second one's number has no clue of its own
    p = filed("heading", {(0, 0): 1, (0, 2): 2}, {"1-across": ("Pet; hound", "2; 2")})
    assert p["offGrid"][0]["clue"]["enumeration"] == "2;2" and p["squareLabels"][0][2] == "2"
    lines = [{"heading": "Across", "label": "1", "clue": {"text": "Pet", "enumeration": "3"}},
             {"heading": "Set A", "label": "a", "clue": {"text": "Hidden", "enumeration": "4"}}]
    p = filed("heading", {(0, 0): 1}, {"1-across": ("Pet", "3"), "a": ("Hidden", "4")}, [lines, lines])
    assert p["offGrid"] == lines


def test_a_solving_run_is_told_to_give_rows_and_lines():
    said = "\n".join(solve_packet.line_lines(blank("either", None)))
    assert "-offgrid" in said and "reads across or down" in said and "two strokes" not in said and "No line named" not in said
    empty = {**blank("plain", None), "preambleGrants": [{"grants": ["fullSquares"], "words": "Leave some"}]}
    assert "two strokes" in "\n".join(solve_packet.line_lines(empty))
    assert set(solve_packet.OPEN_WAYS) == {*open_grid.WAYS, None}
    for way in (*open_grid.WAYS, None):
        said = "\n".join(solve_packet.line_lines({**blank("either", None), "openGrid": {"way": way} if way else True}))
        # a cuboid's lines lie where their numbers say, and the words round its edges are given with their path
        assert ("words round the edges" in said) == (way == "cuboid")
        assert ('"path"' in said) == (way in (*open_grid.STATED, *open_grid.TRACED, "cited", "cuboid")) and ("must cross another" in said) == (
            way in open_grid.CROSSED and way not in ("pieces", "jigsaw", "pentominoes", "spiral", "arms", "masonry"))       # its lines do not cross one another


def stairs(way, rows=("CATX", "XROE", "XXWS")):
    return {"dimensions": {"cols": 4, "rows": 3}, "lightPaths": "line", "openGrid": {"way": way} if way else True,
            "looseClues": True, "squareLabels": [["1", "2", "", ""], ["3", "4", "", ""], [""] * 4],
            "entries": [{**e, "solution": row} for e, row in zip(open_grid.row_entries(["...."] * 3), rows)],
            "offGrid": [{"label": str(n), "clue": {}, "solution": answer}
                        for n, answer in enumerate(("CAROWS", "ATOE", "XRXW", "ROWS"), 1)]}


def test_stairs_go_right_then_down_and_a_solve_can_prove_them():
    assert open_grid.faults(stairs("stairs")) == []
    wrong = stairs("stairs", ("CATX", "XRAE", "XXWS"))      # one square where three lines cross
    assert open_grid.faults(wrong) == [f"openGrid: {n}: {a} does not read from its number in the grid"
                                       for n, a in ((1, "CAROWS"), (2, "ATOE"), (4, "ROWS"))]
    assert open_grid.proved_way(stairs(None)) == "stairs" and open_grid.proved_way(wrong) is None
    apart = stairs(None)
    apart["offGrid"] = apart["offGrid"][:1]                  # nothing crosses it
    assert open_grid.proved_way(apart) is None


def bishops(way, rows=("CXRX", "XATO", "AXTX", "XIOE")):
    names = [["1", "", "2", ""], ["", "", "", ""], ["3", "", "", ""], ["", "", "", "4"]]
    lines = ("CATE", "RAA", "AAR", "ETAC", "IT")
    names[3][1] = "5"
    return {"dimensions": {"cols": 4, "rows": 4}, "lightPaths": "line", "openGrid": {"way": way} if way else True,
            "looseClues": True, "squareLabels": names,
            "entries": [{**e, "solution": row} for e, row in zip(open_grid.row_entries(["...."] * 4), rows)],
            "offGrid": [{"label": str(n), "clue": {}, "solution": answer} for n, answer in enumerate(lines, 1)]}


def test_bishops_go_along_diagonals_and_not_past_an_edge():
    assert open_grid.faults(bishops("diagonal")) == []
    assert open_grid.runs("diagonal", (0, 0), 4, (4, 4)) == [[(0, 0), (1, 1), (2, 2), (3, 3)]]
    assert open_grid.runs("diagonal", (1, 0), 4, (4, 4)) == []      # `straight` goes on at the opposite edge
    assert sorted(run[1] for run in open_grid.runs("diagonal", (1, 1), 2, (4, 4))) == [(0, 0), (0, 2), (2, 0), (2, 2)]
    across = bishops("diagonal")
    across["offGrid"][0]["solution"] = "CXRX"
    assert open_grid.faults(across) == ["openGrid: 1: CXRX does not read from its number in the grid"]


def test_a_solve_whose_lines_are_all_diagonal_proves_that_way():
    crossed = bishops(None)
    assert open_grid.proved_way(crossed) is None                    # five lines that share too few squares
    again = {str(n): item for n, item in enumerate(crossed["offGrid"], 1)}
    crossed["offGrid"] = [*again.values()] * 4                      # sixty-four letters over sixteen squares
    assert open_grid.proved_way(crossed) == "diagonal"
    one = bishops(None)
    one["offGrid"] = [*again.values()] * 4 + [{"label": "1", "clue": {}, "solution": "CXRX"}]
    assert open_grid.proved_way(one) == "straight"


def armorial(rows, **answers):
    """A shield of a row of four, one of three and one of one; 1 at its top left, 2 at the left of the second row."""
    return {"preamble": "Some answers are shortened.", "preambleGrants": [{"grants": ["fullSquares"], "words": "Some answers are shortened"}],
            "dimensions": {"cols": 4, "rows": 3}, "lightPaths": "line", "openGrid": {"way": "armorial"}, "looseClues": True,
            "squareLabels": [["1", "", "", ""], ["2", "", "", ""], ["", "", "", ""]],
            "entries": [{**e, "solution": row.replace("/", ""), **({"split": row} if "/" in row else {})}
                        for e, row in zip(open_grid.row_entries(["....", "...#", "#.##"]), rows)],
            "offGrid": [{"label": label[1], "clue": {}, "solution": answer} for label, answer in answers.items()]}


def test_lines_on_a_shield_go_across_down_aslant_and_as_chevrons():
    rows = ("GOLD", "RED/A/T", "S")
    good = armorial(rows, n1="GOLD", n2="REDOT", m2="REDAT")         # 2: up to the O and down to the T, a chevron; and across
    assert open_grid.faults(good) == []
    assert open_grid.faults(armorial(rows, n2="REDS", m1="GRED")) == []                    # down aslant, and down
    assert open_grid.faults(armorial(rows, n1="GOT")) == ["openGrid: 1: GOT does not read from its number in the grid"]
    assert open_grid.faults(armorial(rows, n2="REDG")) == ["openGrid: 2: REDG does not read from its number in the grid"]   # up
    assert "no line runs through" in open_grid.faults(armorial(rows, n1="GOLD"))[0]        # nothing shows its RED
    # as far up as some square, then down: from the foot of a 3 x 3 square, a turn at each of the two squares above it
    turns = [ray for ray in open_grid.rays("armorial", (0, 2), (3, 3), True) if ray[1:2] == [(1, 1)]]
    assert turns == [[(0, 2), (1, 1), (2, 2)]]


JIGSAW_ROWS = ("BATH", "OLEO", "LIAR", "TEND")


def jigsaw(paths, pieces, face_down=True, rows=JIGSAW_ROWS):
    pairs = [(str(n), word) for n, row in enumerate(JIGSAW_ROWS, 1) for word in (row[2:], row[:2])]
    return {"dimensions": {"cols": 4, "rows": 4}, "lightPaths": "line", "looseClues": True, "squareLabels": [[""] * 4] * 4,
            "openGrid": {"way": "jigsaw", **({"faceDown": True} if face_down else {})},
            "edgeLabels": {"left": {"labels": ["1", "2", "3", "4"]}},
            "figures": [{"kind": "piece", "rows": [["" if ch == "X" else "-" for ch in row] for row in piece]} for piece in pieces],
            "entries": [{**e, "solution": row} for e, row in zip(open_grid.row_entries(["...."] * 4), rows)],
            "offGrid": [{"label": label, "clue": {}, "solution": word} for label, word in pairs]
            + [{"clue": {}, "solution": word, **({"path": path} if path else {})} for word, path in paths]}


#  B A T H      four pieces, each drawn as its mirror image: BOLI, ATLE, HOAR and TEND
#  O L E O
#  L I A R
#  T E N D
PIECES = [["-X", "-X", "XX"], ["XX", "XX"], ["X-", "X-", "XX"], ["XXXX"]]
PATHS = [("BOLI", "0,0 0,1 0,2 1,2"), ("ATLE", "1,0 2,0 1,1 2,1"), ("HOAR", "3,0 3,1 2,2 3,2"), ("TEND", "0,3 1,3 2,3 3,3")]


def test_jigsaw_pieces_turned_over_fill_the_grid_and_a_pair_fills_each_row():
    assert open_grid.faults(jigsaw(PATHS, PIECES)) == []
    # one piece is the wrong one: its answer is not in the squares left over
    assert open_grid.faults(jigsaw([*PATHS[:2], ("OARS", None), PATHS[3]], PIECES)) == []
    assert "only one piece" in open_grid.faults(jigsaw([*PATHS[:2], ("OARS", None), ("TENT", None)], PIECES))[0]
    said = open_grid.faults(jigsaw(PATHS, PIECES, rows=("BATH", "OLEO", "LIAR", "TEDN")))
    assert said[0] == "openGrid: row 4: ND and TE do not fill it" and any("TEND: does not read" in w for w in said)
    other = [PATHS[0], ("ATEO", "1,0 2,0 2,1 3,1"), PATHS[2], PATHS[3]]
    assert any("no piece the page prints" in w for w in open_grid.faults(jigsaw(other, PIECES)))
    twice = [PATHS[0], PATHS[1], ("TEND", "0,3 1,3 2,3 3,3"), PATHS[3]]
    assert any("in two pieces" in w for w in open_grid.faults(jigsaw(twice, PIECES)))


def test_a_piece_lying_face_down_is_its_own_mirror_image_only_once_turned_over():
    ess = [["XX-", "-XX"], *PIECES[1:]]
    shapes = open_grid.jigsaw_shapes(jigsaw(PATHS, ess))[0]
    up = open_grid.jigsaw_shapes(jigsaw(PATHS, ess, face_down=False))[0]
    over = frozenset({(1, 0), (2, 0), (0, 1), (1, 1)})
    assert over in shapes and over not in up


def test_a_jigsaw_page_has_its_pieces_and_its_rows():
    unsolved = jigsaw(PATHS, PIECES)
    for e in (*unsolved["entries"], *unsolved["offGrid"]):
        e.pop("solution", None)
        e.pop("path", None)
    assert open_grid.faults(unsolved) == []
    assert "as many squares as the grid" in open_grid.faults({**unsolved, "figures": unsolved["figures"][:3]})[0]
    assert "each row is named" in open_grid.faults({**unsolved, "edgeLabels": {"left": {"labels": ["1", "2", "3", "5"]}}})[0]


PENTOMINO_RULE = ("their digits are symmetrical about the vertical and horizontal axes. No pentomino needs to be turned over and only two "
                  "different digits appear in the grid.")


def pentominoes(paths=("1,0 0,0 0,1 0,2 1,2", "1,1 2,1 3,1 2,0 2,2", "3,0 4,0 4,1 4,2 3,2"), fill=("11111", "12121", "11111")):
    """Two C's either side of a plus, which the page prints in place."""
    pieces = (("XX", "X-", "XX"), ("-X-", "XXX", "-X-"), ("XX", "-X", "XX"))
    lines = [{"label": str(n), "clue": {"text": "a"}, "solution": "".join(fill[y][x] for x, y in (map(int, sq.split(",")) for sq in path.split())),
              "path": path} for n, path in enumerate(paths, 1)]
    return {"dimensions": {"cols": 5, "rows": 3}, "lightPaths": "line", "looseClues": True, "numeric": True, "preamble": PENTOMINO_RULE,
            "squareLabels": [["", "", "2", "", ""], [""] * 5, [""] * 5], "openGrid": {"way": "pentominoes"},
            "bars": [".+rb.", "rb.+.", ".rr.."],
            "figures": [{"kind": "piece", "name": str(n), "rows": [["" if ch == "X" else "-" for ch in row] for row in piece]}
                        for n, piece in enumerate(pieces, 1)],
            "entries": [{**e, "solution": row} for e, row in zip(open_grid.row_entries(["....."] * 3), fill)], "offGrid": lines}


def test_the_digits_of_each_answer_fill_its_pentomino_and_the_grid_is_the_same_in_both_mirrors():
    good = pentominoes()
    assert open_grid.faults(good) == []

    def said(**more):
        return " / ".join(open_grid.faults(pentominoes(**more)))
    assert "not the same in both mirrors: [(0, 0)" in said(fill=("21111", "12121", "11111"))
    assert "counts two different digits, and the grid has 1" in said(fill=("11111",) * 3)
    assert "3: its squares are not its piece" in said(paths=(
        "1,0 0,0 0,1 0,2 1,2", "1,1 2,1 3,1 2,0 2,2", "3,0 4,0 4,1 4,2 2,2"))
    assert "a square is in two pieces" in said(paths=("1,0 0,0 0,1 0,2 1,2", "1,1 2,1 3,1 2,0 2,2", "1,0 0,0 0,1 0,2 1,2"))
    assert "the page prints its piece in place elsewhere" in said(paths=(
        "1,0 0,0 0,1 0,2 1,2", "0,1 1,1 2,1 1,0 1,2", "3,0 4,0 4,1 4,2 3,2"))
    unsaid = {**good, "preamble": "Only two different digits appear."}
    assert "does not say how the digits are mirrored" in " / ".join(open_grid.faults(unsaid))
    fewer = {**good, "figures": good["figures"][:2]}
    assert "one piece (`figures` of kind `piece`) of that `name`" in " / ".join(open_grid.faults(fewer))
    bare = {k: v for k, v in good.items() if k != "bars"}
    assert "the squares shut in at 2 are not its piece" in " / ".join(open_grid.faults(bare))


CUT = [".+rb.", "rb.+.", ".rr.."]     # the outlines of the three pieces of pentominoes()


def undrawn():
    """pentominoes() before it is solved, with its first piece alone in place."""
    return {**pentominoes(), "bars": [".+...", "rb...", ".r..."], "squareLabels": [["1", "", "", "", ""], [""] * 5, [""] * 5]}


def test_printed_outlines_stand_only_where_they_cut_the_grid_into_the_printed_pieces():
    page = undrawn()
    assert open_grid.outlines(page, CUT) == (CUT, None)
    for y, row in enumerate(CUT):       # each side drawn that should not be, or not drawn that should
        for x, ch in enumerate(row):
            for side, inside in (("r", x < 4), ("b", y < 2)):
                if inside:
                    other = {".": side, side: ".", "+": "b" if side == "r" else "r"}.get(ch, "+")
                    moved = [*CUT[:y], row[:x] + other + row[x + 1:], *CUT[y + 1:]]
                    assert open_grid.outlines_fault(page, moved), (x, y, side)
    assert "lacks a bar of the puzzle" in open_grid.outlines_fault(page, ["..rb.", "rb.+.", ".rr.."])
    assert "no outlines of 5 by 3" in open_grid.outlines_fault(page, CUT[:2])


def test_sides_a_print_leaves_unread_are_settled_by_the_one_reading_that_makes_the_pieces():
    page = undrawn()
    smudged = [".+r..", "rb.+.", ".rr.."]
    assert open_grid.outlines(page, smudged, ["row 1 column 4 below", "row 1 column 3 below"]) == (CUT, None)
    assert "0 readings of the 1 unread sides" in open_grid.outlines(page, smudged, ["row 1 column 3 below"])[1]
    assert "names no side" in open_grid.outlines(page, smudged, ["row 9 column 1 below"])[1]


def test_answers_go_into_the_outlines_that_hold_their_digits():
    page, letters = undrawn(), {(x, y): ch for y, row in enumerate(("11111", "12121", "11111")) for x, ch in enumerate(row)}
    told = {"1-offgrid": "11111", "2-offgrid": "12112", "3-offgrid": "11111"}
    paths, why = open_grid.lay_pentominoes(page, letters, told, CUT)
    assert why is None
    assert paths["2-offgrid"] == "2,0 1,1 2,1 2,2 3,1"
    assert set(paths["3-offgrid"].split()) == {"3,0", "4,0", "4,1", "4,2", "3,2"}
    assert "2: no outline is its piece with the digits of 12111" in open_grid.lay_pentominoes(page, letters, {**told, "2-offgrid": "12111"}, CUT)[1]
    assert "1: no outline" in open_grid.lay_pentominoes(page, {**letters, (0, 0): "2"}, told, CUT)[1]
    loose = {**page, "squareLabels": [[""] * 5] * 3}
    assert "in 2 ways" in open_grid.lay_pentominoes(loose, letters, told, CUT)[1]


def test_a_piece_shows_no_order_so_its_answer_is_marked_worked_out():
    page = pentominoes()
    lines = {cid: "sum" for cid, _ in groups.off_grid(page)}
    assert provenance.unprinted_lines(page) == list(lines)
    # with no source block the check stops before it reads the solutions, and it asks an id and number of its series
    said = lambda marks: [f for f in provenance.check({**page, "id": "listener-3685", "number": 3685, "source": {}, "solutions": {"origin": "published", **marks}}) if "workedOut" in f]
    assert said({}) and not said({"workedOut": lines})


def test_clues_of_fifth_powers_come_to_their_answers():
    page = {"preamble": "EACH letter used in the clues represents a single digit raised to the power of five.",
            "offGrid": [{"label": "1", "clue": {"text": "c + d"}}, {"label": "2", "clue": {"text": "5c + 2b"}}]}
    assert open_grid.fifth_powers_fault(page, {"1": "40544", "2": "38944"}) is None
    assert "2: no fifth powers" in open_grid.fifth_powers_fault(page, {"1": "40544", "2": "38945"})
    assert "1: no fifth powers" in open_grid.fifth_powers_fault(page, {"1": "40545", "2": "38944"})
    assert open_grid.fifth_powers_fault({**page, "preamble": "Solve the sums."}, {"1": "3", "2": "4"}) is None


def test_two_answers_go_in_as_the_letter_their_numbers_work_out_to():
    assert open_grid.value_letter("PUSHCARTFIVE") == "L"       # the page's own example, 64 x 42 / 42
    assert open_grid.value_letter("HEDONISTFLAN") is None and open_grid.value_letter("PUSHCART") is None
    p = {**blank("value", "PUSHCARTFIVE"), "dimensions": {"cols": 1, "rows": 1}, "squareLabels": [["1"]],
         "entries": open_grid.row_entries(["."])}
    p["offGrid"][0]["label"] = "1"
    assert open_grid.faults(p) == []
    p["entries"][0]["solution"] = "L"
    assert open_grid.faults(p) == []
    p["entries"][0]["solution"] = "M"
    assert open_grid.faults(p) == ["openGrid: 1: PUSHCARTFIVE works out to L, and its square holds M"]


SQUARE = ("ABCDF", "GHIJK", "LMOPQ", "RTUVX", "YZABC")      # five squares each way, hardly a letter twice


def traced(way, lines, rows=SQUARE):
    """A solved page whose squares are numbered in reading order from 1, and a line for each of `lines`, a path of squares
    and what its answer has after the letters there."""
    cols = len(rows[0])
    return {"dimensions": {"cols": cols, "rows": len(rows)}, "lightPaths": "line", "openGrid": {"way": way} if way else True,
            "looseClues": True, "squareLabels": [[str(y * cols + x + 1) for x in range(cols)] for y in range(len(rows))],
            "entries": [{**e, "solution": row} for e, row in zip(open_grid.row_entries(["." * cols] * len(rows)), rows)],
            "offGrid": [{"label": str(run[0][1] * cols + run[0][0] + 1), "clue": {"text": "A clue", "enumeration": str(len(run))},
                         "solution": "".join(rows[y][x] for x, y in run) + more,
                         **({"path": " ".join(f"{x},{y}" for x, y in run)} if way in open_grid.STATED else {})}
                        for run, more in lines]}


def lattice(at=range(5)):
    """Each row and column of SQUARE in `at`, read from either end."""
    runs = [run for k in at for run in ([(x, k) for x in range(5)], [(k, y) for y in range(5)])]
    return [(run, "") for one in runs for run in (one, one[::-1])]


def court(cut=5):
    """A page whose lines state their paths and whose words may be too long, the first one's last letter past the right edge."""
    p = traced(None, [(lattice()[0][0], "S"), *lattice()[1:]])
    line = p["offGrid"][0]
    line.update(path=" ".join(line["path"].split()[:cut]), out=line["solution"][cut:])
    return {**p, "preamble": "A rally continues until the ball is out (the word is too long)."}


def test_a_word_too_long_for_the_grid_goes_straight_over_its_edge():
    p = court()
    line = p["offGrid"][0]
    assert line["out"] == "S" and open_grid.faults(p) == []
    assert open_grid.left_out(p, line) == "S" and open_grid.left_out({**p, "preamble": ""}, line) == ""
    assert solve_packet.RUNS_OUT in "\n".join(solve_packet.line_lines(p))
    assert solve_packet.RUNS_OUT not in "\n".join(solve_packet.line_lines({**p, "preamble": ""}))
    assert "the line has not come to the edge" in open_grid.faults(court(4))[0]
    assert "does not say that a word may be too long" in open_grid.faults({**p, "preamble": "Lights bend."})[0]
    for change, why in (({"out": "T"}, "is not what its path of 5 squares leaves"),
                        ({"path": "0,0 1,0 2,0 3,0 3,1"}, "goes straight, from square to touching square")):
        bent = court()
        bent["offGrid"][0].update(change)
        assert why in open_grid.faults(bent)[0]
    short = court()
    del short["offGrid"][0]["out"]          # nothing is let through that the file does not declare
    assert "its path has 5 squares of the grid for the 6 letters it enters" in open_grid.faults(short)[0]
    del line["path"]
    assert "only a line that states its `path`" in open_grid.faults(p)[0]


def test_stated_paths_stand_when_they_follow_one_method_and_cross():
    for way in ("path", None):
        assert open_grid.faults(traced(way, lattice())) == []
    p = traced("path", lattice())
    p["offGrid"][0]["path"] = "0,0 1,0 2,0 3,0 3,1"                    # a wrong path
    assert open_grid.faults(p) == ["openGrid: 1 ABCDF: does not read from its number in the grid as the page lays it"]
    p = traced("path", lattice())
    p["entries"][2]["solution"] = "LMXPQ"                              # a wrong letter, where four lines cross
    assert len(open_grid.faults(p)) == 4
    p = traced("path", lattice())
    p["offGrid"][0]["path"] = "0,1 1,0 2,0 3,0 4,0"
    assert "does not start at its number, 0,0" in open_grid.faults(p)[0]
    p["offGrid"][0]["path"] = "0,0 1,0"
    assert "2 squares of the grid for the 5 letters" in open_grid.faults(p)[0]
    rows_only = traced("path", [line for line in lattice() if line[0][0][1] == line[0][1][1]][::2])
    assert "too few" in open_grid.faults(rows_only)[0]                 # nothing crosses
    back = traced(None, lattice())
    back["offGrid"][0].update(solution="FDCBA", path="4,0 3,0 2,0 1,0 0,0")     # ends at its number
    assert open_grid.faults(back) == []
    back["openGrid"] = {"way": "path"}
    assert "does not start" in open_grid.faults(back)[0]


def test_a_page_counts_the_squares_where_its_stated_paths_conflict():
    """Listener 3534: "13 squares where there is a conflict between lights", each holding a letter from every line that differs there."""
    words = "There is 1 square where there is a conflict between lights"

    def conflicting(held, told=words):
        p = traced(None, lattice())
        item = p["offGrid"][0]           # the top row's line puts a Z where the others have the second letter
        item["solution"] = item["solution"][0] + "Z" + item["solution"][2:]
        row = p["entries"][0]
        was = row["solution"]
        row.update(solution=was[0] + held + was[2:], split="/".join((was[0], held, *was[2:])))
        return {**p, "preambleGrants": [{"grants": ["fullSquares"], "count": 1, "words": told}],
                "fullSquares": [{"x": 1, "y": 0, "holds": held}]}
    both = traced(None, lattice())["entries"][0]["solution"][1] + "Z"
    p = conflicting(both)
    assert open_grid.faults(p) == [] == open_grid.faults(conflicting(both[::-1]))
    assert "1,0 holds" in open_grid.faults(conflicting(both + "Q"))[0]      # a letter no line puts there
    assert "does not read" in open_grid.faults(conflicting(both[0]))[0]     # one that a line puts there is left out
    assert "does not read" in open_grid.faults(conflicting(both, "Letters may share a square"))[0]     # not what the page says
    laid = {puzzle_io.entry_id(e): full_squares.parts(e) for e in p["entries"]}
    assert full_squares.worked_out({**p, "fullSquares": []}, laid) == (p["fullSquares"], None)
    assert full_squares.worked_out({**p, "fullSquares": [], "openGrid": {"way": "path"}}, laid)[1]
    assert open_grid.conflict_faults({(0, 0): "AB"}, [{(0, 0): "A"}, {(0, 0): "A"}]) == ["openGrid: 0,0 holds AB, and its lines put A there"]


def with_unclued(word="PERPENDICULAR"):
    """A page of 13 x 3 whose clue lines are its columns, up and down, and whose top row is one unclued entry."""
    p = traced(None, [([(x, y) for y in ys], "") for x in range(13) for ys in (range(3), range(2, -1, -1))], (word, "ABCDEFGHIJKLM", "NOPQRSTUVWXYZ"))
    return {**p, "id": "listener-1", "preamble": "One long unclued entry must be found.",
            "uncluedPaths": [{"solution": word, "path": " ".join(f"{x},0" for x in range(13))}]}


def test_an_unclued_entry_crosses_the_lines_and_pays_for_its_word():
    p = with_unclued()
    assert open_grid.unclued_said(p) == 1 and open_grid.faults(p) == []
    assert "The 1 unclued entries are in no list" in "\n".join(solve_packet.line_lines(p))
    invented = open_grid.faults(with_unclued("XQZJKWVBXQJZK"))          # letters of the grid, and no word
    assert len(invented) == 1 and "unclued 1 XQZJKWVBXQJZK crosses other lines at 13 of its squares, too few" in invented[0]
    assert open_grid.guess_bits("PERPENDICULAR") < 20 < 13 * open_grid.AGREE < open_grid.guess_bits("XQZJKWVBXQJZK")
    assert open_grid.guess_bits("XQZ") > 3 * open_grid.AGREE
    assert "0 unclued entries with their paths, and the preamble counts 1" in open_grid.faults({k: v for k, v in p.items() if k != "uncluedPaths"})[0]
    assert "`uncluedPaths` are of a page" in open_grid.faults({**p, "preamble": "Lights bend."})[0]
    moved = with_unclued()
    moved["uncluedPaths"][0]["path"] = " ".join(f"{x},1" for x in range(13))
    assert "unclued 1 PERPENDICULAR: does not read" in open_grid.faults(moved)[0]


def test_a_fill_gives_an_unclued_entry_with_its_path():
    p = with_unclued()
    fill = {"1-unclued": {"answer": "PERPENDICULAR", "path": p.pop("uncluedPaths")[0]["path"]},
            **{f"{e['number']}-across": {"answer": e.pop("solution")} for e in p["entries"]},
            **{f"{k}-offgrid": {"answer": item.pop("solution"), "definition": "A clue", "path": item.pop("path")} for k, item in enumerate(p["offGrid"], 1)}}
    bare = {**copy.deepcopy(fill), "1-unclued": {"answer": "PERPENDICULAR"}}
    assert 'gives its "answer" and its "path"' in apply_solution.loose_fill(copy.deepcopy(p), bare)[1][0]
    _, why = apply_solution.loose_fill(p, fill)
    assert why == [] and "1-unclued" not in fill and p["uncluedPaths"] == with_unclued()["uncluedPaths"]


def test_lines_that_all_keep_one_rule_cost_only_what_it_leaves_open():
    size = (6, 6)

    def right(x, y, n, shift):
        return [((x + k) % 6, (y + shift * ((x + k) // 6)) % 6) for k in range(n)]
    lines = [(right(x, y, 4, 2), "ABCD", None) for x in (0, 4) for y in range(6)] + [([(x, y) for y in range(4)], "ABCD", None) for x in range(6)]
    total, own = open_grid.one_rule(lines, size)
    assert own == [3.0] * 18 and 3 * 18 < total < 3 * 18 + 12           # one of two ways, and four letters to a line
    assert open_grid.one_rule([*lines, (right(4, 0, 4, 3), "ABCD", None)], size) is None        # comes in at another row
    assert open_grid.one_rule([*lines, ([(0, 0), (1, 0), (1, 1), (2, 1)], "ABCD", None)], size) is None      # bends


def test_paths_bent_to_suit_the_fill_prove_nothing():
    rng = random.Random(4)

    def wander():
        run = [(rng.randrange(5), rng.randrange(5))]
        while len(run) < 5:
            near = [at for by in open_grid.STEPS if open_grid.inside(at := open_grid.moved(run[-1], by), (5, 5))]
            run.append(rng.choice(near))
        return run, ""
    bent = traced("path", [wander() for _ in range(20)])                # as many letters as the lattice, all agreeing
    assert "follow no one method" in open_grid.faults(bent)[-1]
    one = traced("path", [*lattice(), ([(0, 0), (1, 1), (1, 0), (2, 1), (1, 2)], "")])
    assert open_grid.faults(one) == []                                  # every letter of it is on two other lines
    # Four steps no other line takes, in a line that shares one square: its own choice, not a check.
    p = traced("path", [*lattice((2, 4)), ([(2, 2), (1, 1), (0, 0), (1, 0), (0, 1)], "")])
    assert any("13 OHABG crosses other lines at 1 of its squares" in why for why in open_grid.faults(p))


def test_squares_no_line_runs_through_are_left_empty():
    p = traced("path", lattice((0, 2, 4)))
    assert "leave them empty: [(1, 1), (1, 3), (3, 1), (3, 3)]" in open_grid.faults(p)[0]
    fill = {f"{k}-offgrid": {"answer": item.pop("solution"), "definition": "A clue", "path": item.pop("path")}
            for k, item in enumerate(p["offGrid"], 1)}
    for e, row in zip(p["entries"], ("ABCDF", "G//I//K", "LMOPQ", "R//U//X", "YZABC")):
        fill[f"{e['number']}-across"] = {"answer": row}
        del e["solution"]
    bare = copy.deepcopy(fill)
    _, why = apply_solution.loose_fill(p, fill)
    assert why == [] and p["offGrid"][0]["path"] == "0,0 1,0 2,0 3,0 4,0"
    squares, why = apply_solution.find_squares(p, apply_solution.split_fill(fill)[0], {})
    assert [(s["x"], s["y"]) for s in squares if s["empty"]] == [(1, 1), (3, 1), (1, 3), (3, 3)] and not why
    for item in p["offGrid"]:
        del item["path"]
    for given in bare.values():
        given.pop("path", None)
    assert "give each line's" in apply_solution.loose_fill(p, bare)[1][0]


def test_a_points_answer_is_its_own_directions():
    rows = ("ABCD", "FGHI", "JKLM", "OPQR")
    lines = [([(x, y), ((x + dx) % 4, (y + dy) % 4)], more) for x in range(4) for y in range(4)
             for dx, dy, more in ((1, 0, "E"), (0, 1, "S"))]
    p = traced("points", lines, rows)
    assert open_grid.faults(p) == [] and p["offGrid"][0]["solution"] == "ABE"
    assert puzzle_integrity.loose_faults(p) == [] == apply_solution.check_off_grid(
        p, {f"{k}-offgrid": item["solution"] for k, item in enumerate(p["offGrid"], 1)})
    p["offGrid"][0]["solution"] = "ABW"
    assert "no direction in it leads to 1,0" in open_grid.faults(p)[0]
    thin = traced("points", [line for line in lines if line[1] == "E"][1:], rows)
    assert any("at least twice" in why for why in open_grid.faults(thin))


def test_a_points_line_counts_a_square_it_comes_back_to_once():
    """Listener 1992: the page counts the squares a light occupies, and DAWDLE's four letters go in three."""
    rows = ("ABCD", "FGHI", "JKLM", "OPQR")
    lines = [([(x, y), ((x + dx) % 4, (y + dy) % 4)], more) for x in range(4) for y in range(4)
             for dx, dy, more in ((1, 0, "E"), (0, 1, "S"))]
    lines = [line for line in lines if (0, 0) not in line[0]] + [([(0, 0), (1, 0), (0, 0)], "EW")]
    p = traced("points", lines, rows)
    back = p["offGrid"][-1]
    assert back["solution"] == "ABAEW"
    assert "its path has 2 different squares, its clue counts 3" in open_grid.faults(p)[0]     # a count of letters
    back["clue"]["enumeration"] = "2"
    assert open_grid.faults(p) == []                    # its one line uses 0,0 twice
    back["solution"] = "ABFEW"
    assert "puts two letters in one square" in open_grid.faults(p)[0]
    back["solution"] = "ABAE"
    assert "no direction in it leads to 0,0" in open_grid.faults(p)[0]
    back.update(solution="ABE", path="0,0 1,0")
    assert "at least twice, and the lines do not use these so: [(0, 0)]" in open_grid.faults(p)[0]
    p["offGrid"][0]["clue"]["enumeration"] = "3"        # a line that does not come back is counted as ever
    assert "its path has 2 different squares, its clue counts 3" in open_grid.faults(p)[0]


def laid(way, answer, at, size, label="2", count="0"):
    p = {"openGrid": {"way": way}, "dimensions": {"cols": size[0], "rows": size[1]}}
    return open_grid.layings(p, {"label": label, "solution": answer, "clue": {"enumeration": count}}, at)


def test_each_page_with_a_rule_is_held_to_it():
    assert laid("quadrangle", "CAT", (0, 0), (5, 5), "1") == [{(0, 0): "C", (2, 0): "A", (4, 0): "T"},
                                                             {(0, 0): "C", (0, 2): "A", (0, 4): "T"}]
    assert laid("quadrangle", "CAT", (3, 0), (5, 5)) == [{(3, 0): "C", (2, 1): "A", (1, 2): "T"},
                                                        {(3, 0): "C", (4, 1): "A", (3, 2): "T"}]     # off the wall
    assert {(2, 0): "D", (3, 0): "C", (1, 0): "E"} in laid("reflect", "ABCDE", (2, 0), (4, 1))
    shots = laid("snooker", "SHOT", (1, 2), (5, 9))
    assert {(1, 2): "S", (0, 1): "H", (1, 0): "O", (2, 1): "T"} in shots             # two cushions
    assert {(1, 2): "S", (1, 1): "H", (1, 0): "O", (0, 0): "T"} in shots             # straight at one, and along it
    # The last two letters are in the pocket, beside the corner square's own.
    assert {(2, 2): "S", (1, 1): "P", (0, 0): "OTS"} in laid("snooker", "SPOTS", (2, 2), (5, 9))
    assert {(2, 3): "S", (3, 2): "P", (4, 1): "OTS"} not in laid("snooker", "SPOTS", (2, 3), (5, 9))       # no pocket there
    assert laid("split", "STOAT", (1, 1), (5, 5), count="1") == [
        {(0, 1): "S", (1, 1): "T", (2, 1): "O", (1, 0): "A"}, {(0, 1): "A", (1, 1): "T", (1, 0): "S", (1, 2): "O"}]
    assert laid("split", "STOAT", (1, 1), (5, 5), count="3") == []


def table():
    """A solved snooker page of 5 x 9: each row and column read from either end, and six shots along a row into the six pockets."""
    rows = ["TABLE", "ROUND", "GIVEN", "SMOKY", "LUNCH", "PIXEL", "FJORD", "WALTZ", "QUICK"]
    runs = [run for one in [[(x, y) for x in range(5)] for y in range(9)] + [[(x, y) for y in range(9)] for x in range(5)]
            for run in (one, one[::-1])]
    into = {(0, 0): "SC", (4, 0): "OR", (0, 4): "NT", (4, 4): "ED", (0, 8): "OU", (4, 8): "AM"}
    p = traced("snooker", [(run, "") for run in runs] + [([(k, y) for k in (range(4, -1, -1) if not x else range(5))], more)
                                                         for (x, y), more in into.items()], rows)
    for item in p["offGrid"]:
        item["clue"]["enumeration"] = str(len(item["solution"]))
    holds = {sq: rows[sq[1]][sq[0]] + more for sq, more in into.items()}
    for e in p["entries"]:
        y = e["position"]["y"]
        whole = [holds.get((x, y), rows[y][x]) for x in range(5)]
        e.update(solution="".join(whole), **({"split": "/".join(whole)} if y in (0, 4, 8) else {}))
    return {**p, "id": "listener-1"}


def test_a_pocket_has_two_letters_beside_the_one_its_square_shares():
    p, shots = table(), slice(-6, None)
    assert open_grid.faults(p) == []
    squares, why = full_squares.worked_out(p, {groups.entry_id(e): full_squares.parts(e) for e in p["entries"]})
    assert why is None and [at["holds"] for at in squares] == ["TSC", "EOR", "LNT", "HED", "QOU", "KAM"]
    said = "\n".join(place_lines.report(p, {f"{k}-offgrid": item["solution"] for k, item in enumerate(p["offGrid"], 1)}))
    assert "CONTRADICTION" not in said and "(TSC)ABL(EOR)" in said
    for k, item in enumerate(p["offGrid"][shots]):      # the letter the shot lays on the table is the crossing lines' too
        wrong = table()
        wrong["offGrid"][shots][k]["solution"] = item["solution"][:4] + "Z" + item["solution"][5:]
        assert len(why := open_grid.faults(wrong)) == 1 and "does not read from its number" in why[0]
    p["offGrid"][-1]["solution"] = p["offGrid"][-1]["solution"][:5]     # a shot that stays on the table
    assert open_grid.faults(p) == ["openGrid: 5 shots end in a pocket, and the page says six, one in each"]


def test_a_ricocheting_fill_proves_itself_and_a_wrong_one_does_not():
    def fold(v):
        return v if v < 5 else 8 - v
    lines = []
    for y in range(5):
        for x in range(5):
            odd = (y * 5 + x + 1) % 2
            lines.append(([(x, y), (x + 2 if x < 3 else x - 2, y)] if odd else [(fold(x + k), fold(y + k)) for k in range(3)], ""))
    p = traced("quadrangle", lines)
    assert open_grid.faults(p) == []
    p["offGrid"][1]["solution"] = "BIX"
    assert open_grid.faults(p) == ["openGrid: 2 BIX: does not read from its number in the grid as the page lays it"]
    p = traced("quadrangle", lines[:4])
    assert any("too few" in why for why in open_grid.faults(p))


EDGES = {"top": {"labels": list("ABCDE")}, "left": {"labels": list("12345")}}


def by_name(way, lines, rows=SQUARE):
    """traced(), the squares with no number and each line named by its first square's names at the edges of the grid."""
    p = traced(way, lines, rows)
    p["squareLabels"] = [[""] * len(rows[0]) for _ in rows]
    p["edgeLabels"] = {side: {"labels": said["labels"][:len(rows[0] if side == "top" else rows)]} for side, said in EDGES.items()}
    for item, (run, _) in zip(p["offGrid"], lines):
        (x, y), text = run[0], item.pop("clue")
        item.update(label=f"{'ABCDE'[x]}{y + 1}", starts={"x": x, "y": y}, clue=text)
    return p


def test_a_clue_names_the_first_and_last_squares_of_its_walk_by_the_edges_of_the_grid():
    rows = ["....", "....", "...."]
    edges = {"bottom": {"labels": list("ABCD")}, "left": {"labels": ["3", "2", "1"]}}
    clues = {"A3-B1": ("Points", "4"), "B2": ("Fish", "3"), "B2 #2": ("Pet", "3")}
    told = ("a walk from square to square", "touching")
    p, why = typed.open_puzzle(rows, {}, clues, "Each is a walk from square to square.", told, edges=edges)
    assert why is None and [item["label"] for item in p["offGrid"]] == ["A3-B1", "B2", "B2"]
    assert p["offGrid"][0]["starts"] == {"x": 0, "y": 0} and p["offGrid"][0]["ends"] == {"x": 1, "y": 2}
    assert "ends" not in p["offGrid"][1] and p["offGrid"][2]["starts"] == {"x": 1, "y": 1}
    p = {"dimensions": {"cols": 4, "rows": 3}, "edgeLabels": edges, **p}
    assert open_grid.faults(p) == []
    puzzle_integrity.check_paths({**p, "id": "made-1"}, flags := [])
    assert flags == []                                      # its name says where it starts and ends, not every square of it
    said = solve_packet.packet({**p, "id": "made-1", "name": "Made up"})
    assert "[A3-B1] Points (4) -- starts at 0,0, ends at 1,2" in said and solve_packet.NAMED_SQUARES in said
    for e, row in zip(p["entries"], ("SEXD", "RATO", "XSCG")):
        e["solution"] = row
    for item, answer in zip(p["offGrid"], ("SEAS", "ACT", "ATO")):
        item["solution"] = answer
    assert open_grid.faults(p) == []
    p["offGrid"][0]["solution"] = "SEAT"                    # a walk, but not to B1
    assert open_grid.faults(p) == ["openGrid: A3-B1: SEAT does not read from its number in the grid to 1,2"]
    p["offGrid"][0]["starts"] = {"x": 1, "y": 0}
    assert "do not make it" in open_grid.faults(p)[0]
    assert "held: a clue's name is no square" in typed.open_puzzle(
        rows, {}, {"A9": ("Points", "4")}, "Each is a walk from square to square.", told, edges=edges)[1]
    q = {**p, "openGrid": {"way": "either"}}
    assert "has a first square by name" in open_grid.faults(q)[0]


def test_a_row_or_column_and_where_in_it_name_two_squares():
    edges = {"top": {"labels": list("1234567")}, "left": {"labels": list("ABCDEFG")}}
    assert open_grid.named_ends(edges, "A: 3-5") == ((2, 0), (4, 0))
    assert open_grid.named_ends(edges, "1: C-E") == ((0, 2), (0, 4))
    assert open_grid.named_ends(edges, "E: 5-3") == ((4, 4), (2, 4))
    assert open_grid.named_ends(edges, "H: 5-3") is None


def test_a_named_path_starts_and_ends_at_its_squares():
    p = by_name("path", lattice())
    assert open_grid.faults(p) == []
    p["offGrid"][0].update(label="A1-E1", ends={"x": 4, "y": 0})
    assert open_grid.faults(p) == []
    p["offGrid"][0].update(label="A1-D1", ends={"x": 3, "y": 0})
    assert "does not end at the square its clue names, 3,0" in open_grid.faults(p)[0]


def minefield(*more):
    """SQUARE with a mine in the middle: each other row and column both ways, and four voyages that turn at the mine."""
    runs = [run for run, _ in lattice((0, 1, 3, 4))]
    runs += [[(0, 2), (1, 2), (1, 3), (1, 4)], [(4, 2), (3, 2), (3, 1), (3, 0)], [(2, 0), (2, 1), (1, 1), (0, 1)],
             [(2, 4), (2, 3), (3, 3), (4, 3)], *more]
    p = by_name("mines", [(run, "") for run in runs])
    p["entries"][2].update(solution="LMPQ", split="L/M//P/Q")
    return p


def test_a_voyage_turns_only_before_a_hidden_mine():
    assert open_grid.faults(minefield()) == []
    assert open_grid.mined([(0, 2), (1, 2), (1, 3)], {(2, 2)}, (5, 5))[0].startswith("it ends at 1,3")
    assert open_grid.mined([(0, 0), (1, 0), (1, 1), (1, 2)], {(2, 2)}, (5, 5))[0].startswith("it turns at 1,0")
    assert open_grid.mined([(0, 0), (2, 0)], {(2, 2)}, (5, 5))[0].startswith("no king's move")
    assert open_grid.mined([(0, 0), (1, 1)], {(2, 2)}, (5, 5)) == (None, [(2, 2)], 0)     # ends with the mine ahead
    assert "it turns at 1,0" in open_grid.faults(minefield([(0, 0), (1, 0), (1, 1), (0, 1)]))[0]
    p = minefield()
    p["offGrid"] = p["offGrid"][:-4]
    assert any("come up against each empty square at least twice" in why for why in open_grid.faults(p))


BREAK = "the initial grid must be constrained to fit the solution grid, producing new pairs of letters in single cells"


def broken(change=None, order=None, **fault):
    """A grid of four rows by five, whose middle column takes a pair in its middle rows, broken there: the left part a row up."""
    #   . . A B C      D E FG H I      J K LM N O      P Q R . .
    rows = ["DE" + "GBC", "JK" + "SHI", "PQ" + "ENO"]     # A+F, G+L, M+R
    words = order or ["ABC", "DEFGHI", "JKLMNO", "PQR", "BHN", "CIO", "DJP", "EKQ"]
    p = {"dimensions": {"cols": 5, "rows": 3}, "lightPaths": "line", "looseClues": True, "squareLabels": [[""] * 5 for _ in rows],
         "preamble": f"This should suggest how {BREAK}.",
         "openGrid": {"way": "either", "fault": {"words": BREAK, "column": 2, "pairs": ["A", "FG", "LM", "R"], "spells": "SOME FLY", **fault}},
         "entries": [{**e, "solution": row} for e, row in zip(open_grid.row_entries(["." * 5] * 3), rows)],
         "offGrid": [{"label": str(k), "clue": {"text": "A clue"}, "solution": word} for k, word in enumerate(words, 1)]}
    for k, word in (change or {}).items():
        p["offGrid"][k]["solution"] = word
    return p


def test_a_grid_broken_along_a_column_is_proved_by_the_grid_before_the_break():
    assert open_grid.faults(broken()) == []
    assert "DEFGHJ reads in 0 places" in open_grid.faults(broken({1: "DEFGHJ"}))[0]
    assert "the fault row 2 adds K and L, W, and the grid has S" in " ".join(open_grid.faults(broken(pairs=["A", "FK", "LM", "R"])))
    assert "first letters of the pairs are FL" in open_grid.faults(broken(spells="SOME FAN"))[0]
    assert "no line runs through" in open_grid.faults(broken({3: "PQ"}))[0]
    assert "starts before the line above it" in open_grid.faults(broken(order=["DEFGHI", "ABC", "JKLMNO", "PQR", "BHN", "CIO", "DJP", "EKQ"]))[0]
    assert "turned half round" in open_grid.faults(broken({4: "BH"}))[0]
    assert "quotes the preamble's words" in open_grid.faults(broken(words="something else"))[0]
    assert "one row more than the grid has" in open_grid.faults(broken(pairs=["A", "F", "LM", "R"]))[0]


DASHED = ("After the first entry of an answer letter into a cell within the square marked by dashed lines, all subsequent answer letters "
          "must be entered following a chain of knight's moves.")


def leaping(across=((0, 2), (1, 2), (2, 2), (4, 3), (2, 4)), down=((2, 0), (2, 1), (2, 2), (0, 1), (1, 3))):
    """SQUARE with its middle square dashed: each row and column, but the two that come to the middle go on by knight's moves."""
    rows = [list(across) if k == 2 else [(x, k) for x in range(5)] for k in range(5)]
    cols = [list(down) if k == 2 else [(k, y) for y in range(5)] for k in range(5)]
    p = traced("knights", [(run, "") for run in rows + cols])
    p["offGrid"][0]["heading"], p["offGrid"][5]["heading"] = "Across", "Down"
    return {**p, "preamble": DASHED, "drawn": [{"points": [[2, 2], [3, 2], [3, 3], [2, 3], [2, 2]], "dashed": True}]}


def test_a_line_leaps_as_a_knight_once_it_comes_to_the_dashed_square():
    assert open_grid.faults(leaping()) == []
    assert "no knight's move leads from 2,2 to 3,2" in open_grid.faults(leaping(across=[(x, 2) for x in range(5)]))[0]
    assert "it does not run across from 0,2 to 2,3" in open_grid.faults(leaping(across=[(0, 2), (2, 3), (2, 2), (4, 3), (2, 4)]))[0]
    assert "it ends at 1,2, neither at a bar nor at the edge" in open_grid.faults(leaping(across=[(0, 2), (1, 2)]))[0]
    assert "marks no one square with dashes" in open_grid.faults({**leaping(), "preamble": "Answers go in."})[0]
    assert "marks no one square with dashes" in open_grid.faults({**leaping(), "drawn": []})[0]
    p = leaping()
    p["offGrid"] = [p["offGrid"][2], p["offGrid"][5], *p["offGrid"][6:]]    # hardly a row left to check the columns
    p["offGrid"][0]["heading"] = "Across"
    assert open_grid.faults(p)
    bars = [".....", ".....", "r....", ".....", "....."]
    assert "it passes the bar between 0,2 and 1,2" in open_grid.faults({**leaping(), "bars": bars})[0]


def eight_ways(more=()):
    """SQUARE as octagons and small squares: every row and column, its direction after its first letter."""
    p = traced("compass", [*lattice(), *more])
    p["board"] = {"shape": "octagon"}
    for item, way in zip(p["offGrid"], "EWSN" * 5):
        word = item["solution"]
        item.update(solution=word[0] + way + word[1:])
        item["clue"]["enumeration"] = "6"
    return p


def test_the_points_of_the_compass_in_an_answer_are_the_way_to_the_letters_after_them():
    assert open_grid.compass_ways("SCANTED") == ("CATD", [[], [(0, -1)], [(1, 0)]])
    assert open_grid.compass_ways("ANET") == ("AT", [[(1, 0), (1, -1)]])                  # east, or north-east
    p = eight_ways()
    assert open_grid.faults(p) == [] == puzzle_integrity.board_faults(p)
    assert groups.off_grid_count(p, "1-offgrid") == 6                                       # the whole answer is counted
    p["offGrid"][0]["solution"] = "ASBCDF"
    assert "its directions do not lead from 0,0 to 1,0" in " ".join(open_grid.faults(p))
    slant = [(k, k) for k in range(5)]
    p = eight_ways([(slant, "")])
    p["offGrid"][-1]["solution"] = "ASEHOVC"
    assert open_grid.faults(p) == []
    p["board"]["squareFirst"] = True                                                        # now small squares, which do not touch
    assert "do not touch: 0,0 to 1,1" in open_grid.faults(p)[0]


def test_a_line_that_gives_no_direction_goes_straight_on_from_its_first_step():
    assert open_grid.off_compass("CART", [(0, 0), (1, 1), (2, 2), (3, 3)]) is None
    assert "going straight on" in open_grid.off_compass("CART", [(0, 0), (1, 1), (2, 2), (3, 2)])
    assert open_grid.off_compass("CANT", [(0, 1), (1, 1), (1, 0)]) is None


def falling():
    """Four rows named 4 to 1 from the top, over a bar, two squares of one line side by side, and a bar on top of them."""
    rows, way = ("ABCD", "FGHI", "JKLM", "OPQR"), "across"
    page = {"dimensions": {"cols": 4, "rows": 4}}
    clues = {f"{n}-{way}": (f"Row {n}", None) for n in range(1, 5)} | {f"unnumbered-{n}": (f"Shape {n}", None) for n in range(1, 4)}
    said = ["...."] * 4, {(y, 0): 4 - y for y in range(4)}, clues, "Shapes drop from the top.", ("drop from the top", "pieces")
    assert "under no title" in typed.open_puzzle(*said)[1]
    lines = [{**({"heading": "Rows"} if n == 1 else {}), "label": str(n), "clue": {"text": f"Row {n}"}} for n in range(1, 5)]
    lines += [{**({"heading": "Shapes"} if n == 1 else {}), "clue": {"text": f"Shape {n}"}} for n in range(1, 4)]
    body, why = typed.open_puzzle(*said, [lines, lines])
    assert why is None and [item.get("heading") for item in body["offGrid"]] == ["Rows", None, None, None, "Shapes", None, None]
    p = {**page, **body, "figures": [{"kind": "piece", "name": "I", "rows": [[""]] * 4}, {"kind": "piece", "name": "O", "rows": [["", ""]] * 2},
                                     {"kind": "piece", "name": "T", "rows": [["", "", ""], ["-", "", "-"]]}]}
    return p, rows


def test_shapes_fall_in_the_order_of_their_clues_and_fill_the_grid():
    p, rows = falling()
    assert open_grid.faults(p) == []
    assert "The shapes fall from the top" in (said := solve_packet.packet({**p, "id": "made-1", "name": "Made up"})) and "jigsaw piece" in said
    for e, row in zip(p["entries"], rows):
        e["solution"] = row
    for item, answer in zip(p["offGrid"], rows[::-1]):
        item["solution"] = answer
    paths = ("3,3 2,3 1,3 0,3", "0,1 1,1 1,2 0,2 3,1 2,1 2,2 3,2", "0,0 1,0 2,0 3,0")
    for item, path in zip(p["offGrid"][4:], paths):
        item.update(path=path, solution="".join(rows[int(sq[2])][int(sq[0])] for sq in path.split()))
    assert open_grid.faults(p) == [] == puzzle_integrity.loose_faults({**p, "solutions": {"origin": "solve"}})
    early = copy.deepcopy(p)
    early["offGrid"][4:] = [p["offGrid"][k] for k in (6, 5, 4)]
    assert "cannot fall there in the order of the clues" in open_grid.faults(early)[0]
    bent = copy.deepcopy(p)
    bent["offGrid"][4].update(path="3,3 2,3 1,3 1,2", solution="RQPK")
    assert "goes into no shape the page prints" in open_grid.faults(bent)[0]
    wrong = copy.deepcopy(p)
    wrong["offGrid"][0]["solution"] = "OPQS"
    assert "does not read along its row" in open_grid.faults(wrong)[0]
    assert "figures" in open_grid.faults({**p, "figures": p["figures"][:0]})[0]


def test_the_stem_of_a_shape_no_walk_goes_through_is_its_first_letter_or_its_last():
    bar, stem = ((0, 0), (1, 0), (2, 0)), (1, 1)
    assert sorted(open_grid.orders((*bar, stem))) == sorted([(*bar, stem), (*bar[::-1], stem), (stem, *bar), (stem, *bar[::-1])])
    assert len(open_grid.orders(((0, 0), (1, 0), (0, 1), (1, 1)))) == 8                     # round a square from any of its four


def test_each_line_of_a_page_with_two_ways_keeps_its_own():
    loose = [[{"heading": "Shoots", "label": "1", "clue": {"text": "Pet"}}, {"heading": "Roots", "label": "2", "clue": {"text": "Points"}}]] * 2
    clues = {"1": ("Pet", None), "2": ("Points", None)}
    told = ("two kinds of line", "up=SHOOTS; down=ROOTS")
    p, why = typed.open_puzzle(["...."] * 3, {(2, 0): 1, (0, 3): 2}, clues, "There are two kinds of line.", told, loose)
    assert why is None and p["openGrid"] == {"way": "own"} and [item["way"] for item in p["offGrid"]] == ["up", "down"]
    p = {"dimensions": {"cols": 4, "rows": 3}, **p}
    assert open_grid.faults(p) == []
    said = solve_packet.packet({**p, "id": "made-1", "name": "Made up"})
    assert "[1] Pet -- goes up" in said and "[2] Points -- goes down" in said
    for e, row in zip(p["entries"], ("XETS", "XAAE", "CTSX")):
        e["solution"] = row
    p["offGrid"][0]["solution"], p["offGrid"][1]["solution"] = "CAT", "SEAS"
    assert open_grid.faults(p) == []
    p["offGrid"][1]["solution"], p["offGrid"][0]["solution"] = "SET", "CTS"     # a T above the E, and a level line
    assert len(open_grid.faults(p)) == 2
    del p["offGrid"][0]["way"]
    assert "a `way` of its own" in open_grid.faults(p)[0]
    titled = [[{**item, "heading": "Leaves"} for item in loose[0]]] * 2
    assert "neither of the headings" in typed.open_puzzle(["...."] * 3, {(2, 0): 1, (0, 3): 2}, clues, "There are two kinds of line.", told, titled)[1]


def test_a_maze_files_from_its_walls_and_its_numbers():
    p, why = typed.open_puzzle(["r...", "..b.", "...."], {(0, 0): 1, (2, 3): 2}, {"1": ("Pet", "3"), "2": ("Fish", "3")},
                               "Answers go through no wall.", ("go through no wall", "touching"))
    assert why is None and p["bars"] == ["r...", "..b.", "...."] and open_grid.faults({"dimensions": {"cols": 4, "rows": 3}, **p}) == []


def test_a_row_with_a_clue_and_a_number_not_printed_are_refused():
    p = page()
    p["entries"][0]["clue"] = {"text": "Not a row's"}
    assert open_grid.faults(p)
    p = page()
    p["offGrid"][0]["label"] = "9"
    assert open_grid.faults(p)


def chess_page():
    """A small board, squares 1 and 2 over 3 and 4 with a black square between, each used twice."""
    names = [["1", None, "2", None], [None, "3", None, "4"]]
    line = lambda label, word, path: {"label": label, "clue": {"text": "Any", "enumeration": str(len(word))}, "solution": word,
                                      "path": path}
    cells = [(0, 0, "A"), (2, 0, "B"), (1, 1, "C"), (3, 1, "D")]
    return {"dimensions": {"cols": 4, "rows": 2}, "lightPaths": "line", "looseClues": True, "openGrid": {"way": "chess"},
            "squareLabels": names, "solutions": {"origin": "printed"},
            "entries": [{"number": n, "direction": "across", "position": {"x": x, "y": y}, "length": 1, "clue": {"lines": []},
                         "solution": ch} for n, (x, y, ch) in enumerate(cells, 1)],
            "offGrid": [line("K. 1-4", "ACBD", "0,0 1,1 2,0 3,1"), line("R. 2-1", "BA", "2,0 0,0"),
                        line("R. 3-4", "CD", "1,1 3,1")]}


def test_a_chess_line_goes_from_its_first_number_to_its_second_by_its_pieces_moves():
    p = chess_page()
    assert open_grid.chess_moves(p, "K", (1, 1)) == {(0, 0), (2, 0)}
    assert open_grid.chess_moves(p, "R", (0, 0)) == {(2, 0)}
    said = lambda q: " ".join(open_grid.faults(q))
    assert not any(bad in said(p) for bad in ("move", "end at", "only twice", "printed"))
    q = copy.deepcopy(p)
    q["offGrid"][1]["label"] = "K. 2-1"
    assert "no king's move" in said(q)
    q = copy.deepcopy(p)
    q["offGrid"][1]["label"] = "R. 2-3"
    assert "does not end at 3" in said(q)
    q = copy.deepcopy(p)
    del q["offGrid"][2]
    assert "only twice" in said(q)
    q = copy.deepcopy(p)
    q["offGrid"][2]["label"] = "R. 3-9"
    assert "a number not printed" in said(q)


def test_strips_of_triangles_are_filed_and_read_either_way_along_three_lines():
    grid = {"shape": "triangle", "columns": True, "strips": [[3, "1 . 2"], [2, ". . . . 3"], [2, ". . . . ."], [3, "4 . ."]],
            "bars": [[1, 4, 2, 4]]}
    clues = {n: ("Clue", None) for n in "1234"}
    p, why = typed_boards.strip_puzzle(clues, "Answers go either way.", grid, ("go either way", "strips"))
    assert why is None and [e["length"] for e in p["entries"]] == [3, 5, 5, 3] and len(p["board"]["bars"]) == 1
    assert "held" in typed_boards.strip_puzzle(clues, "Answers go down.", grid, ("go either way", "strips"))[1]
    assert "['5']" in typed_boards.strip_puzzle({**clues, "5": ("More", None)}, "Answers go either way.", grid, ("go either way", "strips"))[1]
    for e, row in zip(p["entries"], ("ABC", "DEFGH", "IJKLM", "NOP")):
        e["solution"] = row
    # 1 goes down and to the left; 2 and 3 go back along their strips
    for line, word in zip(p["offGrid"], ("AEDI", "CBA", "HGFED", "NOP")):
        line["solution"] = word
    assert open_grid.faults(p) == []
    p["offGrid"][1]["solution"] = "CBE"
    assert "2: CBE" in open_grid.faults(p)[0]


def test_lines_on_a_board_of_hexagons_run_any_of_six_ways():
    """Each row of hexagons stands half a square further right, so four of the eight steps of a square grid, and two aslant, touch."""
    grid = {"shape": "hex", "lines": [[2, "1 ."], [1, ". 2 ."], [2, "3 ."]]}
    clues, told = {n: ("Clue", None) for n in "123"}, ("any one of six directions", "sixways")
    said = "Enter them in any one of six directions."
    p, why = typed_boards.sixways_puzzle(clues, said, grid, told)
    assert why is None and [e["length"] for e in p["entries"]] == [2, 3, 2] and p["blank"] == ["o..", "...", "..o"]
    assert "held" in typed_boards.sixways_puzzle(clues, "Enter them.", grid, told)[1]
    assert typed_boards.starred("11-2") == "11*" == typed_boards.starred("11")
    assert "['4']" in typed_boards.sixways_puzzle({**clues, "4": ("More", None)}, said, grid, told)[1]
    for e, row in zip(p["entries"], ("AB", "CDE", "FG")):
        e["solution"] = row
    for line, word in zip(p["offGrid"], ("AC", "DB", "FC")):
        line["solution"] = word
    assert open_grid.faults(p) == []
    # the squares of A and E touch at no side, and neither does a line go on over the edge
    for word in ("AE", "ABA"):
        p["offGrid"][0]["solution"] = word
        assert f"1: {word}" in open_grid.faults(p)[0]
    p["offGrid"][0]["solution"] = "AC"
    assert "hexagons" in open_grid.faults({**p, "board": None})[0]


def test_two_diagrams_of_one_set_of_pieces_are_numbered_apart():
    """Two boards of triangles made of the same pieces, each with its own list of lines from 1 (Listener 3095)."""
    grid = {"shape": "triangle", "columns": True, "strips": [[1, "."], [0, "1 . 2"], [0, ""], [0, "2 . . 1"]],
            "diagrams": [{"heading": "Left", "rows": 2}, {"heading": "Right", "rows": 1}],
            "pieces": {"heading": "Pieces", "words": "each piece holds a word"}}
    clues = {"Left 1": ("Clue", "3"), "Left 2": ("Clue", "3"), "Right 1": ("Clue", "4"), "Right 2": ("Clue", "4"), "Pieces 1": ("Clue", "4")}
    said, told = "Go either way; each piece holds a word.", ("Go either way", "strips")
    p, why = typed_boards.strip_puzzle(clues, said, grid, told)
    assert why is None and [e["length"] for e in p["entries"]] == [1, 3, 4]
    assert ["cells" in e for e in p["entries"]] == [False, True, True]
    assert [(line.get("heading"), line["label"]) for line in p["offGrid"]] == [
        ("Left", "1"), (None, "2"), ("Right", "1"), (None, "2"), ("Pieces", "1")]
    held = lambda clues, said=said, grid=grid: typed_boards.strip_puzzle(clues, said, grid, told)[1]
    assert "Left does not print" in held({k: v for k, v in clues.items() if k != "Left 2"})
    assert "does not say what the `pieces` hold" in held(clues, "Go either way.")
    assert "one list of lines" in held({k: v for k, v in clues.items() if k != "Pieces 1"})
    assert "do not share out" in held(clues, grid={**grid, "diagrams": [{"heading": "Left", "rows": 1}, {"heading": "Right", "rows": 1}]})
    assert "do not fill" in held({**clues, "Pieces 1": ("Clue", "5")})
    p["preamble"] = said
    for e, row in zip(p["entries"], ("T", "SOP", "POTS")):
        e["solution"] = row
    for line, word in zip(p["offGrid"], ("SOP", "POS", "STOP", "POTS", "SPOT")):
        line["solution"] = word
    assert open_grid.faults(p) == []
    p["offGrid"][2]["solution"] = "SOP"    # the other diagram's word
    assert "Right 1: SOP does not read" in " ".join(open_grid.faults(p))
    p["offGrid"][2]["solution"], p["offGrid"][4]["solution"] = "STOP", "SPAT"
    assert "Left does not hold the letters" in " ".join(open_grid.faults(p))


def test_the_filer_holds_a_page_whose_preamble_or_numbers_do_not_say_it():
    clues = {"1": ("One", None)}
    told = ("may run any way", "")
    assert "has not the words" in typed.open_puzzle(ROWS, {(0, 0): 1}, clues, "Lights run across.", told)[1]
    assert "one printed number with a clue" in typed.open_puzzle(
        ROWS, {(0, 0): 1, (0, 1): 2}, clues, "Lights may run any way.", told)[1]


def test_an_open_chain_holds_its_lines_letters():
    chain = {"number": 9, "direction": "across", "position": {"x": 0, "y": 0}, "length": 6, "unnumbered": True,
             "chain": "open", "cells": [{"x": x, "y": 0} for x in range(3)] + [{"x": x, "y": 1} for x in (2, 1, 0)],
             "clue": {"lines": []}, "solution": "CATONE"}
    p = {"lightPaths": "line", "looseClues": True, "entries": [chain], "solutions": {"origin": "printed"},
         "offGrid": [{"label": "a", "clue": {"text": "Pet"}, "solution": "CAT"},
                     {"label": "b", "clue": {"text": "Every other square"}, "solution": "CTN"},
                     {"label": "c", "clue": {"text": "Reversed"}, "solution": "NOT"}]}
    assert puzzle_integrity.loose_faults(p) == []
    q = copy.deepcopy(p)
    q["offGrid"][0]["solution"] = "DOG"
    assert puzzle_integrity.loose_faults(q)
    # a whole ring of a round board is its plain run, so it has no `cells` (Listener 3256); elsewhere a chain needs them
    ring = copy.deepcopy(p)
    del ring["entries"][0]["cells"]
    assert puzzle_integrity.loose_faults(ring)
    assert puzzle_integrity.loose_faults({**ring, "board": {"shape": "round"}}) == []


def test_a_rings_line_holds_its_several_answers_joined():
    runs = [("TUGCATX", 0), ("ENVOI", 1)]       # a ring: with no X it would read CATTUG as one word
    p = {"lightPaths": "line", "looseClues": True, "board": {"shape": "round"}, "solutions": {"origin": "printed"},
         "entries": [{"number": n + 1, "direction": "across", "position": {"x": 0, "y": n}, "length": len(run), "unnumbered": True,
                      "chain": "open", "clue": {"lines": []}, "solution": run} for run, n in runs],
         "offGrid": [{"label": "1", "answers": 3, "clue": {"text": "Pet tower ends"}, "solution": "CATTUGENVOI"}]}
    assert puzzle_integrity.loose_faults(p) == []
    for answers, solution in ((2, "CATTUGENVOI"), (3, "CATTUGENVOY"), (4, "CATTUGENVOI"), (3, "CATTUGDOG")):
        line = {**p["offGrid"][0], "answers": answers, "solution": solution}
        assert puzzle_integrity.loose_faults({**p, "offGrid": [line]}), (answers, solution)
    assert not open_grid.parts_along(["CATONE"], "CATON", 2), "a piece of two letters proves nothing"


def test_one_letter_entries_of_a_page_with_no_numbers():
    words = "answers to one further clue must be replaced by a single-letter grid entry"

    def light(n, way, x, y, size):
        return {"number": n, "direction": way, "position": {"x": x, "y": y}, "length": size, "clue": {"lines": []}}
    p = {"id": "x-1", "looseClues": True, "oneSquareLights": True, "preamble": words, "dimensions": {"cols": 3, "rows": 2},
         "bars": ["b..", "r.."],
         "preambleGrants": [{"grants": ["replacedWord"], "count": 1, "words": words}],
         "entries": [light(1, "across", 0, 0, 3), light(4, "across", 0, 1, 1), light(5, "across", 1, 1, 2),
                     light(2, "down", 1, 0, 2), light(3, "down", 2, 0, 2)]}
    assert puzzle_integrity.lone_faults(p) == []
    flags = []
    puzzle_integrity.check_numbering(p, flags)
    assert flags == [], flags
    assert puzzle_integrity.lone_faults({**p, "preambleGrants": []}), "nothing says an answer is one letter"
    assert puzzle_integrity.lone_faults({**p, "preambleGrants": [{**p["preambleGrants"][0], "count": 2}]}), "the page says two"
    puzzle_integrity.check_numbering({**p, "entries": [{**e, "number": 6} if e["length"] == 1 else e for e in p["entries"]]}, flags)
    assert flags, "a number out of reading order"


def strode(*lines):
    """SQUARE with the lines `lines` (number, its square, "across" or "down", its length), each read in strides of its number."""
    p = {"dimensions": {"cols": 5, "rows": 5}, "lightPaths": "line", "openGrid": {"way": "strides"}, "looseClues": True,
         "squareLabels": [[""] * 5 for _ in range(5)], "entries": open_grid.row_entries(["....."] * 5), "offGrid": []}
    for e, row in zip(p["entries"], SQUARE):
        e["solution"] = row
    for k, (n, (x, y), to, many) in enumerate(lines):
        p["squareLabels"][y][x] = str(n)
        run = [((x + i * n) % 5, y) if to == "across" else (x, (y + i * n) % 5) for i in range(many)]
        p["offGrid"].append({**({"heading": to.title()} if not k or lines[k - 1][2] != to else {}), "label": str(n),
                             "clue": {"text": "A clue"}, "solution": "".join(SQUARE[v][u] for u, v in run)})
    return p


def test_a_line_in_strides_of_its_number_is_proved_on_a_page_that_says_no_way():
    p = strode(*((n, (k, k), "across", 5) for k, n in enumerate((2, 3, 7, 8, 9))),
               *((n, ((k + 1) % 5, k), "down", 5) for k, n in enumerate((12, 13, 14, 16, 17))))
    assert open_grid.faults(p) == []
    assert open_grid.proved_way({**p, "openGrid": True}) == "strides"
    p["offGrid"][0]["solution"] = p["offGrid"][0]["solution"][::-1]
    assert "does not read in strides of its number" in open_grid.faults(p)[0]
    assert open_grid.proved_way({**p, "openGrid": True}) is None


def test_two_lines_of_one_list_share_squares_only_where_the_page_itself_lays_them_so():
    p = {"dimensions": {"cols": 5, "rows": 1}, "lightPaths": "line", "openGrid": {"way": "heading", "overlaps": True}, "looseClues": True,
         "squareLabels": [["1", "", "2", "", ""]], "entries": open_grid.row_entries(["....."]),
         "offGrid": [{"heading": "Across", "label": "1", "clue": {"text": "Fish", "enumeration": "4"}, "solution": "GARS"},
                     {"label": "2", "clue": {"text": "Points", "enumeration": "3"}, "solution": "RSE"}]}
    p["entries"][0]["solution"] = "GARSE"
    assert open_grid.faults(p) == []
    assert open_grid.faults({**p, "openGrid": {"way": "heading"}}) == ["openGrid: 1 and 2 run across over one square"]
    p["offGrid"][0]["clue"]["enumeration"] = "2"        # by its count it stops before 2
    assert "`overlaps` is of a page" in open_grid.faults(p)[0]


def test_a_page_of_numbers_overlaps_where_the_digits_need_the_squares():
    said = "A number in the range 1 to 25 is to be entered in each cell"        # Listener 4062
    p = {"dimensions": {"cols": 5, "rows": 1}, "numeric": True, "openGrid": {"way": "heading", "overlaps": True}, "looseClues": True, "preamble": said,
         "preambleGrants": [{"grants": ["fullSquares"], "words": said}], "squareLabels": [["1", "", "2", "", ""]],
         "offGrid": [{"heading": "Across", "label": "1", "clue": {"text": "A", "enumeration": "5"}},
                     {"label": "2", "clue": {"text": "B", "enumeration": "2"}}]}
    assert open_grid.forced_overlap(p) == ("1", "2")        # five digits take three squares or more
    p["offGrid"][0]["clue"]["enumeration"] = "4"            # four may stop before 2
    assert open_grid.forced_overlap(p) is None
    p["offGrid"][0]["clue"]["enumeration"] = "5"
    assert open_grid.forced_overlap({**p, "preamble": "Some squares hold two digits"}) is None


def test_the_preamble_counts_the_answers_left_out_of_the_grid():
    p = {**blank("either", "GARS", "AX", "TANGRAM"), "openGrid": {"way": "either", "ignored": 1},
         "preamble": "One of the remaining clues must be ignored for the purpose of filling the grid."}
    for e, row in zip(p["entries"], ("GARS", "EXXE")):
        e["solution"] = row
    assert open_grid.faults(p) == []
    assert "does not read" in open_grid.faults({**p, "openGrid": {"way": "either"}})[0]
    assert open_grid.faults({**p, "preamble": "After filling the grid, one answer is lost; 1 answers are left over."}) == []    # Listener 3969's words
    told = ("1 definitionless clues (see below) that interrupt the order do not lead to across or down lights and should be ignored during "
            "the construction of the grid pattern.")       # Listener 3130's words
    assert open_grid.faults({**p, "preamble": told}) == []
    assert "`ignored` is the count" in open_grid.faults({**p, "preamble": told.replace("1 def", "Five def")})[0]
    assert "`ignored` is the count" in open_grid.faults({**p, "preamble": told.replace("do not lead to across or down lights and ", "")})[0]
    assert "`ignored` is the count" in open_grid.faults({**p, "preamble": "Another."})[0]
    p["offGrid"][2]["solution"] = "GE"      # all of them read: none is left out
    assert "1 of the answers left out of the grid, and 0 do not read" in open_grid.faults(p)[0]


def test_a_list_may_name_its_clues_otherwise_than_the_diagram():
    rows, numbers, said = ["...", "..."], {(0, 0): 1, (1, 2): 2}, "Moves are clued under their pieces."
    told = ("clued under their pieces", "own-names")

    def filed(*labels, printed=numbers):
        lines = [{"label": n, "clue": {"text": f"Clue {i}"}} for i, n in enumerate(labels)]
        return typed.open_puzzle(rows, printed, {}, said, told, [lines, lines])

    body, why = filed("K1", "K2", "Q1")
    assert why is None and body["openGrid"] == {"ownNames": True}, why
    assert body["marked"] == [{"x": 0, "y": 0, "text": "1"}, {"x": 2, "y": 1, "text": "2"}] and not any(map(any, body["squareLabels"]))
    p = {"dimensions": {"cols": 3, "rows": 2}, **body}
    assert open_grid.faults(p) == []
    assert any("ownNames" in f for f in open_grid.faults({**p, "marked": []}))
    assert filed("1", "1", "2")[1] is None    # which 1 the diagram's is, the list does not say
    assert "`own-names` is of a list" in filed("1", "2")[1]
    assert "`own-names` is of a list" in filed("1", "2", printed={})[1]
    # a page that turns each entry after its clue names a square by the edges: no line starts where its name says
    edges = {"top": {"labels": ["1", "2", "3"]}, "left": {"labels": ["A", "B"]}}
    lines = [{"label": n, "clue": {"text": f"Clue {n}"}} for n in ("A1", "2B")]
    body, why = typed.open_puzzle(rows, {}, {}, said, told, [lines, lines], edges)
    assert why is None and body["openGrid"] == {"ownNames": True} and not any("starts" in item for item in body["offGrid"]), why
    turned = {"dimensions": {"cols": 3, "rows": 2}, **body}
    assert open_grid.faults({**turned, "edgeLabels": edges}) == [] and any("ownNames" in f for f in open_grid.faults(turned))


def test_a_square_of_an_open_grid_may_print_two_numbers(tmp_path):
    path = tmp_path / "listener-1.a.numbers"
    path.write_text("1,3 0 0\n2 1 2\n", encoding="utf-8")
    assert typed.numbers_of(path) is None    # an ordinary page's square prints one
    numbers = typed.numbers_of(path, pairs=True)
    assert numbers == {(0, 0): "1 3", (1, 2): 2}
    lines = [{"label": n, "clue": {"text": f"Clue {n}"}} for n in "123"]
    said = "Entries wind about the grid."
    body, why = typed.open_puzzle(["...", "..."], numbers, {}, said, ("wind about", ""), [lines, lines])
    assert why is None and body["squareLabels"] == [["1 3", "", ""], ["", "", "2"]], why
    p = {"dimensions": {"cols": 3, "rows": 2}, **body}
    assert open_grid.faults(p) == [] and open_grid.starts(p) == {"1": [(0, 0)], "2": [(2, 1)], "3": [(0, 0)]}
    assert "not one printed number" in typed.open_puzzle(["...", "..."], numbers, {}, said, ("wind about", ""), [lines[:2]] * 2)[1]
    path.write_text("1,3 0 0\n4 0 0\n", encoding="utf-8")
    assert typed.numbers_of(path, pairs=True) is None


def test_a_maze_line_goes_down_or_across_through_no_bar_to_a_dead_end():
    """Listener 2717: the bars are a maze's walls, and they leave so few walks that a bend is no free choice."""
    said = ("All lights are entered sideways and down through the maze, never up. All lights, except the way out, finish at a dead-end.")

    def page(laid=(("1", "CAT", "0,0 1,0 1,1"), ("2", "OT", "0,1 1,1")), **change):
        return {"preamble": said, "dimensions": {"cols": 2, "rows": 2}, "lightPaths": "line", "looseClues": True, "openGrid": {"way": "maze"},
                "bars": ["..", ".."], "squareLabels": [["1", ""], ["2", ""]],
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 2, "clue": {"lines": []},
                             "solution": row} for y, row in enumerate(("CA", "OT"))],
                "offGrid": [{"label": k, "clue": {"text": "x"}, "solution": word, "path": path} for k, word, path in laid], **change}

    assert any("does not say that lights go sideways" in why for why in open_grid.maze_faults(page(preamble="")))
    assert any("no bars" in why for why in open_grid.maze_faults(page(bars=None)))
    assert not [why for why in open_grid.maze_faults(page()) if "openGrid maze" in why]
    barred = open_grid.maze_faults(page(bars=["r.", ".."]))
    assert any("line 1: CAT does not go by its `path`" in why for why in barred)


def test_a_boustrophedon_line_follows_the_line_before_along_one_track():
    """Listener 4021: the order of the list fixes where every line starts, but for the few squares skipped."""
    said = ("Clues to the maze are given in order, starting at 1 down, and entries continue in boustrophedon style, later switching "
            "to across.")
    assert open_grid.boustrophedon_track((2, 2)) == [(0, 0), (0, 1), (1, 1), (1, 0), (1, 0), (0, 0), (0, 1), (1, 1)]

    def page(laid=(("CO", "0,0 0,1"), ("TA", "1,1 1,0")), **change):
        return {"preamble": said, "dimensions": {"cols": 2, "rows": 2}, "lightPaths": "line", "looseClues": True,
                "openGrid": {"way": "boustrophedon"},
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 2, "clue": {"lines": []},
                             "solution": row} for y, row in enumerate(("CA", "OT"))],
                "offGrid": [{"clue": {"text": "x"}, "solution": word, "path": path} for word, path in laid], **change}

    assert any("does not say that the entries go in order" in why for why in open_grid.boustrophedon_faults(page(preamble="")))
    wrong = open_grid.boustrophedon_faults(page(laid=(("CT", "0,0 1,1"), ("TA", "1,1 1,0"))))
    assert any("does not go by its `path` along the track" in why for why in wrong), wrong
    assert not [why for why in open_grid.boustrophedon_faults(page()) if "openGrid boustrophedon" in why]


def test_superimposed_lines_share_their_rows_between_them():
    """Listener 1857, 2148: two puzzles in one grid, each row and column shared by two answers."""
    said = ("One is superimposed on the other so that every square in the diagram contains a letter. The first of each pair of clues "
            "leads to the light which begins in the first square of the line or column in question. Further assistance is given by the "
            "diagonal clues, indicated by the co-ordinates of the squares in which they (respectively) start and finish.")
    laid = (("a", "C", "0,0"), ("a", "A", "1,0"), ("b", "O", "0,1"), ("b", "T", "1,1"), ("c", "C", "0,0"), ("c", "O", "0,1"),
            ("d", "A", "1,0"), ("d", "T", "1,1"), ("ac-bd", "CT", "0,0 1,1"))

    def page(lines=laid, **change):
        return {"preamble": said, "dimensions": {"cols": 2, "rows": 2}, "lightPaths": "line", "looseClues": True,
                "openGrid": {"way": "superimposed"}, "edgeLabels": {"left": {"labels": ["a", "b"]}, "top": {"labels": ["c", "d"]}},
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 2, "clue": {"lines": []},
                             "solution": row} for y, row in enumerate(("CA", "OT"))],
                "offGrid": [{"label": k, "clue": {"text": "x"}, "solution": word, "path": path} for k, word, path in lines], **change}

    assert any("does not say that one puzzle is superimposed" in why for why in open_grid.superimposed_faults(page(preamble="")))
    swapped = [laid[1], laid[0], *laid[2:]]
    assert any("do not go forward and share its squares" in why for why in open_grid.superimposed_faults(page(swapped)))
    slant = [*laid[:-1], ("ac-bd", "CO", "0,0 0,1")]
    assert any("not the diagonal its label gives" in why for why in open_grid.superimposed_faults(page(slant)))
    assert not [why for why in open_grid.superimposed_faults(page()) if "openGrid superimposed" in why]


def test_an_elbow_line_is_the_light_at_its_number_and_a_down_one():
    """Listener 2213: the bars fix every light, so a line chooses only its way and its down light."""
    said = ("Each answer is split between two lights, a horizontal (numbered) and a vertical. Half the answers begin horizontally, left "
            "to right, and end vertically downwards; the rest begin vertically upwards and end horizontally, right to left.")

    def page(laid=(("1", "CAAT", "0,0 1,0 1,0 1,1"), ("2", "TOTO", "0,1 0,0 1,1 0,1")), **change):
        return {"preamble": said, "dimensions": {"cols": 2, "rows": 2}, "lightPaths": "line", "looseClues": True,
                "openGrid": {"way": "elbow"}, "bars": ["..", ".."], "squareLabels": [["1", ""], ["2", ""]],
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 2, "clue": {"lines": []},
                             "solution": row} for y, row in enumerate(("CA", "OT"))],
                "offGrid": [{"label": k, "clue": {"text": "x"}, "solution": word, "path": path} for k, word, path in laid], **change}

    assert open_grid.bar_runs((2, 2), ["r.", ".."], False) == [[(0, 1), (1, 1)]]
    assert any("does not say that each answer is split" in why for why in open_grid.elbow_faults(page(preamble="")))
    wrong = open_grid.elbow_faults(page(laid=(("1", "CAOT", "0,0 1,0 0,1 1,1"),)))
    assert any("does not go by its `path`" in why for why in wrong), wrong


def test_an_interlock_line_is_an_across_light_and_a_down_one_that_crosses_it():
    """Listener 2834: the lights are one closed chain, two to a clue, and the page prints no number."""
    said = ("The lights form a chain of words, alternately across and down, such that each interlocks with the next and the last word "
            "interlocks with the first. Each clue is really two clues, placed side by side.")

    def page(laid=(("1", "CAAO", "0,0 1,0 1,0 1,1"), ("2", "TOCT", "0,1 1,1 0,0 0,1")), **change):
        return {"preamble": said, "dimensions": {"cols": 2, "rows": 2}, "lightPaths": "line", "looseClues": True,
                "openGrid": {"way": "interlock"}, "bars": ["..", ".."],
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 2, "clue": {"lines": []},
                             "solution": row} for y, row in enumerate(("CA", "TO"))],
                "offGrid": [{"label": k, "clue": {"text": "x"}, "solution": word, "path": path} for k, word, path in laid], **change}

    def why(**change):
        return " / ".join(open_grid.interlock_faults(page(**change)))

    assert "closed chain" in why(preamble="") and "no bars" in why(bars=None)
    assert "takes no" in why(openGrid={"way": "interlock", "unprinted": True})
    assert "2 clues for 1 lights across and 2 down" in why(bars=["r.", ".."])
    assert "does not read along its `path`" in why(laid=(("1", "CAOT", "0,0 1,0 1,0 1,1"), ("2", "TOCT", "0,1 1,1 0,0 0,1")))
    assert "each light serves one line" in why(laid=(("1", "CAAO", "0,0 1,0 1,0 1,1"), ("2", "CAAO", "0,0 1,0 1,0 1,1")))
    assert "serves" not in why(laid=(("1", "CAAO", "0,0 1,0 1,0 1,1"), ("2", "TOCT", "0,1 1,1 0,0 0,1")))


def test_letters_sorted_into_diagrams_are_paid_for_once_and_a_wrong_fill_still_fails():
    """Listener 2657: three diagrams, a category of letters to each, and every light in all three."""
    said = ("The letters of the alphabet have been divided into two categories, labelled I and II. Letters in category I (which includes A) "
            "are to be entered in diagram I: similarly, those in category II (which includes B). The normal order of the letters in the "
            "lights, apart from this division, is preserved.")
    # vowels and consonants, two 2x2 diagrams a column apart
    lines = [("Across", "1", "BACE", "0,0"), (None, "3", "DIFO", "0,1"), ("Down", "1", "BADI", "0,0"), (None, "2", "CEFO", "1,0")]
    paths = ["3,0 0,0 4,0 1,0", "3,1 0,1 4,1 1,1", "3,0 0,0 3,1 0,1", "4,0 1,0 4,1 1,1"]

    def page(change=None, preamble=said):
        laid = [(head, label, *(change or {}).get(k, (word, path))) for k, ((head, label, word, _), path) in enumerate(zip(lines, paths))]
        return {"preamble": preamble, "dimensions": {"cols": 5, "rows": 2}, "lightPaths": "line", "looseClues": True,
                "openGrid": {"ownNames": True}, "bars": [".....", "....."], "squareLabels": [[""] * 5] * 2,
                "marked": [{"x": x + by, "y": y, "text": text} for by in (0, 3) for x, y, text in ((0, 0, "1"), (1, 0, "2"), (0, 1, "3"))],
                "entries": [{"number": 2 * y + k + 1, "direction": "across", "position": {"x": 3 * k, "y": y}, "length": 2,
                             "clue": {"lines": []}, "solution": word} for y, row in enumerate((("AE", "BC"), ("IO", "DF"))) for k, word in enumerate(row)],
                "offGrid": [{**({"heading": head} if head else {}), "label": label, "clue": {"text": "x", "enumeration": "4"},
                             "solution": word, "path": path} for head, label, word, path in laid]}

    def why(sure=None, **change):
        puzzle = page(**change)
        was = open_grid.SURE
        try:
            open_grid.SURE = was if sure is None else sure
            return " / ".join(open_grid.faults(puzzle))
        finally:
            open_grid.SURE = was

    assert open_grid.sorted_count(page()) == 2 and open_grid.sorted_told(page()) == {"A": 0, "B": 1}
    assert open_grid.sorted_count(page(preamble="")) is None
    assert open_grid.sorted_told({"preamble": "category I (which includes A): those in categories II and III (which include, respectively, B and C)"}) == {
        "A": 0, "B": 1, "C": 2}
    # a light of one square in each diagram, shut in by a bar
    assert [d["1", "across"] for d in open_grid.sorted_lights({**page(), "bars": ["r..r.", "....."]})] == [[(0, 0)], [(3, 0)]]
    # eight crossings of two bits each do not pay for the 24 letters the preamble leaves
    assert "worth 16 bits" in why() and "24 letters, 24 bits" in why()
    assert not why(sure=-8.5)
    # two letters of an answer swapped, in its word, or in its squares
    assert why(sure=-99, change={0: ("CABE", paths[0])})
    assert "does not keep the order" in why(sure=-99, change={0: ("CABE", "4,0 0,0 3,0 1,0")})
    assert why(sure=-99, change={0: ("ABCE", paths[0])})
    # another light's squares, and a letter in the diagram of the other category
    assert "does not fill the light of its number" in why(sure=-99, change={0: ("DIFO", paths[1])})
    wrong = page()
    wrong["preamble"] = said.replace("includes A", "includes E").replace("includes B", "includes A")
    assert "puts A in diagram 1, and it belongs in diagram 2" in " / ".join(open_grid.faults(wrong))
    assert "3 categories, and the page has 2" in why(preamble=said.replace("two", "three"))


def test_snakes_and_ladders_lines_follow_one_another_along_the_board():
    """Listener 2313: the board fixes where every throw lands; only a snake chooses a side."""
    assert open_grid.snakes_track((2, 2)) == [(0, 1), (1, 1), (1, 0), (0, 0)]

    def page(laid=(("AB", "0,1 1,1", "Throw"), ("BC", "1,1 1,0", "Ladder-word"), ("CD", "1,0 0,1", "Snake-word")), **change):
        return {"preamble": "Snake-words and ladder-words are unclued.", "dimensions": {"cols": 2, "rows": 2}, "lightPaths": "line",
                "looseClues": True, "openGrid": {"way": "snakes"},
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 2, "clue": {"lines": []},
                             "solution": row} for y, row in enumerate(("XC", "DB"))],
                "offGrid": [{"label": str(k), "clue": {"text": text}, "solution": word, "path": path}
                            for k, (word, path, text) in enumerate(laid, 1)], **change}

    assert any("does not speak" in why for why in open_grid.snakes_faults(page(preamble="")))
    wrong = open_grid.snakes_faults(page(laid=(("AB", "0,1 1,1", "Throw"), ("BC", "1,1 1,0", "Throw"))))
    assert any("line 2: BC does not go by its `path`" in why for why in wrong), wrong


def test_golf_holes_tee_off_beside_the_green_before():
    """Listener 4211: the greens and two tees are printed, and each other tee touches the green before it."""
    assert [(0, 0), (1, 0), (1, 1)] in list(open_grid.golf_holes([(0, 0)], 3, (2, 2), {(1, 1)}))
    assert list(open_grid.golf_holes([(0, 0)], 3, (2, 2), {(1, 0)})) == []
    said = ("The 18 greens are shown as circles. Each hole either runs straight to its green or is a dogleg having one 90-degree turn. "
            "Tees (except 1 and 10) are horizontally or vertically adjacent to the preceding green. No hole runs diagonally and no "
            "two share a cell.")
    page = {"preamble": said, "dimensions": {"cols": 2, "rows": 2}, "openGrid": {"way": "golf"}, "marked": [], "entries": [], "offGrid": []}
    assert any("does not mark the greens" in why for why in open_grid.golf_faults(page))
    assert any("does not say" in why for why in open_grid.golf_faults({**page, "preamble": ""}))


def test_a_line_that_crosses_an_offset_goes_on_a_row_lower_or_higher():
    """Listener 3588: an answer that crosses the fault moves a row, and where answers clash they make a settlement between them."""
    settle, cross = "Where solutions clash, a settlement must be reached", "Any solution crossing the line must be translated thematically"
    names = sorted(open_grid.MEMBERS["settlements"])

    def page(right=1, words=settle, bars=("r..",) * 23, lines=(), **change):
        """Three columns, the line after the first: each name's two lines meet in its square of the middle column."""
        given = [line for k, name in enumerate(names) for line in ((f"{2 * k + 1}", "X" + name[:4]), (f"{2 * k + 2}", name[4:] + "Y"))]
        given = [*{**dict(given), **dict(lines)}.items()]
        labels = [["", "", ""] for _ in range(23)]
        for k in range(len(names)):
            labels[2 * k][0], labels[2 * k + 1][1] = f"{2 * k + 1}", f"{2 * k + 2}"
        return {"preamble": f"{settle}. {cross}.", "openGrid": {"way": "cardinal", "partSquares": words, "offset": {"words": cross, "after": 1, "right": right}},
                "dimensions": {"cols": 3, "rows": 23}, "preambleGrants": [{"words": settle, "grants": ["fullSquares"]}], "squareLabels": labels,
                "bars": list(bars), "offGrid": [{"label": n, "clue": {"text": "x", "enumeration": str(len(word))}, "solution": word} for n, word in given],
                "entries": [], "lightPaths": "line", "looseClues": True, **change}
    letters = {at: part for k, name in enumerate(names) for at, part in (((0, 2 * k), "X"), ((1, 2 * k + 1), name), ((2, 2 * k + 1), "Y"))}
    assert open_grid.offset_page_faults(page()) == [] == open_grid.part_faults(page(), letters)
    assert "XDEAT does not read from its number" in open_grid.part_faults(page(right=-1), letters)[0]
    leftward = open_grid.offset_ray([(2, 5), (1, 5), (0, 5)], (-1, 0), (3, 23), {"after": 1, "right": 1})
    assert leftward == [(2, 5), (1, 5), (0, 4)] and open_grid.offset_ray([(0, 5), (0, 6)], (0, 1), (3, 23), {"after": 1, "right": 1}) == [(0, 5), (0, 6)]
    # each letter of a name is of one line: two that take one letter both, or one line that takes them all, settle nothing
    shared = open_grid.part_faults(page(lines=[("2", names[0][3:] + "Y")]), letters)
    assert "do not make between them" in shared[0], shared
    assert "no member of the list" in open_grid.part_faults(page(), {**letters, (1, 1): "DEATHVALLEX"})[0]
    assert "is not after column 1 in every row" in open_grid.offset_page_faults(page(bars=("r..",) * 22 + ("...",)))[0]
    assert "are translated" in open_grid.offset_page_faults(page(preamble=settle))[0]
    assert "goes on 1 row lower" in solve_packet.open_way(page())


def test_series_chains_follow_the_digits():
    """Listener 3062: each digit is the last of the sum of the two before, and overlapping pairs name squares."""
    up, down = open_grid.series_chains([(0, 1), (2, 8)], (10, 10))
    assert [len(chain) for chain in up] == [60, 60, 20, 20]
    assert up[0][:5] == [(0, 8), (1, 8), (1, 7), (2, 6), (3, 4)] and down[1][:2] == [(1, 0), (1, 1)]
    page = {"preamble": "", "dimensions": {"cols": 10, "rows": 10}, "openGrid": {"way": "series"}, "entries": [], "offGrid": []}
    assert any("starting pairs" in why for why in open_grid.series_faults(page))


def test_bricks_are_named_by_the_lost_letter():
    """Listener 3417: a brick's quarter turns, none of them its mirror image."""
    assert ((0, 0), (1, 0), (1, 1), (1, 2)) in open_grid.turns(open_grid.BRICKS["L"])
    assert ((0, 0), (1, 0), (1, 1), (1, 2)) not in open_grid.turns(open_grid.BRICKS["J"])
    assert len(open_grid.turns(open_grid.BRICKS["O"])) == 1 and len(open_grid.turns(open_grid.BRICKS["T"])) == 4
    page = {"preamble": "", "dimensions": {"cols": 4, "rows": 1}, "openGrid": {"way": "bricks"}, "entries": [], "offGrid": []}
    assert any("does not say what the bricks are" in why for why in open_grid.brick_faults(page))


def test_a_chessmans_word_lies_as_the_piece_moves():
    """Listener 2015: a knight's four letters turn a corner, two spaces one way and one the other."""
    def moves(piece, *run):
        return open_grid.man_moves(piece, list(run), (8, 12))
    assert moves("KKt", (1, 0), (1, 1), (1, 2), (2, 2)) == 4
    assert moves("QKt", (0, 0), (1, 0), (1, 1), (2, 1)) is None
    assert moves("KR", (0, 0), (0, 1), (0, 2)) == 2 and moves("KR", (0, 0), (1, 1)) is None
    assert moves("QB", (0, 0), (1, 1), (2, 2)) == 2 and moves("K", (0, 0), (2, 0)) is None
    assert moves("K", (0, 0), (1, 0), (0, 0)) is None and round(moves("K", (3, 0), (3, 1)), 2) == 2.32


def test_the_numbered_squares_of_a_chessmens_page_are_the_kings_journey():
    """Listener 2039: its numbers walk from the King's square in the top row to the bottom row, a King's move at a time."""
    said = ("The top row is occupied by the back row of a set of white chessmen. Each of these pieces moves in the orthodox fashion, each "
            "move being one word, the last letter of one word being the first of the next, until it reaches a corresponding position on "
            "the bottom row. Knights’ moves are all of four letters. The King’s journey, which follows the numbered squares in sequence, "
            "spells out a quotation.")

    def page(*walk, **change):
        heads = ("Top row", "Bottom row", *open_grid.CHESSMEN)
        return {"preamble": said, "dimensions": {"cols": 8, "rows": 3}, "lightPaths": "line", "looseClues": True,
                "openGrid": {"way": "chessmen"}, "marked": [{"x": x, "y": y, "text": str(n)} for n, (x, y) in enumerate(walk, 1)],
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 8, "clue": {"lines": []}}
                            for y in range(3)], "offGrid": [{"heading": head, "clue": {"text": "x"}} for head in heads], **change}
    assert open_grid.chessmen_faults(page((3, 0), (2, 1), (3, 2))) == []
    for walk in (((3, 0), (3, 2)), ((2, 0), (2, 1), (3, 2)), ((3, 0), (2, 1)), ()):
        assert "King's journey" in " ".join(open_grid.chessmen_faults(page(*walk))), walk
    assert "back row" in " ".join(open_grid.chessmen_faults(page(preamble="")))



def test_rounds_need_the_preambles_three_holes_a_line():
    """Listener 3086: the way is refused on a page that does not say so."""
    page = {"preamble": "", "dimensions": {"cols": 12, "rows": 12}, "openGrid": {"way": "rounds"}, "entries": [], "offGrid": []}
    assert any("three holes in order" in why for why in open_grid.rounds_faults(page))
    said = {**page, "preamble": "Each line of the diagram, across and down, represents three holes in correct order. For each of "
                                "the 18 holes there are four normal clues, one for each round."}
    assert any("72 lines" in why for why in open_grid.rounds_faults(said))


def test_two_bishops_answer_each_clue_going_down_and_up():
    """Listener 873: one goes down from a number's square of his colour and the other up from its other, as far as a pawn or the edge."""
    said = ("The diagram is a chess-board with pawns acting as stops. Each light is a bishop's move. There are two bishops, one moving "
            "always diagonally down on squares of his own colour, and his opponent correspondingly up. Both bishops answer the whole "
            "clue in every case, but they return different answers.")

    def page(answers=("SONO", "GOTO"), names=("1", "", "2"), **more):
        line = {"clue": {"text": "x", "enumeration": "2"}, "answers": 2, "alsoAnswers": [{}]}
        return {"preamble": said, "dimensions": {"cols": 3, "rows": 2}, "lightPaths": "line", "looseClues": True,
                "openGrid": {"way": "bishops"}, "squareLabels": [list(names), list(names)],
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 3, "clue": {"lines": []},
                             "solution": word} for y, word in enumerate(("SOG", "NOT"))],
                "offGrid": [{"heading": f"Moves to the {side}", "label": label, "solution": word, **line}
                            for side, label, word in zip(("Right", "Left"), "12", answers)], **more}
    assert open_grid.bishop_lights(page(), 0) == ([[[(0, 0), (1, 1)], [(0, 1), (1, 0)]], [[(2, 0), (1, 1)], [(2, 1), (1, 0)]]], None)
    assert open_grid.faults(page()) == []
    for why, wrong in (("is not two answers", page(answers=("NOSO", "GOTO"))), ("does not say that pawns", page(preamble="Two bishops.")),
                       ("moves 1 squares", page(names=("2", "", "1"))), ("takes no", page(openGrid={"way": "bishops", "unprinted": True}))):
        assert any(why in said for said in open_grid.faults(wrong)), why


def test_a_chain_fills_one_clockwise_spiral_and_other_lines_join_numbered_squares():
    """Listener 1403: the chain's order is the solver's, and the straight lines the page lays check it."""
    def page(chain=(("ABC", "0,0 1,0 2,0"), ("DEF", "2,1 2,2 1,2"), ("GHI", "0,2 0,1 1,1")), **change):
        marks = [{"x": x, "y": y, "text": n} for x, y, n in ((0, 0, "1"), (2, 0, "2"), (0, 2, "3"), (1, 1, "4"), (2, 2, "5"), (0, 1, "6"))]
        lines = [*((str(n), word, path) for n, (word, path) in enumerate(chain, 1)),
                 ("1-2", "ABC", "0,0 1,0 2,0"), ("6-4", "HI", "0,1 1,1"), ("3-5", "GFE", "0,2 1,2 2,2"), ("2-5", "CDE", "2,0 2,1 2,2")]
        return {"preamble": "A chain beginning at square 1, proceeding clockwise, and culminating at square 4.", "openGrid": {"way": "chain"},
                "dimensions": {"cols": 3, "rows": 3}, "marked": marks,
                "offGrid": [{"label": n, "solution": word, "path": path} for n, word, path in lines],
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 3, "solution": word}
                            for y, word in enumerate(("ABC", "HID", "GFE"))], **change}
    assert open_grid.chain_faults(page()) == []
    assert "does not say" in open_grid.chain_faults(page(preamble="A chain."))[0]
    assert "no clockwise spiral" in open_grid.chain_faults(page(preamble="A chain beginning at square 1, proceeding clockwise, and "
                                                                          "culminating at square 5."))[0]
    assert any("do not fill the spiral" in why for why in open_grid.chain_faults(page(chain=(("ABC", "0,0 1,0 2,0"), ("DEF", "2,1 2,2 1,2")))))


def test_a_chequers_page_lays_its_letters_in_alternate_squares_of_the_spiral():
    """Listeners 1101 and 1133: lights from number to number, and lights in alternate squares along the spiral, each with its letters' sum."""
    said = ("Set A go direct from one number to the other. Set B are inserted in alternate squares along the spiral. The next light is inserted "
            "in the same way beginning at the first blank square. The last word of this set finishes in the square W. "
            "In order to assist the sum of the letters is given after each clue.")

    def page(rows=("ABC", "HID", "GFE"), preamble=said, **lines):
        laid = {"1-2": ("ABC", "0,0 1,0 2,0", "x (3, 6)"), "1-2, 3-4": ("ABCGF", "0,0 1,0 2,0 0,2 1,2", "x (19, 5)"), "3-4": None,
                "A": ("ACE", "0,0 2,0 2,2", "x (9)"), "B": ("BDF", "1,0 2,1 1,2", "x (12)"), "C (R)": ("IG", "1,1 0,2", "x (16)"),
                "D": ("H", "0,1", "x (8)"), **lines}
        marks = [{"x": x, "y": y, "text": t} for x, y, t in ((0, 0, "1 A"), (1, 0, "B"), (2, 0, "2"), (0, 2, "3"), (1, 2, "4"), (1, 1, "W"))]
        return {"preamble": preamble, "openGrid": {"way": "chequers"}, "dimensions": {"cols": 3, "rows": 3}, "marked": marks,
                "offGrid": [{"label": k, "solution": v[0], "path": v[1], "clue": {"text": v[2]}} if v else
                            {"label": k, "noAnswer": True, "clue": {"text": "See 1-2"}} for k, v in laid.items()],
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 3, "solution": word}
                            for y, word in enumerate(rows)]}
    assert open_grid.chequer_squares([3, 3, 2, 1], "abcdefghi") == [["a", "c", "e"], ["b", "d", "f"], ["g", "i"], ["h"]]
    assert open_grid.chequer_squares([3, 3, 3], "abcdefghi") is None
    ending = page(preamble=said.replace("last", "penultimate"))
    assert open_grid.chequers_faults(ending) == []
    for told, puzzle in (("does not end at the square W", page()), ("does not say", page(preamble="A spiral.")),
                         ("no clockwise spiral", page(preamble=said.replace("square W", "square B"))),
                         ("has 3 squares", page(**{"1-2": ("ABC", "0,0 1,0 2,0", "x (4, 6)")})),
                         ("do not come to 7", page(**{"1-2": ("ABC", "0,0 1,0 2,0", "x (3, 7)")})),
                         ("neither pairs", page(E=("H", "0,1", "x"))), ("no part of another", page(**{"1-4": None}))):
        assert told in open_grid.chequers_faults(puzzle)[0], (told, open_grid.chequers_faults(puzzle))
    wrong = page(preamble=ending["preamble"], **{"C (R)": ("GI", "0,2 1,1", "x (16)")})
    assert "the squares the page lays it in" in open_grid.chequers_faults(wrong)[0]


def test_an_aslant_line_runs_between_its_two_numbers_with_one_bend_at_most():
    """Listener 1222: a light runs diagonally from number to number, straight or by either of the two bent ways the grid has room for."""
    assert open_grid.aslant_ways((0, 0), (2, 2), (3, 3)) == [[(0, 0), (1, 1), (2, 2)]]
    assert open_grid.aslant_ways((0, 1), (2, 1), (3, 3)) == [[(0, 1), (1, 2), (2, 1)], [(0, 1), (1, 0), (2, 1)]]
    assert open_grid.aslant_ways((1, 0), (1, 2), (3, 3)) == [[(1, 0), (2, 1), (1, 2)], [(1, 0), (0, 1), (1, 2)]]
    assert open_grid.aslant_ways((2, 0), (0, 0), (3, 3)) == [[(2, 0), (1, 1), (0, 0)]]      # the other way is off the grid
    assert open_grid.aslant_ways((3, 0), (0, 1), (4, 4)) == [[(3, 0), (2, 1), (1, 2), (0, 1)]]
    assert open_grid.aslant_ways((0, 0), (1, 0), (3, 3)) == []
    said = ("Words are entered aslant. The numbers denote the squares at which entries begin and end, some making one change of direction "
            "but not more than one.")

    def page(labels, preamble=said):
        marks = [{"x": x, "y": y, "text": t} for x, y, t in ((0, 0, "1"), (1, 0, "2"), (2, 0, "3"), (0, 1, "4"), (2, 1, "5"), (0, 2, "6"), (2, 2, "7"))]
        return {"preamble": preamble, "openGrid": {"way": "aslant"}, "dimensions": {"cols": 3, "rows": 3}, "marked": marks,
                "offGrid": [{"label": k, "solution": word, "path": path, "clue": {"text": "x"}} for k, (word, path) in labels.items()],
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 3, "solution": word}
                            for y, word in enumerate(("ABC", "DEF", "GHI"))]}
    lines = {"1-7": ("AEI", "0,0 1,1 2,2"), "3-6": ("CEG", "2,0 1,1 0,2"), "4-5 and 4-5": ("DHFDBF", "0,1 1,2 2,1 0,1 1,0 2,1")}
    assert all("too few" in why for why in open_grid.aslant_faults(page(lines)))
    twice = page({**lines, "1-7 and 1-7": ("AEIAEI", "0,0 1,1 2,2 0,0 1,1 2,2")})
    assert not any("line 4" in why for why in open_grid.aslant_faults(twice))
    for told, puzzle in (("does not say", page(lines, "Words are entered aslant.")), ("with a way aslant between", page({**lines, "1-2": ("AB", "0,0 1,0")})),
                         ("line 4: the `path` of AEIAEI", page({**lines, "1-7 and 1-7": ("AEIAEI", "0,0 1,1 2,2")})),
                         ("no line can run through 1,0", page({"1-7": lines["1-7"], "3-6": lines["3-6"]})),
                         ("does not read along", page({**lines, "1-7": ("AEX", "0,0 1,1 2,2")})),
                         ("is no way aslant", page({**lines, "1-7": ("ABC", "0,0 1,0 2,0")}))):
        assert told in open_grid.aslant_faults(puzzle)[0], (told, open_grid.aslant_faults(puzzle))


def test_a_courses_line_is_two_lights_begun_beside_the_ends_of_the_last_two():
    """Listener 2960: the number in the diagram fixes where each light begins, and the bars where it ends."""
    said = ("The frame represents two 18-hole golf courses in each of which the 'tee' (first letter of each light) of each hole is adjacent to "
            "the 'green' (last letter of each light) of the previous hole. Each of the clues is actually two clues run together.")

    def page(laid=(("1", "ABEF", "0,0 1,0 0,2 1,2"), ("2", "DCHG", "1,1 0,1 1,3 0,3")), **change):
        return {"preamble": said, "dimensions": {"cols": 2, "rows": 4}, "lightPaths": "line", "looseClues": True,
                "openGrid": {"way": "courses"}, "bars": ["bb", "bb", "bb", ".."],
                "marked": [{"x": x, "y": y, "text": text} for x, y, text in ((0, 0, "1"), (0, 2, "1"), (1, 1, "2"), (1, 3, "2"))],
                "entries": [{"number": y + 1, "direction": "across", "position": {"x": 0, "y": y}, "length": 2, "clue": {"lines": []},
                             "solution": row} for y, row in enumerate(("AB", "CD", "EF", "GH"))],
                "offGrid": [{"label": k, "clue": {"text": "x"}, "solution": word, "path": path} for k, word, path in laid], **change}

    assert open_grid.touch((0, 0), (0, 1)) and not open_grid.touch((0, 0), (1, 1))
    for said_of, puzzle in (("two golf courses", page(preamble="")), ("no bars", page(bars=None)), ("in two squares", page(marked=[])),
                            ("takes no", page(openGrid={"way": "courses", "unprinted": True})),
                            ("two whole lights", page(laid=(("1", "ABEF", "0,0 1,0 0,2 1,2"), ("2", "CDHG", "0,1 1,1 1,3 0,3"))))):
        assert any(said_of in why for why in open_grid.courses_faults(puzzle)), (said_of, open_grid.courses_faults(puzzle))
    assert not any("two whole lights" in why or "beside" in why for why in open_grid.courses_faults(page()))


def test_a_pipe_runs_through_a_letter_the_same_way_everywhere():
    """Listener 3009: the edge joins the pipes' ends two by two, and a letter stands for one of three configurations."""
    white = {(x, y) for x in range(3) for y in range(4)} - {(1, 0), (1, 3)}
    inlets, outlets, across = open_grid.pipe_joins(white, 4, 3)
    assert inlets == [((0, 0), 1), ((1, 1), 0), ((2, 0), 3)] and outlets == {((0, 3), 1), ((1, 2), 2), ((2, 3), 3)}
    assert len(across) == 12 and across[(0, 0), 0] == ((0, 0), 3) and across[(0, 0), 3] == ((0, 0), 0)
    assert open_grid.pipe_joins({(x, y) for x in range(3) for y in range(4)}, 4, 3) is None
    flow = [("line 1 AB", (0, 0), 3, (1, 0)), ("line 1 AB", (1, 0), None, None)]
    assert open_grid.pipe_turns(flow, {(0, 0): "A", (1, 0): "B"}, {((1, 0), 2)}, {}) == {"A": 0, "B": 1}
    assert "does not run on from 1,0" in open_grid.pipe_turns(flow, {(0, 0): "A", (1, 0): "A"}, {((1, 0), 2)}, {})
    assert "does not give three pipes" in open_grid.pipes_faults({"preamble": "Three pipes.", "openGrid": {"way": "pipes"}})[0]


def test_a_turning_answer_goes_by_its_own_points_of_the_compass():
    """Listener 2836: GENES sets off East and its NE, in one square, turns the S after it."""
    assert open_grid.turned_path("GENES", (0, 1), (1, 0)) == [((0, 1), "G"), ((1, 1), "E"), ((2, 1), "NE"), ((3, 0), "S")]
    said = ("Lights are to be entered in the directions indicated above each set of clues. The digraphs are to be entered in a single square. "
            "These letters and digraphs cause subsequent letters in the light to turn in the appropriate direction.")

    def page(path="0,1 1,1 2,1 2,1 3,0", heading="East", **change):
        return {"preamble": said, "dimensions": {"cols": 4, "rows": 2}, "lightPaths": "line", "looseClues": True,
                "openGrid": {"way": "turns"}, "fullSquares": [{"x": 2, "y": 1, "holds": "NE"}], "marked": [{"x": 0, "y": 1, "text": "1"}],
                "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 4, "solution": "XXXS"},
                            {"number": 2, "direction": "across", "position": {"x": 0, "y": 1}, "length": 4, "solution": "GENEX", "split": "G/E/NE/X"}],
                "offGrid": [{"heading": heading, "label": "*1", "clue": {"text": "x"}, "solution": "GENES", "path": path}], **change}

    for said_of, puzzle in (("no line runs through these squares", page()), ("is not as its heading", page("0,1 1,1 2,1 3,1 3,0")),
                            ("is not as its heading", page(heading="West")), ("no list headed", page(heading="Across")),
                            ("has no number", page(marked=[])), ("does not say", page(preamble=""))):
        assert any(said_of in why for why in open_grid.turns_faults(puzzle)), (said_of, open_grid.turns_faults(puzzle))
    assert len(open_grid.turns_faults(page())) == 1


def test_a_hexagon_light_leaves_out_boxes_and_barred_off_squares():
    # one line: a number box, a word of two, a square barred off, a word of two, a number box
    grid = {"shape": "hex", "lines": [[0, "1 . . . . . 2"]], "bars": [[0, at, 0, at + 1] for at in (0, 2, 3, 5)]}
    body, why = typed_boards.six_sided_puzzle({"1-2": ("Two words", "2,2")}, grid)
    assert why is None, why
    light = body["entries"][0]
    assert [c["x"] for c in light["cells"]] == [1, 2, 4, 5] and light["length"] == 4, light
    assert [c["x"] for u in body["unclued"] for c in u["cells"]] == [3], body["unclued"]
    assert body["squareLabels"][0][0] == "1" and body["squareLabels"][0][6] == "2"
    assert puzzle_integrity.board_faults(body) == []


def test_a_hexagon_side_bar_stands_between_two_neighbours():
    """The Listener No 2917 prints its bars on single sides: [line, place, line, place]."""
    grid = {"shape": "hex", "lines": [[0, "1 . 2"]], "bars": [[0, 0, 0, 1]]}
    puzzle, why = typed_boards.six_sided_puzzle({"1-2": ("Clue", "2")}, grid)
    assert why is None, why
    assert puzzle["board"]["bars"] == [[0, 0, 1, 0]], puzzle["board"]
    assert "do not touch" in typed_boards.six_sided_puzzle({"1-2": ("Clue", "2")}, {**grid, "bars": [[0, 0, 0, 2]]})[1]


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
