"""The printed letter count, kept out of a scanned clue's text: one rule per way it leaks in.

A clue's count has its own key, `enumeration`; the text holds the words and nothing of the count. A scan's
clue lost that in four ways (measured on the filed OCR puzzles, 12-05), each the count read or kept twice:

  standing   the count's brackets read as ones or lost, the figures left after the last word
             ("Song of joy 141" for "(4)", "Leaves 15?" for "(5)?"): clue_text.count_left, as the filers cut it,
             except where the figures stand in a bracket the words opened ("(Othello, Act 4)") or follow a
             direction word ("from 1 down 10?"): those are the clue's own numbers.
  inside     the count closed in the middle of the words, the rest after it ("hill (3.4). area."), the same
             figures as the clue's enumeration: the bracket goes, the words either side stay.
  worded     a count of words the print sets in the text ("(9, hyphenated)", "(12, 2 words)": enumeration.WORDED)
             over a bare enumeration the grid gave, the light's length, not the print's: the text's count is the
             print's, so the bare total is no second count (a Beelzebub's lists, the Mephisto's).
  glued      a count that lost its "(" and stands glued to the last word ("word7)", enumeration.glued_count).

Every function here is pure: text in, the mended text out (None when the clue holds no such count), so the
writer (fetch_puzzle.mend_left_counts), the SHAPE gate (puzzle_integrity) and the repair of filed files
(tools/mend_left_counts.py) read one rule."""
import re

import clue_text
import enumeration

#: A word that names a light: the figures after it are a cross-reference ("from 1 down 10?").
DIRECTION = re.compile(r"\b(?:across|down|ac|dn)\.?$", re.IGNORECASE)

#: A closed count of digits and the marks between them, with the clue's words after it ("hill (3.4). area."):
#: its stop kept off the rest. Not a bracket holding words ("(5 or 2,3)") and not one a second bracket follows
#: ("(10) (hyphenated)").
INSIDE = re.compile(r"\s*\(\s*(\d{1,2}(?:\s*[,.\-]\s*\d{1,2})*)\s*\)[.,;:]?\s+(?=[^\W\d_])")


def opened(words):
    """Whether `words` leave a bracket unclosed: what follows it is inside the bracket."""
    return words.count("(") > words.count(")")


def standing(text, cells, lights):
    """`text` without the figures standing after its last word as the count of `cells` misread, else None."""
    words = clue_text.count_left(text, cells, lights)
    if words is None or opened(words) or DIRECTION.search(words):
        return None
    # A count is figures and the marks between them: a possessive ("11's 11") or a sum ("1000+1+51") is the clue's.
    if re.search(r"['’+=×*/]", text[len(words):]):
        return None
    return words


def inside(text, enum):
    """`text` with the one closed count in the middle of its words that says `enum` taken out, else None: the
    words before it and the words after it are both the clue's, so they are joined."""
    want = enumeration.counts(enum)
    if not want:
        return None
    hits = [m for m in INSIDE.finditer(text or "") if enumeration.counts(m.group(1)) == want]
    if len(hits) != 1:
        return None
    m = hits[0]
    before, after = text[:m.start()].rstrip(), text[m.end():]
    if not re.search(r"[^\W\d_]", before) or opened(before):
        return None
    return f"{before} {after}"


def worded_twice(clue):
    """Whether the clue's text ends in a count of words and its `enumeration` is the bare total the same count
    says: one count, said twice, the second one the grid's."""
    said = enumeration.worded((clue or {}).get("text"))
    enum = (clue or {}).get("enumeration")
    return bool(said and enum and re.fullmatch(r"\d+", enum) and int(enum) == said[0])


def mended(text, enum, cells, lights):
    """`text` with the count left in it taken out where it stands after the words or inside them (the glued and
    bracketed ones are enumeration.left_count's, which the caller runs first), or `text` itself."""
    found = standing(text, cells, lights)
    text = text if found is None else found
    found = inside(text, enum)
    return text if found is None else found


def offsets(text, new):
    """[new offset of each old offset 0..len(text)] for `new` made from `text` by cutting one span: what points
    into the words (italics, an annotation) moves with the cut (enumeration.rewrite_entry's mapper)."""
    keep = 0
    while keep < min(len(text), len(new)) and text[keep] == new[keep]:
        keep += 1
    tail = 0
    while tail < min(len(text), len(new)) - keep and text[len(text) - 1 - tail] == new[len(new) - 1 - tail]:
        tail += 1
    return [i if i <= keep else (i - (len(text) - len(new)) if i >= len(text) - tail else keep)
            for i in range(len(text) + 1)]
