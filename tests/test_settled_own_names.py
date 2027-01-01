"""tools/settled_grid.own_names: a page whose clues name its squares, and no light, settled by two readings of its rows and of what its
squares print. Made-up grid."""
import _path  # puts tools/ on sys.path

import functools
import sys
import tempfile
from pathlib import Path

import settled_grid as sg
import typed_forms
from _check import detailed as check, fails

ROWS = ["....", ".#..", "...."]
NAMES = [["a", 0, 1], ["B", 1, 0], ["7", 2, 3]]
AT = {(0, 1): "a", (1, 0): "B", (2, 3): 7}


def settled(files=("a.grid", "b.grid"), typed=ROWS, names=NAMES, held=AT, rows=ROWS, **line):
    """own_names of ROWS and NAMES settled by `files`, the second holding `typed` and beside it `names`."""
    with tempfile.TemporaryDirectory() as tmp:
        for name, grid, printed in (("a", ROWS, NAMES), ("b", typed, names)):
            Path(tmp, f"{name}.grid").write_text("\n".join(grid) + "\n")
            if printed:
                Path(tmp, f"{name}.numbers").write_text("".join(f"{n} {y} {x}\n" for n, y, x in printed))
        return sg.own_names({"id": "listener-1", "rows": ROWS, "numbers": NAMES, "by": "one", "evidence": ["seen"], "method": "readings",
                             "files": list(files), "folder": Path(tmp), **line}, rows, held, (),
                            functools.partial(typed_forms.numbers_of, pairs=True))


def refuses(name, words, **how):
    got, why = settled(**how)
    check(name, got is None and words in (why or ""), why)


got, why = settled()
check("two alike readings settle it", why is None and got["rows"] == ROWS and got["numbers"] == AT, why)
refuses("one reading twice", "two .grid files", files=("a.grid", "a.grid"))
refuses("a reading with other rows", "two .grid files", typed=ROWS[:-1] + [".#.."])
refuses("a reading with another name", "printed names", names=[["a", 0, 1], ["B", 1, 0], ["1", 2, 3]])
refuses("a reading with a name elsewhere", "printed names", names=[["a", 0, 2], *NAMES[1:]])
refuses("a reading with no names beside it", "printed names", names=None)
refuses("readers' files with other names", "printed names", held={**AT, (2, 3): 1})
refuses("readers' files with other rows", "not the rows", rows=ROWS[:-1] + [".#.."])
refuses("a line that says no names", "what its squares print", numbers=[])
refuses("counts for evidence", "files alone", method="counts")
refuses("nobody named", "who settled", by="")
sys.exit(1 if fails else 0)
