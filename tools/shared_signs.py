"""Squares whose printed sign has its name split between the two answers that cross there (`sharedSigns`, Listener 3556,
"Singular Characters": RASTER is entered R*R and crosses FRISKY, F*Y, as ASTE and RISK are the asterisk).

No preamble states it: one that has this leaves how answers are entered to the solver ("Solvers must deduce where and how to
enter them", entering_left), and the solve proves it (faults). Every such square is crossed, the two answers' letters there,
one after the other, are exactly one name of the sign (source_rows.SYMBOL_NAMES), no two squares hold the same sign, there
are LEAST of them or more, and everything else goes in plainly."""
import re

import groups
import preamble_grants
from groups import entry_id
from source_rows import SYMBOL_NAMES

#: A preamble that leaves the way answers are entered to the solver.
ENTERING_LEFT = re.compile(r"(?i)\b(?:deduce|discover|determine|work\s+out|decide|find\s+out)\b[^.]{0,60}?\bhow\s+"
                           r"(?:to\s+(?:enter|encode)\b|(?:(?:the|their)\s+)?\w+\s+(?:are|is|should\s+be|must\s+be)\s+(?:to\s+be\s+)?entered\b)")
#: Fewer squares than this prove nothing.
LEAST = 4


def entering_left(puzzle):
    """Whether the preamble leaves it to the solver how answers go in (ENTERING_LEFT)."""
    return bool(ENTERING_LEFT.search(preamble_grants.stated(puzzle or {})))


def signs(entered):
    """The signs among the squares of `entered`."""
    return [c for c in entered or "" if c in SYMBOL_NAMES]


def piece(word, entered):
    """The letters of `word` that the one sign in `entered` stands for, everything else entered plainly, or None."""
    if len(found := signs(entered)) != 1:
        return None
    head, _, tail = entered.partition(found[0])
    word = word or ""
    inside = len(word) - len(head) - len(tail)
    return word[len(head):len(head) + inside] if inside > 0 and word.startswith(head) and word.endswith(tail) else None


def shares(before, after):
    """The `symbol` op of such a puzzle: `after` is `before` with one sign for some letters that begin or end a name of it,
    and are not all of it (R*R from RASTER)."""
    part = piece(before, after)
    return bool(part) and any(part != name and (name.startswith(part) or name.endswith(part))
                              for name in SYMBOL_NAMES[signs(after)[0]])


def faults(puzzle):
    """Why the answers do not prove that signs' names are split between them, [] when they do. A square an unsolved light
    crosses is not judged, and LEAST is asked once every light is solved."""
    if not entering_left(puzzle):
        return ["sharedSigns: the preamble does not leave it to the solver how answers are entered, so a square's sign stands for "
                "its whole name in each answer"]
    out, at, where = [], {}, {}
    for e in puzzle.get("entries") or []:
        for square, ch in zip(groups.cells(e), e.get("solution") or [None] * e["length"]):
            at.setdefault(square, []).append((e, ch))
        word, held = (e.get("alteration") or {}).get("from"), e.get("solution") or ""
        if signs(held) and not piece(word, held):
            out.append(f"sharedSigns: {entry_id(e)}: {held} is not {word or 'a word given as its `from`'} with one sign and every other "
                       "letter entered plainly")
        elif word and held and not signs(held):
            out.append(f"sharedSigns: {entry_id(e)}: {word} is entered as {held}, with no sign: everything else goes in plainly")
    for square, crossing in sorted(at.items()):
        if not (found := {ch for _, ch in crossing if ch in SYMBOL_NAMES}):
            continue
        names = " and ".join(entry_id(e) for e, _ in crossing)
        if len(crossing) != 2:
            out.append(f"sharedSigns: {names}: the sign at {square} is in {len(crossing)} answer(s), so nothing gives the rest of its name")
            continue
        if any(ch is None for _, ch in crossing):
            continue
        if len({ch for _, ch in crossing}) > 1:
            continue    # the crossing is refused as any other that disagrees
        sign, parts = found.pop(), [piece((e.get("alteration") or {}).get("from"), e["solution"]) for e, _ in crossing]
        if all(parts) and not {parts[0] + parts[1], parts[1] + parts[0]} & set(SYMBOL_NAMES[sign]):
            out.append(f"sharedSigns: {names}: {parts[0]} and {parts[1]} together are no name of {sign} "
                       f"({', '.join(SYMBOL_NAMES[sign])})")
        if sign in where:
            out.append(f"sharedSigns: {sign} is at {where[sign]} and at {square}: each square has a sign of its own")
        where.setdefault(sign, square)
    if all(e.get("solution") for e in puzzle.get("entries") or []) and len(where) < LEAST:
        out.append(f"sharedSigns: {len(where)} squares hold a sign, and it takes {LEAST} to prove that their names are shared")
    return out


def tried(puzzle, fill, froms):
    """`puzzle` with a fill's answers, {entry id: the squares} and the words they were made from, where some answer enters a
    sign for a part of its name; else None: no such way of entering is claimed."""
    entries = [{**e, "solution": fill.get(entry_id(e)) or None,
                **({"alteration": {"from": frm}} if (frm := froms.get(entry_id(e))) and frm != fill.get(entry_id(e)) else {})}
               for e in puzzle["entries"]]
    claimed = any(shares(e["alteration"]["from"], e["solution"] or "") for e in entries if e.get("alteration", {}).get("from"))
    return {**puzzle, "entries": entries} if claimed and entering_left(puzzle) else None
