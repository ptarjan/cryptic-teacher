"""A second, empty grid beside the numbered one (`annex`, tools/annex.py): a made-up page filed from two readers' typing, held to its
rules, solved, and told to a solver."""
import _listener_page  # before any tool: it sets the media folder

import copy

import _calls
import annex
import apply_solution
import file_typed_pages as typed
import groups
import puzzle_integrity
import puzzle_tags
import reconstruct_grid
import solve_packet
import typed_dry_run

GRID = "..r...\n....b.\n......\n.b....\n......\n..r...\n"
WORDS = "river stone cloud paper light table music bread glass horse train plant world night heart dream".split()
LIGHTS = reconstruct_grid.lights_from_grid(GRID.split())  # each has its clue, the two of two squares as well: the grid numbers them
CLUES = "".join(f"{way[0].upper()} {n} The {word} by the old road ({size})\n"
                for (n, way, size), word in sorted(zip(LIGHTS, WORDS), key=lambda k: (k[0][1], k[0][0])))
NOTE = "title: Made up\npreamble: The six annex words are for the solver to find.\n"
ANNEX = "name: Annex words\nbeside: right 0\n" + "....\n" * 6
ANIMALS = ("LAMB", "OXEN", "GOAT", "MULE", "BEAR", "LION")


def filed(folder, patch, said=ANNEX, **more):
    return _listener_page.filed(folder, patch, {"txt": CLUES, "grid": GRID, "note.txt": NOTE, "annex": said}, **more)


def faults(puzzle):
    flags = []
    for check in (puzzle_integrity.check_paths, puzzle_integrity.check_numbering, puzzle_integrity.check_grid, puzzle_integrity.check_extra_cells):
        check(puzzle, flags)
    return [why for *_, why in flags]


def solved(puzzle):
    """The fill of a solved grid, the annex's words with it."""
    rows = ["ABCDEF", "GHIJKL", "MNOPQR", "STUVWX", "YZABCD", "EFGHIJ"]
    return {groups.entry_id(e): "".join(rows[y][x] for x, y in groups.cells(e)) for e in puzzle["entries"]} | {
        f"{k}-unclued": word for k, word in enumerate(ANIMALS, 1)}


def test_the_numbered_grid_is_as_it_would_be_alone(tmp_path, monkeypatch):
    result, p = filed(tmp_path, monkeypatch)
    alone = filed(tmp_path, monkeypatch, None)[1]
    assert result.startswith("passes on Actions") and faults(p) == [], (result, faults(p))
    assert p["annex"] == {"name": "Annex words", "x": 7, "y": 0, "cols": 4, "rows": 6} and "annex" not in alone
    assert p["entries"] == alone["entries"] and p["dimensions"] == {"cols": 11, "rows": 6}
    assert p["blank"] == ["......o...."] * 6 and p["bars"] == [row + "....." for row in alone["bars"]]
    assert [u["note"] for u in p["unclued"]] == [f"Annex words, row {k}" for k in range(1, 7)]
    assert apply_solution.check_geometry(p) == [] and typed.blank_line(p) is None
    assert reconstruct_grid.light_cells(reconstruct_grid.grid_of(p)) == reconstruct_grid.light_cells(reconstruct_grid.grid_of(alone))
    assert {"unclued", "barred"} <= set(puzzle_tags.tags(p))


def test_where_it_stands(tmp_path, monkeypatch):
    for said, at, size, first in (
            (ANNEX.replace("right", "left"), (0, 0), (11, 6), {"x": 5, "y": 0}), (ANNEX.replace("right 0", "right 2"), (7, 2), (11, 8), {"x": 0, "y": 0}),
            ("beside: below 1\n....\n..##\n", (1, 7), (6, 9), {"x": 0, "y": 0}), ("beside: right 0\n...#\n....\n##..\n", (7, 0), (11, 6), {"x": 0, "y": 0})):
        result, p = filed(tmp_path, monkeypatch, said)
        assert result.startswith("passes") and faults(p) == [], (said, result, p and faults(p))
        assert (p["annex"]["x"], p["annex"]["y"]) == at and (p["dimensions"]["cols"], p["dimensions"]["rows"]) == size
        assert p["entries"][0]["position"] == first and typed.blank_line(p) is None and apply_solution.check_geometry(p) == []
    assert p["annex"]["name"] == "Annex" and [len(u["cells"]) for u in p["unclued"]] == [3, 4, 2]


def test_what_the_filer_holds(tmp_path, monkeypatch):
    for how, needle in (({"second": {"annex": None}}, "a reader typed no .annex"), ({"second": {"annex": ANNEX + "....\n"}}, "type the .annex alike"),
                        ({"said": "....\n"}, "where the grid stands"), ({"said": "beside: right 0\n.#..\n"}, "not one run of squares"),
                        ({"said": "beside: right 0\n....\n...\n"}, "of one length"), ({"said": "beside: right 0\nabc\n"}, "no line of an .annex file")):
        result, _ = filed(tmp_path, monkeypatch, **how)
        assert result.startswith("held") and needle in result, (needle, result)
    assert "edgeLabels" in annex.laid({"edgeLabels": {}}, annex.read(ANNEX)[0])[1]


def test_the_checks_refuse_a_wrong_annex(tmp_path, monkeypatch):
    good = filed(tmp_path, monkeypatch)[1]
    for mutate, needle in ((lambda p: p["annex"].update(cols=3), "an unclued light each"), (lambda p: p["unclued"].pop(), "an unclued light each"),
                           (lambda p: p["unclued"].reverse(), "in order"), (lambda p: p.pop("blank"), "not white paper"),
                           (lambda p: p["annex"].update(cols=9), "not in the grid"), (lambda p: p["annex"].update(x=5), "a numbered light runs in it"),
                           (lambda p: p["bars"].__setitem__(0, "..r....r..."), "a number or a bar"), (lambda p: p.update(numberedParts=[]), "goes with no numberedParts")):
        bad = copy.deepcopy(good)
        mutate(bad)
        assert any(needle in why for why in annex.faults(bad)), (needle, annex.faults(bad))
    assert annex.faults({"entries": []}) == [] and annex.beyond({"entries": []}, "x") == set()


def test_a_fill_answers_its_rows(tmp_path, monkeypatch):
    p = filed(tmp_path, monkeypatch)[1]
    fill = solved(p)
    cells, _, problems = apply_solution.check_fill(p, fill)
    assert problems == [] and apply_solution.check_unclued(p, fill, cells) == []
    assert "the light has 4" in apply_solution.check_unclued(p, {**fill, "2-unclued": "OX"}, cells)[0]
    for e in p["entries"]:
        e["solution"] = fill[groups.entry_id(e)]
    for uid, light in groups.unclued(p):
        light["solution"] = fill[uid]
    assert faults(p) == []


def test_the_packet_asks_for_its_words(tmp_path, monkeypatch):
    packet = solve_packet.packet(filed(tmp_path, monkeypatch)[1])
    assert "A SECOND GRID, 'Annex words'" in packet and "1-unclued for the first row to 6-unclued for the last" in packet
    assert "UNCLUED LIGHTS" not in packet and "  6-unclued (4) Annex words, row 6" in packet


def test_the_dry_run_takes_the_typing():
    assert typed_dry_run.form_of("listener-9001.annex") == ("listener-9001", ".annex") and typed_dry_run.text_faults(ANNEX.encode(), ".annex") is None


if __name__ == "__main__":
    _calls.run(globals())
