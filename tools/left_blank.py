"""A page whose answers lose a letter, and go in with squares left blank, and that says neither outright (Listener 3871, a preamble with no E
in it: "subtractions (always producing an actual word) and/or additions (not substantially changing anything) occur in all solutions
going into its grid. A solitary ambiguity in placing additions wants fixing so that nothing shows what is missing").

What is added is nothing, so a blank square (`fullSquares`, `empty`). No fill can choose freely where those go (unproved):

  * every light is answered, and an answer has the letters its clue counts;
  * one letter is subtracted, the same from every answer that has it, wherever it stands, and none of it is left in the grid;
  * every light has a subtraction or an addition, as "all solutions" has it;
  * every crossing agrees, a blank square being blank in both its answers;
  * and there is no other way to space the answers in their lights so, or just one other, the ambiguity the preamble speaks of. Then the
    blanks are to show what is missing, so to draw it: they are those that stand in fewer strokes (strokes)."""
import re

import enumeration
import preamble_grants
from groups import cells, entry_id

STATED = re.compile(r"\bsubtractions?\b[^.;]*\badditions? \(not substantially changing anything\)[^.;]*\boccur in all (?:solutions|answers|entries)\b", re.I)
#: The preamble's word for the one place where the blanks may go two ways.
AMBIGUITY = re.compile(r"\b(?:solitary|single|sole|one) ambiguity\b", re.I)
#: A count printed in the clue itself: "(5, two words)".
IN_CLUE = re.compile(r"\((\d+), \w+ words\)\s*$")
#: How many steps of the search for other spacings are tried before a fill is given up as not proved.
MOST_TRIED = 5_000


def words_of(puzzle):
    """The preamble's words that say so, or None."""
    said = STATED.search(preamble_grants.stated(puzzle or {}))
    return said and said[0]


def spacings(word, n):
    """Every way to put `word` in `n` squares in order, a letter or nothing in each."""
    if not word or len(word) > n:
        return [("",) * n] if not word else []
    return [(*("",) * k, word[0], *rest) for k in range(n - len(word) + 1) for rest in spacings(word[1:], n - k - 1)]


def ways(puzzle, words):
    """The ways, three at most, to space `words` {entry id: letters} so that every crossing agrees, each {square: letter or ""}; None:
    more than MOST_TRIED steps were not enough."""
    at = {entry_id(e): cells(e) for e in puzzle["entries"]}
    found, tried = [], 0

    def narrowed(left):
        """`left` less the spacings no crossing light can agree with, over and over, or None when a light has none."""
        while True:
            may = {}
            for eid, options in left.items():
                for k, square in enumerate(at[eid]):
                    here = {way[k] for way in options}
                    may[square] = may.get(square, here) & here
            now = {eid: [way for way in options if all(ch in may[sq] for sq, ch in zip(at[eid], way))] for eid, options in left.items()}
            if not all(now.values()):
                return None
            if now == left:
                return now
            left = now

    def search(left):
        nonlocal tried
        tried += 1
        if len(found) > 2 or tried > MOST_TRIED or (left := narrowed(left)) is None:
            return
        open_ = [eid for eid, options in left.items() if len(options) > 1]
        if not open_:
            found.append({sq: ch for eid, (way,) in left.items() for sq, ch in zip(at[eid], way)})
            return
        eid = min(open_, key=lambda i: (len(left[i]), i))
        for way in left[eid]:
            search({**left, eid: [way]})
    search({eid: spacings(word, len(at[eid])) for eid, word in words.items()})
    return None if tried > MOST_TRIED else found


def strokes(blanks):
    """In how many unbroken runs, along the rows and down the columns, the squares `blanks` stand."""
    return sum((x - dx, y - dy) not in blanks for x, y in blanks for dx, dy in ((1, 0), (0, 1)))


def unproved(puzzle, laid_in, wholes):
    """Why the fill `laid_in` {entry id: what goes in each square} of the answers `wholes` {entry id: the answer, where it is not just what is
    entered} does not prove its blank squares, or None."""
    words, gone = {}, set()
    for e in puzzle["entries"]:
        eid, got = entry_id(e), laid_in.get(entry_id(e)) or []
        word = words[eid] = "".join(got)
        whole = (wholes or {}).get(eid) or word
        if len(got) != e["length"] or not word or any(len(part) > 1 for part in got):
            return f"{eid} does not fill its {e['length']} squares with a letter or nothing in each"
        clue = e.get("clue") or {}
        counts = enumeration.counts(clue.get("enumeration")) or [int(n) for n in IN_CLUE.findall(clue.get("text") or "")]
        if sum(counts) != len(whole):
            return f"{eid} is {whole}, {len(whole)} letters, and its clue counts {sum(counts) or 'none'}"
        if whole == word and all(got):
            return f"{eid} goes in with nothing subtracted and nothing added, and the preamble has one or both in all solutions"
        lost = set(whole) - set(word)
        if whole != word and (len(lost) != 1 or whole.replace(next(iter(lost)), "") != word):
            return f"{eid} is {whole} and goes in as {word}: more or less than every one of one letter is subtracted"
        gone |= lost
    if len(gone) != 1:
        return f"the letters subtracted are {', '.join(sorted(gone)) or 'none'}, and one letter is missing from the whole grid"
    if kept := [eid for eid, word in words.items() if gone & set(word)]:
        return f"{kept[0]} still has the letter that is subtracted from the others, {next(iter(gone))}"
    mine = {}
    for e in puzzle["entries"]:
        for square, part in zip(cells(e), laid_in[entry_id(e)]):
            if mine.setdefault(square, part) != part:
                return f"cell {square} takes {part or 'nothing'} and {mine[square] or 'nothing'}"
    found = ways(puzzle, words)
    if found is None:
        return f"more than {MOST_TRIED} steps did not show in how many ways the answers can be spaced"
    others = [way for way in found if way != mine]
    if len(others) > bool(AMBIGUITY.search(preamble_grants.stated(puzzle))):
        return "the answers can be spaced in more ways than the preamble says with every crossing agreeing"
    blanks = {square for square, part in mine.items() if not part}
    for way in others:
        rival = {square for square, part in way.items() if not part}
        if strokes(rival) <= strokes(blanks):
            return (f"the one ambiguity can be settled with the blank squares {sorted(rival - blanks)} in place of {sorted(blanks - rival)}, "
                    f"which draws the missing letter in no more strokes")
    return None
