#!/usr/bin/env python3
"""grid_mended: a lopsided picture grid moves to a reread's symmetric one, lights carried by cells and clues by words."""
import _path  # puts tools/ on sys.path
import json
import os
import tempfile
from pathlib import Path

os.environ["HOME"] = tempfile.mkdtemp()
import file_archive_org_puzzles as fa

DIMS = {"cols": 5, "rows": 5}


def light(number, direction, x, y, length, text, answer=None):
    return {"number": number, "direction": direction, "position": {"x": x, "y": y}, "length": length,
            "clue": {"text": text, "enumeration": str(length)}, "solution": answer}


def puzzle(entries):
    return {"id": "times-1", "number": 1, "dimensions": dict(DIMS), "entries": entries,
            "source": {"acquiredBy": fa.TOOL, "gridOrigin": "published"}}


# Rows 0, 2, 4 and columns 0, 2, 4 white. The held file read (0, 0) as a block.
RIGHT = [light(1, "across", 0, 0, 5, "Fruit of the orchard", "APPLE"), light(3, "across", 0, 2, 5, "Bird of the river", "HERON"),
         light(4, "across", 0, 4, 5, "Stone in a ring", "TOPAZ"), light(1, "down", 0, 0, 5, "Tree by the water", "ALDER"),
         light(2, "down", 2, 0, 5, "Part of a flower", "PETAL"), light(5, "down", 4, 0, 5, "Metal for a roof", "LEADS")]
HELD = [light(1, "across", 1, 0, 4, "Fruit of the orchard", "PPLE"), light(3, "across", 0, 2, 5, "Bird of the river", "HERON"),
        light(4, "across", 0, 4, 5, "Stone in a ring", "TOPAZ"), light(3, "down", 0, 1, 4, "Tree by the water", "LDER"),
        light(1, "down", 2, 0, 5, "Part of a flower", "PETAL"), light(2, "down", 4, 0, 5, "Metal for a roof", "LEADS"),
        # the same clue filed on a second light
        ]
HELD[1]["annotation"] = {"kept": True}


def mend(held, reading):
    path = Path(tempfile.mkdtemp()) / "times-1.json"
    path.write_text(json.dumps(puzzle(held)))
    return fa.grid_mended(puzzle(json.loads(json.dumps(reading))), path)


reading = json.loads(json.dumps(RIGHT))
for e in reading:
    e["solution"] = None
out, changed = mend(HELD, reading)
by = {fa.entry_id(e): e for e in out["entries"]}
assert changed == ["1-across", "1-down", "2-down", "5-down"], changed
assert {i: e["clue"]["text"] for i, e in by.items()} == {fa.entry_id(e): e["clue"]["text"] for e in RIGHT}
# Answers stay with unchanged cells, whatever the number; a light whose cells changed loses its own.
assert by["2-down"]["solution"] == "PETAL" and by["5-down"]["solution"] == "LEADS"
assert by["1-across"]["solution"] is None and by["1-down"]["solution"] is None
assert by["3-across"]["annotation"] == {"kept": True}

# A held clue the reading does not have, on a light whose number moved, cannot be placed: the file stands.
lost = json.loads(json.dumps(reading))
lost[4]["clue"]["text"] = "Something else entirely"
assert mend(HELD, lost) is None

# A count that does not fit the new length on a changed light says the new grid is not the print's.
short = json.loads(json.dumps(reading))
short[0]["clue"]["enumeration"] = "4"
assert mend(HELD, short) is None

def moved(was, held_count="5", twice=False, neighbour=None):
    """(the clue, answer) on 2 down, filed as 1 down with `was`, after a mend whose reading has "Part of a flower"."""
    held, read = json.loads(json.dumps(HELD)), json.loads(json.dumps(reading))
    held[4]["clue"] = {"text": was, "enumeration": held_count}
    if twice:
        held[1]["clue"] = dict(held[4]["clue"])
        held[1]["direction"] = "down"
        held[1]["position"], held[1]["number"], held[1]["length"] = {"x": 2, "y": 1}, 6, 4
    if neighbour:
        read[5]["clue"]["text"] = neighbour
    e = {fa.entry_id(e): e for e in mend(held, read)[0]["entries"]}["2-down"]
    return e["clue"]["text"], e["solution"]


# A light whose number moved keeps its held clue when the reading only lost words of it (times-83 34 across).
assert moved("Part of a flower here.") == ("Part of a flower here.", "PETAL")
# The extra words are a neighbour's, alone or beside a lost one: the reading's clue.
assert moved("Part of a flower roof")[0] == "Part of a flower"
assert moved("Part of a flower here roof")[0] == "Part of a flower"
assert moved("Part of a flower here", neighbour="Metal for a roof here")[0] == "Part of a flower"
# A replaced word is no loss; nor is a clue filed twice, or one whose count does not fit the light, kept.
assert moved("Part of a blossom here")[0] == "Part of a flower"
assert moved("Part of a flower here.", twice=True)[0] == "Part of a flower"
assert moved("Part of a flower here.", held_count="4")[0] == "Part of a flower"
print("ok")
