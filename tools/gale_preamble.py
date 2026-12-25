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

import boilerplate
import clue_text
import ocr_clues
import quotes

#: The notice's first row ("Prizes (for the first three ...", "Prize: Book token") ...
NOTICE_START = re.compile(r"^\W*Pr[il1]z?[ez]s?\b", re.IGNORECASE)
#: ... and its last: "The Editor's decision is final." else the closing date's row ("Closing date: First post
#: on Thursday, November 3").
NOTICE_END = re.compile(r"decision\s+is\s+final|\bin\s+the\s+(?:left-hand\s+)?top\s+(?:left-hand\s+)?corner\b|decision\s+final|decision\s+is$|^\W*(?:is\s+)?final(?:\W+\d+)*\W*$", re.IGNORECASE)
NOTICE_DATE = re.compile(r"closing\s*date\b", re.IGNORECASE)
#: The words of the closing date that run on into a row of their own ("post on Friday, November 3").
NOTICE_TAIL = re.compile(r"^\W*(?:first\s+)?post\s+on\b|^\W*on\W*$|^\W*on\s+\w+day\b|^\W*(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day\b|^\W*\w+day,?\s+\w+\s+\d+", re.IGNORECASE)
#: The same row with other readers' words before it (the grid's letters it stands beside): it ends on the date.
#: A row that begins on a month and its day ("July 18. Diagram on page vii."): the closing date's last words, whatever stands beside.
DATE_START = re.compile(r"^\W*(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}\b", re.IGNORECASE)
NOTICE_TAIL_END = re.compile(r"\bon\s+\w+day,?\s+\w+\s+\d+\W*$", re.IGNORECASE)
#: A row that is a date alone ("June 12"), the closing date's last words run on into a row of their own.
DATE_ROW = re.compile(r"^\W*(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}\W*(?:diagram\s+on\s+page\s+\w+\W*)?$", re.IGNORECASE)
#: The lists' heading "CLUES" alone on a row (the 1930s pages print the preamble under it, with no notice).
HEADING = re.compile(r"^\W*CLUES\W*$")
#: The title row ("Crossword No. 522. By Sirius", "Crossword 2,946") or the setter's alone ("by Amicus") the preamble stands
#: under when the page prints no notice over it, and the words of the notice's own rows that are not.
TITLE = re.compile(r"Crossword\W+(?:No\W+)?\d|^\W*THE\s+LISTENER(?:\s+CROSSWORD)?\W*$|^\W*by\s+[A-Z]\w+(?:\s+\w+){0,2}\W*$|^\W*No\W+[\d,]{3,6}\b")
NOT_TITLE = re.compile(r"marked|corner|envelope|Editor|solutions?\s+of|Report|Solution", re.IGNORECASE)
#: A row of a coupon's lines (the entry form printed under the grid), no text of a preamble's.
FORM = re.compile(r"^\W*(?:name|address|alternative\s*prize)\W*$", re.IGNORECASE)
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
NOT_PREAMBLE = re.compile(r"\b(?:closing\s*date|book\s+tokens?|Editor|marked\s+.?Crossword|alternative\s*prize)\b", re.IGNORECASE)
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


#: The rows under a heading that give its column's width (columns_under).
UNDER_ROWS = 8


def columns_under(words, head):
    """(columns, heading) of the list `head` (the ACROSS heading) heads, read off the word boxes `words` under it
    when no line list gave a column (a reading whose lines were another puzzle's, columns_of): the column starts
    at the heading's left edge and runs as far as the text under it does (reach(), band by band over UNDER_ROWS); None
    where no single-word boxes stand under the heading."""
    h = head[3] - head[1]
    top = head[3]
    if not any(top <= b[1] <= top + UNDER_ROWS * h and len(b[4].split()) == 1 for b in words):
        return None
    # Row by row (a band of at most two rows, where reach() takes a whole row's word gaps as no channel): the
    # numbers of a list's clues stand apart from their text in every row, which a channel over all the rows would end at.
    edge = max(reach(words, (head[0], head[0] + 1), top + i * 1.5 * h, top + (i + 1) * 1.5 * h) for i in range(UNDER_ROWS))
    return (head[0], edge), head


def column_of(lines, head):
    """(x0, x1) of the column a list (`lines`, (y0, y1, x0, x1, text) as gale_listener.page_columns gives them) runs
    down under its heading `head`, from its first lines; None without any. A heading set over the gutter between two
    columns of lines (its centre outside the column found, between it and another column's lines) heads both: the
    block over it runs the width of the two."""
    below = sorted((ln for ln in lines if ln[0] >= head[3] - 5), key=lambda ln: ln[0])[:8]
    if not below:
        return None
    # A list runs down from its heading: lines that start more than STACK_GAP row heights under it are another
    # column's (a reading that lost the list's own lines).
    if below[0][0] - head[3] > STACK_GAP * (head[3] - head[1]):
        return None
    # A "line" several rows tall is a block of text a reader boxed whole (a clue run on over the gutter into the
    # neighbouring article), no line of the column's: its edges say nothing of where the column stands.
    usual = statistics.median(ln[1] - ln[0] for ln in below)
    below = [ln for ln in below if ln[1] - ln[0] <= TITLE_TALL * usual] or below
    # the column the heading stands over: the first line whose span is nearest the heading's (the first by y, of the
    # lines in the heading's column)
    near = min(below, key=lambda ln: max(0, ln[2] - head[2], head[0] - ln[3]))
    left = near[2]
    same = [ln for ln in below if abs(ln[2] - left) <= 60] or below[:1]
    column = min(ln[2] for ln in same), max(ln[3] for ln in same)
    centre = (head[0] + head[2]) / 2
    if not column[0] <= centre <= column[1]:
        # the lines on the far side of the centre from the column found
        side = [ln for ln in below if (ln[2] > centre if column[1] < centre else ln[3] < centre)]
        if side:
            column = min([column[0]] + [ln[2] for ln in side]), max([column[1]] + [ln[3] for ln in side])
    return column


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


#: A block of fewer rows than FEW_ROWS has no channel between its words to tell a gutter by (one row's word gaps are
#: all there is): only a gap this many row heights wide ends it.
FEW_ROWS = 3
FEW_CHANNEL = 1.0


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
    mids = sorted((b[1] + b[3]) / 2 for b in inside)
    rows = 1 + sum(1 for a, b in zip(mids, mids[1:]) if b - a > 0.5 * h)
    channel = 0.2 * h if rows >= FEW_ROWS else FEW_CHANNEL * h
    edge, spans = x0, sorted((b[0], b[2]) for b in inside)
    while True:
        more = [s for s in spans if s[0] <= edge + channel]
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


#: The left column of a preamble set in two columns stands at most this many row heights left of the ACROSS list's, and
#: is at least this share of its width.
LEFT_GUTTER = 6
LEFT_SHARE = 0.25
#: The left column runs on down past the ACROSS heading (the other column is shorter) for at most this many rows, and
#: ends at the first gap of LEFT_BREAK of a row.
LEFT_DEPTH = 20
LEFT_BREAK = 0.6


def left_column(boxes, geometry, bottom):
    """The columns ((x0, x1), the ACROSS heading) of the column of text standing left of the ACROSS list's over the
    rows between `bottom` and the heading, as the boxes `boxes` of a reader whose boxes are single words show it (a
    preamble set in two columns: the first lines are in the left one); None where no text stands there that wide
    and that near."""
    (x0, x1), across = geometry
    inside = [b for b in boxes if bottom <= (b[1] + b[3]) / 2 <= across[3] and b[2] <= x0 and len(b[4].split()) == 1
              and len(b[4]) > 1 and any(c.isalpha() for c in b[4])]
    if not inside:
        return None
    h = statistics.median(b[3] - b[1] for b in inside)
    edge = max(b[2] for b in inside)
    if x0 - edge > LEFT_GUTTER * h:
        return None
    # The words standing there are as few as one row's (a column that begins level with the heading): they run on left
    # as far as the gaps between words are no wider than two row heights.
    start = edge
    for lo, hi in sorted(((b[0], b[2]) for b in inside), key=lambda s: -s[1]):
        if hi >= start - 2 * h and lo < start:
            start = lo
    start = min(start, reach_left(boxes, (edge - 1, edge), bottom, across[3]))
    if edge - start < LEFT_SHARE * (x1 - x0):
        return None
    return (start, edge), (across[0], across[1] + LEFT_DEPTH * h, across[2], across[3] + LEFT_DEPTH * h, across[4])


def notice_bottom(words, geometry, local=False):
    """The y the competition's notice ends at on the page over the ACROSS heading, whatever column its rows stand
    in (a notice is set wider than the list's column, and a reader's rows of it cut at the column are partial):
    the foot of the lowest row with NOTICE_END, else of the lowest with the closing date (and the dates' words that
    run on under it), else of the lowest row that is the lists' CLUES heading alone, else of the lowest title or setter row (TITLE);
    None without any."""
    columns, across = geometry
    wide = build_rows(*above(words, across, columns if local else None))
    narrow = build_rows(*above(words, across, columns))
    for found in (NOTICE_END, NOTICE_DATE, HEADING, TITLE):
        rows = narrow if found in (HEADING, TITLE) else wide
        hits = [i for i, r in enumerate(rows) if found.search(r[2]) and (found is not TITLE or not NOT_TITLE.search(r[2]))]
        if hits:
            i = hits[-1]
            while found is NOTICE_DATE and i + 1 < len(rows) and (NOTICE_TAIL.match(rows[i + 1][2]) or NOTICE_TAIL_END.search(rows[i + 1][2])
                                                   or DATE_START.match(rows[i + 1][2])):
                i += 1
            # The lists' heading "CLUES" alone under the notice's foot (or a form's lines) is the last anchor: the
            # preamble is printed under it.
            low = [r[1] for r in narrow if HEADING.match(r[2]) and r[1] > rows[i][1]]
            foot = max(low) if low and found is not HEADING else rows[i][1]
            if found is not HEADING and foot == rows[i][1] and i == hits[-1]:
                foot = column_foot(narrow, rows[i], foot)
            return flush(narrow, foot, across) if found is TITLE else foot
    return None


def column_foot(narrow, hit, foot):
    """`foot` (the foot of the anchor's row `hit`), or where the block begins when the anchor stands in another
    column (the notice's last line, or the title, stands beside the block's lines, level with them): the rows in the
    lists' column (`narrow`) on the hit's line that are no notice's or title's are the block's, which runs up from the
    first of them while the rows are no notice's, no title's and no more than a row's height apart."""
    notice = (NOTICE_END, NOTICE_DATE, NOTICE_START, NOTICE_TAIL, DATE_ROW, TITLE, HEADING)
    level = [k for k, r in enumerate(narrow) if hit[0] <= (r[0] + r[1]) / 2 <= hit[1]]
    if not level or any(f.search(narrow[k][2]) for k in level for f in notice):
        return foot
    k = level[0]
    pitch = statistics.median(r[1] - r[0] for r in narrow[max(0, k - 3):k + 4])
    while k > 0 and narrow[k][0] - narrow[k - 1][1] <= pitch and narrow[k - 1][1] - narrow[k - 1][0] <= TITLE_TALL * pitch \
            and not any(f.search(narrow[k - 1][2]) for f in notice):
        k -= 1
    return narrow[k][0] - 0.25 * pitch


def flush(rows, anchor, across):
    """`anchor` (y), or where the block of text rows standing on the ACROSS heading `across` begins when it does not
    reach up to the anchor (a grid, or a form, stands between: the lines of text over the heading are the
    lists' own note, set under the grid): the block's rows (`rows`, build_rows' shape, the figures of the grid's cells
    left out) run unbroken up from the heading as stack() has them, and it stands within NOTICE_GAP row
    heights of the heading."""
    text = [r for r in rows if r[1] <= across[1] and any(len(w) > 1 and any(c.isalpha() for c in w) for w in r[2].split())
            and not FORM.match(r[2])]
    if not text:
        return anchor
    block = stack(text)
    pitch = statistics.median(r[1] - r[0] for r in block)
    if block[0][0] - anchor > NOTICE_GAP * pitch and across[1] - block[-1][1] <= NOTICE_GAP * pitch:
        return block[0][0] - 0.25 * pitch
    return anchor


#: A block's last row that stands this share of the block's width or less, or is followed by this many row heights of
#: clear page before the lists' heading, ends the block there: a block cut off by the crop ends on a full row.
OPEN_SHORT = 0.75
OPEN_GAP = 1.0


#: A notice's column stands apart from the lists' (the title and notice left of the ACROSS list's column, the lists
#: beside them): the rows under the notice there run for at most this many row heights before the lists' heading is
#: taken to be.
APART_DEPTH = 15


def apart(boxes):
    """((x0, x1), heading) the column of the competition's notice as the boxes `boxes` of a reader whose boxes are
    single words show it, for a page whose ACROSS list stands in another column (the notice's own rows are the anchor):
    its first word is the one that opens NOTICE_START; the right edge is reach()'s (over APART_DEPTH row heights).
    The heading is a stand-in at the page's foot: the block ends at its first gap (head()). None without a notice's first word."""
    start = next((b for b in sorted(boxes, key=lambda b: (b[1], b[0])) if len(b[4].split()) == 1 and NOTICE_START.match(b[4])), None)
    if start is None:
        return None
    h = start[3] - start[1]
    top = start[1]
    x1 = reach(boxes, (start[0], start[0] + 1), top, top + APART_DEPTH * h)
    foot = max(b[3] for b in boxes)
    return (start[0], x1), (start[0], foot, x1, foot + h, "ACROSS")


def wide_first(boxes, columns, bottom):
    """`columns` (x0, x1) widened to the first row under the notice's foot `bottom`, as the boxes `boxes` of a reader
    whose boxes are single words show it: a centred block (a verse) opens on a row set wider than the lines under it,
    which the columns the rows below stand in would cut at both ends. The row's words chain on while their gaps are
    under a row's height."""
    x0, x1 = columns
    row = [b for b in boxes if bottom <= (b[1] + b[3]) / 2 <= bottom + 0.9 * (b[3] - b[1]) + (b[3] - b[1]) / 2
           and len(b[4].split()) == 1 and x0 <= (b[0] + b[2]) / 2 <= x1]
    if not row:
        return columns
    h = statistics.median(b[3] - b[1] for b in row)
    mid = statistics.median((b[1] + b[3]) / 2 for b in row)
    same = sorted((b for b in boxes if abs((b[1] + b[3]) / 2 - mid) < 0.3 * h and len(b[4].split()) == 1
                  and any(c.isalpha() for c in b[4])), key=lambda b: b[0])
    lo, hi = x0, x1
    for b in reversed([b for b in same if b[2] <= lo + h]):
        if lo - b[2] < h:
            lo = min(lo, b[0])
    for b in [b for b in same if b[0] >= hi - h]:
        if b[0] - hi < h:
            hi = max(hi, b[2])
    return lo, hi


def closes(words, rows, geometry):
    """Whether the block of `rows` (one reader's, `words` its words) ends where the print does though it ends on no
    stop ("... entered in the diagram"): its last row is short of the block's width, or the clear page under it down to
    the ACROSS heading is OPEN_GAP row heights or more."""
    if not rows:
        return False
    (x0, x1), across = geometry
    last = rows[-1]
    pitch = statistics.median(r[1] - r[0] for r in rows)
    if across[1] - last[1] >= OPEN_GAP * pitch:
        return True
    right = [cx for cx, y0, y1, _ in tokens(words) if last[0] <= (y0 + y1) / 2 <= last[1] and x0 <= cx <= x1]
    return bool(right) and max(right) < x0 + OPEN_SHORT * (x1 - x0)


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


def head(rows):
    """The rows of `rows` (top to bottom) that run unbroken down from the first: to the first gap of LEFT_BREAK of a row."""
    pitch = statistics.median(r[1] - r[0] for r in rows)
    out = [rows[0]]
    for r in rows[1:]:
        if r[0] - out[-1][1] > LEFT_BREAK * pitch:
            break
        out.append(r)
    return out


def rows_for(words, geometry, bottom, wordy=False, left=None, down=False):
    """The rows of one reader's preamble ([(y0, y1, text)], possibly none), None when it cannot tell (see
    reading_of, which joins them). `left`: the columns of the block's left column (left_column), whose rows are read
    first where the block's rows in `geometry` start on a lower-case word (the block runs on from it)."""
    if not geometry or bottom is None:
        return None
    rows = [r for r in rows_over(words, geometry) if (r[0] + r[1]) / 2 > bottom]
    rows = uncut(rows, bottom)
    if wordy:
        rows = [r for r in rows if 2 * suspects(r[2].split()) <= len(r[2].split())]
    rows = [r for r in rows if not FORM.match(r[2])]
    rows = head(rows) if down and rows else stack(rows)
    if not rows:
        # Nothing stands in the lists' column over the heading: a block begun in the left column, level with the
        # heading, is the whole preamble.
        return (rows_for(words, left, bottom, wordy, down=True) or []) if left else []
    pitch = statistics.median(r[1] - r[0] for r in rows)
    if rows[0][0] - bottom > NOTICE_GAP * pitch:
        return None
    rows = [r for r in rows if not HEADING.match(r[2])]
    if left and rows and not OPENED.match(rows[0][2]):
        rows = (rows_for(words, left, bottom, wordy, down=True) or []) + rows
    return rows


def reading_of(words, geometry, bottom, wordy=False):
    """One reader's text of the preamble (a possibly empty string), None when it cannot tell: `words` its words,
    `geometry` where the page's columns are (columns_of), `bottom` where the notice ends (notice_bottom). `wordy`: a row of which under half the words are words or
    figures is a speck of the page's grain (a Tesseract read's), left out."""
    rows = rows_for(words, geometry, bottom, wordy)
    return None if rows is None else (joined(rows) if rows else "")


# ------------------------------------------------------------ the print's marks

#: A dash or an equals sign with the spaces round it, as a text holds it.
MARK = re.compile(r"\s*([-\u2013\u2014=])\s*")
#: What a flat mark looks like in a row's ink, in shares of the row's height: it stands between these heights of the row,
#: is at least WIDE_MIN wide, is no thicker than THIN_MAX and twice as wide as thick. A hyphen is under HYPHEN_MAX wide, a
#: dash over DASH_MIN (the width between is an en rule: left as the readers have it). The two bars of an equals sign stand
#: within BARS_APART of each other. A space is a gap of at least SPACE_MIN.
MARK_BAND = (0.3, 0.8)
WIDE_MIN, THIN_MAX = 0.2, 0.3
HYPHEN_MAX, DASH_MIN = 0.45, 0.75
BARS_APART = 0.35
SPACE_MIN = 0.25
#: Marks after which, and before which, no space is set whatever the gap (the glyphs' own side room).
OPENERS, CLOSERS = "([{\u2018'\"\u201c", ")]}\u2019'\"\u201d.,;:!?"


def count(text):
    """How many letters and figures `text` holds (as readings compare them): where a mark stands in a text."""
    return len(re.sub(r"[\W_]", "", quotes.compared(text).lower()))


def row_marks(img, row, x0, x1):
    """[(kind, gap before, gap after)] the flat marks the ink of one row of the page image `img` holds, left to
    right: kind "-" (a hyphen), "\u2014" (a dash a row's height wide), "=" (two bars one over the other), or None
    (a width between: no telling). The gap before or after is the distance to the next ink (a share of the row's
    height), None where the row's edge is. Ink is what the page's own threshold (Otsu's) calls dark; a speck under four pixels is none."""
    import numpy as np
    cv2 = ocr_clues.capped_cv2()
    h = row[1] - row[0]
    box = (max(0, int(x0 - 0.3 * h)), max(0, int(row[0])), int(x1 + 0.3 * h), int(row[1]))
    grey = np.array(img.convert("L").crop(box))
    if grey.size == 0 or box[2] - box[0] < 3:
        return []
    _, dark = cv2.threshold(grey, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(dark, connectivity=8)
    height = dark.shape[0]
    flat = []
    for i in range(1, n):
        x, y, w, t, area = (int(v) for v in stats[i])
        mid = (y + t / 2) / height
        if (MARK_BAND[0] <= mid <= MARK_BAND[1] and w >= WIDE_MIN * height and t <= THIN_MAX * height and w >= 2 * t
                and area >= 4):
            flat.append([x, y, w, t, i])
    flat.sort()
    marks, used = [], set()
    for k, (x, y, w, t, i) in enumerate(flat):
        if i in used:
            continue
        bars = [(x, y, w, t, i)]
        for x2, y2, w2, t2, i2 in flat[k + 1:]:
            if i2 not in used and abs(x2 - x) <= 0.25 * w and abs(w2 - w) <= 0.25 * w and 0 < abs(y2 - y) <= BARS_APART * height:
                bars.append((x2, y2, w2, t2, i2))
                used.add(i2)
                break
        used.add(i)
        left = min(b[0] for b in bars)
        right = max(b[0] + b[2] for b in bars)
        width = max(b[2] for b in bars)
        if len(bars) == 2:
            kind = "="
        elif width >= DASH_MIN * height:
            kind = "\u2014"
        elif width <= HYPHEN_MAX * height:
            kind = "-"
        else:
            kind = None
        mine = np.isin(labels, [b[4] for b in bars])
        band = (dark > 0) & ~mine
        band[:int(0.25 * height)] = False
        band[int(0.9 * height):] = False
        cols = np.nonzero(band.any(axis=0))[0]
        before, after = cols[cols < left], cols[cols > right]
        marks.append((kind, None if not len(before) else (left - before.max()) / height,
                      None if not len(after) else (after.min() - right) / height))
    return marks


#: A comma hangs below the line: a point's foot under the baseline (the letters' feet) in shares of the row's height,
#: and its own height. Only a point plainly a comma is taken (a stop read as a comma, or the other way, is left as read:
#: a comma's tail is lost in the grain of a small scan, so no ink vouches for a stop).
COMMA_BELOW = 0.07
COMMA_TALL = 0.2
POINTS = ".,;:!?"
#: What a point of a row's ink can be: its height, and its foot against the baseline (the tips of the next row's tall
#: letters and the grain stand outside both).
POINT_TALL = (0.09, 0.35)
POINT_BELOW = (-0.12, 0.2)


def row_points(img, row, x0, x1):
    """[(foot below the baseline, height)] (shares of the row's height) the points of one row of `img` (the dots of
    . , ; : ! ? at the line's foot), left to right; [] where the row has too few letters to say where its baseline is."""
    import numpy as np
    cv2 = ocr_clues.capped_cv2()
    h = row[1] - row[0]
    box = (max(0, int(x0)), max(0, int(row[0])), int(x1), int(row[1]))
    grey = np.array(img.convert("L").crop(box))
    if grey.size == 0 or box[2] - box[0] < 3:
        return []
    _, dark = cv2.threshold(grey, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    n, _, stats, _ = cv2.connectedComponentsWithStats(dark, connectivity=8)
    comps = [tuple(int(v) for v in stats[i]) for i in range(1, n)]
    letters = [c for c in comps if c[3] >= 0.3 * h and c[2] >= 0.1 * h]
    if len(letters) < 5:
        return []
    base = float(np.percentile([c[1] + c[3] for c in letters], 60))
    small = sorted(c for c in comps if c[2] <= 0.25 * h and POINT_TALL[0] * h <= c[3] <= POINT_TALL[1] * h
                   and POINT_BELOW[0] <= (c[1] + c[3] - base) / h <= POINT_BELOW[1] and c[4] >= 4)
    return [((y + t - base) / h, t / h) for x, y, w, t, _ in small]


def point_fixes(rows, img, geometry):
    """{(letters before, which among the points there): "." or ","} where the ink of a point settles a stop or a comma,
    for the rows whose ink holds as many points as the reading has."""
    (x0, x1), _ = geometry
    fixes, before = {}, 0
    for row in rows:
        text = row[2]
        found = [m for m in re.finditer("[" + re.escape(POINTS) + "]", text)]
        ink = row_points(img, row, x0, x1) if found else []
        if found and len(ink) == len(found):
            seen = {}
            for m, (below, tall) in zip(found, ink):
                key = before + count(text[:m.start()])
                seen[key] = seen.get(key, -1) + 1
                if m.group() in ".,":
                    if below >= COMMA_BELOW and tall >= COMMA_TALL:
                        fixes[(key, seen[key])] = ","
        before += count(text)
    return fixes


def mark_forms(rows, img, geometry):
    """{letters before: the mark as the print sets it} for each mark of `rows` (one reading's rows) where the row's ink
    holds as many flat marks as the reading has: the i-th mark of the reading is the i-th of the ink. A dash with
    the row's edge on one side takes the space of the other side's gap only where that side is clear; an
    en-rule width is left out."""
    (x0, x1), _ = geometry
    forms, before = {}, 0
    for row in rows:
        text = row[2]
        found = list(MARK.finditer(text))
        ink = row_marks(img, row, x0, x1) if found else []
        if found and len(ink) == len(found):
            for m, (kind, gap_left, gap_right) in zip(found, ink):
                if kind is None:
                    continue
                left = None if gap_left is None else gap_left >= SPACE_MIN
                right = None if gap_right is None else gap_right >= SPACE_MIN
                prev, nxt = text[:m.start()].rstrip()[-1:], text[m.end():].lstrip()[:1]
                if prev in OPENERS and prev:
                    left = False
                if nxt in CLOSERS and nxt:
                    right = False
                if (left is None and right is None) or (right is None and (left or kind == "=")):
                    continue
                forms[before + count(text[:m.start()])] = (
                    (" " if left or (left is None and m.start() > 0) else "") + kind + (" " if right else ""))
        before += count(text)
    return forms


def marked(text, rowsets, img, geometry):
    """`text` with each dash and equals sign as the print sets it where the page image shows it (mark_forms): the
    hyphen a reader gave for the print's dash made the dash, a spaced "=" spaced both sides, a hyphen with no
    space the print has none by. The marks of a reading whose letters are the text's (`rowsets`, the readers' rows) on
    which the ink and the reading agree in count, the first reading's form for a mark standing; a mark no
    reading's ink settles is left as the vote has it."""
    forms, points = {}, {}
    for rows in rowsets:
        if rows and letters(joined(rows).split()) == letters(text.split()):
            for off, form in mark_forms(rows, img, geometry).items():
                forms.setdefault(off, form)
            for key, point in point_fixes(rows, img, geometry).items():
                points.setdefault(key, point)
    if points:
        chars, seen = list(text), {}
        for m in re.finditer("[" + re.escape(POINTS) + "]", text):
            key = count(text[:m.start()])
            seen[key] = seen.get(key, -1) + 1
            if text[m.start()] in ".," and points.get((key, seen[key])):
                chars[m.start()] = ","
        text = "".join(chars)
    if not forms:
        return text
    out, last = [], 0
    for m in MARK.finditer(text):
        off = count(text[:m.start()])
        if off in forms:
            out += [text[last:m.start()], forms[off]]
            last = m.end()
    out.append(text[last:])
    return "".join(out)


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


def preamble(readings, crop_words=None, why=None, third=None, img=None):
    """The page's preamble, word for word as two engines print it, or None when none is printed or the engines
    disagree: `readings` [(reader, words, lists)] in the preferred reader's order, each reader's lists as
    columns_of takes them (None where it found no heading); the first reader with lists gives every reader's
    columns. `crop_words(box)` reads a crop of the page with Tesseract ((x0, y0, x1, y1) in page pixels, words in
    page pixels): the engine's reading, called once the RapidOCR readers have found a text, in place of any
    cached Tesseract one. `third(box)`: a third engine's text of the same
    crop (None while unanswered), asked only where the first two disagree. `img`: the page's image, where the dashes and equals signs the readers
    give are set as the print's ink shows them (marked()). `why`, a dict, is given where it stopped: "geometry", "anchor", "empty" (no row under the
    anchor: none printed), "rapid", "disagree" or "guard"."""
    why = {} if why is None else why
    geometry = next((g for _, _, lists in readings if (g := columns_of(lists))), None)
    if not geometry:
        geometry = next((g for name, words, lists in readings if lists and (g := columns_under(words, lists[0][0]))), None)
    if not geometry:
        why["why"] = "geometry"
        return None
    bottom = next((b for _, words, _ in readings if (b := notice_bottom(words, geometry)) is not None), None)
    down = False
    if bottom is None:
        boxes = next((words for name, words, _ in readings if ocr_clues.family(name) == TESS), [])
        geometry = apart(boxes)
        bottom = geometry and next((b for _, words, _ in readings if (b := notice_bottom(words, geometry, local=True)) is not None), None)
        down = True
    if bottom is None:
        why["why"] = "anchor"
        return None
    boxes = next((words for name, words, _ in readings if ocr_clues.family(name) == TESS), [])
    lists = geometry
    if not down:
        geometry = ((reach_left(boxes, geometry[0], bottom, geometry[1][1]), reach(boxes, geometry[0], bottom, geometry[1][1])),
                    geometry[1])
    if not down:
        geometry = (wide_first(boxes, geometry[0], bottom), geometry[1])
    left = None if down else (left_column(boxes, geometry, bottom) or left_column(boxes, lists, bottom))
    if left and not any(not (rows := rows_for(words, geometry, bottom)) or not OPENED.match(rows[0][2])
                        for _, words, _ in readings):
        left = None
    texts, fams, rowsets, wordsets = [], [], [], []
    for name, words, _ in readings:
        fam = ocr_clues.family(name)
        if crop_words is not None and fam == TESS:
            continue
        rows = rows_for(words, geometry, bottom, left=left, down=down)
        texts.append(None if rows is None else (joined(rows) if rows else ""))
        fams.append(fam)
        rowsets.append(rows)
        wordsets.append(words)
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
        got = crop_words((min(x0, left[0][0] if left else x0) - margin, bottom, x1 + margin, left[1][1] if left else across[1]))
        rows = rows_for(got, geometry, bottom, wordy=True, left=left, down=down)
        texts.insert(1, None if rows is None else (joined(rows) if rows else ""))
        fams.insert(1, TESS)
        rowsets.insert(1, rows)
        wordsets.insert(1, got)
    got = [(t, f) for t, f in zip(texts, fams) if t is not None]
    if not got or sum(1 for t, _ in got if not t) * 2 > len(got):
        why["why"] = "empty" if got else "rapid"
        return None
    text = vote([t for t, _ in got if t], [f for t, f in got if t])
    if not text and third is not None:
        (x0, x1), across = geometry
        margin = min(150, max(40, 0.15 * (x1 - x0)))
        asked = third((min(x0, left[0][0] if left else x0) - margin, bottom, x1 + margin, left[1][1] if left else across[1]))
        if asked:
            text = vote([t for t, _ in got if t] + [asked], [f for t, f in got if t] + ["vlm"])
        else:
            why["asked"] = True
    if text and img is not None:
        text = marked(text, rowsets, img, geometry)
    if text:
        text = clue_text.one_beside_figure(text)
    why["text"] = text
    if not text:
        why["why"] = "disagree"
        return None
    shut = sum(1 for words, rows in zip(wordsets, rowsets) if closes(words, rows, geometry)) * 2 > len(rowsets)
    if (len(text.split()) < MIN_WORDS or NOT_PREAMBLE.search(text) or boilerplate.find(text) or not (ENDED.search(text) or shut)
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
