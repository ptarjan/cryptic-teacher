#!/usr/bin/env python3
"""A grid that is several diagrams (`numberedParts`): made-up pages filed from two readers' typing, held to their rules, solved,
and shown to a solver; and the layers of a solid (`openGrid` way `block`)."""
import copy
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import _path  # puts tools/ on sys.path
import apply_solution
import file_archive_org_puzzles
import file_gale_listener as fgl
import file_typed_pages as typed
import gale_listener
import grid_parts
import open_grid
import parted_pages
import puzzle_integrity
import solve_packet
import typed_forms

HALVES = "......\n..r...\n..r...\n"                       # 1 across runs through both
HALF_NUMBERS = "1 0 0\n2 0 1\n3 0 2\n1 0 3\n2 0 4\n3 0 5\n4 1 0\n5 2 0\n4 1 3\n5 2 3\n"
HALF_PARTS = "part 0 0 3 3 left\npart 3 0 3 3 right\n"
APART = "...#...\n" * 3
NESTS = "1 0 0\n2 0 1\n3 0 2\n2 1 0\n3 2 0\n1 0 4\n2 0 5\n3 0 6\n2 1 4\n3 2 4\n"
LETTERS = "A 0 0\na 0 0\nb 0 1\nc 0 2\nB 1 0\nC 2 0\nA 0 4\na 0 4\nb 0 5\nc 0 6\nB 1 4\nC 2 4\n"
THREE = "part 0 0 3 3 one | names\npart 4 0 3 3 two | names\npart 8 0 3 3 three | nothing | open bars\npaper white\n"
SPLIT = "# ACROSS\n" + "".join(f"- [{n}] p{n} : q{n} : r{n}\n" for n in "ABC") + "# DOWN\n" + "".join(f"- [{n}] p{n} : q{n} : r{n}\n" for n in "abc")


def page(grid, numbers, parts, loose="", clues=None, preamble="Made up.", second=None, boxed=frozenset(), blank=()):
    """(the puzzle, why) of a page two readers typed so; `second` {ending: text} is what the second one typed otherwise."""
    with tempfile.TemporaryDirectory() as tmp:
        stems = [Path(tmp, reader) for reader in "ab"]
        for stem in stems:
            for kind, text in {"grid": grid, "numbers": numbers, "parts": parts, **(second or {} if stem.name == "b" else {})}.items():
                Path(f"{stem}.{kind}").write_text(text, encoding="utf-8")
        got, why = parted_pages.layout(stems)
        lines = Path(tmp, "x.loose")
        if loose:
            lines.write_text(loose, encoding="utf-8")
        items, odd = typed.loose_of(lines)
    assert not odd, odd
    if why:
        return None, why
    laid = {"id": "listener-9999", "number": 9999, "name": "Made up", "date": "2000-01-01", "source": {"url": "u"},
            "clues": {k: {"text": text, "enumeration": count} for k, (text, count) in (clues or {}).items()}}
    puzzle, _, why = parted_pages.parted_page(fgl, laid, items or [], *got, preamble, boxed=boxed, blank=blank)
    return puzzle, why


def faults(puzzle):
    flags = []
    for check in (puzzle_integrity.check_paths, puzzle_integrity.check_loose, puzzle_integrity.check_numbering,
                  puzzle_integrity.check_grid, puzzle_integrity.check_extra_cells, puzzle_integrity.check_puzzle_text):
        if check is not puzzle_integrity.check_numbering or "lightPaths" not in puzzle:     # as check_puzzle asks them
            check(puzzle, flags)
    return [why for *_, why in flags]


def by_label(puzzle):
    return {e["label"]: e for e in puzzle["entries"]}


def filled(puzzle, rows, lines):
    """The fill of `rows` of letters, each light that names a line by its label ({label: line}); and the puzzle it makes."""
    fill = {}
    for e in puzzle["entries"]:
        x, y, across = e["position"]["x"], e["position"]["y"], e["direction"] == "across"
        answer = "".join(rows[y + i * (not across)][x + i * across] for i in range(e["length"]))
        fill[f"{e['number']}-{e['direction']}"] = {"answer": answer, **({"line": lines[e["label"]]} if e["label"] in lines else {})}
    return fill


SHARED = {"1-across": ("one", "6"), "4-across": ("two", "3,3"), "5-across": ("three", "3"),
          "1-down": ("four", None), "2-down": ("five", "3"), "3-down": ("six", "3")}


def shared(**how):
    puzzle, why = page(HALVES, HALF_NUMBERS, HALF_PARTS + "clues shared\n", clues=SHARED, **how)
    assert why is None, why
    return puzzle


def test_a_line_that_clues_both_like_numbered_lights_is_filed_once():
    p = shared()
    assert faults(p) == []
    assert by_label(p)["1A"]["clue"] == {"text": "one", "enumeration": "6"} and "4A right" in by_label(p)
    assert [(i["label"], i["answers"]) for i in p["offGrid"]] == [("4", 2), ("5", 2), ("1", 2), ("2", 2), ("3", 2)]
    assert [i.get("heading") for i in p["offGrid"]] == ["Across", None, "Down", None, None]
    assert "blank" not in p


def test_a_count_that_is_neither_one_lights_nor_all_of_theirs_is_held():
    for clue in (("two", "4"), ("two", "3,4")):
        assert "counts" in page(HALVES, HALF_NUMBERS, HALF_PARTS + "clues shared\n", clues={**SHARED, "4-across": clue})[1]
    assert "no light" in page(HALVES, HALF_NUMBERS, HALF_PARTS + "clues shared\n", clues={**SHARED, "9-across": ("two", "3")})[1]
    lost = {k: c for k, c in SHARED.items() if k != "5-across"}
    assert "2 lights have no clue" in page(HALVES, HALF_NUMBERS, HALF_PARTS + "clues shared\n", clues=lost)[1]
    told = page(HALVES, HALF_NUMBERS, HALF_PARTS + "clues shared\nunclued 5A left, 5A right\n", clues=lost)[0]
    assert by_label(told)["5A left"]["clue"] == {"missing": True} and faults(told) == []


def test_a_line_that_spans_the_diagrams_is_one_answer_linked_through_its_lights():
    """ftcryptic 9566: two clues a line, each count its light's ("3:3"), and a 1 across that "spans both grids"."""
    clues = {**SHARED, "1-across": ("one", "4,2"), "4-across": ("two", "3:3"), "5-across": ("three", "3:1-2")}
    parts = HALF_PARTS + "clues shared\nspans 1 across\n"
    p, why = page(HALVES.replace("......", "..r..."), HALF_NUMBERS, parts, clues=clues)
    assert why is None and faults(p) == [], why
    head, tail = by_label(p)["1A left"], by_label(p)["1A right"]
    assert head["group"] == [f"{e['number']}-across" for e in (head, tail)] and tail["clue"] == {"missing": True}
    assert [(i["label"], i["answers"]) for i in p["offGrid"]] == [("4", 2), ("5", 2), ("1", 2), ("2", 2), ("3", 2)]
    assert "runs through its lights" in page(HALVES.replace("......", "..r..."), HALF_NUMBERS, parts, clues={**clues, "1-across": ("one", "3")})[1]
    assert "told to span" in page(HALVES.replace("......", "..r..."), HALF_NUMBERS, parts + "spans 9 across\n", clues=clues)[1]
    assert "clues shared" in page(HALVES, HALF_NUMBERS, HALF_PARTS + "clues each\nspans 1 across\n", clues=clues)[1]


def test_a_halved_line_is_one_answer_over_the_two_lights_of_its_name():
    halved = {"1-across": ("one", "6"), "4-across": ("two", "6"), "5-across": ("three", "6"),
              "1-down": ("four", None), "2-down": ("five", "6"), "3-down": ("six", "6")}
    p, why = page(HALVES, HALF_NUMBERS, HALF_PARTS + "clues halved\n", clues=halved)
    assert why is None and faults(p) == [], why
    assert [(i["label"], i.get("halved"), i.get("answers")) for i in p["offGrid"]] == [
        ("4", True, None), ("5", True, None), ("1", True, None), ("2", True, None), ("3", True, None)]
    assert "half its one answer" in "".join(solve_packet.part_lines(p))
    assert "halved" in page(HALVES, HALF_NUMBERS, HALF_PARTS + "clues halved\n", clues={**halved, "4-across": ("two", "3")})[1]


def test_a_dealt_line_is_one_answer_whose_letters_go_in_turn_among_the_lights_of_its_name():
    dealt = {"1-across": ("one", "6"), "4-across": ("two", "6"), "5-across": ("three", "6"),
             "1-down": ("four", None), "2-down": ("five", "6"), "3-down": ("six", "6")}
    p, why = page(HALVES, HALF_NUMBERS, HALF_PARTS + "clues dealt\n", clues=dealt)
    assert why is None and faults(p) == [], why
    assert all(i["dealt"] and "halved" not in i for i in p["offGrid"])
    assert "dealt among" in "".join(solve_packet.part_lines(p))
    assert "dealt" in page(HALVES, HALF_NUMBERS, HALF_PARTS + "clues dealt\n", clues={**dealt, "4-across": ("two", "3")})[1]
    assert puzzle_integrity.holds_in_order("ACE", "ABCDEF") and not puzzle_integrity.holds_in_order("CA", "ABCDEF")


def test_a_page_that_counts_its_unclued_lights_says_of_no_line_how_many_answers_it_has():
    p, why = page(HALVES, HALF_NUMBERS, HALF_PARTS + "clues shared\nunclued 2\n", clues=SHARED)
    assert not why and not any("answers" in i for i in p["offGrid"]) and faults(p) == []


def test_two_readers_must_type_the_layout_alike():
    for second in ({"parts": HALF_PARTS + "clues each\n"}, {"grid": HALVES.replace("r", ".")}, {"numbers": HALF_NUMBERS + "9 0 0\n"}):
        assert "alike" in page(HALVES, HALF_NUMBERS, HALF_PARTS + "clues shared\n", clues=SHARED, second=second)[1]
    assert "no line of a .parts" in page(HALVES, HALF_NUMBERS, HALF_PARTS + "clues sheared\n")[1]
    assert "in no part" in page(HALVES, HALF_NUMBERS, "part 0 0 3 3 left\nclues shared\n", clues=SHARED)[1]


def test_a_filled_grid_gives_a_shared_line_both_answers():
    p = shared()
    lines = {"4A left": 1, "4A right": 1, "5A left": 2, "5A right": 2, "1D left": 3, "1D right": 3, "2D left": 4, "2D right": 4,
             "3D left": 5, "3D right": 5}
    rows = ["ABCDEF", "GHIJKL", "MNOPQR"]
    fill = filled(p, rows, lines)
    judged, problems = apply_solution.loose_fill(copy.deepcopy(p), fill)
    assert problems == [], problems
    assert fill["1-offgrid"]["answer"] == "GHIJKL" and fill["3-offgrid"]["answer"] == "AGMDJP"
    wrong = filled(p, rows, {**lines, "4A left": 2, "5A left": 1})
    assert any("does not name" in why for why in apply_solution.loose_fill(copy.deepcopy(p), wrong)[1])
    assert "one for each of" in "\n".join(solve_packet.line_lines(p))


def nests():
    clues = {f"{n}-{way}": (f"{way} {n}", None) for way in ("across", "down") for n in (1, 2, 3)}
    p, why = page(APART, NESTS, "part 0 0 3 3 A | names\npart 4 0 3 3 B | names\npaper white\nclues shared\n", clues=clues)
    assert why is None, why
    return p


def test_diagrams_with_paper_between_print_numbers_of_an_order_of_their_own():
    p = nests()
    assert faults(p) == [] and p["blank"] == ["...o..."] * 3
    assert {"1A A", "3A B", "3D A"} <= set(by_label(p)) and all(i["answers"] == 2 for i in p["offGrid"])
    plain = copy.deepcopy(p)
    del plain["numberedParts"][0]["prints"]
    assert any("do not run 1, 2, 3" in why for why in faults(plain))
    twice = copy.deepcopy(p)
    twice["squareLabels"][2][0] = "2"
    assert any("name each of its lights once" in why for why in faults(twice))


def test_a_ring_round_a_nests_centre_is_no_bar():
    p = nests()
    rows = [list(row) for row in p["bars"]] if p.get("bars") else [["."] * p["dimensions"]["cols"] for _ in range(p["dimensions"]["rows"])]
    assert grid_parts.boxed({**p, "bars": rows}) == []
    rows[0][1], rows[1][0], rows[1][1] = "b", "r", "+"
    ringed = {**p, "bars": ["".join(row) for row in rows]}
    assert grid_parts.boxed(ringed) == [(1, 1)]
    lights = {(e["number"], e["direction"]): [(e["position"]["y"], e["position"]["x"])] for e in p["entries"]}
    why = "a ring that marks a square ends no light"
    assert any(why in f for f in grid_parts.part_faults(ringed, p["numberedParts"][0], lights))
    assert not any(why in f for f in grid_parts.part_faults(ringed, p["numberedParts"][1], lights))


def test_the_print_beside_a_diagram_stands_on_white_paper():
    grid = "#######\n" + APART
    numbers = "Fore 0 0\nAft 0 4\n" + "".join(f"{n} {int(y) + 1} {x}\n" for n, y, x in map(str.split, NESTS.splitlines()))
    clues = {f"{n}-{way}": ("c", None) for way in ("across", "down") for n in (1, 2, 3)}
    parts = "part 0 1 3 3 Fore | names\npart 4 1 3 3 Aft | names\nclues shared\n"
    p, why = page(grid, numbers, parts + "paper white\n", clues=clues)
    assert not why and faults(p) == [] and p["squareLabels"][0][4] == "Aft" and typed.blank_line(p) is None
    black = page(grid, numbers, parts, clues=clues)[0]
    assert any("nor on white paper" in why for why in faults(black))


def three():
    p, why = page("...#...#...\n" * 3, LETTERS, THREE + "clues split\n", loose=SPLIT)
    assert why is None, why
    return p


def test_three_diagrams_the_last_with_its_bars_left_out():
    p = three()
    assert faults(p) == []
    assert [i["label"] for i in p["offGrid"]] == [n for n in "ABCabc" for _ in range(3)]
    assert {"A one", "a one", "C two", "three: row 1", "three: column 3"} <= set(by_label(p))
    lines, rows = {}, ["ABC#DEF#XJK", "GHI#JKL#YMN", "OPQ#RST#ZUV"]
    for k, name in enumerate("ABCabc"):
        lines.update({f"{name} one": 3 * k + 1, f"{name} two": 3 * k + 2})
    fill = filled(p, rows, lines)
    solved = copy.deepcopy(p)
    for e in solved["entries"]:
        given = fill[f"{e['number']}-{e['direction']}"]
        e["solution"] = given["answer"]
        if "line" in given:
            e["clue"] = {"lines": [given["line"]]}
    down = {"a": "XYZ", "b": "JMU", "c": "KNV"}
    across = {"A": "JK", "B": "MN", "C": "UV"}           # a bar after the first square of each row
    for k, item in enumerate(solved["offGrid"], 1):
        held = [e["solution"] for e in solved["entries"] if e["clue"]["lines"] == [k]]
        item["solution"] = held[0] if held else {**across, **down}[item["label"]]
    assert faults(solved) == [], faults(solved)
    solved["offGrid"][2]["solution"] = "KJ"
    assert any("no light names this line" in why for why in faults(solved))
    solved["offGrid"][2]["solution"] = "XYZ"                # reads down, and A is an across clue
    assert any("no light names this line" in why for why in faults(solved))
    assert "whole rows and columns" in "\n".join(solve_packet.line_lines(p))


def test_a_split_line_has_a_clue_for_each_diagram():
    assert "is not 3 clues" in page("...#...#...\n" * 3, LETTERS, THREE + "clues split\n", loose=SPLIT.replace(" : rB", ""))[1]


GROUPS = "".join(f"# GROUP {g}: {way}\n" + "".join(f"- [{n}] clue {g}{n} (3)\n" for n in names)
                 for g in "XY" for way, names in (("Across", "145"), ("Down", "123")))
SEQUENCE = "1 0 0\n2 0 1\n3 0 2\n4 1 0\n5 2 0\n1 0 4\n2 0 5\n3 0 6\n4 1 4\n5 2 4\n"


def test_a_line_for_each_like_numbered_light_in_two_groups():
    parts = "part 0 0 3 3 L\npart 4 0 3 3 R\nclues each\n"
    p, why = page(APART, SEQUENCE, parts, loose=GROUPS)
    assert not why and faults(p) == [] and "blank" not in p and len(p["offGrid"]) == 12
    lights = puzzle_integrity.light_cells(puzzle_integrity.grid_of(p))
    assert [e["label"] for e in grid_parts.choices(p, lights)[8]] == ["4A L", "4A R"]
    assert "no clue" in page(APART, SEQUENCE, parts, loose=GROUPS.replace("- [5] clue Y5 (3)\n", ""))[1]
    assert "more clues than lights" in page(APART, SEQUENCE, parts, loose=GROUPS + "- [3] another (3)\n")[1]


def test_a_run_of_two_with_no_clue_is_no_light():
    grid = "...#...\n#..##..\n...#...\n"
    numbers = "1 0 0\n2 0 1\n3 0 2\n4 2 0\n1 0 4\n2 0 5\n3 0 6\n4 2 4\n"
    lines = "".join(f"# {way}\n" + "".join(f"- [{n}] x (3)\n- [{n}] y (3)\n" for n in names)
                    for way, names in (("Across", "14"), ("Down", "23")))
    # 1 down is one square here, so the page prints no light down from 1
    p, why = page(grid, numbers, "part 0 0 3 3 L\npart 4 0 3 3 R\nclues each\n", loose=lines)
    assert not why, why
    assert p["unnumberedRuns"] == [{"x": 1, "y": 1, "direction": "across"}, {"x": 5, "y": 1, "direction": "across"}]
    assert faults(p) == [], faults(p)


def test_a_name_one_light_has_keeps_its_clue_and_the_rest_are_told_unclued():
    numbers = "A 0 0\na 0 0\nb 0 1\nc 0 2\nB 1 0\nC 2 0\nD 0 4\nd 0 4\ne 0 5\nf 0 6\nE 1 4\nF 2 4\n"
    parts = "part 0 0 3 3 1 | names\npart 4 0 3 3 2 | names\npaper white\nclues each\nunclued "
    p, why = page(APART, numbers, parts + "B 1, C 1, a 1, b 1, c 1, E 2, F 2, d 2, e 2, f 2", loose="- [A] = D + 1\n- [D] = 2A\n")
    assert not why and "offGrid" not in p and "looseClues" not in p and faults(p) == [], (why, p and faults(p))
    assert by_label(p)["A 1"]["clue"]["text"] == "= D + 1" and by_label(p)["f 2"]["clue"] == {"missing": True}
    assert "no light" in page(APART, numbers, parts + "B 1, Q 1", loose="- [A] = D + 1\n- [D] = 2A\n")[1]
    with tempfile.TemporaryDirectory() as tmp:            # its lines are filed, though none stands in `offGrid`
        Path(tmp, "x.loose").write_text("- [A] = D + 1\n- [D] = 2A\n", encoding="utf-8")
        assert typed.unfiled_lines(p, {"one": Path(tmp)}, "x") is None
        Path(tmp, "x.loose").write_text("- [A] = D + 1\n- [D] = 2A\n- [E] = A\n", encoding="utf-8")
        assert "3 loose clues typed, 2 filed" in typed.unfiled_lines(p, {"one": Path(tmp)}, "x")


def test_rows_and_columns_named_on_the_paper_beside_a_diagram():
    numbers = "a 0 1\nb 0 2\nc 0 3\nd 0 5\ne 0 6\nf 0 7\nA 1 0\nB 2 0\nC 3 0\nD 1 4\nE 2 4\nF 3 4\nX 0 0\n"
    parts = "part 1 1 3 3 one | nothing\npart 5 1 3 3 two | nothing\npaper white\nclues not entered\n"
    said = "The lights merely indicate the ranks, and not their exact location."
    grid = "########\n" + "#...#...\n" * 3
    p, why = page(grid, numbers, parts, loose="- [A] a row (3)\n- [A] its suits\n- [X] a diagonal (3)\n", preamble=said)
    assert not why and faults(p) == [], (why, p and faults(p))
    assert set(by_label(p)) == set("ABCDEFabcdef") and all(i["notEntered"] for i in p["offGrid"])
    assert any("notEntered" in why for why in faults({**p, "preamble": "Made up."}))


def test_lines_named_by_no_light_are_loose():
    numbers = "Z 0 4\nz 0 4\ny 0 5\nx 0 6\nY 1 4\nX 2 4\n"
    parts = "part 0 0 3 3 A | nothing\npart 4 0 3 3 B | names\npaper white\nclues loose\n"
    p, why = page(APART, numbers, parts, loose="# Clues B\n- [I] Z + y\n- [II] 2X\n")
    assert not why and faults(p) == [] and [i["label"] for i in p["offGrid"]] == ["I", "II"]
    assert "A: row 1" in by_label(p) and "z B" in by_label(p)


# ------------------------------------------------------------ a list for each diagram

LISTS = "".join(f"# GRID {g}: {way}\n" + "".join(f"- [{n}] clue {g}{n} {way.lower()} (3)\n" for n in names)
                for g in "AB" for way, names in (("ACROSS", "145"), ("DOWN", "123")))
TWO_PARTS = "part 0 0 3 3 A\npart 3 0 3 3 B\nclues listed\n"
BARRED = "..r...\n" * 3
TOUCHING = SEQUENCE.replace(" 4\n", " 3\n").replace(" 5\n", " 4\n").replace(" 6\n", " 5\n")


def test_a_list_for_each_diagram_puts_each_clue_on_its_own_light():
    p, why = page(BARRED, TOUCHING, TWO_PARTS, loose=LISTS)
    assert not why and faults(p) == [], (why, p and faults(p))
    assert "offGrid" not in p and "looseClues" not in p
    assert by_label(p)["4A B"]["clue"]["text"] == "clue B4 across" and by_label(p)["3D A"]["clue"]["text"] == "clue A3 down"
    lists = {g["heading"]: [next(e["label"] for e in p["entries"] if f"{e['number']}-{e['direction']}" == lid) for lid in g["lights"]]
             for g in p["clueGroups"]}
    assert lists == {"GRID A: ACROSS": ["1A A", "4A A", "5A A"], "GRID A: DOWN": ["1D A", "2D A", "3D A"],
                     "GRID B: ACROSS": ["1A B", "4A B", "5A B"], "GRID B: DOWN": ["1D B", "2D B", "3D B"]}
    moved = copy.deepcopy(p)
    a, b = moved["clueGroups"][0]["lights"], moved["clueGroups"][2]["lights"]
    a[0], b[0] = b[0], a[0]
    assert any("starts in another part" in why for why in faults(moved))


def test_a_lettered_list_of_a_numbered_diagram_is_for_its_lights_that_way():
    lettered = LISTS
    for g, names in (("A", "ABC"), ("B", "NOP")):
        for n, name in zip("145", names):
            lettered = lettered.replace(f"- [{n}] clue {g}{n} across (3)", f"- [{name}] is clue {name} (3)")
    p, why = page(BARRED, TOUCHING, TWO_PARTS, loose=lettered)
    assert not why and faults(p) == [], (why, p and faults(p))
    assert p["looseClues"] and [item["label"] for item in p["offGrid"]] == list("ABCNOP")
    assert by_label(p)["4A B"]["clue"] == {"lines": []} and by_label(p)["3D A"]["clue"]["text"] == "clue A3 down"
    assert [(g["heading"], len(g["lights"])) for g in p["clueGroups"]] == [
        ("GRID A: ACROSS", 3), ("GRID A: DOWN", 3), ("GRID B: ACROSS", 3), ("GRID B: DOWN", 3)]
    # the lines are counted as printed, the lettered lists among the numbered ones
    assert typed_forms.lay(p, {("italics", 2): [(2, 4)], ("italics", 4): [(0, 4)], "words": {}}) is None
    assert p["offGrid"][1]["clue"]["italics"] and by_label(p)["1D A"]["clue"]["italics"]
    for old, new, why in (("clue C (3)", "clue C (4)", "are not the lengths"), ("- [C] is clue C (3)\n", "", "are not the lengths"),
                          ("[C]", "[B]", "printed twice"), ("[C]", "[5]", "no light with a clue"),
                          # a second list under a lettered one's heading is no part of it
                          ("# GRID A: DOWN", "# GRID A: ACROSS\n- [1] another (3)\n# GRID A: DOWN", "has a clue of its own")):
        said = page(BARRED, TOUCHING, TWO_PARTS, loose=lettered.replace(old, new))[1]
        assert why in (said or ""), (why, said)


def test_a_lettered_line_is_answered_at_one_light_of_its_list():
    lettered = LISTS
    for g in "AB":  # both diagrams' lists run A to C
        for n, name in zip("145", "ABC"):
            lettered = lettered.replace(f"- [{n}] clue {g}{n} across (3)", f"- [{name}] is clue {name} (3)")
    p, why = page(BARRED, TOUCHING, TWO_PARTS, loose=lettered)
    assert not why and faults(p) == [], (why, p and faults(p))
    lights = puzzle_integrity.light_cells(puzzle_integrity.grid_of(p))
    a, b = ([by_label(p)[f"{n}A {g}"] for n in "145"] for g in "AB")
    assert {k: [e["label"] for e in es] for k, es in grid_parts.choices(p, lights).items()} == {
        k: [e["label"] for e in (a if k < 4 else b)] for k in range(1, 7)}

    def said(named):
        return " ".join(grid_parts.line_faults(p, lights, named))
    assert not said({k: [e] for k, e in enumerate([a[2], a[0], a[1], *b], 1)}), "in any order"
    assert "does not name" in said({1: [b[0]]})
    assert "is for one light" in said({1: a[:2]})
    assert "2 lettered clue lines are answered at" in said({1: [a[0]], 2: [a[0]]})
    # a letter that a square prints is its light's name, and a line no light holds is for none
    items = p["offGrid"]
    assert len(grid_parts.unplaced_lists(p, items)) == 2
    assert len(grid_parts.unplaced_lists(p, [{**items[0], "notEntered": True}, *items[1:]])) == 1
    y, x = a[0]["position"]["y"], a[0]["position"]["x"]
    p["squareLabels"][y][x] += " B"
    assert len(grid_parts.unplaced_lists(p, items)) == 1


def test_a_list_that_does_not_fit_its_diagram_is_held():
    for loose, why in ((LISTS.replace("- [5] clue B5 across (3)\n", ""), "not told unclued"),
                       (LISTS.replace("GRID B", "GRID C"), "names no one diagram"),
                       (LISTS.replace("clue A4 across (3)", "clue A4 across (4)"), "counts 4 letters"),
                       (LISTS.replace("[5] clue A5", "[4] clue A5"), "two clues"),
                       (LISTS.replace("[5] clue A5", "[9] clue A5"), "no light with a clue"),
                       (LISTS.split("\n", 1)[1], "under no heading")):
        said = page(BARRED, TOUCHING, TWO_PARTS, loose=loose)[1]
        assert why in (said or ""), (why, said)
    assert "in the .loose" in page(BARRED, TOUCHING, TWO_PARTS, loose=LISTS, clues=SHARED)[1]


def test_a_linked_clue_has_the_further_lights_of_its_diagram_as_its_group():
    loose = (LISTS.replace("- [1] clue A1 across (3)", "- [1] & 3 down. joined A (6)")
             .replace("- [3] clue A3 down (3)", "- [3] See A1 across")
             .replace("- [1] clue B1 down (3)", "- [1] and 2. joined B.")
             .replace("- [2] clue B2 down (3)\n", ""))
    p, why = page(BARRED, TOUCHING, TWO_PARTS, loose=loose)
    assert not why and faults(p) == [], (why, p and faults(p))
    lit = by_label(p)
    entry = {label: f"{e['number']}-{e['direction']}" for label, e in lit.items()}
    assert lit["1A A"]["group"] == [entry["1A A"], entry["3D A"]] and lit["1A A"]["clue"] == {"text": "joined A", "enumeration": "6"}
    assert lit["3D A"]["clue"]["text"] == "See A1 across" and "group" not in lit["3D A"]
    assert lit["1D B"]["group"] == [entry["1D B"], entry["2D B"]] and lit["1D B"]["clue"] == {"text": "joined B."}
    assert lit["2D B"]["clue"] == {"missing": True}
    assert sum(entry["2D B"] in g["lights"] for g in p["clueGroups"]) == 1
    for bad, why in ((loose.replace("(6)", "(7)"), "counts 7 letters, its lights have 6"),
                     (loose.replace("See A1 across", "a clue of its own (3)"), "has a clue of its own"),
                     (loose.replace("& 3 down", "& 9 down"), "no one light of its own")):
        said = page(BARRED, TOUCHING, TWO_PARTS, loose=bad)[1]
        assert why in (said or ""), (why, said)


SPARSE = "1 0 0\n2 0 1\n3 1 0\n1 0 3\n2 0 5\n"
SIDES = "part 0 0 3 3 left\npart 3 0 3 3 right\nclues listed\nunclued unnumbered\n"
WORDS = ("# CLUES-LEFT\n- [1A] a clue (3)\n- [1DR] b clue (3)\n- [2] c clue (3)\n- [3R] d clue (3)\n"
         "# CLUES-RIGHT\n- [1A] e clue (3)\n- [1D] f clue (3)\n- [2] g clue (3)\n# WORDS\n- [A] h clue\n- [B] i clue (4)\n")


def test_lists_with_no_way_reversed_lights_lights_with_no_number_and_words_of_no_light():
    p, why = page(BARRED, SPARSE, SIDES, loose=WORDS)
    assert not why and faults(p) == [], (why, p and faults(p))
    lit = by_label(p)
    assert {"1A left", "1DR left", "2D left", "3AR left", "1A right", "1D right", "2D right"} == {k for k, e in lit.items() if "text" in e["clue"]}
    assert lit["left: row 3"]["unnumbered"] is True and lit["right: row 2"]["clue"] == {"lines": []}
    assert [(i["label"], i["notEntered"]) for i in p["offGrid"]] == [("A", True), ("B", True)]
    assert sorted(lid for g in p["clueGroups"] for lid in g["lights"]) == sorted(f"{e['number']}-{e['direction']}" for e in p["entries"])
    assert "no number is printed where" in page(BARRED, SPARSE, SIDES.replace("unclued unnumbered\n", ""), loose=WORDS)[1]
    assert "starts a light each way" in page(BARRED, SPARSE, SIDES, loose=WORDS.replace("[1A] a", "[1] a"))[1]
    assert "after one that names none" in page(BARRED, SPARSE, SIDES, loose="# WORDS\n- [A] h clue\n" + WORDS.split("# WORDS")[0])[1]
    lost = copy.deepcopy(p)
    del by_label(lost)["left: row 3"]["unnumbered"]
    assert any("do not run 1, 2, 3" in why for why in faults(lost))
    numbered = copy.deepcopy(p)
    by_label(numbered)["2D left"]["unnumbered"] = True
    assert faults(numbered)
    said = copy.deepcopy(p)
    said["offGrid"][0]["heading"] = "MORE OF THE LEFT"     # a list of a diagram: its answers go in the grid
    assert any("notEntered" in why for why in faults(said))


def test_words_of_no_light_are_answered_in_a_fill_and_the_rest_of_the_grid_too():
    p = page(BARRED, SPARSE, SIDES, loose=WORDS)[0]
    fill = filled(p, ["ABCDEF", "GHIJKL", "MNOPQR"], {})
    fill.update({"1-offgrid": {"answer": "WORD"}, "2-offgrid": {"answer": "LINE"}})
    assert apply_solution.loose_fill(copy.deepcopy(p), fill)[1] == []
    assert "answered but not entered" in "\n".join(solve_packet.line_lines(p))


def test_italics_typed_in_a_list_go_on_the_light_they_are_of():
    p = page(BARRED, SPARSE, SIDES, loose=WORDS)[0]
    assert typed_forms.lay(p, {("italics", 3): [(5, 4)], ("italics", 8): [(5, 0)], "words": {}}) is None
    assert by_label(p)["2D left"]["clue"]["italics"] == [{"at": 0, "length": 1}] and "italics" in p["offGrid"][0]["clue"]


# ------------------------------------------------------------ lists that clue some rows and columns, in order

SOME = ("# I: ACROSS\n- red\n- blue\n# I: DOWN\n- pink\n- grey\n"
        "# II: ACROSS\n- gold\n# II: DOWN\n- jet\n- tan\n- buff\n")
SOME_PARTS = "part 0 0 3 3 I | nothing\npart 4 0 3 3 II | nothing\npaper white\nclues in order\n"


def some():
    p, why = page(APART, "", SOME_PARTS, loose=SOME)
    assert why is None, why
    return p


def test_lists_that_do_not_say_which_rows_and_columns_have_no_clue():
    p = some()
    assert faults(p) == [] and all(part["clued"] == "in order" for part in p["numberedParts"])
    assert all(e["clue"] == {"lines": []} for e in p["entries"]) and not any("label" in i for i in p["offGrid"])
    may = grid_parts.choices(p, puzzle_integrity.light_cells(puzzle_integrity.grid_of(p)))
    assert {k: [e["label"] for e in lit] for k, lit in may.items()} == {
        1: ["I: row 1", "I: row 2"], 2: ["I: row 2", "I: row 3"], 3: ["I: column 1", "I: column 2"], 4: ["I: column 2", "I: column 3"],
        5: ["II: row 1", "II: row 2", "II: row 3"], 6: ["II: column 1"], 7: ["II: column 2"], 8: ["II: column 3"]}
    for loose, why in ((SOME.replace("# II: ACROSS", "# III: ACROSS"), "names no diagram"), (SOME + "- more\n", "more clues than"),
                       (SOME.replace("- red", "- [1] red"), "with a number"), (SOME.replace("- red", "- red (4)"), "counts 4"),
                       (SOME.split("# II")[0], "no list names the diagram 'II'"), (SOME.replace("# I: DOWN", "# I: ACROSS"), "another list")):
        said = page(APART, "", SOME_PARTS, loose=loose)[1]
        assert why in (said or ""), (why, said)
    assert "told unclued" in page(APART, "", SOME_PARTS + "unclued 2\n", loose=SOME)[1]
    assert "no list names it" in " ".join(faults({**p, "offGrid": p["offGrid"][:4]}))


def test_the_parts_keywords_are_clued_apart_from_the_ordered_lists():
    says = ("The encoding is effected by 'adding' the appropriate keyword using A=1 (=27), B=2 (=28), etc. "
            "The keywords are clued separately, by non-standard clues.")
    loose = "# KEYWORDS\n- [I] sand\n- [II] dune\n" + SOME
    p, why = page(APART, "", SOME_PARTS, loose=loose, preamble=says)
    assert why is None, why
    assert [k for k, i in enumerate(p["offGrid"]) if i.get("notEntered")] == [0, 1] and grid_parts.keywords_apart(p)
    assert page(APART, "", SOME_PARTS, loose=loose)[1]  # a preamble that tells of no keywords
    assert page(APART, "", SOME_PARTS, loose=loose.replace("- [II] dune\n", ""), preamble=says)[1]  # a part with none
    assert not grid_parts.keywords_apart({**p, "preamble": ""})


def test_a_fill_says_which_rows_and_columns_the_clues_are_for():
    p, rows = some(), ["ABC#DEF", "GHI#JKL", "OPQ#RST"]
    lines = {"I: row 1": 1, "I: row 3": 2, "I: column 2": 3, "I: column 3": 4, "II: row 2": 5, "II: column 1": 6, "II: column 2": 7,
             "II: column 3": 8}
    assert apply_solution.loose_fill(copy.deepcopy(p), filled(p, rows, lines))[1] == []
    crossed = filled(p, rows, {**lines, "I: row 1": 2, "I: row 3": 1})
    assert any("does not name" in why for why in apply_solution.loose_fill(copy.deepcopy(p), crossed)[1])
    turned = filled(p, rows, {**{k: v for k, v in lines.items() if v > 4}, "I: row 2": 1, "I: row 3": 2, "I: column 2": 4, "I: column 1": 3})
    assert apply_solution.loose_fill(copy.deepcopy(p), turned)[1] == []
    both = filled(p, rows, {**lines, "I: row 1": 1, "I: row 2": 2, "I: row 3": 2})
    assert apply_solution.loose_fill(copy.deepcopy(p), both)[1]
    # lines 1 and 2 each at a light it may be for, but out of order
    wide = page("....#....\n" * 4, "", "part 0 0 4 4 I | nothing\npart 5 0 4 4 II | nothing\nclues in order\n",
                loose="# I: ACROSS\n- red\n- blue\n# II: DOWN\n- jet\n")[0]
    letters = ["ABCD#EFGH", "IJKL#MNOP", "QRST#UVWX", "YZAB#CDEF"]
    assert any("not in the order" in why for why in apply_solution.loose_fill(copy.deepcopy(wide), filled(
        wide, letters, {"I: row 3": 1, "I: row 2": 2, "II: column 1": 3}))[1])
    assert "Which rows and columns have no clue is for you to find" in "\n".join(solve_packet.line_lines(p))


# ------------------------------------------------------------ the layers of a solid

def solid(lines, letters):
    """Two layers of 3x3 side by side, paper between, with `lines` ({number: (square, answer)}) and the grid's `letters`."""
    names = [[""] * 7 for _ in range(3)]
    for n, ((x, y), _) in lines.items():
        names[y][x] = n
    entries = open_grid.row_entries(["...#..."] * 3)
    for e in entries:
        e["solution"] = letters[e["position"]["y"]][e["position"]["x"]:][:3]
    return {"dimensions": {"cols": 7, "rows": 3}, "lightPaths": "line", "looseClues": True, "openGrid": {"way": "block"},
            "numberedParts": [{"name": "Top", "x": 0, "y": 0, "cols": 3, "rows": 3}, {"name": "Bottom", "x": 4, "y": 0, "cols": 3, "rows": 3}],
            "blank": ["...o..."] * 3, "squareLabels": names, "entries": entries,
            "offGrid": [{"label": n, "clue": {"text": "x"}, "solution": word} for n, (_, word) in lines.items()]}


def test_an_answer_goes_through_the_layers_and_turns_at_a_fifth_letter_and_a_face():
    p = solid({"1": ((0, 0), "CATS")}, ["CAT####", "       ", "       "])
    ways = open_grid.block_layings(p, "CATS", (0, 0))
    assert {(0, 0): "C", (1, 0): "A", (2, 0): "T", (2, 1): "S"} in ways      # along the top edge, then T and the face turn it
    assert {(0, 0): "C", (1, 0): "A", (2, 0): "T", (6, 0): "S"} in ways      # or through to the layer below
    assert {(0, 0): "C", (4, 0): "A", (4, 1): "T", (5, 1): "S"} in ways      # through first, then along
    assert not any((1, 0) in way and (1, 1) in way for way in ways)          # A is no fifth letter, so it goes straight on
    turned = open_grid.block_layings(p, "ECHO", (0, 0))
    assert turned and all(len(way) == 4 for way in turned)
    assert not any({(0, 0), (1, 0), (1, 1)} <= set(way) for way in open_grid.block_layings(p, "ACE", (0, 0)))


def test_layers_are_parts_of_one_size_and_go_with_block_alone():
    p = solid({"1": ((0, 0), "CATS")}, ["CAT   S", "       ", "       "])
    for e in p["entries"]:
        e["solution"] = None
    assert puzzle_integrity.parts_faults(p) == [] and open_grid.faults(p) == []
    assert puzzle_integrity.parts_faults({**p, "numberedParts": [p["numberedParts"][0], {**p["numberedParts"][1], "cols": 2}]})
    assert open_grid.faults({**p, "openGrid": {"way": "straight"}})
    assert open_grid.faults({k: v for k, v in p.items() if k != "numberedParts"})
    assert "layers of a solid" in "\n".join(solve_packet.line_lines(p))


def test_a_page_of_layers_is_filed_from_the_lists_route():
    said, got = "Each entry goes in one of six directions from its number.", []
    clues = {"1": "A gentle river past the old wall", "2": "People prefer a quiet life", "2-2": "The teacher found a window"}
    files = {"json": json.dumps({"preamble": said, "clues": {k: {"clue": c, "enum": "4"} for k, c in clues.items()}}),
             "grid": "#######\n" + APART, "numbers": "Top 0 0\nBottom 0 4\n1 1 0\n2 1 2\n",
             "parts": "part 0 1 3 3 Top\npart 4 1 3 3 Bottom\npaper white\n"}
    reading = {"id": "listener-9998", "number": 9998, "name": "Made up", "date": "2015-01-07", "source": {"url": "u"}, "clues": {}}

    def write(tool, series, puzzle, *rest, **kw):
        got.append(puzzle)
        return "files", puzzle
    with tempfile.TemporaryDirectory() as tmp, mock.patch.multiple(
            typed, seen_open=lambda *a: {"listener-9998": ("one of six directions", "block")}, write_checked=write,
            unread_reading=lambda *a: dict(reading)), mock.patch.multiple(
            gale_listener, index=lambda **kw: [], load_ledger=lambda *a: {}, page_files=lambda *a: []), \
            mock.patch.object(file_archive_org_puzzles, "held_dates", lambda series: {}):
        for reader in "ab":
            for kind, text in files.items():
                Path(tmp, f"listener-9998.{reader}.{kind}").write_text(text, encoding="utf-8")
        typed.file_lists(SimpleNamespace(lists=Path(tmp), boards=None, listed=[9998], file=False, show=None, looks=None, out=Path(tmp, "out")))
        result = Path(tmp, "out").read_text()
    assert got, result
    assert got[0]["openGrid"] == {"way": "block"} and [p["name"] for p in got[0]["numberedParts"]] == ["Top", "Bottom"]
    assert got[0]["squareLabels"][0][4] == "Bottom" and got[0]["blank"][1] == "...o..." and faults(got[0]) == [], faults(got[0])


def two_like_grids():
    """Two grids of one shape with white paper between, each clue two run together, the first for the left (Listener 2797)."""
    names = [["1", "2", "3", "", "1", "2", "3"], ["4", "", "", "", "4", "", ""], ["5", "", "", "", "5", "", ""]]
    entries = [{"number": n, "direction": "across", "position": {"x": x, "y": y}, "length": 3, "label": f"{name}A {side}", "clue": {"lines": []}}
               for n, x, y, name, side in ((1, 0, 0, 1, "left"), (4, 4, 0, 1, "right"), (7, 0, 1, 4, "left"), (8, 4, 1, 4, "right"),
                                           (9, 0, 2, 5, "left"), (10, 4, 2, 5, "right"))]
    entries += [{"number": n, "direction": "down", "position": {"x": x, "y": 0}, "length": 3, "label": f"{name}D {side}", "clue": {"lines": []}}
                for n, x, name, side in ((1, 0, 1, "left"), (2, 1, 2, "left"), (3, 2, 3, "left"), (4, 4, 1, "right"), (5, 5, 2, "right"), (6, 6, 3, "right"))]
    line = lambda name, way=None: {**({"heading": way} if way else {}), "label": name, "answers": 2, "clue": {"text": "One clue and another"}}
    return {"id": "listener-99999", "dimensions": {"cols": 7, "rows": 3}, "looseClues": True, "squareLabels": names, "blank": ["...o..."] * 3,
            "numberedParts": [{"name": "left", "x": 0, "y": 0, "cols": 3, "rows": 3}, {"name": "right", "x": 4, "y": 0, "cols": 3, "rows": 3}],
            "offGrid": [line("1", "Across"), line("4"), line("5"), line("1", "Down"), line("2"), line("3")], "entries": entries,
            "solutions": {"origin": "unsolved"}}


LETTERED_SQUARES = "part 0 0 3 3 I | names\npart 4 0 3 3 II | nothing\npaper white\n"
TWO_LISTS = "# _CLUES I_\n# Across\n- [b] Neat crate (2)\n# Down\n- [d] Sieve (3)\n# _CLUES II_\n- [1] Male one?\n- [2] Meadow\n"


def test_a_letter_may_mark_the_square_a_clue_runs_from():
    """Listener 3179: "b)" under Across is so many squares from the b, which starts no light."""
    p, why = page(APART, "d 0 0\nb 1 1\n", LETTERED_SQUARES, loose=TWO_LISTS)
    assert not why and faults(p) == [], (why, p and faults(p))
    assert [q["prints"] for q in p["numberedParts"]] == ["squares", "nothing"]
    assert [[(c["x"], c["y"]) for c in i.get("cells", ())] for i in p["offGrid"]] == [[(1, 1), (2, 1)], [(0, 0), (0, 1), (0, 2)], [], []]
    assert len(p["entries"]) == 12 and all(e["clue"] == {"lines": []} for e in p["entries"])
    assert "runs out of" in page(APART, "d 0 0\nb 1 1\n", LETTERED_SQUARES, loose=TWO_LISTS.replace("(2)", "(3)"))[1]
    assert "no one square" in page(APART, "d 0 0\nc 1 1\n", LETTERED_SQUARES, loose=TWO_LISTS)[1]
    assert "does not say how the clues" in page(APART, "d 0 0\nb 1 1\n", LETTERED_SQUARES, loose=TWO_LISTS.replace("II_", "_"))[1]
    p["squareLabels"][0][1] = "d"
    assert any("each once" in why for why in faults(p))


def lit(puzzle):
    return puzzle_integrity.light_cells(puzzle_integrity.grid_of(puzzle))


def test_two_like_grids_share_each_clue_and_a_shortened_answer_is_read_whole():
    p = two_like_grids()
    assert grid_parts.faults(p, lit(p)) == [] and all(len(at) == 2 for at in grid_parts.choices(p, lit(p)).values())
    rows, fill = {"left": ("CAT", "APE", "TED"), "right": ("SAG", "OLE", "DEN")}, {}
    for e in p["entries"]:
        side, x, y = e["label"].split()[1], e["position"]["x"] % 4, e["position"]["y"]
        across = e["direction"] == "across"
        fill[f"{e['number']}-{e['direction']}"] = {"answer": rows[side][y] if across else "".join(row[x] for row in rows[side]), "line": 1 + y if across else 4 + x}
    fill["1-across"]["from"] = "CAAZT"     # A and Z go before entry, and the clue is to the whole word
    assert apply_solution.loose_fill(copy.deepcopy(p), fill)[1] == []
    assert fill["1-offgrid"]["answer"] == "CAAZTSAG" and fill["2-offgrid"]["answer"] == "APEOLE"    # the left grid's first

FRAMED = ".bb.#....\nr.r.#....\nrb+.#....\n....#....\n"


def test_a_frame_in_the_middle_of_a_part_is_in_no_light():
    """Listener 1508: a frame two squares wide and two deep stands in the middle of each face, and the clues are for what runs round it."""
    parts, loose = "part 0 0 4 4 I | nothing\npart 5 0 4 4 II | nothing\npaper white\nclues loose\n", "- [1] Made up (4)\n"
    inside = {(y, x) for y in (1, 2) for x in (1, 2)}
    p, why = page(FRAMED, "", parts, loose=loose, boxed=inside)
    assert not why and len(p["entries"]) == 4 + 8, why
    assert {(c["y"], c["x"]) for light in p["unclued"] for c in light["cells"]} == inside
    unseen, why = page(FRAMED, "", parts, loose=loose)
    assert not why and len(unseen["entries"]) == 4 + 4 + 8 and "unclued" not in unseen
    assert "in a light" in page(FRAMED, "", parts, loose=loose, boxed=inside | {(0, 0)})[1]


ROUND_SHADED = ("Each face has to bear four four-lettered words arranged clockwise round the lightly shaded squares. The link between word"
                " and word and between face and face is by duplication of letters in adjoining squares.")


def ringed_net(**changed):
    """Listener 1405's net: four words round shaded squares on each face, and a hole of two squares by two in its middle."""
    face = ["#.##.#", "..+b..", "#+.rb#", "#rb+.#", "..r...", "#.##.#"]
    at = [(0, 0), (0, 6), (6, 6), (12, 6), (18, 6), (0, 12)]
    grid, blank = [["#"] * 24 for _ in range(18)], [["o"] * 24 for _ in range(18)]
    for x, y in at:
        for j, i in ((j, i) for j in range(6) for i in range(6)):
            grid[y + j][x + i], blank[y + j][x + i] = face[j][i], "s" if {i, j} <= {2, 3} else "."
    asked = {"grid": "\n".join(map("".join, grid)) + "\n", "numbers": "", "preamble": ROUND_SHADED, "blank": list(map("".join, blank)),
             "parts": "".join(f"part {x} {y} 6 6 F{n} | nothing\n" for n, (x, y) in enumerate(at, 1))
             + "paper white\nclues loose\nsolid net\nedges and bars match\n",
             "loose": "".join(f"- [{n}] Made up\n" for n in range(1, 25)), **changed}
    return page(**asked)


def test_words_go_round_the_shaded_squares_of_a_net():
    p, why = ringed_net()
    assert not why and len(p["entries"]) == len(p["offGrid"]) == 24, why
    first = p["entries"][0]
    assert [(c["x"], c["y"]) for c in first["cells"]] == [(1, 0), (2, 1), (1, 2), (0, 1)] and first["unnumbered"]
    assert p["startHidden"] == {"squares": "light", "way": "clockwise"} and p["solid"] == "net" and p["edgesMatch"] == "bars"
    # the shaded squares are the lights' middles: each of them, and no others
    p["marked"] = [{"x": x + i, "y": y + j, "shaded": True} for q in p["numberedParts"] for x, y in [(q["x"], q["y"])] for j in (1, 4) for i in (1, 4)]
    assert faults(p) == []
    for marked, needle in ((p["marked"][1:], "(1, 1), which a light goes round, is not shaded"),
                           ([*p["marked"], {"x": 1, "y": 0, "shaded": True}], "(1, 0) is shaded with no light round it"),
                           ([*p["marked"], {"x": 2, "y": 2, "shaded": True}], "marked square (2, 2) is not a white square"),
                           ([*p["marked"][1:], {"x": 1, "y": 1, "circle": True}], "marked square (1, 1) is not a white square")):
        assert any(needle in why for why in faults({**p, "marked": marked})), (needle, faults({**p, "marked": marked}))
    # a row is crossed by the squares the lights list, and by no others
    assert typed.blank_line(p) is None
    assert typed.blank_line({**p, "entries": p["entries"][1:]}) is None
    assert "no white cell in row 1 " in typed.blank_line({**p, "entries": [e for e in p["entries"] if e["position"]["y"] > 0]})
    for changed, needle in (
            ({"blank": ()}, "no light goes through the open squares"),
            ({"blank": ["s" * 24] * 18}, "seen to hold no letter, and in a light"),
            ({"loose": "- [1] Made up\n"}, "not one for each of the 24 rings"),
            ({"preamble": ROUND_SHADED.replace("four four", "three four")}, "the preamble gives it 3 words"),
            ({"preamble": ROUND_SHADED.replace("four-lettered", "five-lettered")}, "words of 5 letters")):
        p, why = ringed_net(**changed)
        assert p is None and needle in why, (needle, why)


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
