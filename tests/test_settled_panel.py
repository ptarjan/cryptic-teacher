"""tools/settled_grid.py: a panel of open squares in no light, typed as blocks, passes the picture check where the page's `blank` records
it, and nowhere else."""
import _path  # puts tools/ on sys.path

import json

import _calls
import settled_grid as sg

ROWS = [".....", ".###.", ".###.", ".###.", "....."]
PANEL = [".....", ".sss.", ".sss.", ".sss.", "....."]


def why(folder, rows, blank):
    (folder / "m.json").write_text(json.dumps([{"rows": ["....."] * 5, "lattice": [[1], [1]]}]))
    clues = {k: ("a clue", str(len(cells))) for k, cells in sg.lights_named(rows, {}).items()}
    return sg.checked({"id": "listener-1", "rows": rows, "by": "x", "evidence": ["seen"], "folder": folder, "method": "picture", "file": "m.json"},
                      [clues], blank=blank)[1]


def test_a_recorded_panel_is_no_block(tmp_path):
    assert why(tmp_path, ROWS, PANEL) is None and why(tmp_path, ROWS, [row.replace("s", "o") for row in PANEL]) is None


def test_nothing_else_is_forgiven(tmp_path):
    beside = ["#....", *ROWS[1:]]
    for rows, blank in ((ROWS, None), (ROWS, [*PANEL[:2], ".s.s.", *PANEL[3:]]), (ROWS, PANEL[:4]), (beside, PANEL)):
        assert "blocks are not as measured" in why(tmp_path, rows, blank), (rows, blank)


if __name__ == "__main__":
    _calls.run(globals())
