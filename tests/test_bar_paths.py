"""Lights that run from their numbers by the way and count typed, whatever bars they cross (`lightsCrossBars`, tools/bar_paths.py):
laid alike by two readers' lists on a grid both read, and kept to a page whose preamble says so."""
import copy
import functools

import _calls
import _path  # puts tools/ on sys.path
import apply_solution
import bar_paths
import file_typed_pages as typed
import groups
import puzzle_integrity
import puzzle_tags
import settled_grid

ROWS = ["r...", "....", "b..."]
AT = {(0, 0): 1, (0, 3): 2, (1, 3): 3, (2, 0): 4}
SAYS = ("Numbered clues are given to words which begin in the correspondingly numbered squares and run horizontally or "
        "vertically as indicated (A = across, B = back, D = down, U = up).")
CLUES = {"1-across": ("Over the bar", "3"), "2-down": ("Down the side", "3"), "3-across": ("See 4", "2"), "4-across": ("(4, 3B) The foot", "6")}
NAMES = {"1-across": "1A.", "2-down": "2D.", "3-across": "3B.", "4-across": "4A. + 3B."}
WANT = {"1-across": [(0, 0), (0, 1), (0, 2)], "2-down": [(0, 3), (1, 3), (2, 3)], "3-across": [(1, 3), (1, 2)],
        "4-across": [(2, 0), (2, 1), (2, 2), (2, 3)]}


def checked(folder, rows=ROWS, other=None, lists=(CLUES, CLUES), names=NAMES, **line):
    for name, grid in (("one", rows), ("two", other or rows)):
        (folder / name).write_text("\n".join(grid) + "\n")
    return settled_grid.checked({"id": "listener-1", "rows": rows, "by": "two readers", "evidence": ["seen"], "folder": folder, "method": "readings",
                                 "files": ["one", "two"], "numbers": [[n, y, x] for (y, x), n in AT.items()], **line}, list(lists), preamble=SAYS,
                                run=functools.partial(typed.counted_alike, list(lists), names))


def test_the_counts_lay_the_lights_and_both_readers_must_agree(tmp_path):
    assert typed.lights_by_count(ROWS, AT, CLUES, NAMES)[:2] == (WANT, {"4-across": ["4-across", "3-across"]})
    got, why = checked(tmp_path)
    assert why is None and got["rows"] == ROWS
    longer = {**CLUES, "1-across": ("Over the bar", "4")}
    plain = ["....", *ROWS[1:]]
    for bad, said in ((checked(tmp_path, lists=(CLUES, longer)), "different lights"), (checked(tmp_path, lists=(CLUES,)), "two typed lists"),
                      (checked(tmp_path, other=plain), "evidence is not there"), (checked(tmp_path, rows=plain), "crosses a bar"),
                      (checked(tmp_path, method="counts"), "two readings"),
                      (checked(tmp_path, names={**NAMES, "1-across": "1B."}), "runs off the grid")):
        assert bad[0] is None and said in bad[1], bad


def test_a_puzzle_has_the_key_only_where_its_page_says_so_and_a_light_crosses_a_bar():
    p, why = typed.line_puzzle(ROWS, AT, {k: {"text": text} for k, (text, _) in CLUES.items()}, SAYS, CLUES, {}, None, NAMES)
    assert why is None and p["lightsCrossBars"] is True and p["lightPaths"] == "line"
    assert [e["label"] for e in p["entries"]] == ["1A", "3B", "4A", "2D"]

    def faults(rows=ROWS, **keys):
        q = {**copy.deepcopy(p), **keys}
        return bar_paths.faults(q, rows, [[(y, x) for x, y in groups.cells(e)] for e in q["entries"]])
    assert not faults()
    assert "goes with" in faults(lightPaths="listed")[0] and "preamble" in faults(preamble="Words.")[0]
    assert "no light crosses" in faults(rows=["...."] * 3)[0] and faults(lightsCrossBars=False)
    assert not bar_paths.faults({}, None, [])
    assert "lightsCrossBars" in puzzle_tags.KEY_TAGS["puzzle"]


# A 4 by 4 corridor round four black squares: twelve squares, for four words of five letters that each share two.
RING = ["....", ".##.", ".##.", "...."]
CHAIN = ("A continuous chain of four words is to be entered in the diagram so as to proceed clockwise in the peripheral squares. "
         "The last two letters of each word in the chain serve in the diagram as the first two letters of the next word. ")
WORDS = [{"label": k, "clue": {"text": f"Word {k}", "enumeration": "5"}} for k in "ABCD"]
EDGE = [(0, 0), (0, 1), (0, 2), (0, 3), (1, 3), (2, 3), (3, 3), (3, 2), (3, 1), (3, 0), (2, 0), (1, 0)]


def test_a_closed_chain_is_the_unclued_light_that_fills_the_corridor_between_the_bars():
    light, why = bar_paths.chain_light(RING, CHAIN, WORDS)
    assert why is None and [(c["y"], c["x"]) for c in light["cells"]] == EDGE
    for rows, says, lines in ((RING, "Words.", WORDS), (RING, CHAIN, WORDS[:3]), (["....", "....", ".##.", "...."], CHAIN, WORDS),
                              (["r...", *RING[1:]], CHAIN, WORDS),
                              (RING, CHAIN, [*WORDS[:3], {"label": "D", "clue": {"text": "Word D", "enumeration": "6"}}])):
        assert bar_paths.chain_light(rows, says, lines)[0] is None, (rows, says)


def test_the_chain_crosses_the_lights_and_without_its_preamble_the_page_is_refused():
    """The rule that every light is crossed is not relaxed: the lights of such a page cross its chain, which is a light."""
    rows = ["bb", ".."]
    entries = [{"number": n, "direction": "down", "position": {"x": n - 1, "y": 0}, "length": 2, "label": f"{n}D",
                "clue": {"text": "Clue", "enumeration": "2"}, "solution": None} for n in (1, 2)]
    ring = [{"x": x, "y": y} for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
    p = {"id": "listener-1", "dimensions": {"cols": 2, "rows": 2}, "bars": rows, "lightPaths": "line", "lightsCrossBars": True,
         "entries": entries, "unclued": [{"cells": ring}]}
    assert not [f for f in apply_solution.check_geometry(p) if "crossing nothing" in f]
    bare = {k: v for k, v in p.items() if k != "unclued"}
    assert len([f for f in apply_solution.check_geometry(bare) if "crossing nothing" in f]) == 2

    q = {**p, "looseClues": True, "offGrid": WORDS, "preamble": CHAIN + SAYS, "unclued": [{"cells": [{"x": x, "y": y} for y, x in EDGE]}]}
    assert bar_paths.chained(q) and not puzzle_integrity.loose_faults(q)
    for bad in ({**q, "preamble": SAYS}, {k: v for k, v in q.items() if k != "lightsCrossBars"}, {k: v for k, v in q.items() if k != "unclued"}):
        assert not bar_paths.chained(bad) and "drop the flag" in puzzle_integrity.loose_faults(bad)[0]
    assert any("no unclued light" in f for f in bar_paths.faults({**q, "unclued": [{"cells": ring}]}, RING, []))
    assert not any("no unclued light" in f for f in bar_paths.faults(q, RING, []))


if __name__ == "__main__":
    _calls.run(globals())
