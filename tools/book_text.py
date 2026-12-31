"""Repairs to a book leaf's text that the page itself settles.

A book has one reading, its scan's text layer, with no second reader to vote a
slip away (tools/ocr_clues.py reconcile). What is repaired here is only what
has one answer; anything with two is left as read, and every check downstream
(ocr_clues.unfit, grid_verdict.screen_spec) judges the result as it judges any
other clue, so a repair can free a puzzle but never excuses one.

  linked_label      "8, 27ac Mix night-drugs, please": a linked clue whose
                    label names the direction of each further light
  joined_counts     "(3333)" for "(3,3,3,3)", "(23,3)": a count whose marks were lost
  mended            "found ona ship", "a litde way", "a ~ shabby fellow"
"""
import itertools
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
    if not any(side for _, side in parts) or 0 in numbers:
        return None
    # "24, 24dn": the head's own number, once more, in the other list. Any other repeat is a slip.
    head = _SIDES.get((m.group(2) or "").lower())
    tails = [n for n, _ in parts]
    if len(set(tails)) != len(tails) or any(n == numbers[0] and (not side or side == head) for n, side in parts):
        return None
    return ",".join(map(str, numbers)), {n: side for n, side in parts if side}, text[m.end():]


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


def _mends(clue):
    """Every way to put back the marks a clue's count lost, as counts; [] for
    one that lost none. A figure over MAX_LIGHT is two or more closed up
    ("(3333)", "(23,3)", "(3-23)"); the mark put back is the one the count
    prints, where it prints one kind, else a comma. A light's words fill it, so
    a lone clue's count is MAX_LIGHT at most, and one that comes to more has a
    figure closed up though it could be a word ("(2,14)" is "(2,1,4)"); a
    linked group's is not."""
    enum = clue["enumeration"] or ""
    figures = re.findall(r"\d+", enum)
    linked = "," in (clue["number"] or "")
    closed = {f for f in figures if int(f) > MAX_LIGHT}
    if not closed and not linked and clue_text.count_total(enum) > MAX_LIGHT:
        # Only where one figure can be the closed one: of two, either is a guess.
        closed = {f for f in figures if _breaks(f)}
        closed = closed if len(closed) == 1 else set()
    if not closed:
        return []
    marks = set(re.findall(r"[,\-]", enum))
    mark = marks.pop() if len(marks) == 1 else ","
    ways = [enum]
    for figure in sorted(closed):
        ways = [re.sub(rf"(?<!\d){figure}(?!\d)", mark.join(map(str, parts)), way)
                for way in ways for parts in _breaks(figure)]
    return [w for w in ways if linked or clue_text.count_total(w) <= MAX_LIGHT]


def joined_counts(across, down):
    """Put back, in place, the marks of a count no light can have ("(3333)",
    "(4,21,3)").

    Taken only when exactly one way to break the figures (over all such clues
    of the puzzle together) makes both lists a symmetric grid's, and another
    light of the list answers each one's length: the light opposite it across,
    one of its length down. A linked group's count is over several lights, so
    it says nothing of any one's length and is put back when it breaks one way
    only. Returns how many were put back."""
    def lengths(clues):
        return [None if "," in (c["number"] or "") else clue_text.count_total(c["enumeration"]) or None
                for c in clues]

    def answered(clues, i):
        got = lengths(clues)
        if clues is across:
            return 2 * i + 1 == len(got) or got[-1 - i] == got[i]
        return got.count(got[i]) % 2 == 0
    done = 0
    hit = []
    for clues in (across, down):
        for i, c in enumerate(clues):
            ways = _mends(c)
            if ways and "," in (c["number"] or ""):
                if len(ways) == 1:
                    c["enumeration"] = ways[0]
                    c["countMended"] = True   # light_spec: its figures are ours, so no break of it is argued from
                    done += 1
            elif ways or any(int(f) > MAX_LIGHT for f in re.findall(r"\d+", c["enumeration"] or "")):
                hit.append((clues, i, c, ways))
    if not hit or len(hit) > 3:
        return done
    was = [c["enumeration"] for _, _, c, _ in hit]
    fits = []
    for picked in itertools.product(*(ways for _, _, _, ways in hit)):
        for (_, _, c, _), way in zip(hit, picked):
            c["enumeration"] = way
        if clues_only.implausible_lengths(lengths(across), lengths(down)) is None \
                and all(answered(clues, i) for clues, i, _, _ in hit):
            fits.append(picked)
    for (_, _, c, _), count in zip(hit, fits[0] if len(fits) == 1 else was):
        c["enumeration"] = count
    return done + (len(hit) if len(fits) == 1 else 0)


def lost_leader(across):
    """Put back, in place, the first number of an Across label that lost it
    ("19 Anon-U hooter (2,3,3,3,3,3,5)" is "12, 19", for another light says
    "See 12").

    Taken only for the list's one count too long for a light, on a clue printed
    with one number, where the list has one bare "See N", no clue is numbered N,
    and the two lights' lengths add up to the count: each is its opposite's, or
    they are opposite each other and halve it. Returns whether it was put back."""
    totals = [clue_text.count_total(c["enumeration"]) or None for c in across]
    long = [i for i, n in enumerate(totals) if n and n > MAX_LIGHT and "," not in (across[i]["number"] or "")]
    sees = [(i, m[1]) for i, c in enumerate(across)
            if totals[i] is None and (m := re.fullmatch(r"See (\d{1,2})\W*", (c["clue"] or "").strip()))]
    if len(long) != 1 or len(sees) != 1:
        return False
    (i,), ((j, leader),) = long, sees
    own = across[i]["number"] or ""
    numbered = {n for c in across for n in re.findall(r"\d+", c["number"] or "")}
    if not own.isdigit() or leader in numbered or int(leader) >= int(own):
        return False
    last = len(across) - 1
    if i + j == last:
        fits = totals[i] % 2 == 0 and totals[i] // 2 <= MAX_LIGHT
    else:
        facing = [totals[last - i], totals[last - j]]
        fits = all(facing) and sum(facing) == totals[i]
    if fits:
        across[i]["number"] = f"{leader},{own}"
    return fits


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
#: A mark the scan set against a word, and what the print has there: a rule's
#: speck before one ("~ground") or a caret after one is nothing; a backslash
#: or a stop closed up between two is their space ("A\\little", "found.in"); a
#: bar is the word I with its spaces lost ("Am|led").
INNER_MARKS = ((re.compile(r"(?<![\w~])[~«»©®^_]+(?=[A-Za-z])"), ""),
               (re.compile(r"[\"'’.]*\^+"), ""),
               (re.compile(r"(?<=[A-Za-z])\\+(?=[A-Za-z])"), " "),
               (re.compile(r"(?<=[a-z]{2})\.(?=[a-z]{2})"), " "),
               (re.compile(r"(?<=[A-Za-z])\|(?=[a-z])"), " I "))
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
SHAPES = (("i", "l"), ("l", "i"), ("e", "c"), ("c", "e"), ("d", "tl"), ("m", "rn"), ("v", "y"))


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
    for mark, printed in INNER_MARKS:
        new = mark.sub(printed, new)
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
