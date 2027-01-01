"""The bracketed number after a clue that says how often a letter is used, and not how long an answer is.

Listener 1308: each clue gives one letter for one square, and "where the same letter appears more than once in the solution, the
number of times it is used is marked in brackets after the clue". Such a number stays on the clue's words, as printed, marked
`pairedCount` with no `enumeration`, so that neither the app nor a solver takes it for a count of letters.

"One letter from the missing word in each clue must be transferred to one of the blank squares": no square says which word gave its
letter, and no word prints its length. The printed numbers hold the words all the same (`moved_fault`): a clue's word has a letter that
the solution uses just as often as the clue says, once where it prints no number, and the words and the squares can be paired one to
one, a numbered square with the clue of its number ("the four numbered squares correspond to clues of the same number")."""
import re
from collections import Counter

import groups

#: The preamble's words for it.
SAYS = re.compile(r"\bsame letter appears more than once in the solution, the number of times it is used is marked in brackets "
                  r"after the clue\b", re.I)
#: The preamble's words for a letter of each clue's word going into a square.
MOVES = re.compile(r"\bone letter from the missing word in each clue must be transferred to one of the blank squares\b", re.I)
#: And for the squares whose number is that of the clue they take a letter of.
NUMBERED = re.compile(r"\bnumbered squares correspond to clues of the same number\b", re.I)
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


def moves(puzzle):
    """Whether each clue's word gives one letter to one square, and its number says how often that letter is used."""
    return said(puzzle) and bool(MOVES.search(" ".join((puzzle.get("preamble") or "").split())))


def moved_fault(puzzle, held, words):
    """Why `words` ({line id: word}) cannot have given the solution `held` ({(x, y): letter}) its letters, one each, or None."""
    lines = dict(groups.off_grid(puzzle))
    if set(words) != set(lines) or not all(str(word or "").isalpha() for word in words.values()):
        return "each clue wants its one missing word, and nothing else does"
    if len(lines) != len(held):
        return f"{len(lines)} words give a letter each, and the solution has {len(held)}"
    used = Counter(held.values())
    numbered = {(m["x"], m["y"]): str(m["text"]) for m in puzzle.get("marked") or ()} if NUMBERED.search(
        " ".join(puzzle["preamble"].split())) else {}
    labels = {str(item.get("label")): cid for cid, item in lines.items()}
    if odd := sorted(set(numbered.values()) - set(labels)):
        return f"no clue has the number of the square marked {odd[0]}"
    own = {labels[text]: at for at, text in numbered.items()}
    may = {}
    for cid, item in lines.items():
        m = _CLOSING.search(item["clue"]["text"])
        times = int(m[1]) if m else 1
        give = {ch for ch in words[cid].upper() if used[ch] == times}
        may[cid] = [at for at, ch in held.items() if ch in give and (at == own[cid] if cid in own else at not in numbered)]
        if not may[cid]:
            return f"{cid}: {words[cid]} has no letter that the solution uses {times} time(s)" + (" in the square of its number" if cid in own else "")
    taken = {}

    def place(cid, seen):
        for at in may[cid]:
            if at not in seen:
                seen.add(at)
                if at not in taken or place(taken[at], seen):
                    taken[at] = cid
                    return True
        return False
    left = [cid for cid in may if not place(cid, set())]
    return f"{left[0]}: {words[left[0]]} finds no square left for a letter of its own" if left else None


def _moved(puzzle):
    """moved_fault of a file whose every square and every word is filled, as a list."""
    words = {cid: item.get("solution") for cid, item in groups.off_grid(puzzle)}
    if not moves(puzzle) or not all(words.values()) or not all(e.get("solution") for e in puzzle["entries"]):
        return []
    held = {at: ch for e in puzzle["entries"] for at, ch in zip(groups.cells(e), e["solution"])}
    why = moved_fault(puzzle, held, words)
    return [why] if why else []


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
                  for n, many in sorted(marked.items()) if n < 2 or many % n] + _moved(puzzle)
