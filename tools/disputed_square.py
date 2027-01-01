#!/usr/bin/env python3
"""The one square of a printed solution whose letter its readers cannot agree on, settled by a light's own clue.

It is never passed off as read: `solutions.disputed` keeps every reading with its reader, the letter used and why, and
`solutions.workedOut` marks each light and clue line through the square. hand_answers.py --disputed gives, by number,

    {"1981": {"row": 9, "column": 12, "letter": "O", "light": "16-offgrid", "by": "the model that worked it out",
              "readings": [{"by": "opus", "letter": "D", "alternative": "O"}], "annotation": {...}, "why": "..."}}

where `readings` are those of people or models shown the square alone; each typing of the whole grid is added from --grids.
The letter is taken only where all of these hold, and provenance.check asks the last three again of every file that has one:

- every other square is settled by the usual count of the readers, and this one is not;
- a reader gave the letter as its reading, not only as its alternative, and another reader gave another;
- `light`, entered as its clue's answer, needs it: its `annotation` proves the answer by the rules every hint is held to
  (apply_solution.hint_proves, which the caller hands in), from the clue alone, no crossing letter asked;
- with any other letter a reader gave there, as its reading or its alternative, that answer is no word a word list has,
  nor one the annotation proves.

A caller that cannot reach those rules is told the proof was not asked, which is a fault like any other: the square is never taken without it.

A square may hold two letters. Where the page lets a light read them in either order (paired_squares.turned_pair), a light through it may have
them the other way round; `light`, which settles it, has them as the letter used does.

One square a puzzle: a second would lean on the same readers' eyes, and a print that fails in two squares needs another reader.
"""
import json

import groups
import paired_squares
from groups import cells, entry_id

KEY = "disputed"
WHOLE, ALONE = "grid", "square"


def through(puzzle, at):
    """{id: (light or clue line, its parts a square, which of them is in the square `at`)} of each answer through it."""
    out = {}
    for lid, item, line in [(entry_id(e), e, cells(e)) for e in puzzle.get("entries") or ()] + [
            (cid, item, [tuple(map(int, sq.split(","))) for sq in str(item.get("path") or "").split()])
            for cid, item in groups.off_grid(puzzle)]:
        answer = item.get("solution") or ""
        parts = item["split"].split("/") if item.get("split") else list(answer)
        if at in line:
            out[lid] = item, parts if len(parts) == len(line) else None, line.index(at)
    return out


def record(given, grids):
    """(the record for solutions.disputed, None) of --disputed's `given`, with `grids`' letters there
    ({reader: what its typing of the whole grid has in the square}) put among the readings, or (None, why)."""
    need = {"row", "column", "letter", "light", "by", "readings", "annotation", "why"}
    if set(given) != need:
        return None, f"--disputed gives {', '.join(sorted(need))}, and nothing else"
    return {"x": given["column"] - 1, "y": given["row"] - 1, "letter": given["letter"], "light": given["light"], "by": given["by"],
            "readings": [{**r, "of": ALONE} for r in given["readings"]] + [
                {"by": reader, "letter": ch, "of": WHOLE} for reader, ch in sorted(grids.items())],
            "annotation": given["annotation"], "why": given["why"]}, None


def readers_fault(kept):
    """Why the readings do not leave the square open with its letter among them, or None."""
    said = [r["letter"] for r in kept["readings"] if r["letter"] != "?"]
    if kept["letter"] not in said:
        return f"no reader read {kept['letter']} there"
    if len(set(said)) == 1:
        return f"every reader read {kept['letter']} there, and it is not in dispute"
    return None


def proves(clue, answer, annotation, hint_proves):
    """Whether `annotation` proves `answer` from `clue` ({text, enumeration}) alone, as a light crossed by nothing, by `hint_proves`."""
    alone = {"number": 1, "direction": "across", "position": {"x": 0, "y": 0}, "length": len(answer), "clue": clue,
             "annotation": {**annotation, "spelling": answer}}
    return hint_proves({
        "id": "cryptic-1", "number": 1, "dimensions": {"cols": max(15, len(answer)), "rows": 15},
        "solutions": {"origin": "unsolved"}, "entries": [alone]}, "1-across", answer)


def fault(puzzle, kept, hint_proves=None):
    """Why the filled `puzzle` does not bear out the record `kept`, or None. `hint_proves` is apply_solution's, from a caller that may import it;
    without it the answer is that the proof was not asked, in words that change with the clue, the answer or the annotation."""
    import wordplay_check
    if why := readers_fault(kept):
        return why
    lights = through(puzzle, (kept["x"], kept["y"]))
    if off := [lid for lid, (_, parts, k) in lights.items() if not parts or (
            parts[k] != kept["letter"] and (lid == kept["light"] or not paired_squares.turned_pair(puzzle, parts[k], kept["letter"])))]:
        return f"{off[0]} does not have {kept['letter']} in the square"
    if kept["light"] not in lights:
        return f"{kept['light']} does not pass through the square"
    item, parts, k = lights[kept["light"]]
    clue = item.get("clue") or {}
    if item.get("alteration") or not clue.get("text"):
        return f"{kept['light']} is not entered as the answer of a clue of its own"
    if hint_proves is None:
        return (f"whether the annotation of {kept['light']} proves {''.join(parts)} was not asked "
                f"(apply_solution.hint_proves was not handed in): {json.dumps([clue, kept], sort_keys=True)}")
    if not proves(clue, "".join(parts), kept["annotation"], hint_proves):
        return f"the annotation of {kept['light']} does not prove {''.join(parts)} from its clue"
    for other in sorted({r[key] for r in kept["readings"] for key in ("letter", "alternative") if r.get(key)} - {kept["letter"], "?"}):
        word = "".join(parts[:k] + [other] + parts[k + 1:])
        if word in wordplay_check._lexicon_words() or proves(clue, word, kept["annotation"], hint_proves):
            return f"{kept['light']} does not settle it: a reader gave {other}, and {word} stands too"
    return None
