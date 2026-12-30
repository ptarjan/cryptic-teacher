#!/usr/bin/env python3
# An OCR'd clue's printedClue that rewords the feed's text by more than a misread, with no
# "Scan reads: " evidence, on a puzzle with no scan to read: the row is taken out and the clue
# withheld, so the rest of the puzzle's check goes on (12-20: 10 of 67 burn sessions lost 2-6
# checks of their bag to the stop, none had a crop).
#
#     python3 tests/test_drop_unread_reword.py
import json
import os
import shutil
import tempfile
from pathlib import Path
from unittest import mock
import _path  # puts tools/ on sys.path
import annotate_check as AC
import fetch_puzzle as F
import puzzle_io
from groups import entry_id
from _check import indented as check, fails
from _draft import step

tmp = Path(tempfile.mkdtemp())
try:
    data = tmp / "data"
    data.mkdir()
    for name in ("source_clue_wrong",):
        if AC.sharded_table.sharded(name):
            shutil.copytree(AC.DATA / name, data / name)
        else:
            shutil.copy(AC.DATA / f"{name}.json", data / f"{name}.json")
    src = F.puzzle_paths.find("times-18749")
    path = tmp / src.name
    shutil.copy(src, path)
    puzzle = puzzle_io.read_puzzle_file(path)
    a, b, c, d = (entry_id(e) for e in puzzle["entries"][:4])
    shown = puzzle["entries"][0]["clue"]["text"]
    reword = "Quite another set of words, nothing like it"
    pending = AC.default_input(path)

    def write():
        pending.write_text(json.dumps({
            a: {"def": "d", "printedClue": [reword, "OCR misread: the OCR read test words"]},
            b: {"def": "d", "printedClue": ["Q" + puzzle["entries"][1]["clue"]["text"], "OCR misread: one letter"]},
            c: {"withheld": "faulty", "printedClue": [reword, "OCR misread: the OCR read test words"]},
            d: {"def": "d", "printedClue": [reword, "Scan reads: the crop shows these words"]},
        }))

    real, real_away = AC.scan_state, AC.downloads.away
    try:
        AC.downloads.away = lambda: False             # CI has no media disk
        AC.scan_state = lambda p: (None, False)       # a crop may exist: nothing is decided here
        write()
        check("with a crop to look at, nothing is taken out", step("drop_unread_rewords", path, pending, data) == [])
        with mock.patch.dict(os.environ, {AC.SCAN_AT_HOME_ENV: puzzle["id"], "CT_NO_PAGE_IMAGE": "1"}):
            check("home has the page: no certain none", real(puzzle) == (None, False))
            step("drop_unread_rewords", path, pending, data)
            away = json.loads(pending.read_text())[a]
            check("such a clue is withheld to be read off the page at home, never as having no image",
                  away["recheck"] == puzzle_io.RECHECK_SCAN and "no page image" not in away["withheld"])
            unread = json.loads(pending.read_text())[d]
            check("nor can a run without the page have read it: a row citing the scan goes the same way, its reading kept",
                  unread.get("recheck") == puzzle_io.RECHECK_SCAN and repr(reword) in unread["withheld"])
            with mock.patch("scan_crop.lent", lambda pid: [Path("x.png")]):
                write()
                check("a run lent the page's pictures can read them: nothing is decided for it",
                      not AC.page_out_of_reach(puzzle) and step("drop_unread_rewords", path, pending, data) == [])
        write()
        AC.downloads.away = lambda: True
        done = step("drop_unread_rewords", path, pending, data)
        left = json.loads(pending.read_text())
        check("at home with the media disk away it is withheld to be read again, a row citing the scan left alone",
              f"{a} withheld in {pending.name}" in done and left[a]["recheck"] == puzzle_io.RECHECK_SCAN
              and "printedClue" in left[d])
        AC.downloads.away = lambda: False
        AC.scan_state = lambda p: (None, True)        # certain: no page image
        write()
        check("the reword is withheld, a withheld clue loses its row",
              step("drop_unread_rewords", path, pending, data) == [
                  f"{a} withheld in {pending.name}", f"{c} taken out of the withheld clue in {pending.name}"])
    finally:
        AC.scan_state, AC.downloads.away = real, real_away
    left = json.loads(pending.read_text())
    check("its entry is withheld with the clue and the reading quoted, not a bare null",
          list(left[a] or {}) == ["withheld"] and repr(shown) in left[a]["withheld"] and repr(reword) in left[a]["withheld"])
    check("a withheld clue keeps its word, loses only the row", left[c] == {"withheld": "faulty"})
    check("a one-letter mend stays", "printedClue" in left[b] and left[b]["def"] == "d")
    check("a row citing the scan stays", "printedClue" in left[d])
    check("the clue's text is untouched", puzzle_io.read_puzzle_file(path)["entries"][0]["clue"]["text"] == shown)
    filed, err = AC.file_rows(path, pending, data)
    check("what is left files without a stop", err is None or "not a reword" not in err)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
raise SystemExit(1 if fails else 0)
