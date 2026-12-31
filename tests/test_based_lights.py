#!/usr/bin/env python3
# Lights entered to the base another light names (tools/based_lights.py, Listener 3213).
#
#     python3 tests/test_based_lights.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import based_lights as b
from _check import indented as check, fails

SAID = ("UNCLUED lights are all square. They, and the answers to the starred clues, are to be entered in _1ac_ fashion. One answer "
        "may be found in _Brewer_.")


def light(number, way, x, y, length, label=None, missing=False):
    return {"number": number, "direction": way, "position": {"x": x, "y": y}, "length": length,
            "clue": {"missing": True} if missing else {"text": "A clue"}, **({"label": label} if label else {})}


page = {"id": "listener-1", "preamble": SAID, "entries": [
    light(1, "across", 0, 0, 11), light(10, "across", 0, 1, 4, "10*"), light(21, "across", 4, 1, 3, missing=True),
    light(1, "down", 0, 0, 5)]}
good = {"1-across": "HEXADECIMAL", "10-across": "1B3F", "21-across": "5A4", "1-down": "H1RED"}


def wrong(**but):
    return "; ".join(b.faults(page, {**good, **{k.replace("_", "-"): v for k, v in but.items()}}))


check("the preamble says which lights, and which light names the base",
      b.stated(page) == {"light": "1-across", "unclued": True, "starred": True, "square": True})
check("they are the starred and the unclued", b.lights(page) == ({"10-across", "21-across"}, {"21-across"}))
check("the usual fashion is no base", b.stated({"preamble": "Unclued lights are all square. Answers are to be entered in the usual fashion."}) is None)
check("which lights must be said", b.stated({"preamble": "Answers are to be entered in 1ac fashion."}) is None)
check("no other puzzle has any", b.lights({"entries": []}) == (set(), set()) and b.faults({**page, "preamble": "Normal."}, good) == [])
check("a right fill has no fault", wrong() == "")
check("an unclued light is a square", "no square" in wrong(**{"21_across": "5A5"}))
check("I is no figure", "no hexadecimal number" in wrong(**{"10_across": "IB3F"}))
check("no number starts with 0", "no hexadecimal number" in wrong(**{"10_across": "0B3F"}))
check("the base is the one named", "no octal number" in wrong(**{"1_across": "OCTAL"}))
check("another word names none", "should name the base" in wrong(**{"1_across": "HEXAMETRICA"}))
check("a word holds no figure but the 1 and 0 that look like letters", "a figure in a word" in wrong(**{"1_down": "H3RED"}))
got = b.entered(page, {(0, 1): "I", (1, 1): "B", (0, 3): "I", (4, 1): "O"})
check("an I read in such a light is a 1, and elsewhere an I", got == {(0, 1): "1", (1, 1): "B", (0, 3): "I", (4, 1): "0"})
check("a word crossing it goes in with the figure", b.words(page, good) == {"1-down": {"from": "HIRED", "steps": [{"op": "symbol"}]}})
print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
