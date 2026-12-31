#!/usr/bin/env python3
# A clue the run cannot annotate honestly costs that clue, not the puzzle.
#
#     python3 tests/test_annotate_withheld.py
#
# Until 11-04 the only way past check_every_clue_is_annotated for a clue cut
# short in the copy held, or one whose only parse has a word doing two jobs,
# was to withdraw the whole puzzle (46 that day, nearly all over one or two
# clues). Now the run writes {"withheld": "<why>"} for that clue: it lands as
# null with the reason on the entry, the rest of the puzzle ships, the queue
# does not retry the same text every night, and only a puzzle more than half
# withheld still fails.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import copy
import json
import shutil
import tempfile
from pathlib import Path
import apply_annotations as A
import annotate_check as AC
import annotation
import fetch_puzzle as F
import puzzle_io
import groups
import puzzle_schema
import shape_queue
import validate_annotations as V
from _check import indented as check, fails


def entry(eid, clue="Some words here (4)", sol="ABCD", **kw):
    num, _, d = eid.partition("-")
    return {"number": int(num), "direction": d, "clue": {"text": clue}, "solution": sol, **kw}


def stored():
    return {"definitions": [{"text": "Some", "at": 0}],
            "wordplay": {"words": "words here", "gives": "ABCD", "at": 5}}


def by_id(p):
    return {groups.entry_id(e): e for e in p["entries"]}


WHY = "15-down 'Stood before (9)' is cut short: no source gives the rest"

# The validator, on its own: one withheld clue is a warning naming it.
ids = [f"{n}-across" for n in range(1, 11)]
def puzzle_of(n_withheld):
    return [entry(eid) if i < n_withheld else entry(eid, annotation=stored())
            for i, eid in enumerate(ids)]
held = {eid: WHY for eid in ids}

errs, warns = [], []
V.check_every_clue_is_annotated(puzzle_of(1), errs, warns, withheld={ids[0]: WHY})
check("one withheld clue ships", not errs)
check("and is named with its reason", any(w.startswith("1A: withheld") and WHY in w for w in warns))

errs, warns = [], []
V.check_every_clue_is_annotated(puzzle_of(5), errs, warns, withheld=dict(list(held.items())[:5]))
check("half the puzzle withheld still ships", not errs)

errs, warns = [], []
V.check_every_clue_is_annotated(puzzle_of(6), errs, warns, withheld=dict(list(held.items())[:6]))
check("more than half withheld fails the puzzle",
      len(errs) == 1 and "withheld, 6 of 10" in errs[0] and "--withdraw" in errs[0])

errs, warns = [], []
V.check_every_clue_is_annotated(puzzle_of(6), errs, warns, withheld=dict(list(held.items())[:6]),
                                corpus=True)
check("the committed corpus is quiet about it", not errs and not any("withheld" in w for w in warns))

errs, warns = [], []
V.check_every_clue_is_annotated(puzzle_of(1), errs, warns)
check("a null without a reason is still the blank error",
      len(errs) == 1 and errs[0].startswith("1A: no annotation"))
check("which points at withholding the clue, not withdrawing the puzzle",
      '{"withheld"' in errs[0] and "--withdraw" not in errs[0])

# The prompt says the same thing the check does.
prompt = Path("tools/annotate_prompt.md").read_text(encoding="utf-8")
check("the prompt documents withheld", '{"withheld": "<the clue as held' in prompt)
check("the prompt withdraws only a puzzle more than half withheld",
      "more than half its clues\n  withheld" in prompt)

# End to end, on a copy of a real fully annotated puzzle.
tmp = Path(tempfile.mkdtemp())
A.TOOLS = tmp            # the view and the _ann file, away from the real tools/
shape_queue.PATH = tmp / "none.json"   # not the live re-annotation list
try:
    for src in F.puzzle_files():
        puzzle = puzzle_io.read_puzzle_file(src)
        cont = groups.leader_of(puzzle["entries"])
        clues = [e for e in puzzle["entries"] if groups.entry_id(e) not in cont]
        if (len(clues) >= 6 and puzzle_io.puzzle_is_annotated(puzzle) and all(e.get("annotation") for e in clues)
                and not groups.also_clues(puzzle["entries"]) and not groups.off_grid(puzzle)):
            break
    path = tmp / src.name
    annotation.drop_retired_flags(puzzle)     # the corpus copy may still carry the retired flag a write drops
    path.write_text(json.dumps(puzzle, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    full = {groups.entry_id(e): e["annotation"] for e in clues}
    a = groups.entry_id(clues[0])

    try:
        A.apply(path, {**copy.deepcopy(full), a: {"withheld": "  "}}, by="human")
        check("a withheld clue needs its reason", False)
    except SystemExit as err:
        check("a withheld clue needs its reason", a in str(err) and "reason" in str(err))

    # apply() handed a run's own file opens its array clues; a bad one is named, not a traceback.
    try:
        A.apply(path, {**copy.deepcopy(full), a: ["x"]}, by="human")
        check("apply() reads a clue given as an array", False)
    except SystemExit as err:
        check("apply() reads a clue given as an array", f"{a}: " in str(err) and "fix these clues" in str(err))

    A.apply(path, {**copy.deepcopy(full), a: {"withheld": WHY}}, by="human")
    p = puzzle_io.read_puzzle_file(path)
    e = by_id(p)[a]
    check("the withheld clue lands with no annotation", "annotation" not in e)
    check("and its reason, the clue it read and the answer it held on the entry",
          e.get(puzzle_io.WITHHELD) == {"why": WHY, "clue": e["clue"]["text"], "answer": e["solution"]})
    check("the file still fits the schema", not puzzle_schema.validate(p))
    check("every other clue ships its hint",
          all(by_id(p)[k].get("annotation") == v for k, v in full.items() if k != a))
    check("the puzzle counts as annotated", puzzle_io.puzzle_is_annotated(p) and puzzle_io.withheld_clues(p) == {a: WHY})
    check("the queue does not retry it", a not in (AC.to_write(p, None) or []))
    check("a run that withheld it keeps it its own", a in AC.to_write(p, [a]))
    _, errs, warns = V.validate_puzzle(p)
    tag = f"{e['number']}{'A' if e['direction'] == 'across' else 'D'}"
    check("the validator does not call it blank", not any(x.startswith(f"{tag}: no annotation") for x in errs))
    check("it warns with the reason", any(w.startswith(f"{tag}: withheld") for w in warns))

    # A --patch onto a written clue withholds it too: the withheld field wins.
    A.apply(path, {**copy.deepcopy(full), a: {**copy.deepcopy(full[a]), "withheld": WHY}}, by="human")
    check("withheld beside other fields still withholds",
          "annotation" not in by_id(puzzle_io.read_puzzle_file(path))[a])

    # A bare null is "not done yet", not "no longer withheld": the record of a clue outside the
    # run's task stands (times-8473: a bag run for 27-across filled 31 keys with null and the
    # file lost its 14 withheld records).
    A.apply(path, {**copy.deepcopy(full), a: None}, by="human")
    e = by_id(puzzle_io.read_puzzle_file(path))[a]
    check("a bare null keeps the withheld record", "annotation" not in e
          and e.get(puzzle_io.WITHHELD, {}).get("why") == WHY)
    # and a withheld clue is not asked for again by the shape queue.
    check("a withheld clue is settled for a queued redo",
          shape_queue.settled(e, "bareInitial: a leaf gives the first letter", puzzle_io.read_puzzle_file(path)))

    # The clue mended (a re-read, a source_clue_wrong row): the record lapses.
    p = puzzle_io.read_puzzle_file(path)
    by_id(p)[a]["clue"]["text"] += " mended"
    check("a mended clue is due again", not puzzle_io.withheld_stands(by_id(p)[a])
          and a in [groups.entry_id(x) for x in puzzle_io.unannotated_clues(p)] and not puzzle_io.withheld_clues(p))

    # Annotated later: the record goes.
    A.apply(path, copy.deepcopy(full), by="human")
    e = by_id(puzzle_io.read_puzzle_file(path))[a]
    check("annotating it drops the record", e.get("annotation") == full[a] and puzzle_io.WITHHELD not in e)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# A note records the answer it was withheld against; a corrected answer lapses it.
e1 = entry("1-across", sol="ABCD")
e1[puzzle_io.WITHHELD] = puzzle_io.withheld_note("no parse", e1)
check("a note records the answer", e1[puzzle_io.WITHHELD].get("answer") == "ABCD" and puzzle_io.withheld_stands(e1))
e1["solution"] = "WXYZ"
check("a corrected answer lapses the note", not puzzle_io.withheld_stands(e1))
e2 = entry("2-across", **{puzzle_io.WITHHELD: {"why": "x", "clue": "Some words here (4)"}})
check("a note without an answer stands", puzzle_io.withheld_stands(e2))
e2["solution"] = "WXYZ"
check("and stands after a correction (as before)", puzzle_io.withheld_stands(e2))

# "No word defines it" is no reason to withhold where the source's era allows wordplayOnly (12-20, times-6817).
UNDEFINED = ["'A fleet getting old' builds A + RN + OLD but no clue word defines ARNOLD",
             "an anagram of NAIAD, but nothing defines the girl's name; the clue has no definition",
             "PLA + I'D gives PLAID, but no clue word is left to define the answer",
             "A + RN + OLD: a defining word is missing, so nothing defines the answer"]
OTHER = [WHY, "an anagram of ITS A STOUT ONE with no anagram indicator and no definition of OSTENTATIOUS",
         "'defines' the answer, but no word signals the anagram",
         "no other word defines the answer, so 'Slightly' would do two jobs",
         "SOLE round IT + AIR gives SOLITAIRE, but 'Give' has no job in the wordplay",
         "a word such as 'saying' or 'putting' is missing after 'of', and without it the clue does not define the answer"]
for why in UNDEFINED:
    check(f"undefined only: {why[:40]}", V.withheld_undefined({"1-across": why}) == ["1-across"])
for why in OTHER:
    check(f"another reason: {why[:40]}", V.withheld_undefined({"1-across": why}) == [])
for date, corpus, want in (("1952-01-26", False, (1, 0)), ("1952-01-26", True, (0, 1)), ("1975-01-26", False, (0, 0))):
    errs, warns = [], []
    V.check_withheld_undefined(V.style_profile.of({"id": "times-1", "series": "times", "date": date}),
                               {"12-across": UNDEFINED[0]}, {}, errs, warns, corpus=corpus)
    check(f"{date} corpus={corpus}: {want}", (len(errs), len(warns)) == want
          and all(m.startswith("12A: ") for m in errs + warns))

# Where a paper printed only labelled anagrams with no definition, only the clue its print proves is refused.
held = {"1-across": {"clue": {"text": "Attunes (anag.)"}, "solution": "TETANUS"},
        "2-down": {"clue": {"text": "Charles X"}, "solution": "CHASTEN"}}
check("a labelled band refuses the note on the proven clue alone", V.withheld_refused(
    V.style_profile.of({"id": "times-1", "series": "times", "date": "1961-01-26"}), dict.fromkeys(held, UNDEFINED[0]), held) == ["1-across"])

# A note the check refuses is the run's to write: listed with the missing clues, or its fix is refused as a
# rewrite of a clue outside annotateOnly (12-22: 40 of 81 burn sessions paid a second pass for it).
for date, listed in (("1952-01-26", True), ("1975-01-26", False)):
    hinted, noted = entry("1-across", annotation=stored()), entry("2-down")
    noted[puzzle_io.WITHHELD] = puzzle_io.withheld_note(UNDEFINED[0], noted)
    other = entry("3-down")
    other[puzzle_io.WITHHELD] = puzzle_io.withheld_note(WHY, other)
    p = {"id": "times-1", "series": "times", "date": date, "entries": [hinted, noted, other]}
    due = AC.to_write(p, None) or []
    check(f"{date}: the refused note is {'due' if listed else 'left alone'}", due == (["2-down"] if listed else []))
    check(f"{date}: and the view says why", set(AC.recheck_view(p, due or None)) == ({"2-down"} if listed else set()))

sys.exit(1 if fails else 0)
