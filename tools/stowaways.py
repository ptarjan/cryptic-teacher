"""An open page with clues whose answers go nowhere: "The stowaways (type R) are without definition and are redundant, save that their
solutions accord with the theme" (Listener 3403). The preamble does not say which clues they are, but of their answers it says that
"On second reading, the solutions to these redundant clues (in order) yield the theme word (6)", and of the others that they "are of two
types (an equal number of each)", one of them entered as an anagram of the word defined.

So a fill gives such a clue's answer and no `path`, and mark() files it `notEntered`. In the solved page those are as many as the theme
word has letters, their second letters in the order of the clues are a word, and of the other clues as many enter an anagram as do not.

The clues are "in order, across followed by down", and the diagram prints the numbers of their lights. So laid_bits() holds each answer
entered to the next numbered square that its list takes, along the row or down the column, and a fill chose no more than which numbers
each list takes, where the down ones begin and which clues are redundant. The bars do not do: two that the page prints each cut a light
of six letters. The perimeter and the central row are unclued, so squares there may be in no line (`unclued`).

`stated(puzzle)`: whether the page is one. `mark(puzzle, fill)`: marks its stowaways. `faults(puzzle)`: what is wrong with it as filed.
"""
import re
from math import comb, log2

import az_letters
import full_squares
import groups

#: The sentence whole, never "redundant" alone: that word is said of letters, bars and numbers that are entered or never were answers.
REDUNDANT = re.compile(r"\bare\s+redundant,?\s+save\s+that\s+their\s+solutions\s+accord\s+with\s+the\s+theme\b", re.I)
THEME = re.compile(r"\bOn\s+second\s+reading,\s+the\s+solutions\s+to\s+these\s+redundant\s+clues\s+\(in\s+order\)\s+yield\s+the\s+theme\s+word\s+\((\d+)\)", re.I)
EVEN = re.compile(r"\bNon-redundant\s+clues\s+are\s+of\s+two\s+types\s+\(an\s+equal\s+number\s+of\s+each\)", re.I)
ORDER = re.compile(r"\bThe\s+clues\s+are\s+in\s+order,\s+across\s+followed\s+by\s+down\b", re.I)
UNCLUED = re.compile(r"\bThe\s+unclued\s+perimeter,[^.]*\band\s+the\s+unclued\s+central\s+row\b", re.I)
#: What the solver is told.
TOLD = ("Some of these clues are redundant, as the preamble says, and which is for you to find: give such a clue its answer with no "
        "\"path\", and every other clue its \"path\". The redundant ones are {many}, and their second letters, in order, are the theme word.")


def many(puzzle):
    """How many letters the preamble counts in the theme word, 0 for none."""
    said = THEME.search(puzzle.get("preamble") or "")
    return int(said[1]) if said else 0


def stated(puzzle):
    """Whether `puzzle` is such a page."""
    said = puzzle.get("preamble") or ""
    return "openGrid" in puzzle and bool(REDUNDANT.search(said) and EVEN.search(said) and many(puzzle))


def unclued(puzzle):
    """The squares of the perimeter and the central row of a page that says both are unclued."""
    if not stated(puzzle) or not UNCLUED.search(puzzle["preamble"]):
        return frozenset()
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    return frozenset((x, y) for x in range(cols) for y in range(rows) if x in (0, cols - 1) or y in (0, rows - 1, rows // 2))


def laid_bits(puzzle):
    """({line id: the bits of choice its light took}, None) on a solved stated() page whose clues are in the order of their lights, or
    (None, why) where its paths are not: each list's lines go straight along, or down, from printed numbers that only rise. None on
    any other page. All the choice is priced, shared alike: which numbers each list takes, where the second begins, which clues go nowhere."""
    if not stated(puzzle) or not ORDER.search(puzzle["preamble"]):
        return None
    at = {(m["x"], m["y"]): int(m["text"]) for m in puzzle.get("marked") or () if str(m.get("text")).isdigit()}
    every = groups.off_grid(puzzle)
    lines = [(cid, item, [tuple(map(int, sq.split(","))) for sq in (item.get("path") or "").split()])
             for cid, item in every if not item.get("notEntered")]
    lists, last = ([], []), 0
    for cid, item, run in lines:
        if not run or run[0] not in at:
            return None, f"{cid}: {item['solution']} does not start at a printed number"
        down = len(run) > 1 and run[1][0] == run[0][0]
        if any(b != ((a[0], a[1] + 1) if down else (a[0] + 1, a[1])) for a, b in zip(run, run[1:])) or lists[1] and not down:
            return None, f"{cid}: {item['solution']} does not go straight along, or down after the last that goes along"
        if lists[down] and at[run[0]] <= last:
            return None, f"{cid}: {item['solution']} starts at {at[run[0]]}, and the clue before it at {last}"
        last = at[run[0]]
        lists[down].append(last)
    bits = sum(log2(comb(len(at), len(one))) for one in lists) + log2(len(lines) + 1) + log2(comb(len(every), len(lines)))
    return {cid: bits / len(lines) for cid, _, _ in lines}, None


def told(puzzle):
    """What the packet says of them, "" on any other page."""
    return TOLD.format(many=many(puzzle)) if stated(puzzle) else ""


def mark(puzzle, fill):
    """Files `notEntered` on each line of a stated() page that `fill` answers with no path, and on no other."""
    for cid, item in groups.off_grid(puzzle) if stated(puzzle) else ():
        given = fill.get(cid)
        item.pop("notEntered", None)
        if isinstance(given, dict) and given.get("answer") and not given.get("path"):
            item["notEntered"] = True


def faults(puzzle):
    """What is wrong with a stated() page: a clue marked before it is solved, or marks the preamble's three sentences do not fit."""
    if not stated(puzzle):
        return []
    items = [item for _, item in groups.off_grid(puzzle)]
    left, rest = ([item for item in items if bool(item.get("notEntered")) is out] for out in (True, False))
    if not all(item.get("solution") for item in items):
        return ["which clues are redundant is for the solver to find, and lines are notEntered before the page is solved"] if left else []
    words = [az_letters.letters(item["solution"]) for item in left]
    if len(words) != many(puzzle):
        return [f"{len(words)} clues have no place in the grid, and the preamble's theme word takes {many(puzzle)}"]
    out = []
    if (theme := "".join(word[1:2] for word in words)) not in full_squares._words():
        out.append(f"the second letters of {', '.join(words)} are {theme}, no word")
    if any("alteration" in item for item in left):
        out.append("a redundant clue's answer is entered nowhere, so it has no alteration")
    if 2 * (altered := sum("alteration" in item for item in rest)) != len(rest):
        out.append(f"{altered} of the {len(rest)} clues entered are altered, and the preamble has an equal number of each type")
    return out
