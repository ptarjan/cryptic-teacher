"""Whole pages whose lights are named by letters, typed by two readers and judged by the filer (tests/_listener_page.py)."""
import _listener_page  # before any tool: it sets the media folder

import copy
import json

import _calls
import file_gale_listener as fgl
import file_typed_pages as typed
import lettered_pages
import page_puzzle
import puzzle_integrity
import reconstruct_grid
import settled_grid
import solve_packet
import source_rows
import typed_forms
from test_lettered import CASED, ONE_RUN, ROWS, SAID, SUMS, page

NOTE = f"preamble: {SAID} Every entry is a whole number and none of them begins with a zero.\n"


def clue_lines(clues):
    return "".join(f"{way[0].upper()} [{name}] {text}\n" for (name, way), text in clues.items())


def number_lines(printed):
    return "".join(f"{name} {y} {x}\n" for (y, x), names in printed.items() for name in names.split())


FILES = {"grid": "\n".join(ROWS) + "\n", "numbers": number_lines(CASED), "txt": clue_lines(SUMS), "note.txt": NOTE}


def filed(folder, patch, second=None, **files):
    return _listener_page.filed(folder, patch, {**FILES, **files}, second)


def passes(result):
    return result.startswith("passes on Actions")


#: An across light in row 3 that bars shut in on every side, between two squares shut in alone.
WALLED = [".......", ".......", "bbbbbbb", "+bbbb+b", ".......", ".......", "......."]
ALONE = (3, 1, "across")
#: A letter in each other light's first square and in the two lone ones: j and k.
STARTS = sorted({cells[0] for (_, way), cells in reconstruct_grid.light_cells(WALLED).items() if (*cells[0], way) != ALONE} | {(3, 0), (3, 6)})
LETTERS = dict(zip(STARTS, "abcdefghijklmnopqrstuvwxyz"))
CLUES = {(LETTERS[cells[0]], way): f"Not much of clue {k} ({len(cells)})" for k, ((_, way), cells) in
         enumerate(reconstruct_grid.light_cells(WALLED).items(), 1) if cells[0] in LETTERS}
LONE = {("j", "across"): "Sound of the sea (1)", ("k", "down"): "Half a score (1)"}


def settled(folder, rows, printed, unnumbered):
    """The settled line of `rows`: two typings alike, the letters, and the lights that have none."""
    for name in ("a.grid", "b.grid"):
        (folder / name).write_text("\n".join(rows) + "\n")
    return {"rows": rows, "method": "readings", "files": [str(folder / "a.grid"), str(folder / "b.grid")], "unnumbered": unnumbered,
            "numbers": [[name, *at] for at, names in printed.items() for name in names.split()]}


def of_grid(folder, patch, rows, printed, clues, unnumbered=(), note="A name goes in the light with no letter.", seen=None):
    """The page of the grid `rows` whose squares print `printed`, `seen` a row or more of listener_unclued_eye.tsv."""
    lines = settled(folder, rows, printed, [list(light) for light in unnumbered])
    for at in (folder / "a.grid", folder / "b.grid"):
        at.rename(folder.parent / f"{folder.name}-{at.name}")
    lines["files"] = [str(folder.parent / f"{folder.name}-{name}") for name in ("a.grid", "b.grid")]
    patch.setattr(typed, "seen_rows", lambda *a: {_listener_page.PID: seen} if seen else {})
    return _listener_page.filed(folder, patch, {"grid": "\n".join(rows) + "\n", "numbers": number_lines(printed), "txt": clue_lines(clues),
                                                "note.txt": f"preamble: {note}\n"}, settled=lines)


def faults(puzzle):
    flags = []
    puzzle_integrity.check_puzzle(puzzle, puzzle_integrity.newest_today(), flags)
    return [why for kind, _, why in flags if kind != "PROV"]


def written(puzzle):
    """A page of sums with the `numeric` that puzzle_write stamps on filing; the shown page has not been through it."""
    assert source_rows.number_clues(puzzle)
    return {**puzzle, "numeric": True}


def test_a_page_with_no_clue_and_sides_with_no_letter(tmp_path, monkeypatch):
    rows, printed = ["....."] * 5, {(0, 1): "a", (0, 2): "b", (0, 3): "c", (1, 0): "d", (2, 0): "e", (3, 0): "f"}
    sides = [(0, 0, "across"), (4, 0, "across"), (0, 0, "down"), (0, 4, "down")]
    note = "The border holds one number read round it, and each lettered light is another of five digits."
    result, p = of_grid(tmp_path, monkeypatch, rows, printed, {}, sides, note)
    assert passes(result) and faults(p) == [] and p["noClueList"] is True, (result, p and faults(p))
    assert [(e["number"], e.get("label"), e.get("unnumbered")) for e in p["entries"] if e["direction"] == "across"] == [
        (4, "d", None), (5, "e", None), (6, "f", None), (7, None, True), (8, None, True)]
    assert all(e["clue"] == {"lines": []} for e in p["entries"])
    assert not passes(of_grid(tmp_path, monkeypatch, rows, printed, {}, sides[1:], note)[0])
    for change, needle in (
            (lambda e, b: e.pop("unnumbered"), "neither a number nor a letter"), (lambda e, b: b["squareLabels"][4].__setitem__(0, "g"), "has a name"),
            (lambda e, b: e.update(clue={"text": "Five digits"}), "it has a clue"), (lambda e, b: e.update(number=9), "take the numbers after 6")):
        bad = copy.deepcopy(p)
        change(next(e for e in bad["entries"] if e["number"] == 8), bad)
        assert any(needle in why for why in faults(bad)), (needle, faults(bad))


def test_a_light_with_no_letter_that_nothing_crosses_and_lights_of_one_square(tmp_path, monkeypatch):
    result, p = of_grid(tmp_path, monkeypatch, WALLED, LETTERS, {**CLUES, **LONE}, [ALONE])
    assert passes(result) and faults(p) == [], (result, p and faults(p))
    bare = [e for e in p["entries"] if "unnumbered" in e]
    assert [(e["position"], e["length"], e["clue"], e["uncrossed"], e["number"]) for e in bare] == [({"x": 1, "y": 3}, 5, {"missing": True}, True, len(LETTERS) + 1)]
    assert p["oneSquareLights"] is True and [(e["label"], e["direction"], e["clue"]["enumeration"]) for e in p["entries"] if e["length"] == 1] == [
        ("j", "across", "1"), ("k", "down", "1")]
    assert not passes(of_grid(tmp_path, monkeypatch, WALLED, LETTERS, {**CLUES, **LONE}, [])[0])
    assert "seen boxed in" in of_grid(tmp_path, monkeypatch, WALLED, LETTERS, {**CLUES, ("j", "across"): LONE["j", "across"]}, [ALONE])[0]
    assert "a count at a light of one square" in of_grid(tmp_path, monkeypatch, WALLED, LETTERS, {**CLUES, **LONE, ("k", "down"): "Ten (2)"}, [ALONE])[0]
    bad = copy.deepcopy(p)
    bad.pop("oneSquareLights")
    assert any("no light starts at the letter 'j'" in why for why in faults(bad)), faults(bad)


def test_a_square_shut_in_with_no_letter_stands_only_where_the_page_was_seen_to_box_it(tmp_path, monkeypatch):
    letters = {at: name for at, name in LETTERS.items() if name != "k"}
    clues = {**CLUES, ("j", "across"): LONE["j", "across"]}
    assert "seen boxed in" in of_grid(tmp_path, monkeypatch, WALLED, letters, clues, [ALONE])[0]
    monkeypatch.setattr(fgl, "boxed_seen", lambda *a: {(3, 6)})
    result, p = of_grid(tmp_path, monkeypatch, WALLED, letters, clues, [ALONE])
    assert passes(result) and "k" not in {e.get("label") for e in p["entries"]}, result


def test_a_lettered_light_that_nothing_clues_is_one_a_row_names(tmp_path, monkeypatch):
    clues = {light: clue for light, clue in {**CLUES, **LONE}.items() if light != ("q", "down")}
    assert "no clue is typed for the light q" in of_grid(tmp_path, monkeypatch, WALLED, LETTERS, clues, [ALONE])[0]
    result, p = of_grid(tmp_path, monkeypatch, WALLED, LETTERS, clues, [ALONE], seen={"q-down": ("p", "r")})
    assert passes(result) and faults(p) == [] and next(e for e in p["entries"] if e.get("label") == "q")["clue"] == {"missing": True}, result
    # the row says between which clues of the printed list its own would stand, and none is typed of it
    assert "no clue is typed for the light q" in of_grid(tmp_path, monkeypatch, WALLED, LETTERS, clues, [ALONE], seen={"q-down": ("o", "r")})[0]
    assert "and one is typed" in of_grid(tmp_path, monkeypatch, WALLED, LETTERS, {**CLUES, **LONE}, [ALONE], seen={"q-down": ("p", "r")})[0]


def test_a_lettered_light_walled_off_on_a_page_of_loose_lines(tmp_path, monkeypatch):
    rows = [".......", ".......", "bbbbbbb", "bbbbbbb", ".......", ".......", "......."]
    letters = dict(zip(sorted({cells[0] for cells in reconstruct_grid.light_cells(rows).values()}), "abcdefghijklmnopqrstuvwxyz"))

    def of_lines(folder, used):
        folder.mkdir()
        lines = settled(tmp_path, rows, letters, [])
        loose = "".join(f"= [{k}] {name} + {name}.\n" for k, name in enumerate(used, 1))
        return _listener_page.filed(folder, monkeypatch, {"grid": "\n".join(rows) + "\n", "numbers": number_lines(letters), "txt": "", "loose": loose,
                                                          "note.txt": "preamble: Each line is the sum of two lights.\n"}, settled=lines)

    result, p = of_lines(tmp_path / "used", letters.values())
    assert passes(result) and faults(written(p)) == [], (result, p and faults(written(p)))
    assert [(e["label"], e["direction"], e["length"]) for e in p["entries"] if e.get("uncrossed")] == [(letters[3, 0], "across", 7)]
    # a light whose letter no line uses is not marked, and the gate refuses it
    assert "crossing nothing" in of_lines(tmp_path / "unused", [name for name in letters.values() if name != letters[3, 0]])[0]


TABLES = [{"after": "stand in this way:", "boxed": True, "rows": [["_x_", "1/2*", "3/4"], ["_y_", "5/6", "7/8*"]]},
          {"after": "_E_ in this:", "rows": [["P", "Q"], ["R", "S"]]}]
TOLD = f"preamble: {SAID} The points A to E stand in this way: and the lights _A_ to _E_ in this: and no entry begins with a zero.\n\n* These two are found last.\n"


def test_two_tables_and_italics_in_the_preamble(tmp_path, monkeypatch):
    result, p = _listener_page.filed(tmp_path, monkeypatch, {**FILES, "note.txt": TOLD}, shapes={"preambleTable": TABLES})
    assert passes(result) and p["preambleTable"] == TABLES and p["preamble"].endswith("zero. * These two are found last."), (result, p)
    page = "".join(page_puzzle.special_instructions(p))
    assert "in this way:</p><table class=\"boxed\"><tr><td><i>x</i></td><td>1/2*</td>" in page and "<i>A</i> to <i>E</i> in this:</p><table><tr><td>P" in page
    assert sum("prints this table" in line for line in solve_packet.preamble_lines(p)) == 2
    under_one = {**p, "preambleTable": [TABLES[0], {**TABLES[1], "after": TABLES[0]["after"]}]}
    assert puzzle_integrity.preamble_table_faults(under_one) == [] and "</table><table>" in "".join(page_puzzle.special_instructions(under_one))
    for change, needle in ((lambda b: b["preambleTable"].reverse(), "not in the order"), (lambda b: b["preambleTable"][1].update(after="no such"), "0 times"),
                           (lambda b: b.update(preamble=b["preamble"].replace("_A_", "_A")), "no pair round italics"),
                           (lambda b: b["preambleTable"][0]["rows"][0].__setitem__(0, "x_"), "no pair round italics")):
        bad = copy.deepcopy(p)
        change(bad)
        flags = []
        puzzle_integrity.check_puzzle(bad, puzzle_integrity.newest_today(), flags)
        assert any(needle in why for *_, why in flags), (needle, flags)
    assert puzzle_integrity.preamble_italic_faults({"preamble": "Blanks are shown by underscores ( _ )."}) == []
    squares = {"preamble": "P^2 + Q^2 = X_Y_Z where X_Y_Z is a nine digit string"}
    assert puzzle_integrity.preamble_italic_faults(squares) == []
    assert any("X_Y_Z where" in line for line in page_puzzle.special_instructions(squares))
    assert len(puzzle_integrity.preamble_italic_faults({"preamble": "The _X of X_Y_ and AB_C"})) == 3


def test_a_lettered_page_with_its_corners_missing(tmp_path, monkeypatch):
    rows, white = ["#....#", *["......"] * 4, "#....#"], ["o....o", *["......"] * 4, "o....o"]
    lights = reconstruct_grid.light_cells(rows).items()
    printed = dict(zip(sorted({cells[0] for _, cells in lights}), "abcdefghijklmnop"))
    clues = {(printed[cells[0]], way): f"Not much of clue {k} ({len(cells)})" for k, ((_, way), cells) in enumerate(lights, 1)}
    result, p = _listener_page.filed(tmp_path, monkeypatch, {"grid": "\n".join(rows) + "\n", "numbers": number_lines(printed), "txt": clue_lines(clues),
                                                             "note.txt": "title: Made up\n"}, shapes={"blank": white})
    assert passes(result) and p["blank"] == white and faults(p) == [], (result, p and faults(p))


def test_the_list_a_light_would_stand_in_has_its_numbers_too():
    clued = {(1, "across"): (0, 0), ("x", "across"): (0, 4), (3, "across"): (2, 0), ("a", "down"): (1, 0)}
    assert lettered_pages.between(clued, "across", (1, 2)) == ("x", 3) and lettered_pages.between(clued, "across", (0, 2)) == (1, "x")
    assert lettered_pages.between(clued, "down", (0, 0)) == (None, "a") and lettered_pages.between(clued, "down", (2, 0)) == ("a", None)


def test_a_row_may_name_its_light_by_a_letter(tmp_path):
    (tmp_path / "rows.tsv").write_text("page\tlight\tbefore\tafter\tlooked\nlistener-1\tqD\tp\t-\ta person\nlistener-1\t5A\t4\t6\ta person\n")
    assert typed.seen_rows(tmp_path / "rows.tsv") == {"listener-1": {"q-down": ("p", None), "5-across": (4, 6)}}


def test_a_settled_line_names_lights_by_letters():
    named = settled_grid.named_by_letter(["...", "...", "..."], {(0, 0): "A a", (0, 1): "b", (0, 2): "c", (1, 0): "B"}, {(2, 0, "across")})
    assert sorted(named) == ["1-across", "1-down", "2-down", "3-down", "4-across", "r3c1-across"], json.dumps(sorted(named))
    assert settled_grid.named_by_letter(["...", "...", "..."], {(0, 0): "A a", (0, 1): "b", (0, 2): "c", (1, 0): "B"}) is None


def test_curly_brackets_the_page_prints(tmp_path, monkeypatch):
    def lines(clue):
        return clue_lines({**SUMS, ("E", "across"): clue})
    result, p = filed(tmp_path, monkeypatch, txt=lines("= {(d + 1)/2}² + B"))
    e = next(e for e in p["entries"] if e["label"] == "E")
    assert passes(result) and e["clue"] == {"text": "= {(d + 1)/2}² + B", "asPrinted": ["{(d", "1)/2}²"]}, (result, e)
    for bad in ("= {(d + 1)/2² + B", "= {(d + {?})/2}² + B", "= {d?}² + B"):
        assert "differ on 1" in filed(tmp_path, monkeypatch, txt=lines(bad))[0], bad
    for other in ("= (d + 1)/2² + B", "= {(d + 1)}/2² + B"):
        assert "differ on 1" in filed(tmp_path, monkeypatch, {"txt": lines(other)}, txt=lines("= {(d + 1)/2}² + B"))[0], other
    # with no word that they are the page's, they are a blog's marks
    flags = []
    del e["clue"]["asPrinted"]
    puzzle_integrity.check_puzzle(p, puzzle_integrity.newest_today(), flags)
    assert any("brace markup" in why for *_, why in flags), flags


def test_what_is_unread():
    assert not typed.unread("Here {a + b} is one") and not typed.unread("{a {b} c}", ["{a {b}  c}"])
    assert all(map(typed.unread, ("w{?}rd", "{word?}", "a { b", "a} b", "{}", "{a {?} b}")))
    assert typed.unread("Here {a} is one", ["Here a is one"]) and not typed.unread("Here a is one", ["Here {a} is one"])


def test_a_settled_line_names_the_lights_a_reader_slipped_on(tmp_path):
    for name, letters in (("opus", "P 0 0\no 0 0\n"), ("sonnet", "p 0 0\no 0 0\n")):    # two small letters in one square
        (tmp_path / name).mkdir()
        (tmp_path / name / "x.txt").write_text("", encoding="utf-8")
        (tmp_path / name / "x.numbers").write_text(letters, encoding="utf-8")
    folders = [tmp_path / "opus", tmp_path / "sonnet"]
    assert not lettered_pages.is_lettered(folders, "x", None)
    assert lettered_pages.is_lettered(folders, "x", None, {(0, 0): "P o"})
    assert not lettered_pages.is_lettered(folders, "x", None, {(0, 0): 1})
    (folders[1] / "x.txt").write_text("A [1] A clue (4)\n", encoding="utf-8")
    assert not lettered_pages.is_lettered(folders, "x", None, {(0, 0): "P o"})


def test_letters_a_preamble_writes_joined():
    joined = lettered_pages.joined_letters
    assert joined("the lights FE and BD are unclued", set("ABDEF")) == set("BDEF")
    assert joined("the lights FE and BD are unclued", {"B", "D", "FE", "F", "E"}) == set("BD")
    assert not joined("a UK setter; it's OK; THE END", set("ABDEFK"))


def test_a_sum_uses_a_letter_with_a_figure_under_it():
    said = lettered_pages.cited_names(["(B, g\u2081), (l, ke\u2081)."], "")
    assert {"g\u2081", "e\u2081", "B", "k"} <= said


def test_a_light_of_one_square_on_a_page_of_loose_lines_is_not_missing_a_clue(tmp_path, monkeypatch):
    folder = tmp_path / "lines"
    folder.mkdir()
    lines = settled(tmp_path, WALLED, LETTERS, [list(ALONE)])
    loose = "".join(f"= [{k}] {name} + {name}.\n" for k, name in enumerate(LETTERS.values(), 1))
    result, p = _listener_page.filed(folder, monkeypatch, {"grid": "\n".join(WALLED) + "\n", "numbers": number_lines(LETTERS), "txt": "", "loose": loose,
                                                           "note.txt": "preamble: Each line is the sum of two lights.\n"}, settled=lines)
    assert passes(result) and faults(written(p)) == [], (result, p and faults(written(p)))
    assert [e["clue"] for e in p["entries"] if e["length"] == 1] == [{"lines": []}] * 2


def test_a_letter_that_names_a_light_is_no_stray_in_a_number_puzzle():
    lit = typed_forms.lettered_lights(ROWS, ONE_RUN)

    def why(clue, **marks):
        puzzle = page(ONE_RUN, {k: clue if k[0] == "f" else "The sum of two others" for k in lit}, preamble=None)[0]
        return typed.unwhole(fgl.fa, {**puzzle, **marks})
    for clue in ("b reversed", "The sum of h, d, and g", "Twice √(g reversed)"):
        assert why(clue, numeric=True) is None, (clue, why(clue, numeric=True))
        assert "a word no list knows" in why(clue), clue  # in a puzzle of words a letter alone is a slip of the reading
    for clue in ("x reversed", "The sum of h, x, and g", "Twice √(x reversed)"):  # no light goes by x
        assert "a word no list knows" in why(clue, numeric=True), clue


if __name__ == "__main__":
    _calls.run(globals())
