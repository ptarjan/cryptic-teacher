#!/usr/bin/env python3
# Does a held puzzle of any paper reach the answers-only completion the Times has (the grid's reading checked, then the
# print's own crossings and the clue), skipping the steps a print without a trained cell classifier cannot take, and is
# its reread reason ranked ahead of every other, answers-only, and due only for the stored puzzles?
#
#     python3 tests/test_held_completion.py
#
# Pure functions on made-up puzzles; the word lists and past answers are stubbed.
import json
import os
import sys
from pathlib import Path
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import file_archive_org_puzzles as f
import fix_reasons
import trove_solution_ocr as t
from _check import want_got_parens_short as check, fails


# 1. clue_solvable no longer names a series: a file of this tool with no other solve's detail may take our words.
ft = {"series": "ftcryptic", "source": {"acquiredBy": f.TOOL}, "solutions": {"origin": "published"}}
check("clue_solvable: a file of this tool in another series, a blog's or another tool's not",
      [True, False, False],
      [f.clue_solvable(ft),
       f.clue_solvable({**ft, "solutions": {"origin": "published", "blog": {"x": 1}}}),
       f.clue_solvable({**ft, "source": {"acquiredBy": "tools/other.py"}})])

# 2. clue_solved_reads takes a clue's repeated answer with no crop (a print no classifier was trained on), and never
# asks the classifier's probabilities then.
real = (t.lights, t.filed_clues, t.corpus_words, f.checked_answers, f.crop_cell_probs)
cells = [(0, i) for i in range(6)]
t.lights = lambda grid: {(1, "across"): cells, (1, "down"): [(0, 0), (1, 0), (2, 0)], (3, "down"): [(0, 2), (1, 2), (2, 2)]}
t.corpus_words = lambda: frozenset({"PLANET"})
t.filed_clues = lambda: {t.clue_key("Where we live, in a word", "6"): [("ftcryptic-7", "PLANET", True)]}
asked = []
f.checked_answers = lambda es, answers, grid, enums, info, crop, **k: (asked.append(crop) or answers, {}, {})
f.crop_cell_probs = lambda crop, grid: asked.append("probs") or {}
enums = {(1, "across"): "6", (1, "down"): "3", (3, "down"): "3"}
es = [{"number": 1, "direction": "across", "solution": None, "clue": {"text": "Where we live, in a word", "enumeration": "6"}},
      {"number": 1, "direction": "down", "solution": "PIG", "clue": {"text": "Pet", "enumeration": "3"}},
      {"number": 3, "direction": "down", "solution": "ANT", "clue": {"text": "Insect", "enumeration": "3"}}]
ans, info = f.clue_solved_reads(es, {}, {}, None, enums, None, puzzle_id="ftcryptic-1")
check("clue_solved_reads with no crop: the repeated clue's answer is taken as ours, the classifier never asked",
      ({"1-across": "PLANET"}, {"1-across": "PLANET"}, [None]),
      (ans, info.get("clueSolved"), asked))
asked.clear()
es2 = [dict(es[0], clue={"text": "Unrepeated clue about a world", "enumeration": "6"}), es[1], es[2]]
ans, info = f.clue_solved_reads(es2, {}, {}, None, enums, None, puzzle_id="ftcryptic-1")
check("... a light no wordplay, repeat or one-fit solves stays blank, and the past-answer-by-classifier route is skipped",
      ({}, [], True), (ans, asked, "probs" not in asked))
# The print's crossings and the lexicon alone (printed_fit) are one source: a fill needs its clue's definition to link to
# it (or its wordplay to spell it), with a crop as without (telegraph-15592: DATESTAMPS for "Hell-fire directive?").
fit_real = (t.printed_fit, t.definition_linked, t.one_fit, f.wordplay_fit)
t.printed_fit = lambda pattern, enum=None: "PLANET"
t.one_fit = lambda pattern, enum=None, drop=(): None
f.wordplay_fit = lambda clue, pattern, enum=None: None
t.definition_linked = lambda word, clue, names=False: clue.startswith("Defined")
for clue_text, want in (("Defined as a world", {"1-across": "PLANET"}), ("Unrelated words about nothing", {})):
    es3 = [dict(es[0], clue={"text": clue_text, "enumeration": "6"}), es[1], es[2]]
    ans, info = f.clue_solved_reads(es3, {}, {}, None, enums, None, puzzle_id="ftcryptic-1")
    check(f"printed_fit with no crop stands only where the clue's definition links it: {clue_text!r}", want, ans)
t.printed_fit, t.definition_linked, t.one_fit, f.wordplay_fit = fit_real
t.lights, t.filed_clues, t.corpus_words, f.checked_answers, f.crop_cell_probs = real

# 3. The gates of _answers_only name no paper any more.
class Checked(Exception):
    """_answers_only reached the checks of the grid's answers: args[0] is the crop it gave them."""


def crop_given(paper):
    """(the held file _answers_only asked for, the crop the checks were given) for a page of `paper` whose clues are all held:
    the solution grid's reading and the page's own facts are stubbed."""
    asked, crop = [], Path(__file__)   # any file there is
    held = {"id": "x-5", "source": {"acquiredBy": f.TOOL, "url": "u"},
            "entries": [{"number": 1, "direction": "across", "solution": None, "clue": {"text": "Pet", "enumeration": "3"}}]}

    def checked(es, answers, grid, enums, info, crop, **k):
        raise Checked(crop)
    with mock.patch.multiple(f, paper_of=lambda d: paper, filed_number=lambda *a: (5, None, None), page_url=lambda *a: "u",
                             held_file=lambda *a: asked.append(a) or held, clues_misdated=lambda *a: None, filled=lambda p: (1, 1),
                             faults=lambda p: [], solved=lambda *a, **k: ({}, {"blocks": 1.0}), lettered_clash=lambda *a: None,
                             sure_page=lambda *a: False, wrong_grid=lambda *a, **k: None, solution_crop=lambda *a: crop,
                             cells_trusted=lambda *a: False, fits_lights=lambda *a: True, checked_answers=checked), \
            mock.patch.multiple(t, puzzle_grid=lambda p: "grid", light_enums=lambda es: {}), \
            mock.patch("fetch_puzzle.duplicated_clues", lambda es: []):
        try:
            got = f._answers_only(Path("2001-01-02"), {}, {"number": 5, "leaf": 1}, {5: {"dir": Path("2001-01-03")}}, ask_vlm=False)
        except Checked as reached:
            got = "crop" if reached.args[0] == crop else reached.args[0]
    return asked, got


plain, trained = f.PAPERS["ft"], f.PAPERS["times"]
check("_answers_only: no paper gate before the held file, the classifier a fact of the print (classified)",
      [([(f.filing_series(plain), 5)], None), ([(f.filing_series(trained), 5)], "crop")], [crop_given(plain), crop_given(trained)])

# 4. The reason.
reason = fix_reasons.registered()["20261231_2359_held_completion"]
check("HELD_COMPLETION is ranked ahead of every other reason, an answers-only solution fix, kept and queued first",
      (True, True, True, True),
      (reason.rank == min(fix_reasons.ranks().values()) and all(r.rank >= reason.rank for r in fix_reasons.registered().values()),
       reason.text in f.SOLUTION_FIXES, reason.kept, reason.unfiled_first))
check("... and ranked in RANKS", 0, f.RANKS[reason.text])

ids_path = os.path.join(ROOT, "tools", "data", "held_completion.json")
with open(ids_path, encoding="utf-8") as fh:
    ids = json.load(fh)
check("the stored list holds puzzle ids once each, none of those another room is correcting",
      (True, set()),
      (len(ids) == len(set(ids)) and all(isinstance(i, str) and "-" in i for i in ids),
       set(ids) & {"times-19029", "independent-4384", "telegraph-22686", "mephisto-1883", "beelzebub-865",
                   "sundaytimes-3406", "sundaytimes-3419", "sundaytimes-3435", "sundaytimes-3436", "sundaytimes-3443"}))

# due(): the row's verdict is a stored puzzle's, solutionFrom set, no answers-only verdict, read before the stamp.

r = reason
listed = ids[0]
row = lambda **v: {"edition": "GaleFT1990UKEnglish/1990-01-02", "inputs": {}, "readAt": "2020-01-01T00:00:00+00:00",
                   "verdicts": [{"id": listed, "solutionFrom": "1990-01-03 leaf 3", **v}]}
real_spec = f.specific_fix_reason
f.specific_fix_reason = lambda row: None
check("due: a full read of a stored puzzle's solution; not an answers-only one, a tried one, another puzzle, a read after the stamp",
      [True, False, False, False, False],
      [r.due(row()), r.due(row(answersOnly=True)), r.due(row(answersTried=True)),
       r.due({**row(), "verdicts": [{"id": "x-0", "solutionFrom": "a leaf 1"}]}),
       r.due({**row(), "readAt": "2999-01-01T00:00:00+00:00"})])
f.specific_fix_reason = real_spec

print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
