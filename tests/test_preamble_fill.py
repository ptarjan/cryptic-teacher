"""PREAMBLE_CARRY / PREAMBLE_FILL: a printed note read by one window survives the window that wins, and reaches a held file lacking one."""
import json
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f": want {want!r}, got {got!r}"))
    fails += 0 if ok else 1


def entry(n, direction, x, y, length):
    return {"number": n, "direction": direction, "position": {"x": x, "y": y}, "length": length}


def puzzle(preamble=None, entries=None):
    p = {"dimensions": {"cols": 3, "rows": 3},
         "entries": entries or [entry(1, "across", 0, 0, 3), entry(1, "down", 0, 0, 3)],
         "source": {"acquiredBy": fa.TOOL}}
    if preamble:
        p["preamble"] = preamble
    return p


# carry_preamble: the winner without a note takes the first one another window read.
win_v, win_p = {"cropFrom": "gutter"}, puzzle()
fa.carry_preamble(win_v, win_p, [({}, None), ({"preamble": "Note A"}, puzzle("Note A")), ({"preamble": "Note B"}, puzzle("Note B"))])
check("a winner without a note takes the first window's, on puzzle and verdict", ("Note A", "Note A"),
      (win_p.get("preamble"), win_v.get("preamble")))
win_v, win_p = {}, puzzle()
fa.carry_preamble(win_v, win_p, [({}, puzzle()), ({}, puzzle("Note A")), ({}, puzzle("Note B"))])
check("the first window that found one wins", "Note A", win_p.get("preamble"))
win_v, win_p = {"preamble": "Mine"}, puzzle("Mine")
fa.carry_preamble(win_v, win_p, [({}, puzzle("Other"))])
check("a note the winner read stands", ("Mine", "Mine"), (win_p["preamble"], win_v["preamble"]))
win_v, win_p = {}, puzzle()
fa.carry_preamble(win_v, win_p, [(win_v, win_p), ({}, puzzle())])
check("no window with a note leaves none", (None, None), (win_p.get("preamble"), win_v.get("preamble")))
fa.carry_preamble({}, None, [({}, puzzle("Note A"))])
check("a refused winner (no puzzle) is left alone", True, True)

# preamble_filled: a held file of this tool's on the same grid with no note takes the reading's.
with tempfile.TemporaryDirectory() as td:
    held = Path(td) / "held.json"

    def fill(old, new):
        held.write_text(json.dumps(old))
        return fa.preamble_filled(new, held)

    got = fill(puzzle(), puzzle("Note A"))
    check("an empty held preamble is filled", "Note A", got and got.get("preamble"))
    check("... the rest of the held file is kept", puzzle()["entries"], got and got["entries"])
    check("a held preamble is left", None, fill(puzzle("Held note"), puzzle("Note A")))
    check("a different grid is left", None, fill(puzzle(), puzzle("Note A", [entry(1, "across", 0, 0, 2), entry(1, "down", 0, 0, 3)])))
    check("a reading with no note fills nothing", None, fill(puzzle(), puzzle()))
    other = puzzle()
    other["source"] = {"acquiredBy": "someone-else"}
    check("another tool's file is left", None, fill(other, puzzle("Note A")))

raise SystemExit(1 if fails else 0)
