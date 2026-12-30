"""An `openGrid` page that enters only some letters of its answers and leaves every bar to the solver (Listener 3587: "every
letter other than AEIOU must be deleted", WRATH as A).

The preamble's own words say which letters stay (stated), so what a line enters is worked out from its answer and never taken on
trust (misentered). Entered so, a line is a few letters that read almost anywhere, so reading in the grid shows little: the lines
have to fill it. In a solved puzzle they cut every row and every column into whole entries, each line used once, and by bars that
have half-turn symmetry where the preamble says so (cut_faults)."""
import re
from collections import Counter

import preamble_grants

#: "every letter other than AEIOU must be deleted", "all letters except vowels are omitted".
KEPT = re.compile(r"\b(?i:every|all|each)\s+(?i:letters?\s+(?:other\s+than|except(?:\s+for)?|but)\s+(?:the\s+)?)([A-Z]{2,25}|(?i:vowels))\b"
                  r"[^.;]*\b(?i:deleted|omitted|removed|dropped|left\s+out)\b")
#: The preamble says how the solver's bars lie.
HALF_TURN = re.compile(r"\b180[\s-]*(?:degrees?|°)[\s-]*(?:rotational\s+)?symmetr", re.I)
#: Steps cut_faults takes at the most: a search that long settles nothing.
MOST_STEPS = 200_000


def stated(puzzle):
    """The letters the preamble of an `openGrid` page keeps in the grid, as a set, or None where it says no such thing."""
    m = KEPT.search(preamble_grants.stated(puzzle)) if "openGrid" in (puzzle or {}) else None
    return m and set("AEIOU" if m[1].lower() == "vowels" else m[1])


def misentered(puzzle, answer, whole):
    """Why the line entered as `answer` is not the kept letters of `whole`, the answer its clue leads to, or None."""
    kept = stated(puzzle)
    want = "".join(ch for ch in whole if ch in kept) if kept else answer
    return None if want == answer else f"{whole} is entered as {want or 'nothing'}, by the letters the preamble keeps, not as {answer}"


def cuts(line, left):
    """Each way to cut the letters `line` whole into entries of the Counter `left`."""
    if not line:
        yield ()
    for n in range(1, len(line) + 1):
        if left[word := line[:n]]:
            left[word] -= 1
            yield from ((word, *rest) for rest in cuts(line[n:], left))
            left[word] += 1


def bars_after(words):
    """The places along a line where its cut into `words` puts a bar."""
    out = [0]
    for word in words[:-1]:
        out.append(out[-1] + len(word))
    return out[1:]


def cut_faults(puzzle, rows, words):
    """What is wrong with the solved page whose grid is `rows`, a string each: the entries `words` do not cut its rows and its
    columns, or not by bars the preamble's symmetry allows."""
    cols, half = ["".join(col) for col in zip(*rows)], bool(HALF_TURN.search(preamble_grants.stated(puzzle)))
    squares = sum(map(len, rows))
    if sum(map(len, words)) != 2 * squares:
        return [f"openGrid: the lines enter {sum(map(len, words))} letters, and the {squares} squares take one each across and down"]
    # each line with the one that a half turn puts it on, so that a wrong cut shows at once
    lines = [(run[k], k == len(run) - 1 - k, run[len(run) - 1 - k]) for run in (rows, cols) for k in range((len(run) + 1) // 2)]
    left, steps = Counter(words), [0]

    def settle(at):
        if at == len(lines):
            return True
        line, alone, mate = lines[at]
        for one in list(cuts(line, left)):
            steps[0] += 1
            if steps[0] > MOST_STEPS:
                return False
            back = [len(line) - n for n in bars_after(one)][::-1]
            if alone and half and back != bars_after(one):
                continue
            left.subtract(one)
            for two in [()] if alone else list(cuts(mate, left)):
                if half and not alone and bars_after(two) != back:
                    continue
                left.subtract(two)
                if settle(at + 1):
                    return True
                left.update(two)
            left.update(one)
        return False
    return [] if settle(0) else ["openGrid: the lines do not cut the rows and the columns into whole entries, each line used once"
                                 + (", by bars of half-turn symmetry" if half else "")]
