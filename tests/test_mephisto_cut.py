#!/usr/bin/env python3
# Does tools/gale_mephisto_read.py refuse to file a Mephisto with a blank clue or a list cut at one edge
# (clue_cutoff.cut_columns), while a list whose printed counts alone were not read still files?
#
#     python3 tests/test_mephisto_cut.py
#
# A fake HOME and temp folders: no OCR, no ~/.cache, nothing filed.
import _path  # puts tools/ on sys.path
import atexit
import os
import shutil
import sys
import tempfile
tmp = tempfile.mkdtemp()
atexit.register(shutil.rmtree, tmp, True)
os.environ["HOME"] = tmp

from pathlib import Path
import clue_cutoff
import fetch_puzzle
import gale_mephisto_read as gm
import gale_read
from _check import want_got_expected as check, fails


def puzzle(across, down):
    """A reading whose clues are (text, counted) pairs; a text of None is a clue filed missing."""
    entries = []
    for way, clues in (("across", across), ("down", down)):
        for n, (text, counted) in enumerate(clues, 1):
            clue = {"missing": True} if text is None else {"text": text, "enumeration": "5", **({} if counted else {"countFrom": "grid"})}
            entries.append({"number": n, "direction": way, "clue": clue})
    return {"id": "mephisto-1", "entries": entries}


whole = [("Spell the end of this colour", True), ("Gong which is struck", True), ("This appears every Christmas", True)]
cut = [("Combination of cards which are hon", False), ("Trick played by a silly blighter in v", False),
       ("When young sea-trout come to the", False), ("Tie ruined in a way which is simple", False)]
got = clue_cutoff.cut_columns(puzzle(whole, cut))
check("every countless clue of a cut list is named, one ending whole too", ["1-down", "2-down", "3-down", "4-down"], sorted(got))
# counts not read, texts whole: words a clue can end on ("this", "over", "with")
countless = [("Police by reason of this", False), ("A tinware firm comes up with", False), ("Carry the maiden over", False),
             ("Such a high voice makes one a butt!", False)]
check("counts alone unread is no cut", {}, clue_cutoff.cut_columns(puzzle(whole, countless)))
check("one broken ending is no cut", {}, clue_cutoff.cut_columns(puzzle(whole, [cut[2], *countless[:3]])))
check("a list that kept most counts is not cut", {}, clue_cutoff.cut_columns(puzzle(whole, [*cut[1:3], *whole])))
check("punctuation ends a clue", False, clue_cutoff.broken_off("What a letter, a!"))
check("a fragment that is no word", True, clue_cutoff.broken_off("A taxiarch, Greek type, showing inabilit"))

blank = puzzle([whole[0], (None, False)], whole)
check("a blank clue is a filing fault", ["2-across"], sorted(gm.filing_faults(blank)))
check("a whole reading has none", {}, gm.filing_faults(puzzle(whole, whole)))

# --- the page's unit: a reading held back writes no new file and its row is not whole
target = Path(tmp) / "mephisto-1.json"
fetch_puzzle.puzzle_path = lambda series, number: target
filed = []
gale_read.file_whole = lambda p, v, *a: filed.append("whole")
gale_read.file_unreadable = lambda p, v, *a: filed.append("unreadable")


def unit(reading, is_whole):
    rows = []
    filed.clear()
    gale_read.read_unit("GALE_X.pdf", None, lambda: ({"file": "GALE_X.pdf", "number": 1, "whole": is_whole, "version": gm.VERSION}, reading),
                        rows.append, gm.VERSION, gm.TOOL, gm.SERIES, row=lambda v: gm.stamped(v, Path(tmp)), refuse=gm.filing_faults)
    return rows[-1]


row = unit(puzzle(whole, cut), True)
check("a cut reading is not filed", [], filed)
check("nor called whole", (False, ["1-down", "2-down", "3-down", "4-down"]), (row["whole"], sorted(row["heldBack"])))
check("it is done at this CUT_FIX", True, gm.read_done(row))
check("and due at the next", False, gm.read_done({**row, "cutFix": gm.CUT_FIX - 1}))
unit(blank, False)
check("a reading with a blank clue is not filed short", [], filed)
unit(puzzle(whole, whole), True)
check("a whole reading files", ["whole"], filed)
target.write_text("{}")
row = unit(blank, False)
check("a held puzzle still takes the reading's other clues", (["unreadable"], ["2-across"]), (filed, row["unproven"]))

sys.exit(1 if fails else 0)
