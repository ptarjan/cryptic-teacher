"""Repairs to a book leaf's text that the page itself settles.

A book has one reading, its scan's text layer, with no second reader to vote a
slip away (tools/ocr_clues.py reconcile). What is repaired here is only what
has one answer; anything with two is left as read, and every check downstream
(ocr_clues.unfit, grid_verdict.screen_spec) judges the result as it judges any
other clue, so a repair can free a puzzle but never excuses one.

  linked_label      "8, 27ac Mix night-drugs, please": a linked clue whose
                    label names the direction of each further light
  joined_counts     "(3333)" for "(3,3,3,3)": a count whose commas were lost
  mended            "found ona ship", "a litde way", "a ~ shabby fellow"
"""
import re

import clue_text
import clues_only
import ocr_clues

# ---------------------------------------------------------------- the label

_SIDES = {"ac": "across", "across": "across", "dn": "down", "down": "down"}
_SIDE = r"(?:across|down|ac|dn)"
LINKED_LABEL_RE = re.compile(
    rf"^(\d{{1,2}})\s*({_SIDE})?\.?((?:\s*(?:,|&|\band\b)\s*\d{{1,2}}\s*{_SIDE}?\b\.?)+)\s+(?=\S)",
    re.IGNORECASE)
_PART_RE = re.compile(rf"(\d{{1,2}})\s*({_SIDE})?", re.IGNORECASE)


def linked_label(text):
    """(number field, {number: side}, clue) for a clue under a linked label
    that names at least one further light's direction, else None. A label
    naming none ("18, 23 What ...") is the parser's own LEADING_NUMBER_RE."""
    m = LINKED_LABEL_RE.match(text)
    if not m:
        return None
    parts = [(int(n), _SIDES.get((side or "").lower())) for n, side in _PART_RE.findall(m.group(3))]
    numbers = [int(m.group(1))] + [n for n, _ in parts]
    if not any(side for _, side in parts) or len(set(numbers)) != len(numbers) or 0 in numbers:
        return None
    return ",".join(map(str, numbers)), {n: side for n, side in parts if side}, text[m.end():]


SEE_SIDE_RE = re.compile(rf"^see\s+({clue_text.SEE_NUMBER})\s*({_SIDE})\.?$", re.IGNORECASE)


def see_side(text):
    """"See 8 down" for a cross-reference printed "see 8dn" ("see lac" is
    1ac: the scan reads its 1 as an l), the form light_spec knows, else None."""
    m = SEE_SIDE_RE.match(clue_text.see_numeral(text.strip()))
    return m and f"See {clue_text.see_number(m.group(1))} {_SIDES[m.group(2).lower()]}"


# ---------------------------------------------------------------- the count

MAX_LIGHT = 15


def _breaks(digits):
    """Every way to cut a run of digits into two or more word lengths that
    fit one light."""
    out = []

    def cut(rest, parts):
        if not rest:
            if len(parts) > 1 and sum(parts) <= MAX_LIGHT:
                out.append(parts)
            return
        for k in (1, 2):
            if len(rest) >= k and rest[0] != "0" and int(rest[:k]) <= MAX_LIGHT:
                cut(rest[k:], parts + [int(rest[:k])])
    cut(digits, [])
    return out


def joined_counts(across, down):
    """Put back, in place, the commas of a count no light can have ("(3333)").

    Taken only when every other light of that list has its count, exactly one
    way to break the digits (over all such clues of the puzzle together) makes
    both lists a symmetric grid's, and so the lights opposite say what the
    length is. Returns how many were put back."""
    def lengths(clues):
        return [clue_text.count_total(c["enumeration"]) or None for c in clues]
    hit = [(clues, c) for clues in (across, down) for c in clues
           if (c["enumeration"] or "").isdigit() and int(c["enumeration"]) > MAX_LIGHT]
    if not hit or len(hit) > 2 or any(None in lengths(clues) for clues, _ in hit):
        return 0
    was = [c["enumeration"] for _, c in hit]
    fits = []

    def fill(k):
        if k == len(hit):
            if clues_only.implausible_lengths(lengths(across), lengths(down)) is None:
                fits.append([c["enumeration"] for _, c in hit])
            return
        for parts in _breaks(was[k]):
            hit[k][1]["enumeration"] = ",".join(map(str, parts))
            fill(k + 1)
    fill(0)
    for (_, c), count in zip(hit, fits[0] if len(fits) == 1 else was):
        c["enumeration"] = count
    return len(hit) if len(fits) == 1 else 0


# ---------------------------------------------------------------- the words

#: Words a book's scan closes up with the next or the last ("ina", "thatis").
SMALL = frozenset("a an and as at by for in is it of on or that the to with".split())
#: How often the corpus's clues must print the two words in a row.
PAIR_FLOOR = 5
#: How much commoner the best break must be than the next.
PAIR_RATIO = 10
#: A mark standing alone between two words is the scan's: no clue prints one.
LONE_MARK_RE = re.compile(r"(?:(?<=\s)|^)[~«»©®^_]+(?=\s|$)")
LONE_CLOSE_RE = re.compile(r"(?<=\s)\|?\)(?=\s)")
WORD_RE = re.compile(r"[A-Za-z]+")


def _parted(word):
    """`word` as the two words it closes up, one of them a SMALL one, or None."""
    low = word.lower()
    scored = []
    for k in range(1, len(low)):
        a, b = low[:k], low[k:]
        if (a in SMALL or b in SMALL) and ocr_clues.is_word(a) and ocr_clues.is_word(b):
            scored.append((ocr_clues.clue_lm()[1].get(f"{a} {b}", 0), k))
    scored.sort(reverse=True)
    if not scored or scored[0][0] < PAIR_FLOOR or (
            len(scored) > 1 and scored[0][0] < PAIR_RATIO * scored[1][0]):
        return None
    k = scored[0][1]
    return f"{word[:k]} {word[k:]}"


#: (read, printed) shapes a book's scan confuses: "aiways", "poliee",
#: "unscen", "litde", "altemative". Looser swaps are not taken: b for h makes
#: "hint" of the real word "bint", r for t makes "arches" of "(h)atches".
SHAPES = (("i", "l"), ("l", "i"), ("e", "c"), ("c", "e"), ("d", "tl"), ("m", "rn"))


def _respelt(word, opens):
    """The one known word `word` is with one of SHAPES swapped, or None. A
    capitalised word inside a clue may be a name, so only its I and l swap."""
    low = word.lower()
    if len(low) < 4 or word[1:] != low[1:]:
        return None
    found = {w for read, printed in SHAPES for m in re.finditer(read, low)
             if ocr_clues.known(w := low[:m.start()] + printed + low[m.end():])}
    if word[0].isupper() and not opens:
        found = {w for w in found if len(w) == len(low)
                 and all({a, b} == {"i", "l"} for a, b in zip(low, w) if a != b)}
    if len(found) != 1:
        return None
    new = found.pop()
    # "lrish" is Irish: a word the lexicon holds only as a name keeps its capital.
    capital = word[0].isupper() or (low[0] == "l" and new[0] == "i")
    return new[0].upper() + new[1:] if capital else new


def mended(text, enum):
    """`text` with the scan's slips put right, when that is all that keeps the
    clue from being filed; otherwise `text` as it was. A clue still holding a
    word nobody knows, or opening on a figure (a stray clue number), is damaged
    further than this reads: it stays refused."""
    if not text or not ocr_clues.unfit(text, enum):
        return text
    new = LONE_MARK_RE.sub("", text)
    if new.count(")") > new.count("("):
        new = LONE_CLOSE_RE.sub("", new, count=new.count(")") - new.count("("))
    new = re.sub(r"\s+", " ", new).strip()

    def word(m):
        w = m.group()
        around = new[max(m.start() - 1, 0):m.start()] + new[m.end():m.end() + 1]
        if len(w) < 3 or re.search(r"[-'\u2019\d/]", around) or ocr_clues.known(w):
            return w
        return _parted(w) or _respelt(w, not new[:m.start()].strip(" \"'\u201c\u2018.")) or w
    new = WORD_RE.sub(word, new)
    if (re.match(r"\W*\d", new) or ocr_clues.unfit(new, enum)
            or any(len(w) > 3 and not ocr_clues.known(w) for w in WORD_RE.findall(new))):
        return text
    return new
