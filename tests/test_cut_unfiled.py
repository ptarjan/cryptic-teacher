"""CUT_UNFILED: CUT_CLOSEUP's held file for a page with no corpus file is the page's unfiled copy (cut_held_path), the corpus file first;
the reread reason is due only for the pages of tools/data/cut_unfiled_pages.json read before its stamp. Pure, on a temp copy (plain script)."""
import importlib.util
import json
import os
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa

assert _path.__file__
here = os.path.dirname(os.path.abspath(__file__))
fails = 0


def same(label, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {label}: want {want!r}, got {got!r}")


old = fa.CROPS, dict(fa._HELD_PATH), fa.CUT_UNFILED
try:
    with tempfile.TemporaryDirectory() as tmp:
        fa.CROPS = Path(tmp)
        fa._HELD_PATH.clear()
        (Path(tmp) / "unfiled").mkdir()
        copy_at = Path(tmp) / "unfiled" / "telegraph-9999.json"
        same("no corpus file, no copy: none", None, fa.cut_held_path("telegraph", 9999))
        copy_at.write_text(json.dumps({"entries": []}))
        same("the unfiled copy stands for a page with no corpus file", copy_at, fa.cut_held_path("telegraph", 9999))
        same("a copy of another number is not it", None, fa.cut_held_path("telegraph", 9998))
        held = Path(tmp) / "telegraph-9999-filed.json"
        held.write_text("{}")
        fa._HELD_PATH["telegraph", 9999] = held
        same("the corpus file comes first", held, fa.cut_held_path("telegraph", 9999))
        fa._HELD_PATH["telegraph", 9999] = Path(tmp) / "gone.json"
        same("a corpus path with no file falls to the copy", copy_at, fa.cut_held_path("telegraph", 9999))
        fa.CUT_UNFILED = False
        same("switched off, the copy is not asked about", None, fa.cut_held_path("telegraph", 9999))
finally:
    fa.CROPS, fa.CUT_UNFILED = old[0], old[2]
    fa._HELD_PATH.clear()
    fa._HELD_PATH.update(old[1])

# CUT_COPY_WHOLE: a reading's cut clue takes the copy's whole clue, as the copy stands (keep_held_clues' TRIMMED_HELD had cut "this" out of it)
def grid_puzzle(pid, clues):
    ents = [{"number": n, "direction": "across", "length": 4, "position": {"x": 0, "y": n - 1}, "solution": "ABCD",
             "clue": {"text": t, "enumeration": "4"}} for n, t in clues]
    return {"id": pid, "number": 1, "dimensions": {"cols": 4, "rows": len(clues)}, "entries": ents,
            "source": {"acquiredBy": fa.TOOL}}


def clue_of(puzzle, n):
    return next(e["clue"]["text"] for e in puzzle["entries"] if e["number"] == n)


saved = fa.cuts_of, fa.cut_clues, fa.readers_of, fa.CUT_COPY_WHOLE, fa.line_ends_agree
try:
    whole = "If you turn it up this star might run through a Shakespearean scene"
    cutp = "If you turn it up run through a scene"
    other = "Sinning this to make an opportunity to play"
    copy_ = grid_puzzle("t-1", [(1, whole), (2, other)])
    fa.cuts_of = lambda key, p: []  # the readers show the copy's clue whole
    fa.cut_clues = lambda readers, p: []
    fa.readers_of = lambda key: []
    fa.line_ends_agree = lambda lines, number, text: True  # (the readers' line ends: below)
    verdict = {"cutClues": ["1-across"], "cutKey": "x_1"}
    read = grid_puzzle("t-1", [(1, cutp), (2, other)])
    same("a cut clue takes the copy's whole clue", ["1-across"], fa.whole_copy_laid(read, copy_, dict(verdict)))
    same("the clue is the copy's", whole, clue_of(read, 1))
    same("the clue not cut is left", other, clue_of(read, 2))
    read = grid_puzzle("t-1", [(1, "Quite another clue entirely"), (2, other)])
    same("a reading that is no run of the copy's clue keeps its words", [], fa.whole_copy_laid(read, copy_, dict(verdict)))
    read = grid_puzzle("t-1", [(1, cutp), (2, other)])
    same("no cut clue, nothing laid", [], fa.whole_copy_laid(read, copy_, {"cutKey": "x_1"}))
    fa.cuts_of = lambda key, p: ["1-across"]  # the readers show the copy's own clue cut as well
    same("a copy clue the readers show cut is not laid", [], fa.whole_copy_laid(read, copy_, dict(verdict)))
    fa.cuts_of = lambda key, p: []
    fa.CUT_COPY_WHOLE = False
    same("switched off, nothing is laid", [], fa.whole_copy_laid(read, copy_, dict(verdict)))
finally:
    fa.cuts_of, fa.cut_clues, fa.readers_of, fa.CUT_COPY_WHOLE, fa.line_ends_agree = saved

# the readers' lines must agree with the copy where they end (the last word of a line may be cut by the window, not another word)
def reader_line(words):
    return {7: [(words, [False] * len(words), words, False, None)]}


copy_text = "mathematical symbol in from a benefits result in belief"
same("two readers whose line ends like the copy's words agree", True,
     fa.line_ends_agree([reader_line(["mathematical", "symbol", "in", "fro"])] * 2, 7, copy_text))
same("readers printing another word where the copy has 'from' do not", False,
     fa.line_ends_agree([reader_line(["mathematical", "symbol", "in", "vegetabl"])] * 2, 7, copy_text))
same("one reader alone is no agreement", False,
     fa.line_ends_agree([reader_line(["mathematical", "symbol", "in", "fro"])], 7, copy_text))

# the reread reason
spec = importlib.util.spec_from_file_location("cut_unfiled", os.path.join(here, "..", "tools", "reasons", "20261231_2359_zzzzzzzzzzzz_cut_unfiled.py"))
reason = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reason)
pages = sorted(reason.PAGES)
same("pages are listed", True, len(pages) >= 10)
same("no row, not due", False, reason.due({}))
same("a page of the list read before the stamp is due", True,
     reason.due({"edition": pages[0], "inputs": "x", "readAt": "2026-12-01T00:00:00+00:00"}))
same("the same page read after the stamp is not due", False,
     reason.due({"edition": pages[0], "inputs": "x", "readAt": "2999-01-01T00:00:00+00:00"}))
same("another page is not due", False,
     reason.due({"edition": "GaleTelegraph1900UKEnglish/1900-01-01", "inputs": "x", "readAt": "2026-12-01T00:00:00+00:00"}))
print("ok" if not fails else f"{fails} failed")
assert not fails
