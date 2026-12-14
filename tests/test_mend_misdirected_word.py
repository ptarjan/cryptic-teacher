#!/usr/bin/env python3
# annotate_check.mend_misdirected_word: a misdirectedWord inside exactly one clue word is widened to it.
#
#     python3 tests/test_mend_misdirected_word.py
import json
import tempfile
from pathlib import Path
from unittest import mock

import _path  # puts tools/ on sys.path
import annotate_check as C

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def run(word, clue):
    entries = [{"id": "1-across", "number": 1, "direction": "across", "clue": {"text": clue}}]
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "pending.json"
        a = {"def": "Shop", "wp": "[pop]POP", "surface": "s", "explanation": "e",
             "features": {"misdirectedWord": word, "aptDefinition": False}}
        p.write_text(json.dumps({"1-across": a}), encoding="utf-8")
        with mock.patch.object(C, "read_puzzle_file", return_value={"entries": entries}), \
                mock.patch.object(C, "entry_id", side_effect=lambda e: e["id"]):
            changed = C.mend_misdirected_word(None, p)
        return changed, json.loads(p.read_text(encoding="utf-8"))["1-across"]["features"]["misdirectedWord"]


ch, w = run("wreck", "Shipwreck's cargo, lost at sea (5)")
check("one containing clue word is taken whole, as printed", ch == ["1-across"] and w == "Shipwreck")
ch, w = run("Wreck", "Cargo from a shipwreck, lost")
check("case-insensitive, edge punctuation off", ch == ["1-across"] and w == "shipwreck")
ch, w = run("wreck", "Shipwreck or wrecking ball, lost")
check("two containing clue words are left", ch == [] and w == "wreck")
ch, w = run("zebra", "Shipwreck cargo, lost")
check("no containing clue word is left", ch == [] and w == "zebra")
ch, w = run("wreck", "Wreck of a ship, lost")
check("a word that is in the clue is left", ch == [] and w == "wreck")

raise SystemExit(1 if fails else 0)
