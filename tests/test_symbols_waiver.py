#!/usr/bin/env python3
# The waiver for printed keyboard symbols in grid squares (Genius 185): only a
# puzzle whose preamble explains them, only the fixed set, and only as an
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
import fetch_puzzle as fp
import apply_solution
import puzzle_integrity

fails = 0


def same(what, got, want):
    global fails
    if got == want:
        print(f"  ok: {what}")
    else:
        print(f"  FAIL: {what}\n    want {want}\n    got  {got}")
        fails += 1


PRE = "These must be adjusted so that each square contains only one character."
WAIVED = {"id": "themed-1", "symbols": True, "preamble": PRE}
same("flag + preamble: symbols allowed", fp.is_grid_answer("RE#ED", WAIVED), True)
same("flag without preamble: refused", fp.is_grid_answer("RE#ED", {"symbols": True}), False)
same("preamble without flag: refused", fp.is_grid_answer("RE#ED", {"preamble": PRE}), False)
same("plain puzzle stays strict", fp.is_grid_answer("RE#ED", {}), False)
same("only the fixed set", [fp.is_grid_answer(x, WAIVED) for x in ("A!", "A B", "A'S", "A1")], [False] * 4)
same("digits are their own waiver", fp.is_grid_answer("1#", {**WAIVED, "digits": True}), True)
same("Genius 185's words state it", fp.symbols_stated({"preamble": PRE}), True)
same("Listener 3697's words state it", fp.symbols_stated(
    {"preamble": "should suggest the symbolic replacement needed to resolve the grid."}), True)
same("one letter a square is not it", fp.symbols_stated({"preamble": "Each square contains one letter."}), False)
same("normalise keeps symbols when waived", apply_solution.normalise("wing,nders!", symbols=True), "WING,NDERS")
same("normalise drops them otherwise", apply_solution.normalise("RE#ED"), "REED")
op = puzzle_integrity.ALTERATION_OPS["symbol"]
for before, after in (("REHASHED", "RE#ED"), ("SLASHERS", "/ERS"), ("IMPOUNDING", "IM£ING"),
                      ("WINGCOMMANDERS", "WING,NDERS"), ("MINUSCULE", "-CULE"), ("NEUROTIC", "N€OTIC")):
    same(f"{before} gives {after}", op(before, after), True)
same("the wrong symbol is refused", op("REHASHED", "RE&ED"), False)
same("no symbol is no symbol step", op("REED", "REED"), False)


def flags(puzzle):
    out = []
    puzzle_integrity.check_symbols({"id": "x", **puzzle}, out)
    return len(out)


entries = [{"solution": "RE#ED"}]
same("sound flag", flags({**WAIVED, "entries": entries}), 0)
same("flag with no preamble", flags({"symbols": True, "entries": entries}), 1)
same("stale flag", flags({**WAIVED, "entries": [{"solution": "REED"}]}), 1)
js = re.search(r'SYMBOL_CLASS = "(.*)";', (REPO / "app-core.js").read_text(encoding="utf-8")).group(1)
js = js.replace("\\\\", "\\")
pattern = re.compile(f"[{js}]")
same("the app takes the same set", "".join(sorted(c for c in map(chr, range(32, 0x2100)) if pattern.match(c))),
     "".join(sorted(fp.SYMBOL_NAMES)))

print("FAILED" if fails else "all ok")
sys.exit(1 if fails else 0)
