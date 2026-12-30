"""A page that has the solver find one way to enter every square, clash or none (Listener 3623, "Times": "a consistent method of entry
for each square in the grid, whether or not there is an apparent conflict").

The preamble says that there is a method and not which, so the fill has to prove it. The one known is `squared`: each letter goes in as the
letter at the square of its place in the alphabet, from which 26 is taken as often as it goes (H is 8, 64, 12: L; R is 18, 324, 12: L). Its
other letters, all but M and Z, share a square with just one other, the one whose place makes 26 with theirs. So a solve's plain answers
prove it when they clash at several crossings and every one of those clashes is of such a pair, which two letters are by chance one time in
25; and then no crossing at all is left in conflict. The crossings show only which letters go in alike: that the sign of a pair is its
square is the page's own theme (its title, and unclued lights that are all squares).

A solve gives its plain answers, and this files each entry as it goes in, with the answer as its `alteration.from` (enciphered). A solved
puzzle whose entries are anything else is refused (faults). No square holds two letters, so the page grants no `fullSquares`."""
import re

import preamble_grants
from groups import cells, entry_id

#: "a consistent method of entry for each square in the grid, whether or not there is an apparent conflict".
STATED = re.compile(r"\bconsistent (?:method|way|system) of (?:entry|entering)\b[^.;]{0,30}\b(?:each|every|all) (?:squares?|cells?)\b[^.;]{0,30}?"
                    r"\bwhether or not there (?:is|are|seems? to be|appears? to be) (?:an? |any )?(?:apparent )?(?:conflict|clash)", re.I)

#: How many crossings of a plain fill have to clash, each as the method has it, before they prove it: at log2 25 bits each, more than the
#: 20 bits a fill's own choices must be outweighed by (open_grid.SURE), and in lights of both directions that no one answer accounts for.
PROVED = 6


def stated(puzzle):
    """Whether the preamble leaves the solver to find one method of entry for every square."""
    return bool(STATED.search(preamble_grants.stated(puzzle or {})))


def squared(word):
    """`word` (A-Z) as the method enters it."""
    return "".join(chr(64 + ((ord(ch) - 64) ** 2 % 26 or 26)) for ch in word)


def mirrored(ch):
    """The letter that goes in as `ch` does: G for S, and M and Z for themselves."""
    return chr(64 + (-(ord(ch) - 64) % 26 or 26))


def unproved(puzzle, plain):
    """Why the whole answers `plain` {entry id: letters} do not prove the method, or None."""
    held = {}
    for e in puzzle["entries"]:
        word = plain.get(entry_id(e)) or ""
        if len(word) != e["length"] or not re.fullmatch("[A-Z]+", word):
            return f"{entry_id(e)} is not {e['length']} letters: the method is proved by a complete fill of the answers as they are clued"
        for at, ch in zip(cells(e), word):
            held.setdefault(at, {})[entry_id(e)] = ch
    clashes = {at: lights for at, lights in held.items() if len(set(lights.values())) > 1}
    if wrong := [(at, lights) for at, lights in sorted(clashes.items()) if len(set(map(squared, lights.values()))) > 1]:
        return "; ".join(f"cell {at}: " + ", ".join(f"{i}={ch}" for i, ch in sorted(lights.items())) for at, lights in wrong[:5]) + (
            ": the places of two letters that clash add to 26, as the squares of both are then one letter, and these do not")
    if len(clashes) < PROVED or set.intersection(*map(set, clashes.values())):
        return (f"the answers clash at {len(clashes)} crossings, too few to show how the page has its squares entered: {PROVED} or more, "
                f"in several answers, are needed")
    return None


def enciphered(puzzle, fill, held):
    """(`fill` with each plain answer as the page has it entered, and the answer as its `from`; why the fill does not prove that).
    A fill that gives a `from` says itself how its answers go in, and is judged by faults(). `held` spells an answer in bare letters."""
    given = {eid: v for eid, v in fill.items() if (v.get("answer") if isinstance(v, dict) else v)}
    if not stated(puzzle) or any(isinstance(v, dict) and v.get("from") for v in given.values()):
        return fill, []
    plain = {eid: held(v["answer"] if isinstance(v, dict) else v) for eid, v in given.items()}
    if why := unproved(puzzle, plain):
        return fill, [f"the preamble has one method of entry for every square, and the fill does not prove one: {why}"]
    return {eid: {**(v if isinstance(v, dict) else {}), "answer": squared(plain[eid]), **({"from": plain[eid]} if squared(plain[eid]) != plain[eid] else {})}
            if eid in given else v for eid, v in fill.items()}, []


def rivals(word, listed):
    """The words of `listed` that go in just as `word` does, which no crossing can tell from it."""
    return sorted({w for i, ch in enumerate(word) if (w := word[:i] + mirrored(ch) + word[i + 1:]) != word and w in listed})


def faults(puzzle):
    """What is wrong with the entries of a solved page of this kind: one not entered by the method, or answers that do not prove it."""
    if not stated(puzzle) or not all(e.get("solution") for e in puzzle["entries"]):
        return []
    plain = {entry_id(e): (e.get("alteration") or {}).get("from") or e["solution"] for e in puzzle["entries"]}
    out = [f"{entry_id(e)}: {plain[entry_id(e)]} is entered {e['solution']}, and by the page's one method of entry it goes in as "
           f"{squared(plain[entry_id(e)])}" for e in puzzle["entries"] if squared(plain[entry_id(e)]) != e["solution"]]
    return out or ([why] if (why := unproved(puzzle, plain)) else [])
