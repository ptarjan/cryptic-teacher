#!/usr/bin/env python3
"""A clue an annotate run wrote as one array of values, opened into the object every later step reads.

The array holds ROW's fields in that order with no key names, null for one that does not apply,
and any other key (`andLit`, `printedClue`) in one object after them:

    "3-down": ["ins<about>(...) + [right]R", "He heeds", {notes}, "<surface>", "<walkthrough>",
               "<definitionFit>", "about", "none", false]

The key names and their quotes were about 67 of the 330 output tokens a clue cost (550 sessions,
2026-12-10). Every place is still written, so no question goes unasked (annotation.ASKED_FLAGS).
`wp` is first because a double definition's `def` is itself an array: opening a clue
`[["one", "two"]`, 2 of 28 trial runs shut the clue after the pair.

A clue may still be an object: a patch's fields, `withheld`, a run from before this.
"""
import json
import re

import annotation

ROW = ("wp", "def", "notes") + annotation.NESTED["explanation"] + annotation.NESTED["features"]
# Where "none" is no answer but a null: it is one only where the run is asked for it
# (annotation.NONE_KEYS, NO_JOKE).
NULLED = ("wp", "def", "notes", "surface", "definitionFit")
TYPES = {"wp": (str, list), "def": (str, list), "notes": dict, "definitionFit": (str, list), "aptDefinition": bool}
#: A clue's id: a light's, a further clue's of one ("22-across/2"), or a clue line's no light holds ("7-offgrid", "7-offgrid/2").
ENTRY_ID = re.compile(r"\d+-(?:across|down|offgrid)(?:/\d+)?")


WALKTHROUGH = ROW.index("walkthrough")


def _prose(v):
    return isinstance(v, str) and v.strip().lower() != "none" and len(v.split()) >= 2


def _no_walkthrough_place(row):
    """`row` with the walkthrough's place put back as null, when the run left out only that
    place, else `row`. The shape: one value short, no object of other keys, the three flags
    after definitionFit in their places (a word or null, a one-word joke, true or false) and
    two sentences between notes and them. One of walkthrough and definitionFit is gone, and
    it is the walkthrough: written "none" on a quarter of clues, definitionFit on 0.4%
    (4,269 rows of 150 runs, 2026-12-12..14). 69 of 75 short rows refused 12-10..14 were
    this shape, after the 12-12 05:00 rise in runs dropping the placeholder."""
    if len(row) != len(ROW) - 1 or isinstance(row[-1], dict):
        return row
    *_, mis, joke, apt = row
    if (isinstance(apt, bool) and isinstance(joke, str) and len(joke.split()) == 1
            and (mis is None or isinstance(mis, str)) and _prose(row[WALKTHROUGH - 1]) and _prose(row[WALKTHROUGH])):
        return row[:WALKTHROUGH] + [None] + row[WALKTHROUGH:]
    return row


def from_row(row):
    """The flat clue object array `row` stands for; ValueError says what is wrong with it.
    A row short of only its walkthrough's place is mended (_no_walkthrough_place)."""
    said = f"its array holds {', '.join(ROW)}, in that order, null for one that does not apply"
    row = _no_walkthrough_place(row)
    extra = row[len(ROW)] if len(row) == len(ROW) + 1 else {}
    if not len(ROW) <= len(row) <= len(ROW) + 1 or not isinstance(extra, dict):
        raise ValueError(f"{said}, then at most one object of other keys: {len(ROW)} values, not {len(row)}")
    out = {k: v for k, v in zip(ROW, row) if v is not None and not (v == "none" and k in NULLED)}
    wp, words = out.get("wp"), out.get("def")
    if isinstance(wp, str) and isinstance(words, str) and "[" in words and not re.search(r"[\[(]", wp):
        out["wp"], out["def"] = words, wp       # the two the other way round: clue words hold no bracket
    for k, v in out.items():                    # a place skipped or doubled puts the wrong type in another
        if not isinstance(v, TYPES.get(k, str)):
            raise ValueError(f"{said}: the {k} place holds {json.dumps(v, ensure_ascii=False)[:60]}")
    twice = sorted(set(out) & set(extra))
    if twice:
        raise ValueError(f"{said}: {', '.join(twice)} is given twice")
    return {**out, **extra}


def to_row(clue):
    """from_row's array for the flat clue object `clue`."""
    extra = {k: v for k, v in clue.items() if k not in ROW}
    return [clue.get(k) for k in ROW] + ([extra] if extra else [])


def from_rows(ann):
    """(A run's {entry id: clue} with every array clue made its object, what is wrong with each
    array left as it is)."""
    out, bad = dict(ann), []
    for eid, clue in ann.items():
        if isinstance(clue, list) and ENTRY_ID.fullmatch(eid):
            try:
                out[eid] = from_row(clue)
            except ValueError as e:
                bad.append(f"{eid}: {e}")
    return out, bad
