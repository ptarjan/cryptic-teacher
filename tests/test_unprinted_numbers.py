"""Numbers the diagram lacks: a clue numbered one past the last it prints, and a number it skips where a run it leaves unnumbered
stands. Two readers' made-up pages with a settled line (tools/settled_grid.py), judged by the filer."""
import _listener_page  # before any tool: it sets the media folder

import copy

import _calls
import puzzle_integrity
import reconstruct_grid

OPEN = ["....."] * 5
#: 1 to 5 along the top and 6 to 8 down the side: the last row's first square prints no 9.
SHORT = {**{(0, x): x + 1 for x in range(5)}, **{(y, 0): y + 5 for y in (1, 2, 3)}}
#: A grid with a run of two at (0, 4) and one at (4, 1), both down.
TWOS = ["..r...", "....b.", "......", ".b....", "......", "..r..."]
SKIPS = {(0, 0): 1, (0, 1): 2, (0, 2): 3, (0, 3): 4, (0, 5): 6, (1, 0): 7, (2, 0): 8, (2, 4): 9, (3, 0): 10, (4, 0): 11, (5, 0): 12, (5, 3): 13}
WORDS = "river stone cloud paper light table music bread glass horse train plant world night heart dream field house green water".split()


def filed(folder, patch, rows, printed, unnumbered, own=()):
    """The page of the grid `rows` whose squares print `printed`, a clue to each light under its number; `own`: {(row, col, way):
    number} of clues whose number the diagram lacks."""
    clued = [(way, number, len(cells)) for (_, way), cells in reconstruct_grid.light_cells(rows).items()
             if (number := dict(own).get((*cells[0], way)) or printed.get(cells[0]))]
    text = "".join(f"{way[0].upper()} {n} The {word} by the old road ({size})\n" for (way, n, size), word in zip(sorted(clued), WORDS))
    return _listener_page.filed(folder, patch, {"txt": text, "note.txt": "title: Made up\n"}, settled={
        "rows": rows, "numbers": [[n, *at] for at, n in printed.items()], "unnumbered": unnumbered})


def faults(puzzle):
    flags = []
    puzzle_integrity.check_paths(puzzle, flags)
    puzzle_integrity.check_numbering(puzzle, flags)
    return [why for *_, why in flags]


def test_a_clue_numbered_past_the_last_number_printed(tmp_path, monkeypatch):
    result, p = filed(tmp_path, monkeypatch, OPEN, SHORT, [[4, 0, "across"]], {(4, 0, "across"): 9})
    assert result.startswith("passes on Actions") and faults(p) == [], (result, p and faults(p))
    last = next(e for e in p["entries"] if e["number"] == 9)
    assert last["unnumbered"] is True and last["position"] == {"x": 0, "y": 4} and last["clue"]["text"]
    assert p["squareLabels"][4] == [""] * 5 and p["squareLabels"][3][0] == "8"
    assert sum("unnumbered" in e for e in p["entries"]) == 1
    # the row above could be the clue's too; and a clue two past the last number is no such clue
    fewer = {at: n for at, n in SHORT.items() if n < 8}
    assert "2 lights with no number may be" in filed(tmp_path, monkeypatch, OPEN, fewer, [[3, 0, "across"], [4, 0, "across"]], {(4, 0, "across"): 8})[0]
    assert "on no light" in filed(tmp_path, monkeypatch, OPEN, SHORT, [[4, 0, "across"]], {(4, 0, "across"): 10})[0]
    for change, needle in (
            (lambda b, e: b["squareLabels"][4].__setitem__(0, "9"), "after the last one printed"),
            (lambda b, e: e.update(number=10), "after the last one printed"),
            (lambda b, e: e.update(position={"x": 0, "y": 2}), "is after the last printed number"),
            (lambda b, e: b.update(unnumberedRuns=[{"x": 0, "y": 4, "direction": "across", "length": 5}]), "may be the clue's"),
            (lambda b, e: b.pop("squareLabels"), "squareLabels")):
        bad = copy.deepcopy(p)
        change(bad, next(e for e in bad["entries"] if e["number"] == 9))
        assert any(needle in why for why in faults(bad)), (needle, faults(bad))


def test_a_number_left_out_where_an_unnumbered_run_stands(tmp_path, monkeypatch):
    result, p = filed(tmp_path, monkeypatch, TWOS, SKIPS, [[0, 4, "down"], [4, 1, "down"]])
    assert result.startswith("passes on Actions") and faults(p) == [], (result, p and faults(p))
    assert p["squareLabels"][0] == ["1", "2", "3", "4", "", "6"] and 5 not in {e["number"] for e in p["entries"]}
    assert p["unnumberedRuns"] == [{"x": 4, "y": 0, "direction": "down"}, {"x": 1, "y": 4, "direction": "down"}]
    assert "do not run 1 to 12" in filed(tmp_path, monkeypatch, TWOS, SKIPS, [[4, 1, "down"]])[0]
    bad = {**p, "unnumberedRuns": p["unnumberedRuns"][1:]}
    assert any("not the numbers 1, 2, 3" in why for why in faults(bad)), faults(bad)


def test_the_order_of_printed_numbers():
    order = reconstruct_grid.in_order
    assert order({(0, 0): 1, (0, 2): 2}) and order({(0, 0): 1, (0, 2): 3}, {(0, 1)}) and not order({(0, 0): 2}, {(0, 0)})
    assert not order({(0, 0): 1, (0, 2): 3}) and not order({(0, 0): 1, (0, 2): 3}, {(0, 3)}) and not order({(0, 0): 1, (0, 2): 4}, {(0, 1)})
    assert not order({(0, 0): 2, (0, 2): 1}, {(0, 1)}) and not order({(0, 0): 1, (0, 2): 1})


if __name__ == "__main__":
    _calls.run(globals())
