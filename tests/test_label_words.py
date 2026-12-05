#!/usr/bin/env python3
# label_words.cut: label words a scan left at the head of a linked leader's clue come off, real words stay.
#
#     python3 tests/test_label_words.py
import _path  # puts tools/ on sys.path
import label_words as L

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


check("Down label", L.cut("Down Bird's body on fish") == "Bird's body on fish")
check("And across", L.cut("And across Drink these on first arriving") == "Drink these on first arriving")
check("stacked", L.cut("Across down Father William's lot") == "Father William's lot")
check("real first word kept", L.cut("Down to earth, a plain sort") is None)
check("figure label kept", L.cut("13 across Hard to shift") is None)
check("possessive kept", L.cut("Down's syndrome sample") is None)
check("no label", L.cut("Bird's body on fish") is None)
p = {"source": {"retrievedFrom": "newspaper"}, "entries": [
    {"number": 12, "direction": "across", "group": ["12-across", "6-down"],
     "clue": {"text": "Down Bird's body on fish", "italics": [{"at": 5, "length": 4}]}},
    {"number": 6, "direction": "down", "clue": {"text": "Down Alone"}}]}
q = L.mended(p)
check("mended text", q["entries"][0]["clue"]["text"] == "Bird's body on fish")
check("italics moved", q["entries"][0]["clue"]["italics"] == [{"at": 0, "length": 4}])
check("pointer untouched", q["entries"][1]["clue"]["text"] == "Down Alone")
raise SystemExit(1 if fails else 0)
