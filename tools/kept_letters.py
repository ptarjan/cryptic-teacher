"""An `openGrid` page that enters only some letters of its answers and leaves every bar to the solver (Listener 3587: "every
letter other than AEIOU must be deleted", WRATH as A).

The preamble's own words say which letters stay (stated), so what a line enters is worked out from its answer and never taken on
trust (misentered). Entered so, a line is a few letters that read almost anywhere, so reading in the grid shows little: the lines
have to fill it. In a solved puzzle they cut every row and every column into whole entries, each line used once, and by bars that
have half-turn symmetry where the preamble says so (cut_faults).

Where the setter left the rule to be found, our report beside the preamble says it (`preambleReport`, `beside`; Listener 2817, whose
theme POINTLESSNESS takes every N, E, S and W away)."""
import re
from collections import Counter
from string import ascii_uppercase

import chess_lights
import preamble_grants

#: "every letter other than AEIOU must be deleted", "all letters except vowels are omitted".
KEPT = re.compile(r"\b(?i:every|all|each)\s+(?i:letters?\s+(?:other\s+than|except(?:\s+for)?|but)\s+(?:the\s+)?)([A-Z]{2,25}|(?i:vowels))\b"
                  r"[^.;]*\b(?i:deleted|omitted|removed|dropped|left\s+out)\b")
#: The same said by the letters that go: "Every answer goes into the grid without the letters N, E, S and W".
LOST = re.compile(r"\b(?i:every|all|each)\s+(?i:answers?)\b[^.;]*\b(?i:without)\s+(?i:the|its|their)\s+(?i:letters)\s+([A-Z](?:,\s*[A-Z])*,?\s+and\s+[A-Z])\b")
#: The same said of the vowels, which the preamble may list: "From the word clued the vowels are deleted", "From the word so defined,
#: the vowels A, E, I, O, U, and Y are removed".
VOWELS = re.compile(r"\b(?i:from\s+the\s+word\s+(?:so\s+)?(?:clued|defined),?\s+the\s+vowels)(?:\s+([A-Z](?:,\s*[A-Z])*,?\s+and\s+[A-Z]),?)?"
                    r"\s+(?i:are\s+(?:all\s+)?(?:deleted|removed|omitted))\b")
#: The preamble says how the solver's bars lie: "180 degree symmetry", "symmetrical when rotated through 180°".
HALF_TURN = re.compile(r"\b180[\s-]*(?:degrees?|°)[\s-]*(?:rotational\s+)?symmetr|\bsymmetrical\s+when\s+rotated\s+through\s+180\s*(?:°|degrees\b)", re.I)
#: Squares may stand between two bars, in no entry that way: "Some squares are part of one entry only".
ONE_WAY = re.compile(r"\bsome\s+squares\s+are\s+(?:part\s+of|in)\s+one\s+entry\s+only\b", re.I)
#: Steps cut_faults takes at the most: a search that long settles nothing.
MOST_STEPS = 200_000


def stated(puzzle):
    """The letters the preamble of an `openGrid` page keeps in the grid, as a set, or None where it says no such thing."""
    said = preamble_grants.stated(puzzle) if "openGrid" in (puzzle or {}) else ""
    if m := KEPT.search(said):
        return set("AEIOU" if m[1].lower() == "vowels" else m[1])
    if m := VOWELS.search(said):
        return set(ascii_uppercase) - set(re.findall(r"\b[A-Z]\b", m[1]) if m[1] else "AEIOU")
    m = LOST.search(said)
    return set(ascii_uppercase) - set(re.findall(r"\b[A-Z]\b", m[1])) if m else None


def entered(puzzle, answer):
    """What a line answered `answer`, with no other answer behind it, puts in the grid: nothing where the preamble keeps none of its
    letters (Listener 2817's WENS, "representing zero"), else all of it."""
    kept = stated(puzzle)
    return "" if kept and not kept & set(answer) else answer


def unkept(puzzle, answer):
    """Why a line whose `answer` is given with no other behind it (`from`) cannot be: the preamble keeps some of its letters and not all."""
    kept = stated(puzzle)
    return None if not kept or not kept & set(answer) or set(answer) <= kept else misentered(puzzle, answer, answer)


def misentered(puzzle, answer, whole, line=None):
    """Why the line entered as `answer` is not the kept letters of `whole`, the answer its clue leads to, or None. `line`, its id,
    where the preamble may enter that one in reverse (chess_lights.backward)."""
    kept = stated(puzzle)
    want = "".join(ch for ch in whole if ch in kept) if kept else answer
    turned = bool(kept) and chess_lights.backward(puzzle, line)
    want = want[::-1] if turned else want
    return None if want == answer else (f"{whole} is entered as {want or 'nothing'}, by the letters the preamble keeps"
                                        f"{', in reverse' if turned else ''}, not as {answer}")


def cuts(line, left):
    """Each way to cut `line` into whole entries of `left`, {entry: how many are left}, as tuples. A square that no entry holds this
    way is its letter in small, and left[""] is how many such there may be."""
    if not line:
        yield ()
    for n in range(1, len(line) + 1):
        if left[word := line[:n]]:
            left[word] -= 1
            yield from ((word, *rest) for rest in cuts(line[n:], left))
            left[word] += 1
    if line and left[""]:
        left[""] -= 1
        yield from ((line[0].lower(), *rest) for rest in cuts(line[1:], left))
        left[""] += 1


def bars_after(words):
    """The places along a line where its cut into `words` puts a bar."""
    out = [0]
    for word in words[:-1]:
        out.append(out[-1] + len(word))
    return out[1:]


def one_way(words, is_col, k):
    """The squares (column, row) of line `k` that its cut into `words` leaves in no entry."""
    return {(k, at) if is_col else (at, k) for at, word in zip([0, *bars_after(words)], words) if word.islower()}


def cut_faults(puzzle, rows, words):
    """What is wrong with the solved page whose grid is `rows`, a string each: the entries `words` do not cut its rows and its
    columns, or not by bars the preamble's symmetry allows. Where the preamble says some squares are in one entry only, as many
    squares as the entries leave over stand alone in their row or their column, and none in both."""
    cols, said = ["".join(col) for col in zip(*rows)], preamble_grants.stated(puzzle)
    half, squares = bool(HALF_TURN.search(said)), sum(map(len, rows))
    words = [word for word in words if word]
    over = 2 * squares - sum(map(len, words))
    if over < 0 or over and not ONE_WAY.search(said):
        return [f"openGrid: the lines enter {sum(map(len, words))} letters, and the {squares} squares take one each across and down"]
    # each line with the one that a half turn puts it on, so that a wrong cut shows at once
    lines = [(run[k], k == len(run) - 1 - k, run[len(run) - 1 - k], is_col, k, len(run) - 1 - k)
             for is_col, run in enumerate((rows, cols)) for k in range((len(run) + 1) // 2)]
    left, steps, lone = Counter({**Counter(words), "": over}), [0], set()

    def used(cut):
        return ["" if word.islower() else word for word in cut]

    def settle(at):
        if at == len(lines):
            return True
        line, alone, mate, is_col, k, j = lines[at]
        for one in list(cuts(line, left)):
            steps[0] += 1
            if steps[0] > MOST_STEPS:
                return False
            back = [len(line) - n for n in bars_after(one)][::-1]
            if alone and half and back != bars_after(one) or lone & (bare := one_way(one, is_col, k)):
                continue
            left.subtract(used(one))
            lone.update(bare)
            for two in [()] if alone else list(cuts(mate, left)):
                if half and not alone and bars_after(two) != back or lone & (more := one_way(two, is_col, j)):
                    continue
                left.subtract(used(two))
                lone.update(more)
                if settle(at + 1):
                    return True
                left.update(used(two))
                lone.difference_update(more)
            left.update(used(one))
            lone.difference_update(bare)
        return False
    return [] if settle(0) else ["openGrid: the lines do not cut the rows and the columns into whole entries, each line used once"
                                 + (", by bars of half-turn symmetry" if half else "")]
