#!/usr/bin/env python3
# Roman numerals entered as figures (Listener 1313): the preamble's words state digits and the `numeral`
# alteration step, the step verifies each figure, and it stands nowhere preambleGrants does not give numeralsAsFigures.
#
#     python3 tests/test_numeral_alteration.py
import copy
import sys
from pathlib import Path

import _path  # puts tools/ on sys.path
import source_rows
import puzzle_io
import genius_puzzles
import puzzle_integrity as pi
from _check import got_want_below as same, fails


PRE = ("Before insertion in the diagram, figures must be substituted for any of the following Roman numerals "
       "(whether singly or in groups): I, V, X, L, C, D, M.")
op = pi.ALTERATION_OPS["numeral"]

same("its words state digits", source_rows.digits_stated({"preamble": PRE}), True)
GRANT = {"grants": ["numeralsAsFigures"],
         "words": "figures must be substituted for any of the following Roman numerals"}
GRANTED = {"preamble": PRE, "preambleGrants": [GRANT]}
same("the grant states the numeral step", pi.states_digit_op(GRANTED, "numeral", "1-across"), True)
for what, held_by in (("the preamble's words alone", {"preamble": PRE}),
                      ("an empty reading", {"preamble": PRE, "preambleGrants": []}),
                      ("a grant of other entries", {"preamble": PRE, "preambleGrants": [{**GRANT, "clues": ["down"]}]})):
    same(f"{what} states no numeral step", pi.states_digit_op(held_by, "numeral", "1-across"), False)

for word, entry in (("IXION", "910N"), ("SILICIOUS", "S15011010US"), ("MIX", "100110"), ("OD", "0500"),
                    ("SMILING", "S10001501NG"), ("ALIVE", "A54E"), ("ALIVE", "A504E"), ("ALIVE", "A515E"),
                    ("ALIVE", "A5015E")):
    same(f"{word} is entered {entry}", op(word, entry), True)
for word, entry, why in (("IXION", "911N", "a wrong value"), ("MIX", "1001", "a numeral left out"),
                         ("IXION", "91ON", "O left a letter"), ("IXION", "1100N", "no split of the run gives it"),
                         ("IL", "49", "IL is no Roman numeral"), ("PIN", "PIN", "nothing altered"),
                         ("PIN", "P2N", "I is not 2"), ("NAVY", "NA6Y", "V is not 6"),
                         ("ALIVE", "A54F", "another letter changed")):
    same(f"{word} as {entry} is refused: {why}", op(word, entry), False)


def flags(frm, entry, digits=True, grants=(GRANT,)):
    p = {"id": "x-1", "preamble": PRE, "preambleGrants": list(grants), "entries": [
        {"number": 1, "direction": "across", "length": len(entry), "solution": entry,
         "alteration": {"from": frm, "steps": [{"op": "numeral"}]}, "clue": {"text": "Clue"}}]}
    if digits:
        p["digits"] = True
    out = []
    pi.check_alterations(p, out)
    return [f[0] for f in out]


same("the step stands under the grant", flags("IXION", "910N"), [])
same("a wrong figure is flagged", flags("IXION", "990N"), ["ALTERED"])
same("so is one with digits not waived", flags("IXION", "910N", digits=False), ["ALTERED"])
same("and the step without the grant, the preamble's words the same", flags("IXION", "910N", grants=()), ["ALTERED"])
same("a fill reads TOO as T00 by the numeral step, not a substitution",
     genius_puzzles.steps_for("TOO", "T00", pi.fill_ops(GRANTED, "1-across")), [{"op": "numeral"}])
same("a fill of a puzzle without the grant is offered no numeral step",
     "numeral" in pi.fill_ops({"preamble": PRE}, "1-across"), False)

held = puzzle_io.read_puzzle_file(Path(__file__).resolve().parent.parent
                                     / "puzzles/listener/1955/listener-1313.json")
for name, check in (("alterations", pi.check_alterations), ("digits", pi.check_digits)):
    out = []
    check(held, out)
    same(f"listener-1313 passes the {name} check", out, [])
cells = {(e["position"]["x"] + i * (e["direction"] == "across"),
          e["position"]["y"] + i * (e["direction"] == "down")): c
         for e in held["entries"] for i, c in enumerate(e["solution"])}
same("its digits total 112, as its preamble says", sum(int(c) for c in cells.values() if c.isdigit()), 112)
ungranted = copy.deepcopy(held)
ungranted["preambleGrants"] = []
out = []
pi.check_alterations(ungranted, out)
same("without its grant listener-1313 is refused", {f[0] for f in out}, {"ALTERED"})
spoilt = copy.deepcopy(held)
next(e for e in spoilt["entries"] if "alteration" in e)["alteration"]["from"] += "I"
out = []
pi.check_alterations(spoilt, out)
same("and a word its entry does not spell is flagged", [f[0] for f in out], ["ALTERED"])

# Letters entered as their digits (Listener 834) and whole words replaced (Listener 1597), each only under its grant.


def altered(pairs, op, grants):
    """The flags of a puzzle whose across entries turn each `from` into its entry by one `op` step."""
    p = {"id": "x-1", "digits": True, "preamble": "Into the diagram go other things.", "preambleGrants": grants,
         "entries": [{"number": n, "direction": "across", "length": len(entered), "solution": entered,
                      "position": {"x": 0, "y": n}, "alteration": {"from": word, "steps": [{"op": op}]}}
                     for n, (word, entered) in enumerate(pairs, 1)]}
    out = []
    pi.check_alterations(p, out)
    return [f[2].split(":")[0] for f in out]


AS_DIGITS = [{"grants": ["lettersAsDigits"], "words": "go other things"}]
OTHER_WORD = [{"grants": ["replacedWord"], "clues": ["1-across"], "words": "go other things"}]
same("letters stand as their digits", altered([("YUFTS", "51154")], "letterValue", AS_DIGITS), [])
same("not without the grant", altered([("YUFTS", "51154")], "letterValue", []), ["1-across"])
same("nor with one letter as two digits", altered([("SASS", "4141")], "letterValue", AS_DIGITS), ["1-across"])
same("nor so between two entries", altered([("YUFTS", "51154"), ("FAT", "215")], "letterValue", AS_DIGITS), ["2-across"])
same("a word is replaced where the grant covers it, and there only",
     altered([("DEPART", "ARRIVE"), ("STING", "NETTLE")], "replacement", OTHER_WORD), ["2-across"])
by_line = {"preambleGrants": [{**OTHER_WORD[0], "clues": ["1-offgrid"]}], "offGrid": [{"clue": {"text": t}} for t in ("Go", "Itch")],
           "entries": [{"number": n, "direction": "across", "clue": {"lines": lines}} for n, lines in ((1, [1]), (2, [2]), (3, [1, 2]), (4, []))]}
same("a light takes the grant of the clue lines it answers, if each has it",
     [n for n in (1, 2, 3, 4) if pi.replaces_word(by_line, f"{n}-across")], [1])
steps = genius_puzzles.steps_for
every = set(pi.ALTERATION_OPS)
same("two words of one length are a replacement", steps("DEPART", "ARRIVE", every, whole=True), [{"op": "replacement"}])
same("a letter changed is a substitution", steps("SURF", "SERF", every, whole=True), [{"op": "substitution"}])
same("a part kept shows the part replaced", steps("BRIG", "RIUMBR", every, replace=True),
     [{"op": "deletion", "gives": "BR"}, {"op": "insertion"}])
same("a fill is offered letterValue only under the grant",
     ["letterValue" in pi.fill_ops({"preambleGrants": g}, "1-across") for g in (AS_DIGITS, [])], [True, False])

# A=1 ... Z=26 with a figure to a square (listener-2211): only where the preamble says positions.
POSITIONS = ("The answers are to be inserted by substituting for each letter its numerical position in the "
             "alphabet (A = 1, Z = 26).")
same("that wording states digits", source_rows.digits_stated({"preamble": POSITIONS}), True)
positional = pi.alteration_ops({"preamble": POSITIONS})["letterValue"]
same("each letter is its position", positional("NAZ", "14126"), True)
same("a wrong figure is refused", positional("NAZ", "14125"), False)
ARABIC = ("The answers are to be inserted in the diagram in Arabic numerals, each letter being represented by its order "
          "in the alphabet. Thus AIM would appear as 1913.")
same("Arabic numerals by the letter's order state digits", source_rows.digits_stated({"preamble": ARABIC}), True)
same("and each letter is its position", pi.alteration_ops({"preamble": ARABIC})["letterValue"]("AIM", "1913"), True)
same("and a wrong figure is refused", pi.alteration_ops({"preamble": ARABIC})["letterValue"]("AIM", "1914"), False)
SUMMED = "Clues give the total of the answer, each letter being represented by its order in the alphabet."
same("a letter's order alone, as in a sum, states no digits", source_rows.digits_stated({"preamble": SUMMED}), False)
same("without the wording, one figure stands for one letter",
     pi.alteration_ops({"preamble": PRE})["letterValue"]("NAZ", "14126"), False)
ENCODED = ("Answers to the clues are to be encoded before entry in the diagram using A=1, B=2, . . . up to Z=26.",
           "Each answer must be encoded using A = 1, B = 2 \u2026 Z = 26 before entry.",
           "The answers are converted to figures using A=1, B=2, etc, to Z=26.")
same("an encoding by A=1 to Z=26 states digits", [source_rows.digits_stated({"preamble": t}) for t in ENCODED], [True] * 3)
same("and each letter is its position, two figures from J",
     [pi.alteration_ops({"preamble": t})["letterValue"]("NAZ", "14126") for t in ENCODED], [True] * 3)
same("letter values that are only summed state no digits", source_rows.digits_stated(
    {"preamble": "Each clue's number is the total of its answer, using A=1, B=2, . . . Z=26."}), False)

# Every letter as its number in the alphabet, in Roman numerals (listener-1833) or to a base (listener-2404).


def numbered(system, pairs, words="each letter is its number", **over):
    p = {"id": "x-1", "preamble": "Here each letter is its number.", "lettersAsNumbers": {"in": system, "words": words},
         "entries": [{"number": n, "direction": "across", "length": len(entered), "solution": entered,
                      "position": {"x": 0, "y": n},
                      **({"alteration": {"from": word, "steps": [{"op": "letterValue"}]}} if word else {})}
                     for n, (word, entered) in enumerate(pairs, 1)], **over}
    if system != "roman":
        p.setdefault("digits", True)
    out = []
    pi.check_alterations(p, out)
    pi.check_letters_as_numbers(p, out)
    return [f[0] for f in out]


same("Roman numerals spell each letter", numbered("roman", [("GARNET", "VIIIXVIIIXIVVXX"), ("TIZ", "XXIXXXVI")]), [])
same("base 3 spells each letter", numbered(3, [("BANG", "2111221"), ("BEEN", "21212112"), ("WAGE", "21212112")]), [])
same("base 10 is the plain number", numbered(10, [("NAZ", "14126")]), [])
same("a wrong numeral is refused", numbered("roman", [("GARNET", "VIIIXVIIIXIVVXXI")]), ["ALTERED"])
same("a word entered in letters is refused", numbered("roman", [(None, "XIX")]), ["ALTERED"])
same("the other numbering is refused", numbered(3, [("BANG", "IIIXIVVII")]), ["ALTERED"])
same("words the preamble does not print are refused", numbered("roman", [("A", "I")], words="as Greek"), ["SHAPE"])
same("a letter's number and its place, added down to one digit", numbered("place", [("GNASH", "87454"), ("GO", "88")]), [])
same("the same letter's digit at another place is refused", numbered("place", [("GNASH", "87455")]), ["ALTERED"])
same("a number whose name has the letter", numbered("oneToSix", [("WHV", "235"), ("UVX", "456")]), [])
same("a letter two numbers have, and nothing else to tell them", numbered("oneToSix", [("WE", "21")]), ["ALTERED"])
same("a number whose name has not the letter", numbered("oneToSix", [("WH", "26")]), ["ALTERED"])
same("either code needs the digits waiver", numbered("place", [("GO", "88")], digits=False), ["ALTERED", "SHAPE"])
same("a base needs the digits waiver", numbered(3, [("A", "1")], digits=False), ["ALTERED", "SHAPE"])
same("no attribute, no Roman spelling", altered([("GAG", "VIIIVII")], "letterValue", AS_DIGITS), ["1-across"])
roman = {"lettersAsNumbers": {"in": "roman", "words": "w"}}
same("a fill is read as that step", steps("ADA", "IIVI", pi.fill_ops(roman, "1-across"), ops=pi.alteration_ops(roman)),
     [{"op": "letterValue"}])

# A count the page misprints is meant for the word clued, not for the figures its light holds (listener-2211: AFRICA).
AFRICA = {"id": "x-9", "preamble": POSITIONS, "digits": True, "entries": [
    {"number": 33, "direction": "across", "position": {"x": 0, "y": 0}, "length": 7, "solution": "1618931",
     "clue": {"text": "Much slogged over", "enumeration": "5"},
     "alteration": {"from": "AFRICA", "steps": [{"op": "letterValue"}]}}]}
rows = pi.PRINTED_COUNT_WRONG
for meant, want in ("6", []), ("4", ["LENGTH"]):
    pi.PRINTED_COUNT_WRONG = {("x-9", "33-across"): ("5", meant, "a misprint")}
    found = []
    pi.check_printed_counts(AFRICA, found)
    same(f"a misprinted count meant as ({meant}) over an altered light", [f[0] for f in found], want)
pi.PRINTED_COUNT_WRONG = rows

if fails:
    print(f"{len(fails)} failed")
    sys.exit(1)
print("all passed")
