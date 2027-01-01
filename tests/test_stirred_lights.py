#!/usr/bin/env python3
# Answers a preamble counts as stirred before entry (tools/stirred_lights.py, Listener 3689), and filing them from print.
#
#     python3 tests/test_stirred_lights.py
import copy

import _path  # puts tools/ on sys.path
import hand_answers
import puzzle_integrity
import stirred_lights
from _check import indented as check, fails

SAID = "Four-letter radials read from outer edge to centre, but two of these must be stirred before entry."


def page(words, preamble=SAID):
    return {"id": "listener-3689", "preamble": preamble, "dimensions": {"cols": len(words), "rows": 4}, "lightPaths": "line",
            "board": {"shape": "round"}, "entries": [
                {"number": n + 1, "direction": "down", "position": {"x": n, "y": 0}, "length": 4, "clue": {"text": "A clue"},
                 "solution": word or None} for n, word in enumerate(words)], "solutions": {"origin": "unsolved"}}


def filed(puzzle, *rows):
    """(the puzzle with `rows` put in as hand_answers.apply does, what is refused)."""
    puzzle = copy.deepcopy(puzzle)
    rows, answers, why = hand_answers.stirred_rows(puzzle, [("listener-3689", n, "down", word) for n, word in rows])
    for _, number, direction, word in () if why else rows:
        why = why or hand_answers.fill(puzzle, number, direction, word, replace=True)
    return puzzle, why or hand_answers.stir(puzzle, rows, answers)


check("the count is read, and that it is of the radials", stirred_lights.said(page([])) == (2, True))
check("a count of other answers is not of the radials", stirred_lights.said({"preamble": "Of the answers, six of them are to be jumbled before entry."}) == (6, False))
check("a page that stirs none has no count", stirred_lights.said({"preamble": "Two of these must be found."}) is None)
blank = page(["", "", ""])
check("ANSWER>ENTRY is read off a line", hand_answers.parse("listener-3689 1D STAR>RATS") == [("listener-3689", 1, "down", "STAR>RATS")])
done, why = filed(blank, (1, "STAR>RATS"), (2, "SPOT>TOPS"), (3, "PLAN"))
check("the count of stirred answers is filed", why is None and [e["solution"] for e in done["entries"]] == ["RATS", "TOPS", "PLAN"]
      and [e.get("alteration", {}).get("from") for e in done["entries"]] == ["STAR", "SPOT", None])
flags = []
puzzle_integrity.check_alterations(done, flags)
check("the filed page has no fault", flags == [])
check("one too few is refused once all are solved", "1 answers are stirred" in str(filed(blank, (1, "STAR>RATS"), (2, "SPOT"), (3, "PLAN"))[1]))
check("but not while a light is blank", filed(blank, (1, "STAR>RATS"), (2, "SPOT"))[1] is None)
check("one too many is refused at once", "3 answers are stirred" in str(filed(blank, (1, "STAR>RATS"), (2, "SPOT>TOPS"), (3, "PLAN>NALP"))[1]))
check("other letters are refused", "not the letters of STAR" in str(filed(blank, (1, "STAR>RATE"))[1]))
check("so is an answer entered as it stands", "not the letters of STAR" in str(filed(blank, (1, "STAR>STAR"))[1]))
check("and a page that stirs none", "no answer stirred" in str(filed(page([""], "Radials read inwards."), (1, "STAR>RATS"))[1]))
check("another word put in the light is not stirred", "alteration" not in filed(done, (1, "PLUM"))[0]["entries"][0])
across = copy.deepcopy(done)
across["entries"][0]["direction"] = "across"
check("a light that is no radial is not one of them", any("says it of the radials" in why for why in stirred_lights.faults(across)))

print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
