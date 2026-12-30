"""A page whose answers go in by a code that its own printed heading spells (Listener 2401: "encoded, using a simple substitution cipher
... the solver should deduce the code from the puzzle's heading").

The heading over the diagram is CROSSWORD 2401, SQUARE, BY SABRE: its 26 characters stand for A to Z in turn, so A goes in as C, T as B and L
as 0. The number is part of it, so squares hold figures (`digits`), which no word of the preamble says. The code is worked out from the
puzzle's own number, title and setter, and every clued answer is held to it letter by letter; the lights with no clue are not coded.
A page whose heading has another count of characters is not read so."""
import re

import preamble_grants
from groups import entry_id

STATED = re.compile(r"\bencoded\b[^.;]{0,40}\bsimple substitution cipher\b[^.]*\bdeduce the code from the puzzle.s heading\b", re.I)
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def code(puzzle):
    """{letter: the character it goes in as} by the heading, or None where the preamble does not say so."""
    p = puzzle or {}
    if not STATED.search(preamble_grants.stated(p)):
        return None
    heading = re.sub(r"[^A-Z0-9]", "", f"CROSSWORD {p.get('number')} {p.get('title')} BY {p.get('setter')}".upper())
    return dict(zip(ALPHABET, heading, strict=True)) if len(heading) == len(ALPHABET) else None


def faults(puzzle, entered, froms):
    """What is wrong with the clued answers `entered` ({entry id: what goes in}) made from `froms` ({entry id: the answer})."""
    key, out = code(puzzle), []
    for eid in [entry_id(e) for e in puzzle["entries"] if entered.get(entry_id(e))] if key else ():
        answer = froms.get(eid)
        if not answer:
            out.append(f"{eid}: every clued answer goes in by the code of the page's heading, so give the answer itself as \"from\"")
        elif (want := "".join(key.get(ch, ch) for ch in answer)) != entered[eid]:
            out.append(f"{eid}: by the code of the page's heading {answer} goes in as {want}, not {entered[eid]}")
    return out


def filed(puzzle):
    """faults() of the answers the puzzle holds."""
    solved = {entry_id(e): e for e in puzzle.get("entries") or [] if e.get("solution")}
    return faults(puzzle, {i: e["solution"] for i, e in solved.items()},
                  {i: e["alteration"]["from"] for i, e in solved.items() if e.get("alteration")}) if solved else []


def told(puzzle):
    """What the solver's packet says of it, [] for any other page. The code itself is the solver's to find."""
    return ["The code is in the page's printed heading, its number too, so squares may hold figures. Give each clued \"answer\" as it goes in and the "
            "answer itself as \"from\"; the unclued lights are not coded.", ""] if code(puzzle) else []
