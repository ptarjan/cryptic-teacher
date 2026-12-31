#!/usr/bin/env python3
# The waiver for printed keyboard symbols in grid squares (Genius 185): only a
# puzzle whose preamble explains them or whose crossing answers both give them, only the fixed set, and only as an
# alteration that puts each symbol where a word it names stood.
#
#     python3 tests/test_symbols_waiver.py
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
import _path  # puts tools/ on sys.path
os.chdir(REPO)
import source_rows
import apply_solution
import puzzle_integrity
from _check import got_want_below as same, fails


PRE = "These must be adjusted so that each square contains only one character."
WAIVED = {"id": "themed-1", "symbols": True, "preamble": PRE}
same("flag + preamble: symbols allowed", source_rows.is_grid_answer("RE#ED", WAIVED), True)
same("the flag alone allows them", source_rows.is_grid_answer("RE#ED", {"symbols": True}), True)
same("preamble without flag: refused", source_rows.is_grid_answer("RE#ED", {"preamble": PRE}), False)
same("plain puzzle stays strict", source_rows.is_grid_answer("RE#ED", {}), False)
same("only the fixed set", [source_rows.is_grid_answer(x, WAIVED) for x in ("A!", "A B", "A'S", "A1")], [False] * 4)
same("digits are their own waiver", source_rows.is_grid_answer("1#", {**WAIVED, "digits": True}), True)
same("Genius 185's words state it", source_rows.symbols_stated({"preamble": PRE}), True)
same("Listener 3697's words state it", source_rows.symbols_stated(
    {"preamble": "should suggest the symbolic replacement needed to resolve the grid."}), True)
same("a group of letters replaced with its symbol states it (book-9005)", source_rows.symbols_stated(
    {"preamble": "This problem is to be solved by replacing one group of letters with their familiar symbol."}), True)
same("a group of letters replaced with another is not it", source_rows.symbols_stated(
    {"preamble": "Solve by replacing one group of letters with another."}), False)
same("one letter a square is not it", source_rows.symbols_stated({"preamble": "Each square contains one letter."}), False)
same("normalise keeps symbols when waived", apply_solution.normalise("wing,nders!", symbols=True), "WING,NDERS")
same("normalise drops them otherwise", apply_solution.normalise("RE#ED"), "REED")
HELD = {"id": "book-1", "preamble": "This problem is to be solved by replacing one group of letters with their familiar symbol."}
same("a held page's entry keeps its symbol", apply_solution.entered_letters(HELD, {"answer": "ST&&DELIVER", "from": "STAND AND DELIVER"}), "ST&&DELIVER")
same("... not one given with no word", apply_solution.entered_letters(HELD, {"answer": "S&R"}), "SR")
same("... nor on a page that says nothing of it", apply_solution.entered_letters({"id": "book-1"}, {"answer": "S&R", "from": "SANDR"}), "SR")
op = puzzle_integrity.ALTERATION_OPS["symbol"]
for before, after in (("REHASHED", "RE#ED"), ("SLASHERS", "/ERS"), ("IMPOUNDING", "IM£ING"),
                      ("WINGCOMMANDERS", "WING,NDERS"), ("MINUSCULE", "-CULE"), ("STANDANDDELIVER", "ST&&DELIVER"), ("NEUROTIC", "N€TIC")):
    same(f"{before} gives {after}", op(before, after), True)
same("the wrong symbol is refused", op("REHASHED", "RE&ED"), False)
same("no symbol is no symbol step", op("REED", "REED"), False)


def flags(puzzle):
    out = []
    puzzle_integrity.check_symbols({"id": "x", **puzzle}, out)
    return len(out)


def light(direction, x, y, solution):
    return {"number": 1, "direction": direction, "position": {"x": x, "y": y}, "length": len(solution), "solution": solution}


entries = [light("across", 0, 1, "A&B")]
crossed = [*entries, light("down", 1, 0, "C&D")]
same("sound flag", flags({**WAIVED, "entries": entries}), 0)
same("no preamble, given by one answer", flags({"symbols": True, "entries": entries}), 1)
same("no preamble, given by both crossing answers", flags({"symbols": True, "entries": crossed}), 0)
same("no preamble, crossing answers differ",
     flags({"symbols": True, "entries": [*entries, light("down", 1, 0, "CXD")]}), 1)
same("stale flag", flags({**WAIVED, "entries": [light("across", 0, 0, "REED")]}), 1)
same("filed ahead of the fill, on a preamble", flags({**WAIVED, "entries": [{**light("across", 0, 0, "REED"), "solution": None}]}), 0)
same("but not with nothing to explain it", flags({"symbols": True, "entries": [{**light("across", 0, 0, "REED"), "solution": None}]}), 1)

# In a puzzle with digits the step writes number words as figures; 1 is I and 0 is O only under figuresAsLetters.
FIGURES = {"id": "x", "digits": True, "preamble": "Figure it out."}
figured = puzzle_integrity.alteration_ops(FIGURES)["symbol"]
alike = puzzle_integrity.alteration_ops({**FIGURES, "figuresAsLetters": True})["symbol"]
same("no figure is a word without digits: true", op("SEVENTEENHUNDER", "17HUNDER"), False)
for before, after in (("THREEDIMENSIONAL", "3DIMENSIONAL"), ("SEVENTEENHUNDER", "17HUNDER"), ("LEONINE", "LEO9"),
                      ("EIGHTEENTWELVE", "1812"), ("NETWORK", "NE2RK"), ("MARKETSQUAREDEFRAUD", "MARKET2EFRAUD"), ("APERCUBEDLAM", "APER3LAM"), ("FORTYTWOS", "42S")):
    same(f"{before} gives {after}", (figured(before, after), alike(before, after)), (True, True))
for before, after in (("PAVONE", "PAVI"), ("RATTENS", "RATIOS"), ("RATTENS", "RAT1OS"), ("EIGHTEENTWELVE", "I812")):
    same(f"{before} gives {after} only where 1 is I", (figured(before, after), alike(before, after)), (False, True))
for before, after in (("THREEPLY", "2PLY"), ("PAVONE", "PAV"), ("PAVONE", "PAVO"), ("SEVENTEEN", "07TEEN"), ("RAIN", "RAIN")):
    same(f"{before} does not give {after}", alike(before, after), False)

# A 1 drawn for the letter I and a 0 for the letter O, on any grid of figures (Listener 3507), and for no other letter.
for before, after, right in (("OX", "0X", True), ("IO", "10", True), ("OSOE", "OS0E", True), ("EISTRBSIX", "E1STRB6", True),
                             ("LO", "10", False), ("IX", "0X", False), ("QX", "0X", False)):
    same(f"{before} gives {after}: {right}", (figured(before, after), alike(before, after)), (right, right))
same("no figure is a letter without digits: true", op("OX", "0X"), False)


def alike_flags(solution, frm, **top):
    out = []
    puzzle_integrity.check_figures_as_letters({**FIGURES, "figuresAsLetters": True, "entries": [{
        **light("across", 0, 0, solution), "alteration": {"from": frm, "steps": [{"op": "symbol"}]}}], **top}, out)
    return len(out)


same("an answer that needs it", alike_flags("PAVI", "PAVONE"), 0)
same("none that does", alike_flags("PAV1", "PAVONE"), 1)
same("and never without digits", alike_flags("PAVI", "PAVONE", digits=None), 1)
# A sharp or flat sign put before one letter of each answer (Listener 2672), only where the preamble says so.
NOTES = {"id": "x", "symbols": True, "preamble": "One letter from each answer is altered before entry into the grid, by the "
         "addition of a flat or sharp sign."}
signed = puzzle_integrity.alteration_ops(NOTES)["symbol"]
for before, after in (("REAPPAREL", "REAP#OAREL"), ("HAYDN", "HAY#CN"), ("HAYDN", "HAY\u266dEN"), ("EASEL", "EA#REL")):
    same(f"{before} gives {after}", (signed(before, after), op(before, after)), (True, False))
for before, after in (("HAYDN", "HAY#EN"), ("HAYDN", "HAYDN#"), ("HAYDN", "HAY#C#M"), ("HAYDN", "HAYDN")):
    same(f"{before} does not give {after}", signed(before, after), False)
same("those words state symbols", source_rows.symbols_stated({"preamble": NOTES["preamble"]}), True)
js = re.search(r'SYMBOL_CLASS = "(.*)";', (REPO / "web/app/text.js").read_text(encoding="utf-8")).group(1)
js = js.replace("\\\\", "\\")
pattern = re.compile(f"[{js}]")
same("the app takes the same set", "".join(sorted(c for c in map(chr, range(32, 0x2700)) if pattern.match(c))),
     "".join(sorted(source_rows.SYMBOL_NAMES)))

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
