"""tools/settled_grid.parted: a grid in parts settled by two .grid files that are the readers' own rows. Made-up grid."""
import _path  # puts tools/ on sys.path

import tempfile
from pathlib import Path

import settled_grid as sg

ROWS = ["..r...", "......", "bbbbbb", "..r..."]


def settled(files=("a.grid", "b.grid"), typed=ROWS, **line):
    """Why `parted` refuses ROWS settled by `files`, the second holding `typed`, or None."""
    with tempfile.TemporaryDirectory() as tmp:
        for name, rows in (("a", ROWS), ("b", typed)):
            Path(tmp, f"{name}.grid").write_text("\n".join(rows) + "\n")
        return sg.parted({"id": "listener-1", "rows": ROWS, "by": "one", "evidence": ["seen"], "method": "readings",
                          "files": list(files), "folder": Path(tmp), **line}, ROWS, ())[1]


assert settled() is None
assert "two .grid files" in settled(files=("a.grid", "a.grid"))
assert "two .grid files" in settled(typed=ROWS[:-1] + ["......"])
assert "files alone" in settled(method="counts")
assert "not the rows" in settled(rows=ROWS[:-1] + ["......"])
assert "who settled" in settled(evidence=[])
print("OK")
