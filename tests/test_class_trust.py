#!/usr/bin/env python3
# The cell classifier reads any print's solution grid where its own letters agree with the accepted lights' (trusted),
# a kept short reading of another print is read once more, and PRINTED_FIT yields to a VLM reply fitting the crossings.
#
#     python3 tests/test_class_trust.py
#
# Pure functions on made-up probabilities and words; the word lists are stubbed.
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import file_archive_org_puzzles as f
import trove_solution_ocr as t

fails = 0


def check(name, want, got):
    global fails
    ok = want == got
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f" (want {want!r:.200}, got {got!r:.200})"))
    fails += not ok


def probs_of(word_cells, top, wrong=()):
    """{cell: probabilities} giving each cell of `word_cells` the letter in `top` (a cell in `wrong` the next letter)."""
    out = {}
    for rc, ch in zip(word_cells, top):
        p = np.full(26, 0.001)
        i = t.AZ.index(ch)
        p[(i + 1) % 26 if rc in wrong else i] = 0.9
        out[rc] = p
    return out


# 1. trusted(): 90% of at least CLASS_TRUST_CELLS accepted cells.
cells = [(r, c) for r in range(0, 20, 2) for c in range(5)]
lts = {(1, "across"): cells[:25], (2, "across"): cells[25:50]}
word = "ABCDE" * 5
accepted = {(1, "across"): word, (2, "across"): word}
check("trusted: every cell agrees", True, t.trusted(lts, accepted, probs_of(cells, word * 2)))
check("trusted: 4 cells in 50 differ", True, t.trusted(lts, accepted, probs_of(cells, word * 2, set(cells[:4]))))
check("trusted: 10 in 50 differ", False, t.trusted(lts, accepted, probs_of(cells, word * 2, set(cells[:10]))))
check("trusted: too few accepted cells", False, t.trusted(lts, {(1, "across"): word}, probs_of(cells, word * 2)))

# 2. printed_stale: a kept short reading of another print is read once more, a whole, refused, classified or trusted one not.
ft = f.GALE_FT
stale = f.printed_stale
real = f.paper_of
f.paper_of = lambda d: ft
try:
    short = {"stats": {"accepted": 20, "lights": 30, "blocks": 1.0}}
    check("printed_stale: FT grid short, no mark", True, bool(stale(short, "d")))
    check("printed_stale: trusted mark", False, bool(stale({**short, "trusted": True}, "d")))
    check("printed_stale: whole", False, bool(stale({"stats": {"accepted": 30, "lights": 30}}, "d")))
    check("printed_stale: classified", False, bool(stale({"stats": {"accepted": 20, "lights": 30, "classified": 3}}, "d")))
    check("printed_stale: refused", False, bool(stale({"stats": {"refused": "x", "lights": 30}}, "d")))
finally:
    f.paper_of = real

# 3. printed_fit's word is dropped where a VLM reply fitting the crossings says another (times-1611 19-down).
cells7 = [(i, 0) for i in range(7)]
es = [{"number": 19, "direction": "down", "solution": None,
       "clue": {"text": "The cricketer would have done well at cards", "enumeration": "7"}},
      {"number": 1, "direction": "across", "solution": "TAB", "clue": {"text": "x", "enumeration": "3"}}]
saved = (t.lights, t.printed_fit, t.clue_repeat, t.corpus_words, t.filed_clues, f.wordplay_fit, f.checked_answers,
         f.one_blank_word, t.definition_linked)
t.lights = lambda grid: {(19, "down"): cells7, (1, "across"): [(0, i) for i in range(3)]}
t.printed_fit = lambda pattern, enum: "THUMPER"
t.clue_repeat = lambda *a, **k: None
t.corpus_words = lambda: frozenset()
t.filed_clues = lambda: {}
f.wordplay_fit = lambda *a, **k: None
f.one_blank_word = lambda *a, **k: None
f.checked_answers = lambda es_, answers, *a, **k: (answers, {}, {})
t.definition_linked = lambda *a, **k: True
enums = {(19, "down"): "7", (1, "across"): "3"}
try:
    ans, _ = f.clue_solved_reads(es, {}, {}, None, enums, None, puzzle_id="times-1", replies={"19-down": "TRUMPER"})
    check("clue_solved_reads: a VLM reply other than printed_fit's word stands against it", {}, ans)
    ans, _ = f.clue_solved_reads(es, {}, {}, None, enums, None, puzzle_id="times-1", replies={})
    check("... with no reply the printed_fit word is taken", {"19-down": "THUMPER"}, ans)
finally:
    (t.lights, t.printed_fit, t.clue_repeat, t.corpus_words, t.filed_clues, f.wordplay_fit, f.checked_answers,
     f.one_blank_word, t.definition_linked) = saved

print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
