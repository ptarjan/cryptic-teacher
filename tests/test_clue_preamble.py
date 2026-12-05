#!/usr/bin/env python3
# A newspaper crossword's printed instruction over its ACROSS heading is filed as the puzzle's preamble, and the asterisks
# its clues print stay on them (FT No 13,359, 14 April 2010, Gale HS2307277037: "Asterisked clues have something in common
# and are not further defined"; five clues star). The words are the page's cached readings of the clue window (x 982-1711).
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import clue_preamble as cp

fails = 0
def check(name, ok, got=""):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else repr(got))

# (x0, y0, x1, y1, text) boxes, as the readers' windows hold them
EN5 = [
    (1008, 4480, 1368, 4510, "Asterisked clues have something"),
    (1449, 4487, 1708, 4512, "4Architect'sthumb inbo"),
    (1007, 4512, 1344, 4537, "in common and are not further"),
    (1469, 4517, 1559, 4548, "rings (5)"),
    (1007, 4539, 1092, 4565, "defined"),
    (1447, 4549, 1709, 4578, "5 Saga to go into heart o"),
    (1007, 4570, 1097, 4596, "ACROSS"),
    (1470, 4580, 1671, 4607, "Americanquake (9)"),
    (1019, 4600, 1328, 4631, "1 * 5 in 2 and100 more (5,5)"),
    (1447, 4611, 1707, 4639, "7 Marie's royal follower"),
    (1020, 4633, 1296, 4661, "6Impresario's costume (4)"),
    (1471, 4644, 1688, 4669, "neat note with it (10)"),
    (1020, 4663, 1352, 4693, "9Remedy for insect and tailless"),
    (1448, 4675, 1706, 4700, "8 Who people are when"),
    (1044, 4695, 1274, 4723, "wader, for the ear (10)"),
    (1009, 4725, 1376, 4756, "10 Eye problem adds energyto pen"),
]
CH = [(a, b, c, d, t.replace("*5", "*5") if "Asterisk" not in t else t) for a, b, c, d, t in EN5]
CH[8] = (1019, 4600, 1328, 4631, "1*5 in2and 100 more (5,5)")
# Tesseract reads words, one box each
TIMES = []
for (x0, y0, x1, y1, t) in EN5:
    if y0 in (4480, 4512, 4539, 4570, 4600, 4633, 4663, 4695, 4725):
        ws = t.split()
        step = (x1 - x0) / max(1, len(ws))
        TIMES += [(int(x0 + i * step), y0, int(x0 + (i + 1) * step - 4), y1, w) for i, w in enumerate(ws)]
HEAD = (4570, 4596, 1007, 1097, "ACROSS")
WIN = [(982, 1711, 1711, 4420)]

# 1. the neighbouring print over the instruction does not join it: the title row (a different left edge, setter, number),
#    an advert further up
ABOVE = [(1010, 4452, 1340, 4478, "No. 13,359 Set by CINEPHILE"), (700, 4300, 1300, 4340, "Its leading solar company looks outward.")]
readers = {k: (v + ABOVE, [[HEAD]]) for k, v in (("en5", EN5), ("ch", CH), ("times", TIMES))}
got = cp.preamble(readers, WIN)
check("instruction filed, nothing above it",
      got == "Asterisked clues have something in common and are not further defined", got)

# 2. two engines must agree: one reader alone files nothing
alone = {"en5": (EN5, [[HEAD]]), "ch": (CH, [[HEAD]])}
check("two readings of one engine are no vote", cp.preamble(alone, WIN) is None, cp.preamble(alone, WIN))

# 3. a page with no line over its heading has no preamble (the clue's own lines are never taken)
bare = {k: ([w for w in v if w[1] >= 4570], [[HEAD]]) for k, v in (("en5", EN5), ("ch", CH), ("times", TIMES))}
check("no line over the heading", cp.preamble(bare, WIN) is None, cp.preamble(bare, WIN))

# 4. the star printed after a clue's number goes back, only where two readers read it
cols = {"en5": [[HEAD, (4600, 4631, 1019, 1328, "1 * 5 in 2 and100 more (5,5)"), (4633, 4661, 1020, 1296, "6Impresario's costume (4)")]],
        "ch": [[HEAD, (4600, 4631, 1019, 1328, "1*5 in2and 100 more (5,5)")]],
        "times": [[HEAD, (4602, 4634, 1023, 1328, "1*5in 2 and 100 more (5,5)")]]}
puz = {"entries": [{"number": 1, "direction": "across", "clue": {"text": "5 in 2 and 100 more"}},
                   {"number": 6, "direction": "across", "clue": {"text": "Impresario's costume"}}]}
text, lit = cp.apply(puz, cols, readers, WIN)
check("star kept on the starred clue", puz["entries"][0]["clue"]["text"] == "*5 in 2 and 100 more", puz)
check("no star on the other clue", puz["entries"][1]["clue"]["text"] == "Impresario's costume", puz)
check("preamble laid", puz.get("preamble") == "Asterisked clues have something in common and are not further defined", puz)
one = {"en5": cols["en5"]}
check("one reader's star is no vote", cp.starred(one) == set(), cp.starred(one))

# 5. a preamble the puzzle holds is never replaced
held = {"preamble": "Held by hand.", "entries": []}
cp.apply(held, cols, readers, WIN)
check("held preamble stands", held["preamble"] == "Held by hand.", held)

print("FAILED" if fails else "all passed")
sys.exit(1 if fails else 0)
