#!/usr/bin/env python3
# apply_annotations stamps `device: true` on a checked op the puzzle's preamble signs
# (validate_shape_ops.stamp_device_ops); the schema's checked-op branch has to allow that
# key, or every such clue is refused (azed-2350, azed-2750).
import _path  # puts tools/ on sys.path
import sys

import puzzle_schema
from validate_shape_ops import stamp_device_ops, check_device_ops

fails = []

def problems(tree):
    out = []
    puzzle_schema._check(tree, puzzle_schema._resolve("#/$defs/wordplayNode"), "$", out)
    return out

tree = {"op": "anagram", "parts": [{"words": "mixture", "at": 0}]}
if problems(tree) != []:
    fails.append(f"the plain op is refused: {problems(tree)}")
stamped = {"op": "anagram", "device": True, "parts": tree["parts"]}   # the schema's key order
if problems(stamped):
    fails.append(f"a checked op carrying device is refused: {problems(stamped)}")
if not problems({**tree, "device": False}):
    fails.append("device must stay const true")
unchecked = {"op": "anagram", "unchecked": True, "gives": "ABC", "device": True,
             "parts": [{"words": "mixture", "at": 0}]}
if not problems(unchecked):
    fails.append("an unchecked op should not take device")

# What stamping writes is what the schema takes.
ann = {"wordplay": tree}
PRE = "Each answer is a mixture of the letters of a word in its clue"
new = stamp_device_ops(ann, PRE)
if new is ann or not new["wordplay"].get("device"):
    fails.append("stamping did not mark the preamble-signed op")
else:
    if problems(new["wordplay"]):
        fails.append(f"a stamped op is refused: {problems(new['wordplay'])}")
    if check_device_ops(new, PRE):
        fails.append("check_device_ops refuses what stamping wrote")

for f in fails:
    print("  FAIL:", f)
if fails:
    sys.exit(1)
print("  ok: the schema takes the device marker stamping writes")
