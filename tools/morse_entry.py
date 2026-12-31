"""A page whose answers go in as Morse, a dot or a dash to a square with nothing between two letters (Listener 941: "Lights are to be entered in
Morse"): YAWS is -.--.-.--... in twelve squares. A dot is held as "." and a dash as "-", so the puzzle files `symbols: true`.

The puzzle files `inMorse`: {"words": the preamble's own}, and each entry has the answer in `alteration.from` with the step `morse`."""
import re

import groups
import open_grid
import preamble_grants

STATED = re.compile(r"\b(?:lights|answers|solutions)\b[^.;]*\bentered\b[^.;]*\bin(?:to)? morse\b", re.I)


def signals(before, after):
    """The `morse` op of a puzzle that files `inMorse`: `after` is `before` in dots and dashes, run together."""
    return bool(re.fullmatch("[A-Z]+", before)) and open_grid.in_morse(before) == after


def faults(puzzle):
    """What is wrong with the `inMorse` a puzzle files, and with which of its solved lights are the Morse of their answers."""
    if "inMorse" not in puzzle:
        return []
    said, out = preamble_grants.stated(puzzle), []
    if not STATED.search(said):
        out.append("inMorse: the preamble does not have the answers entered in Morse")
    if " ".join(puzzle["inMorse"]["words"].split()) not in " ".join(said.split()):
        out.append("inMorse: its `words` are not in the preamble")
    if puzzle.get("symbols") is not True:
        out.append("inMorse: the squares hold dots and dashes, so the puzzle files `symbols: true`")
    if out:
        return out
    for e in puzzle.get("entries") or []:
        entered = e.get("solution")
        if entered and not (e.get("alteration") or {}).get("from"):
            out.append(f"{groups.entry_id(e)}: {entered} is no word, and no `alteration` says which answer it is the Morse of")
    return out
