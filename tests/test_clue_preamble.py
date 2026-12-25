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

# 6. a note printed over both clue columns, the ACROSS heading centred in the left one (FT No 7,062, 13 October 1989, Gale
#    HS2305803612: "The ten starred clues have no definitions but their solutions are all of a kind."; the clues print the star
#    before the number). An advertisement's figures stand at the window's left edge, the second column's first clue beside the heading.
AD = [(2430, 3722, 2449, 3746, "15"), (2430, 3788, 2449, 3814, "15"), (2380, 3965, 2463, 3992, "h Merchant")]
E7 = [(2507, 3713, 3239, 3742, "The ten starred clues have no definitions but their solutions are"),
      (2510, 3740, 2659, 3763, "all of a kind."),
      (2919, 3769, 3231, 3802, "4 Satisfied with bearing"),
      (2535, 3794, 2860, 3826, "*1 Swallowing some meat raw"),
      (2941, 3795, 3167, 3825, "inserted in fitting (4)"),
      (2570, 3821, 2858, 3846, "after midnight, are bad"),
      (2906, 3819, 3228, 3849, "*5 Free boy comes round daily"),
      (2536, 3867, 2859, 3894, "10 Scene in assembly causes"),
      (2524, 3912, 2859, 3941, "*11 Permit to enter French")] + AD
H7 = (3775, 3798, 2638, 2729, "ACROSS")
C7 = [(2507, 3713, 3239, 3742, "The ten starred clues have no definitions but their solutions are"),
      (2510, 3740, 2659, 3763, "all ofa kind.")] + E7[2:]
# Tesseract: one box per word, tight to the letters (the heading stands 15 px under the note's last line)
T7 = []
for (x0, y0, x1, y1, t) in E7[:2]:
    ws = t.split()
    step = (x1 - x0) / len(ws)
    T7 += [(int(x0 + i * step), y0 + 3, int(x0 + (i + 1) * step - 8), y1 - 1, w) for i, w in enumerate(ws)]
T7 += [(2639, 3778, 2727, 3795, "ACROSS"), (2948, 3777, 3046, 3796, "Satisfied"), (2539, 3800, 2559, 3818, "*1"),
       (2571, 3800, 2690, 3822, "Swallowing"), (2536, 3868, 2556, 3886, "10"), (2570, 3868, 2650, 3890, "Scene"),
       (2524, 3912, 2548, 3930, "*11"), (2560, 3912, 2650, 3935, "Permit")] + AD
WIN7 = [(2380, 3260, 3260, 2965)]
over = {"en5": (E7, [[H7]]), "ch": (C7, [[H7]]), "times": (T7, [[H7]])}
want = "The ten starred clues have no definitions but their solutions are all of a kind."
check("note over both columns, heading centred", cp.preamble(over, WIN7) == want, cp.preamble(over, WIN7))
# the live read's windows are the columns', split at the gutter, each word allowed to end by the last column's edge: the note
# printed over both columns is read all the same (FT No 7,386: the first column's window alone cut it at the gutter)
COLS7 = [(2380, 2870, 3260, 2965), (2870, 3260, 3260, 2965)]
check("note over both columns, the live read's column windows", cp.preamble(over, COLS7) == want, cp.preamble(over, COLS7))
check("a window of another top is not the block", cp.clue_block(H7, [(2380, 2870, 2900, 2965), (2870, 3260, 3260, 100)]) == (2380, 2900),
      cp.clue_block(H7, [(2380, 2870, 2900, 2965), (2870, 3260, 3260, 100)]))
check("clue block's left edge ignores the advertisement's figures", cp.clue_left(E7, H7, 27) == 2524, cp.clue_left(E7, H7, 27))
# the same page without the note, and with the note shifted off the clues' left edge: nothing filed
no_note = {k: ([w for w in v[0] if w[1] >= 3769], v[1]) for k, v in over.items()}
check("no note, none filed", cp.preamble(no_note, WIN7) is None, cp.preamble(no_note, WIN7))
shifted = {k: ([(w[0] + 300, *w[1:]) if w[1] < 3769 else w for w in v[0]], v[1]) for k, v in over.items()}
check("a line not flush with the clues is no note", cp.preamble(shifted, WIN7) is None, cp.preamble(shifted, WIN7))
beside_col = {k: (v[0] + [(2919, 3716, 3200, 3742, "18 Othello, the attraction")], v[1]) for k, v in over.items()}
check("a clue column level with the lines: no note", cp.preamble(beside_col, WIN7) is None, cp.preamble(beside_col, WIN7))

# 7. the star before the number ("*1 Swallowing") goes back too, where two readers read it
col7 = [[H7, (3794, 3826, 2535, 2860, "*1 Swallowing some meat raw"), (3912, 3941, 2524, 2859, "*11 Permit to enter French"),
         (3867, 3894, 2536, 2859, "10 Scene in assembly causes")]]
check("star before the number", cp.starred({"en5": col7, "ch": col7}) == {(1, "across"), (11, "across")}, cp.starred({"en5": col7, "ch": col7}))
check("one reader's star is no vote", cp.starred({"en5": col7}) == set(), cp.starred({"en5": col7}))

# 8. a note printed between the title row and the grid, the ACROSS heading standing a grid's height under it (FT No 6,646, 3 June
#    1988, Gale HS2306139723): nothing stands directly over the heading, so the note is the one run of lines up the window that
#    reads as a sentence and stands flush with the clue block. The window's right edge cuts through the next column's print.
def page8(lines):
    """The three readers' words of a window with `lines` ((x0, y0, x1, y1, text)) over the grid, and its clue block."""
    clues = [(234, 3650 + 34 * i, 700, 3678 + 34 * i, f"{i + 1} Sailor held in river (5)") for i in range(6)]
    crumbs = [(965, 2940, 985, 2962, "Co"), (965, 3010, 985, 3032, "Hig"), (964, 3100, 985, 3124, "SP")]
    head = (234, 3607, 420, 3636, "ACROSS")
    words = lines + crumbs + [head] + clues
    tess = []
    for (x0, y0, x1, y1, t) in words:
        ws = t.split()
        step = (x1 - x0) / len(ws)
        tess += [(int(x0 + i * step), y0 + 2, int(x0 + (i + 1) * step - 6), y1 - 2, w) for i, w in enumerate(ws)]
    col = [[(3607, 3636, 234, 420, "ACROSS")]]
    return {"en5": (words, col), "ch": (words, col), "times": (tess, col)}
WIN8 = [(0, 986, 986, 2837)]
BYLINE8 = (486, 2837, 960, 2859, "SET BY CINEPHILE")
NOTE8 = [(234, 2866, 960, 2894, "In each solution the first and last letters are the same: these are to be"),
         (235, 2896, 713, 2924, "disregarded in the subsidiary part of each clue.")]
want8 = "In each solution the first and last letters are the same: these are to be disregarded in the subsidiary part of each clue."
got8 = cp.preamble(page8([BYLINE8] + NOTE8), WIN8)
check("note under the byline, grid between it and the heading", got8 == want8, got8)
got8 = cp.preamble(page8([BYLINE8]), WIN8)
check("no note under the byline, none filed", got8 is None, got8)
# news text up the window: two runs that read as sentences (a second article's), so neither is the setter's
NEWS8 = [(234, 3000, 960, 3028, "Commodity prices fell sharply on the London metal exchange yesterday as dealers"),
         (235, 3030, 800, 3058, "took profits after a week of steady gains in the market.")]
got8 = cp.preamble(page8([BYLINE8] + NOTE8 + NEWS8), WIN8)
check("two sentences up the window: news, not a note", got8 is None, got8)
got8 = cp.preamble(page8([(w[0] + 300, *w[1:]) for w in NEWS8]), WIN8)
check("news text not flush with the clues is no note", got8 is None, got8)
# a line that runs on into the next column's clue ("25 I, giving place to ...") is the page's text, not the setter's
MIX8 = [(234, 2866, 960, 2894, "B has the same meaning 25 I, giving place to a president"),
        (235, 2896, 713, 2924, "throughout and must accept veto on")]
got8 = cp.preamble(page8([BYLINE8] + MIX8), WIN8)
check("a line holding a clue's opening is no note", got8 is None, got8)
# a centred last line (off the run's left edge) is the note's rest: no part of it is filed
CENTRED8 = [(234, 2866, 960, 2894, 'Each across solution could be preceded by "sea"; a part of its clue'),
            (414, 2896, 763, 2924, "may refer to the marine version.")]
got8 = cp.preamble(page8([BYLINE8] + CENTRED8), WIN8)
check("a note with a centred last line is not filed in part", got8 is None, got8)

# PREAMBLE_COLUMN: a note one clue column wide, flush with the clue numbers, over an ACROSS heading centred over the column
# (FT No 11,303, 20 August 2003, Gale HS2306002100): the next column's clues stand level with it. Words of the cached readings.
COL = [(1234, 4360, 1485, 4411, "CROSSWORD"),
       (970, 4437, 1339, 4469, "Across solutions are all of a"), (1366, 4436, 1723, 4471, "2 Donor upset about wrong-"),
       (968, 4462, 1335, 4495, "kind: most of their clues"), (1396, 4465, 1724, 4497, "doing is making changes"),
       (968, 4490, 1209, 4518, "have no definition"), (1399, 4493, 1429, 4521, "(8)"),
       (1369, 4515, 1626, 4547, "3 Strait after bow? (6)"), (1102, 4527, 1207, 4557, "ACROSS"),
       (968, 4560, 1300, 4586, "1 Fish with oddly named lunch"), (1369, 4550, 1700, 4580, "4 Bird gets a lift (5)"),
       (968, 4590, 1300, 4616, "5 Shot of tea in bar (4)"), (1369, 4585, 1700, 4611, "6 Cat dismissed gently (4)"),
       (968, 4620, 1300, 4646, "7 Other fish by the sea (5)")]
COLHEAD = (4527, 4557, 1102, 1207, "ACROSS")
got = [t for _, t in cp.stack_over(COL, COLHEAD, (939, 3414))]
check("a note flush with the clue column, heading centred, is read", got == ["Across solutions are all of a", "kind: most of their clues", "have no definition"], got)
# the same words with the note moved off the column (a neighbour's text) are none
NOTE = ("Across solutions are all of a", "kind: most of their clues", "have no definition")
OFF = [(w[0] + 200, w[1], w[2] + 200, w[3], w[4]) if w[4] in NOTE else w for w in COL]
got = cp.stack_over(OFF, COLHEAD, (939, 3414))
check("a note off the clue column is not read", got == [], got)

check("an advert line is no note", bool(cp.ADVERT.search("You would like to receive additional offers and information sent by Independent Print Limited")))
check("a setter's note is no advert", not cp.ADVERT.search("Throughout the clues B means the same - but it usually doesn't"))

# 9. Independent on Sunday Beelzebub 1000 (19 April 2009): a sudoku's letters stand left of the clue column, level with the
#    note's lines, the note's count ("13 letters") is a box of its own in a word-level reading, Tesseract's heading stands a
#    line clear of the note, and the first RapidOCR model runs the words together.
EN9 = [(1374, 1871, 1659, 1896, "Solvers should replace all"), (1376, 1899, 1671, 1921, "the 13 letters not indicated"),
       (1374, 1923, 1655, 1951, "in wordplay with a single"), (1374, 1949, 1546, 1977, "different letter.")]
CH9 = [(*w[:4], t) for w, t in zip(EN9, ("Solversshould replace all", "the13lettersnotindicated", "in wordplaywith a single",
                                        "different letter."))]
T9 = []
for (x0, y0, x1, y1, t) in EN9:
    ws = t.split()
    step = (x1 - x0) / len(ws)
    T9 += [(int(x0 + i * step), y0 + 2, int(x0 + (i + 1) * step - 6), y1 - 4, w) for i, w in enumerate(ws)]
SIDE9 = [(981, 1867 + 27 * i, 997, 1890 + 27 * i, t) for i, t in enumerate("GNS")]
UNDER9 = [(1375, 2007, 1464, 2026, "ACROSS")] + [(1376, 2034 + 26 * i, 1700, 2056 + 26 * i, f"{i + 1} Extra message attached (4)")
                                               for i in range(5)]
H9 = [[(2007, 2026, 1375, 1464, "ACROSS")]]
over9 = {k: (v + SIDE9 + UNDER9, H9) for k, v in (("ch", CH9), ("en5", EN9), ("times", T9))}
want9 = "Solvers should replace all the 13 letters not indicated in wordplay with a single different letter."
got9 = cp.preamble(over9, [(976, 1753, 1753, 1795)])
check("a note beside a sudoku, a line clear of the heading", got9 == want9, got9)

print("FAILED" if fails else "all passed")
# The Sunday Times 1930 prize rubric, as the clue window cuts it, reads as a sentence and is no note (boilerplate).
RUBRIC8 = [(234, 2866, 960, 2894, "Two novels selected from senders of the first five cor"),
           (235, 2896, 713, 2924, "Scotland are precluded fror")]
got8 = cp.preamble(page8([BYLINE8] + RUBRIC8), WIN8)
check("the prize rubric over the clues is no note", got8 is None, got8)
find, cp.boilerplate.find = cp.boilerplate.find, lambda text: []
got8 = cp.preamble(page8([BYLINE8] + RUBRIC8), WIN8)
cp.boilerplate.find = find
check("... and it is boilerplate that refuses it", got8 is not None, got8)

sys.exit(1 if fails else 0)
