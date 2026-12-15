"""fa.full_read_enums (the counts a full read gives the solution grid reader, every paper's) and the FULL_ENUMS reason's due, on
cached readings' shapes: pure, the held file's state stubbed (plain script, no pytest)."""
import importlib.util
import os

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa

assert _path.__file__
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = 0


def same(label, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {label}: want {want!r}, got {got!r}")


puzzle = {"entries": [{"number": 1, "direction": "across", "clue": {"enumeration": "4,5"}},
                      {"number": 2, "direction": "down", "clue": None}, {"number": 3, "direction": "down", "clue": {"text": "x"}}]}
same("full_read_enums: every entry's count, none for a clue-less or count-less one",
     {(1, "across"): "4,5", (2, "down"): None, (3, "down"): None}, fa.full_read_enums(puzzle))
# the counts reach the reader's rules: a light the recogniser read whole as YOURGRACE is a phrase by its count only
t = fa.trove_solution_ocr
same("enum_split_word: YOURGRACE by 4,5", True, t.enum_split_word("YOURGRACE", "4,5"))
same("enum_split_word: no count, no phrase", False, t.enum_split_word("YOURGRACE", None))

spec = importlib.util.spec_from_file_location("full_enums", os.path.join(ROOT, "tools", "reasons", "20261231_2359_zz_full_enums.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def row(edition="GaleFT1996UKEnglish/1996-06-06", at="2026-12-01T00:00:00+00:00", **kw):
    v = {"number": 9087, "id": "ftcryptic-9087", "solutionFrom": "1996-06-07 leaf 20", "solution": {"lights": 32, "accepted": 31}}
    v.update(kw)
    return {"edition": edition, "inputs": "x", "readAt": at, "verdicts": [v]}


real_state, real_fix = fa.filed_state, fa.specific_fix_reason
fa.filed_state = lambda series, n: (False, True)
fa.specific_fix_reason = lambda r, own=False: None
try:
    same("due: a short FT reading read before the cutoff, the puzzle with a blank", True, bool(mod.due(row())))
    same("due: an Independent row too", True, bool(mod.due(row(edition="GaleIndependent1990UKEnglish/1990-01-02"))))
    same("due: not a Telegraph row (its full read had the counts)", False, bool(mod.due(row(edition="GaleTelegraph1959UKEnglish/1959-02-18"))))
    same("due: not an answers-only read (it had them)", False, bool(mod.due(row(answersOnly=True))))
    same("due: not a whole reading", False, bool(mod.due(row(solution={"lights": 32, "accepted": 32}))))
    same("due: not a refused reading", False, bool(mod.due(row(solution={"refused": "x", "lights": 32, "accepted": 0}))))
    same("due: not a row read after the cutoff", False, bool(mod.due(row(at="2999-01-01T00:00:00+00:00"))))
    fa.filed_state = lambda series, n: (True, True)
    same("due: not a puzzle held with every answer", False, bool(mod.due(row())))
    fa.filed_state = lambda series, n: None
    same("due: not a puzzle not filed", False, bool(mod.due(row())))
    fa.filed_state = lambda series, n: (False, True)
    fa.specific_fix_reason = lambda r, own=False: "older reason"
    same("due: not a row an older specific reason holds", False, bool(mod.due(row())))
finally:
    fa.filed_state, fa.specific_fix_reason = real_state, real_fix

print("full enums: all checks passed" if not fails else f"full enums: {fails} FAILED")
raise SystemExit(1 if fails else 0)
