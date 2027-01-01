"""A daily page that numbers none of its clues, some lights holding the preamble's own italics (Telegraph 17629)."""
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import file_typed_pages as ft
import sys
from _check import detailed_got as check, fails

PREAMBLE = ('He said "the _Battle of France_ is over. _I expect/that._" The words in italics, divided as above, '
            "are to be fitted into the solution square.")

check("the italics' letters are the entered words' lengths", ft.fitted_lengths(PREAMBLE) == [14, 7, 4],
      ft.fitted_lengths(PREAMBLE))
check("italics with no order to enter them give none", ft.fitted_lengths("_Battle of France_ is over.") == [])


def run(lengths, note=PREAMBLE):
    with tempfile.TemporaryDirectory() as tmp:
        folders = {name: Path(tmp) / name for name in ("a", "b")}
        for folder in folders.values():
            folder.mkdir()
            (folder / "p.txt").write_text("")
            (folder / "p.loose").write_text("# CLUES\n- Prop guy? (4)\n- One in a school (7)\n")
            (folder / "p.note.txt").write_text(f"preamble: {note}\n")
        copy_ = {"entries": [{"length": n, "clue": {"lines": []}} for n in lengths]}
        return ft.daily_loose(copy_, folders, {}, "p")


puzzle, why = run([4, 7, 14, 7, 4])
check("lines and italics that fill the lights file them all loose", why is None and puzzle["looseClues"]
      and len(puzzle["offGrid"]) == 2 and all(e["clue"] == {"lines": []} for e in puzzle["entries"]), why)
puzzle, why = run([4, 7, 14, 7, 5])
check("a light neither accounts for holds the page", puzzle is None and why.startswith("held: loose clues"), why)
puzzle, why = run([4, 7, 14, 7, 4], note="")
check("no preamble holds the page", puzzle is None and "preamble" in why, why)
sys.exit(1 if fails else 0)
