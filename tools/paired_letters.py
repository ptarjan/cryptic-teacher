"""A page whose hidden phrase of 13 letters is written above the other 13 in alphabetical order, each of which goes in as the
letter above it (Listener 3224, "Fours": A JOYFUL KNIGHT over B C D E M P Q R S V W X Z, so that KEMB goes in as KYFA).

An answer so changed has the step `substitution`. One light of each set (`clueGroups`) is then simplified by an equation of
Hamilton's, i² = j² = k² = ijk = -1: its II, JJ, KK or IJK is one square that holds -1, by the step `symbol`. No key says which
phrase it is: the answers give it, and `faults` holds a solved page to one table, to one simplified light in each set and to what
the preamble promises of the crossings: every letter of the phrase stands in two squares at least for itself in one light and for
the letter below it in the other.

The other three clues of each set are moved round, xyz to zxy, as often as the number of the simplified light's clue less 1
says (`sources`); the -1 is that light's own simplification."""
from collections import Counter, defaultdict
import re

import preamble_grants
from groups import cells, entry_id

STATED = re.compile(r"\bphrase of 13 distinct letters\b[^.]*\bto be written above the remaining 13 letters in alphabetical order\b", re.I)
SIMPLIFIED = re.compile(r"\bone light in each set undergoes a single thematic simplification\b", re.I)
MOVED = re.compile(r"\bIn each set the other three clues\b[^.]*\bcyclically permuted several times\b[^>.]*xyz[\W_]+zxy", re.I)
UNITS = ("IJK", "II", "JJ", "KK")
MINUS = "-1"


def stated(puzzle):
    return bool(STATED.search(preamble_grants.stated(puzzle or {})))


def simplified(before, after):
    """Whether `after` is `before` with one of the products that make -1 written so."""
    return any(before[:i] + MINUS + before[i + len(u):] == after for u in UNITS for i in range(len(before)) if before.startswith(u, i))


def written(entry):
    """(the answer of a solved entry, what it is once its letters are changed, whether it is then simplified)."""
    steps, answer = (entry.get("alteration") or {}).get("steps") or [], (entry.get("alteration") or {}).get("from") or entry["solution"]
    short = bool(steps) and steps[-1].get("op") == "symbol"
    return answer, steps[0].get("gives", entry["solution"]) if steps and steps[0].get("op") == "substitution" else answer, short


def table(puzzle):
    """({letter below: the letter above it}, what is wrong) as the changed answers of a solved page have it."""
    above = defaultdict(set)
    for e in puzzle["entries"]:
        answer, entered, _ = written(e)
        if len(answer) != len(entered):
            return {}, f"{entry_id(e)}: {answer} is changed letter for letter, and {entered} has another length"
        for a, b in zip(answer, entered):
            above[a].add(b)
    if two := sorted(a for a, to in above.items() if len(to) > 1):
        return {}, f"{', '.join(two)} not entered alike in every light: {', '.join('/'.join(sorted(above[a])) for a in two)}"
    pairs = {a: min(to) for a, to in above.items() if to != {a}}
    if len(pairs) != 13 or len(set(pairs.values())) != 13 or set(pairs) & set(pairs.values()):
        return {}, f"the changed letters are {len(pairs)}, over {len(set(pairs.values()))} others, and the preamble has 13 pairs"
    return pairs, None


def faults(puzzle):
    """What is wrong with a solved page of this kind."""
    if not stated(puzzle) or not puzzle.get("entries") or not all(e.get("solution") for e in puzzle["entries"]):
        return []
    pairs, why = table(puzzle)
    if why:
        return [why]
    out, held = [], defaultdict(list)
    for e in puzzle["entries"]:
        answer, entered, short = written(e)
        if short != (MINUS in e["solution"]):
            out.append(f"{entry_id(e)}: {e['solution']} is not what its steps say")
        if short:      # the letters of a square of -1 are three or two, and no one letter's
            at = next(i for i in range(len(entered)) for u in UNITS if entered.startswith(u, i) and entered[:i] + MINUS + entered[i + len(u):] == e["solution"])
            answer = [*answer[:at], None, *answer[len(answer) - (len(e["solution"]) - at - len(MINUS)):]]
        for c, ch in zip(cells(e), answer):
            held[c].append(ch)
    apart = Counter(pairs.get(a, a) for a, b in (v for v in held.values() if len(v) == 2) if a and b and a != b)
    if few := sorted(ch for ch in pairs.values() if apart[ch] < 2):
        out.append(f"the preamble has each letter of the phrase stand for two letters in two squares at least, and {', '.join(few)} does not")
    if SIMPLIFIED.search(preamble_grants.stated(puzzle)):
        lights = {entry_id(e) for e in puzzle["entries"] if MINUS in e["solution"]}
        for group in puzzle.get("clueGroups") or []:
            if len(lights & set(group["lights"])) != 1:
                out.append(f"the set of {group['lights'][0]} has {len(lights & set(group['lights']))} simplified lights, and the preamble has one")
        if once := sorted(i for i in lights for e in puzzle["entries"] if entry_id(e) == i for c in cells(e) if held[c] == [None]):
            out.append(f"{', '.join(once)}: its -1 is in no crossing, and the preamble has it in a checked square")
    return out + [f"{lid}: its clue is printed at {want or 'its own number'}, by the number of the simplified light of its set"
                  for lid, want in sources(puzzle).items() if source(puzzle, lid) != want]


def source(puzzle, lid):
    return next(e.get("wordplaySource") for e in puzzle["entries"] if entry_id(e) == lid)


def sources(puzzle):
    """{entry id: the light whose number its clue is printed at, None for its own} for a solved page that moves its clues round."""
    if not MOVED.search(preamble_grants.stated(puzzle)):
        return {}
    ids, out = {entry_id(e): e for e in puzzle["entries"]}, {}
    for group in puzzle.get("clueGroups") or []:
        rest = [i for i in group["lights"] if MINUS not in ids[i]["solution"]]
        key = next((i for i in group["lights"] if i not in rest), None)
        if key is None or len(rest) != 3:
            continue
        turns = (ids[key]["number"] - 1) % 3
        out[key] = None
        out.update({lid: rest[(n + turns) % 3] if turns else None for n, lid in enumerate(rest)})
    return out
