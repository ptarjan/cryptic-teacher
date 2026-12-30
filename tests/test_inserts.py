"""An Alphabetical Inserts page (`inserts`, tools/inserts.py): a made-up page on the shape of one, filed from two readers' typing and
held to the lights its letters, marks, bars and preamble make."""
import _calls
import _listener_page  # before any tool: it sets the media folder

import copy

import file_typed_pages as typed
import inserts
import puzzle_integrity
import puzzle_tags

GRID = ("#####.......#####\n#####..b..b.#####\n#####.b.....#####\n#####.......#####\n....r......r.....\n....r.b....r.....\n....r..b..br.....\n"
        "....r......r.....\n....r......r.....\n....r.b....r.....\n#####.......#####\n#####.....b.#####\n#####.b.....#####\n#####.......#####\n")
ROWS = GRID.split()
NUMBERS = "41 4 0\n42 4 1\n43 0 5\n44 3 6\n45 6 6\n46 10 6\n47 2 7\n48 2 10\n49 7 10\n50 0 11\n51 4 15\n52 4 16\n"
LETTERS = {**{(y, 8): c for y, c in enumerate("ABCDEFGHIJKLMN")}, **{(y + 4, 3): c for y, c in enumerate("OPQRST")},
           **{(y + 4, 13): c for y, c in enumerate("UVWXYZ")}}
PRINTED = [{"x": x, "y": y, "letter": c} for (y, x), c in sorted(LETTERS.items())]
MARKS = {(4, 7): "X", (5, 7): "X"}
PREAMBLE = ("The alphabet has already been inserted in the puzzle, which has fourteen of seven letters and twelve of five letters. All across "
            "lights except the Q word run from left to right. The short words run from left to right except for the two marked X.")
SIZES = {41: 6, 42: 6, 43: 14, 44: 3, 45: 4, 46: 3, 47: 5, 48: 5, 49: 5, 50: 14, 51: 6, 52: 6}
DOWNS = [f"D {n} " + ("(42U) " if n == 42 else "") + f"The {word} by the old road ({SIZES[n]})"
         for n, word in zip(SIZES, "river stone cloud paper light table music bread glass horse train plant".split())]
LISTS = (["# Three-letter words:"] + [f"- [{n}] A long thing (7)—thing number {n} = {n + 9}" for n in range(1, 29)]
         + ["# Four-letter words:"] + [f"- [{n}] A long thing (8)—thing number {n} = {n + 9}" for n in range(29, 41)])


def filed(folder, patch, printed=PRINTED, marks=MARKS, preamble=PREAMBLE, downs=DOWNS, lists=LISTS):
    patch.setattr(typed, "seen_marks", lambda *a: {_listener_page.PID: [{y * 17 + x + 1: {"text": t} for (y, x), t in marks.items()}] * 2} if marks else {})
    return _listener_page.filed(folder, patch, {"txt": "\n".join(downs) + "\n", "grid": GRID, "numbers": NUMBERS, "loose": "\n".join(lists) + "\n",
                                                "note.txt": f"title: Made up\npreamble: {preamble}\n"}, shapes={"printed": printed, "blank": typed.outside(ROWS)})


def test_the_page_files_with_every_light_worked_out(tmp_path, monkeypatch):
    result, p = filed(tmp_path, monkeypatch)
    assert result.startswith("passes on Actions"), result
    flags = []
    for check in (puzzle_integrity.check_paths, puzzle_integrity.check_numbering, puzzle_integrity.check_grid, puzzle_integrity.check_extra_cells):
        check(p, flags)
    assert not flags, flags
    assert p["inserts"] is True and "inserts" in puzzle_tags.KEY_TAGS["puzzle"]
    words = [e for e in p["entries"] if e.get("unnumbered")]
    assert sorted(e["length"] for e in words) == [3] * 28 + [4] * 12 and words[0]["number"] == 53
    q = p["unclued"][16]["cells"]
    assert len(p["unclued"]) == 26 and q == [{"x": x, "y": 6} for x in range(4, -1, -1)]
    assert [e["cells"][0] for e in words if "cells" in e] == [{"x": 7, "y": 4}, {"x": 7, "y": 5}]
    up = next(e for e in p["entries"] if e["number"] == 42)
    assert up["label"] == "42U" and up["position"] == {"x": 1, "y": 9} and not up["clue"]["text"].startswith("(")
    for wrong in (lambda p: p["unclued"][16]["cells"].reverse(), lambda p: p["entries"][0].update(length=4),
                  lambda p: p["offGrid"].pop(), lambda p: p.update(inserts="yes"), lambda p: p["marked"].pop()):
        bad = copy.deepcopy(p)
        wrong(bad)
        assert inserts.faults(bad, ROWS), "a page that is not what its letters make passes"


def test_what_the_page_does_not_say_holds_it(tmp_path, monkeypatch):
    twice = [*PRINTED[:-1], {**PRINTED[-1], "letter": "A"}]
    for why, said in (("not the alphabet", {"printed": twice}),
                      ("does not say which across lights", {"preamble": PREAMBLE.replace("the Q word", "one")}),
                      ("does not say which way the short words", {"marks": {}, "preamble": PREAMBLE.replace("marked X", "said")}),
                      ("not the last square", {"marks": {(4, 6): "X", (5, 7): "X"}}),
                      ("where the preamble has", {"preamble": PREAMBLE.replace("fourteen", "thirteen")}),
                      ("clue lines for", {"lists": [*LISTS[:28], *LISTS[29:]]}),
                      ("no title", {"lists": LISTS[1:29]}),
                      ("not each a down light's", {"downs": DOWNS[1:]})):
        result, p = filed(tmp_path, monkeypatch, **said)
        assert p is None and why in result, (why, result)


def test_a_column_only_unclued_lights_cross_is_no_empty_one(tmp_path, monkeypatch):
    _, p = filed(tmp_path, monkeypatch)
    assert typed.blank_line(p) is None and "column 4" in typed.blank_line({**p, "unclued": []})


def test_a_clue_for_two_lights_is_as_long_as_both():
    assert inserts.NAMED.match("(57-56) Kit")[1] == "57-56" and inserts.NAMED.match("(54 (R)) No")[1] == "54 (R)"
    assert not inserts.NAMED.match("(Donne) said") and not inserts.NAMED.match("(1984) said")


if __name__ == "__main__":
    _calls.run(globals())
