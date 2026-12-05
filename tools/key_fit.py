#!/usr/bin/env python3
"""Whether an answer key belongs to the puzzle it is filed under, judged by its clues against the clues of the
puzzles printed nearby in the same series.

A key read off a scan (a solution grid printed in a later issue) is matched to its puzzle by the issue it sits in
and by the grid's blocks. When setters reuse a grid, the blocks fit more than one puzzle: tls-125 held the key of
tls-128 (BRONXCHEER, XANTHOMELANOUS, OSTRACISE, BRETHARTE under "Christiana's companion let Mad Hatter rage",
GREATHEART), the caption under the grid unread and the grid the same shape; times-1162 holds another puzzle's
ATONE, GASPARD, OPPIDAN under "In thy -- be all my sins remembered" (ORISONS).

A clue can prove its answer by its own letters: the answer hidden across the clue's words (forwards or
backwards), or the letters of a run of the clue's words exactly (a full anagram). Neither is
common by chance at five letters or more. `proves` says so for one clue and answer. `fits` counts, over the lights
two puzzles share (same number, direction and length), how many answers of one key the other's clues prove.
`belongs_to` judges by comparison, not by a count alone: the neighbour whose clues prove more of this key than
this puzzle's own do, and more than any other neighbour's.

Pure functions over dicts: no file is read here (clue_answer_fit.neighbour_loader finds the neighbours).
"""
import re

MIN_LETTERS = 5     # a hidden word or anagram of fewer letters is too often chance
MAX_RUN = 6         # a full anagram's fodder: up to this many consecutive words
NEIGHBOUR_SPAN = 6  # numbers either side in the series (a solution is printed up to 4-5 issues on)


def letters(text):
    return re.sub(r"[^a-z]", "", (text or "").lower())


def clue_words(text):
    """The clue's words as lowercase letter runs, the closing enumeration "(5,4)" cut off."""
    text = re.sub(r"\(\s*[\d,.\-\s;&a-z]*\)\s*$", "", text or "")
    return [w for w in (letters(w) for w in re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)*", text)) if w]


def hidden_in(words, answer):
    """The answer's letters run across two or more of `words` (a span inside one word is a chance
    resemblance), read forwards or backwards."""
    flat = "".join(words)
    ends, at = [], 0
    for w in words:
        ends.append((at, at + len(w)))
        at += len(w)
    for want in (answer, answer[::-1]):
        k = flat.find(want)
        while k != -1:
            end = k + len(want)
            touched = sum(1 for a, b in ends if a < end and b > k)
            if touched >= 2:
                return True
            k = flat.find(want, k + 1)
    return False


def anagram_of(words, answer):
    """A run of up to MAX_RUN consecutive words whose letters are the answer's, not in its order."""
    want = sorted(answer)
    for i in range(len(words)):
        run = ""
        for w in words[i:i + MAX_RUN]:
            run += w
            if len(run) > len(answer):
                break
            if len(run) == len(answer):
                if run != answer and sorted(run) == want:
                    return True
                break
    return False


def proves(text, answer):
    """True when the clue's own letters show this answer (hidden or a full anagram); False when they do
    not; None when the answer is too short to say."""
    a = letters(answer)
    if len(a) < MIN_LETTERS:
        return None
    words = clue_words(text)
    return hidden_in(words, a) or anagram_of(words, a)


def slots(entries):
    """{(number, direction, length): (clue text, answer)} of each light with both a clue and an answer;
    `entries` are puzzle entries (dicts with number, direction, length, clue{text}, solution)."""
    out = {}
    for e in entries or []:
        c = e.get("clue")
        text = c.get("text") if isinstance(c, dict) else c
        if text and e.get("solution"):
            out[(e.get("number"), e.get("direction"), e.get("length") or len(letters(e["solution"])))] = (text, e["solution"])
    return out


def clues_of(entries):
    """{(number, direction, length): clue text} of every clued light, answered or not."""
    out = {}
    for e in entries or []:
        c = e.get("clue")
        text = c.get("text") if isinstance(c, dict) else c
        if text:
            out[(e.get("number"), e.get("direction"), e.get("length") or len(letters(e.get("solution") or "")))] = text
    return out


def fits(key, clues):
    """(proved, compared): of the answers of `key` ({slot: answer}) whose light `clues` ({slot: text}) also
    has, how many that clue proves, and how many were testable (five letters or more)."""
    proved = compared = 0
    for slot, answer in key.items():
        text = clues.get(slot)
        if not text:
            continue
        got = proves(text, answer)
        if got is None:
            continue
        compared += 1
        proved += bool(got)
    return proved, compared


def belongs_to(entries, neighbours):
    """The neighbour whose clues fit this puzzle's key better than its own do, as
    (id, theirs, own, compared), or None.

    `entries`: the puzzle's entries; `neighbours`: {id: entries} of the puzzles printed nearby in its
    series. The key is the puzzle's answers. A neighbour is named only when its clues prove more of the
    key than the puzzle's own clues do and more than any other neighbour's, and at least two answers: one
    proof beside none is a coincidence often enough that it is no reason to move a key."""
    key = {s: a for s, (_, a) in slots(entries).items()}
    if not key:
        return None
    own = fits(key, clues_of(entries))[0]
    scored = []
    for nid, theirs in neighbours.items():
        proved, compared = fits(key, clues_of(theirs))
        scored.append((proved, nid, compared))
    scored.sort(reverse=True)
    if not scored:
        return None
    best = scored[0]
    runner = scored[1][0] if len(scored) > 1 else 0
    if best[0] >= 2 and best[0] > 2 * own and best[0] > runner:
        return best[1], best[0], own, best[2]
    return None


def judge(entries, candidates, require_proof=False):
    """(ok, why) for the key held in `entries` against `candidates` ({id: entries}: the other puzzles it
    could be, e.g. the numbers whose solution one issue may print, each with the same grid).

    Not ok when a candidate is named by belongs_to; and, with `require_proof` and a candidate, when neither the puzzle's own
    clues nor any candidate's prove a single answer of it (nothing says whose key it is)."""
    got = belongs_to(entries, candidates)
    if got:
        return False, f"its answers belong to {got[0]}: {got[1]} of them are proved by that puzzle's clues, {got[2]} by its own"
    if require_proof and candidates:
        key = {s: a for s, (_, a) in slots(entries).items()}
        if key and not fits(key, clues_of(entries))[0] and not any(fits(key, clues_of(c))[0] for c in candidates.values()):
            return False, "no clue of this puzzle or of the candidates proves any answer of the key"
    return True, None
