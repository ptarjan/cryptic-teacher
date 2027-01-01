"""A linked clue's count printed a bracket a light (Telegraph 10000, "(5, 10), (3, 10), (9, 6)")."""
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import file_typed_pages as ft
from _check import detailed_got as check, fails


def read(line):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "p.txt"
        path.write_text(line + "\n")
        return ft.typed_clues([path])[0]["1-across"]


got = read("A 1 , 18 & 33 Some celebration, fill them in (5, 10), (3, 10), (9, 6)")
check("a bracket a light is one count", got == ("(1, 18, 33) Some celebration, fill them in", "5,10,3,10,9,6"), got)
got = read("A 1 , 18 Some celebration (5, 10), (3, 10), (9, 6)")
check("brackets that do not match the label's lights stay on the words", got[1] == "9,6", got)
got = read("A 1 See (4), (5)")
check("with no label they stay on the words", got[1] == "5", got)
sys.exit(1 if fails else 0)
