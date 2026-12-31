#!/usr/bin/env python3
"""Answers entered in the cipher of a key-word's square (tools/cipher_square.py)."""
import sys

import _path  # puts tools/ on sys.path
import cipher_square
import genius_puzzles
import puzzle_integrity
from _check import got_want_below as same, fails

SAYS = ("A 5x5 cipher-square consists of an eleven-letter key-word followed by the rest of the alphabet in alphabetical order. "
        "The letter I does service for both I and J. The cipher uses two-letter combinations of A,B,C,D and E to identify each letter's row and column.")


def page(key="SWITCHBLADE", entered="AAACDC", steps=({"op": "encipher"},), count="3"):
    return {"id": "x-1", "preamble": SAYS, "cipher": {"key": key, "words": "The letter I does service for both I and J"},
            "entries": [{"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": 6, "clue": {"text": "Drink", "enumeration": count},
                         "solution": entered, "alteration": {"from": "SIP", "steps": list(steps)}}]}


def altered(puzzle):
    flags = []
    puzzle_integrity.check_alterations(puzzle, flags)
    return [why for _, _, why in flags]


# The page's own example: with SWITCHBLADE for key-word, SIP is AA AC DC and CA enciphers E.
same("the page's example of SIP", altered(page()), [])
same("the page's example of E", cipher_square.square("SWITCHBLADE")["E"], "CA")
same("a wrong letter is refused", altered(page(entered="AACADC")), ["1-across: step 1 'encipher' does not turn SIP into AACADC"])
same("J is I", cipher_square.enciphers(page())("JIP", "ACACDC"), True)
same("a fill's step is found", genius_puzzles.steps_for("SIP", "AAACDC", puzzle_integrity.fill_ops(page(), "1-across"), ops=puzzle_integrity.alteration_ops(page())),
     [{"op": "encipher"}])
plain = {k: v for k, v in page().items() if k != "cipher"}
same("a page that files no cipher has no such step", ("encipher" in puzzle_integrity.fill_ops(plain, "1-across"), altered(plain)),
     (False, ["1-across: step 1 'encipher' does not turn SIP into AAACDC"]))
same("a key-word of another length is refused", altered(page(key="SWITCH", entered="AAACDD"))[0],
     "cipher: the key-word has 11 letters, no two alike and none a J, and SWITCH is not that")
same("a light with one square a letter is not in cipher", altered(page(count="6")),
     ["1-across: an answer in cipher takes two squares a letter, and its clue counts 6 for 6 squares"])
same("one with two is", altered(page(steps=[{"op": "replacement"}]))[0],
     "1-across: an answer in cipher takes two squares a letter, and its clue counts 3 for 6 squares")
same("a preamble that describes no square has none", cipher_square.faults({**page(), "preamble": "The letter I does service for both I and J."}),
     ["cipher: the preamble describes no square of a key-word and the rest of the alphabet"])

sys.exit(1 if fails else 0)
