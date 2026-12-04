"""The setter's preamble off a Gale Listener page's words.

A Listener puzzle prints the setter's instructions (the preamble) between the
title and the lists of clues, after the competition's notice ("Prizes (for the
first three correct solutions opened) ... The Editor's decision is final."),
in the column the ACROSS list starts in, or across the page over both lists.
preamble() finds those lines in each reader's words (the rows above the ACROSS
heading, in its column, after the notice's last line) and files the text only
where the readings agree word for word (vote): each word must stand in at least
two of the page's readings, else the page has no preamble filed (a wrong
preamble is worse than none). A page whose notice is the last text over the
lists has none printed, which is no failure.

The functions are pure (words in, text out); tools/gale_listener.py's read_page
calls preamble() on the words it voted the clues on. Where the two engines differ,
a third reader (the VLM, vlm_third: its asks spooled for the queue's drainer, never
asked while the desktop is busy) breaks the tie, two of three agreeing word for word.
"""
import re
import statistics
from difflib import SequenceMatcher

import ocr_clues
import quotes

#: The notice's first row ("Prizes (for the first three ...", "Prize: Book token") ...
NOTICE_START = re.compile(r"^\W*Pr[il1]z?[ez]s?\b", re.IGNORECASE)
#: ... and its last: "The Editor's decision is final." else the closing date's row ("Closing date: First post
#: on Thursday, November 3").
NOTICE_END = re.compile(r"decision\s+is\s+final|decision\s+final", re.IGNORECASE)
NOTICE_DATE = re.compile(r"closing\s*date\b", re.IGNORECASE)
#: The words of the closing date that run on into a row of their own ("post on Friday, November 3").
NOTICE_TAIL = re.compile(r"^\W*(?:first\s+)?post\s+on\b|^\W*on\W*$|^\W*on\s+\w+day\b|^\W*(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day\b|^\W*\w+day,?\s+\w+\s+\d+", re.IGNORECASE)
#: The lists' heading "CLUES" alone on a row (the 1930s pages print the preamble under it, with no notice).
HEADING = re.compile(r"^\W*CLUES\W*$")
#: The title row ("Crossword No. 522. By Sirius", "Crossword 2,946") or the setter's alone ("by Amicus") the preamble stands
#: under when the page prints no notice over it, and the words of the notice's own rows that are not.
TITLE = re.compile(r"Crossword\W+(?:No\W+)?\d|^\W*by\s+[A-Z]\w+(?:\s+\w+){0,2}\W*$|^\W*No\W+[\d,]{3,6}\b")
NOT_TITLE = re.compile(r"marked|corner|envelope|Editor|solutions?\s+of|Report|Solution", re.IGNORECASE)
#: The preamble's first row stands within this many row heights under the notice.
NOTICE_GAP = 3
#: A row this many times taller than the stack's median is the title's, and a gap this many row heights ends the
#: stack (the grid, an advertisement, another article).
TITLE_TALL = 1.5
STACK_GAP = 4.0
#: A word box under this share of the page's usual height, of two letters or fewer, is a speck.
SPECK = 0.5
#: The shortest preamble (words) and the words a preamble never holds (the notice's, the rules').
MIN_WORDS = 3
NOT_PREAMBLE = re.compile(r"\b(?:closing\s*date|book\s+tokens?|Editor|marked\s+.?Crossword)\b", re.IGNORECASE)
#: What a preamble opens on (a capital, a figure, a bracket or a quote): a text that opens on a lower-case word
#: lost its first lines (it runs on from another column).
OPENED = re.compile(r"^[A-Z0-9(\[\u2018\u201c'\"]")
#: A word with a capital after a lower-case letter ("develOped"): a misread, or a printer's trick no reader can vouch for.
CAPITAL_INSIDE = re.compile(r"\b\w*[a-z][A-Z]\w*")
#: A comma before a capitalised function word ("WF, For two letters"): a stop read as a comma, which no reader can vouch for.
COMMA_CAPITAL = re.compile(r",\s+(?:For|The|This|These|Each|All|A|An|It|If|When|Thus|There|They|In|On|But|And|Solvers)\b(?!\s+[A-Z]{2,}\b)")
#: What a finished sentence ends on.
#: A hyphen or an equals sign with a space on one side only ("SPECTRE- PECTR", "rasher= faster"): a printed dash or a spaced sign
#: the readers made something else of, which no reading can vouch for. And a stop between a word and a lower-case one
#: ("animal. each"): a comma read as a stop.
HANGING = re.compile(r"\w-\s+\w|\w\s+-\w|\w=\s|\s=\w|\b[a-z]{4,}\. [a-z]")
ENDED = re.compile(r"[.!?:)\"'’”]$")


def tokens(words):
    """[(centre x, y0, y1, word)] each word of `words` ((x0, y0, x1, y1, text), a reader's words or line boxes) with
    where it stands: a line box's words share its width by their letters, which is as close as a box that holds a
    whole line can say."""
    out = []
    for x0, y0, x1, y1, text in words:
        ws = text.split()
        total = sum(len(w) + 1 for w in ws)
        at = 0
        for w in ws:
            out.append((x0 + (x1 - x0) * (at + len(w) / 2) / total, y0, y1, w))
            at += len(w) + 1
    return out


def columns_of(lists):
    """(x0, x1) of the lists' columns a preamble stands over, and the ACROSS heading: the column the ACROSS list runs
    down under its heading (`lists`: gale_listener.list_heads and page_columns), both lists' when their headings
    are level (a preamble set across the page over both); None without lists."""
    if not lists:
        return None
    (across, down), (a_lines, d_lines) = lists
    column = column_of(a_lines, across)
    if column is None:
        return None
    if abs(down[1] - across[1]) <= (across[3] - across[1]) and (other := column_of(d_lines, down)):
        column = (min(column[0], other[0]), max(column[1], other[1]))
    return column, across


def column_of(lines, head):
    """(x0, x1) of the column a list (`lines`, (y0, y1, x0, x1, text) as gale_listener.page_columns gives them) runs
    down under its heading `head`, from its first lines; None without any."""
    below = sorted((ln for ln in lines if ln[0] >= head[3] - 5), key=lambda ln: ln[0])[:8]
    if not below:
        return None
    left = below[0][2]
    same = [ln for ln in below if abs(ln[2] - left) <= 60] or below[:1]
    return min(ln[2] for ln in same), max(ln[3] for ln in same)


def build_rows(kept, marks=()):
    """[(y0, y1, text)] rows of tokens (tokens()' shape), top to bottom, each row's words left to right; `marks`
    (tokens with no letter or figure) join the word before them in the row they stand in."""
    rows = []
    for t in sorted(kept, key=lambda t: (t[1] + t[2]) / 2):
        mid = (t[1] + t[2]) / 2
        if rows and abs(mid - statistics.mean(rows[-1]["mids"])) <= 0.5 * statistics.median(rows[-1]["heights"]):
            rows[-1]["words"].append(t)
            rows[-1]["mids"].append(mid)
            rows[-1]["heights"].append(t[2] - t[1])
        else:
            rows.append({"words": [t], "mids": [mid], "heights": [t[2] - t[1]]})
    for m in marks:
        near = [r for r in rows if abs((m[1] + m[2]) / 2 - statistics.mean(r["mids"])) <= statistics.median(r["heights"])]
        if near:
            min(near, key=lambda r: abs((m[1] + m[2]) / 2 - statistics.mean(r["mids"])))["words"].append(m)
    out = []
    for r in rows:
        mid, h = statistics.mean(r["mids"]), statistics.median(r["heights"])
        text = ""
        for t in sorted(r["words"]):
            text += t[3] if text and not any(c.isalnum() for c in t[3]) else (" " if text else "") + t[3]
        out.append((mid - h / 2, mid + h / 2, text))
    return out


def above(words, across, columns=None):
    """The tokens of `words` over the ACROSS heading, in the columns (x0, x1) when given (a little to spare), as
    (words, marks): a mark a reader gives apart from its word is kept for build_rows, and a speck (a word of two
    letters or fewer under SPECK of the page's usual height) is no word."""
    heights = [t[2] - t[1] for t in tokens(words)]
    usual = statistics.median(heights) if heights else 0
    kept, marks = [], []
    for cx, y0, y1, w in tokens(words):
        spare = 0.4 * (y1 - y0)
        if columns and not columns[0] - spare <= cx <= columns[1] + spare:
            continue
        if (y0 + y1) / 2 >= across[1] + 0.3 * (across[3] - across[1]):
            continue
        if not any(c.isalnum() for c in w):
            marks.append((cx, y0, y1, w))
        elif y1 - y0 >= SPECK * usual or len(w) > 2:
            kept.append((cx, y0, y1, w))
    return kept, marks


def rows_over(words, geometry):
    """[(y0, y1, text)] the page's rows over the ACROSS heading in the columns (`geometry`: columns_of)."""
    (x0, x1), across = geometry
    return build_rows(*above(words, across, (x0, x1)))


def reach(boxes, columns, top, bottom):
    """The right edge of the text block that starts in `columns` over the rows between `top` and `bottom` (page y):
    the first channel at least a fifth of a row's height wide, free of the word boxes `boxes` of a reader whose
    boxes are single words, right of the columns' left edge; the columns' own right edge at least. Lists' clue
    lines are narrower than a preamble's rows (No 2062's run on past them), and a neighbouring column or a grid's
    cell numbers stand past a channel like that."""
    x0, x1 = columns
    inside = [b for b in boxes if top <= (b[1] + b[3]) / 2 <= bottom and b[2] > x0 and len(b[4].split()) == 1]
    if not inside:
        return x1
    h = statistics.median(b[3] - b[1] for b in inside)
    edge, spans = x0, sorted((b[0], b[2]) for b in inside)
    while True:
        more = [s for s in spans if s[0] <= edge + 0.2 * h]
        if not more or max(s[1] for s in more) <= edge:
            break
        edge = max(s[1] for s in more)
        spans = [s for s in spans if s[1] > edge]
    return max(x1, edge)


def reach_left(boxes, columns, top, bottom):
    """The left edge of the text block that runs on left of `columns` over the rows between `top` and `bottom`,
    as reach() finds the right one (a preamble set across both columns starts left of the ACROSS list's, so its
    first words stand outside it); the columns' own left edge at least when nothing runs on."""
    x0, x1 = columns
    inside = [b for b in boxes if top <= (b[1] + b[3]) / 2 <= bottom and b[0] < x1 and len(b[4].split()) == 1]
    if not inside:
        return x0
    h = statistics.median(b[3] - b[1] for b in inside)
    edge, spans = x0, sorted(((b[0], b[2]) for b in inside), key=lambda s: -s[1])
    while True:
        more = [s for s in spans if s[1] >= edge - 0.2 * h and s[0] < edge]
        if not more:
            break
        edge = min(s[0] for s in more)
        spans = [s for s in spans if s[0] < edge]
    return min(x0, edge)


def notice_bottom(words, geometry):
    """The y the competition's notice ends at on the page over the ACROSS heading, whatever column its rows stand
    in (a notice is set wider than the list's column, and a reader's rows of it cut at the column are partial):
    the foot of the lowest row with NOTICE_END, else of the lowest with the closing date (and the dates' words that
    run on under it), else of the lowest row that is the lists' CLUES heading alone, else of the lowest title or setter row (TITLE);
    None without any."""
    columns, across = geometry
    wide = build_rows(*above(words, across))
    narrow = build_rows(*above(words, across, columns))
    for found in (NOTICE_END, NOTICE_DATE, HEADING, TITLE):
        rows = narrow if found is HEADING else wide
        hits = [i for i, r in enumerate(rows) if found.search(r[2]) and (found is not TITLE or not NOT_TITLE.search(r[2]))]
        if hits:
            i = hits[-1]
            while found is NOTICE_DATE and i + 1 < len(rows) and NOTICE_TAIL.match(rows[i + 1][2]):
                i += 1
            return rows[i][1]
    return None


def stack(rows):
    """The rows of `rows` (top to bottom) that run unbroken down to the last: up from it, until a row taller than
    the others (the title) or a gap of STACK_GAP row heights."""
    if not rows:
        return []
    heights = [r[1] - r[0] for r in rows]
    pitch = statistics.median(heights)
    out = [rows[-1]]
    for r in reversed(rows[:-1]):
        if r[1] - r[0] > TITLE_TALL * pitch or out[0][0] - r[1] > STACK_GAP * pitch:
            break
        out.insert(0, r)
    return out


def joined(rows):
    """The rows' text, a word hyphenated over a row's end made whole as the print meant it
    (ocr_clues.line_end_hyphen)."""
    text = "\n".join(r[2] for r in rows)
    text = re.sub(r"([A-Za-z]+)-\n([a-z]+)", lambda m: ocr_clues.line_end_hyphen(m), text)
    return re.sub(r"\s+", " ", text).strip()


#: A row that starts within this share of the usual row height under the notice's foot, and is shorter than CUT_ROW of it,
#: is the notice's own last row cut by a crop's top edge (its descenders, read as "Gut He a tie or"), no preamble's.
CUT_NEAR = 0.5
CUT_ROW = 0.7


def uncut(rows, bottom):
    """`rows` (top to bottom) without the rows at their head that are a slice of the notice's last row: they start
    within CUT_NEAR row heights of `bottom` and stand under CUT_ROW of the usual row's height (the median)."""
    if len(rows) < 3:
        return rows
    usual = statistics.median(r[1] - r[0] for r in rows)
    while rows and rows[0][0] - bottom < CUT_NEAR * usual and rows[0][1] - rows[0][0] < CUT_ROW * usual:
        rows = rows[1:]
    return rows


def reading_of(words, geometry, bottom, wordy=False):
    """One reader's text of the preamble (a possibly empty string), None when it cannot tell: `words` its words,
    `geometry` where the page's columns are (columns_of), `bottom` where the notice ends (notice_bottom). `wordy`: a row of which under half the words are words or
    figures is a speck of the page's grain (a Tesseract read's), left out."""
    if not geometry or bottom is None:
        return None
    rows = [r for r in rows_over(words, geometry) if (r[0] + r[1]) / 2 > bottom]
    rows = uncut(rows, bottom)
    if wordy:
        rows = [r for r in rows if 2 * suspects(r[2].split()) <= len(r[2].split())]
    rows = stack(rows)
    if not rows:
        return ""
    heights = [r[1] - r[0] for r in rows]
    if rows[0][0] - bottom > NOTICE_GAP * statistics.median(heights):
        return None
    return joined([r for r in rows if not HEADING.match(r[2])])


# ------------------------------------------------------------ the vote

def key(word):
    """What two readings of a word compare on: its letters and marks, the quotes' and dashes' kinds not."""
    return quotes.compared(word).lower()


def slice_key(words):
    """What two readings of a stretch of words compare on: a reader that ran them together or spaced them
    apart still has them."""
    return "".join(key(w) for w in words)


def letters(words):
    """A stretch's letters and figures alone."""
    return re.sub(r"[\W_]", "", slice_key(words))


def suspects(stretch):
    """How many words of a stretch no reading of print can be trusted on: an alphabetic word that is no dictionary
    word, or one that mixes figures and letters ("1s", "1D"), or one with a stray symbol."""
    n = 0
    for w in stretch:
        bare = re.sub(r"[^A-Za-z]", "", w)
        if re.search(r"\d", w) and bare and not re.fullmatch(r"\W*\d[\d,.]*(?:st|nd|rd|th)?\W*", w):
            n += 1
        elif bare and not re.search(r"\d", w) and not ocr_clues.is_word(bare):
            n += 1
        elif re.search(r"[^\w\s.,;:!?'\"()\[\]\u2018\u2019\u201c\u201d\u2014\u2013&*=+/-]", w):
            n += 1
    return n


def real_words(stretch):
    """The dictionary words of a stretch, lower case."""
    return {w.lower() for t in stretch if (w := re.sub(r"[^A-Za-z]", "", t)) and len(w) > 1 and ocr_clues.is_word(w)}


def anchors(base, others):
    """[(base index, [each other's index])] of the words every reading prints alike, in order."""
    maps = []
    for other in others:
        m = {}
        for tag, i1, i2, j1, _ in SequenceMatcher(None, [key(w) for w in base], [key(w) for w in other],
                                                  autojunk=False).get_opcodes():
            if tag == "equal":
                m.update({i1 + k: j1 + k for k in range(i2 - i1)})
        maps.append(m)
    return [(i, [m[i] for m in maps]) for i in sorted(set.intersection(*(set(m) for m in maps)))] if maps else []


def mark_majority(forms):
    """The stretch of `forms` ({form: [stretch]}, readings whose letters agree but that all print their marks
    (quotes, brackets, stops) differently) whose every mark between two letters at least two of the readings print
    as it does: a reading that has them all, else None (no mark is taken on one reading's word, and no text is
    made up that no reading prints)."""
    readings = [(re.split(r"[^\W_]", form), st) for form, sts in forms.items() for st in sts]
    if len(readings) < 3:
        return None
    best = []
    for i in range(len(readings[0][0])):
        counts = {}
        for gaps, _ in readings:
            counts[gaps[i]] = counts.get(gaps[i], 0) + 1
        gap, n = max(counts.items(), key=lambda kv: kv[1])
        if n < 2:
            return None
        best.append(gap)
    return next((st for gaps, st in readings if gaps == best), None)


def stretch_vote(stretches):
    """The stretch (a word list) the readings `stretches` ((words, engine) in the preferred reader's order)
    settle on, None when they do not. The letters two engines print alike stand, in the form most readings print
    (quotes and dashes aside; the first reader's spacing); else what one engine alone prints stands only where
    its words are all in the dictionary and the other engine's are not (a misread), or where the RapidOCR
    readings agree word for word against Tesseract's blank (words it lost)."""
    groups = {}
    for st, f in stretches:
        groups.setdefault(letters(st), []).append((st, f))
    best = max(groups.values(), key=lambda g: len({f for _, f in g}))
    if len({f for _, f in best}) >= 2:
        forms = {}
        for st, f in best:
            forms.setdefault(re.sub(r"-+", "", slice_key(st)), []).append(st)
        top = max(forms.values(), key=len)
        return top[0] if len(top) >= 2 else mark_majority(forms)
    ours = {slice_key(st): st for st, f in stretches if f != TESS}
    theirs = [st for st, f in stretches if f == TESS]
    if len(ours) == 1 and sum(1 for _, f in stretches if f != TESS) >= 2 and all(not t for t in theirs):
        return next(iter(ours.values()))
    # Where the readings differ: the one reading with fewest suspect words stands, when each other reading's real
    # words are all in it (a real word that only the other print has is a word the one lost).
    distinct = {}
    for st, _ in stretches:
        distinct.setdefault(letters(st), st)
    if len(distinct) < 2:
        return None
    ranked = sorted(distinct.values(), key=suspects)
    first, rest = ranked[0], ranked[1:]
    if suspects(first) < min(suspects(r) for r in rest) and first and all(real_words(r) <= real_words(first) for r in rest) \
            and all(max(len(letters(first)), len(letters(r))) <= 3
                    or SequenceMatcher(None, letters(first), letters(r)).ratio() >= 0.6 for r in rest):
        return first
    return None


def unclosed(text):
    """Whether a single quote opens (an opening curly one) that no closing one (a curly one ending a word) follows."""
    return any(not re.search("\u2019(?!\\w)", text[m.end():]) for m in re.finditer("\u2018", text))


#: A lone I, l or O in brackets: a figure or a letter, which no reading can tell.
AMBIGUOUS = re.compile(r"\([IlO]\b|\b[IlO]\)")


def respaced(text, base):
    """`text` with a space put in at each place `base` has a word end that `text` runs together (the RapidOCR
    Chinese model's "Eachof14clues", "light,the"): where the two texts' characters (spaces aside) agree on both
    sides of the break. No character is changed, so the readings still must agree on every one."""
    ref, own = base.split(), text.split()
    r, s = "".join(ref), "".join(own)
    if not r or not s:
        return text
    cuts, at = set(), 0
    for w in own[:-1]:
        at += len(w)
        cuts.add(at)
    ends, at = [], 0
    for w in ref[:-1]:
        at += len(w)
        ends.append(at)
    for i, j, n in SequenceMatcher(None, r, s, autojunk=False).get_matching_blocks():
        cuts.update(j + (p - i) for p in ends if i < p < i + n)
    out, last = [], 0
    for c in sorted(cuts):
        out.append(s[last:c])
        last = c
    out.append(s[last:])
    return " ".join(out)


def vote(texts, families):
    """The text readings of two engines (`families`, one name per text, the first text the base) agree on word
    for word, else None: the readings' words aligned, each stretch between the words all print alike settled by
    stretch_vote; a stretch it cannot settle is no vote."""
    pairs = [(t, f) for t, f in zip(texts, families) if t]
    if len({f for _, f in pairs}) < 2:
        return None
    words = [pairs[0][0].split()] + [respaced(t, pairs[0][0]).split() for t, _ in pairs[1:]]
    names = [f for _, f in pairs]
    base, others = words[0], words[1:]
    marks = [(-1, [-1] * len(others))] + anchors(base, others) + [(len(base), [len(o) for o in others])]
    out = []
    for (a, ja), (b, jb) in zip(marks, marks[1:]):
        got = stretch_vote([(base[a + 1:b], names[0])] + [(o[j + 1:k], f) for o, j, k, f in zip(others, ja, jb, names[1:])])
        if got is None:
            return None
        out += got
        if b < len(base):
            out.append(base[b])
    return " ".join(out)


#: The engine of each reader (ocr_clues.FAMILIES).
TESS = "tesseract"
#: The RapidOCR readings agree to this ratio before a crop is read again (a page they disagree on is no
#: preamble to file).
RAPID_ALIKE = 0.93


def preamble(readings, crop_words=None, why=None, third=None):
    """The page's preamble, word for word as two engines print it, or None when none is printed or the engines
    disagree: `readings` [(reader, words, lists)] in the preferred reader's order, each reader's lists as
    columns_of takes them (None where it found no heading); the first reader with lists gives every reader's
    columns. `crop_words(box)` reads a crop of the page with Tesseract ((x0, y0, x1, y1) in page pixels, words in
    page pixels): the engine's reading, called once the RapidOCR readers have found a text, in place of any
    cached Tesseract one. `third(box)`: a third engine's text of the same
    crop (None while unanswered), asked only where the first two disagree. `why`, a dict, is given where it stopped: "geometry", "anchor", "empty" (no row under the
    anchor: none printed), "rapid", "disagree" or "guard"."""
    why = {} if why is None else why
    geometry = next((g for _, _, lists in readings if (g := columns_of(lists))), None)
    if not geometry:
        why["why"] = "geometry"
        return None
    bottom = next((b for _, words, _ in readings if (b := notice_bottom(words, geometry)) is not None), None)
    if bottom is None:
        why["why"] = "anchor"
        return None
    boxes = next((words for name, words, _ in readings if ocr_clues.family(name) == TESS), [])
    geometry = ((reach_left(boxes, geometry[0], bottom, geometry[1][1]), reach(boxes, geometry[0], bottom, geometry[1][1])),
                geometry[1])
    texts, fams = [], []
    for name, words, _ in readings:
        fam = ocr_clues.family(name)
        if crop_words is not None and fam == TESS:
            continue
        texts.append(reading_of(words, geometry, bottom))
        fams.append(fam)
    if crop_words is not None:
        rapid = [t for t, f in zip(texts, fams) if t]
        if not rapid:
            why["why"] = "empty" if all(t == "" for t in texts if t is not None) and any(t == "" for t in texts) else "rapid"
            return None
        if any(SequenceMatcher(None, letters(rapid[0].split()), letters(t.split()), autojunk=False).ratio()
               < RAPID_ALIKE for t in rapid[1:]):
            # The RapidOCR readings differ: the first alone stands as that engine's (a model that runs lines
            # together or loses some is no second opinion), and the other engines must carry the vote.
            why["why"] = "rapid"
            keep = next(i for i, t in enumerate(texts) if t)
            texts = [t if i == keep or fams[i] != fams[keep] else None for i, t in enumerate(texts)]
        (x0, x1), across = geometry
        margin = min(150, max(40, 0.15 * (x1 - x0)))
        got = crop_words((x0 - margin, bottom, x1 + margin, across[1]))
        texts.insert(1, reading_of(got, geometry, bottom, wordy=True))
        fams.insert(1, TESS)
    got = [(t, f) for t, f in zip(texts, fams) if t is not None]
    if not got or sum(1 for t, _ in got if not t) * 2 > len(got):
        why["why"] = "empty" if got else "rapid"
        return None
    text = vote([t for t, _ in got if t], [f for t, f in got if t])
    if not text and third is not None:
        (x0, x1), across = geometry
        margin = min(150, max(40, 0.15 * (x1 - x0)))
        asked = third((x0 - margin, bottom, x1 + margin, across[1]))
        if asked:
            text = vote([t for t, _ in got if t] + [asked], [f for t, f in got if t] + ["vlm"])
        else:
            why["asked"] = True
    why["text"] = text
    if not text:
        why["why"] = "disagree"
        return None
    if (len(text.split()) < MIN_WORDS or NOT_PREAMBLE.search(text) or not ENDED.search(text)
            or AMBIGUOUS.search(text) or not OPENED.match(text) or CAPITAL_INSIDE.search(text)
            or COMMA_CAPITAL.search(text) or HANGING.search(text)):
        why["why"] = "guard"
        return None
    typed = quotes.typeset(quotes.unwide(text))
    if unclosed(typed):
        why["why"] = "guard"
        return None
    return typed


PROMPT = "vlm_preamble_prompt.md"


def vlm_third(img, vlm, keys=None):
    """A `third` reader for preamble(): the VLM's text of a crop of the page image `img` (`vlm`: the vlm_reader
    module), from its cache, else None with the ask spooled for the queue's drainer (put_spool directly: an ask
    through ask_png would yield to a busy desktop without spooling, and this never starts the GPU). The spooled
    asks' keys go to the list `keys`."""
    import os
    prompt = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), PROMPT), encoding="utf-8").read()

    def third(box):
        data = vlm.png(vlm.crop(img, tuple(max(0, int(v)) for v in box)))
        key = vlm.ask_key(data, prompt)
        path = vlm.CACHE / f"{key}.txt"
        if path.exists():
            return vlm.unhyphen(path.read_text().strip())
        vlm.put_spool(key, data, prompt, 1500)
        if keys is not None:
            keys.append(key)
        return None
    return third
