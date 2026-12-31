#!/usr/bin/env python3
# A wordplay-swap puzzle (genius-91) quotes another clue's words in an entry's wordplay, so the definition that
# wordplay must not overlap is the source clue's own, not the entry's (an offset in a different clue).
# Every other puzzle keeps the entry's own definitions.
#
#     python3 tests/test_swapped_definitions.py
import _path  # puts tools/ on sys.path
import annotation
import apply_annotations
import shape_queue
from _check import quiet_got_want as same, fails

SRC = {"number": 17, "direction": "across", "clue": {"text": "Allow painter to cover house plant"},
       "annotation": {"definitions": [{"text": "house plant", "at": 23}]}}
ENT = {"number": 1, "direction": "down", "clue": {"text": "Finally, will John fade away"},
       "wordplaySource": "17-across"}

swap = {"entries": [SRC, ENT], "wordplaySwap": {"within": "initial"}}
same("a swap puzzle gives the source's definition", annotation.swapped_definitions(ENT, swap),
     [{"text": "house plant", "at": 23}])
same("without wordplaySwap the entry keeps its own", annotation.swapped_definitions(ENT, {"entries": [SRC, ENT]}), None)
same("an entry with no wordplaySource keeps its own", annotation.swapped_definitions(SRC, swap), None)
same("the queue judges a list of definitions as given", shape_queue._defs_for([{"text": "x", "at": 0}], {"definitions": [1]}),
     [{"text": "x", "at": 0}])
same("the queue drops a misplaced entry's own", shape_queue._defs_for(True, {"definitions": [1]}), [])
same("the queue keeps any other entry's own", shape_queue._defs_for(False, {"definitions": [1]}), [1])

# The run that files a swap: the puzzle on file has old hints and no swap, so the redo gate reads the source's new
# definition off the run's own hint (genius-61: 13 sound hints refused for "inDefinition", each against the definition
# at the same offsets of another clue). A wordplay that does take the source's definition is still refused.
OLD = {"definitions": [{"text": "Finally, will John fade away", "at": 0}], "explanation": "x"}
SRC2 = {"number": 2, "direction": "down", "solution": "POT", "clue": {"text": "Vessel for finest ale"}, "annotation": OLD}
ENT2 = {"number": 1, "direction": "down", "solution": "ALE", "clue": {"text": "Drink up"}, "annotation": OLD}
FILE = {"entries": [SRC2, ENT2]}
RUN = {"2-down": {"def": "Vessel", "wp": "[for finest ale]POT"}}
quoting = lambda words, at: {"definitions": [{"text": "Drink", "at": 0}], "wordplaySource": "2-down",
                             "wordplay": {"words": words, "at": at, "gives": "ALE"}}
sound, taken = quoting("ale", 18), quoting("Vessel", 0)
held = apply_annotations.swap_definitions(ENT2, sound, FILE, RUN, {"within": "initial"})
same("the run's own hint gives the source's definition", held, [{"text": "Vessel", "at": 0}])
same("a run with no swap gives none", apply_annotations.swap_definitions(ENT2, sound, FILE, RUN, None), None)
gated = lambda new, defs: "inDefinition" in (apply_annotations.redo_refusal(ENT2, new, {}, None, defs) or "")
same("offsets of two clues are not compared", gated({**sound, "definitions": [{"text": "Drink up all of it, ale", "at": 0}]}, held), False)
same("wordplay on the source's definition is refused", gated(taken, held), True)
print(f"{10 - len(fails)}/10 swapped-definition cases")
raise SystemExit(1 if fails else 0)
