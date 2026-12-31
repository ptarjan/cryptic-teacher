#!/usr/bin/env python3
# printed_blanks: a Times quotation's missing word, printed as a rule no reader gives a box, goes back into the clue
# where the readings agree on the words either side of it, and nowhere else.
#
#     python3 tests/test_printed_blanks.py
import _path  # puts tools/ on sys.path
import json
import tempfile
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw

import printed_blanks as P
from _check import indented as check, fails

H = 20
TEXT = '"She dwelt among the ways" (Wordsworth).'
AT = {'"She': (100, 160), "dwelt": (175, 240), "among": (255, 330), "the": (345, 385), 'ways"': (470, 540), "(Wordsworth).": (555, 720)}


def page(rule):
    """The clue's one line at y 100, `rule` (x0, x1, drop) drawn a little off the level."""
    img = Image.new("L", (900, 260), 255)
    d = ImageDraw.Draw(img)
    for x0, x1 in AT.values():
        d.rectangle((x0, 100, x1, 100 + H), fill=0)
    if rule:
        x0, x1, drop = rule
        d.line((x0, 110, x1, 110 + drop), fill=0, width=2)
    return img


def read(rule, readings=None, text=TEXT):
    words = [(x0, 100, x1, 100 + H, w) for w, (x0, x1) in AT.items()]
    wins = [((0, 0, 900, 260), {"ch": [[100, 98, 720, 122, TEXT]], "times": words})]

    def sources(crop, rec, found):
        ws = [tuple(w) for w in rec["readers"]["times"]]
        yield from ([ws] * 3 if readings is None else readings(ws))
    with tempfile.TemporaryDirectory() as t, mock.patch.object(P, "sources", sources):
        for which, ws in wins[0][1].items():
            (Path(t) / f"k.{which}.json").write_text(json.dumps({"box": wins[0][0], "words": ws}))
        puzzle = {"entries": [{"clue": {"text": text}}]}
        opened = []
        P.mended(puzzle, t, "k", ["ch", "times"], lambda: opened.append(1) or page(rule))
    return puzzle["entries"][0]["clue"]["text"], len(opened)


check("a rule between two words is the blank",
      read((400, 450, 0)) == ('"She dwelt among the —— ways" (Wordsworth).', 1))
check("one that falls a little from end to end is too",
      read((400, 450, 2)) == ('"She dwelt among the —— ways" (Wordsworth).', 1))
check("a quotation printed whole stays (mirror)",
      read(None) == (TEXT, 1))
check("a rule no longer than a dash stays out (mirror)",
      read((410, 434, 0)) == (TEXT, 1))
check("readings that place it apart leave the clue (mirror)",
      read((400, 450, 0), lambda ws: [ws, [(w[0] + 107, w[1], w[2] + 83, w[3], w[4]) if w[4] == "the" else w for w in ws]]) == (TEXT, 1))
check("a clue with a blank already never opens the page (mirror)",
      read((400, 450, 0), text='"She —— among the ways" (Wordsworth).') == ('"She —— among the ways" (Wordsworth).', 0))
check("nor does one that is no quotation (mirror)",
      read((400, 450, 0), text="Ways she dwelt among (5)") == ("Ways she dwelt among (5)", 0))

raise SystemExit(1 if fails else 0)
