#!/usr/bin/env python3
# validate_definition.drop_fit_label: a relation label opening definitionFit is dropped when the rest passes.
#
#     python3 tests/test_drop_fit_label.py
import _path  # puts tools/ on sys.path
import validate_definition as V

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def ann(fit):
    return {"answer": "OWN", "definitions": [{"text": "has", "at": 0}], "explanation": {"definitionFit": fit}}


a = ann("A plain synonym: to own a thing is to possess it, which the present tense says.")
check("label dropped, first letter raised", V.drop_fit_label("t", a) and
      a["explanation"]["definitionFit"] == "To own a thing is to possess it, which the present tense says.")
for label in ("Example", "An example", "An idiom", "Two senses", "Definition by category"):
    a = ann(f"{label}: to own a thing is to possess it, which the present tense says.")
    check(f"{label!r} dropped", V.drop_fit_label("t", a) and not a["explanation"]["definitionFit"].startswith(label))
a = ann("Example: owns.")
check("a rest that would fail the check keeps its label", not V.drop_fit_label("t", a)
      and a["explanation"]["definitionFit"] == "Example: owns.")
a = ann("Cairo: the Egyptian capital is one of Africa's biggest cities, so the clue fits.")
check("a colon after content is not a label", not V.drop_fit_label("t", a))
a = ann("No definition: the pronoun pieces alone build the word for a doorkeeper.")
check("'no definition' says something, kept", not V.drop_fit_label("t", a))
check("no colon", V.fit_label_dropped("To own is to possess something outright.") is None)
check("non-string", V.fit_label_dropped(None) is None)

raise SystemExit(1 if fails else 0)
