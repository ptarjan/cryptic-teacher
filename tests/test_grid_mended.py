#!/usr/bin/env python3
"""grid_mended: a lopsided picture grid moves to a reread's symmetric one, lights carried by cells and clues by words."""
import json
import os
import sys
import tempfile
from pathlib import Path

os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa  # noqa: E402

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
print("ok")
