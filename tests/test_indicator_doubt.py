#!/usr/bin/env python3
# Does tools/indicator_doubt.py name the clues where a repeated indicator's first
# copy is suspect, and leave alone one placed beside its fodder?
# Real clues: cryptic-23822 ("in" twice; the stored place is the second, which sits
# between the container's two parts) and cryptic-24885 (both "in" beside a part).
#
#     python3 tests/test_indicator_doubt.py
import _path  # puts tools/ on sys.path
import copy
import sys

import indicator_doubt as D
import wordplay

CHURCH = "Organisation of people in church in American state"
CHURCH_TREE = {"op": "container", "indicators": [{"text": "in"}],
               "parts": [{"words": "American state", "gives": "MAINE"}, {"words": "church", "gives": "CH"}]}


def located(tree, clue, at=None):
    t = wordplay.locate(copy.deepcopy(tree), clue)
    if at is not None:
        t["indicators"][0]["at"] = at
    return t


failures = []


def check(name, got, want):
    if got != want:
        failures.append(f"{name}: got {got!r}, wanted {want!r}")


# The first free "in" (23) is not beside both parts; the second (33) is.
check("church first copy doubtful", D.doubtful(located(CHURCH_TREE, CHURCH), CHURCH), True)
check("church stored copy kept", D.doubtful(located(CHURCH_TREE, CHURCH, 33), CHURCH), False)
# doubtful() leaves the tree as it found it
t = located(CHURCH_TREE, CHURCH)
before = copy.deepcopy(t)
D.doubtful(t, CHURCH)
check("tree untouched", t, before)
# A clue that prints the indicator once has nothing to doubt.
once = "Boat in a river"
tree = {"op": "container", "indicators": [{"text": "in"}],
        "parts": [{"words": "Boat", "gives": "B"}, {"words": "river", "gives": "R"}]}
check("single copy", D.doubtful(located(tree, once), once), False)

# ftcryptic-16385 9a: the second "in" is inside the hidden word's own letters, so only the first can signal.
ninja = "Martial art expert in competition in Japan"
tree = {"op": "hidden", "indicators": [{"text": "in", "at": 19}], "parts": [{"words": "competition in Japan"}]}
check("a copy inside the fodder is no choice", D.doubtful(located(tree, ninja), ninja), False)

# The run's side: a bare repeated indicator that doubtful() flags is refused by from_model,
# naming both copies; `#1` and `#2` both pass, are stored as `pick`, and to_model writes them back.
import annotation
import apply_annotations

ENTRY = {"number": 1, "direction": "across", "clue": {"text": CHURCH, "enumeration": "7"}, "solution": "MACHINE"}
PUZZLE = {"id": "cryptic-23822", "entries": [ENTRY]}


def model(ind):
    return {"def": "Organisation of people", "wp": f"ins<{ind}>([American state]MAINE, [church]CH)",
            "notes": {}, "explanation": {"surface": "x"}}


# from_model itself still takes a bare one (stored hints and the fixers go through it); the
# fresh-annotation check, run by apply_annotations.normalize, is what refuses.
check("from_model accepts a bare one", annotation.from_model(model("in"), ENTRY, PUZZLE)["wordplay"]["indicators"][0].get("at"), 23)
try:
    apply_annotations.normalize(model("in"), ENTRY, PUZZLE["entries"])
    check("bare refused", "accepted", "refused")
except wordplay.WordplayError as e:
    msg = str(e)
    check("refusal names copy 1", "#1: word 4" in msg, True)
    check("refusal names copy 2", "#2: word 6" in msg, True)
    check("refusal says write #n", "<in#1> or <in#2>" in msg, True)

stored = {}
for n, at in ((1, 23), (2, 33)):
    ann = annotation.from_model(model(f"in#{n}"), ENTRY, PUZZLE)
    ind = ann["wordplay"]["indicators"][0]
    check(f"#{n} stored pick", ind.get("pick"), n)
    check(f"#{n} stored at", ind.get("at"), at)
    check(f"#{n} round trip", f"<in#{n}>" in annotation.to_model(ann)["wp"], True)
    check(f"#{n} survives normalize", wordplay.normalize(ann["wordplay"], CHURCH, "MACHINE")[0]["indicators"][0].get("pick"), n)
    stored[n] = ann

# A redo whose only change is the choice is not thrown away as "adds nothing".
old = copy.deepcopy(stored[2])
for i in old["wordplay"]["indicators"]:
    del i["pick"]
check("pick is a change", apply_annotations.redo_adds_nothing(old, stored[2]), False)

# A queued indicator_copy row hides nothing (the tree is sound, only a colour is in doubt) unless
# another finding is live on the clue.
import shape_queue

bare = copy.deepcopy(stored[2])
for i in bare["wordplay"]["indicators"]:
    del i["pick"]
held = {**ENTRY, "annotation": bare}
puzzle = {"id": "cryptic-23822", "entries": [held]}
reason = "indicator_copy: `in` is printed 2 times"
real = shape_queue.findings
try:
    shape_queue.findings = lambda entry, ann=None, pid=None: ["indicator_copy: x"]
    check("indicator_copy alone hides nothing", shape_queue.verdict(puzzle, {"1-across": reason}), {})
    shape_queue.findings = lambda entry, ann=None, pid=None: ["indicator_copy: x", "span_overlap: 1 pair"]
    check("with another finding it stays hidden", shape_queue.verdict(puzzle, {"1-across": reason}),
          {"1-across": reason})
finally:
    shape_queue.findings = real
check("the constant names it", "indicator_copy" in shape_queue.SHOWING_DETECTORS, True)

if failures:
    print("\n".join(failures))
    sys.exit(1)
print("ok")
