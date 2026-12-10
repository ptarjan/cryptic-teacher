"""fa.attested_stands / attested_lights / attested_scope and the ATTESTED_LONE reason's due: a word the grid's own reader gave for a
light with a letter nothing checks stands over the classifier's rival when it is an attested answer and the rival is none (or the
clue favours it alone). Word lists, clue tests and the held file's state are stubbed: pure."""
import importlib.util
import json
import os
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = 0


def same(label, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {label}: want {want!r}, got {got!r}")


t = fa.trove_solution_ocr
real = (t.corpus_words, t.filed_words, t.definition_linked, t.clue_spells)
t.corpus_words = lambda: {"LAWYER", "DUCK", "DICK", "BEAN", "SEAN"}
t.filed_words = lambda: {"KELPIES"}
t.definition_linked = lambda word, clue, names=False: word.upper() == "BEAN"
t.clue_spells = lambda word, clue: False
try:
    same("a corpus answer over a rival no corpus answer holds", True, fa.attested_stands("LAWYER", "LAWVER"))
    same("a filed answer over a rival no corpus answer holds", True, fa.attested_stands("KELPIES", "KELLIES"))
    same("a word no puzzle has used does not", False, fa.attested_stands("HALETIME", "HALFTIME"))
    same("both attested, no clue: does not", False, fa.attested_stands("DUCK", "DICK"))
    same("both attested, the clue links the word alone: holds", True, fa.attested_stands("BEAN", "SEAN", "Coffee or cocoa, old chap?"))
    same("both attested, the clue links the rival: does not", False, fa.attested_stands("DUCK", "BEAN", "Coffee or cocoa, old chap?"))
    same("the word is its own rival: does not", False, fa.attested_stands("DUCK", "DUCK"))
    same("no rival: does not", False, fa.attested_stands("DUCK", None))
    same("_attested_stood names the lights kept", {"3-down"},
         fa._attested_stood({"3-down": "LAWVER", "4-down": "HALFTIME"}, {"3-down": "LAWYER", "4-down": "HALETIME"}, []))
finally:
    t.corpus_words, t.filed_words, t.definition_linked, t.clue_spells = real

same("attested_lights: uncrossed and unchecked, less the rivals a word took the place of", ["2-down", "9-across"],
     fa.attested_lights({"uncrossed": ["2-down", "5-down"], "unchecked": ["9-across"], "rivals": {"5-down": "X"}}))
same("attested_lights: a reading with none", [], fa.attested_lights({"lights": 30}))

home = tempfile.mkdtemp()
real_crops = fa.CROPS
fa.CROPS = Path(home)
try:
    (Path(home) / "solution_reads").mkdir()
    (Path(home) / "solution_reads" / "1933-05-17_1020.json").write_text(json.dumps({"answers": {"21-across": "ALIGHTED"}}))
    same("attested_scope: a kept reading with a word for the light", True, fa.attested_scope("1933-05-17", 1020, ["21-across"]))
    same("attested_scope: a kept reading with none for it", False, fa.attested_scope("1933-05-17", 1020, ["3-down"]))
    same("attested_scope: no kept reading", False, fa.attested_scope("1933-05-18", 1021, ["21-across"]))
    spec = importlib.util.spec_from_file_location("attested_lone", os.path.join(ROOT, "tools", "reasons", "20261231_2359_attested_lone.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    def row(at="2026-12-01T00:00:00+00:00", stats=None):
        return {"edition": "GaleTimes1933UKEnglish/1933-05-16", "inputs": "x", "readAt": at,
                "verdicts": [{"number": 1020, "id": "times-1020", "solutionFrom": "1933-05-17 leaf 0",
                              "solution": stats or {"lights": 28, "uncrossed": ["21-across"]}}]}

    real_state, real_fix = fa.filed_state, fa.specific_fix_reason
    fa.filed_state = lambda series, n: (False, True)
    fa.specific_fix_reason = lambda r, own=False: None
    try:
        same("due: a short puzzle whose kept reading holds an uncrossed word", True, bool(mod.due(row())))
        same("due: not the lights the kept reading has no word for", False, bool(mod.due(row(stats={"uncrossed": ["3-down"]}))))
        same("due: not a reading with no lights left out", False, bool(mod.due(row(stats={"lights": 28}))))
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
finally:
    fa.CROPS = real_crops

print("attested lone: all checks passed" if not fails else f"attested lone: {fails} FAILED")
raise SystemExit(1 if fails else 0)
