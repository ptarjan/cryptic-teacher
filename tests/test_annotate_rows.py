#!/usr/bin/env python3
# A run's clue written as one array of values (annotate_rows.ROW) is opened into the object
# every later step reads; an array of the wrong shape is refused, naming its clue.
#
#     python3 tests/test_annotate_rows.py
import _path  # puts tools/ on sys.path
import json
import pathlib
import sys
import tempfile

import annotate_audit
import annotate_check as C
import annotate_rows
import apply_annotations

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def refused(clue):
    try:
        annotate_rows.from_row(clue)
    except ValueError as e:
        return str(e)
    return ""


WP = "ins<about>([false statement]LIE, [gun]STEN) + [right]R"
ROW = [WP, "He heeds", {"gun": "a Sten is a gun"}, "A picture.", "none", "He listens.", "about", "none", False]
OBJ = {"wp": WP, "def": "He heeds", "notes": {"gun": "a Sten is a gun"}, "surface": "A picture.",
       "walkthrough": "none", "definitionFit": "He listens.", "misdirectedWord": "about",
       "joke": "none", "aptDefinition": False}

check("an array is its object", annotate_rows.from_row(ROW) == OBJ)
check("a null place is a key left out",
      annotate_rows.from_row([None, ["one", "two"]] + ROW[2:]) == {**{k: v for k, v in OBJ.items() if k != "wp"},
                                                              "def": ["one", "two"]})
check("other keys come in an object after the nine",
      annotate_rows.from_row(ROW + [{"andLit": True}]) == {**OBJ, "andLit": True})
check("and back", annotate_rows.to_row(OBJ) == ROW and annotate_rows.to_row({**OBJ, "andLit": True}) == ROW + [{"andLit": True}])
check("a place left out is refused", "9 values, not 8" in refused(ROW[:3] + ROW[4:]))
check("a place doubled is refused", refused(ROW[:3] + ["x"] + ROW[3:]))
check("wp and def the other way round are put right", annotate_rows.from_row([ROW[1], ROW[0]] + ROW[2:]) == OBJ)
check("notes in the wrong place are refused", "the def place" in refused([ROW[0], ROW[2], ROW[1]] + ROW[3:]))
check("a flag that is no true or false is refused", "the aptDefinition place" in refused(ROW[:8] + ["none"]))
check("a none where no answer is asked is a null", annotate_rows.from_row(ROW[:3] + ["none"] + ROW[4:])
      == {k: v for k, v in OBJ.items() if k != "surface"})
check("a field given twice is refused", "joke is given twice" in refused(ROW + [{"joke": "pun"}]))

ANN = {"3-down": ROW, "4-down": OBJ, "5-down": None, "6-down": {"withheld": "why"},
       "messages": [{"text": "SUM"}], "1-across/2": ROW}
OPENED = {**ANN, "3-down": OBJ, "1-across/2": OBJ}
check("only a clue's array is opened, not the messages list", annotate_rows.from_rows(ANN) == (OPENED, []))

pending = pathlib.Path(tempfile.mkdtemp()) / "_ann_t-1.json"
pending.write_text(json.dumps(ANN), encoding="utf-8")
check("open_rows refuses nothing in a good file", C.open_rows(pending) is None)
check("open_rows writes the objects out", json.loads(pending.read_text(encoding="utf-8")) == OPENED)

pending.write_text(json.dumps(ANN), encoding="utf-8")
check("an apply with no check before it reads the arrays too", apply_annotations.load_annotations(pending) == OPENED)

pending.write_text(json.dumps({"3-down": ROW[:8], "4-down": ROW}), encoding="utf-8")
said = C.open_rows(pending) or ""
check("a bad array is named, a good one is not", "3-down: " in said and "4-down" not in said)
fix = pending.with_name("_patch_t-1.json")
fix.write_text(json.dumps({"3-down": {"joke": "pun"}}), encoding="utf-8")
check("a bad array takes no field's patch", "3-down: give the whole clue" in (C.patch(pending, fix) or ""))
fix.write_text(json.dumps({"3-down": ROW}), encoding="utf-8")
check("a bad array is mended by the whole clue", C.patch(pending, fix) is None and C.open_rows(pending) is None
      and json.loads(pending.read_text(encoding="utf-8")) == {"3-down": OBJ, "4-down": OBJ})

# A patch over arrays: a field merges into the opened clue, an array replaces it whole.
pending.write_text(json.dumps({"3-down": ROW, "4-down": ROW}), encoding="utf-8")
fix.write_text(json.dumps({"3-down": {"joke": "pun"}, "4-down": [WP, "Other"] + ROW[2:]}), encoding="utf-8")
check("the patch merges", C.open_rows(pending) is None and C.patch(pending, fix) is None and C.open_rows(pending) is None)
check("field and whole clue", json.loads(pending.read_text(encoding="utf-8"))
      == {"3-down": {**OBJ, "joke": "pun"}, "4-down": {**OBJ, "def": "Other"}})

# A row short of only its walkthrough's place (the run skipped the "none") gets it back as null;
# any other short row is still refused.
NO_WT = ROW[:4] + ROW[5:]
check("a left-out walkthrough place is put back",
      annotate_rows.from_row(NO_WT) == {k: v for k, v in OBJ.items() if k != "walkthrough"})
check("a left-out place before a 'none' walkthrough is still refused", "9 values, not 8" in refused(ROW[:3] + ROW[4:]))
check("a short row with no true or false last is still refused", "9 values, not 8" in refused(NO_WT[:7] + ["x"]))
check("a short row with a lone word for its definitionFit is still refused",
      "9 values, not 8" in refused(ROW[:4] + ["Listens."] + ROW[6:]))
check("a short row with an object of other keys is still refused", refused(NO_WT[:7] + [{"andLit": True}]) != "")
pending.write_text(json.dumps({"3-down": NO_WT}), encoding="utf-8")
check("open_rows mends it in the file", C.open_rows(pending) is None
      and json.loads(pending.read_text(encoding="utf-8"))["3-down"]["definitionFit"] == "He listens.")

text = '{"3-down": ["a"],\n"4-down": {"withheld": "x"},\n"5-down": null}'
check("the cost audit counts an array as a clue", len(annotate_audit.ENTRY_KEY.findall(text.replace("{\"3", "{\n\"3"))) == 2)

print("FAILED" if fails else "all passed")
sys.exit(bool(fails))
