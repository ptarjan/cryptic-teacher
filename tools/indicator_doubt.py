"""Which clues leave an indicator's place in doubt.

A wordplay tree names its indicators by their words; where the clue prints those
words twice, only a stored `at` says which copy is meant, and `wordplay.locate`
otherwise takes the first free one. No structure decides the copy (measured on
clues with every `at` stored: a rule putting each indicator beside its fodder is
right as often as the first copy), but it does tell where the first copy is
suspect: `doubtful(tree, clue)` is True when a different choice of copies puts
every indicator strictly closer to its fodder. Such a clue is queued for the
annotator to name the copy (`at` is then stored); the others are left alone.
"""
import itertools

import wordplay

#: Most placements tried for one clue; a clue repeating more words is not judged.
MAX_TRIES = 4000


def _copies(clue, text, fixed):
    low = clue.lower() if len(clue.lower()) == len(clue) else clue
    want = text.lower() if low is not clue else text
    hits, h = [], low.find(want)
    while h >= 0:
        hits.append(h)
        h = low.find(want, h + (len(want) or 1))
    whole = [h for h in hits if (h == 0 or not low[h - 1].isalnum())
             and (h + len(want) == len(low) or not low[h + len(want)].isalnum())]
    return [h for h in (whole or hits) if not any(h < b and a < h + len(want) for a, b in fixed)]


def beside_cost(tree):
    """Characters between each indicator and its two nearest parts, summed."""
    def extent(n):
        spans = [(s["at"], s["at"] + len(s[k])) for s, k in wordplay._spans(n) if "at" in s]
        return (min(a for a, _ in spans), max(b for _, b in spans)) if spans else None
    total = 0
    for n in wordplay._walk(tree):
        parts = [e for e in map(extent, n.get("parts") or ()) if e]
        for ind in n.get("indicators") or ():
            if "at" in ind and parts:
                a, b = ind["at"], ind["at"] + len(ind["text"])
                total += sum(sorted(max(0, lo - b, a - hi) for lo, hi in parts)[:2])
    return total


def repeated_indicators(tree, clue, taken=()):
    """The tree's indicators whose words the clue prints at least twice as whole words
    and that the model did not place (no `pick`: `<in#1>` is a choice, a bare `<in>` a guess)."""
    return [i for n in wordplay._walk(tree) for i in n.get("indicators") or ()
            if not i.get("pick") and len(_copies(clue, i["text"], taken)) > 1]


def choice_message(tree, clue, taken=()):
    """"" when no indicator's place is in doubt; else what a run must answer, naming each copy
    of a bare repeated indicator by where it sits. Either answer passes."""
    if not doubtful(tree, clue, taken):
        return ""
    out = []
    for i in repeated_indicators(tree, clue, taken):
        copies = _copies(clue, i["text"], taken)
        where = "; ".join(f"#{k}: word {len(clue[:c].split()) + 1}, after "
                          f"'{' '.join(clue[:c].split()[-2:]) or 'the start'}'"
                          for k, c in enumerate(copies, 1))
        out.append(f"`{i['text']}` is printed {len(copies)} times ({where}): write <{i['text']}#1> "
                   f"or <{i['text']}#2>")
    return ("; ".join(out) + ": say which copy signals the operation. Either answer passes; "
            "the choice is yours, so write the number even when it is #1")


def doubtful(tree, clue, taken=()):
    """True when `tree` (every span located, `taken` the definitions' spans) has a
    repeated indicator and another choice of copies sits strictly beside its fodder
    where this one does not. Leaves the tree as it found it."""
    if not repeated_indicators(tree, clue, taken):
        return False
    movable, held = [], []    # held: words that stay where they are, so no copy can be moved onto them
    for n in wordplay._walk(tree):
        for s, k in ([(i, "text") for i in n.get("indicators") or ()]
                     + ([(n, "words")] if "words" in n else [])):
            if "at" not in s:
                return False
            copies = [] if s.get("pick") else _copies(clue, s[k], taken)    # a pick is the model's choice
            if s["at"] in copies and len(copies) > 1:
                movable.append((s, k, copies))
            else:
                held.append((s["at"], s["at"] + len(s[k])))
    # "in competition in Japan" read as hidden in [competition in Japan]: the second "in" is fodder
    movable = [(s, k, [c for c in copies if c == s["at"]
                       or not any(c < b and a < c + len(s[k]) for a, b in held)])
               for s, k, copies in movable]
    combos = 1
    for _, _, c in movable:
        combos *= len(c)
    if combos > MAX_TRIES:
        return False
    was = [s["at"] for s, _, _ in movable]
    base = beside_cost(tree)
    found = False
    if base:
        for pick in itertools.product(*(c for _, _, c in movable)):
            spans = sorted((p, p + len(s[k])) for p, (s, k, _) in zip(pick, movable))
            if any(spans[i][1] > spans[i + 1][0] for i in range(len(spans) - 1)):
                continue
            for p, (s, _, _) in zip(pick, movable):
                s["at"] = p
            if beside_cost(tree) < base:
                found = True
                break
    for p, (s, _, _) in zip(was, movable):
        s["at"] = p
    return found
