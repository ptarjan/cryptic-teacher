#!/usr/bin/env python3
"""A page whose answers go in by a code its printed heading spells, the puzzle's number with it (Listener 2401): the code is worked out
from the file, squares may then hold figures, and every clued answer is held to it (tools/heading_code.py)."""
import sys

import _path  # puts tools/ on sys.path
import heading_code
import puzzle_integrity
from _check import got_want_below as same, fails

SAYS = ("The answer to every clue must be encoded, using a simple substitution cipher, before entry into the diagram: the solver should deduce "
        "the code from the puzzle's heading.")
# CROSSWORD 1234 THIMBLE BY ABCD: a made-up heading of 26 characters, one for each letter.
PAGE = {"id": "listener-99999", "number": 1234, "title": "Thimble", "setter": "Abcd", "preamble": SAYS}


def entry(solution, answer=None):
    return {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": len(solution), "clue": {"text": "Feline"}, "solution": solution,
            **({"alteration": {"from": answer, "steps": [{"op": "substitution"}]}} if answer else {})}


same("the heading is the code", "".join(heading_code.code(PAGE).values()), "CROSSWORD1234THIMBLEBYABCD")
same("a heading of another length is not", heading_code.code({**PAGE, "title": "Hat"}), None)
same("nor one the preamble does not name", heading_code.code({**PAGE, "preamble": "Answers must be encoded, using a simple substitution cipher."}), None)
held = {**PAGE, "entries": [entry("OCB", "CAT")]}
same("an answer that goes in by it", heading_code.filed({**held, "entries": [entry("OCE", "CAT")]}), [])
same("a wrong letter", heading_code.filed({**held, "entries": [entry("OCC", "CAT")]}),
     ["1-across: by the code of the page's heading CAT goes in as OCE, not OCC"])
same("an answer without what it was", len(heading_code.filed({**held, "entries": [entry("OCE")]})), 1)
same("figures come from the number", heading_code.filed({**held, "entries": [entry("CR1", "ABJ")]}), [])
flags = []
puzzle_integrity.check_alterations({**held, "digits": True, "entries": [entry("OCC", "CAT")]}, flags)
same("the write gate asks it", sum("page's heading" in why for _, _, why in flags), 1)
same("the packet says what the fill needs", (len(heading_code.told(PAGE)), heading_code.told({})), (2, []))

# A title that is the key to the digits (Listener 4299): its ten letters are 0 to 9 in order, and the other letters' digits stay the solver's.
KEYED = {**PAGE, "title": "Big Lunch-fry", "digits": True, "preamble": "Using the title as a key to match these groups to the digits 0 to 9, each cell's "
         "contents must be encoded to a digit.", "preambleGrants": [{"grants": ["lettersAsDigits"], "words": "encoded to a digit"}]}
same("eleven letters are no key", heading_code.title_digits(KEYED), {})
KEYED["title"] = "Big Lunch-fo"
same("the title's letters in order", heading_code.title_digits(KEYED), dict(zip("BIGLUNCHFO", "0123456789", strict=True)))
same("a letter twice is no key", heading_code.title_digits({**KEYED, "title": "Big Lunch-fi"}), {})
same("nor a title the preamble does not name", heading_code.title_digits({**KEYED, "preamble": "Each cell must be encoded to a digit."}), {})


def by_title(solution, answer):
    flags = []
    e = {**entry(solution), "alteration": {"from": answer, "steps": [{"op": "letterValue"}]}}
    puzzle_integrity.check_alterations({**KEYED, "entries": [e]}, flags)
    return [why for _, _, why in flags]


same("a word entered by the key", by_title("247", "GUH"), [])
same("a letter not in the title is free", by_title("245", "GUT"), [])
same("one against the key", by_title("248", "GUH"), ["1-across: one letter is one digit throughout, not H=8, elsewhere 7"])
sys.exit(1 if fails else 0)
