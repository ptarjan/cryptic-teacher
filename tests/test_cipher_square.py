#!/usr/bin/env python3
"""Answers entered in the cipher of a key-word's square (tools/cipher_square.py)."""
import sys

import _path  # puts tools/ on sys.path
import cipher_square
import genius_puzzles
import puzzle_integrity
import puzzle_schema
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

# The other kind: a code the page does not describe, for the clues with a star (Listener 3240).
CODE = "All clues are normal: whilst the answers to the two asterisked clues must be entered in code."


def coded(pairs=None, starred=("*", "*", ""), grid=("PTTH", "THPT", "PALP"), says=CODE):
    lights = [{"number": n, "direction": "across", "position": {"x": 0, "y": n - 1}, "length": 4, "solution": got,
               "clue": {"text": star + "Drink", "enumeration": "2" if plain else "4"}, **({"alteration": {"from": plain, "steps": [{"op": "encipher"}]}} if plain else {})}
              for n, star, got, plain in zip((1, 2, 3), starred, grid, ("SA", "AS", ""))]
    return {"id": "x-2", "preamble": says, "cipher": {"pairs": pairs or {"A": "TH", "S": "PT"}, "words": "must be entered in code"}, "entries": lights}


same("two starred answers in code", altered(coded()), [])
same("a wrong pair is refused", altered(coded(grid=("PTTH", "THPA", "PALP"))), ["2-across: step 1 'encipher' does not turn AS into THPA"])
same("a clue that lost its star is refused", cipher_square.faults(coded(starred=("*", "", ""))),
     ["cipher: the preamble has two answers in code, and the clues with a star are ['1-across']",
      "cipher: the answers in code are those of the clues with a star, and ['2-across'] are one and not the other"])
same("a starred answer that went in plain is refused", cipher_square.faults(coded(starred=("*", "", "*")))[0],
     "cipher: the answers in code are those of the clues with a star, and ['2-across', '3-across'] are one and not the other")
same("one pair for two letters is refused", cipher_square.faults(coded(pairs={"A": "TH", "S": "TH"})), ["cipher: `pairs` does not give each letter two letters of its own"])
same("a pair no answer shows is refused", cipher_square.faults(coded(pairs={"A": "TH", "S": "PT", "Q": "XX"})),
     ["cipher: no answer in code has the letters ['Q'], so nothing in the grid shows their pairs"])
same("a preamble with no code has none", cipher_square.faults(coded(says="The clues with a star must be entered in code."))[0],
     "cipher: the preamble has no answers to starred clues entered in code")

def shape(**cipher):
    """What the schema says of a `cipher` of this shape."""
    return [e for e in puzzle_schema.validate({**coded(), "cipher": {**cipher, "words": "must be entered in code"}}) if "cipher" in e]


same("the schema takes a square's key-word", shape(key="SWITCHBLADE"), [])
same("the schema takes a code's pairs", shape(pairs={"A": "TH", "S": "PT"}), [])
same("the schema refuses both at once", len(shape(key="SWITCHBLADE", pairs={"A": "TH"})), 1)
same("the schema refuses neither", len(shape()), 1)
same("the schema refuses a pair of three letters", len(shape(pairs={"A": "THE"})), 1)

sys.exit(1 if fails else 0)
