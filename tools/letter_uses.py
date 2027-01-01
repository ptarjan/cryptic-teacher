"""The bracketed number after a clue that says how often a letter is used, and not how long an answer is.

Listener 1308: each clue gives one letter for one square, and "where the same letter appears more than once in the solution, the
number of times it is used is marked in brackets after the clue". Such a number stays on the clue's words, as printed, marked
`pairedCount` with no `enumeration`, so that neither the app nor a solver takes it for a count of letters."""
import re

#: The preamble's words for it.
SAYS = re.compile(r"\bsame letter appears more than once in the solution, the number of times it is used is marked in brackets "
                  r"after the clue\b", re.I)
_CLOSING = re.compile(r" \((\d{1,2})\)$")


def said(puzzle):
    """Whether the page says its bracketed numbers are uses of a letter."""
    return bool(SAYS.search(" ".join((puzzle.get("preamble") or "").split())))


def _clues(puzzle):
    for item in [*(puzzle.get("entries") or []), *(puzzle.get("offGrid") or [])]:
        if (clue := item.get("clue") or {}).get("text"):
            yield clue


def mark(puzzle):
    """Put each such number of `puzzle` back on its clue's words, as printed."""
    if said(puzzle):
        for clue in _clues(puzzle):
            if re.fullmatch(r"\d{1,2}", clue.get("enumeration") or ""):
                clue["text"] += f" ({clue.pop('enumeration')})"
                clue["pairedCount"] = True


def faults(puzzle):
    """What is wrong with the numbers of a page that says so. A letter used 4 times has 4 clues, each marked (4), so the clues
    marked with a number are a multiple of it; a number misread, or a clue lost, breaks that."""
    if not said(puzzle):
        return []
    out, marked = [], {}
    for clue in _clues(puzzle):
        if "enumeration" in clue:
            out.append(f"clue {clue['text']!r}: its bracketed number says how often a letter is used and is no `enumeration`")
        elif m := _CLOSING.search(clue["text"]):
            marked[int(m[1])] = marked.get(int(m[1]), 0) + 1
            if clue.get("pairedCount") is not True:
                out.append(f"clue {clue['text']!r}: its closing number is no count of letters, so it is marked `pairedCount`")
    return out + [f"{many} clue(s) say their letter is used {n} times, which is no multiple of {n}"
                  for n, many in sorted(marked.items()) if n < 2 or many % n]
