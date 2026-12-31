"""A page that has the solver find one way to enter every square, clash or none (Listener 3623, "Times": "a consistent method of entry
for each square in the grid, whether or not there is an apparent conflict").

The preamble says that there is a method and not which, so the fill has to prove it. The one known is `squared`: each letter goes in as the
letter at the square of its place in the alphabet, from which 26 is taken as often as it goes (H is 8, 64, 12: L; R is 18, 324, 12: L). Its
other letters, all but M and Z, share a square with just one other, the one whose place makes 26 with theirs. So a solve's plain answers
prove it when they clash at several crossings and every one of those clashes is of such a pair, which two letters are by chance one time in
25; and then no crossing at all is left in conflict. The crossings show only which letters go in alike: that the sign of a pair is its
square is the page's own theme (its title, and unclued lights that are all squares).

A solve gives its plain answers, and this files each entry as it goes in, with the answer as its `alteration.from` (enciphered). A solved
puzzle whose entries are anything else is refused (faults). No square holds two letters, so the page grants no `fullSquares`.

Another page has some answers in two parts and trades the second ones round (book-9045: COCKBOAT, FANTAIL and FANCLUB's page enters COCKTAIL,
"the second must be inserted elsewhere, to form the second part of another solution"). There a fill gives each such entry with the answer as
its `from`, and the entry's two steps cut the second part off and put another's on (trade_steps). The parts cut off have to be the
parts put on, each as often: an entry that ends on a part no other answer gave up is refused (trade_faults)."""
from collections import Counter
import re

import preamble_grants
from groups import cells, entry_id

#: "a consistent method of entry for each square in the grid, whether or not there is an apparent conflict".
STATED = re.compile(r"\bconsistent (?:method|way|system) of (?:entry|entering)\b[^.;]{0,30}\b(?:each|every|all) (?:squares?|cells?)\b[^.;]{0,30}?"
                    r"\bwhether or not there (?:is|are|seems? to be|appears? to be) (?:an? |any )?(?:apparent )?(?:conflict|clash)", re.I)

#: How many crossings of a plain fill have to clash, each as the method has it, before they prove it: at log2 25 bits each, more than the
#: 20 bits a fill's own choices must be outweighed by (open_grid.SURE), and in lights of both directions that no one answer accounts for.
PROVED = 6

#: "the second must be inserted elsewhere, to form the second part of another solution".
TRADED = re.compile(r"\bin two parts\b[^.]{0,120}\bthe second must be (?:inserted|entered|placed) elsewhere, to form the second part of another (?:solution|answer)\b", re.I)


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
    """What is wrong with the entries of a solved page of either kind: one not entered by the method, or answers that do not prove it."""
    if traded(puzzle):
        return trade_faults(puzzle)
    if not stated(puzzle) or not all(e.get("solution") for e in puzzle["entries"]):
        return []
    plain = {entry_id(e): (e.get("alteration") or {}).get("from") or e["solution"] for e in puzzle["entries"]}
    out = [f"{entry_id(e)}: {plain[entry_id(e)]} is entered {e['solution']}, and by the page's one method of entry it goes in as "
           f"{squared(plain[entry_id(e)])}" for e in puzzle["entries"] if squared(plain[entry_id(e)]) != e["solution"]]
    return out or ([why] if (why := unproved(puzzle, plain)) else [])


def traded(puzzle):
    """Whether the preamble has the second parts of some answers trade places."""
    return bool(TRADED.search(preamble_grants.stated(puzzle or {})))


def parts(answer, entered):
    """(the first part the two words share, the second part of `answer`, that of `entered`)."""
    n = next((i for i, (a, b) in enumerate(zip(answer, entered)) if a != b), min(len(answer), len(entered)))
    return answer[:n], answer[n:], entered[n:]


def trade_steps(puzzle, answer, entered):
    """The two steps that enter `answer` with another's second part (COCKBOAT, COCK, COCKTAIL), or None."""
    first, old, new = parts(answer, entered)
    return [{"op": "deletion", "gives": first}, {"op": "insertion"}] if traded(puzzle) and first and old and new else None


def trade_faults(puzzle):
    """What is wrong with the traded second parts of a solved page: a step that is no trade, or parts put on that are not those cut off."""
    altered = {entry_id(e): (e["alteration"].get("from") or "", e["solution"]) for e in puzzle["entries"] if e.get("alteration") and e.get("solution")}
    if not all(e.get("solution") for e in puzzle["entries"]):
        return []
    out = [f"{eid}: {entered} is not the first part of {answer} and the second part of another answer"
           for eid, (answer, entered) in altered.items() if not trade_steps(puzzle, answer, entered)]
    starred = {entry_id(e) for e in puzzle["entries"] if ((e.get("clue") or {}).get("text") or "").startswith("*")}
    if starred and starred != set(altered):
        out.append(f"the clues marked * are those of the answers in two parts, and {sorted(starred ^ set(altered))} are one and not the other")
    cut, put = (Counter(parts(*pair)[n] for pair in altered.values()) for n in (1, 2))
    if not altered or cut != put:
        out.append(f"the second parts cut off, {sorted((cut - put).elements())}, are not the ones put on, {sorted((put - cut).elements())}: "
                   f"the preamble has them trade places")
    return out
