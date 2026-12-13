#!/usr/bin/env python3
# A clue with one `def` that is the whole clue and no `wp` is a cryptic definition whose run forgot
# the `cd([...])` leaf: annotation.from_model and annotate_check.mend_bare_cryptic_definition write it
# (48 of 48 'no `wp`: only a double definition' refusals of 12-12/13). Anything else keeps the refusal.
#
#     python3 tests/test_mend_bare_cd.py
import json
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import annotate_check as C
import annotation
import wordplay

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def entry(clue, answer):
    return {"number": 1, "direction": "down", "clue": {"text": clue, "enumeration": str(len(answer))},
            "solution": answer}


def stored(clue, answer, model):
    try:
        return annotation.from_model(model, entry(clue, answer))
    except wordplay.WordplayError as e:
        return str(e)


def pending_run(clue, answer, model):
    with tempfile.TemporaryDirectory() as d:
        puzzle = Path(d) / "independent-2028.json"
        puzzle.write_text(json.dumps({"id": "independent-2028", "entries": [entry(clue, answer)]}), encoding="utf-8")
        pending = Path(d) / "pending.json"
        pending.write_text(json.dumps({"1-down": model}), encoding="utf-8")
        changed = C.mend_bare_cryptic_definition(puzzle, pending)
        return changed, json.loads(pending.read_text(encoding="utf-8"))["1-down"]


CLUE = "Neat drink?"
NOTE = "a drink served undiluted is neat, and so is a tidy one"
BARE = {"def": CLUE, "notes": {CLUE: NOTE}}

# the apply path: from_model reads the bare whole-clue def as the cryptic definition
ann = stored(CLUE, "SPRUCEBEER", BARE)
check("a whole-clue def with no wp is stored as a cryptic definition",
      isinstance(ann, dict) and ann["wordplay"]["op"] == "cryptic" and ann["definitions"][0]["text"] == CLUE)
check("its note is kept", isinstance(ann, dict) and NOTE in json.dumps(ann["wordplay"]))
same = stored(CLUE, "SPRUCEBEER", {"def": CLUE, "wp": f"cd([{CLUE}])", "notes": {CLUE: NOTE}})
check("the same as the cd the prompt teaches", ann == same)
check("a def written as a list of one, or as an object, is the same",
      stored(CLUE, "SPRUCEBEER", {"def": [CLUE], "notes": {CLUE: NOTE}}) == same
      and stored(CLUE, "SPRUCEBEER", {"def": {"text": CLUE}, "notes": {CLUE: NOTE}}) == same)
check("a null wp is no wp", stored(CLUE, "SPRUCEBEER", {**BARE, "wp": None}) == same)
check("an &lit flag on a clue with no wordplay is dropped",
      stored(CLUE, "SPRUCEBEER", {**BARE, "andLit": True}) == same)
noted = stored(CLUE, "SPRUCEBEER", {"def": CLUE})
check("a clue with no note is still mended (the note's own check is the validator's)",
      not (isinstance(noted, str) and "no `wp`" in noted))
bare_mark = stored(CLUE, "SPRUCEBEER", {"def": "Neat drink", "notes": {"Neat drink": NOTE}})
check("the closing mark need not be in the def", not (isinstance(bare_mark, str) and "no `wp`" in bare_mark))

# what stays refused, with the shape named
part = stored(CLUE, "SPRUCEBEER", {"def": "Neat", "notes": {"Neat": NOTE}})
check("a def of part of the clue is refused, naming the cd form",
      isinstance(part, str) and "no `wp`" in part and "one `def`" in part and "cd([" in part)
none = stored(CLUE, "SPRUCEBEER", {"notes": {}})
check("no def and no wp is refused", isinstance(none, str) and "no `def`" in none)
check("a double definition is still a double definition",
      isinstance(stored("Neat drink", "SPRUCEBEER", {"def": ["Neat", "drink"]}), dict))
check("another clue's wordplay is not a cryptic definition",
      annotation.cryptic_wp_for_bare_def({"def": CLUE, "wordplaySource": "3-down"}, CLUE) is None)
check("a def with a bracket is left (the leaf would not parse)",
      annotation.cryptic_wp_for_bare_def({"def": "Neat [drink]?"}, "Neat [drink]?") is None)
check("a clue that has a wp is left",
      annotation.cryptic_wp_for_bare_def({"def": CLUE, "wp": "ana<neat>([drink])"}, CLUE) is None)
check("a def with stray space round it is left", annotation.cryptic_wp_for_bare_def({"def": " " + CLUE}, CLUE) is None)

# the check path: the pending file is rewritten before the apply
ch, a = pending_run(CLUE, "SPRUCEBEER", dict(BARE))
check("annotate_check writes the cd into the pending clue", ch == ["1-down"] and a["wp"] == f"cd([{CLUE}])"
      and a["notes"] == {CLUE: NOTE})
ch, a = pending_run(CLUE, "SPRUCEBEER", {**BARE, "andLit": True})
check("annotate_check drops the &lit flag", ch == ["1-down"] and "andLit" not in a)
ch, a = pending_run(CLUE, "SPRUCEBEER", {"def": "Neat", "notes": {"Neat": NOTE}})
check("annotate_check leaves a def of part of the clue", ch == [] and "wp" not in a)
ch, a = pending_run(CLUE, "SPRUCEBEER", {"def": ["Neat", "drink"]})
check("annotate_check leaves a double definition", ch == [] and "wp" not in a)

raise SystemExit(1 if fails else 0)
