"""Answers a preamble has stirred before entry: "Six-letter radials read from outer edge to centre, but eight of these must be
stirred before entry" (Listener 3689, where FAYRIE goes in as FIAERY).

An answer so entered has the one step `anagram`, and no clue says which it is. `faults` holds a page to the count its preamble
gives, and to its radials where the preamble speaks of those. `tools/hand_answers.py` takes such a light as ANSWER>ENTRY."""
import re

import preamble_grants
from groups import entry_id
from unclued_counts import COUNT, number

STATED = re.compile(rf"\b{COUNT} of (?:these|them) (?:must be|should be|are to be|have to be) "
                    r"(?:stirred|jumbled|scrambled|shuffled|anagrammed) before (?:entry|being entered)\b", re.I)
OF_RADIALS = re.compile(r"\bradials\b[^.]*$", re.I)


def said(puzzle):
    """(how many answers the preamble has stirred, whether it says so of the radials), or None."""
    text = preamble_grants.stated(puzzle or {}) or ""
    match = STATED.search(text)
    return match and (number(match[1]), bool(OF_RADIALS.search(text[:match.start()])))


def stirred(entry):
    return [s.get("op") for s in (entry.get("alteration") or {}).get("steps") or []] == ["anagram"]


def alteration(answer, entered):
    """The `alteration` of `answer` entered as `entered`, or None where those are not its letters in another order."""
    return {"from": answer, "steps": [{"op": "anagram"}]} if answer != entered and sorted(answer) == sorted(entered) else None


def faults(puzzle):
    """What is wrong with the stirred answers of a page whose preamble counts them."""
    if not (has := said(puzzle)):
        return []
    count, radials = has
    entries = puzzle.get("entries") or []
    lights = [e for e in entries if stirred(e)]
    out = [f"{entry_id(e)} is stirred, and the preamble says it of the radials" for e in lights if radials and e["direction"] != "down"]
    if len(lights) > count or len(lights) < count and entries and all(e.get("solution") for e in entries):
        out.append(f"{len(lights)} answers are stirred before entry, and the preamble says {count} are")
    return out
