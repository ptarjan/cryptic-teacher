#!/usr/bin/env python3
# definedByPreamble stands in for `definitions` only where the puzzle prints a
# preamble, and never beside a definition.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import puzzle_schema
import validate_annotations as v
from _check import want_any_got as check, fails

def errors(ann, preamble=None):
    base = {"type": ["charade"], "answer": "TURNSTONE", "explanation": {"walkthrough": "w"},
            "assembly": {"pieces": ["TURNS", "TONE"]},
            "blocks": [{"clueFragment": "Changes", "gives": "TURNS"},
                       {"clueFragment": "colour", "gives": "TONE"}]}
    puzzle = {"id": "azed-1", "entries": [{"number": 1, "direction": "across",
              "clue": {"text": "Changes colour", "enumeration": "9"}, "solution": "TURNSTONE",
              "annotation": {**base, **ann}}]}
    if preamble:
        puzzle["preamble"] = preamble
        puzzle["preambleGrants"] = [{"grants": ["noDefinition"], "words": preamble}]
    return [e for e in v.validate_puzzle(puzzle_schema.order(puzzle))[1]
            if "missing annotation field 'blocks'" not in e
            and ("definition" in e or "Preamble" in e or "preamble" in e)]

check("flag with a preamble replaces the definition", False,
      errors({"definedByPreamble": True}, "Unclued answers are birds."))
check("flag without a preamble", True, errors({"definedByPreamble": True}))
check("flag beside a definition", True,
      errors({"definedByPreamble": True, "definitions": [{"text": "colour", "at": 8}]}, "Undefined birds."))
check("flag false is not a spelling of absent", True,
      errors({"definedByPreamble": False, "definitions": [{"text": "colour", "at": 8}]}, "Undefined birds."))
check("no flag, no definition", True, errors({}, "Undefined birds."))

# The first check mends a flag that sits beside a definition in a puzzle with no preamble
# (annotate audit 10-30), and leaves every other shape to the validator.
import apply_annotations as A
defd = {"definedByPreamble": True, "definitions": [{"text": "colour", "at": 8}], "x": 1}
bare = {"definedByPreamble": True, "x": 1}
mended = A.drop_spare_preamble_flag(defd, {"entries": []})
check("spare flag beside a definition is dropped", False,
      [] if "definedByPreamble" not in mended and mended["definitions"] == defd["definitions"] else ["kept"])
check("flag with no definition stays (the preamble we lack)", False,
      [] if A.drop_spare_preamble_flag(bare, {"entries": []}) == bare else ["changed"])
check("a puzzle with a preamble is the validator's", False,
      [] if A.drop_spare_preamble_flag(defd, {"entries": [], "preamble": "Birds."}) == defd else ["changed"])
check("so is one with a theme clue", False,
      [] if A.drop_spare_preamble_flag(defd, {"entries": [], "themeClue": "1-across"}) == defd else ["changed"])
check("no puzzle given, nothing mended", False,
      [] if A.drop_spare_preamble_flag(defd, None) == defd else ["changed"])
# the refusal says what to write
msg = [e for e in v.validate_puzzle(puzzle_schema.order({"id": "azed-1", "entries": [{"number": 1,
       "direction": "across", "clue": {"text": "Changes colour", "enumeration": "9"},
       "solution": "TURNSTONE", "annotation": {"definedByPreamble": True}}]}))[1]
       if "has no preamble" in e]
check("refusal keeps the alert's prefix and names the way out", False,
      [] if msg and "as `def` and drop the flag" in msg[0] else msg)
import discard_alert
check("discard_alert still reads it as the silent kind", False,
      [] if discard_alert.silent({}, msg) else msg)
# Only a clue the preamble's reading covers may use it, whatever the series (preamble_grants).
import shape_queue


def refused(pid, preamble=None, grants=None, queued=False):
    puzzle = {"id": pid, "entries": [{"number": 1, "direction": "across",
              "clue": {"text": "Changes colour", "enumeration": "9"}, "solution": "TURNSTONE",
              "annotation": {"type": ["charade"], "answer": "TURNSTONE", "definedByPreamble": True,
                             "blocks": [{"clueFragment": "Changes", "gives": "TURNS"},
                                        {"clueFragment": "colour", "gives": "TONE"}]}}]}
    if pid.startswith("authored"):
        puzzle["series"] = "authored"  # is_authored reads the field, never the id
    if preamble:
        puzzle["preamble"] = preamble
    if grants is not None:
        puzzle["preambleGrants"] = grants
    real = shape_queue.rows
    shape_queue.rows = lambda: [{"id": f"{pid}#1a", "reason": "definedByPreamble outside preamble device"}] if queued else []
    try:
        errs, warns = v.validate_puzzle(puzzle_schema.order(puzzle))[1:3]
    finally:
        shape_queue.rows = real
    return ([m for m in errs if "definedByPreamble is not allowed" in m],
            [m for m in warns if "definedByPreamble is not allowed" in m])


SAYS = "The answers across are birds, undefined."
YES = [{"grants": ["noDefinition"], "clues": ["across"], "words": "across are birds, undefined"}]
for s in ("genius", "azed", "times", "cryptic"):
    check(f"{s}: a clue the preamble covers may use it", False, refused(f"{s}-1", SAYS, YES)[0])
    check(f"{s}: a clue it does not cover is refused", True, refused(f"{s}-1", SAYS, [{**YES[0], "clues": ["down"]}])[0])
    check(f"{s}: a preamble that grants nothing is refused", True, refused(f"{s}-1", SAYS, [])[0])
    check(f"{s}: a preamble not read yet is refused", True, refused(f"{s}-1", SAYS)[0])
check("an authored puzzle is left to its own preamble check", False, refused("authored-1", SAYS)[0])
e, w = refused("times-1", "Birds.", queued=True)
check("a queued clue is a warning, not an error", False, e)
check("a queued clue warns", True, w)

# Rows of a run over ftcryptic-9505 that failed its first check on `missing explanation.definitionFit`: it read
# the grant as wordplayOnly. Its copy of the puzzle now says the fit is owed, and so does the warning.
import annotate_rows
import preamble_grants

ROWS = {"3-down": ["del<loses her head>([Liza]BETTY, B)", None, {"Liza": "Liza and Betty are both short forms of Elizabeth",
                   "loses her head": "to lose the head is to be without what comes first"}, "A girl panics.",
                   "The puzzle's note says some clues are wordplay alone, and this is one: 'her' only refers back to Liza.",
                   None, "head", "pun", False, {"definedByPreamble": True}],
        "4-across": ["ana<roughly>([Push Lana])", None, {"roughly": "roughly means in a disorderly manner"},
                     "Someone is told to give a woman a hard shove.",
                     "The puzzle's note says some clues are wordplay alone, and this is one: no words here define the answer.",
                     None, "roughly", "none", False, {"definedByPreamble": True}]}
GRANTED = {"preambleGrants": [{"grants": ["noDefinition"], "clues": list(ROWS), "words": "subsidiary indicators only"}]}
for eid, row in ROWS.items():
    clue = annotate_rows.from_row(row)
    check(f"{eid}: the row carries no fit to move", False, "definitionFit" in clue)
    warns = []
    v.check_definition_fit("4A", {"definedByPreamble": True, "answer": "PAULNASH", "explanation": {
        "walkthrough": clue["walkthrough"]}}, [], warns)
    check(f"{eid}: the warning keeps the backlog's marker and says what to write", True,
          "no explanation.definitionFit" in warns[0] and "what PAULNASH is" in warns[0]
          and "means the definition" not in warns[0])
check("a run writing a granted clue is told", True, preamble_grants.fit_owed(GRANTED, ["1-down", "4-across"]))
check("a run writing none is not", False, preamble_grants.fit_owed(GRANTED, ["1-down"]))
check("nor is a puzzle without the grant", False, preamble_grants.fit_owed({}, list(ROWS)))

# A definitionFit that only says no word defines the answer is refused; one that says anything of the answer or its
# theme stands. Published rows, both kinds (12-27: 4013 flagged clues sorted, 42 of them this filler).
SAYS_NOTHING = [
    ("TURNER", "Nothing in the clue defines it: the puzzle's note says some clues are wordplay alone, and what those "
               "entries share is for the solver to find."),
    ("STUBBS", "Cigarette remains and tobacco both feed the wordplay, so nothing defines it; the puzzle's note says "
               "such entries share a link."),
    ("BALTHAZAR", "No words here define the answer: the preamble says the thematic entries are clued by wordplay only, "
                  "so the link to the theme takes the place of a definition."),
    ("JESUSCHRISTSUPERSTAR", "The clue prints no definition; the preamble's themed group supplies it."),
    ("DIVISION", "The puzzle's preamble names this light as a member of its series, and that takes the place of a "
                 "meaning in the clue."),
    ("AIRFORCE", "The clue offers wordplay only, with nothing that defines the phrase; the preamble says the clues to "
                 "its linked sets may be incomplete."),
    ("ALIMA", "Nothing in the passage describes the lost word, so only the restored sentence and the crossing letters "
              "confirm it."),
]
SAYS_SOMETHING = [
    ("HELSINKI", "Nothing in the clue defines it, as the preamble warns; it is the capital of Finland."),
    ("ENTER", "Nothing in the clue defines it: the word taken out means to go in."),
    ("STARLIGHT", "The preamble withholds a definition; this Lloyd Webber show about roller-skating trains is built "
                  "wholly from the wordplay pieces."),
    ("BEECHING", "The clue gives no definition; the word the wordplay builds means begging earnestly."),
    ("MONUMENT", "As an asterisked clue it has no definition; the preamble links it with the other London Underground "
                 "stations in the puzzle."),
    ("IGUANA", "The preamble's theme of twelve reptiles supplies this tropical American lizard; the clue gives only "
               "wordplay."),
    ("PICKWICK", "No word of the clue describes this surname; the preamble warns that it is one of eight by the same "
                 "author."),
    ("STEPHEN", "Nine or so popes had this name, so it is one of the group the preamble describes."),
]
FILLER_WHY = "fillerFit: " + shape_queue.WHY["fillerFit"]


def fitted(answer, fit, flag=True):
    ann = {"explanation": {"definitionFit": fit}, "wordplay": {"clue": "x", "gives": answer}}
    return {"number": 1, "direction": "across", "clue": {"text": "x"}, "solution": answer,
            "annotation": {**ann, "definedByPreamble": True} if flag else ann}


def filed(entry, queued):
    """(errors, warnings) of the validator's check, the redo list holding the clue or not."""
    real, errs, warns = shape_queue.rows, [], []
    shape_queue.rows = lambda: [{"id": "ftcryptic-1#1a", "reason": FILLER_WHY}] if queued else []
    try:
        v.check_filler_fit("ftcryptic-1", "1A", entry["annotation"], entry, errs, warns)
    finally:
        shape_queue.rows = real
    return errs, warns


for answer, fit in SAYS_NOTHING:
    entry = fitted(answer, fit)
    errs, warns = filed(entry, False)
    check(f"{answer}: filler is refused on a fresh hint, saying what to write", True,
          errs and f"Write what {answer} is" in errs[0])
    errs, warns = filed(entry, True)
    check(f"{answer}: a queued one only warns", True, warns and not errs)
    check(f"{answer}: and its row is not settled", False, shape_queue.settled(entry, FILLER_WHY))
    check(f"{answer}: the redo gate refuses it again", True,
          "fillerFit" in (A.redo_refusal(entry, entry["annotation"], {"1-across": FILLER_WHY}, None) or ""))
for answer, fit in SAYS_SOMETHING:
    entry = fitted(answer, fit)
    check(f"{answer}: a sentence on the answer or its theme passes", False, filed(entry, False)[0])
    check(f"{answer}: and settles the row", True, shape_queue.settled(entry, FILLER_WHY))
check("a clue with a definition is not this check's", False, filed(fitted("ALIMA", SAYS_NOTHING[-1][1], False), False)[0])
old, new = (fitted("HELSINKI", f)["annotation"] for f in (SAYS_NOTHING[0][1], SAYS_SOMETHING[0][1]))
check("a redo of the sentence alone lands", False, A.redo_adds_nothing(old, new, FILLER_WHY))
check("a queued one keeps its walkthrough on the site", True, "fillerFit" in shape_queue.SHOWING_DETECTORS)
whole = {"id": "azed-1", "preamble": SAYS, "preambleGrants": YES, "entries": [{
    "number": 1, "direction": "across", "clue": {"text": "Changes colour", "enumeration": "9"}, "solution": "TURNSTONE",
    "annotation": {"definedByPreamble": True, "explanation": {"definitionFit": SAYS_NOTHING[0][1]}}}]}
check("validate_puzzle files it", True,
      [m for m in v.validate_puzzle(puzzle_schema.order(whole))[1] if "only says that no word" in m])

if fails:
    raise SystemExit(1 if fails else 0)
print("all definedByPreamble checks passed")
