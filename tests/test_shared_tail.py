"""Two linked answers that end in one light whose own line points at one leader alone: taken where each leader's clue prints its
link, and refused where one does not."""
import _listener_page  # before any tool: it sets the media folder

import copy

import _calls
import file_typed_pages as typed
import puzzle_integrity
import reconstruct_grid

OPEN = ["......"] * 6
LIGHTS = reconstruct_grid.light_cells(OPEN)
CELLS = {f"{n}-{way}": len(cells) for (n, way), cells in LIGHTS.items()}


def filed(folder, patch, tail="See 1A."):
    own = {"1-across": "(1A, 3D) The river by the mill (12)", "7-across": "(7A-3D) The stone by the hall (12)", "3-down": tail}
    text = "".join(f"{light.split('-')[1][0].upper()} {light.split('-')[0]} {own.get(light, f'The old road by clue {light[0]} ({size})')}\n"
                   for light, size in sorted(CELLS.items()))
    numbers = "".join(f"{n} {y} {x}\n" for n, y, x in sorted({(n, *cells[0]) for (n, _), cells in LIGHTS.items()}))
    return _listener_page.filed(folder, patch, {"txt": text, "grid": "\n".join(OPEN) + "\n", "numbers": numbers, "note.txt": "title: Made up\n"})


def faults(puzzle):
    flags = []
    puzzle_integrity.check_puzzle(puzzle, puzzle_integrity.newest_today(), flags)
    return [why for kind, _, why in flags if kind != "PROV"]


def test_two_printed_links_may_share_their_last_light(tmp_path, monkeypatch):
    result, p = filed(tmp_path, monkeypatch)
    assert result.startswith("passes on Actions") and faults(p) == [], (result, p and faults(p))
    assert {e["label"]: e["group"] for e in p["entries"] if e.get("group")} == {"1A, 3D": ["1-across", "3-down"], "7A-3D": ["7-across", "3-down"]}
    for label in (None, "7A-4D", "7A-3A"):
        bad = copy.deepcopy(p)
        head = next(e for e in bad["entries"] if e.get("label") == "7A-3D")
        head.update(label=label) if label else head.pop("label")
        assert any("names one leader" in why for why in faults(bad)), (label, faults(bad))
    assert "two links take one light" in filed(tmp_path, monkeypatch, "See 9A.")[0]


def test_a_link_that_is_not_printed_shares_nothing():
    groups = {"1-across": ["1-across", "3-down"], "7-across": ["7-across", "3-down"]}
    clues = {"1-across": ("(1A, 3D) River", "12"), "7-across": ("(7A-3D) Stone", "12"), "3-down": ("See 1A.", None)}
    said = typed.shared_by_print(groups, clues, CELLS)
    assert said == {"1-across": "1A, 3D", "7-across": "7A-3D"} and typed.overlinked(groups, clues, printed=said) == []
    for more in ({"7-across": ("Stone", "12")}, {"7-across": ("(7A, 4D) Stone", "12")}, {"3-down": ("See 9A.", None)}, {"3-down": ("Mill", "6")}):
        said = typed.shared_by_print(groups, {**clues, **more}, CELLS)
        assert said == {} and typed.overlinked(groups, {**clues, **more}, printed=said) == ["3-down"], more


def test_a_light_marked_r_or_with_no_line_ends_two_printed_links():
    groups = {"1-across": ["1-across", "3-down"], "7-across": ["7-across", "3-down"]}
    cells = {"1-across": 6, "7-across": 6, "3-down": 6}
    marked = {"1-across": ("(1-3R) River", "12"), "7-across": ("(7-3R) Stone", "12"), "3-down": ("R. See 1.", None)}
    assert typed.shared_by_print(groups, marked, cells) == {"1-across": "1-3R", "7-across": "7-3R"}
    for more in ({"3-down": ("R. See 9.", None)}, {"3-down": ("R. Mill", None)}, {"7-across": ("(7-3R) Stone", "11")}, {"7-across": ("Stone", "12")}):
        assert typed.shared_by_print(groups, {**marked, **more}, cells) == {}, more
    silent = {"1-across": ("(1-3) River", "12"), "7-across": ("(7-3) Stone", "12")}
    assert typed.shared_by_print(groups, silent, cells) == {"1-across": "1-3", "7-across": "7-3"}
    for more in ({"7-across": ("(7-3) Stone", "11")}, {"7-across": ("(7-3) Stone", None)}, {"7-across": ("Stone", "12")}):
        assert typed.shared_by_print(groups, {**silent, **more}, cells) == {}, more


def test_an_unprinted_line_names_neither_of_two_answers():
    clues = {"1-across": ("(1-3) River", "12"), "7-across": ("(7-3) Stone", "12"), "9-across": ("(9-5) Mill", "12")}
    cells = {f"{n}-across": 6 for n in (1, 3, 5, 7, 9)}
    laid = typed.listener_reading({"clues": {}}, clues, (), cells)["clues"]
    assert laid["3-across"] == {"text": "", "noCluePrinted": True} and laid["5-across"]["text"] == "See 9", laid


def test_the_page_line_of_a_shared_light_may_carry_its_r():
    import puzzle_io
    light = lambda n, way, text, **more: {"number": n, "direction": way, "clue": {"text": text}, **more}
    heads = [light(1, "across", "River", label="1-3R"), light(7, "across", "(7-3R) Stone")]
    assert puzzle_io.links_printed(light(3, "down", "R. See 1."), heads)
    assert not puzzle_io.links_printed(light(3, "down", "R. See 9."), heads)
    assert not puzzle_io.links_printed(light(3, "down", "R. See 1."), [heads[0], light(7, "across", "Stone")])


if __name__ == "__main__":
    _calls.run(globals())
