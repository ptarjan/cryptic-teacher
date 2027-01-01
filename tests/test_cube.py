"""A grid in parts that is a cube (`solid`, tools/cube.py): made-up layers with lights through them, filed from two readers' typing,
checked, solved and told to a solver; and made-up nets of six faces."""
import _path  # puts tools/ on sys.path

import copy
import itertools
import json
import os
import tempfile

HOME = tempfile.TemporaryDirectory()  # stands in for the media disk, before downloads reads where it is
os.environ["CT_DOWNLOADS"] = HOME.name + "/cryptic-setter-data"
os.environ["CT_DESKTOP_MEDIA_COPY"] = ""

import _calls
import apply_solution
import cube
import file_archive_org_puzzles as fa
import file_gale_listener as fgl
import file_held_copies as held
import file_typed_pages as typed
import gale_listener as gl
import grid_parts
import grids_apart
import groups
import page_puzzle
import puzzle_integrity
import puzzle_paths
import puzzle_schema
import puzzle_tags
import reconstruct_grid
import ring_lights
import solve_packet
import typed_dry_run
import typed_forms

PID = "listener-9001"
GRID = "...#...#...\n" * 3
#: Nine squares of the front layer start a through light, so each has a number; the other two layers print five each.
AT = {(j, i): 3 * j + i + 1 for j in range(3) for i in range(3)} | {
    (j, 4 * z + i): 5 * z + k for z in (1, 2) for k, (j, i) in enumerate(((0, 0), (0, 1), (0, 2), (1, 0), (2, 0)), 5)}
LISTS = {"A": (1, 4, 7, 10, 13, 14, 15, 18, 19), "D": (1, 2, 3, 10, 11, 12, 15, 16, 17), "T": tuple(range(1, 10))}
WORDS = ("river stone cloud paper light table music bread glass horse train plant world night heart dream sugar water field house "
         "queen earth chair spoon tiger lemon piano").split()
PARTS = "part 0 0 3 3 Top\npart 4 0 3 3 Middle\npart 8 0 3 3 Bottom\npaper white\nsolid layers\n"
CLUES = {(way, n): f"The {word} by the old road (3)" for word, (way, n) in zip(WORDS, ((way, n) for way, ns in LISTS.items() for n in ns))}


def lines(clues=None, heads=("# ACROSS", "# DOWN", "# THROUGH")):
    clues = CLUES if clues is None else clues
    return "".join((f"{head}\n" if head else "") + "".join(f"{w} {n} {text}\n" for (w, n), text in clues.items() if w == way)
                   for way, head in zip("ADT", heads))


def filed(folder, patch, txt=None, parts=PARTS, grid=GRID, at=AT, preamble="The squares are the layers of a cube.", look=None, loose=None, shapes=None):
    """(the filer's word, the puzzle or None) of a page that two readers type so; `look` the clues a closer look read, `loose`
    their .loose and `shapes` the attributes two rows give of it."""
    folder = folder / str(len(list(folder.iterdir())))
    (folder / "store").mkdir(parents=True)
    patch.setattr(gl, "STORE", folder / "store")
    reading = {"id": PID, "number": 9001, "series": "listener", "date": "2026-12-24", "name": "Listener crossword No 9,001: Made up", "clues": {},
               "source": {"publisher": "The Listener", "retrievedFrom": "gale", "file": "", "url": "https://go.gale.com/ps/i.do?id=x"}}
    (gl.STORE / f"{PID}.json").write_text(json.dumps(reading))
    (gl.STORE / gl.LEDGER).write_text(json.dumps({"sha": "a", "file": "a.pdf", "number": 9001, "why": None}) + "\n")
    patch.setattr(typed, "seen_shapes", lambda *a: {PID: {k: [v, v] for k, v in (shapes or {}).items()}})
    files = {**({"loose": loose} if loose else {}), "txt": lines() if txt is None else txt, "grid": grid, "parts": parts, "note.txt": f"title: Made up\npreamble: {preamble}\n",
             "numbers": "".join(f"{n} {y} {x}\n" for (y, x), n in at.items())}
    for reader in ("one", "two"):
        (folder / "typed" / reader).mkdir(parents=True)
        for end, text in files.items():
            (folder / "typed" / reader / f"{PID}.{end}").write_text(text, encoding="utf-8")
    (folder / "repo" / "puzzles" / "listener").mkdir(parents=True)
    patch.setattr(fa, "ROOT", folder / "repo")
    patch.setattr(puzzle_paths, "PUZZLE_DIR", folder / "repo" / "puzzles")  # else its date and clues are held to every filed puzzle's
    patch.setattr(held, "filed_ids", lambda *a, **k: set())
    patch.setattr(grids_apart, "page_grids", lambda path, sha: [])
    assert typed_dry_run.faults_of(folder / "typed") == []      # what home may send to be tried on Actions
    (folder / "away.json").write_text(json.dumps({PID: ["the picture"]}))
    more = []
    if look:
        (folder / "looks" / "near").mkdir(parents=True)
        (folder / "looks" / "near" / f"{PID}.txt").write_text(look)
        more = ["--looks", str(folder / "looks")]
    typed.main([*more, "--readings", str(folder / "typed"), "--out", str(folder / "out"), "--away", str(folder / "away.json"), "--show", str(folder / "show")])
    shown = list((folder / "show").glob("*.json")) if (folder / "show").exists() else []
    return json.loads((folder / "out").read_text())["result"], json.loads(shown[0].read_text()) if shown else None


def named(puzzle):
    return {e.get("label") or f"{e['number']} {e['direction']}": e for e in puzzle["entries"]}


def test_a_page_of_layers_is_filed_with_its_three_lists(tmp_path, monkeypatch):
    result, p = filed(tmp_path, monkeypatch)
    assert result.startswith("passes on Actions"), result
    assert p["solid"] == "layers" and p["lightPaths"] == "line" and puzzle_integrity.parts_faults(p) == []
    assert [g["heading"] for g in p["clueGroups"]] == ["ACROSS", "DOWN", "THROUGH"] and len(p["entries"]) == 27
    assert p["clueGroups"][2]["lights"][:2] == ["20-down", "21-down"]
    through = named(p)["2 Through"]
    assert through["number"] == 21 and through["cells"] == [{"x": x, "y": 0} for x in (1, 5, 9)] and "cells" not in named(p)["2 down"]
    assert through["clue"]["text"].startswith("The " + WORDS[19]) and through["clue"]["enumeration"] == "3"
    # with no headings typed, the lists are the plain three
    result, plain = filed(tmp_path, monkeypatch, lines(heads=("", "", "")))
    assert result.startswith("passes") and [g["heading"] for g in plain["clueGroups"]] == ["Across", "Down", "Through"]


def test_lights_the_page_does_not_clue_are_told(tmp_path, monkeypatch):
    clues = {k: v for k, v in CLUES.items() if k not in (("D", 12), ("T", 3))}
    result, _ = filed(tmp_path, monkeypatch, lines(clues))
    assert "2 runs of three squares or more have no clue, and 0 are told idle" in result, result
    result, p = filed(tmp_path, monkeypatch, lines(clues), PARTS + "unclued 12 Down, 3 Through\n")
    assert result.startswith("passes"), result
    assert named(p)["12 down"]["clue"] == {"missing": True} == named(p)["3 Through"]["clue"]
    assert "12-down" in p["clueGroups"][1]["lights"] and p["clueGroups"][2]["lights"][-1] == f"{named(p)['3 Through']['number']}-down"
    result, p = filed(tmp_path, monkeypatch, lines(clues), PARTS + "idle 2\n")
    assert result.startswith("passes") and "12 down" not in named(p), result
    assert "no light without a clue" in filed(tmp_path, monkeypatch, lines(), PARTS + "unclued 12 Down\n")[0]


def test_a_thick_side_stops_a_through_light(tmp_path, monkeypatch):
    assert "no light through starts at 1" in filed(tmp_path, monkeypatch, parts=PARTS + "shut 0 0\n")[0]
    clues = {k: v for k, v in CLUES.items() if k != ("T", 1)} | {("T", 10): "The short road by the old river (2)"}
    result, p = filed(tmp_path, monkeypatch, lines(clues), PARTS + "shut 0 0\n")
    assert result.startswith("passes"), result
    assert p["throughBars"] == ["t" + "." * 10, "." * 11, "." * 11] and [c["x"] for c in named(p)["10 Through"]["cells"]] == [4, 8]
    assert "bar behind them (column,row from 0): 0,0" in "\n".join(solve_packet.solid_lines(p))
    for bars, needle in ((["t" + "." * 10], "is not 3 rows"), (["." * 8 + "t.."] + ["." * 11] * 2, "stand between two open squares"),
                         (["...t......."] + ["." * 11] * 2, "stand between two open squares")):
        assert any(needle in why for why in puzzle_integrity.parts_faults({**p, "throughBars": bars})), needle


def test_a_square_shut_in_on_every_side_is_a_light_of_its_own(tmp_path, monkeypatch):
    # the middle square of the cube: bars about it in its layer, a thick side before it and behind it
    grid, gone = "...#.b.#...\n...#r+.#...\n...#...#...\n", {("A", 13), ("D", 11), ("T", 5)}
    new = {old: k for k, old in enumerate(sorted({n for _, n in set(CLUES) - gone}), 1)}
    at = {spot: new[n] for spot, n in AT.items() if n in new}
    txt = lines({(way, new[n]): text for (way, n), text in CLUES.items() if (way, n) not in gone})
    parts = PARTS + "shut 1 1\nshut 1 5\n"
    result, _ = filed(tmp_path, monkeypatch, txt, parts, grid, at)
    assert "the squares shut in on every side, [(1, 5)], are not those seen boxed in, []" in result, result
    monkeypatch.setattr(fgl, "boxed_seen", lambda pid: {(1, 5)})
    result, p = filed(tmp_path, monkeypatch, txt, parts, grid, at)
    assert result.startswith("passes"), result
    assert p["unclued"] == [{"cells": [{"x": 5, "y": 1}]}] and puzzle_integrity.parts_faults(p) == []


def test_clues_that_are_letters_or_of_the_puzzles_own_digits(tmp_path, monkeypatch):
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    clues = {k: f"{''.join(sorted(letters[(n * (3 + n % 5) + j * 7) % 26] for j in range(9)))}." for n, k in enumerate(CLUES)}
    result = filed(tmp_path, monkeypatch, lines(clues))[0]
    assert result.startswith("passes"), result
    clues = {**CLUES, ("T", 9): "The digits used in the solution of the puzzle"}
    result = filed(tmp_path, monkeypatch, lines(clues))[0]
    assert result.startswith("passes"), result


def test_a_clue_printed_twice_is_proved_by_a_closer_look(tmp_path, monkeypatch):
    clues = {**CLUES, ("A", 1): "Prime", ("A", 4): "Prime", ("T", 2): "Square", ("T", 4): "Square"}
    assert "one clue read onto 2 lights" in filed(tmp_path, monkeypatch, lines(clues))[0]
    result, p = filed(tmp_path, monkeypatch, lines(clues), look="A 1 Prime\nA 4 Prime\nD 21 Square\nD 23 Square\n")
    assert result.startswith("passes"), result
    assert named(p)["4 Through"]["clue"] == {"text": "Square", "printedRepeat": True}


def test_what_the_filer_holds(tmp_path, monkeypatch):
    moved = {**AT, (0, 4): 11, (0, 5): 10}
    for how, needle in (({"at": moved}, "do not run 1, 2, 3"), ({"txt": lines({**CLUES, ("T", 12): "No such light (3)"})}, "no light through starts at 12"),
                        ({"txt": lines({**CLUES, ("T", 2): "Too long by far (5)"})}, "2 through counts 5, its light has 3"),
                        ({"parts": PARTS.replace("8 0 3 3", "8 0 3 2")}, "in no part"),
                        ({"parts": PARTS.replace("solid layers", "shut 0 0")}, "no \"solid layers\""),
                        ({"txt": lines() + "T 2 Another clue (3)\n"}, "two clues at 2 Through")):
        result, _ = filed(tmp_path, monkeypatch, **how)
        assert needle in result, (needle, result)
    assert "no .numbers" in typed_forms.read_clues("T 2 the clue (3)")[2]


def layers():
    """A puzzle of three layers of 3x3, unsolved, as the filer makes it."""
    parts = [{"name": name, "x": 4 * z, "y": 0, "cols": 3, "rows": 3} for z, name in enumerate(("Top", "Middle", "Bottom"))]
    entries, typed_way = [], {"across": "A", "down": "D", "through": "T"}
    for (way, start), run in cube.layer_lights(GRID.split(), parts).items():
        n, deep = AT[start], way == "through"
        squares = [{"x": x, "y": y} for y, x in run]
        entries.append({"number": 19 + n if deep else n, "direction": "down" if deep else way, **({"label": f"{n} Through"} if deep else {}),
                        "position": squares[0], "length": 3, **({"cells": squares} if deep else {}),
                        "clue": {"text": CLUES[typed_way[way], n][:-4], "enumeration": "3"}})
    entries.sort(key=lambda e: (e["direction"], e["number"]))
    return {"id": PID, "dimensions": {"cols": 11, "rows": 3}, "numberedParts": parts, "solid": "layers", "lightPaths": "line",
            "squareLabels": [[str(AT.get((y, x), "")) for x in range(11)] for y in range(3)], "blank": ["...o...o..."] * 3, "entries": entries}


def test_the_checks_of_layers():
    good, flags = layers(), []
    puzzle_integrity.check_paths(good, flags)
    assert flags == [] and apply_solution.check_geometry(good) == []
    assert not [why for why in puzzle_schema.validate(puzzle_schema.order(copy.deepcopy(good))) if "solid" in why or "label" in why]
    assert "winding" not in puzzle_tags.tags(good)

    def through(p):
        return next(e for e in p["entries"] if e.get("label") == "2 Through")
    for mutate, needle in (
            (lambda p: through(p).update(label="3 Through"), "3 is not printed at its first square"),
            (lambda p: through(p).pop("label"), "is labelled"),
            (lambda p: through(p).update(number=2), "numbered after 19"),
            (lambda p: through(p)["cells"].reverse(), "not a whole light through"),
            (lambda p: through(p).update(cells=through(p)["cells"][:2], length=2), "not a whole light through"),
            (lambda p: p["squareLabels"][1].__setitem__(5, "20"), "do not run 1, 2, 3"),
            (lambda p: p["numberedParts"][2].update(rows=2), "do not hold each square"),
            (lambda p: p.update(edgesMatch=True), "edgesMatch is for a grid whose `solid` is net"),
            (lambda p: p.pop("numberedParts"), "solid without numberedParts")):
        bad = copy.deepcopy(good)
        mutate(bad)
        assert any(needle in why for why in puzzle_integrity.parts_faults(bad)), (needle, puzzle_integrity.parts_faults(bad))


def fill_of(puzzle, letters):
    def squares(e):
        x, y, across = e["position"]["x"], e["position"]["y"], e["direction"] == "across"
        return [(c["x"], c["y"]) for c in e["cells"]] if "cells" in e else [(x + i * across, y + i * (not across)) for i in range(e["length"])]
    return {f"{e['number']}-{e['direction']}": "".join(letters[at] for at in squares(e)) for e in puzzle["entries"]}


def test_layers_with_clues_tied_to_no_light():
    """Listeners 1012 and 1081: some lights have the clue of their number, and the clues of the rest are printed in a list with none."""
    p = layers()
    loose = [e for e in p["entries"] if "text" in e["clue"]][2:]
    p.update(looseClues=True, offGrid=[{"clue": e["clue"]} for e in loose])
    p["offGrid"][0]["heading"] = "Unnumbered clues"
    for e in loose:
        e["clue"] = {"lines": []}
    flags = []
    for ask in (puzzle_integrity.check_paths, puzzle_integrity.check_loose, puzzle_integrity.check_grid):
        ask(p, flags)
    assert loose and flags == [], flags


def test_layers_are_filed_with_clues_that_print_no_number(tmp_path, monkeypatch):
    clues = {k: v for k, v in CLUES.items() if k[1] < 4}
    rest = "".join(f"- {v}\n" for k, v in CLUES.items() if k not in clues)
    result, p = filed(tmp_path, monkeypatch, lines(clues), loose=rest)
    assert result.startswith("passes on Actions"), result
    bare = [e for e in p["entries"] if e["clue"] == {"lines": []}]
    assert p["looseClues"] and len(p["offGrid"]) == len(bare) == len(CLUES) - len(clues) and "4 Through" in {e.get("label") for e in bare}
    result, _ = filed(tmp_path, monkeypatch, lines(clues), loose=rest.split("\n", 1)[1])
    assert "clues have no number, and" in result, result


def test_layers_are_solved_and_told():
    p = layers()
    letters = {(4 * z + i, j): "ABCDEFGHIJKLMNOPQRSTUVWXYZA"[9 * z + 3 * j + i] for z in range(3) for j in range(3) for i in range(3)}
    fill = fill_of(p, letters)
    assert fill["21-down"] == "BKT" and apply_solution.check_fill(p, fill)[1:] == (27, [])
    assert "disagree" in " ".join(apply_solution.check_fill(p, {**fill, "21-down": "BXT"})[2])
    said = "\n".join(solve_packet.solid_lines(p))
    assert "THE GRID IS A CUBE" in said and "20-down is 1 Through" in said
    shown = "".join(page_puzzle.clue_list("Through", [e for e in p["entries"] if "label" in e], p, False))
    assert "2 Through" in shown and "21 down" not in shown


def test_a_lattice_starts_through_lights_where_nothing_else_does():
    parts = [{"name": n, "x": 4 * z, "y": 0, "cols": 3, "rows": 3} for z, n in enumerate("ABC")]
    rows = ["...#.#.#...", ".#.#####.#.", "...#.#.#..."]
    lights = cube.layer_lights(rows, parts)
    assert lights["through", (0, 0)] == [(0, 0), (0, 4), (0, 8)] and ("through", (0, 1)) not in lights
    assert sum(way == "through" for way, _ in lights) == 4
    assert cube.layer_lights(rows, parts, {(0, 0)})["through", (0, 4)] == [(0, 4), (0, 8)]
    # its middle layer has squares at the corners alone, so a row and a column of it are black: no fault of a cube
    lattice = {"dimensions": {"cols": 11, "rows": 3}, "numberedParts": parts, "solid": "layers", "entries": [
        {"direction": "down" if way == "through" else way, "position": {"x": run[0][1], "y": run[0][0]}, "length": len(run),
         "cells": [{"x": x, "y": y} for y, x in run]} for (way, _), run in lights.items()]}
    assert typed.blank_line(lattice) is None and "no white cell" in typed.blank_line({**lattice, "solid": "net"})
    flat = {**lattice, "entries": [e for e in lattice["entries"] if e["cells"][0]["y"] == e["cells"][-1]["y"] != 1 and len({c["y"] for c in e["cells"]}) == 1]}
    assert "in row 2 of the cube" in typed.blank_line(flat)


# ------------------------------------------------------------ nets

def net(spots, size=3, gap=1):
    return [{"name": name, "x": x * (size + gap), "y": y * (size + gap), "cols": size, "rows": size} for name, (x, y) in zip("ABCDEF", spots)]


TEE = [(0, 1), (1, 1), (2, 1), (3, 1), (0, 0), (0, 2)]
CROSS = [(1, 0), (1, 1), (1, 2), (1, 3), (0, 1), (2, 1)]


def test_a_net_folds_to_a_cube():
    for spots in (TEE, CROSS):
        for gap in (0, 1, 2):
            pairs = cube.meetings(net(spots, gap=gap))
            assert len(pairs) == 36 and all(len(pair) == 2 for pair in pairs)       # twelve edges of three squares
    # Listener 1480: the column's faces touch, and the row stands off them
    apart = [{**p, "x": p["x"] + (p["x"] > 0)} for p in net(TEE, gap=0)]
    assert [(a[0], a[1] - (a[1] > 2)) for pair in cube.meetings(apart) for a in pair] == [a for pair in cube.meetings(net(TEE, gap=0)) for a in pair]
    assert cube.folded([{**p, "x": p["x"] + 3 * (p["x"] > 0)} for p in net(TEE, gap=0)]) is None     # a whole face of paper
    pairs = {frozenset(pair) for pair in cube.meetings(net(TEE, gap=0))}
    assert frozenset({(2, 0), (3, 0)}) in pairs and frozenset({(3, 2), (3, 3)}) in pairs     # across a fold
    assert frozenset({(4, 0), (4, 11)}) in pairs                                              # round the four in a row
    assert frozenset({(0, 0), (3, 8)}) in pairs and frozenset({(0, 1), (3, 7)}) in pairs     # the lid turns over on to the third face
    for flat in ([(0, 0), (1, 0), (2, 0), (0, 1), (1, 1), (2, 1)], [(0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (5, 0)], TEE[:5]):
        assert cube.folded(net(flat)) is None


def netted(said="Adjacent letters along each edge of the cube are the same."):
    """A net of six 3x3 faces, a black square in the middle of each, that each print the numbers 1, 2 and 3."""
    parts, wide, high = net(TEE), 15, 11
    paper = {(y, x) for p in parts for y in range(p["y"], p["y"] + 3) for x in range(p["x"], p["x"] + 3)}
    middle = {(p["y"] + 1, p["x"] + 1) for p in parts}
    rows = ["".join("." if (y, x) in paper - middle else "#" for x in range(wide)) for y in range(high)]
    lights = reconstruct_grid.light_cells(rows)
    names = [[""] * wide for _ in range(high)]
    for p in parts:
        for n, (y, x) in enumerate(sorted({run[0] for run in lights.values() if grid_parts.holds(p, *run[0])}), 1):
            names[y][x] = str(n)
    out = {"id": PID, "preamble": said, "dimensions": {"cols": wide, "rows": high}, "numberedParts": parts, "solid": "net", "edgesMatch": True,
           "squareLabels": names, "blank": ["".join("." if (y, x) in paper else "o" for x in range(wide)) for y in range(high)], "looseClues": True,
           "entries": [{"number": n, "direction": way, "position": {"x": run[0][1], "y": run[0][0]}, "length": len(run), "clue": {"lines": []}}
                       for (n, way), run in lights.items()], "offGrid": [{"label": "1", "clue": {"text": "Made up", "enumeration": "3"}}]}
    return relabelled(out)


def relabelled(puzzle):
    label = grid_parts.labels(puzzle, reconstruct_grid.light_cells(reconstruct_grid.grid_of(puzzle)))
    for e in puzzle["entries"]:
        e["label"] = label[e["direction"], (e["position"]["y"], e["position"]["x"])]
    return puzzle


def test_meeting_squares_hold_the_same():
    p = netted()
    assert puzzle_integrity.parts_faults(p) == []
    at = cube.alike(p)
    assert len(at) == 48 and sorted(map(len, at.values())) == [1] * 24 + [2] * 24          # at a corner of the cube, three squares
    assert at[4, 0] == {(2, 0), (4, 14)}
    fill = {f"{e['number']}-{e['direction']}": "AAA" for e in p["entries"]}
    assert apply_solution.check_fill(p, fill)[2] == []
    first = next(e for e in p["entries"] if e["label"] == "1A A")
    odd = apply_solution.check_fill(p, {**fill, f"{first['number']}-across": "ABA"})[2]
    assert any("meet when the net is folded" in why for why in odd), odd
    solved = copy.deepcopy(p)
    for e in solved["entries"]:
        e["solution"] = "AAA"
    assert cube.net_faults(solved) == []
    solved["entries"][0]["solution"] = "ABA"
    assert cube.net_faults(solved)
    said = "\n".join(solve_packet.solid_lines(p))
    assert "hold the same" in said and "0,2 = 0,4 = 14,4" in said, said
    assert '"from": "CAT"' in said
    # an answer that runs to the left on its face goes in as its light has it
    left = f"{first['number']}-across"
    steps, why = apply_solution.fill_alterations(p, {}, {**fill, left: "TAC"}, {left: "CAT"})
    assert why == [] and steps == {left: {"from": "CAT", "steps": [{"op": "reversal"}]}}
    plain = {k: v for k, v in p.items() if k != "edgesMatch"}
    assert cube.alike(plain) == {} and "hold the same" not in "\n".join(solve_packet.solid_lines(plain))


def test_the_checks_of_a_net():
    for said, ok in (("Adjacent letters along each edge of the cube are the same.", True), ("Numbers match along meeting edges.", True),
                     ("Each border square contains the same letter as that of the adjoining face.", True), ("Fold it into a cube.", False)):
        assert bool(cube.net_faults(netted(said))) != ok, said
    p = netted()
    p["numberedParts"][3]["x"] = 0
    assert cube.net_faults(p) == ["the parts of a net are not six squares of one size that fold to a cube"]
    assert any("throughBars is for" in why for why in puzzle_integrity.parts_faults({**netted(), "throughBars": ["." * 15] * 11}))


LINKED = "The link between word and word and between face and face is by duplication of letters in adjoining squares."


def ringed():
    """The net of 3x3 faces with a light round each middle, whose start the solver finds, and a bar in the top side of each face."""
    p = netted(LINKED)
    wide, high = p["dimensions"]["cols"], p["dimensions"]["rows"]
    tops = {(q["y"], q["x"]) for q in p["numberedParts"]}
    p.update(lightPaths="line", startHidden={"squares": "light", "way": "clockwise"}, edgesMatch="bars", squareLabels=[[""] * wide for _ in range(high)],
             bars=["".join("r" if (y, x) in tops else "." for x in range(wide)) for y in range(high)], entries=[
                 {"number": n, "direction": "across", "position": {"x": x, "y": y}, "length": 8, "unnumbered": True, "clue": {"lines": []},
                  "cells": [{"x": u, "y": v} for u, v in ring_lights.ring(x + 1, y + 1)]} for n, (y, x) in enumerate(sorted(tops), 1)])
    return p


def net_paths(puzzle):
    flags = []
    puzzle_integrity.check_paths(puzzle, flags)
    return [why for *_, why in flags]


def test_squares_over_a_bar_hold_the_same():
    p = ringed()
    assert net_paths(p) == []
    pairs = cube.over_bars(p)
    assert len(pairs) == 6 and ((4, 0), (4, 1)) in pairs
    plain = {**p, "edgesMatch": True}
    assert (4, 1) in cube.alike(p)[4, 0] and (4, 1) not in cube.alike(plain)[4, 0]
    fill = {f"{e['number']}-across": "A" * 8 for e in p["entries"]}
    assert apply_solution.check_fill(p, fill)[2] == []
    # one square goes with those it meets over an edge, but not with the one over the bar
    odd = {at: "A" for e in p["entries"] for at in groups.cells(e)} | {(x, y): "B" for y, x in {(4, 0)} | cube.alike(plain)[4, 0]}
    fill = {f"{e['number']}-across": "".join(odd[at] for at in groups.cells(e)) for e in p["entries"]}
    assert apply_solution.check_fill(plain, fill)[2] == []
    assert any("over a bar" in why for why in apply_solution.check_fill(p, fill)[2])
    said = "\n".join(solve_packet.solid_lines(p))
    assert "either side of a bar" in said and "either side of a bar" not in "\n".join(solve_packet.solid_lines(plain))
    for mutate, needle in (
            (lambda q: q.pop("bars"), "no bar stands between two letters"),
            (lambda q: q.update(bars=["." * 15] * 11), "no bar stands between two letters"),
            (lambda q: q.update(preamble="Fold it into a cube."), "does not say that meeting edges"),
            (lambda q: q["entries"][0]["cells"].reverse(), "clockwise from the top left"),
            (lambda q: q["entries"][0]["cells"].__setitem__(0, {"x": 3, "y": 3}), "is in no part"),
            (lambda q: q["numberedParts"][3].update(x=0), "fold to a cube")):
        bad = copy.deepcopy(p)
        mutate(bad)
        assert any(needle in why for why in net_paths(bad)), (needle, net_paths(bad))
    assert any("edgesMatch" in why for why in puzzle_schema.validate({**p, "edgesMatch": "faces"}))


def named_net():
    """The net with every square open, each light's squares named by the letters along the edges, and one unclued light over all."""
    p = netted()
    wide, high, parts = p["dimensions"]["cols"], p["dimensions"]["rows"], p["numberedParts"]
    squares = [(q["x"] + i, q["y"] + j) for q in parts for j in range(3) for i in range(3)]
    down, along = "ABCDEFGHJKM", "abcdefghjkmnpqr"
    for key in ("squareLabels", "looseClues", "offGrid", "edgesMatch"):
        del p[key]
    jumps = [squares[i * 23 % 54] for i in range(54)]
    p.update(lightPaths="listed", noNumbers=True, edgeLabels={"left": {"labels": list(down)}, "top": {"labels": list(along)}}, entries=[
        {"number": n + 1, "direction": "across", "position": {"x": run[0][0], "y": run[0][1]}, "length": 6, "clue": {"text": "A clue"},
         "cells": [{"x": x, "y": y} for x, y in run], "route": "-".join(down[y] + along[x] for x, y in run)} for n, run in enumerate(jumps[i:i + 6] for i in range(0, 54, 6))])
    beside = {at: {(at[0] + dx, at[1] + dy) for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1))} & set(squares) for at in squares}
    for (y, x), (v, u) in cube.meetings(parts):
        beside[x, y].add((u, v))
        beside[u, v].add((x, y))

    def walk(path):
        """`path` and on through every square, the one with the fewest ways on first."""
        if len(path) == 54:
            return path
        ways = sorted(beside[path[-1]] - set(path), key=lambda at: (len(beside[at] - set(path)), at))
        return next(filter(None, (walk([*path, at]) for at in ways)), None)
    p["unclued"] = [{"cells": [{"x": x, "y": y} for x, y in walk([squares[0]])], "note": "The jingle"}]
    return p


def test_a_net_whose_lights_list_their_squares():
    p = named_net()
    assert net_paths(p) == [], net_paths(p)
    over = [(a, b) for a, b in itertools.pairwise(p["unclued"][0]["cells"]) if abs(a["x"] - b["x"]) + abs(a["y"] - b["y"]) != 1]
    assert over         # the walk goes over folded edges
    bad = copy.deepcopy(p)
    cells = bad["unclued"][0]["cells"]
    cells[10], cells[30] = cells[30], cells[10]
    assert any("share no side on the cube" in why for why in net_paths(bad))
    bad = copy.deepcopy(p)
    bad["entries"][0]["route"] = p["entries"][1]["route"]
    assert any("not its cells by the names" in why for why in net_paths(bad))


def test_squares_that_meet_check_each_other():
    """Five by five faces whose lights cross at four squares each: too few, but that the outer ones hold what they meet."""
    face, parts = ["#.#.#", ".....", "#.#.#", ".....", "#.#.#"], [{**q, "prints": "nothing"} for q in net(TEE, size=5)]
    wide, high = 23, 17
    rows = [["#"] * wide for _ in range(high)]
    for q in parts:
        for j in range(5):
            rows[q["y"] + j][q["x"]:q["x"] + 5] = face[j]
    p = {**netted(LINKED), "numberedParts": parts, "dimensions": {"cols": wide, "rows": high}, "squareLabels": [[""] * wide for _ in range(high)], "entries": [
        {"number": n, "direction": way, "position": {"x": run[0][1], "y": run[0][0]}, "length": 5, "clue": {"lines": []}}
        for (n, way), run in reconstruct_grid.light_cells(["".join(row) for row in rows]).items()]}
    assert len(p["entries"]) == 24 and apply_solution.check_geometry(p) == [], apply_solution.check_geometry(p)
    assert any("are checked" in why for why in apply_solution.check_geometry({k: v for k, v in p.items() if k != "edgesMatch"}))


def test_a_net_is_filed_with_its_lists_or_with_loose_lines(tmp_path, monkeypatch):
    p, words = netted(), iter([f"{a} {b} by the road" for a in ("old", "new", "red") for b in WORDS])
    rows = ["".join("#" if ch == "#" else "." for ch in row) for row in reconstruct_grid.grid_of(p)]
    at = {(y, x): int(name) for y, row in enumerate(p["squareLabels"]) for x, name in enumerate(row) if name}
    parts = "".join(f"part {q['x']} {q['y']} 3 3 {q['name']}\n" for q in p["numberedParts"]) + "paper white\nsolid net\nedges match\n"
    page = {"txt": "", "grid": "\n".join(rows) + "\n", "at": at, "preamble": p["preamble"]}
    told = "".join(f"# FACE {name}\n" + "".join(f"- [{light}] {next(words)}\n" for light in ("1A", "3A", "1D", "2D")) for name in "ABCDEF")
    # with the way of each light told, each clue is its own light's
    result, got = filed(tmp_path, monkeypatch, parts=parts + "clues listed\n", loose=told, **page)
    assert result.startswith("passes"), result
    assert got["solid"] == "net" and got["edgesMatch"] is True and "offGrid" not in got and len(got["clueGroups"]) == 6
    # with the way left to the solver, the lines stand under their faces' headings and name no light
    untold = told.replace("A]", "]").replace("D]", "]")
    assert "starts a light each way" in filed(tmp_path, monkeypatch, parts=parts + "clues listed\n", loose=untold, **page)[0]
    result, got = filed(tmp_path, monkeypatch, parts=parts + "clues loose\n", loose=untold, **page)
    assert result.startswith("passes"), result
    assert len(got["offGrid"]) == 24 and got["offGrid"][4]["heading"] == "FACE B" and all(e["clue"] == {"lines": []} for e in got["entries"])
    # its black squares printed as circles, and figures to go in the rest
    round_ = ["".join("s" if (y, x) not in at and rows[y][x] == "#" and paper == "." else paper for x, paper in enumerate(row))
              for y, row in enumerate(p["blank"])]
    discs = [{"circle": [q["x"] + 1.5, q["y"] + 1.5, 0.42], "fill": "black"} for q in p["numberedParts"]]
    result, got = filed(tmp_path, monkeypatch, parts=parts + "clues listed\n", loose=told, shapes={"blank": round_, "drawn": discs, "digits": True}, **page)
    assert result.startswith("passes") and got["digits"] is True and got["blank"][1][1] == "s" and len(got["drawn"]) == 6, result
    # a preamble that says nothing of the edges
    assert "does not say that meeting edges" in filed(tmp_path, monkeypatch, parts=parts + "clues listed\n", loose=told, **{**page, "preamble": "Fold the diagram to a cube, and then fill it in."})[0]


def test_a_face_that_prints_one_number():
    some = netted()
    for y in range(4, 7):
        for x in range(3):
            some["squareLabels"][y][x] = "1" if (y, x) == (4, 0) else ""
    assert puzzle_integrity.parts_faults(some)
    some["numberedParts"][0]["prints"] = "some"
    relabelled(some)
    assert puzzle_integrity.parts_faults(some) == [] and "A: row 1" in {e["label"] for e in some["entries"]}
    some["squareLabels"][4][0] = ""
    assert any("prints a number in some" in why for why in puzzle_integrity.parts_faults(some))


def test_a_face_with_letters_already_entered():
    """Listener 1487: the page has W, X, Y and Z in squares of one face, each a letter of the answers that cross there."""
    page = netted()
    for y in range(4, 7):
        for x in range(3):
            page["squareLabels"][y][x] = "Z" if (y, x) == (4, 0) else ""
    page["numberedParts"][0]["prints"] = "letters"
    relabelled(page)
    assert puzzle_integrity.parts_faults(page) == [] and "A: row 1" in {e["label"] for e in page["entries"]}
    first = next(e for e in page["entries"] if e["label"] == "A: row 1")
    for letter in "ZQ":
        first["solution"] = letter + "AB"
        assert bool([why for why in puzzle_integrity.parts_faults(page) if "prints Z in a square where" in why]) == (letter == "Q")
    del first["solution"]
    for printed in ("1", "z", "ZZ", ""):
        page["squareLabels"][4][0] = printed
        assert any("one capital to a square" in why for why in puzzle_integrity.parts_faults(page)), printed


if __name__ == "__main__":
    _calls.run(globals())
