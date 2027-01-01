#!/usr/bin/env python3
# A paper's publishing boilerplate in the preamble goes; a puzzle's
# instructions, tributes and kept errata stay; the write gate refuses it.
import _path  # puts tools/ on sys.path
import os
import sys
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import boilerplate
import puzzle_integrity
from _check import detailed_repr as check, fails

GONE = {
    "prize blurb": "£15 book tokens for the first five correct solutions opened. Solutions "
                   "postmarked not later than Saturday night to: The Observer PO Box 6604, "
                   "Birmingham, B26 3RW The first three correct solutions opened will receive "
                   "a set of stylish Penguin Dictionaries (worth £30).",
    "extra time": "We have allowed extra time for solvers who requested copies of Everyman "
                  "No. 3,065, inadvertently omitted from the paper on June 19. Solution and "
                  "winners will be published next week on July 10.",
    "bonus jumbo": "Today’s print edition has a bonus jumbo puzzle by Maskarade.",
    "reveal all + bonus": "Solution via ‘Reveal All’ button on 30 August 2025. The print "
                          "edition of 23 August 2025 includes a bonus jumbo puzzle.",
    "CMS id": "gdn.cryptic.29354.edcomments(2)",
    "test string": "This is a set of test instructions for crossword 21716",
    "not online": "Unfortunately, this week's Prize crossword cannot be posted online.",
    "print link": "For the print version of this crossword please click here.",
    "pdf instead": "Due to the unusual nature of this crossword please ignore the across and "
                   "down clues and instead use this pdf to solve the puzzle",
    "interactive grid": "For all clues containing 19 across, please click on the grid to enter "
                        "your answer.",
    "clues elsewhere": "Find today's crossword clues here.",
    "back link": "to go back to the Prize crossword.",
    "annotated stub": "For the annotated solution to this crossword",
}
for name, text in GONE.items():
    check(f"stripped whole: {name}", boilerplate.strip(text) is None, boilerplate.strip(text))

PART = [
    ("Paul intends to go on a sponsored trek in 26. To help him, please send a cheque payable "
     "to NDCS, addressed to: Fleur Deeson, NDCS, 15 Dufferin St, London EC1Y 8UR",
     "Paul intends to go on a sponsored trek in 26."),
    ("Solutions to the seven paired across clues should be placed in the grid as the down "
     "solutions allow. Deadline for this puzzle is Friday 10 June.",
     "Solutions to the seven paired across clues should be placed in the grid as the down "
     "solutions allow."),
    ("To see the clues for this crossword please click here Method: Solve the clues and fit "
     "the solutions in the diagram wherever they will go.",
     "Method: Solve the clues and fit the solutions in the diagram wherever they will go."),
    ("Method: Solve the clue, which can be found here, and fit the solutions into the diagram.",
     "Method: Solve the clue and fit the solutions into the diagram."),
    ("This Easter special is a double grid, the second part of which can be found here. "
     "Numbers used in cross-references always apply to the OTHER puzzle.",
     "This Easter special is a double grid. Numbers used in cross-references always apply to "
     "the OTHER puzzle."),
    ("Solve the clues and fit them into the grid wherever they will go jigsaw-wise.To avoid "
     "confusion with the numbers, the clues for this grid can be found here. You will need to "
     "disregard the numbers on the electronic version of the grid.",
     "Solve the clues and fit them into the grid wherever they will go jigsaw-wise. You will "
     "need to disregard the numbers on the electronic version of the grid."),
    ("Please note the numbers on this grid should be ignored. Please click here to see a pdf "
     "of the grid for clarification.", "Please note the numbers on this grid should be ignored."),
    ("Solve the clues and fit them into the grid wherever they will go, jigsaw-wise. And",
     "Solve the clues and fit them into the grid wherever they will go, jigsaw-wise."),
]
for text, want in PART:
    got = boilerplate.strip(text)
    check(f"instructions kept: {want[:40]}", got == want, got)

KEEP = [
    # listener-1815: "29 Ac." and "47 Ac." cite two entries, not two clue openings.
    'Thirteen items of food or drink are clued (in italics) simply by the name of the area in which they are normally found. Chambers’s Dictionary, Mid-Century Version, is recommended, but does not give 29 Ac. or the form used at 47 Ac. An accent should be ignored. The unchecked letters of the thirteen items can form the following: OOH! ONE JUICE I RUE!',
    # Listener and Azed-style instructions.
    "Solvers must highlight in the grid a name that will explain their experience in entering "
    "the answers to the across clues; down answers are entered normally. Chambers Dictionary "
    "(2003) is the primary reference.",
    "In 22 clues, one letter has somehow moved to the clue above. These letters must be "
    "returned to the correct clues before solving, always creating or leaving behind real words.",
    "Clues are listed in alphabetical order of their solutions. Solutions are to be placed in "
    "the diagram jigsaw-wise, wherever they will fit.",
    # Errata the grid keeps (cryptic-24204, 24988, 25416, 25846).
    "There was an error in this Cryptic Crossword. The clue given for 18 down was \"German "
    "numero uno infiltrating group as kaiser?\" The answer was \"reigning\", but only the "
    "homophone, \"reining\" would fit.",
    "Unfortunately the answer to clue 21 across is a misspelling. We said that the flying "
    "machine made from canes was a CESNA. This should have been CESSNA. Our apologies.",
    "Note added 8 September 2011. There is a spelling mistake, involving one P too many, in "
    "the solution to 9 across.",
    "* there is an error in the clue and solution for 12 down",
    # The setter talking to the solver: titles, tributes, theme hints.
    "Most across solutions are of a kind and most of their clues lack definition. This puzzle "
    "was published in the print version of The Guardian under the title \"A walk on the wild side\".",
    "Araucaria has 18 down of the 19. This puzzle was originally published in the December "
    "issue of the magazine, 1 Across.",
    "This crossword is sponsored by Bells. The sponsor's products will appear in the diagonals.",
    "Paul in a 22 across 26 will be taking part on 26 April in aid of Sense, the charity for "
    "the deafblind.",
    "Running clockwise around the shaded squares, starting top left, is an extract from "
    "'The Headmistress Writes' (Mrs T. May) in 2018.",
]
for text in KEEP:
    check(f"kept: {text[:40]}", boilerplate.strip(text) == text and not boilerplate.find(text),
          boilerplate.strip(text))

# A scan's reading filed these as preambles (Sunday Times 1930-31, Telegraph 1934, FT 2004): the prize rubric cut by a
# column window, and clue lines taken for a note. None of the text is a preamble.
SCANNED = [
    "Two novels selected ron senders of tho first five Scotland aro precluded",
    "Two novels selected from sendersof the first five cor Scotland are precluded fror",
    "Two novels selected from senders of the first five Bootland are precluded fr",
    "E.C.4. Two novels select the senders of the first Scotland are precluded",
    "E.C.4.Two novels sclecte tothesendersofthefirst in Scotland are precluded",
    "Sometim es 6 Short and pithy followers of a 29 7 A condition of",
    "Sometim es 6 Short and pithy followers of a 29 7A condition of",
    ("D has the same meaning 29 Greek character opposed to 19 D for sailor throughout the clues "
     "Italian drink (7) expectation"),
]
for text in SCANNED:
    check(f"refused: {text[:40]}", boilerplate.find(text) and boilerplate.strip(text) is None, boilerplate.strip(text))

# Instructions that name clues, dates and counts stay.
NAMING = [
    "7, 12 and 23 are of a kind",
    "D has the same meaning throughout the clues",
    "The unclued 4 (when old), 11, 12, 23 and 27/30 across and 2 down form a well-known group",
    "Clues 1,8,9 and 28 have no definitions but can be taken in hand",
    "Six (unidentified) Across clues have no definitions but are all followers of 28.",
    ("IC has the same meaning wherever it occurs in the clues:ICs are different in English (or in the case of 11 "
     "French). Solutions may be in either,and clues do not necessarily lead to the version to be entered in the diagram."),
    ("Today sees the award of the 2012 Turner Prize. Previous memorable and controversial entries (‘Turner (8) "
     "pieces’) are at 25a/8a, 2d/5d, 11d/6d and 21d"),
    "In celebration of World 2 Day",
    "The names of twelve composers are to be found, of which 3 are French, 2 Hungarian, 1 American, 4 British, 1 German, 1 Spanish.",
    "Thus if the light were 450, this would signify that the diagonal contained 2 Spades, 2 Hearts and 1 Diamond.",
    "The squares are those of the game. THE GAME 1 e4 d5 2 c4 g5 3 Bd3 dxe4 4 Bxe4 Bg7 5 Na3 Bf6 6 Rb1 Bd7",
]
for text in NAMING:
    check(f"kept: {text[:40]}", boilerplate.strip(text) == text and not boilerplate.find(text), boilerplate.find(text))

p = {"id": "x", "preamble": GONE["print link"]}
boilerplate.apply(p)
SIZED = "It was not possible to construct a 10 by 10 Double Latin Square. Solvers must recreate a 10 by 10 Double Latin Square."
check("a grid's size, twice, is no clue's number", boilerplate.strip(SIZED) == SIZED and not boilerplate.find(SIZED), boilerplate.find(SIZED))

check("a preamble of boilerplate only is removed", "preamble" not in p, p)

flags = []
puzzle_integrity.check_preamble({"id": "x", "preamble": GONE["bonus jumbo"]}, flags)
check("the write gate refuses boilerplate left in a preamble", bool(flags), flags)
flags = []
puzzle_integrity.check_preamble({"id": "x", "preamble": KEEP[0]}, flags)
check("the write gate passes instructions", not flags, flags)
initials = ("ONE prize of a £5 Premium Bond will be awarded to the sender of the first correct solution opened. "
            "Envelopes to London, E.C.4, not later than Thursday.")
left = boilerplate.strip(initials)
check("initials are not split into two sentences", left and "E.C.4" in left and "Premium" not in left, left)
check("glued sentences are still split", len(boilerplate._sentences("Fill the grid.Solvers must not.")) == 2)
if fails:
    raise SystemExit(len(fails))
print("all boilerplate checks passed")
