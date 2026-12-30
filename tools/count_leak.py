"""The printed letter count, kept out of a scanned clue's text: one rule per way it leaks in.

A clue's count has its own key, `enumeration`; the text holds the words and nothing of the count. A scan's
clue lost that in four ways (measured on the filed OCR puzzles, 12-05), each the count read or kept twice:

  standing   the count's brackets lost, its figures left after the last word ("Song of joy 4"), cut only where
             they ARE the enumeration (the same figures and marks, or the light's length when it has none).
             A lone figure that is another light's number, one after a direction word and one in a bracket
             the words opened are the clue's own cross-references and stay.
  inside     the count closed in the middle of the words, the rest after it ("hill (3.4). area."), the same
             figures as the clue's enumeration: the bracket goes, the words either side stay.
  worded     a count of words the print sets in the text ("(9, hyphenated)", "(12, 2 words)": enumeration.WORDED)
             over a bare enumeration the grid gave, the light's length, not the print's: the text's count is the
             print's, so the bare total is no second count (a Beelzebub's lists, the Mephisto's).
  glued      a count that lost its "(" and stands glued to the last word ("word7)", enumeration.glued_count).

Every function here is pure: text in, the mended text out (None when the clue holds no such count), so the
writer (source_rows.mend_left_counts) and the SHAPE gate (puzzle_integrity) read one rule."""
import re

import enumeration

#: A word that names a light: the figures after it are a cross-reference ("from 1 down 10?").
DIRECTION = re.compile(r"\b(?:across|down|ac|dn)\.?$", re.IGNORECASE)

#: A closed count of digits and the marks between them, with the clue's words after it ("hill (3.4). area."):
#: its stop kept off the rest. Not a bracket holding words ("(5 or 2,3)") and not one a second bracket follows
#: ("(10) (hyphenated)").
#: Nor one the clue goes on from to its light ("not enough for a sorceress (4) as 16", Listener 831): a first answer's.
INSIDE = re.compile(r"\s*\(\s*(\d{1,2}(?:\s*[,.\-]\s*\d{1,2})*)\s*\)[.,;:]?\s+(?=[^\W\d_])(?!as\s+\d{1,2}$)")


def opened(words):
    """Whether `words` leave a bracket unclosed: what follows it is inside the bracket."""
    return words.count("(") > words.count(")")


#: Figures after the last word as the print sets a count: digits and the marks between them, a bracket either side
#: or neither, and the specks a scan leaves after it (">", "…").
STANDING = re.compile(r"\s+[(\[]?\s*(\d{1,2}(?:\s*[,.\-]\s*\d{1,2})*)\s*[)\]]?[>\u2026\s]*$")


def marks(figures):
    """The marks between a count's figures, a stop read as the comma it is."""
    return re.sub(r"[^,.\-]", "", figures).replace(".", ",")


def standing(text, enum, cells, lights):
    """`text` without the figures standing after its last word when they ARE the clue's count: the same figures
    and marks as its `enumeration`, or the light's length (`cells`) when it has none. A lone figure that is
    another light's number is a cross-reference ("Local 8", "Minus 9"), whatever the count says, and so is any
    figure after a direction word or inside a bracket the words opened."""
    m = STANDING.search(text or "")
    if not m:
        return None
    words = text[:m.start()].rstrip()
    if not re.search(r"[^\W\d_]", words) or opened(words) or DIRECTION.search(words):
        return None
    figures = enumeration.counts(m.group(1))
    want = enumeration.counts(enum) if enum else ([cells] if cells else [])
    if figures != want or (enum and marks(m.group(1)) != marks(enum)):
        return None
    if len(figures) == 1 and figures[0] in lights:
        return None
    return words


def inside(text, enum, printed=()):
    """`text` with the one closed count in the middle of its words that says `enum` taken out, else None: the
    words before it and the words after it are both the clue's, so they are joined. None too where `printed` holds the
    count's tokens."""
    want = enumeration.counts(enum)
    if not want:
        return None
    hits = [m for m in INSIDE.finditer(text or "") if enumeration.counts(m.group(1)) == want]
    if len(hits) != 1 or set(hits[0].group().split()) <= set(printed):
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


def mended(text, enum, cells, lights, printed=()):
    """`text` with the count left in it taken out where it stands after the words or inside them (the glued and
    bracketed ones are enumeration.left_count's, which the caller runs first), or `text` itself. A count
    inside the words that `printed` (the clue's asPrinted) keeps is the print's own, "Little girl (10), outwardly brash"
    (indysunday-298)."""
    found = standing(text, enum, cells, lights)
    text = text if found is None else found
    found = inside(text, enum, printed)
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


def offsets_cuts(text, new):
    """[new offset of each old offset 0..len(text)] for `new` made from `text` by cutting any number of spans (and
    mending a word where they met): offsets() when one span explains it, else each span mapped on its own, so what
    stands after a cut moves by the length of every cut before it, and what stood inside a cut moves to where it was."""
    keep = 0
    while keep < min(len(text), len(new)) and text[keep] == new[keep]:
        keep += 1
    tail = 0
    while tail < min(len(text), len(new)) - keep and text[len(text) - 1 - tail] == new[len(new) - 1 - tail]:
        tail += 1
    if new == text[:keep] + text[len(text) - tail:] and tail <= len(new) - keep:
        return offsets(text, new)
    import difflib
    at = [0] * (len(text) + 1)
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, text, new, autojunk=False).get_opcodes():
        for i in range(i1, i2 + 1):
            at[i] = j1 + (i - i1) if op == "equal" else j1
        if op != "equal":
            at[i2] = j2
    at[len(text)] = len(new)
    return at

