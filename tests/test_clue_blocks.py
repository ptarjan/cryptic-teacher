"""One block of a clue list for several lights: a line for each and one count (`block`), or two clues run together for two lights in
either order (a line with `among`)."""
import _listener_page  # before any tool: it sets the media folder

import copy

import _calls
import puzzle_integrity
import reconstruct_grid

ROWS = ["......", "......", "#.#.#.", "......", "......", "......"]    # 1, 3 and 5 down are of two squares, 2, 4 and 6 of six
LIGHTS = sorted(reconstruct_grid.light_cells(ROWS).items(), key=lambda item: (item[0][1], item[0][0]))
NUMBERS = "".join(f"{n} {y} {x}\n" for n, y, x in sorted({(n, *cells[0]) for (n, _), cells in LIGHTS}))


def filed(folder, patch, without, extra="", loose=None):
    clues = "".join(f"{way[0].upper()} {n} Not much of {n}{way[0]} ({len(cells)})\n" for (n, way), cells in LIGHTS if f"{n}-{way}" not in without)
    result, p = _listener_page.filed(folder, patch, {"txt": clues + extra, "grid": "\n".join(ROWS) + "\n", "numbers": NUMBERS, "note.txt": "title: Made up\n",
                                                     **({"loose": loose} if loose else {})})
    return result, p and {f"{e['number']}-{e['direction']}": e for e in p["entries"]}, p


def faults(puzzle):
    flags = []
    puzzle_integrity.check_puzzle(puzzle, puzzle_integrity.newest_today(), flags)
    return [why for kind, _, why in flags if kind != "PROV"]


def test_a_line_for_each_light_and_one_count(tmp_path, monkeypatch):
    result, e, p = filed(tmp_path, monkeypatch, ("1-down", "2-down", "3-down"), "D 1/2/3 The first line // The second // A third one (2,6,2)\n")
    assert result.startswith("passes on Actions") and faults(p) == [], (result, p and faults(p))
    assert e["1-down"]["block"] == ["1-down", "2-down", "3-down"] and "block" not in e["2-down"]
    assert [e[k]["clue"] for k in ("1-down", "2-down")] == [{"text": "The first line", "enumeration": "2"}, {"text": "The second", "enumeration": "6"}]
    for block in ("The first line // The second (6,2)", "The first line // The second (2)", "The first line (2,6)", "The first line // The second (2,6,1)", "A // The second (2,3,3)"):
        assert filed(tmp_path, monkeypatch, ("1-down", "2-down"), f"D 1/2 {block}\n")[0].startswith("held"), block
    for change, needle in ((lambda b: b.update(block=["2-down", "1-down"]), "not its own light"), (lambda b: b.update(block=["1-down", "1-across"]), "not its own light"),
                           (lambda b: b["clue"].pop("enumeration"), "no line of its own")):
        bad = copy.deepcopy(p)
        change(next(x for x in bad["entries"] if "block" in x))
        assert any(needle in why for why in puzzle_integrity.block_faults(bad)), (needle, puzzle_integrity.block_faults(bad))
    twice = copy.deepcopy(p)
    next(x for x in twice["entries"] if (x["number"], x["direction"]) == (2, "down"))["block"] = ["2-down", "3-down"]
    assert any("in two blocks" in why for why in puzzle_integrity.block_faults(twice))


def test_two_clues_run_together_in_either_order(tmp_path, monkeypatch):
    def joint(count, numbers="4/5", head="DOWN"):
        return filed(tmp_path, monkeypatch, ("4-down", "5-down"), loose=f"# {head}\n- [{numbers}] The river by the old mill a stone in the wall ({count})\n")
    for count in ("2, 6", "6, 2"):
        result, e, p = joint(count)
        assert result.startswith("passes on Actions") and faults(p) == [], (count, result, p and faults(p))
        assert p["offGrid"][0]["among"] == ["4-down", "5-down"] and p["offGrid"][0]["answers"] == 2 and p["offGrid"][0]["after"] == "3-down"
        assert e["4-down"]["clue"] == e["5-down"]["clue"] == {"lines": []}
    for bad in (("6, 6",), ("6",), ("6, 2", "4/3"), ("6, 2", "4/9"), ("6, 2", "4/5", "ACROSS")):
        assert joint(*bad)[0].startswith("held"), bad


if __name__ == "__main__":
    _calls.run(globals())
