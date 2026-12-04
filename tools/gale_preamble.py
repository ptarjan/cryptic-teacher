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
calls preamble() on the words it voted the clues on, and
tools/gale_preamble_backfill.py applies it to pages already read.
"""
import re
import statistics
from difflib import SequenceMatcher

import ocr_clues

#: The notice's first row ("Prizes (for the first three ...", "Prize: Book token") ...
NOTICE_START = re.compile(r"^\W*Pr[il1]z?[ez]s?\b", re.IGNORECASE)
#: ... and its last: "The Editor's decision is final." else the closing date's row ("Closing date: First post
#: on Thursday, November 3").
NOTICE_END = re.compile(r"decision\s+is\s+final|decision\s+final", re.IGNORECASE)
NOTICE_DATE = re.compile(r"closing\s+date\b", re.IGNORECASE)
#: The words of the closing date that run on into a row of their own ("post on Friday, November 3").
NOTICE_TAIL = re.compile(r"^\W*(?:first\s+)?post\s+on\b|^\W*\w+day,?\s+\w+\s+\d+", re.IGNORECASE)
#: The closing date stands within this many rows of the notice's first.
NOTICE_ROWS = 4
#: A row this many times taller than the stack's median is the title's, and a gap this many row heights ends the
#: stack (the grid, an advertisement, another article).
TITLE_TALL = 1.5
STACK_GAP = 4.0
#: A word box under this share of the page's usual height, of two letters or fewer, is a speck.
SPECK = 0.5
#: The shortest preamble (words) and the words a preamble never holds (the notice's, the rules').
MIN_WORDS = 3
NOT_PREAMBLE = re.compile(r"\b(?:closing\s+date|book\s+tokens?|Editor|marked\s+.?Crossword)\b", re.IGNORECASE)
#: What a finished sentence ends on.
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


def rows_over(words, geometry):
    """[(y0, y1, text)] the page's rows over the ACROSS heading in the columns (`geometry`: columns_of), top to
    bottom: each word standing in them (a little to spare), the row's words left to right. A mark a reader gives
    apart from its word joins the word before it, and a speck (a mark or letter a fraction of the words' height)
    is no word."""
    (x0, x1), across = geometry
    heights = [t[2] - t[1] for t in tokens(words)]
    usual = statistics.median(heights) if heights else 0
    kept, marks = [], []
    for cx, y0, y1, w in tokens(words):
        spare = 0.4 * (y1 - y0)
        if not (x0 - spare <= cx <= x1 + spare and (y0 + y1) / 2 < across[1] + 0.3 * (across[3] - across[1])):
            continue
        if not any(c.isalnum() for c in w):
            marks.append((cx, y0, y1, w))
        elif y1 - y0 >= SPECK * usual or len(w) > 2:
            kept.append((cx, y0, y1, w))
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


def after_notice(rows):
    """The rows of a stack that follow the competition's notice, None when none can be told. The notice ends at
    the last row with NOTICE_END ("The Editor's decision is final."); else at the closing date's row (and the
    dates' words that run on from it: NOTICE_TAIL) when that row stands within NOTICE_ROWS of a row opening on
    NOTICE_START."""
    ends = [i for i, r in enumerate(rows) if NOTICE_END.search(r[2])]
    if ends:
        return rows[ends[-1] + 1:]
    dated = [i for i, r in enumerate(rows) if NOTICE_DATE.search(r[2])]
    if not dated:
        return None
    i = dated[-1]
    if not any(NOTICE_START.match(r[2]) for r in rows[max(0, i - NOTICE_ROWS):i + 1]):
        return None
    i += 1
    while i < len(rows) and NOTICE_TAIL.match(rows[i][2]):
        i += 1
    return rows[i:]


def joined(rows):
    """The rows' text, a word hyphenated over a row's end made whole as the print meant it
    (ocr_clues.line_end_hyphen)."""
    text = "\n".join(r[2] for r in rows)
    text = re.sub(r"([A-Za-z]+)-\n([a-z]+)", lambda m: ocr_clues.line_end_hyphen(m), text)
    return re.sub(r"\s+", " ", text).strip()


def reading_of(words, geometry):
    """One reader's text of the preamble (a possibly empty string), None when it cannot tell: `words` its words,
    `geometry` where the page's columns are (columns_of)."""
    if not geometry:
        return None
    rows = after_notice(stack(rows_over(words, geometry)))
    return None if rows is None else joined(rows)


# ------------------------------------------------------------ the vote

QUOTES = str.maketrans({"‘": "'", "’": "'", "`": "'", "“": '"', "”": '"',
                        "–": "-", "—": "-", "−": "-"})


def key(word):
    """What two readings of a word compare on: its letters and marks, the quotes' and dashes' kinds not."""
    return word.translate(QUOTES).lower()


def slice_key(words):
    """What two readings of a stretch of words compare on: a reader that ran them together or spaced them
    apart still has them."""
    return "".join(key(w) for w in words)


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


def vote(texts):
    """The text two or more of `texts` (one per reading, the reader's order the preference) agree on word for word,
    else None: the readings' words aligned, each stretch between the words all print alike taken as the stretch at
    least two readings print (spacing and the kind of quote or dash aside); a stretch no two readings share, or
    fewer than two readings, is no vote."""
    texts = [t for t in texts if t]
    if len(texts) < 2:
        return None
    words = [t.split() for t in texts]
    base, others = words[0], words[1:]
    marks = [(-1, [-1] * len(others))] + anchors(base, others) + [(len(base), [len(o) for o in others])]
    out = []
    for (a, ja), (b, jb) in zip(marks, marks[1:]):
        stretches = [base[a + 1:b]] + [o[j + 1:k] for o, j, k in zip(others, ja, jb)]
        counts = {}
        for s in stretches:
            counts.setdefault(slice_key(s), []).append(s)
        best = max(counts.values(), key=len)
        if len(best) < 2:
            return None
        # The spacing a reader that parts words has: the most words.
        out += max(best, key=len)
        if b < len(base):
            out.append(base[b])
    return " ".join(out)


def typeset(text):
    """The text with the print's curly quotes for the straight ones a reader gave: an apostrophe or a closing
    single quote, an opening one, double quotes either way."""
    text = re.sub(r"(?<=\w)'", "’", text)
    text = re.sub(r"(?<![\w’])'(?=\w)", "‘", text)
    text = re.sub(r"'", "’", text)
    text = re.sub(r'(?<![\w.,;:!?)’])"(?=\w)', "“", text)
    return re.sub(r'"', "”", text)


def preamble(readings):
    """The page's preamble, word for word as at least two readings print it, or None when none is printed or the
    readings disagree: `readings` [(words, lists)] in the preferred reader's order, each reader's lists as
    columns_of takes them (None where it found no heading); the first reader's lists give every reader's columns."""
    geometry = next((g for _, lists in readings if (g := columns_of(lists))), None)
    texts = [reading_of(words, geometry) for words, _ in readings]
    got = [t for t in texts if t is not None]
    if not got or sum(1 for t in got if not t) * 2 > len(got):
        return None
    text = vote([t for t in got if t])
    if not text or len(text.split()) < MIN_WORDS or NOT_PREAMBLE.search(text) or not ENDED.search(text):
        return None
    return typeset(text)
