#!/usr/bin/env python3
# A preamble that puts a clue's definition in another clue (Listener 2310's bluffs: "the definition belongs to another
# word of the same length elsewhere in the diagram"): an entry's `definitionSource` names the entry whose printed clue
# holds its definition, the wordplay staying in its own clue. The mirror of `wordplaySource` (test_wordplay_source.py),
# strict by default: valid only where the preamble says so, a permutation of sources. Beside `wordplaySource`
# only where the preamble says both are misplaced (Listener 3105).
import _path  # puts tools/ on sys.path
import copy
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import annotation
import apply_annotations as A
import apply_solution
import definitions
import mend_crossref_words
import puzzle_integrity as PI
import puzzle_schema
import shape_queue
import validate_annotations as v
import wordplay
from _check import want_got_args as check, fails


def entry(n, text, solution):
    return {"number": n, "direction": "across", "position": {"x": 0, "y": n - 1}, "length": len(solution),
            "clue": {"text": text, "enumeration": str(len(solution))}, "solution": solution}


PREAMBLE = ("In each bluff the subsidiary indications lead to the answer to be entered at the clue-number, but the "
            "definition belongs to another word of the same length elsewhere in the diagram.")
# Clue 1's wordplay builds CAT, its printed definition "Hound" is DOG's; clue 2's wordplay builds DOG, "Pet" is CAT's.
E1 = entry(1, "Hound; C and AT", "CAT")
E2 = entry(2, "Pet; D plus OG", "DOG")
PUZZLE = {"id": "t-1", "preamble": PREAMBLE, "definitionSwap": {"within": "length"}, "entries": [E1, E2]}

check("the listener-2310 wording is read", True, definitions.definition_elsewhere(PUZZLE))
check("an ordinary preamble is not", False, definitions.definition_elsewhere({"preamble": "Each clue contains a definition."}))
check("a wordplay swap is not", False, definitions.definition_elsewhere(
    {"preamble": "Each clue holds the wordplay of the other."}))
check("no preamble is not", False, definitions.definition_elsewhere({}))


def written(puzzle):
    """Both clues annotated as a run writes them, applied as apply does (definitionSource moved onto the entry)."""
    p = copy.deepcopy(puzzle)
    runs = {"1-across": {"def": "Pet", "wp": "[C] + [AT]", "definitionSource": "2-across"},
            "2-across": {"def": "Hound", "wp": "[D] + [OG]", "definitionSource": "1-across"}}
    for e in p["entries"]:
        eid = annotation.entry_id(e)
        e["annotation"] = A.normalize(runs[eid], e, p["entries"])
        A.move_alteration(e)
    return p


p = written(PUZZLE)
e1, e2 = p["entries"]
check("the source moves onto the entry", ["2-across", "1-across"], [e1.get("definitionSource"), e2.get("definitionSource")])
check("the annotation no longer holds it", [False, False],
      ["definitionSource" in e1["annotation"], "definitionSource" in e2["annotation"]])
check("the definition's `at` is the source clue's", E2["clue"]["text"].index("Pet"), e1["annotation"]["definitions"][0]["at"])
check("a leaf's `at` is the entry's own clue", E1["clue"]["text"].index("C and") , e1["annotation"]["wordplay"]["parts"][0]["at"])
check("the definition clue is the source's", E2["clue"]["text"], annotation.definition_clue(e1, p))
check("an entry with no source takes its own clue", E1["clue"]["text"], annotation.definition_clue(E1, p))
check("the definitions other entries took from a clue are held there", [(0, "Pet")], annotation.held_definitions(e2, p))

view = annotation.view(e1["annotation"], e1, p)
check("link words skip the definition another entry took from this clue", ["and"], view.get("linkWords"))
check("the second clue likewise", ["plus"], annotation.view(e2["annotation"], e2, p).get("linkWords"))


def refused(run, entry_, entries):
    try:
        A.normalize(run, entry_, entries)
        return "accepted"
    except wordplay.WordplayError:
        return "refused"


bad = copy.deepcopy(PUZZLE)
check("a definition that is not in the source clue is refused", "refused",
      refused({"def": "Hound", "wp": "[C] + [AT]", "definitionSource": "2-across"}, bad["entries"][0], bad["entries"]))
check("a source that is no entry is refused", "refused",
      refused({"def": "Pet", "wp": "[C] + [AT]", "definitionSource": "9-across"}, bad["entries"][0], bad["entries"]))
check("wordplay words of the source clue are not this clue's", "refused",
      refused({"def": "Pet", "wp": "[D] + [OG]", "definitionSource": "2-across"}, bad["entries"][0], bad["entries"]))
check("a source beside a wordplaySource is refused", "refused",
      refused({"def": "Pet", "wp": "[C] + [AT]", "definitionSource": "2-across", "wordplaySource": "2-across"},
              bad["entries"][0], bad["entries"]))
check("a source must be a string", "refused",
      refused({"def": "Pet", "wp": "[C] + [AT]", "definitionSource": 2}, bad["entries"][0], bad["entries"]))

# the validator reads the definition against the source clue, and only where the preamble says so
errs = [m for m in v.validate_puzzle(puzzle_schema.order(copy.deepcopy(p)))[1]
        if "not found in clue" in m or "definitionSource" in m]
check("no clue-quote or source error", [], errs)
q = copy.deepcopy(p)
q["preamble"] = "Each clue contains a definition."
errs = [m for m in v.validate_puzzle(puzzle_schema.order(q))[1] if "definitionSource" in m]
check("a source where the preamble does not grant it is an error", True, len(errs) >= 2)


def flags(puzzle):
    out = []
    PI.check_definition_sources(puzzle, out)
    return [f[2] for f in out]


check("a permutation within the declared group passes", [], flags(p))
q = copy.deepcopy(p)
q["entries"][1]["definitionSource"] = "2-across"
check("an entry's own clue is not a source", 1, len([f for f in flags(q) if "the entry itself" in f]))
q = copy.deepcopy(p)
q["entries"].append(entry(3, "Third; X", "OWL"))
q["entries"][2]["definitionSource"] = "2-across"
check("two entries sharing a source are refused", 1, len([f for f in flags(q) if "also" in f]))
q = copy.deepcopy(p)
q["entries"][0]["definitionSource"] = "7-across"
check("a source that is no entry is flagged", 1, len([f for f in flags(q) if "no entry" in f]))
q = copy.deepcopy(p)
q["definitionSwap"] = {"within": "initial"}
check("sources outside the same-initial group are flagged", 2, len([f for f in flags(q) if "same initial" in f]))
q = copy.deepcopy(p)
q["entries"].append(entry(3, "Third; X", "OWLS"))
q["entries"][0]["definitionSource"] = "3-across"
check("sources outside the same-length group are flagged", 1, len([f for f in flags(q) if "same length" in f]))
q = copy.deepcopy(p)
del q["entries"][1]["definitionSource"]
check("a swap that is not a permutation is flagged", 1, len([f for f in flags(q) if "permute" in f]))
q = copy.deepcopy(p)
q["preamble"] = "Each clue contains a definition."
check("a source the preamble does not grant is flagged", 1, len([f for f in flags(q) if "does not say" in f]))
q = copy.deepcopy(p)
del q["preamble"]
check("a source with no preamble is flagged", 1, len([f for f in flags(q) if "does not say" in f]))
q = copy.deepcopy(p)
for e in q["entries"]:
    del e["definitionSource"]
check("a swap with no source is flagged", 1, len([f for f in flags(q) if "no entry has" in f]))
check("a plain puzzle is clean", [], flags({"id": "t-2", "entries": [E1, E2]}))

quotes = []
PI.check_annotation_quotes(p, quotes)
check("the definition is quoted from the source clue, the wordplay from its own", [], quotes)
q = copy.deepcopy(p)
q["entries"][0]["annotation"]["definitions"][0]["text"] = "Hound"
quotes = []
PI.check_annotation_quotes(q, quotes)
check("a definition the source clue does not print is flagged", 1, len(quotes))

check("the schema takes the field and the puzzle key", [], [m for m in puzzle_schema.validate(puzzle_schema.order(copy.deepcopy(p)))
                                                            if not m.startswith(("$: missing required key", "$: matches none"))])

# apply_solution: a fill states a definition printed in another clue of the same length only where the preamble says so
fill_defs = {"1-across": "Pet", "2-across": "Hound"}
answers = {"1-across": "CAT", "2-across": "DOG"}
check("a definition printed in another clue stands where the preamble grants it", [],
      apply_solution.check_definitions(copy.deepcopy(PUZZLE), fill_defs, answers=answers))
plain = {**copy.deepcopy(PUZZLE), "preamble": "Each clue contains a definition."}
check("and is refused where it does not", 2, len(apply_solution.check_definitions(plain, fill_defs, answers=answers)))
longer = copy.deepcopy(PUZZLE)
longer["entries"][1] = entry(2, "Pet; D plus OGS", "DOGS")
check("a clue of another length does not hold it", 1,
      len(apply_solution.check_definitions(longer, {"1-across": "Pet", "2-across": "Pet"}, answers={"1-across": "CAT", "2-across": "DOGS"})))

# Every reader of a definition's `at` reads the source clue (listener-2310's apply died placing them in the own clue).
q = copy.deepcopy(p)
for e in q["entries"]:
    del e["annotation"]["definitions"][0]["at"]
check("place_puzzle finds each definition in its source clue", [0, 0],
      [e["annotation"]["definitions"][0]["at"] for e in definitions.place_puzzle(q)["entries"]])
q = copy.deepcopy(p)
q["entries"][0]["annotation"]["definitions"][0]["at"] = 3
check("mend_stale_offsets reads the source clue", (["1-across 'Pet' at 0"], []), definitions.mend_stale_offsets(q))
check("and leaves a right one alone", ([], []), definitions.mend_stale_offsets(copy.deepcopy(p)))
q = copy.deepcopy(p)
q["entries"][0]["clue"]["text"] = ""
check("a blank clue of its own still has its definition placed", ["1-across"],
      [eid for eid, _, clue in definitions.held_clues(q) if clue == E2["clue"]["text"]])
check("and the entry defined in the blank clue is skipped", 1, len(list(definitions.held_clues(q))))
q = copy.deepcopy(p)
q["entries"][0]["definitionSource"] = "9-across"
try:
    definitions.place_puzzle(q)
    check("a source that is no entry stops the placing", True, False)
except ValueError as err:
    check("a source that is no entry stops the placing", True, "9-across" in str(err))
q = copy.deepcopy(p)
check("the entry's own text can change without its definition in it", True,
      definitions.set_clue_text(q["entries"][0], "Big Hound; C and AT"))
check("its definition stays at its place in the source clue", 0, q["entries"][0]["annotation"]["definitions"][0]["at"])
check("its wordplay moved with the text", 11, q["entries"][0]["annotation"]["wordplay"]["parts"][0]["at"])
check("the other entry's definition follows when the puzzle is placed", 4,
      definitions.place_puzzle(q)["entries"][1]["annotation"]["definitions"][0]["at"])
definitions.set_clue_text(q["entries"][0], "C and AT")
try:
    definitions.place_puzzle(q)
    check("a source clue that lost the definition is refused, naming the entry", True, False)
except ValueError as err:
    check("a source clue that lost the definition is refused, naming the entry", True, "2-across" in str(err))
moved = copy.deepcopy(p)
moved["entries"][0]["clue"]["text"] = "Big Hound; C and AT"
moved = definitions.place_puzzle(definitions.carry_changed_texts(p, moved))
check("carry_changed_texts then placing moves both", (11, 0, 4),
      (moved["entries"][0]["annotation"]["wordplay"]["parts"][0]["at"],
       moved["entries"][0]["annotation"]["definitions"][0]["at"], moved["entries"][1]["annotation"]["definitions"][0]["at"]))
check("a number inside another entry's definition is no spare cross-reference", [],
      mend_crossref_words.unquoted_numbers({}, "Form 6; C and AT", [(0, "Form 6")]))
judged = shape_queue._judged(e1, e1["annotation"], [{"text": "Hound", "at": 0}], False)
check("the redo queue tests the wordplay against the definitions printed in its clue", ["Hound"],
      [d["text"] for d in judged["definitions"]])
check("and still judges its link words", False, "_sourceDefinition" in judged)

# Listener 3105: each clue holds one other entry's definition and a third's wordplay, of any length
BOTH = ("Each clue contains a definition and a subsidiary indication, but these are both misplaced and relate to two other "
        "entries elsewhere in the crossword.")
zig = {"id": "t-3", "preamble": BOTH, "entries": [entry(1, "Hound; OW with L", "CAT"), entry(2, "Night bird; C and ATS", "DOGS"),
                                                  entry(3, "Pet; D plus OGS", "OWL")]}
zig["entries"][0]["solution"], zig["entries"][0]["length"] = "CATS", 4
runs = {"1-across": {"def": "Pet", "wp": "[C] + [ATS]", "definitionSource": "3-across", "wordplaySource": "2-across"},
        "2-across": {"def": "Hound", "wp": "[D] + [OGS]", "definitionSource": "1-across", "wordplaySource": "3-across"},
        "3-across": {"def": "Night bird", "wp": "[OW] + [L]", "definitionSource": "2-across", "wordplaySource": "1-across"}}


def zigzag(puzzle):
    p = copy.deepcopy(puzzle)
    for e in p["entries"]:
        e["annotation"] = A.normalize(runs[annotation.entry_id(e)], e, p["entries"], p)
        A.move_alteration(e)
    return p


z = zigzag(zig)
check("both sources move onto the entry", [("3-across", "2-across"), ("1-across", "3-across"), ("2-across", "1-across")],
      [(e.get("definitionSource"), e.get("wordplaySource")) for e in z["entries"]])
check("each part's words are found in its own source clue", [(0, 12), (0, 5), (0, 7)],
      [(e["annotation"]["definitions"][0]["at"], e["annotation"]["wordplay"]["parts"][0]["at"]) for e in z["entries"]])
check("the definition another entry took from the wordplay's clue is no link word", [["and"], ["plus"], ["with"]],
      [annotation.view(e["annotation"], e, z).get("linkWords") for e in z["entries"]])
check("the integrity check takes them", [], flags(z))
quotes = []
PI.check_annotation_quotes(z, quotes)
check("and finds every quoted word in its clue", [], quotes)
errs = [m for m in v.validate_puzzle(puzzle_schema.order(copy.deepcopy(z)))[1] if "not found in clue" in m or "Source" in m]
check("the validator has no source error", [], errs)
other = {**copy.deepcopy(z), "preamble": PREAMBLE}
check("a preamble that moves the definition alone refuses two sources", 3, len([f for f in flags(other) if "both are misplaced" in f]))
check("in the validator too", 3, len([m for m in v.validate_puzzle(puzzle_schema.order(other))[1] if "both are misplaced" in m]))
try:
    zigzag({**zig, "preamble": PREAMBLE})
    check("and a run may not write them there", "refused", "accepted")
except wordplay.WordplayError:
    check("and a run may not write them there", True, True)
zdefs = {"1-across": "Pet", "2-across": "Hound", "3-across": "Night bird"}
zwords = {"1-across": "CATS", "2-across": "DOGS", "3-across": "OWL"}
check("a fill states a definition printed in a clue of any length", [], apply_solution.check_definitions(copy.deepcopy(zig), zdefs, answers=zwords))

if fails:
    raise SystemExit(len(fails))
print("all definitionSource checks passed")
