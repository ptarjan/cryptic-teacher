"""Lights named by a letter printed in their first square (tools/lettered.py): the checks, the readers' typing, the filer's page
and the solver's packet."""
import _path  # puts tools/ on sys.path

import copy

import _calls
import apply_solution
import file_gale_listener as fgl
import file_typed_pages as typed
import lettered
import lettered_pages
import page_puzzle
import puzzle_integrity
import puzzle_tags
import solve_packet
import source_rows
import typed_forms

#: Six across lights, six down, and two runs of two ((0, 4) and (3, 1) down).
ROWS = ["..r...", "....b.", "......", ".b....", "......", "..r..."]
#: Capitals across and small letters down; and one run of letters, the runs of two with none.
CASED = {(0, 0): "A a", (0, 1): "b", (0, 2): "c", (0, 3): "B d", (0, 4): "e", (0, 5): "f", (1, 0): "C", (2, 0): "D", (2, 4): "g",
         (3, 0): "E", (4, 0): "F", (4, 1): "h", (5, 0): "G", (5, 3): "H"}
ONE_RUN = {(0, 0): "a", (0, 1): "b", (0, 2): "c", (0, 3): "d", (0, 5): "e", (1, 0): "f", (2, 0): "g", (2, 4): "h", (3, 0): "i",
           (4, 0): "j", (5, 0): "k", (5, 3): "l"}
SUMS = {("A", "across"): "= B² + (2c)²", ("B", "across"): "= 3F", ("C", "across"): "= b + 8", ("D", "across"): "= A - 3a",
        ("E", "across"): "= (d + 1)²", ("F", "across"): "= e + f", ("G", "across"): "= f - 1", ("H", "across"): "= G²",
        ("a", "down"): "= D - c", ("b", "down"): "= a³", ("d", "down"): "= H + a", ("e", "down"): "= E - b", ("g", "down"): "= B/2",
        ("h", "down"): "= 2g"}
SAID = "Capital letters denote across lights and small letters down lights."


def frame(clues):
    return {"number": 7, "name": "Listener Crossword No 7", "date": "1950-01-05", "source": {"url": "u"}, "clues": clues}


def page(numbers, clues, loose=None, preamble=SAID, rows=ROWS):
    """lettered_puzzle of `clues` ({(letter, way): text})."""
    lit = typed_forms.lettered_lights(rows, numbers)
    return lettered_pages.lettered_puzzle(fgl, frame({f"{lit[k][0]}-{k[1]}": {"text": text, "enumeration": None} for k, text in clues.items()}),
                                 rows, numbers, loose, preamble)


def faults(puzzle):
    flags = []
    puzzle_integrity.check_paths(puzzle, flags)
    puzzle_integrity.check_numbering(puzzle, flags)
    return [why for *_, why in flags]


def named(puzzle):
    return {e["label"]: e for e in puzzle["entries"] if e["direction"] == "across"}, \
        {e["label"]: e for e in puzzle["entries"] if e["direction"] == "down"}


def test_what_a_square_prints():
    assert [lettered.names(t) for t in ("a", "Q", "aa", "A a")] == [["a"], ["Q"], ["aa"], ["A", "a"]]
    assert not any(map(lettered.names, ("", "ab", "a A", "A B", "7", "A a b", "7 a", None)))
    rows = [["A a", "", "b", "1"], ["", "C", "2", ""]]
    assert lettered.cased(rows) and [lettered.name_of(rows, 0, 0, way) for way in ("across", "down")] == ["A", "a"]
    assert lettered.name_of(rows, 0, 2, "across") is None and lettered.name_of([["b"]], 0, 0, "across") == "b"
    # ours come after the printed ones, in reading order
    assert lettered.numbers(rows) == {(0, 3): 1, (1, 2): 2, (0, 0): 3, (0, 2): 4, (1, 1): 5}


def test_one_letter_in_both_cases_in_two_squares():
    rows = [["a", "", ""], ["", "A", ""]]
    assert lettered.cased(rows)
    assert [lettered.name_of(rows, 0, 0, way) for way in ("across", "down")] == [None, "a"]
    assert [lettered.name_of(rows, 1, 1, way) for way in ("across", "down")] == ["A", None]
    # two different letters, or a Greek pair, say nothing of the way
    assert not lettered.cased([["a", "B"]]) and not lettered.cased([["\u03c6", "\u03a6"]])


def test_a_page_of_capitals_across_and_small_letters_down():
    puzzle, why = page(CASED, SUMS)
    assert why is None and faults(puzzle) == [], (why, faults(puzzle))
    across, down = named(puzzle)
    assert list(across) == list("ABCDEFGH") and list(down) == list("abcdefgh")
    assert across["A"]["number"] == down["a"]["number"] == 1 and puzzle["squareLabels"][0][0] == "A a"
    assert down["c"]["clue"] == {"missing": True}    # the page prints none: a clue uses its letter
    assert puzzle_tags.label_tag(puzzle) is None and source_rows.number_clues(puzzle)
    assert "H" in page(CASED, {k: v for k, v in SUMS.items() if k[0] != "H" and "H" not in v})[1]


def test_one_run_of_letters_leaves_runs_of_two_out():
    lit = typed_forms.lettered_lights(ROWS, ONE_RUN)
    puzzle, why = page(ONE_RUN, {k: f"A clue to {k[0]} {k[1]}" for k in lit}, preamble=None)
    assert why is None and faults(puzzle) == [], (why, faults(puzzle))
    assert [(e["direction"], e["label"]) for e in puzzle["entries"] if e["number"] == 1] == [("across", "a"), ("down", "a")]
    assert puzzle["unnumberedRuns"] == [{"x": 4, "y": 0, "direction": "down"}, {"x": 1, "y": 4, "direction": "down"}]
    longer = {k: v for k, v in ONE_RUN.items() if v != "f"}
    assert "neither a number nor a letter" in page(longer, {k: "A clue" for k in lit if k[0] != "f"})[1]


def test_runs_of_two_that_the_preamble_counts_are_lights():
    lit = typed_forms.lettered_lights(ROWS, ONE_RUN)
    clues = {k: f"A clue to {k[0]} {k[1]}" for k in lit}
    puzzle, why = page(ONE_RUN, clues, preamble="There are two unclued lights of 2 digits.")
    assert why is None and faults(puzzle) == [], (why, faults(puzzle))
    pairs = [e for e in puzzle["entries"] if e["length"] == 2]
    assert [(e["position"], e["direction"], e["clue"]) for e in pairs] == [
        ({"x": 4, "y": 0}, "down", {"missing": True}), ({"x": 1, "y": 4}, "down", {"missing": True})]
    assert not puzzle.get("unnumberedRuns")
    assert "counts 3 unclued lights" in page(ONE_RUN, clues, preamble="There are three unclued lights of 2 digits.")[1]


def test_letters_beside_numbers():
    mixed = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (0, 3): 4, (0, 5): "x", (1, 0): 5, (2, 0): 6, (2, 4): 7, (3, 0): 8, (4, 0): "y",
             (5, 0): 9, (5, 3): 10}
    laid = {f"{n}-{way}": {"text": f"Words {n}", "enumeration": None} for way, those in
            (("across", (1, 4, 5, 6, 8, 9, 10, 12)), ("down", (1, 2, 3, 4, 7, 11))) for n in those}
    puzzle, why = lettered_pages.lettered_puzzle(fgl, frame(laid), ROWS, mixed, None, None)
    assert why is None and faults(puzzle) == [], (why, faults(puzzle))
    assert {e["number"]: e.get("label") for e in puzzle["entries"] if e.get("label")} == {11: "x", 12: "y"}


def test_the_checks_refuse_a_wrong_name():
    good = page(CASED, SUMS)[0]
    for mutate, needle in (
            (lambda p: p["entries"][0].update(label="Z"), "label"),
            (lambda p: p["entries"][0].pop("label"), "label None"),
            (lambda p: p["squareLabels"][1].__setitem__(1, "z"), "no light starts at the letter 'z'"),
            (lambda p: p["squareLabels"][1].__setitem__(0, "D"), "two squares"),
            (lambda p: p["squareLabels"][1].__setitem__(0, "?"), "neither a number nor the letters"),
            (lambda p: p.update(numbersInside=True), "go with no numbersInside")):
        bad = copy.deepcopy(good)
        mutate(bad)
        assert any(needle in why for why in faults(bad)), (needle, faults(bad))
    moved = copy.deepcopy(good)
    moved["entries"][0]["number"] = 3
    assert faults(moved)


def test_a_grid_in_parts_keeps_its_own_rules():
    puzzle = {**page(CASED, SUMS)[0], "id": "listener-7", "name": "No 7",
              "numberedParts": [{"name": "1", "x": 0, "y": 0, "cols": 6, "rows": 6, "prints": "names"}]}
    puzzle["entries"][0]["label"] = "A 1"
    assert puzzle_integrity.page_numbers_fault(puzzle) is None
    assert "LIGHTS NAMED BY LETTERS" not in "\n".join(solve_packet.number_lines(puzzle))


def test_letters_past_the_alphabet():
    assert [lettered.names(t) for t in ("A\u2081", "a\u0332", "A\u0332", "\u03b2", "\u03b2 x", "X \u03b7", "U a\u0332")] == [
        ["A\u2081"], ["a\u0332"], ["A\u0332"], ["\u03b2"], ["\u03b2", "x"], ["X", "\u03b7"], ["U", "a\u0332"]]
    assert not any(map(lettered.names, ("a\u2081\u2082", "x \u03b2", "\u03b2 X", "\u0332", "a A\u0332")))
    rows = [["A a", "\u03b2 x", "X \u03b7", "\u03b1"]]
    assert [lettered.name_of(rows, 0, x, way) for x in (1, 2) for way in ("across", "down")] == ["\u03b2", "x", "X", "\u03b7"]
    # alone in its square it is for the light that starts there, and two that do leave it unsaid
    puzzle = {"squareLabels": [["A a", "", "\u03b1", ""]], "entries": []}
    lights = [("across", [(0, 0)]), ("down", [(0, 0)]), ("across", [(0, 2)])]
    assert lettered.faults(puzzle, lights) == []
    assert "does not say which" in lettered.faults(puzzle, [*lights, ("down", [(0, 2)])])[0]
    assert [sorted(pair, key=lettered.order) for pair in (("x", "\u03b2"), ("\u03b7", "X"), ("a", "A"), ("a\u0332", "U"))] == [
        ["\u03b2", "x"], ["X", "\u03b7"], ["A", "a"], ["U", "a\u0332"]]


def test_a_list_numbered_in_roman_is_no_list_of_letters():
    lines = [{"noAnswer": True, "label": name} for name in ("I", "II", "III", "IV", "b")]
    assert lettered.counted(lines) == {"I", "II", "III", "IV"}
    assert lettered.counted(lines[1:]) == lettered.counted(lines[:2]) == lettered.counted([{"label": n} for n in ("I", "II", "III")]) == set()


def test_two_lists_each_numbered_in_small_roman_are_no_lists_of_letters():
    def said(*labels):
        return [{"noAnswer": True, "label": name} for name in labels]
    assert lettered.counted(said("i", "ii", "iii", "iv", "i", "ii", "iii", "b")) == {"i", "ii", "iii", "iv"}
    assert lettered.counted(said("I", "II", "III", "i", "ii", "iii")) == {"I", "II", "III", "i", "ii", "iii"}
    assert lettered.counted(said("b", "i", "ii", "iii")) == lettered.counted(said("i", "II", "III")) == set()
    assert lettered.counted(said("i", "ii", "iii", "i", "v")) == {"i", "ii", "iii"}


def test_sums_tied_to_no_light():
    lines = [{"noAnswer": True, "clue": {"text": f"A + BB + {n}f = {4900 + n}"}} for n in range(9)]
    puzzle, why = page(CASED, {}, lines)
    assert why is None and faults(puzzle) == [] and puzzle_integrity.loose_faults({**puzzle, "numeric": True}) == []
    assert all(e["clue"] == {"lines": []} for e in puzzle["entries"]) and puzzle["offGrid"] == lines


def test_clues_under_letters_the_diagram_does_not_have():
    lines = [{"label": "X", "clue": {"text": "X = C²"}}, {"label": "Y", "clue": {"text": "Y = ¼D²"}}]
    out = "Each letter, including X and Y, which do not appear in the diagram, stands for a number."
    puzzle, why = page(CASED, SUMS, lines, out)
    assert why is None and [line["notEntered"] for line in puzzle["offGrid"]] == [True, True], why
    assert puzzle_integrity.loose_faults(puzzle) == [] and named(puzzle)[1]["c"]["clue"] == {"lines": []}
    assert "not in the diagram" in page(CASED, SUMS, lines)[1]
    assert "which a square prints" in page(CASED, SUMS, [{**lines[0], "label": "C"}], out)[1]


def lay(folder, name, clues, numbers=CASED, rows=ROWS, **more):
    at = folder / name
    at.mkdir(parents=True)
    files = {"txt": clues, "grid": "\n".join(rows) + "\n",
             "numbers": "".join(f"{one} {y} {x}\n" for (y, x), said in numbers.items() for one in str(said).split()), **more}
    for end, text in files.items():
        (at / f"listener-7.{end}").write_text(text, encoding="utf-8")
    return at


def test_how_readers_type_it(tmp_path):
    clues = "".join(f"{way[0].upper()} [{name}] {text}\n" for (name, way), text in SUMS.items())
    readers = {name: lay(tmp_path, name, clues) for name in ("one", "two")}
    assert typed.numbers_of(readers["one"] / "listener-7.numbers") == CASED
    plain, forms, why = typed_forms.taken(readers, "listener-7", tmp_path / "plain")
    assert why is None and forms["lettered"] and forms["name", "1-down"] == "a" and forms["name", "14-across"] == "H"
    assert (plain["one"] / "listener-7.txt").read_text().splitlines()[1] == "A 4 = 3F"
    assert typed_forms.named_apart(forms) == {}     # no light of a `lightPaths` page
    readers["three"] = lay(tmp_path, "three", clues + "A [c] = 9\n")
    assert "no across light of the typed grid starts at the letter c" in typed_forms.taken(readers, "listener-7", tmp_path / "p")[2]
    # two capitals in a square, or two letters in one name, are no print of such a page
    for bad in ("A 0 0\nB 0 0\n", "ab 0 0\n"):
        (tmp_path / "x.numbers").write_text(bad)
        assert typed.numbers_of(tmp_path / "x.numbers") is None, bad


def test_a_number_and_a_letter_in_one_square_are_for_an_edge_page_alone(tmp_path):
    (tmp_path / "listener-7.one.numbers").write_text("1 0 0\na 0 0\n")
    (tmp_path / "listener-7.two.numbers").write_text("1 0 0\nb 0 1\n")
    assert typed.numbers_of(tmp_path / "listener-7.one.numbers") == {(0, 0): "1 a"}
    for way in ("", "plain first", "block"):
        assert "listener-7.one.numbers" in typed.corner_unheld(tmp_path, 7, ["two", "one"], way), way
    assert typed.corner_unheld(tmp_path, 7, ["two", "one"], "edge first") is None
    assert typed.corner_unheld(tmp_path, 7, ["two", "three"], "") is None     # a number and a letter in squares of their own


def test_a_closer_look_types_letters_too(tmp_path):
    readers = {"one": lay(tmp_path, "one", "A 1 = 3F\n")}
    (tmp_path / "look").mkdir()
    (tmp_path / "look" / "listener-7.txt").write_text("D [a] = D - c\n")
    looks, why = lettered_pages.plain_looks({"look": tmp_path / "look"}, readers, "listener-7", tmp_path / "seen")
    assert why is None and (looks["look"] / "listener-7.txt").read_text() == "D 1 = D - c\n"
    (tmp_path / "look" / "listener-7.txt").write_text("A [a] = D - c\n")
    assert "held: look look" in lettered_pages.plain_looks({"look": tmp_path / "look"}, readers, "listener-7", tmp_path / "seen")[1]


def test_label_files_name_a_light_by_its_letter():
    assert typed.label_lines("a-across\tA clue (4)\naa-down\tAnother (3)\n")[0] == "A [a] A clue (4)\nD [aa] Another (3)\n"
    assert typed.label_lines("A\t= 3F\na\t= D - c\n")[0] == "A [A] = 3F\nD [a] = D - c\n"
    assert typed.label_lines("1-across\tA clue (4)\nx-down\tAnother (3)\n")[0] == "A 1 A clue (4)\nD [x] Another (3)\n"
    assert typed.label_lines("1-across\tA clue (4)\n")[0] == "A 1 A clue (4)\n"
    for bad in ("a\tA clue\nb\tAnother\n", "a-across\tA clue\na-across\tAnother\n", "ab-across\tA clue\n"):
        assert typed.label_lines(bad)[0] is None, bad


def test_bare_numbers_are_the_clues(tmp_path):
    clues = "".join(f"{way[0].upper()} {n} ({k % 5 + 9})\n" for k, ((_, way), (n, _)) in enumerate(
        typed_forms.lettered_lights(ROWS, CASED).items()))
    at = lay(tmp_path, "one", clues)
    found = typed.figure_clues(at / "listener-7.txt")
    assert len(found) == 16 and found["1-across"] == ("(9)", None)
    puzzle, why = lettered_pages.lettered_puzzle(fgl, frame({k: {"text": t, "enumeration": c} for k, (t, c) in found.items()}), ROWS, CASED, None, SAID)
    assert why is None and puzzle["entries"][0]["clue"] == {"text": "(9)"}
    assert source_rows.figure_list(puzzle) and source_rows.number_clues(puzzle)
    flags = []
    puzzle_integrity.check_duplicated_clues(puzzle, flags)
    assert flags == [] and not source_rows.figure_list({"entries": puzzle["entries"][:7]})
    (at / "listener-7.numbers").unlink()
    assert typed.figure_clues(at / "listener-7.txt") == {}      # counts, on a page that prints no letters


def test_signs_are_compared():
    one = {"1-across": ("= a + b", None), "2-down": ("= c \u2014 d", None)}
    two = {"1-across": ("= a - b", None), "2-down": ("= c - d", None)}
    assert lettered_pages.signs_apart({"one": one, "two": two}, one) == ["1-across"]


def test_the_packet_and_the_page_use_the_letters():
    puzzle = {**page(CASED, SUMS)[0], "id": "listener-7", "name": "No 7"}
    packet = solve_packet.packet(puzzle)
    assert "LIGHTS NAMED BY LETTERS" in packet and "[printed A]" in packet and "A a" in packet
    shown = "".join(page_puzzle.clue_list("Down", [e for e in puzzle["entries"] if e["direction"] == "down"], puzzle, False))
    assert "<span>a down</span>" in shown and "1 down" not in shown and "only its letter in the grid" in shown


def test_a_fill_is_held_to_the_crossings():
    puzzle = {**page(CASED, SUMS)[0], "id": "listener-7", "numeric": True}
    assert apply_solution.check_geometry(puzzle) == []
    grid = ["123456", "234567", "345678", "456789", "567891", "678912"]
    fill = {}
    for e in puzzle["entries"]:
        x, y, down = e["position"]["x"], e["position"]["y"], e["direction"] == "down"
        fill[f"{e['number']}-{e['direction']}"] = "".join(grid[y + i * down][x + i * (not down)] for i in range(e["length"]))
    assert apply_solution.check_fill(puzzle, fill)[2] == []
    assert apply_solution.check_fill(puzzle, {**fill, "1-down": "923456"})[2] != []


#: Three rows of a page that names a light by letter and length: its clue lines are sums of those names.
LONG = "Xn in this crossnumber denotes an n-digit number reading across starting in the cell labelled X, and xn an n-digit number downwards."
SHADED = LONG + " The solver must complete the shaded cells."
AT = {(0, 0): "A a", (0, 2): "b", (1, 1): "C"}


def lengths(texts=("A3 + C2", "a3 - A2 = b3"), at=AT, rows=("...", "...", "..."), said=SHADED):
    loose = [{"clue": {"text": text}} for text in texts]
    return lettered_pages.measured_puzzle(fgl, frame({}), list(rows), at, loose, said)


def test_a_light_named_by_letter_and_length():
    assert lettered.SAYS_LENGTH.search(LONG) and not lettered.SAYS_LENGTH.search(SAID)
    puzzle, why = lengths()
    assert why is None and lettered.measured(puzzle) and lettered.length_faults(puzzle) == []
    assert [(e["label"], e["direction"], e["length"], e["clue"]) for e in puzzle["entries"]] == [
        ("A2", "across", 2, {"missing": True}), ("A3", "across", 3, {"missing": True}), ("a3", "down", 3, {"missing": True}),
        ("b3", "down", 3, {"missing": True}), ("C2", "across", 2, {"missing": True})]
    assert puzzle["unclued"] == [{"cells": [{"x": 1, "y": 2}]}]
    assert [line["clue"]["text"] for line in puzzle["offGrid"]] == ["A3 + C2", "a3 - A2 = b3"]
    assert lettered_pages.touching([(0, 1), (0, 0), (2, 0)]) == [[(0, 0), (0, 1)], [(2, 0)]]


def test_a_wrong_page_of_measured_lights_is_refused():
    for given, why in (({"texts": ("A3 + C2 + D2", "a3 = b3")}, "a clue uses D2, and no square prints 'D'"),
                       ({"texts": ("A3 + C2", "a3 - A2")}, "no clue uses the letter 'b'"),
                       ({"texts": ("A3 + C3", "a3 = b3")}, "C3 runs off the grid"),
                       ({"at": {**AT, (2, 2): "C"}}, "'C' is printed in two squares"),
                       ({"said": LONG}, "no clue's light holds the square at row 3, column 2"),
                       ({"rows": ("r..", "...", "...")}, "bars, on a page whose clues say where its lights end")):
        assert lengths(**given) == (None, why), given


def test_only_a_measured_light_may_cross_nothing():
    lone = lengths(("A3 + C2", "a2 - b2"), said=SHADED, rows=("...", "...", "..."))[0]
    lone["entries"] = [e for e in lone["entries"] if e["label"] == "C2"]
    assert not any("crossing nothing" in p for p in apply_solution.check_geometry(lone))
    lone["entries"][0]["label"] = "C"
    assert any("crossing nothing" in p for p in apply_solution.check_geometry(lone))


if __name__ == "__main__":
    _calls.run(globals())
