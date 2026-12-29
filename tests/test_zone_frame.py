#!/usr/bin/env python3
# Does the Canberra solution-zone reader find the grid in a zone cut taller than it, and read its failed reads again?
#
#     python3 tests/test_zone_frame.py
#
# 12-10: a zone with the clue lines above its grid and "Yesterday's solution" under it had no frame of its own
# (the grid spans under half its height), and lattice(tight=True) took the text's lines for the frame.
import json
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import _path  # puts tools/ on sys.path
import trove_solution_ocr as t
import file_trove_puzzles as ftp

N, S, M = 15, 30, 20
SIDE = N * S + 2 * M


def grid_image(text_above):
    """A 15x15 grid (blocks on every odd row and column), `text_above` px of clue-like lines over it, a caption line under."""
    img = Image.new("L", (SIDE, SIDE + text_above + 60), 255)
    d = ImageDraw.Draw(img)
    for y in range(10, text_above, 24):  # short separate strokes: lines of type
        for x in range(M, SIDE - M - 40, 60):
            d.rectangle((x, y, x + 44, y + 7), fill=0)
    top = text_above
    for r in range(N):
        for c in range(N):
            box = (M + c * S, top + M + r * S, M + (c + 1) * S, top + M + (r + 1) * S)
            d.rectangle(box, fill=0 if r % 2 and c % 2 else 255, outline=0, width=2)
    d.rectangle((M + 100, SIDE + text_above + 20, M + 300, SIDE + text_above + 30), fill=0)  # the caption
    return np.asarray(img), top


gray, top = grid_image(500)
box = t.zone_frame(gray)
assert box, "no frame found in a zone taller than its grid"
x0, y0, x1, y1 = box
assert abs(x1 - x0 - N * S) <= 2 * S // 2 + 4 and abs(y1 - y0 - N * S) <= S // 2 + 4, box
assert abs(y0 - (top + M)) <= 6, (box, top)
cut = gray[y0:y1 + 1, x0:x1 + 1]
lat = t.lattice(cut, N, tight=True)
assert abs(lat[2] - S) <= 1.5 and abs(lat[3] - S) <= 1.5, lat

# A zone that is the grid and its margin stays as it was: the largest patch of ink.
gray, top = grid_image(0)
whole = gray[:SIDE]
assert t.zone_frame(whole) == t.trove_grid.largest_component(whole < t.trove_grid.otsu(whole))

# A grid whose ink falls in two halves, each spanning half the image both ways, has no frame: it is read whole.
halves = np.full((600, 600), 255, np.uint8)
halves[10:320, 10:590] = 0
halves[340:590, 10:590] = 0
assert t.zone_frame(halves) is None

# A heading with one letter misread still names its puzzle.
assert t.zone_heading("Yesierday's solution") == ()
assert t.zone_heading("Yesterday's Australian cryptic") == ("australian", "cryptic")
assert t.zone_heading("Saturday's solution") is None

# The reread: a row whose zone read failed (none matching its blocks, or none cached) under an older zone reader is due once
# more; one refused by the current reader is not.
row = {"id": "canberra-860303", "inputs": "x", "zoneAt": "2026-12-10T20:00:00+00:00", "zonePair": "",
       "zone": "no solution zone matches its blocks (best 0.59)"}
assert ftp.due_reason(row, "x", None, short=True) == ftp.SOLUTION_ZONE_READ
assert ftp.due_reason(row, "x", None, short=False) is None
assert ftp.zone_reader_old({**row, "zoneReader": t.ZONE_READER}) is False
assert ftp.due_reason({**row, "zoneReader": t.ZONE_READER}, "x", None, short=True) is None
none = {**row, "zone": "no solution zone in the cache for it"}
assert ftp.due_reason(none, "x", None, short=True) == ftp.SOLUTION_ZONE_READ
assert ftp.due_reason({**none, "zoneReader": t.ZONE_READER}, "x", None, short=True) is None
assert ftp.zone_marks({})["zoneReader"] == t.ZONE_READER

# An unpaired puzzle's failed read is due when an article it looked in has other images now.
t.HOST_TTL = 0
with tempfile.TemporaryDirectory() as tmp:
    cache = Path(tmp) / "trove"
    cache.mkdir()
    sol = Path(tmp) / "trove-solutions" / "777"
    sol.mkdir(parents=True)
    seen = t.hosts_seen(["777", "888"], cache)
    assert seen == "777:/0 888:/0", seen
    assert not t.hosts_moved(seen, cache)
    (sol / "solution_full.json").write_text(json.dumps({"version": 2, "fetched": "2026-12-10T21:00:00+00:00", "images": []}))
    assert t.hosts_moved(seen, cache)
    assert not t.hosts_moved(t.hosts_seen(["777", "888"], cache), cache)
    assert not t.hosts_moved("", cache)
print("ok")
