"""A page whose answers are made of the names of notes and go in as the notes (the Listener book's "Symphony in C", book-31020: "to harmonise
the inconsistent notation and to enter the notes in the grid"). An answer names each note by its letter, A to G, by the German H for B, or by
its sol-fa name with DO for C: TEA BAG goes in as B, A, B, A, G, and CREME DE LA CREME as C, D, E, D, E, A, C, D, E. FLAT after a note is no
square: it flattens that one (DEFLATED is D, E flat, E, D).

The puzzle files `noteNames`: {"words": the preamble's own, "flat": the square of the one accidental, which holds the letter of its note}. A
`noteName` step is then worked out name by name."""
import re

import groups
import preamble_grants

STATED = re.compile(r"\bharmoni[sz]e the inconsistent notation\b.*\benter the notes in the (?:grid|diagram)\b", re.I | re.S)
ONE_ACCIDENTAL = re.compile(r"\bthe one accidental\b", re.I)
FLAT = "FLAT"
NAMES = {**{ch: ch for ch in "ABCDEFG"}, "H": "B", "DO": "C", "DOH": "C", "RE": "D", "RAY": "D", "MI": "E", "ME": "E", "FA": "F", "FAH": "F",
         "SO": "G", "SOL": "G", "SOH": "G", "LA": "A", "LAH": "A", "TI": "B", "TE": "B"}


def notes(answer):
    """Every way to read `answer`, capitals alone, as names of notes: {(its notes, which of them are flat)}."""
    ways = {len(answer): {("", ())}}
    for i in range(len(answer) - 1, -1, -1):
        ways[i] = set()
        for name, note in NAMES.items():
            for flat in (False, True):
                said = name + FLAT * flat
                if answer.startswith(said, i):
                    ways[i] |= {(note + rest, (0,) * flat + tuple(n + 1 for n in more)) for rest, more in ways[i + len(said)]}
    return ways[0]


def names(before, after):
    """The `noteName` op of a puzzle that files `noteNames`: `after` is the notes that `before` names."""
    return before != after and any(read == after for read, _ in notes(before))


def faults(puzzle):
    """What is wrong with the `noteNames` a puzzle files, and with which of its solved lights are notes."""
    if "noteNames" not in puzzle:
        return []
    said, filed, out = preamble_grants.stated(puzzle), puzzle["noteNames"], []
    if not STATED.search(said.replace("**", "")):   # the paper may print the word in bold
        out.append("noteNames: the preamble does not have the notes that the answers name entered")
    if " ".join(filed["words"].split()) not in " ".join(said.split()):
        out.append("noteNames: its `words` are not in the preamble")
    flats = set()
    for e in puzzle.get("entries") or []:
        entered, whole = e.get("solution"), (e.get("alteration") or {}).get("from")
        if not entered:
            continue
        ways = {flat for read, flat in notes(whole or entered) if read == entered}
        if not ways:
            out.append(f"{groups.entry_id(e)}: {entered} is not the notes that {whole or entered} names")
        elif () not in ways:
            flats |= {groups.cells(e)[n] for n in min(ways)}
    square = filed.get("flat")
    if all(e.get("solution") for e in puzzle.get("entries") or []) or flats:
        if bool(square) != bool(ONE_ACCIDENTAL.search(said)) or flats != ({(square["x"], square["y"])} if square else set()):
            out.append(f"noteNames: the answers make the notes at {sorted(flats)} flat, not the one accidental filed")
    return out
