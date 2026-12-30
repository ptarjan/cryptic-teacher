#!/usr/bin/env python3
# A light the page heads three linked clues at gives them all to the filer.
#
#     python3 tests/test_three_clues_one_light.py
#
# Guardian 20,514 prints "3,4,16,10", "3,4,21,10" and "3,4,24,10" at 3 down, and 10 across, which ends all three, has
# its own clue as "10,23". split_shared() takes one line a call, the last, and shared_lights() lets a second clue take
# a light with its own clue only where the first clue takes it too.
import tempfile
from pathlib import Path

import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed


LINES = ["D 3,4,16,10 Hush! (4,4,5,4)", "D 3,4,21,10 Don't risk getting wounded (4,4,4,4)",
         "D 3,4,24,10 Don't reduce speed (4,4,4,4)", "A 16 See 3"]
CELLS = {"3-down": 4, "4-down": 4, "16-across": 5, "21-across": 4, "24-down": 4, "10-across": 4, "23-down": 4}
CLUES = {"16-across": ("See 3", None), "21-across": ("See 3", None), "24-down": ("See 3", None),
         "10-across": ("County, river, and city of old in heavy shower", "8")}


def folders_of(root, lines):
    out = {}
    for name in ("one", "two"):
        out[name] = root / name
        out[name].mkdir(parents=True)
        (out[name] / "cryptic-9.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def test_each_call_takes_the_last_line():
    with tempfile.TemporaryDirectory() as tmp:
        now, told = folders_of(Path(tmp) / "in", LINES), []
        while True:
            now, taken = typed.split_shared(now, "cryptic-9", Path(tmp) / "out")
            if not taken:
                break
            told.append(taken["one"]["3-down"][0])
        assert [t.split(") ")[1] for t in told] == ["Don't reduce speed", "Don't risk getting wounded"], told
        assert (now["one"] / "cryptic-9.txt").read_text(encoding="utf-8").splitlines() == [LINES[0], LINES[3]]


def test_three_lines_with_the_same_links_hold():
    with tempfile.TemporaryDirectory() as tmp:
        folders = folders_of(Path(tmp) / "in", [*LINES[:2], "D 3,4,21,10 Other words (4,4,4,4)"])
        assert typed.split_shared(folders, "cryptic-9", Path(tmp) / "out") == (folders, {})


def test_a_tail_with_its_own_clue_only_beside_the_first():
    second = {"3-down": ("(3, 4, 21, 10) Don't risk getting wounded", "4,4,4,4")}
    assert typed.shared_lights(second, CLUES, CELLS)[0] is None
    got, why = typed.shared_lights(second, CLUES, CELLS, {"3-down": ["3-down", "4-down", "16-across", "10-across"]})
    assert why is None
    assert got[0][0]["lights"] == [(3, "down"), (4, "down"), (21, "across"), (10, "across")]


if __name__ == "__main__":
    _calls.run(globals())
