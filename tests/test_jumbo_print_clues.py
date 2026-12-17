"""PRINT_FIX of tools/gale_jumbo_read.py: a clue a person read off a Times Jumbo page's print by eye
(tools/data/jumbo_print_clues.json) is laid on its light in every read, replacing what the readers laid; its count must fill the
light; a page of the table left not whole is due once (plain script, no OCR, pure functions)."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import dashes
import gale_jumbo_read as gj
import quotes

LENGTHS = {"1-down": 9, "2-down": 5, "8-down": 10, "3-across": 4}

# --- print_laid: a blank light gets the printed clue, its count taken off the text
gj._PRINT_CLUES = {891: {"1-down": "With dressing that's tight (9)"}}
laid, blank, put = gj.print_laid(891, {"1-down": ("", None, None)}, {"1-down": gj.UNLAID, "2-down": "x"}, LENGTHS)
assert laid["1-down"] == ("With dressing that's tight", "9", None), laid
assert blank == {"2-down": "x"} and put == {"1-down"}, (blank, put)

# --- the print replaces a clue the readers laid wrong, and keeps the light's linked group
laid, blank, put = gj.print_laid(891, {"1-down": ("Non-representational art form", None, ["1-down", "2-down"])}, {}, LENGTHS)
assert laid["1-down"] == ("With dressing that's tight", "9", ["1-down", "2-down"]), laid
assert put == {"1-down"}

# --- another puzzle's number, or a light the grid lacks, lays nothing
assert gj.print_laid(892, {}, {"1-down": gj.UNLAID}, LENGTHS) == ({}, {"1-down": gj.UNLAID}, set())
gj._PRINT_CLUES = {891: {"13-down": "Party (3)"}}
assert gj.print_laid(891, {}, {}, LENGTHS) == ({}, {}, set())

# --- a count that does not fill the light, or none at all, lays nothing and says why
gj._PRINT_CLUES = {891: {"1-down": "With dressing that's tight (8)", "2-down": "Whole count lost"}}
laid, blank, put = gj.print_laid(891, {"1-down": ("kept", "9", None)}, {}, LENGTHS)
assert laid == {"1-down": ("kept", "9", None)} and not put, (laid, put)
assert "(8)" in blank["1-down"] and blank["2-down"] == gj.NO_PRINT_COUNT, blank

# --- a hyphenated or word-parted count is its total
gj._PRINT_CLUES = {1: {"8-down": "Make nothing of one new girl I go out with (3,7)"}}
laid, _, put = gj.print_laid(1, {}, {}, LENGTHS)
assert laid["8-down"][1] == "3,7" and put == {"8-down"}, laid

# --- the stamp: a not whole page of the table is due until it is read at PRINT_FIX
gj._PRINT_CLUES = {891: {"1-down": "With dressing that's tight (9)"}}
row = {"file": "x.pdf", "number": 891, "version": gj.VERSION}
assert gj.print_due(row)
assert not gj.print_due({**row, "printFix": gj.PRINT_FIX})
assert not gj.print_due({**row, "whole": True})
assert not gj.print_due({**row, "number": 892})
assert not gj.print_due({**row, "refused": "no grid on the page"})
assert not gj.print_due({**row, "failed": "crashed: x"})
assert not gj.read_done(row)

# --- the committed table: every light and clue is well formed, and every clue's count is its own
gj._PRINT_CLUES = None
table = json.loads(gj.PRINT_FILE.read_text())
assert {891, 984, 1001, 779} <= {int(n) for n in table}, sorted(table)
for number, lights in table.items():
    for lid, printed in lights.items():
        assert re.fullmatch(r"\d{1,2}-(?:across|down)", lid), (number, lid)
        text, enum = gj.fa.enumeration.split(printed)
        assert text and enum, (number, lid, printed)
        assert printed == dashes.normal(quotes.straight(printed)), (number, lid, "not in the house spelling")
assert gj.print_clues()[891]["1-down"] == "With dressing that's tight (9)"  # 891 holds more printed lights since ed7359cb2ce
print("ok")
