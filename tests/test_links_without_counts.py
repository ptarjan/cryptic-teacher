"""Links on a page that prints no count of letters: a light that ends two answers, and one with a clue of its own that ends another."""
import _listener_page  # before any tool: it sets the media folder

import _calls
import file_held_copies as held
import puzzle_integrity
import reconstruct_grid

OPEN = ["......"] * 6
LIGHTS = reconstruct_grid.light_cells(OPEN)
TWO = {"1-across": "(1, 8, 3) The river by the mill", "7-across": "(7, 3) The stone by the hall", "8-across": "See 1.", "3-down": "See 1."}
HEADS = {"1-across": "(1) and (7) The stone by the hall", "7-across": "(7, 8, 3) (two words). The river by the mill", "8-across": "See (7)", "3-down": "See (7)"}


def filed(folder, patch, own, last=""):
    text = "".join(f"{way[0].upper()} {n} {said}\n" for n, way in sorted(LIGHTS, key=lambda k: (k[1], k[0]))
                   if (said := own.get(f"{n}-{way}", f"The old road by clue {n}{way[0]}{last}")))
    numbers = "".join(f"{n} {y} {x}\n" for n, y, x in sorted({(n, *cells[0]) for (n, _), cells in LIGHTS.items()}))
    result, p = _listener_page.filed(folder, patch, {"txt": text, "grid": "\n".join(OPEN) + "\n", "numbers": numbers, "note.txt": "title: Made up\n"})
    if p:
        flags = []
        puzzle_integrity.check_puzzle(p, puzzle_integrity.newest_today(), flags)
        assert [why for kind, _, why in flags if kind != "PROV"] == [], flags
    return result, p and {f"{e['number']}-{e['direction']}": e for e in p["entries"]}


def test_a_light_that_two_labels_end_in(tmp_path, monkeypatch):
    for tail in ("See 1.", "See 7.", "See 1 and 7.", None):
        result, e = filed(tmp_path, monkeypatch, {**TWO, "3-down": tail})
        assert result.startswith("passes on Actions"), (tail, result)
        assert e["1-across"]["group"] == ["1-across", "8-across", "3-down"] and e["7-across"]["group"] == ["7-across", "3-down"]
        assert (e["1-across"]["label"], e["7-across"]["label"]) == ("1, 8, 3", "7, 3")
    # a label of no light of the grid, one that begins with another's number, a tail with words of its own, a page with counts
    for own, last in (({"7-across": "(7, 33) The stone by the hall"}, ""), ({"7-across": "(9, 3) The stone by the hall"}, ""),
                      ({"3-down": "See 9."}, ""), ({}, " (6)")):
        assert filed(tmp_path, monkeypatch, {**TWO, **own}, last)[0].startswith("held"), (own, last)


def test_a_light_that_heads_a_link_and_ends_another(tmp_path, monkeypatch):
    for label in ("(1) and (7)", "(1, 7)"):
        result, e = filed(tmp_path, monkeypatch, {**HEADS, "1-across": f"{label} The stone by the hall"})
        assert result.startswith("passes on Actions"), (label, result)
        assert e["1-across"]["group"] == ["1-across", "7-across"] and e["1-across"]["selfClued"] == ["7-across"]
        assert e["7-across"]["group"] == ["7-across", "8-across", "3-down"] and e["7-across"]["clue"]["text"].startswith("(two words). The river")
    assert filed(tmp_path, monkeypatch, {**HEADS, "1-across": "(2) and (7) The stone by the hall"})[0].startswith("held")


def test_a_bracketed_number_is_no_count(tmp_path):
    (tmp_path / "a.txt").write_text("A 1 See (7)\nA 2 (2) and (9) A road\nA 3 See the road (7)\n")
    assert held.typed_clues([tmp_path / "a.txt"])[0] == {"1-across": ("See (7)", None), "2-across": ("(2, 9) A road", None), "3-across": ("See the road", "7")}


if __name__ == "__main__":
    _calls.run(globals())
