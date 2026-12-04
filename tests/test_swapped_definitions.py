#!/usr/bin/env python3
# A wordplay-swap puzzle (genius-91) quotes another clue's words in an entry's wordplay, so the definition that
# wordplay must not overlap is the source clue's own, not the entry's (an offset in a different clue).
# Every other puzzle keeps the entry's own definitions.
#
#     python3 tests/test_swapped_definitions.py
import _path  # puts tools/ on sys.path
import annotation
import shape_queue

SRC = {"number": 17, "direction": "across", "clue": {"text": "Allow painter to cover house plant"},
       "annotation": {"definitions": [{"text": "house plant", "at": 23}]}}
ENT = {"number": 1, "direction": "down", "clue": {"text": "Finally, will John fade away"},
       "wordplaySource": "17-across"}
bad = 0


def same(name, got, want):
    global bad
    if got != want:
        bad += 1
        print(f"FAIL: {name}: got {got!r}, want {want!r}")


swap = {"entries": [SRC, ENT], "wordplaySwap": {"within": "initial"}}
same("a swap puzzle gives the source's definition", annotation.swapped_definitions(ENT, swap),
     [{"text": "house plant", "at": 23}])
same("without wordplaySwap the entry keeps its own", annotation.swapped_definitions(ENT, {"entries": [SRC, ENT]}), None)
same("an entry with no wordplaySource keeps its own", annotation.swapped_definitions(SRC, swap), None)
same("the queue judges a list of definitions as given", shape_queue._defs_for([{"text": "x", "at": 0}], {"definitions": [1]}),
     [{"text": "x", "at": 0}])
same("the queue drops a misplaced entry's own", shape_queue._defs_for(True, {"definitions": [1]}), [])
same("the queue keeps any other entry's own", shape_queue._defs_for(False, {"definitions": [1]}), [1])
print(f"{6 - bad}/6 swapped-definition cases")
raise SystemExit(1 if bad else 0)
