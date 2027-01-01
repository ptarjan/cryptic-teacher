"""A daily page that numbers none of its clues, some lights holding the preamble's own italics (Telegraph 17629)."""
import tempfile
from pathlib import Path
from unittest import mock

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa
import file_typed_pages as ft
import source_rows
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

# An Independent jigsaw (7811) numbers and letters no clue: its lines are the lights one for one and go wherever they will
JIGSAW = "The answers, which must be fitted in jigsaw-wise, spell out a planted message."
LINES = ("- Prop guy? (4)", "- One in a school (4)", "- Planted third (2,1)", "- Planted fourth (3)")


def jigsaw(lines=LINES, note=JIGSAW, other=None):
    """(the looseClues puzzle, what unlabelled_jigsaw makes of it) of a 4x3 ring whose four lights are 4, 4, 3 and 3 long."""
    lights = (("across", 0, 0, 4), ("across", 0, 2, 4), ("down", 0, 0, 3), ("down", 3, 0, 3))
    with tempfile.TemporaryDirectory() as tmp:
        folders = {name: Path(tmp) / name for name in ("a", "b")}
        for folder, typed in zip(folders.values(), (lines, other or lines)):
            folder.mkdir()
            (folder / "p.txt").write_text("")
            (folder / "p.loose").write_text("\n".join(typed) + "\n")
            (folder / "p.note.txt").write_text(f"preamble: {note}\n")
        copy_ = {"id": "independent-1", "number": 1, "series": "independent", "name": "No 1", "date": "2011-01-01",
                 "source": {"url": "https://example.org/1"}, "dimensions": {"cols": 4, "rows": 3},
                 "entries": [{"number": n, "direction": way, "length": size, "position": {"x": x, "y": y}, "clue": {"lines": []}}
                             for n, (way, x, y, size) in enumerate(lights, 1)]}
        puzzle, why = ft.daily_loose(copy_, folders, {}, "p")
        return puzzle, ft.unlabelled_jigsaw(puzzle, "tools/file_archive_org_puzzles.py") if puzzle else why


puzzle, (record, why) = jigsaw()
check("unlabelled clues under a jigsaw's rule are its clues, unplaced, over the blank diagram", why is None
      and record["cluesUnplaced"] and record["grid"] == ["....", ".##.", "...."]
      and [c["clue"]["text"] for c in record["clues"]["unplaced"]] == ["Prop guy?", "One in a school", "Planted third", "Planted fourth"]
      and [c["length"] for c in record["clues"]["unplaced"]] == [4, 4, 3, 3], (record, why))
for what, given in (("a preamble that sends no answer anywhere", {"note": "Each planted answer has a letter to spare."}),
                    ("a labelled line", {"lines": ("- [A] Prop guy? (4)", *LINES[1:])}),
                    ("a list under a title", {"lines": ("# PLANTED", *LINES)})):
    puzzle, got = jigsaw(**given)
    check(f"{what} is no unlabelled jigsaw", puzzle is not None and got is None, got)
for what, given in (("a count that is no light's", {"lines": (*LINES[:3], "- Planted fourth (4)")}),
                    ("a clue with no count", {"lines": (*LINES[:3], "- Planted fourth")}),
                    ("a clue short of the lights", {"lines": LINES[:3]}),
                    ("readers who differ on a clue", {"other": (*LINES[:3], "- Planted last (3)")})):
    puzzle, got = jigsaw(**given)
    check(f"{what} holds the page", puzzle is None and got.startswith("held"), got)
# A lone letter the page does print ("not x according to subject") stands where a row says a crop showed the clue so, and there alone
STRAY = "Planted, not x according to subject"
lines = (*LINES[:3], f"- {STRAY} (3)")
puzzle, _ = jigsaw(lines=lines)
check("a lone letter no crop was seen to print holds the page", "a stray letter" in (ft.loose_suspect(fa, puzzle) or ""), puzzle)
with mock.patch.dict(source_rows.PRINTED_LETTERS):
    source_rows.see_print("independent-1", "4-down", STRAY, "a crop of the clue")
    puzzle, (record, why) = jigsaw(lines=lines)
    check("one a crop was seen to print files", ft.loose_suspect(fa, puzzle) is None and why is None, (puzzle, why))
    check("and the record keeps it as printed, on that clue alone",
          [c["clue"].get("asPrinted") for c in record["clues"]["unplaced"]] == [None, None, None, ["x"]], record)
    puzzle, _ = jigsaw(lines=(*LINES[:3], "- Planted, not x according to object (3)"))
    check("the row speaks for no other words", "a stray letter" in (ft.loose_suspect(fa, puzzle) or ""), puzzle)
source_rows._seen_texts.cache_clear()
sys.exit(1 if fails else 0)
