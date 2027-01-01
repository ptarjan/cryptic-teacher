"""Two empty grids about a drawn one (`annex` as a list, tools/annex.py), and the letters before a clue that say its kind (`typeMark`)."""
import _listener_page  # before any tool: it sets the media folder

import copy

import _calls
import annex
import puzzle_integrity
import reconstruct_grid
import solve_packet

ROWS = ["......", "......", "..##..", "..##..", "......", "......"]
LIGHTS = sorted(reconstruct_grid.light_cells(ROWS).items(), key=lambda item: (item[0][1], item[0][0]))
NUMBERS = "".join(f"{n} {y} {x}\n" for n, y, x in sorted({(n, *cells[0]) for (n, _), cells in LIGHTS}))
CLUES = "".join(f"{way[0].upper()} {n} <{('DLM', 'PD')[n % 2]}> The old road by clue {n}{way[0]} ({len(cells)})\n" for (n, way), cells in LIGHTS)
NOTE = "title: Made up\npreamble: Clues are DLM (a definition and a letter mixture) or PD (a printer's devilry). The letters left out go beneath.\n"
ABOUT = "name: Author\nbeside: above 1\n....\nname: Letters left out\nbeside: below 0\n.......\n"
DOT = {"circle": [3, 3, 0.7], "fill": "paper"}      # on the four black squares


def filed(folder, patch, about=ABOUT, clues=CLUES, art=(DOT,), **more):
    return _listener_page.filed(folder, patch, {"txt": clues, "grid": "\n".join(ROWS) + "\n", "numbers": NUMBERS, "note.txt": NOTE, "annex": about},
                                shapes={"drawn": list(art)}, **more)


def test_one_above_and_one_beneath_a_drawn_grid(tmp_path, monkeypatch):
    result, p = filed(tmp_path, monkeypatch)
    assert result.startswith("passes on Actions"), result
    assert p["annex"] == [{"name": "Author", "x": 1, "y": 0, "cols": 4, "rows": 1}, {"name": "Letters left out", "x": 0, "y": 9, "cols": 7, "rows": 1}]
    assert p["dimensions"] == {"cols": 7, "rows": 10} and p["entries"][0]["position"] == {"x": 0, "y": 2}
    assert p["drawn"] == [{"shapes": [DOT], "at": [0, 2]}] and [u["note"] for u in p["unclued"]] == ["Author, row 1", "Letters left out, row 1"]
    flags = []
    puzzle_integrity.check_puzzle(p, puzzle_integrity.newest_today(), flags)
    assert [why for kind, _, why in flags if kind != "PROV"] == [], flags
    assert sum(line.startswith("A SECOND GRID") for line in solve_packet.unclued_lines(p)) == 2
    for change, needle in ((lambda b: b["annex"][1].update(name="Author"), "one name"), (lambda b: b["annex"][1].update(b["annex"][0], name="x"), "share a square"),
                           (lambda b: b["drawn"].append({"circle": [2, 0.5, 0.3]}), "reaches 'Author'"), (lambda b: b["unclued"].pop(), "an unclued light each")):
        bad = copy.deepcopy(p)
        change(bad)
        assert any(needle in why for why in annex.faults(bad)), (needle, annex.faults(bad))


def test_what_the_filer_holds(tmp_path, monkeypatch):
    for how in ({"about": ABOUT.replace("Letters left out", "Author")}, {"about": "name: a\nbeside: below 0\n...\nname: b\nbeside: below 2\n...\n"},
                {"about": "name: a\nbeside: below 0\n...\nname: b\nbeside: below 3\n...\n"}, {"art": (DOT, {"circle": [2, -1.5, 0.4]})},
                {"second": {"annex": ABOUT.replace("....\n", "...\n", 1)}}):
        assert filed(tmp_path, monkeypatch, **how)[0].startswith("held"), how


def test_one_that_runs_out_beyond_both_sides(tmp_path, monkeypatch):
    result, p = filed(tmp_path, monkeypatch, about="name: Letters left out\nbeside: below -2\n...........\n")
    assert result.startswith("passes on Actions"), result
    assert p["annex"] == {"name": "Letters left out", "x": 0, "y": 7, "cols": 11, "rows": 1}
    assert p["dimensions"] == {"cols": 11, "rows": 8} and p["entries"][0]["position"] == {"x": 2, "y": 0}
    assert p["drawn"] == [{"shapes": [DOT], "at": [2, 0]}]


def test_the_kind_of_a_clue(tmp_path, monkeypatch):
    p = filed(tmp_path, monkeypatch)[1]
    assert {e["clue"]["typeMark"] for e in p["entries"]} == {"DLM", "PD"} and p["entries"][0]["clue"]["text"] == "The old road by clue 1a"
    for clues, needle in ((CLUES.replace("DLM", "XY"), "does not name"), (CLUES.replace("<PD> ", "", 1), "no typeMark")):
        assert needle in filed(tmp_path, monkeypatch, clues=clues)[0]
    assert "typeMark of 1-across alike" in filed(tmp_path, monkeypatch, second={"txt": CLUES.replace("<PD>", "<DLM>", 1)})[0]


if __name__ == "__main__":
    _calls.run(globals())
