"""STRIP_ASK: a blank light with both neighbours placed is asked from the strip between them even when a reader holds lines for it or none;
the reply is laid only as garbled_accept takes it; a direction's first or last light and a page with the VLM off are not asked (plain
script, no VLM, no image)."""
import json
from pathlib import Path

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

fails = []


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


lengths = {"1-across": 5, "2-across": 6, "3-across": 6, "4-across": 4}
head = [(0, 20, 0, 400, "ACROSS"), (30, 50, 0, 400, "1 First clue here"), (50, 70, 0, 400, "goes on (5)")]
tail = [(110, 130, 0, 400, "3 Third clue (6)"), (130, 150, 0, 400, "4 Fourth one (4)")]
bare = {"ch": [head + tail]}
check("the strip is the gap between the placed neighbours", fa.placed_strip(bare, "2-across", lengths) == ((70, 110, 0, 400), ""))
check("a direction's first light and last light have no strip", fa.placed_strip(bare, "1-across", lengths) is None
      and fa.placed_strip(bare, "4-across", lengths) is None)
held = {"ch": [head + [(75, 95, 0, 400, "2 Some words the reader kept")] + tail]}
check("lost_line_band leaves a light a reader holds words for", fa.lost_line_band(held, "2-across", lengths) is None)
check("the strip between its neighbours is taken with those words held", fa.lost_line_band(held, "2-across", lengths, between=True) == (70, 110, 0, 400))
crowded = {"ch": [head + [(72, 92, 0, 400, "x")] + [(112, 132, 0, 400, "3 Third clue (6)")]]}
check("no neighbour after it, no strip", fa.placed_strip({"ch": [head]}, "2-across", {"1-across": 5, "2-across": 6}) is None)

blank = {"2-across": "no reading laid a clue on it"}
asked = []


def fake(img, strip, lid, cells, printed, refused):
    asked.append((strip, lid, cells))
    return ("Second clue words", "6")


real = fa.strip_asked
fa.strip_asked = fake
try:
    notes = {}
    laid, left, got = fa.garbled_lines(None, bare, {}, dict(blank), lengths, {}, ask=True, notes=notes)
    check("an asked strip's accepted reply fills the light", got == {"2-across"} and laid["2-across"][:2] == ("Second clue words", "6") and not left)
    check("the strip asked is the gap between the neighbours", asked == [(((70, 110, 0, 400), ""), "2-across", 6)])
    notes = {}
    laid, left, got = fa.garbled_lines(None, bare, {}, dict(blank), lengths, {}, ask=False, notes=notes)
    check("with the VLM off nothing is asked and the note is as before", not got and left == blank
          and notes == {"2-across": "page not asked: no band for this light"} and len(asked) == 1)

    def refuse(img, strip, lid, cells, printed, refused):
        refused.append("reply does not open on the number")

    fa.strip_asked = refuse
    notes = {}
    laid, left, got = fa.garbled_lines(None, bare, {}, dict(blank), lengths, {}, ask=True, notes=notes)
    check("a refused reply leaves the light blank and says why", not got and left == blank
          and notes == {"2-across": "strip reply refused: reply does not open on the number"})
finally:
    fa.strip_asked = real

reason = Path(__file__).resolve().parent.parent / "tools" / "data" / "strip_ask.json"
eds = json.loads(reason.read_text(encoding="utf-8"))["editions"]
check("the reason lists editions, each once", eds and len(eds) == len(set(eds)))
raise SystemExit(1 if fails else 0)
