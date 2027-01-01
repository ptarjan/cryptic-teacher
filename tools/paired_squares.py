"""Pages of full squares (tools/full_squares.py) whose two answers do not put the same letters in a square, by a rule the preamble states:

  * TRIANGLES: "letters clued once belong to the upper triangle of each square and those clued twice ... to the lower" (Listeners 2112,
    2208). One answer has two letters in a square that two answers cross, and the other has one of those two.
  * FLEXIBLE: "two consecutive letters must occupy the same square. Where these check with similar 'pairs' in other lights their order is
    flexible" (Listener 2353). Both have the same letters there, one or two, in either order, and every answer has such a pair.
  * EITHER_ORDER: "Where a square with two letters is cross-checked, the two letters may be used ... in either order" (Listener 2320), on a
    page that lays each answer's halves one over the other (full_squares.HALVED) and may print more of its squares (halved_unproved).

On the first two no count or stroke says where an answer is cut, so the crossings have to: unproved() shows that the answers can be cut in no
other way at all. The fill then chose none of the squares.
"""
import re
from collections import Counter

import enumeration
import preamble_grants
from groups import cells, entry_id
from unclued_counts import COUNT, NUMBER_WORDS

TRIANGLES = re.compile(r"\bletters clued once belong to the (?:upper|lower) triangle of each square and those clued twice (?:belong )?to the "
                       r"(?:upper|lower)\b", re.I)
FLEXIBLE = re.compile(r"\b(?:all|each|every) (?:lights?|answers?|entry|entries) contains? at least one instance where two consecutive letters must occupy "
                      r"the same square\. Where these check with similar \W?pairs\W? in other lights,? their order is flexible\b", re.I)
EITHER_ORDER = re.compile(r"\bwhere a square with two letters is cross-checked, the two letters may be used\b[^.]{0,50}\bin either order\b", re.I)

#: "Thirteen of the squares contain two letters each": how many are full.
TWO_EACH = re.compile(rf"\b{COUNT} (?:of the )?squares (?:contain|hold) two letters each\b", re.I)
#: "these twenty-six letters are the block-letters in the above examples": which letters they hold, each as often.
BLOCK_LETTERS = re.compile(r"\bthese [\w-]+ letters are the (?:block|capital)[- ]letters in the above examples\b", re.I)
_BLOCKS = re.compile(r"[A-Z]+(?:/[A-Z]+)+|\b[A-Z]{2,}\b")
#: "Five of the answers are reversed": turned about before they are halved.
TURNED = re.compile(rf"\b{COUNT} of the answers are reversed\b", re.I)


def _number(said):
    return said and (int(said[1]) if said[1].isdigit() else NUMBER_WORDS.get(said[1].lower()))


def count(puzzle):
    """How many squares hold two letters, as the preamble says (TWO_EACH), or None."""
    return _number(TWO_EACH.search(preamble_grants.stated(puzzle)))


def turned(puzzle):
    """How many answers the preamble has go in backwards (TURNED), or None."""
    return _number(TURNED.search(preamble_grants.stated(puzzle)))


def _one_of_two(a, b):
    return len(a) + len(b) == 3 and min(a, b, key=len) in max(a, b, key=len)


def _either_order(a, b):
    return sorted(a) == sorted(b)


def rule(puzzle):
    """Whether two answers may put `a` and `b` in the square they share, as a function, on a page of TRIANGLES or FLEXIBLE; else None."""
    said = preamble_grants.stated(puzzle)
    return _one_of_two if TRIANGLES.search(said) else _either_order if FLEXIBLE.search(said) else None


def _cuts(word, n):
    """Every way to put `word` in `n` squares in order, one letter or two in each."""
    if not n <= len(word) <= 2 * n:
        return []
    return [[word[:k], *rest] for k in (1, 2)[:len(word)] for rest in _cuts(word[k:], n - 1)] if n else [[]]


def unproved(puzzle, laid_in):
    """Why the squares of a page with a rule() are not proved by `laid_in` ({entry id: its letters a square}), or None. Every answer has as
    many letters as the page prints for it, no square breaks the rule, and cutting each answer as its crossings allow, over and over, leaves
    one way for every one of them: so there is no other."""
    agree, printed = rule(puzzle), preamble_grants.by_counts(puzzle)
    at, ways = {}, {}
    for e in puzzle["entries"]:
        eid, got = entry_id(e), laid_in[entry_id(e)]
        size = len("".join(got))
        said = printed.get(eid) or (0 if e.get("group") else sum(enumeration.counts((e.get("clue") or {}).get("enumeration"))))
        if not said:
            return f"{eid} prints no letter count of its own, which says whether its answer is cut"
        if size != said:
            return f"{eid} has {size} letters, and its clue counts {said}"
        if agree is _either_order and all(len(p) == 1 for p in got):
            return f"{eid} has no two letters in a square, and the preamble gives every light a pair"
        ways[eid] = _cuts("".join(got), e["length"])
        for i, c in enumerate(cells(e)):
            at.setdefault(c, []).append((eid, i))
    for c, here in sorted(at.items()):
        parts = [laid_in[eid][i] for eid, i in here]
        if len(here) > 2 or len(here) == 1 and agree is _one_of_two:
            return f"cell {c} is not where two answers cross"
        if max(map(len, parts)) > 2 or len(here) == 2 and not agree(*parts):
            return f"cell {c} takes {' and '.join(parts)}, which the preamble's rule does not allow"
    pairs = [(a, b) for here in at.values() if len(here) == 2 for a, b in (here, here[::-1])]
    while True:
        before = sum(map(len, ways.values()))
        for (eid, i), (other, j) in pairs:
            there = {way[j] for way in ways[other]}
            ways[eid] = [way for way in ways[eid] if any(agree(way[i], part) for part in there)]
        if sum(map(len, ways.values())) == before:
            break
    loose = sorted(eid for eid, left in ways.items() if left != [laid_in[eid]])
    return f"the crossings let {', '.join(loose)} be cut in more ways than one" if loose else None


def turns_away(puzzle, eid, letters, held):
    """Whether another word for the light `eid`, `letters` ({square: its letter}), breaks the page's rule() with an answer that crosses it in
    `held` ({square: {entry id: its letters there}})."""
    agree = rule(puzzle)
    return bool(agree) and any(not agree(letter, part) for c, letter in letters.items()
                               for other, part in held.get(c, {}).items() if other != eid)


def halved_unproved(puzzle, held, squares):
    """Why the full `squares` of a halved page are not those its preamble prints more of, or None: as many as it says (TWO_EACH), and
    their letters are the capitals of its examples, each as often (BLOCK_LETTERS). `held`: {square: {entry id: its letters there}}."""
    said = preamble_grants.stated(puzzle)
    if (want := count(puzzle)) is not None and want != len(squares):
        return f"the fill makes {len(squares)}, and the preamble says {want}"
    if not (blocks := BLOCK_LETTERS.search(said)):
        return None
    want = Counter("".join(re.sub("[^A-Z]", "", run) for run in _BLOCKS.findall(said[:blocks.start()])))
    got = Counter("".join(next(iter(held[c].values())) for c in squares))
    return None if got == want else (f"the full squares hold {''.join(sorted((got - want).elements())) or 'nothing'} that the preamble's examples do not, "
                                     f"and lack {''.join(sorted((want - got).elements())) or 'nothing'}")
