"""Answers that say how they are entered, on a page whose preamble says they do (Listener 3286).

"Twelve lights have to be entered unconventionally, according to indications contained in the answers to their clues":
BLUNDERED goes in as BL under ED, and the word that says so is not entered. The path of such a line is no choice of
the fill's, so open_grid weighs it by the ways an instruction can be read, not by its bends (`bits`).

Only the words that put one part of the answer on top of the other are read here. The part before the word starts at the
clue's number and runs right, and the part after it runs right from the square above or below that one. A line laid in any other way,
or whose answer holds no such word, pays for its bends like any line, and all the paths together are charged as ever."""
import re
from math import log2

import preamble_grants

SAID = re.compile(r"\bentered\s+unconventionally,?\s+according\s+to\s+(?:the\s+)?indications\s+contained\s+in\s+the\s+answers\b", re.I)

#: The words that lay one part over the other: how many rows below the first part the second is.
STACKED = {"OVER": 1, "ABOVE": 1, "ON": 1, "UNDER": -1, "BELOW": -1}


def stated(puzzle):
    """Whether the preamble says that answers hold the way they are entered."""
    return bool(SAID.search(preamble_grants.stated(puzzle)))


def laid(answer, at):
    """[(the letters entered, their squares)]: each way `answer` says it is entered from the square `at`."""
    x, y = at
    return [(answer[:m.start()] + answer[m.start() + len(word):],
             [(x + k, y) for k in range(m.start())] + [(x + k, y + by) for k in range(len(answer) - m.start() - len(word))])
            for word, by in STACKED.items() for m in re.finditer(f"(?={word})", answer) if 0 < m.start() < len(answer) - len(word)]


def bits(puzzle, item, run):
    """The bits it takes to choose the squares `run` of the solved line `item`, whose answer says how it is entered: which of
    the words says it, or none. None: the page states no such thing, or the answer does not say this."""
    whole = (item.get("alteration") or {}).get("from")
    if not whole or not run or not stated(puzzle) or (item["solution"], list(run)) not in laid(whole, run[0]):
        return None
    return log2(len(STACKED) + 1)
