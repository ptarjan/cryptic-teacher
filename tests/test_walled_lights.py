"""A clued light that the bars or black squares shut off from every other light (`uncrossed`): the filer marks it from the typed
grid, and the mark is refused where a light crosses it."""
import copy

import _calls
import _path  # puts tools/ on sys.path
import _listener_page  # before any tool: it sets the media folder
import apply_solution
import file_gale_listener as fgl
import file_typed_pages as typed
import groups
import reconstruct_grid


BARRED = "......\n......\nbbbbbb\nbbbbbb\n......\n......\n......\n"
BLOCKED = "......\n......\n......\n######\n......\n######\n......\n......\n......\n"
WORDS = "river stone cloud paper light table music bread glass horse train plant world night heart dream field house green".split()


def clued(grid):
    lights = reconstruct_grid.lights_from_grid(grid.split())
    return sorted(zip(lights, WORDS), key=lambda k: (k[0][1], k[0][0]))


def filed(folder, patch):
    clues = "".join(f"{way[0].upper()} {n} The {word} by the old road ({size})\n" for (n, way, size), word in clued(BARRED))
    return _listener_page.filed(folder, patch, {"txt": clues, "grid": BARRED})


def walled(puzzle):
    return [(e["position"], e["length"], e["direction"], e["uncrossed"]) for e in puzzle["entries"] if "uncrossed" in e]


def test_the_filer_marks_the_light_the_grid_shuts_off(tmp_path, monkeypatch):
    result, p = filed(tmp_path, monkeypatch)
    assert result.startswith("passes on Actions"), result
    assert walled(p) == [({"x": 0, "y": 3}, 6, "across", True)] and apply_solution.check_geometry(p) == []


def test_a_light_its_group_clues_is_walled_off_too():
    clues = {f"{n}-{way}": {"text": f"The {word}", "enumeration": str(size)} for (n, way, size), word in clued(BLOCKED)}
    p = fgl.build({"number": 7, "name": "Listener Crossword No 7", "date": "1950-01-05", "source": {"url": "u"}, "clues": clues}, BLOCKED.split())
    shut, other = (next(e for e in p["entries"] if (e["position"] == {"x": 0, "y": 4}) is at) for at in (True, False))
    ids = [f"{e['number']}-{e['direction']}" for e in (other, shut)]
    shut["clue"] = {"missing": True}
    typed.wall_off(p)
    assert walled(p) == []
    other["group"] = shut["group"] = ids   # "38, 49. Which far outshone ...": the clue is both lights'
    typed.wall_off(p)
    assert walled(p) == [({"x": 0, "y": 4}, 6, "across", True)]


def test_black_squares_shut_one_off_as_bars_do():
    clues = {f"{n}-{way}": {"text": f"The {word}", "enumeration": str(size)} for (n, way, size), word in clued(BLOCKED)}
    p = fgl.build({"number": 7, "name": "Listener Crossword No 7", "date": "1950-01-05", "source": {"url": "u"}, "clues": clues}, BLOCKED.split())
    assert ["crossing nothing" in why for why in apply_solution.check_geometry(p)] == [True]
    typed.wall_off(p)
    assert walled(p) == [({"x": 0, "y": 4}, 6, "across", True)] and apply_solution.check_geometry(p) == []
    p["entries"] = [{k: v for k, v in e.items() if k != "uncrossed"} | {"clue": {"missing": True}} for e in p["entries"]]
    typed.wall_off(p)   # one with no clue is a light only where its number was seen on the page
    assert walled(p) == []
    lead, shut = p["entries"][0], next(e for e in p["entries"] if (e["position"], e["direction"]) == ({"x": 0, "y": 4}, "across"))
    lead["group"] = [groups.entry_id(lead), groups.entry_id(shut)]  # or a clue's link names it ("40, 44.": Listener 1054)
    typed.wall_off(p)
    assert walled(p) == [({"x": 0, "y": 4}, 6, "across", True)]


def test_a_clueless_light_the_page_was_seen_to_number_is_walled_off_by_its_row():
    def light(n, x, y, way, size, **clue):
        return {"number": n, "position": {"x": x, "y": y}, "direction": way, "length": size, "clue": clue or {"missing": True}}
    row = {"p-1": {"5-across": "page seen: no line for 5, though the diagram numbers its square"}}
    for pid, table, clue, want in (("p-1", row, {}, 1), ("p-2", row, {}, 0), ("p-1", {"p-1": {"4-down": "seen"}}, {}, 0),
                                   ("p-1", row, {"text": "A clue"}, 0)):   # a clued one stays refused outside the Listener
        p = {"id": pid, "dimensions": {"cols": 3, "rows": 4}, "entries": [
            light(1, 0, 0, "across", 3), light(1, 0, 0, "down", 3), light(5, 0, 3, "across", 3, **clue)]}
        typed.wall_off(p, seen_only=True, table=table)
        assert [(e["number"], e["direction"]) for e in p["entries"] if "uncrossed" in e] == [(5, "across")] * want
    crossed = {"id": "p-1", "dimensions": {"cols": 3, "rows": 3}, "entries": [light(5, 0, 0, "across", 3), light(1, 0, 0, "down", 3)]}
    typed.wall_off(crossed, seen_only=True, table=row)
    assert walled(crossed) == []


def test_the_mark_is_held_to_the_grid(tmp_path, monkeypatch):
    p = filed(tmp_path, monkeypatch)[1]
    bare, crossed = copy.deepcopy(p), copy.deepcopy(p)
    for e in bare["entries"]:
        e.pop("uncrossed", None)
    crossed["entries"][0]["uncrossed"] = True
    assert ["crossing nothing" in why for why in apply_solution.check_geometry(bare)] == [True]
    said = apply_solution.check_geometry(crossed)
    assert len(said) == 1 and said[0].startswith(groups.entry_id(p["entries"][0])) and "nothing crosses" in said[0], said


def test_an_indexing_row_and_column_the_preamble_names_are_walled_off():
    def light(n, x, y, way, size):
        return {"number": n, "position": {"x": x, "y": y}, "direction": way, "length": size, "clue": {"missing": True}}
    said = "The indexing row and column (shaded) comprise the 26 letters of the alphabet."   # Listener 4263
    for text, more, want in ((said, [], 2), ("Two lights have no clue.", [], 0), (said, [light(9, 5, 5, "across", 2)], 0)):
        p = {"dimensions": {"cols": 7, "rows": 7}, "preamble": text, "entries": [
            light(1, 1, 0, "across", 3), light(2, 0, 1, "down", 3), light(3, 1, 1, "across", 3), light(3, 1, 1, "down", 3), *more]}
        typed.wall_off(p)
        assert len(walled(p)) == want


if __name__ == "__main__":
    _calls.run(globals())
