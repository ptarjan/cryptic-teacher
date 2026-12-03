#!/usr/bin/env python3
# whole_answer is the form the wordplay builds: the entry's alteration.from where the preamble
# alters answers before entry (unless it builds the form entered), else the answer.
#
#     python3 tests/test_whole_answer_alteration.py
import os
import sys
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _path  # puts tools/ on sys.path
import apply_annotations as A

fails = 0
def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok

plain = {"solution": "POET", "clue": {"text": "x"}}
check("no alteration: the answer", A.whole_answer(plain) == "POET")
alt = {**plain, "alteration": {"from": "post"}}
check("alteration.from: the word the wordplay builds, as letters", A.whole_answer(alt) == "POST")
ent = {**plain, "alteration": {"from": "PEST", "builds": "entered"}}
check("builds entered: the answer", A.whole_answer(ent) == "POET")
sys.exit(1 if fails else 0)
