#!/usr/bin/env python3
# A preamble that says clues are wrongly numbered (Listener 1591, "All clues to words of six and seven letters are
# wrongly numbered"): an entry whose `wordplaySource` and `definitionSource` name one entry has its whole clue printed
# at that entry's number. Strict by default: only where preambleGrants gives both entries `clueElsewhere`, with the
# printed clue's own letter count, each printed clue one answer's. Each `clue` stays stored where it was printed.
import _path  # puts tools/ on sys.path
import copy
import json
import os
import sys
import tempfile
from pathlib import Path
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import annotate_check
import annotation
import apply_annotations as A
import apply_solution
import definitions
import preamble_grants as G
import puzzle_integrity as PI
import puzzle_schema
import shape_queue
import validate_annotations as v
import wordplay
from _check import want_got_args as check, fails
from _draft import step


def entry(n, text, solution):
    return {"number": n, "direction": "across", "position": {"x": 0, "y": n - 1}, "length": len(solution),
            "clue": {"text": text, "enumeration": str(len(solution))}, "solution": solution}


PREAMBLE = "All clues to words of three letters are wrongly numbered. The rest are correctly numbered."
GRANT = {"grants": ["clueElsewhere"], "clues": ["1-across", "2-across", "3-across"],
         "words": "All clues to words of three letters are wrongly numbered"}
# Printed at 1 is DOG's clue, at 2 OWL's, at 3 CAT's; 4 is at home.
PUZZLE = {"id": "t-1", "preamble": PREAMBLE, "preambleGrants": [GRANT], "entries": [
    entry(1, "Hound; D plus OG", "CAT"), entry(2, "Bird: O with WL", "DOG"), entry(3, "Pet; C and AT", "OWL"),
    entry(4, "Swine; P and IGS", "PIGS")]}
RUNS = {"1-across": {"def": "Pet", "wp": "[C] + [AT]", "wordplaySource": "3-across", "definitionSource": "3-across"},
        "2-across": {"def": "Hound", "wp": "[D] + [OG]", "wordplaySource": "1-across", "definitionSource": "1-across"},
        "3-across": {"def": "Bird", "wp": "[O] + [WL]", "wordplaySource": "2-across", "definitionSource": "2-across"},
        "4-across": {"def": "Swine", "wp": "[P] + [IGS]"}}


def written(puzzle, runs=RUNS):
    """Every clue annotated as a run writes it, applied as apply does (the sources moved onto the entry)."""
    p, errors = copy.deepcopy(puzzle), []
    for e in p["entries"]:
        if (eid := annotation.entry_id(e)) in runs:
            e["annotation"] = A.landed(runs[eid], e, p["entries"], eid, errors, p)
            A.move_alteration(e)
    check("the run's clues land", [], errors)
    return p


p = puzzle_schema.order(written(PUZZLE))
e1 = p["entries"][0]
check("both sources move onto the entry", ("3-across", "3-across"), (e1.get("wordplaySource"), e1.get("definitionSource")))
check("the stored clue stays as printed", "Hound; D plus OG", e1["clue"]["text"])
check("the definition and the leaf are offsets in the source clue", (0, 5),
      (e1["annotation"]["definitions"][0]["at"], e1["annotation"]["wordplay"]["parts"][0]["at"]))
check("link words are the source clue's", ["and"], annotation.view(e1["annotation"], e1, p).get("linkWords"))
check("an entry read with the clue it is solved from", ("Pet; C and AT", None, "1-across"),
      (annotation.as_read(e1, p)["clue"]["text"], annotation.as_read(e1, p).get("wordplaySource"),
       annotation.entry_id(annotation.as_read(e1, p))))
check("an ordinary puzzle is read as it is", True, annotation.puzzle_as_read(q := {"entries": [entry(1, "x", "CAT")]}) is q)
check("no clue is said to hold another's definition as well as its own", [], annotation.held_definitions(p["entries"][2], p))


def refused(run):
    q = copy.deepcopy(PUZZLE)
    try:
        A.normalize(run, q["entries"][0], q["entries"])
        return "accepted"
    except wordplay.WordplayError:
        return "refused"


check("a definition that is not in the clue it points to is refused", "refused", refused({**RUNS["1-across"], "def": "Hound"}))
check("wordplay of the clue at its own number is refused", "refused", refused({**RUNS["1-across"], "wp": "[D] + [OG]"}))
check("the two sources naming different clues are refused", "refused",
      refused({**RUNS["1-across"], "definitionSource": "2-across"}))
check("a source that is no entry is refused", "refused",
      refused({**RUNS["1-across"], "wordplaySource": "9-across", "definitionSource": "9-across"}))


def wrong(puzzle):
    return [f"{i}: {why}" for i, why in G.clue_source_problems(puzzle)]


def says(puzzle, words):
    """How many entries the rule refuses saying `words`; the validator and the integrity check say the same."""
    got = [m for m in wrong(puzzle) if words in m]
    flags = []
    PI.check_clue_sources(puzzle, flags)
    errs = v.validate_puzzle(copy.deepcopy(puzzle))[1]
    return (len(got), len([f for f in flags if words in f[2]]), len([m for m in errs if words in m]))


check("granted, each clue used once: accepted", [], wrong(p))
errs = [m for m in v.validate_puzzle(copy.deepcopy(p))[1] if "Source" in m or "not found in clue" in m or "is not at" in m]
check("the validator reads each entry against its own clue", [], errs)
flags = []
PI.check_wordplay_sources(p, flags)
PI.check_definition_sources(p, flags)
PI.check_annotation_quotes(p, flags)
check("the half-swap rules and the quote check pass it", [], flags)

q = copy.deepcopy(p)
q["preambleGrants"] = []
check("no grant: every such entry is refused", (3, 3, 3), says(q, "does not say"))
q = copy.deepcopy(p)
q["preambleGrants"] = [{**GRANT, "clues": ["2-across", "3-across"]}]
check("an entry the grant does not cover is refused", (1, 1, 1), says(q, "does not say this entry"))
check("and so is a clue it does not cover", (1, 1, 1), says(q, "whose clue the preamble does not say"))
q = copy.deepcopy(PUZZLE)
q["preambleGrants"] = [{**GRANT, "clues": [*GRANT["clues"], "4-across"]}]
q["entries"][0].update(wordplaySource="4-across", definitionSource="4-across")
check("a clue of another letter count is refused", 1, len([m for m in wrong(q) if "not 3 letters" in m]))
q = copy.deepcopy(p)
q["entries"][1].update(wordplaySource="3-across", definitionSource="3-across")
check("a clue used twice is refused", 1, len([m for m in wrong(q) if "is also" in m]))
q = copy.deepcopy(p)
for k in ("wordplaySource", "definitionSource"):
    del q["entries"][2][k]
check("a clue its own entry already uses is refused", 1, len([m for m in wrong(q) if "is also" in m]))
q = copy.deepcopy(p)
q["entries"][0].update(wordplaySource="1-across", definitionSource="1-across")
check("the entry itself is refused", 1, len([m for m in wrong(q) if "the entry itself" in m]))
q = copy.deepcopy(p)
q["preambleGrants"] = [{**GRANT, "count": 2}]
check("more than the preamble counts is refused", 1, len(G.over_count(q)))
check("the schema takes the grant and the fields", [], [m for m in puzzle_schema.validate(puzzle_schema.order(copy.deepcopy(p)))
                                                        if not m.startswith(("$: missing required key", "$: matches none"))])

# apply_solution: a fill states each definition from the clue it is solved from
defs = {"1-across": "Pet", "2-across": "Hound", "3-across": "Bird", "4-across": "Swine"}
answers = {annotation.entry_id(e): e["solution"] for e in PUZZLE["entries"]}


def fill(puzzle=PUZZLE, **change):
    return apply_solution.check_definitions(copy.deepcopy(puzzle), {**defs, **{k.replace("_", "-"): d for k, d in change.items()}},
                                            answers=answers)


check("a fill's definitions in the granted clues stand", [], fill())
check("without the grant they are refused", 3, len(fill({**PUZZLE, "preambleGrants": []})))
check("a clue two answers claim is refused", 1, len([m for m in fill(**{"2_across": "Pet"}) if "another answer" in m]))
check("a definition no covered clue of that length prints is refused", 1, len(fill(**{"1_across": "Swine"})))
check("an entry not covered keeps to its own clue", 1, len(fill(**{"4_across": "Pet"})))
check("a definition mid-clue is refused there too", 1, len([m for m in fill(**{"1_across": "with"}) if "at an end" in m]))

# an entry altered before it goes in (Listener 2386: INFANTA is clued (7) at another number, INFANT entered): the printed
# count is the clued answer's, so it is that length, and no other, that finds the clue
q = copy.deepcopy(PUZZLE)
q["entries"][0]["length"] -= 1
short = lambda froms: apply_solution.check_definitions(copy.deepcopy(q), defs, answers=answers, froms=froms)
check("a clue counting another length than the light is refused", 1, len(short({})))
check("unless the fill says what the entry was altered from", [], short({"1-across": answers["1-across"]}))
check("and that is of the clue's count", 1, len(short({"1-across": answers["1-across"] + "SS"})))

# the readers of a clue's text beside its annotation
q = copy.deepcopy(p)
for e in q["entries"]:
    del e["annotation"]["definitions"][0]["at"]
check("place_puzzle finds each definition in its source clue", [0] * 4,
      [e["annotation"]["definitions"][0]["at"] for e in definitions.place_puzzle(q)["entries"]])
q = copy.deepcopy(p)
q["entries"][2]["clue"]["text"] = "A Pet; C and AT"
q = definitions.carry_changed_texts(p, q)
check("an edit of the printed clue moves the hint that quotes it", (2, 7),
      (q["entries"][0]["annotation"]["definitions"][0]["at"], q["entries"][0]["annotation"]["wordplay"]["parts"][0]["at"]))
check("and not the hint of the entry it is printed at", p["entries"][2]["annotation"], q["entries"][2]["annotation"])
q = copy.deepcopy(p)
definitions.set_clue_text(q["entries"][0], "Big hound; D plus OG")
check("setting the text at its number leaves its hint alone", e1["annotation"], q["entries"][0]["annotation"])
check("the redo gate judges the source clue", "Pet; C and AT", shape_queue._as_read(e1, "t-1", p)["clue"]["text"])

read = annotate_check.read_by_id(PUZZLE["entries"], RUNS)
check("the mechanical mends measure a run's clue against the one it names", ["Pet; C and AT", "Swine; P and IGS"],
      [read["1-across"]["clue"]["text"], read["4-across"]["clue"]["text"]])
real = annotate_check.corrected_puzzle
try:
    annotate_check.corrected_puzzle = lambda path, ann, data=None: copy.deepcopy(PUZZLE)
    with tempfile.TemporaryDirectory() as tmp:
        pending = Path(tmp) / "a_ann.json"
        pending.write_text(json.dumps({"1-across": {**RUNS["1-across"], "features": {"misdirectedWord": "Pet"}}}))
        check("a misdirected word of the source clue is kept", {}, step("mend_misdirected_word", Path("x"), pending))
finally:
    annotate_check.corrected_puzzle = real
check("the run's view says where the clue is printed", True, "whole clue printed at 3-across" in annotate_check.view_line(e1, {}))

if fails:
    raise SystemExit(len(fails))
print("all whole-clue source checks passed")
