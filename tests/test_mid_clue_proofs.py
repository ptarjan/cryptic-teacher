#!/usr/bin/env python3
# A mid-clue definition stands where the clue's own words, or the held readings, show the letters give the answer:
# a clue that names its kind, one that cuts "this", and one whose letters make only an end of the answer.
#
#     python3 tests/test_mid_clue_proofs.py
#
# Every clue here is made up. The held lists are stood in for, as the live ones grow.
import _path  # puts tools/ on sys.path

import apply_solution as S
from _check import want_got_args as check, fails

READINGS = {"A LAKE": {"MERE": 9}, "PART OF THE FACE": {"CHIN": 5}, "TRAIL": {"PATH": 7}, "GEMS": {"OPALS": 4},
            "FIFTY": {"L": 9}, "A QUESTION": {"ASK": 5}, "ENERGY": {"E": 9}, "SEVERE": {"STERN": 4}, "THIN": {"LEAN": 6}}
INDICATORS = {"anagram": frozenset({"MIXED", "BROKEN"}), "reversal": frozenset({"RETURNING"}),
              "container": frozenset({"SWALLOWING"})}
S._held_readings = lambda: READINGS
S._held_indicators = INDICATORS.__getitem__


def stands(text, d, answer):
    text, d = S._fold(text), S._fold(d)
    return S._at_an_end(text, d, [text.index(d)], answer)


for what, text, d, answer, want in (
        # The clue names its kind.
        ("(anag.), the definition among the letters", '"Ten old ales" (anag.)', "old", "ENDALTOLES", True),
        ("(anag.), one letter out", '"Ten old ales" (anag.)', "old", "ENDALTOLEX", False),
        ("(anag.), the words themselves", "Ten old ales (anag.)", "old", "TENOLDALES", False),
        ("the same letters and no (anag.)", '"Ten old ales" (naval)', "old", "ENDALTOLES", False),
        ("(hidden)", "Bring the rubies along so that we may see (hidden)", "so", "THERO", False),
        ("(hidden), across a word break", "Bring the rubies along so that we may see (hidden)", "so", "THERU", True),
        ("(hidden), inside one word", "Bring the rubies along so that we may see (hidden)", "so", "RUBIE", False),
        ("the same words and no (hidden)", "Bring the rubies along so that we may all see them", "so", "THERU", False),
        ("(anag.) before a count of the words", "Ten old ales (anag.) (10, two words)", "old", "ENDALTOLES", True),
        ("a count of the words and one letter out", "Ten old ales (anag.) (10, two words)", "old", "ENDALTOLEX", False),
        # The clue cuts "this".
        ("behead this", "Behead this strange thing and get a lake", "strange thing", "AMERE", True),
        ("curtail this", "Curtail this strange thing and you get part of the face", "strange thing", "CHINA", True),
        ("this, curtailed", "A lake is in this strange thing curtailed", "strange thing", "MEREK", True),
        ("behead where the clue says curtail", "Curtail this strange thing and get a lake", "strange thing", "AMERE", False),
        ("what is left is not what the clue says", "Behead this strange thing and get a lake", "strange thing", "ACHIN", False),
        ("a phrase no reading is held for", "Behead this strange thing and get a stream", "strange thing", "AMERE", False),
        ("a word with no job", "Behead this strange thing and get a lake somewhere", "strange thing", "AMERE", False),
        ("nothing is cut", "Take this strange thing and get a lake", "strange thing", "AMERE", False),
        ("the definition is not what is cut", "Behead a strange thing and get a lake", "strange thing", "AMERE", False),
        ("this's tail cut off", "Cutting this creature's tail off makes him a lake", "creature", "MERES", True),
        ("this's tail cut off, and it is the head", "Cutting this creature's tail off makes him a lake", "creature", "SMERE", False),
        ("the head off this", "Take the head off this creature and have a lake", "creature", "SMERE", True),
        ("the head and tail off this", "Take the head and tail off this creature and have it thin", "creature", "CLEANS", True),
        ("the head and tail, and only the head goes", "Take the head and tail off this creature and have it thin",
         "creature", "CLEAN", False),
        ("a head gone and nothing takes it", "Take the head of this creature and have a lake", "creature", "SMERE", False),
        ("this without its head, what is left in two pieces", "One finds fifty a question this vessel without its head", "vessel",
         "FLASK", True),
        ("the two pieces turned about", "One finds a question fifty this vessel without its head", "vessel", "FLASK", False),
        ("a third piece", "One finds fifty a question a lake this vessel without its head", "vessel", "FLASKMERE", False),
        ("this cut short", "If this creature is cut short it is a lake", "creature", "MERES", True),
        ("this deprived of letters the clue names", "To deprive this creature of energy would make things severe",
         "creature", "STEERN", True),
        ("letters the clue does not name", "To deprive this creature of energy would make things severe", "creature",
         "STEARN", False),
        ("short of letters the clue names", "Short of fifty this creature is a lake", "creature", "MERLE", True),
        ("short of others", "Short of fifty this creature is a lake", "creature", "MERSE", False),
        ("two cuts", "Behead this creature without its tail and get a lake", "creature", "SMERE", False),
        # The letters make only one end of the answer.
        ("a word mixed starts it", "Mixed dates make a firm beginning", "firm", "STEADFAST", True),
        ("a word returning starts it", "Returning wolf is a smooth start", "smooth", "FLOWING", True),
        ("a word's reading mixed ends it", "Broken gems make a rough end", "rough", "CSOLPA", True),
        ("said to end it, but it starts it", "Mixed dates make a firm ending", "firm", "STEADFAST", False),
        ("not the letters", "Mixed dates make a firm beginning", "firm", "STEELFAST", False),
        ("no indicator held", "Purple dates make a firm beginning", "firm", "STEADFAST", False),
        ("mixed is not returning", "Returning dates make a firm beginning", "firm", "STEADFAST", False),
        ("the letters are under half", "Mixed dates make a firm beginning", "firm", "STEADFASTNESS", False),
        ("three letters", "Mixed ant makes a firm beginning", "firm", "TANGY", False),
        ("the word itself, unmixed", "Mixed stead makes a firm beginning", "firm", "STEADFAST", False),
        ("a word with no job", "Mixed dates and figs make a firm beginning", "firm", "STEADFAST", False),
        ("nothing says it is a part", "Mixed dates make a firm pudding", "firm", "STEADFAST", False)):
    check(what, want, stands(text, d, answer))

# An altered light is judged by the answer its clue gives ("from"), not by the letters that go in.
puzzle = {"id": "cryptic-1", "entries": [{"number": 1, "direction": "across", "length": 5, "position": {"x": 0, "y": 0},
                                          "clue": {"text": "Behead this strange thing and get a lake", "enumeration": "5"}}]}
for what, froms, want in (("altered, its clue's answer proved", {"1-across": "AMERE"}, []),
                          ("altered, another answer", {"1-across": "ACHIN"}, ["1-across"]),
                          ("the letters entered prove nothing", {}, ["1-across"])):
    check(what, want, S.fill_problems(puzzle, {"1-across": "EMERA"}, {"1-across": "strange thing"}, froms=froms)[4])

raise SystemExit(1 if fails else 0)
