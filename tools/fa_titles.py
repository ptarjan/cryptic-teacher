"""The headings of an edition's page: puzzle titles and solution headings its paper's own parser (fa_papers) does not read,
joined over lines, split by a gutter, numbered by the page's date or a citation, and the bands they are looked for in.

Split off tools/file_archive_org_puzzles.py ("an edition") unchanged, which imports every name back. Nothing here imports it. A
test that patches a name moved here patches it here: the functions beside it look it up in this module.
"""
import datetime
import functools
import itertools
import json
import math
import re
from difflib import SequenceMatcher
from pathlib import Path

import clue_text
import ocr_clues
import trove_grid
from clue_text import number_digits
from fa_page import OPEN_ALIGN, OPEN_ROWS, SCAN_WIDTH, rule_runs, squared, window_measure
from fa_papers import (
    ACROSS_LINE, FT_SETTER, FT_SOLUTION_SPAN, GALE, GALE_INDEPENDENT, GALE_SUNDAY_TIMES, HOLIDAY_LAGS, IOS_HEAD_BEELZEBUB,
    JOIN_REACH, LOOSE_SOLUTION, NUMBER_UNDER, PRIZE_LAG, QUICK_CAPTION, SOLUTION_LAGS, SUNDAY_TIMES_SLACK, TELEGRAPH_PRIZE,
    TELEGRAPH_PRIZE_DROP, TELEGRAPH_PRIZE_LAGS, TELEGRAPH_PRIZE_REST, TELEGRAPH_SOLUTION_SPAN, box_of, centred,
    clue_block_heading, independent_day_solutions, like, lines_under, number_of, on_quick_row_or_under,
    printed_lines, solution_at, solution_headings, solution_number, sunday_times_expected_number,
    times1930_expected_number)

#: A footer line: "... crossword puzzle in this series" (as read: "puzzle in his seris"), with "thousand" or
#: "hundred" of its spelt number in it (FOOTER_SPELT).
FOOTER_LINE = re.compile(r"\bser[il1]e?s\b|\bin\s*t?h?[il1]s\s*s", re.IGNORECASE)
FOOTER_SPELT = re.compile(r"thous|hund", re.IGNORECASE)
#: The footer's figures, the puzzle on its page ("solution of puzzle No. 2,826"), on the line under it.
FOOTER_NUMBER = re.compile(r"[Nn][o0][.,]?\s*(\d[\d,.]{2,}\d)")
#: The line under the grid over the clues: "NOTE.—Figures in parentheses denote the number of letters in the
#: words required."
NOTE_LINE = re.compile(r"figures\s*in|paren|parem|denote\s*the", re.IGNORECASE)
#: How far over the NOTE line the box a footer-titled puzzle's title stands in ends, in the footer's widths.
#: The grid is square and as wide as its column (the footer's): on 1938-39 pages whose title was read, the
#: title ends 1.03-1.10 footer widths over the NOTE line (1938-09-10: 1,375 px for a 1,268 px footer), and its
#: x-span is the footer's to 35 px. This box ends a little higher, clear of the grid's top, as locate_grid
#: needs a grid wholly under its title.
FOOTER_REACH = 1.12
#: The words of a footer's spelt number: (kind, value) each. "c" a cardinal (one..nineteen), "t" a ten
#: (twenty..ninety), "o" an ordinal (first..nineteenth, twentieth..ninetieth), "h" hundred, "k" thousand.
SPELT_WORDS = {**{w: ("c", k) for k, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen".split())},
    **{w: ("t", 10 * k) for k, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)},
    **{w: ("o", k) for k, w in enumerate(
        "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth "
        "fifteenth sixteenth seventeenth eighteenth nineteenth".split(), 1)},
    **{w: ("o", 10 * k) for k, w in enumerate(
        "twentieth thirtieth fortieth fiftieth sixtieth seventieth eightieth ninetieth".split(), 2)},
    "hundred": ("h", 100), "thousand": ("k", 1000), "and": ("and", 0)}
#: Words of a footer line read like a number word but none: "The" reads like "three" (SequenceMatcher 0.75).
SPELT_SKIP = {"the", "thc", "tho", "tbe"}


def number_word(token):
    """The SPELT_WORDS word misread `token` (lower case, 3+ letters) is most like, at least 0.6 like it
    (SequenceMatcher: "fory" forty, "hird" third, "ffh" fifth, "laudred" hundred), else None."""
    best = max(SPELT_WORDS, key=lambda w: SequenceMatcher(None, token, w).ratio())
    return best if SequenceMatcher(None, token, best).ratio() >= 0.6 else None


def spelt_ordinal(text):
    """(thousands, hundreds, last two digits) of the ordinal footer line `text` spells, before its
    "crossword puzzle", each None where unread: "The two thousand six hundred and fory-ffh crossword
    puzzlc in this series" -> (2, 6, 45). Words glued round "and" ("hundedandfory-sixth") are parted; the
    last two digits stand only where the ordinal word is read, after a ten or none."""
    low = str(text).lower()
    end = re.search(r"puzz|pzz|\bcr\w*sw", low)
    low = low[:end.start()] if end else low
    tokens = []
    for t in re.findall(r"[a-z]+", low):
        if t not in SPELT_SKIP:
            tokens += [p for p in re.split(r"(?<=...)and(?=...)", t) if p]
    thousands = hundreds = None
    count = None
    for t in tokens:
        word = number_word(t) if len(t) >= 3 else None
        kind, value = SPELT_WORDS[word] if word else ("?", 0)
        if kind == "k":
            thousands, count = count, None
        elif kind == "h":
            hundreds, count = count, None
        elif kind == "c":
            count = value if count is None or count >= 100 else count + value
        elif kind == "t":
            count = value
        elif kind == "o":
            if count is None or count % 10 == 0 and count < 100:
                return thousands, hundreds, (count or 0) + value
            return thousands, hundreds, None
        else:
            count = None
    return thousands, hundreds, None


def spelt_agrees(spelt, m):
    """Whether spelt_ordinal's `spelt` (thousands, hundreds, last two digits) spells number `m`: its last two
    digits read and `m`'s, its thousands or hundreds read too, and each read one `m`'s."""
    thousands, hundreds, tail = spelt
    return tail is not None and tail == m % 100 and (thousands is not None or hundreds is not None) \
        and (hundreds is None or hundreds == m // 100 % 10) and (thousands is None or thousands == m // 1000)


def footer_titles(words, sols, leaf):
    """[{"number", "leaf", "box", "fromFooter"}] of the puzzle on a leaf no title was read on, from its
    page readers' `words` ((x0, y0, x1, y1, text) each) and its solution headings `sols`: the number N two of
    its prints agree on, of the footer under its clues (FOOTER_LINE: "The two thousand six hundred and
    forty-sixth crossword puzzle in this series, together with the solution of puzzle No. 2,645, will appear
    ..."), its spelt number naming N + 1 (spelt_ordinal) and its figures on the next line N, and the
    heading "SOLUTION OF PUZZLE No. N - 1" over the day before's solution grid: a heading and either footer
    print, or the footer's two prints. One number only; the box a title's line over the grid, as wide as
    the footer, FOOTER_REACH of its width over the NOTE line in its column; [] with none, or no NOTE line.
    10-29: 112 1938-39 pages stood so, their title never read (Times 2,645's page, 1938-08-11: no word over
    its grid at all), none of their puzzles filed."""
    feet = [w for w in words if FOOTER_LINE.search(str(w[4])) and FOOTER_SPELT.search(str(w[4]))]
    if not feet:
        return []
    spelt = [spelt_ordinal(w[4]) for w in feet]
    figures = [m.group(1) for f in feet for w in words
               if 0 < w[1] - f[1] < 1.6 * (f[3] - f[1]) and w[0] < f[2] and w[2] > f[0]
               for m in [FOOTER_NUMBER.search(str(w[4]))] if m]
    agreed = {}
    for h in {s["number"] for s in sols if s.get("leaf", leaf) == leaf}:
        n = h + 1
        why = ["heading"] + ["spelt"] * any(spelt_agrees(s, n + 1) for s in spelt) \
            + ["figures"] * any(solution_number(t, {n}) == n for t in figures)
        if len(why) > 1:
            agreed.setdefault(n, set()).update(why)
    for t in figures:
        read = clue_text.number_figures(t)
        if read.isdigit() and any(spelt_agrees(s, int(read) + 1) for s in spelt):
            agreed.setdefault(int(read), set()).update(("figures", "spelt"))
    if len(agreed) != 1:
        return []
    (n, why), = agreed.items()
    foot = max(feet, key=lambda w: w[2] - w[0])
    width, height = foot[2] - foot[0], foot[3] - foot[1]
    notes = [w for w in words if NOTE_LINE.search(str(w[4])) and w[3] < foot[1] and w[0] < foot[2] and w[2] > foot[0]]
    if not notes:
        return []
    top = max(w[1] for w in notes) - int(FOOTER_REACH * width)
    if top - height < 0:
        return []
    return [{"number": n, "leaf": leaf, "box": (int(foot[0]), int(top - height), int(foot[2]), int(top)),
             "fromFooter": sorted(why)}]


#: A Telegraph cryptic's ACROSS heading line, however garbled ("N6.1ff.if49 ACROSS", ".No. 18.3 U ACROSS", a bare "ACROSS").
TELEGRAPH_ACROSS_LINE = re.compile(r"(?i)a\w?[cr]\w{0,2}s\W*$")
TELEGRAPH_DOWN_LINE = re.compile(r"(?i)^\W*d[o0]wn\W*$")
#: How far (px) from the ACROSS line's top its DOWN line's top may lie, and the longest the ACROSS line may be.
TELEGRAPH_PAIR_Y = 40
TELEGRAPH_HEAD_LEN = 30


def quick_rows(lines):
    """[box] of each short printed line of `lines` that is a QUICK_CAPTION (the Quick's own caption)."""
    return [box_of(ws) for ws in lines if QUICK_CAPTION.search(" ".join(w[4] for w in ws)) and len(" ".join(w[4] for w in ws)) < 30]


def telegraph_loose_heading(lines):
    """(box, digits) of the topmost Telegraph cryptic heading of `lines` read loosely: a short line ending in an
    ACROSS-like word with a DOWN line at about its height to its right, over any QUICK_CAPTION and not under one
    (the Quick's own pair); else the box clue_block_heading finds over the clue block (digits ""); else None."""
    quick = quick_rows(lines)
    downs = [box_of(ws) for ws in lines if TELEGRAPH_DOWN_LINE.match(" ".join(w[4] for w in ws))]
    found = []
    for ws in lines:
        text = " ".join(w[4] for w in ws)
        if len(text) >= TELEGRAPH_HEAD_LEN or not TELEGRAPH_ACROSS_LINE.search(text) or QUICK_CAPTION.search(text):
            continue
        box = box_of(ws)
        if on_quick_row_or_under(box, quick):
            continue
        if any(abs(dn[1] - box[1]) <= TELEGRAPH_PAIR_Y and dn[0] > box[0] for dn in downs):
            head = re.split(r"(?i)a\w?[cr]\w{0,2}s\W*$", text)[0]
            found.append((box[1], box, re.sub(r"\D", "", head)))
    if found:
        _, box, digits = min(found)
        return box, digits
    box = clue_block_heading(lines, quick)
    return (box, "") if box else None


#: A heading number as one page reader read it, the "No" before it misread ("Ne.19,152") or lost.
TELE_HEAD_NUMBER = r"([\dTIl]\d?[,.\-\s]?\d{3})(?![\d,])"
#: A solution heading as a reader tore it: any 4-9 letter word, then "No", then the number ("SOLTONNO.18,115", "SOLUTTON No, 16,453");
#: the word must also read like "solution" (SUNDAY_HEAD_LIKE), so "Sunday No." or a name stands for nothing.
TELE_LOOSE_SOLUTION = re.compile(r"^\W*([a-z0-9]{4,9}?)\s*n[o0c]\W{0,3}\s*" + TELE_HEAD_NUMBER, re.IGNORECASE)


def tele_loose_heading(ws):
    """The number a solution heading in printed line `ws` prints (the day before's puzzle), else None."""
    for k in range(len(ws)):
        m = TELE_LOOSE_SOLUTION.match(" ".join(w[4] for w in ws[k:]))
        if m and SequenceMatcher(None, m.group(1).lower(), "solution").ratio() >= SUNDAY_HEAD_LIKE:
            figures = clue_text.number_figures(m.group(2))
            if figures.isdigit():
                return int(figures)
    return None


#: How far (px) left of the "COMPETITION" word the number line under it may start, and how far right it may reach.
TELE_PRIZE_LINE_LEFT, TELE_PRIZE_LINE_RIGHT = 250, 450

#: The date a competition line prints before its number ("OF OCT. 5", "OFAUG.31", "OF MARCH 9"): month word, then day of month.
TELE_PRIZE_LINE_DATE = re.compile(r"^\W*(?:[o0][fl]\W*\s*)?([a-z]{3,9})\W{0,3}\s*([\dTIl]{1,2})(?![\dTIl])", re.IGNORECASE)
_MONTH_PREFIXES = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")


def tele_prize_line_date(tail, year):
    """The date (in `year`; the Saturday's, so a January page may print December's: callers pass the page's date and the
    previous year is tried when the day lies later in the year than the page) a competition line `tail` prints, else None."""
    m = TELE_PRIZE_LINE_DATE.match(tail)
    if not m or m.group(1)[:3].lower() not in _MONTH_PREFIXES:
        return None
    figures = clue_text.number_figures(m.group(2))
    try:
        return datetime.date(year, _MONTH_PREFIXES.index(m.group(1)[:3].lower()) + 1, int(figures))
    except ValueError:
        return None


def no_paper_between(a, b):
    """Whether a day after `a` up to and including `b` is one the Telegraph printed no issue (Good Friday, 25 and 26 December):
    issues_between counts it as an issue, so a number counted across it is too high."""
    for k in range(1, (b - a).days + 1):
        day = a + datetime.timedelta(days=k)
        if (day.month, day.day) in ((12, 25), (12, 26)) or day == easter(day.year) - datetime.timedelta(days=2):
            return True
    return False


def easter(y):
    """Easter Sunday of year `y` (the Gregorian computus)."""
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    w = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * w) // 433
    month, n = divmod(h + w - 7 * m + 114, 31)
    return datetime.date(y, month, n + 1)


def tele_prize_line_numbers(lines, day):
    """{number} the puzzle of page date `day` has by each competition line in printed `lines`: a "SOLUTION COMPETITION" caption (a
    word like "solution" before one like "competition") with "OF OCT. 5-NO. 13,328" (TELEGRAPH_PRIZE_REST: the date of that
    Saturday's prize, then its number N) just under it, the line's words left or right of the caption's column ignored (the page
    readers run neighbouring columns' words into a line). The number is N + the issues from that Saturday to `day`
    (issues_between), the date read whole and a Saturday within two weeks before `day`; a line whose date does not read stands for
    nothing, and so does one with a day of no issue between (no_paper_between): the page's own heading numbers it."""
    found = set()
    for ws in lines:
        for k, w in enumerate(ws):
            # ("Solution COMPETITION" is one phrase of a reader's line, or two words)
            before = re.findall(r"\w+", " ".join(v[4] for v in ws[max(0, k - 1):k])) + re.findall(r"\w+", w[4])
            if not any(len(b) >= 8 and SequenceMatcher(None, b.lower(), "competition").ratio() >= SUNDAY_HEAD_LIKE
                       and re.match(r"s\w?[l1]ut", a, re.IGNORECASE) for a, b in zip(before, before[1:])):
                continue
            rest = sorted((v for other in lines for v in other if w[1] + 10 <= v[1] <= w[3] + TELEGRAPH_PRIZE_DROP
                           and w[0] - TELE_PRIZE_LINE_LEFT <= v[0] <= w[0] + TELE_PRIZE_LINE_RIGHT and v is not w), key=lambda v: v[0])
            for s in range(len(rest)):
                tail = ""
                for e in range(s, min(len(rest), s + 4)):
                    tail = (tail + " " + rest[e][4]).strip()
                    m = TELEGRAPH_PRIZE_REST.match(tail)
                    if m:
                        figures = clue_text.number_figures(m.group(1))
                        printed = next((x for x in (tele_prize_line_date(tail, day.year), tele_prize_line_date(tail, day.year - 1))
                                        if x is not None and x.weekday() == 5 and 0 < (day - x).days <= 14), None)
                        if figures.isdigit() and printed is not None and not no_paper_between(printed, day):
                            found.add(int(figures) + issues_between(printed, day))
                        break
    return found


#: A cryptic's heading row as a reader printed it: "No. 13,273" and ACROSS after it ("No.13,273 ACROSS", the lists' DOWN heading a
#: column right, or glued "No.13.1s9 ACRSS"). The number is TELE_HEAD_NUMBER's.
TELE_NUMBER_ACROSS = re.compile(r"\bN[o0]\W{0,3}\s*" + TELE_HEAD_NUMBER + r"\s*\W{0,2}[a4]cr\w{0,3}", re.IGNORECASE)


def tele_numbered_heads(lines, quick=()):
    """[(number, box)] of the cryptic heading rows in printed `lines`: a line holding "No. <number>" with ACROSS right after it (the
    number as clue_text.number_figures reads it, digits only), the box that of the ACROSS word (the word holding "No" and the number
    when the reader printed them as one), the row over every Quick caption in `quick` and not under one. The Quick's own ACROSS prints
    no number and the day before's solution heading no ACROSS, so only the cryptic's row matches."""
    heads = []
    for ws in lines:
        text = " ".join(w[4] for w in ws)
        m = TELE_NUMBER_ACROSS.search(text)
        if not m:
            continue
        figures = clue_text.number_figures(m.group(1))
        word = next((w for w in reversed(ws) if re.search(r"[a4]cr\w{0,3}\W*$", w[4], re.IGNORECASE)), None)
        if not figures.isdigit() or word is None:
            continue
        box = tuple(word[:4])
        if on_quick_row_or_under(box, quick):
            continue
        heads.append((int(figures), box))
    return heads


def tele_numbered_found(words, number, box, held=()):
    """[box] of the heading rows of the cryptic's lists one reader's `words` of the numbered band hold over title box `box` by more
    than its height: the "No. N ACROSS" rows (N `number`), else the ACROSS heading words of tele_pair_heads. A box starts where the
    lines under it start (list_left): the crop's left edge follows the box's. `held`: the page's own caption boxes
    (tele_page_captions) for a band that ends at the title box's top and so never holds the caption its heading row shares (the
    1999-2000 weekday's "Quick Crossword" stands level with the Quick's ACROSS, a few px under the box's top: 22 of 22 refused Quick
    sets, 12-11)."""
    lines = printed_lines(words)
    quick = quick_captions(lines) + list(held)

    def over(boxes):
        return [b for b in boxes if box[1] - b[3] > box[3] - box[1]]

    # The page prints two clue lists, each under its own ACROSS/DOWN pair: with no "No. N ACROSS" row, the cryptic's pair is the
    # one standing over the Quick's and not under one (the 1999-2000 weekday prints "Crossword No N" a row over its pair).
    heads = over([b for n, b in tele_numbered_heads(lines, quick) if n == number]) or over(tele_pair_heads(lines, quick))
    return [(list_left(words, b, box[1]), *b[1:]) for b in heads]


def list_left(words, head, foot):
    """The left of the clue column under heading box `head`: where the leftmost line of `words` crossing under its left edge
    starts, down to `foot`; `head`'s own left with none. The heading stands centred or indented over its list, and the gutter
    beside it may hold a rule the ink walk (tele_left_edge) stops short of: 1950-10-02 and 1958-10-11, the crop from the
    ACROSS word cut every clue number off the first column."""
    return min([w[0] for w in words if head[3] <= w[1] < foot and w[0] < head[0] < w[2]] + [head[0]])


def tele_pair_heads(lines, quick=()):
    """[box] of the cryptic's ACROSS heading words of printed `lines` (ACROSS_LINE, on no Quick caption's row and under none): one
    with a Quick caption in `quick` standing under it, or a DOWN heading on its own row to its right (the 1950s-60s lists over the
    grid, the Quick's ACROSS alone in the column beside it, and its caption not always read: 1958-10-11). The 1999-2000 weekday
    prints it beside its DOWN, on a row of its own under "Crossword No N"; the 1965-76 page prints it alone over the Quick's
    caption, its DOWN list under it."""
    words = [w for ws in lines for w in ws]
    downs = [w for w in words if TELE_DOWN_WORD.match(w[4])]
    heads = []
    for w in words:
        box = tuple(w[:4])
        if ACROSS_LINE.match(w[4]) and not on_quick_row_or_under(box, quick) \
                and (quick or any(d[0] > box[2] and d[1] < box[3] and d[3] > box[1] for d in downs)):
            heads.append(box)
    return heads


#: A word that is a clue list's DOWN heading and nothing else.
TELE_DOWN_WORD = re.compile(r"^\W*D[O0]WN\W*$", re.IGNORECASE)
#: NUMBERED_MISS (read-time only: no scan, solution or key reads it): tele_title_under_quick measures a title lying mid-list on the
#: cached WHOLE-PAGE reads, which are coarse, so a miss there is no evidence the lists start at the title: the 12-22 census of 1950s Telegraph
#: pages read before it (240 of the 364 lights "no reading laid a clue on it" with no line opening) found the window cut at the pinned title
#: box's top (a clue line, 78-127 px under the heading) with the lists' first clues 270-600 px over it, the "numbered" window never offered
#: (tele_title_under_quick False on 284 of 313 lights; tele_numbered_found finds the heading on the 5 of 6 pages whose strips over the
#: box are cached). A clues-above page whose layout is not the title over its grid is offered that window as the last alternate, and first
#: of them where its cached windows show the lists begin above them (window_first_opening). Kept only if it scores better (_read_best).
MID_OPENING = re.compile(r"\W{0,2}(\d{1,2})(?!\d)")


def window_first_opening(words):
    """The number the leftmost clue column of one cached window opens on (`words`: (x0, y0, x1, y1, text)): the leftmost x where
    OPEN_ROWS or more words open on a clue number within OPEN_ALIGN of it, their numbers not falling down the column
    (column_start's own measure of a column); None where no column shows."""
    opens = sorted((w[0], w[1], int(m.group(1))) for w in words for m in [MID_OPENING.match(str(w[4]))] if m)
    for x, _, _ in opens:
        col = sorted((y, n) for a, y, n in opens if 0 <= a - x <= OPEN_ALIGN)
        if len(col) >= OPEN_ROWS and [n for _, n in col] == sorted(n for _, n in col):
            return col[0][1]
    return None


#: A number a Sunday Times heading prints, as the readers give it ("2601", "2,601", "2 601").
#: A Sunday Times number's figures: four with a thousands mark possible ("2,601"), or three (the 1930s' 396..775: SUNDAY_THREE).
SUNDAY_FIGURES = r"(?:\d[,.\s]?\d{3}|\d{3})"
SUNDAY_LABEL_FIGURES = r"(?:\d[,.]?\d{3}|\d{3})"
SUNDAY_HEAD_NUMBER = re.compile(r"(?<![\d,.])(" + SUNDAY_FIGURES + r")(?![\d,])")
#: How like "crossword" a heading's word reads (SequenceMatcher ratio of its letters), "rossword", "CROSSWDRD", "Crosword".
SUNDAY_HEAD_LIKE = 0.7


def sunday_heading_blocks(words):
    """[[line, ...]] of `words`' printed lines, each with the lines near it on the page: those whose own top and foot lie
    within three of its heights of its own and that overlap it across or stand within four heights of it, so a heading the
    reader tore into "SUNDAYTIMES" over "rossword" and "No.2601" (their boxes overlapping, printed_lines giving each its own
    line) is one block."""
    lines = printed_lines(words)
    out = []
    for line in lines:
        b = box_of(line)
        h = max(b[3] - b[1], 1)
        group = [line]
        for other in lines:
            c = box_of(other)
            if other is not line and abs(c[1] - b[1]) <= 3 * h and abs(c[3] - b[3]) <= 3 * h \
                    and c[0] < b[2] + 4 * h and c[2] > b[0] - 4 * h \
                    and (c[0] < b[2] and c[2] > b[0] or abs(c[1] - b[1]) < h):
                group.append(other)
        out.append(group)
    return out


def sunday_headings_loose(words, want, slack):
    """[(number, box)] of the headings of `words` (a Gale Sunday Times page's cached reads) the strict parser missed: a block
    (sunday_heading_blocks) holding a word like "crossword" (SUNDAY_HEAD_LIKE, or holding "ossw") and a number within `slack`
    of `want`, and no word like "solution" (a solution heading is last week's)."""
    import difflib
    found = []
    for group in sunday_heading_blocks(words):
        toks = [w for line in sorted(group, key=lambda ln: (box_of(ln)[1], box_of(ln)[0])) for w in line]
        text = " ".join(str(w[4]) for w in toks)
        if re.search(r"solut|sol\w*\s+t[o0]", re.sub(r"[^a-z ]", "", text.lower())):
            continue
        letters = [re.sub(r"[^a-z]", "", str(w[4]).lower()) for w in toks]
        word = [w for w, t in zip(toks, letters)
                if "ossw" in t or len(t) >= 4 and difflib.SequenceMatcher(None, t, "crossword").ratio() >= SUNDAY_HEAD_LIKE]
        if not word:
            continue
        # ("No.460": the full stop of the label would bar the figures)
        for m in SUNDAY_HEAD_NUMBER.finditer(re.sub(r"\b(n[o0])\.(?=\d)", r"\1 ", text, flags=re.IGNORECASE)):
            n = int(re.sub(r"\D", "", m.group(1)))
            # the box: the heading's word and the words that spell its number, not the block's other lines
            digits = [w for w in toks if re.search(r"\d", str(w[4])) and re.sub(r"\D", "", str(w[4])) in str(n)]
            if abs(n - want) <= slack and digits:
                # the heading line only: the word and the number word nearest it
                near = min(digits, key=lambda w: abs(w[1] - word[0][1]) + abs(w[0] - word[0][2]))
                found.append((n, tuple(box_of([word[0], near]))))
    return found


def sunday_across_labels(words, want, slack):
    """[(number, box)] of the lines of `words` (a Gale Sunday Times page's cached reads) where the word "ACROSS" is followed,
    on its line, by a number within `slack` of `want` (a bare "No."/"No" word allowed between): the clue column's label the
    1976-2000 pages print with the puzzle's number, where the page's heading was lost to the reader. The box: that word and
    its number's."""
    found = []
    for line in printed_lines(words):
        toks = list(line)
        for i, w in enumerate(toks):
            text = " ".join(str(t[4]) for t in toks[i:i + 3])
            m = re.match(r"[^A-Za-z]*across\W{0,3}(?:n[o0]\W{0,3})?(" + SUNDAY_LABEL_FIGURES + r")(?!\d)", text, re.IGNORECASE)
            if not m:
                continue
            n = int(re.sub(r"\D", "", m.group(1)))
            if abs(n - want) <= slack:
                digits = [t for t in toks[i + 1:i + 3] if re.search(r"\d", str(t[4]))]
                found.append((n, tuple(box_of([w, digits[0]] if digits else [w]))))
    return found


#: The "ACROSS No. N" label as sunday_label_number reads it: four figures, the first clue's number perhaps run on after
#: them ("No.27569 Houses": 2756 over clue 9).
SUNDAY_LABEL_RUN = re.compile(r"[^A-Za-z]*across\W{0,3}(?:n[o0]\W{0,3})?(\d[,.]?\d{3})\d{0,2}(?![\d,.])", re.IGNORECASE)


def sunday_label_number(reads, want, slack=SUNDAY_TIMES_SLACK):
    """(number, box) the clue column's "ACROSS No. N" label of a Sunday Times page gives, or None. `reads` is {reader: the
    cached words (x0, y0, x1, y1, text) of its reading of the leaf}, a reader's several readings keyed "reader.tail".
    A label more than `slack` off `want` is another crossword's (1978-11-19 prints "ACROSS No. 1012" over the Mephisto
    beside "ACROSS No. 2799"). Both of two readers must give the number and no reading another near one: a label is one
    short line, and one reader alone misreads a figure of it often enough ("2755" for 2753)."""
    given, boxes = {}, {}  # number: the readers that read it, and the label's words
    for name, words in reads.items():
        for w in words:
            if "across" not in str(w[4]).lower():
                continue
            high = max(w[3] - w[1], 1)
            after = sorted((v for v in words if v is not w and v[0] >= w[0] and abs(v[1] + v[3] - w[1] - w[3]) <= high
                            and v[0] - w[2] <= 6 * high), key=lambda v: v[0])
            m = SUNDAY_LABEL_RUN.match(mend_misreads(" ".join(str(v[4]) for v in [w, *after[:2]])))
            if m:
                n = int(re.sub(r"\D", "", m.group(1)))
                if abs(n - want) > slack:
                    continue
                given.setdefault(n, set()).add(name.split(".")[0])
                label = [w, *[v for v in after[:2] if re.search(r"\d|n[o0]", str(v[4]), re.IGNORECASE)]]
                boxes.setdefault(n, (min(v[0] for v in label), min(v[1] for v in label),
                                     max(v[2] for v in label), max(v[3] for v in label)))
    if len(given) != 1:
        return None
    (number, readers), = given.items()
    return (number, boxes[number]) if len(readers) >= 2 else None


def cited_heading(cited, number, run, labelled):
    """Whether Gale's citation `cited` of a Sunday Times page names the heading over last week's solution, not the page's
    puzzle `number`: one under it, and the filed weekly run (`run`) or the page's ACROSS label (`labelled`) gives `number`."""
    return cited == number - 1 and number in (run, labelled)


def swapped_weeks(n, day, held):
    """Whether a weekly page of `day` printing No `n` is the second of two numbers the paper swapped: No n + 1 is filed a
    week before and No n - 1 two weeks before (1984: 3027 on 05-13, 3029 on 05-20, 3028 on 05-27)."""
    week = datetime.timedelta(days=7)
    return n not in held and held.get(n + 1) == day - week and held.get(n - 1) == day - 2 * week


def sunday_label_next(reads, title, run, filed=False):
    """(number, box) where the ACROSS label of `reads` (sunday_label_number) is one over `title`, the stored title, or
    None: the title is then the "CROSSWORD No. N" over last week's solution. The label is taken for no other
    difference (a page's second crossword prints its own, 1984-04-22 "ACROSS No. 1237" beside 3024), and not against
    `run`, the number the unbroken filed run leaves the date, where that is the title (1984-05-20: both readers 3029,
    the run and the title 3028). Nor where `filed`, a puzzle No `title` standing for the page's day: that file is for
    a repair to move, not for a reread to file beside."""
    if filed or run == title:
        return None
    got = sunday_label_number(reads, title)
    return got if got and got[0] == title + 1 else None


def sunday_heading_box(reads, number, box):
    """`box`, a Gale Sunday Times page's title box, cut to the words of its own "CROSSWORD No. `number`" line where it
    ran on into the next column ("CROSSWORD No. 2755 Crossword No. 2754: A.E...", 1978-01-08: 870 px for 285): the
    grid over that solution heading is then sought across the heading's width, not the grid and the clue column at once,
    which is no grid (every reading "no ACROSS and DOWN lists under the grid"). Only a box of one line over 1.5 times
    the words' width; else `box`. `reads` as sunday_label_number's."""
    x0, y0, x1, y1 = box
    best = None
    for words in reads.values():
        row = sorted((w for w in words if w[0] >= x0 - 30 and y0 - (y1 - y0) / 2 <= (w[1] + w[3]) / 2 <= y1 + (y1 - y0) / 2),
                     key=lambda w: w[0])
        for i, w in enumerate(row):
            if str(number) in re.sub(r"(?<=\d)[,. ](?=\d)", "", str(w[4])):
                head = [v for v in row[:i + 1] if w[1] <= (v[1] + v[3]) / 2 <= w[3]]  # its own line: not "Across:" under it
                if head[0][0] - x0 <= 60 and re.search(r"w[o0]rd", " ".join(str(v[4]) for v in head), re.IGNORECASE):
                    cut = (min(v[0] for v in head), min(v[1] for v in head),
                           max(v[2] for v in head), max(v[3] for v in head))
                    best = cut if best is None or cut[2] < best[2] else best
                break
    if best is None or x1 - x0 <= 1.5 * (best[2] - best[0]) or y1 - y0 > 1.8 * (best[3] - best[1]):
        return box
    return best


def sunday_no_labels(words, want, slack):
    """[(number, box)] of the places in `words` (a Gale Sunday Times page's cached reads) where a number within `slack` of
    `want` follows a word "No"/"No."/"ACROSS"/"Crossword"/"WORD" in a block of near lines (sunday_heading_blocks, so a number a
    line under its word counts): the heading the strict parser missed ("THE SUNDAY TIMES Crossword No 3840", "No.2601" over
    "ACROSS") or a label ("ACROSS 2231"). Not where the block holds a word like "solution" (last week's). The box: the
    number's word(s) and the label word before it."""
    found = []
    for group in sunday_heading_blocks(words):
        toks = [w for line in sorted(group, key=lambda ln: (box_of(ln)[1], box_of(ln)[0])) for w in line]
        text = " ".join(str(w[4]) for w in toks)
        if re.search(r"solut|sol\w*\s+t[o0]", re.sub(r"[^a-z ]", "", text.lower())):
            continue
        for m in re.finditer(r"(?:across|crossword|word|\bno)\W{0,3}(?:no\W{0,3})?(" + SUNDAY_LABEL_FIGURES + r")(?![\d,])", text, re.IGNORECASE):
            n = int(re.sub(r"\D", "", m.group(1)))
            digits = [w for w in toks if re.search(r"\d", str(w[4])) and re.sub(r"\D", "", str(w[4])) in str(n)]
            if abs(n - want) <= slack and digits:
                found.append((n, tuple(box_of(digits[:1]))))
    return found


def sunday_near_titled(found):
    """Whether Gale Sunday Times scan `found` holds a title scan() read (not a solution heading's) within the paper's slack of
    its date's number. A title further off is none (a clue's number after "Crossword", "2" of a split "No. 2 516": the page
    heading reader titles the page instead, and the near-date check still judges the number); pages the old test titled
    stay as they were, since their titles are near."""
    try:
        want = GALE_SUNDAY_TIMES.expected(datetime.date.fromisoformat(str(found.get("date"))))
    except ValueError:
        return any(not p.get("fromSolutions") for p in found.get("puzzles") or ())
    return any(not p.get("fromSolutions") and abs(p["number"] - want) <= GALE_SUNDAY_TIMES.slack
               for p in found.get("puzzles") or ())


#: The 2005-12 on heading "THE PRIZE Crossword" (by Quixote), its number "No 1024, 27 September 2009" a line of its own
#: right of it on the row or under it, a "by <setter>" line between; or "THE PRIZE CROSSWORD by Quixote No 826, 4 December 2005".
IOS_HEAD_PRIZE = re.compile(r"^\W*(?:t?he\s*)?prize\s*cr[o0]ss\s?w[o0]rd\W{0,3}(?:by\s*[A-Za-z]+\W{0,3})?"
                            r"(?:(?:n[o0]\W{0,3})?\s*(\d{3,4})(?!\d))?", re.IGNORECASE)
IOS_HEAD_NUMBER = re.compile(r"^\W*n[o0]\W{0,3}\s*(\d{3,4})(?!\d)\s*,?\s*(?:\d{1,2}\s*([A-Za-z]{3,9}))?", re.IGNORECASE)


def ios_headings_loose(words, day, want, slack):
    """[(number, box)] of the Independent on Sunday headings in `words` (a page reader's cached whole-page read) that
    indy_sunday_headings left unread, each within `slack` of `want`: the Beelzebub heading starting mid-line
    (IOS_HEAD_BEELZEBUB), and "The Prize Crossword" with its "No N, <date>" on its row right of it or just under it
    (IOS_HEAD_PRIZE, IOS_HEAD_NUMBER) or after its "by <setter>". A number line giving a month other than `day`'s is
    another day's. The box: the heading's words, with its number line's."""
    found = []
    lines = printed_lines(words)
    for ws in lines:
        for i in range(len(ws)):
            m = IOS_HEAD_BEELZEBUB.match(" ".join(str(w[4]) for w in ws[i:]))
            if m:
                n = number_digits(clue_text.digits_read(m.group(1)))
                if 0 < n and abs(n - want) <= slack:
                    found.append((n, box_of(ws[i:])))
                break
    for ws in lines:
        for i in range(len(ws)):
            text = " ".join(str(w[4]) for w in ws[i:])
            m = IOS_HEAD_PRIZE.match(text)
            if not m:
                continue
            box = box_of(ws[i:])
            n = int(m.group(1)) if m.group(1) else None
            if n is None:
                h = max(box[3] - box[1], 1)
                for v in lines:
                    vb = box_of(v)
                    nm = IOS_HEAD_NUMBER.match(" ".join(str(w[4]) for w in v))
                    if v is ws or not nm:
                        continue
                    beside = abs((vb[1] + vb[3]) / 2 - (box[1] + box[3]) / 2) <= h and 0 <= vb[0] - box[2] <= JOIN_REACH * h
                    below = box[3] - h / 4 <= vb[1] <= box[3] + 3 * h and vb[0] < box[2] and vb[2] > box[0]
                    if beside or below:
                        if nm.group(2) and nm.group(2).lower()[:3] != _INDY_MONTHS[day.month - 1][:3]:
                            continue
                        n, box = int(nm.group(1)), box_of(list(ws[i:]) + list(v))
                        break
            if n is not None and abs(n - want) <= slack:
                found.append((n, box))
            break
    return found


@functools.lru_cache(maxsize=None)
def ios_loose_rows():
    """The editions ios_titled titles off their cached reads (tools/data/ios_title.json), the only rows ios_stale holds
    for a rescan."""
    try:
        return frozenset(json.loads((Path(__file__).resolve().parent / "data" / "ios_title.json").read_text()))
    except (OSError, ValueError):
        return frozenset()


@functools.lru_cache(maxsize=None)
def sunday_loose_rows():
    """The editions sunday_titled titles off their cached reads (tools/data/sunday_loose_title.json and
    sunday_run_title.json, the second the weekly-run ones), the only rows sunday_stale holds for a rescan: the others' reads
    hold no heading or label it could take."""
    try:
        return frozenset(json.loads((Path(__file__).resolve().parent / "data" / "sunday_loose_title.json").read_text())) \
            | frozenset(json.loads((Path(__file__).resolve().parent / "data" / "sunday_run_title.json").read_text())) \
            | frozenset(json.loads((Path(__file__).resolve().parent / "data" / "sunday_implied_title.json").read_text()))
    except (OSError, ValueError):
        return frozenset()


#: A Guardian title as the OCR glues and splits it, read off the line with its spaces taken out: "Guardian CrosswordTVio
#: 21,133" (a word glued on, 1997-11-28), "Guardian C rosswor d No 21,341" (the word split, 1998-07-31): the word's letters,
#: up to six more, then the number's digits through the junk between them ("No 20 f 515").
GUARDIAN_SPELT = re.compile(r"cr\w{0,2}ss?\w{0,2}w\w{0,2}rd([A-Za-z]{0,6})\W{0,3}(\d(?:[\d\W]|[A-Za-z]{1,2}(?=\d))*)", re.IGNORECASE)
#: The lines a spelt title is not: the Quick's, a solution's label, an entry note, a double or bank holiday heading.
GUARDIAN_NOT_TITLE = re.compile(r"quick|s\w{0,2}ut|entr|send|double|bank|book|page", re.IGNORECASE)
#: The line that heads a Guardian puzzle's clues when its title was lost: "Set by Araucaria", "Across" a line under it.
GUARDIAN_SET_LINE = re.compile(r"^\W*set\s*by\s+[A-Za-z]", re.IGNORECASE)
GUARDIAN_ACROSS_LINE = re.compile(r"^\W*a\w?[cr]\w{0,2}s\W*$", re.IGNORECASE)
#: How far under its "Set by" line the "Across" heading stands (printed ~40-50 px under it on a 3300 px page), and the
#: box a lost title is taken to have stood in: this wide, over the line, a line's height clear of it.
GUARDIAN_ACROSS_REACH = (20, 120)
GUARDIAN_LOST_TITLE = (600, 45, 10)

#: How far (pixels) apart in height two OCR lines may start, and how far a line may stand right of the one before it (end to
#: start), for them to be one printed line the reader cut in two ("Guardian Crossi" | "word No 20,576").
ROW_JOIN_RISE, ROW_JOIN_GAP = 14, 90


def row_joined_lines(lines):
    """`lines` (lists of words) with each run of lines cut from one printed row (starting within ROW_JOIN_RISE of one
    another's height, each starting no more than ROW_JOIN_GAP right of where the one before ended) added as one line, left
    to right, after them."""
    boxes = [(box_of(ws), ws) for ws in lines if ws]
    out = list(lines)
    used = set()
    for i, (a, ws) in enumerate(boxes):
        if i in used:
            continue
        run, end, used_now = list(ws), a[2], [i]
        while True:
            nxt = [(b[0], j) for j, (b, _) in enumerate(boxes) if j not in used and j not in used_now
                   and abs(b[1] - a[1]) <= ROW_JOIN_RISE and 0 <= b[0] - end <= ROW_JOIN_GAP]
            if not nxt:
                break
            _, j = min(nxt)
            run += boxes[j][1]
            end = boxes[j][0][2]
            used_now.append(j)
        if len(used_now) > 1:
            used.update(used_now[1:])
            out.append(run)
    return out


def guardian_loose_titles(lines):
    """[(box, digits, setter)] of the Guardian titles of a leaf's `lines` read loosely: a short line holding "crossword"
    (GUARDIAN_SPELT, its spaces taken out) with the number's digits (4-6 of them), none of GUARDIAN_NOT_TITLE; else the
    "Set by" line (GUARDIAN_SET_LINE) with an "Across" line under it and a box over it (digits "")."""
    found = []
    for ws in row_joined_lines(lines):
        text = " ".join(w[4] for w in ws)
        squeezed = re.sub(r"\s+", "", text)
        m = GUARDIAN_SPELT.search(squeezed)
        if not m or len(text) > 60 or GUARDIAN_NOT_TITLE.search(text):
            continue
        digits = re.sub(r"\D", "", m.group(2))
        if 4 <= len(digits) <= 6:
            setter = FT_SETTER.search(text)
            found.append((box_of(ws), digits, setter.group(1).title() if setter else None))
    if found:
        return found
    for ws in lines:
        text = " ".join(w[4] for w in ws)
        box = box_of(ws)
        if len(text) > 30 or not GUARDIAN_SET_LINE.match(text):
            continue
        if any(GUARDIAN_ACROSS_LINE.match(" ".join(w[4] for w in v)) and GUARDIAN_ACROSS_REACH[0] <= box_of(v)[1] - box[1]
               <= GUARDIAN_ACROSS_REACH[1] and abs(box_of(v)[0] - box[0]) <= 60 for v in lines):
            width, up, gap = GUARDIAN_LOST_TITLE
            setter = FT_SETTER.search(text)
            found.append(((box[0], box[1] - up, box[0] + width, box[1] - gap), "", setter.group(1).title() if setter else None))
    return found[:1]


def _pairs(text):
    words = re.findall(r"[a-z]+", re.sub(r"-\s+", "", text.lower()))
    return list(zip(words, words[1:]))


def weekly_pairs(text):
    """The word pairs of the lines `text` ({leaf: lines}, leaf_lines') of a Guardian page's crossword leaves."""
    page = set()
    for lines in text.values():
        page.update(_pairs(" ".join(" ".join(w[4] for w in ws) for ws in lines)))
    return page


#: The figures each character of a title's number may stand for (a misread digit: "No.S.539" is 8,539 under the date's 8,541).
FT_FIGURES = {"S": "58", "s": "58", "§": "58", "B": "8", "O": "0", "o": "0", "I": "1", "l": "1", "G": "6", "Z": "2"}
#: The title's number as a misread line holds it: after "No", up to two characters, a separator that is not a comma
#: ("8;334", "S.539"), one extra digit ("6,3322").
_FT_MISREAD_NO = re.compile(r"(?i)\bn[o0]\W{0,3}\s*-?([\dSBOIlG§Z]{1,2})[,.?^;:'\s]?([\dSBOIlG§Z]{3})\d?(?![\dSBOIlG§Z])")


def ft_tolerant_lines(lines, want):
    """`lines` of a title band with each line holding an FT title or its number mended where the OCR misread it, to the
    form ft_headings reads (one word of the line's box): "PUZZEE"/"PUZALE" and "PUZZLE :No." as "PUZZLE No.", "NG"/"Na" as
    "No", "CROSSW" as "CROSSWORD" (a lone mark or digit after the title word dropped), "F.T: :" as "F.T.", the number's
    separator ("8;334"), letter ("S.539": the figure nearest `want`) or extra digit ("6,3322") mended, and a line "7,836 Set
    by X" given its "No." Other lines stand as read."""
    def figures(chars):
        best = None
        for combo in itertools.product(*(FT_FIGURES.get(c, c) for c in chars)):
            n = int("".join(combo))
            if best is None or abs(n - want) < abs(best - want):
                best = n
        return best

    def number(m):
        chars = m.group(1) + m.group(2)
        # A letter that stands for no figure (the pattern is case-blind): the line as read.
        if any(not (c.isdigit() or c in FT_FIGURES) for c in chars):
            return m.group(0)
        return f"No. {figures(chars):,}"

    out = []
    for ws in lines:
        text = " ".join(w[4] for w in ws)
        new = re.sub(r"(?i)\bF\.?\s?T\W{0,3}(?=\s*cross)", "F.T. ", text)
        new = re.sub(r"(?i)\bcrossw\b", "CROSSWORD", new)
        new = re.sub(r"(?i)^(\W*(?:[a-z.]+\s+){0,2}cross\s?word)\W*\w?\W*$", r"\1", new)
        new = re.sub(r"(?i)\bp[uv][a-z0-9]{2,4}(?=\W{0,3}\s*n[o0ag]\b)", "PUZZLE", new)
        new = re.sub(r"(?i)(puzzle)\W{1,3}(?=n[o0ag]\b)", r"\1 ", new)
        new = re.sub(r"(?i)(?<![a-z])n[ag](?=\W{0,3}\s*[\d'])", "No", new)
        new = _FT_MISREAD_NO.sub(number, new)
        new = re.sub(r"(?i)^(\W*)(\d)[,.;:']?(\d{3})\s+(?=s[eo]t\s+b[yv]\b)", lambda m: f"{m.group(1)}No. {m.group(2)},{m.group(3)} ", new)
        if new != text:
            ws = [(*box_of(ws), new)]
        out.append(ws)
    return out


#: A clue block: at least this many enumerations in a leaf's text (the page detector's own measure), a lone ACROSS and a lone DOWN line,
#: and clues running (median) this many words or more before their enumeration: a cryptic's surface runs to a sentence, a Quick's or
#: Concise's to two or three words (market tables print enumerations too, but never ACROSS and DOWN).
CLUE_BLOCK_ENUMS, CLUE_BLOCK_WORDS = 12, 4
_CLUE_ENUM = re.compile(r"[(（]\s*\d[\d,.\-\s]*[)）]")
_DOWN_LINE = re.compile(r"^\W*d[o0]wn\W*$", re.IGNORECASE)


def clue_block(lines):
    """The box of the topmost lone ACROSS line of a leaf's `lines` when they print one clue block (CLUE_BLOCK_*), else None. A
    leaf naming another puzzle (a Christmas page prints its own, unnumbered puzzle) or a Quick or Concise is none."""
    texts = [" ".join(w[4] for w in ws) for ws in lines if ws]
    across = [box_of(ws) for ws in lines if len(ws) == 1 and ACROSS_LINE.match(ws[0][4])]
    down = [ws for ws in lines if len(ws) == 1 and _DOWN_LINE.match(ws[0][4])]
    whole = " ".join(texts)
    if len(across) != 1 or not down or re.search(r"(?i)christm|(?:quick|concise)\W{0,3}cross", whole):
        return None
    clues = _CLUE_ENUM.split(whole)[:-1]
    if len(clues) < CLUE_BLOCK_ENUMS:
        return None
    words = sorted(len(re.sub(r"^\W*\d{1,2}\b", "", c).split()) for c in clues)
    return across[0] if words[len(words) // 2] >= CLUE_BLOCK_WORDS else None


#: The weekdays (Monday 0) whose solution heading is the day before's puzzle's (measured on the filed 1980-89 Gale FT pages
#: holding one title and a heading: puzzle minus heading is 1 on 662 of 664 Tuesday to Friday pages; a Saturday page also
#: prints the prize puzzle's solution (15 of 211 are 6), a Monday's heading is the Saturday's: neither is read).
FT_SOL_DAYS = (1, 2, 3, 4)
#: The word "Solution" of a run-on heading as the readers tear it ("SOLUTIO", "SOLUTIDN", "Solutions"): its first four letters and up to
#: three more. The number it heads must still be one the page's titles imply (run_on_solutions), so no other word is taken for it.
SOL_RUN_WORD = r"s[o0]lut[a-z]{0,3}"
#: What stands for the "No." between that word and its number when the readers garble it ("WO、", "ND.", "M6.", "-NO."): up to three letters.
SOL_RUN_NO = r"(?:[a-z]{1,3}\W{0,3}\s*)?"
#: How many puzzles before a Gale FT page's title the solutions it prints are, measured on the answers already read (12-06,
#: puzzle date against the edition its solution was read from): the day before's (1), the Saturday's prize a week on
#: (FT_SOL_WEEKS 1: 166 of 744) or a fortnight on (2: 578), and the Monday's prize a fortnight on (460), six issues a week
#: less the issues a holiday took (FT_SOL_HOLIDAY; the filed pages show 10, 11 and 12 under one title).
FT_SOL_WEEKS, FT_SOL_ISSUES, FT_SOL_HOLIDAY = (1, 2), 6, 2
FT_RUN_ON_LAGS = (1, *sorted({FT_SOL_ISSUES * w - s for w in FT_SOL_WEEKS for s in range(FT_SOL_HOLIDAY + 1)}))
#: "Solution" and its number glued or spaced, anywhere in a reader's word ("Solution12,187", "SOLUTION 12,187").
FT_SOL_RUN = re.compile(r"(?<![a-z])" + SOL_RUN_WORD + r"\W{0,2}\s*(\d{1,2}[,.?^]?\d{3})(?!\d)", re.IGNORECASE)
FT_SOL_WORD = re.compile(r"(?<![a-z])" + SOL_RUN_WORD + r"\W*$", re.IGNORECASE)
FT_SOL_FIGURES = re.compile(r"^\W{0,2}(\d{1,2}[,.?^]?\d{3})(?!\d)")


def run_on_solutions(lines, titles, lags, span, run=FT_SOL_RUN, word=FT_SOL_WORD, figures=FT_SOL_FIGURES):
    """[(number, box)] of each "Solution N" heading in `lines` (rows of (x0, y0, x1, y1, text), a reader's whole-page
    words) whose number is one of `lags` before one of `titles`, whatever stands after its number on the row: the
    page's next column runs on after a heading in the readers' rows ("Solution 12,187 Tel 020 7439 0747 ...",
    "Solution 10,642 Solution 10,631 returns, South"), which a strict heading (a number and nothing after it) refuses.
    `run` finds the word and its number glued in one word; `word` a word that is "Solution" alone, whose number (`figures`,
    matched to the one or two words after it: "SOLUTION" "No." "19,134") follows. The number must be one the page's own
    titles imply, so no other "Solution 12,345" in print counts. Boxes `span` wide, as the paper's headings'."""
    expected = {t - lag for t in titles for lag in lags}
    found = []
    for ws in lines:
        for k, w in enumerate(ws):
            m = run.search(w[4])
            last = k
            if not m and word.search(w[4]):
                for last in (k + 1, k + 2):
                    m = last < len(ws) and figures.match(" ".join(x[4] for x in ws[k + 1:last + 1]))
                    if m:
                        break
            if not m:
                continue
            n = number_of(m.group(1))
            if n in expected:
                found.append((n, centred(box_of(ws[k:last + 1]), span)))
    return found


def ft_run_on_solutions(lines, titles):
    """run_on_solutions of a Gale FT page: FT_RUN_ON_LAGS before a title, FT_SOLUTION_SPAN wide."""
    return run_on_solutions(lines, titles, FT_RUN_ON_LAGS, FT_SOLUTION_SPAN)


TELE_RUN_ON_LAGS = (1,)
TELE_RUN_NO = SOL_RUN_NO + r"(\d{1,2}[,.?^]?\d{3})(?![\d,])"
TELE_RUN = re.compile(r"(?<![a-z])" + SOL_RUN_WORD + r"\W{0,2}\s*" + TELE_RUN_NO, re.IGNORECASE)
TELE_RUN_FIGURES = re.compile(r"^\W{0,2}" + TELE_RUN_NO, re.IGNORECASE)


def tele_run_on_solutions(lines, titles):
    """run_on_solutions of a Gale Telegraph page: TELE_RUN_ON_LAGS before a title, TELEGRAPH_SOLUTION_SPAN wide."""
    return run_on_solutions(lines, titles, TELE_RUN_ON_LAGS, TELEGRAPH_SOLUTION_SPAN, TELE_RUN, FT_SOL_WORD, TELE_RUN_FIGURES)


#: The words of a two-line solution heading's first line, "Solution TO PUZZLE" (letters only), which its number line ("No. 954") follows.
SOLUTION_TO_PUZZLE = "solutiontopuzzle"


def solution_to_puzzle(words):
    """Whether `words` (a line's consecutive words) read as "Solution to Puzzle", its letters alone."""
    letters = re.sub(r"[^a-z]", "", " ".join(w[4] for w in words).lower())
    return len(letters) >= 12 and like(letters[:8], "solution") and like(letters, SOLUTION_TO_PUZZLE)


def solution_word(words):
    """Whether `words` are the lone word "Solution" (8-9 letters opening "solut": not "resolution", nor "position", which
    `like` takes for it), which a reader tore the heading's rest from (1969-11-12: "Solution" over "No. 1,115")."""
    text = " ".join(w[4] for w in words)
    letters = re.sub(r"[^a-z]", "", text.lower())
    return len(words) == 1 and len(letters) in (8, 9) and bool(re.match(r"\W*s[o0]lut", text, re.IGNORECASE)) and like(letters, "solution")


def solution_heading_words(ws, k):
    """The words of line `ws` from `k` that open a "Solution to Puzzle" heading, the fewest that read as it (the line goes on with
    the next column's words: "Solution TO PUZZLE" | "phone circuits.", which three words always took in and no heading read),
    else the lone word "Solution"; None where none does."""
    for n in (1, 2, 3):
        if solution_to_puzzle(ws[k:k + n]):
            return ws[k:k + n]
    return ws[k:k + 1] if solution_word(ws[k:k + 1]) else None


def solution_over_number(lines, expected):
    """[(number, box)] of each heading whose first line ends in words like "Solution to Puzzle" (the tail of a row the next column
    runs on from or after: 1966-76 Gale FT, 'Solution TO PUZZLE' over a centred 'No. 1,255') and whose number, one of `expected`
    (solution_number), is the "No N" words (NUMBER_UNDER) of a line under it across the heading's width (the first of them that reads),
    its middle under the heading's middle and its top within two heights under the heading's foot. The heading is the fewest words
    that read as it (solution_heading_words), whatever the line goes on with. solutions_over reads only a heading of one word
    ("The Solution") lying wholly above its number line, and solution_headings only a number on the heading's own line."""
    found = []
    for ws in lines:
        for k in range(len(ws)):
            tail = solution_heading_words(ws, k)
            if tail is None:
                continue
            head = box_of(tail)
            h = max(head[3] - head[1], 1)
            # (its number line may start inside the heading's own height: 1970-04-30, heading y 4333-4376, "No. 1,255" from 4362;
            # it is under the heading where its own middle is, 1970-05-08: heading 4361-4404, "No. 1,262" 4382-4427)
            under = sorted((u for u in lines if u is not ws and head[1] + head[3] < box_of(u)[1] + box_of(u)[3]
                            and box_of(u)[1] <= head[3] + 2 * h and box_of(u)[0] < head[2] and box_of(u)[2] > head[0]),
                           key=lambda u: box_of(u)[1])
            hit = False
            for u in under:
                # the first reading only: the line's last word alone and with nothing after it are one fragment
                # (each line under the heading in turn: the "No." of "No. 1,505" can be a line of its own, 1971-02-27)
                n = None
                for frag in (u[j:j + e] for j in range(len(u)) for e in (1, 2)):
                    fb = box_of(frag)
                    num = NUMBER_UNDER.match(" ".join(w[4] for w in frag))
                    n = num and fb[0] < head[2] and fb[2] > head[0] and solution_number(num[1], expected)
                    if n:
                        found.append((n, box_of(tail + frag)))
                        hit = True
                        break
                if n:
                    break
            # (only a heading that read ends the line: a word like "Solution" in a clue must not hide the heading further along it)
            if hit:
                break
    return found


def titled_solutions(span):
    """The `solutions_of` of run_on_added reading a page's solution headings by solution_headings (the loose "Solution to Puzzle
    No N" shape, mid-line or run on from a column, its number one SOLUTION_LAGS before a title of the leaf), boxes `span` wide (the headings' own, 0)."""
    def read(lines, titles):
        expected = {t - lag for t in titles for lag in SOLUTION_LAGS}
        found = solution_headings(lines, titles)
        have = {n for n, _ in found}
        found += [(n, b) for n, b in solution_over_number(lines, expected) if n not in have]
        return [(n, centred(b, span) if span else b) for n, b in found]
    return read


def tele_prize_whole_headings(lines, titles):
    """telegraph_prize_headings, but a second line that starts above the first line's foot counts when it starts under the
    heading's own vertical middle. The 1990s Gale boxes are ~32 px tall and the two lines of "PRIZESolution Of" (top 3558,
    foot 3590) and "APRIL24-No.20,920" (top 3578) overlap by 12 px, which telegraph_prize_headings' flat 10 px allowance
    refused (12-06 gap audit: 62 of 159 Saturday prize puzzles of 1986-99 whose Monday page's cached words hold the whole heading
    read it so, 35 of them only so). A separate function: an edit of telegraph_prize_headings moves every Gale Telegraph scan
    key (scan() reaches it), this one is reached from scan_anywhere only."""
    want = {t - lag for t in titles for lag in TELEGRAPH_PRIZE_LAGS}
    found = []
    for ws in lines:
        for k in range(len(ws)):
            if not re.search(r"(?i)s\w?[l1]ut", ws[k][4]):
                continue
            text = ""
            for j in range(k, min(len(ws), k + 4)):
                text = (text + " " + ws[j][4]).strip()
                if not TELEGRAPH_PRIZE.search(text):
                    continue
                head = ws[k:j + 1]
                bottom = max(w[3] for w in head)
                above = min(bottom - 10, (min(w[1] for w in head) + bottom) / 2)
                under = [w for w in ws if w not in head and above <= w[1] <= bottom + TELEGRAPH_PRIZE_DROP]
                rests = [ws[j + 1:]] + ([under] if under else []) + \
                    [other for other in lines if other is not ws and other
                     and above <= min(w[1] for w in other) <= bottom + TELEGRAPH_PRIZE_DROP]
                for rest in rests:
                    for s in range(len(rest)):
                        tail = ""
                        for e in range(s, min(len(rest), s + 4)):
                            tail = (tail + " " + rest[e][4]).strip()
                            m = TELEGRAPH_PRIZE_REST.match(tail)
                            if not m:
                                continue
                            read = clue_text.number_figures(m.group(1))
                            if read.isdigit() and int(read) in want:
                                found.append((int(read), centred(box_of(head + rest[s:e + 1]), TELEGRAPH_SOLUTION_SPAN)))
                            break
                break
    return found


def ft_djvu_solutions(lines, titles, weekday):
    """[(number, box)] of each solution heading in `lines` (an archive.org FT leaf's text lines) that the generic
    solution_at reads (a misspelt word or "Puzzle": "Solution to Puz/lc No. 5,039", "Solution to Punk No. 5,957"; a number
    torn or specked: "No. 2^05", "No. &176", "No. 3,254" for 5,254, which solution_number repairs to the one number the page's
    titles imply) as a number FT_SOL_DAYS' day before a title (any other weekday: FT_RUN_ON_LAGS before one), the box
    FT_SOLUTION_SPAN wide as ft_headings'."""
    expected = {t - lag for t in titles for lag in ((1,) if weekday in FT_SOL_DAYS else FT_RUN_ON_LAGS)}
    found = []
    for ws in lines:
        k = 0
        while k < len(ws):
            end = solution_at(ws, k, expected)
            if end is None:
                k += 1
                continue
            n, j = end
            found.append((n, centred(box_of(ws[k:j + 1]), FT_SOLUTION_SPAN)))
            k = j + 1
    return found


def indy_day_solutions(lines, titles):
    """independent_day_solutions of a page with one to three titles (the scan's own limit), else none."""
    return independent_day_solutions(lines, titles) if 1 <= len(titles) <= 3 else []


LATTICE_RULE = 36
LATTICE_JOIN = (5, 11, 21, 31)
LATTICE_SHARE = (0.08, 0.4)
#: LATTICE_APART: the dilations (LATTICE_JOIN's smaller) cited_box tries on a page where neither lattice_blocks nor closed_lattice_blocks
#: finds a block: a grid printed hard against another (a Gale Telegraph's Quick grid under the cryptic's, its frame a few pixels below) is
#: joined to it by the least of LATTICE_JOIN into one patch that is no square (1940-57 Telegraph pages ended "no puzzle" though their
#: number was pinned). The Quick's grid then stands alone as a block too, so only a block read as a CRYPTIC_GRID is taken (apart_blocks):
#: where the cryptic's own is not found, the Quick's 13x13 is never titled in its place.
LATTICE_APART = (1, 3)
CRYPTIC_GRID = (15, 15)


def lattice_blocks(img, joins=None):
    """[box] of each block of ruled lines on page `img` that is a crossword's lattice: a square (squared) a share LATTICE_SHARE of the
    page's width, boxed at its rules' own ink. Each dilation of LATTICE_JOIN (at SCAN_WIDTH, the page's scale) joins the rules' broken
    pieces; a block found at a smaller dilation stands once (a later one overlapping it is its looser box). Top-left first. `joins` names
    other dilations (LATTICE_APART)."""
    import numpy as np
    cv2 = ocr_clues.capped_cv2()
    s = img.width / SCAN_WIDTH
    gray = np.asarray(img.convert("L"), dtype=np.uint8)
    ink = (gray < trove_grid.otsu(gray[::4, ::4])).astype(np.uint8)
    rule = max(20, int(round(LATTICE_RULE * s)))
    rules = cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((1, rule), np.uint8)) \
        | cv2.morphologyEx(ink, cv2.MORPH_OPEN, np.ones((rule, 1), np.uint8))
    out, tried = [], set()
    for join in joins or LATTICE_JOIN:
        k = int(round(join * s)) | 1
        n, lab, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate(rules, np.ones((k, k), np.uint8)), connectivity=8)
        for i, (x, y, w, h, _) in enumerate(stats.tolist()):
            if i == 0 or not squared(w, h) or not LATTICE_SHARE[0] * img.width <= w <= LATTICE_SHARE[1] * img.width:
                continue
            if any(min(x + w, b[2]) - max(x, b[0]) > 0.5 * w and min(y + h, b[3]) - max(y, b[1]) > 0.5 * h for b in out):
                continue
            ys, xs = np.nonzero(rules[y:y + h, x:x + w] & (lab[y:y + h, x:x + w] == i))
            if not len(xs):
                continue
            box = (x + int(xs.min()), y + int(ys.min()), x + int(xs.max()) + 1, y + int(ys.max()) + 1)
            if box in tried:
                continue
            tried.add(box)
            if squared(box[2] - box[0], box[3] - box[1]) and box_lattice(img, box):
                out.append(box)
    return sorted(out, key=lambda b: (b[1], b[0]))


def apart_blocks(img):
    """[box] of the blocks lattice_blocks finds at LATTICE_APART whose crop trove_grid reads as a CRYPTIC_GRID."""
    import io
    out = []
    for box in lattice_blocks(img, LATTICE_APART):
        buf = io.BytesIO()
        img.crop(box).convert("L").save(buf, "PNG")
        buf.seek(0)
        grid, _ = trove_grid.read_grid(buf)
        if grid and (len(grid), len(grid[0])) == CRYPTIC_GRID:
            out.append(box)
    return out


def lattice_paper(paper):
    """Whether `paper` is one lattice_titled looks over: a Gale paper (its pages are whole newspaper pages a small crossword block
    can stand on) other than the Times, whose pages scan_anywhere's own rescans (SMALL_TITLE, FOOTER_TITLE, ...) already go over."""
    return paper.item.pattern.startswith("Gale") and paper is not GALE


def gale_clue_block(reads):
    """The box of the clue block the whole-page reads `reads` (a list of word lists, one per page reader) print, or None. As
    clue_block (CLUE_BLOCK_ENUMS enumerations, clues of median CLUE_BLOCK_WORDS words, a DOWN line, no Christmas, Quick/Concise or Prize Financial
    heading) but on a whole newspaper page's lines, whose readers tear the column's head: the box is the one lone ACROSS line
    when a read has one; a read with none (a Gale FT's "1 Firm support ACROSS", the heading and the first clue in a line) takes the
    ACROSS word of any line when it is the only one; a read with two lone ACROSS lines or two ACROSS words (two puzzles) is none. The first read giving a box wins."""
    for words in reads:
        lines = printed_lines(words)
        whole = " ".join(w[4] for ws in lines for w in ws)
        lone = [box_of(ws) for ws in lines if len(ws) == 1 and ACROSS_LINE.match(ws[0][4])]
        anywhere = [tuple(w[:4]) for ws in lines for w in ws if ACROSS_LINE.match(w[4])]
        if len(lone) > 1 or not (lone or len(anywhere) == 1) or re.search(r"(?i)christm|(?:quick|concise|financial)\W{0,3}cross", whole) \
                or not any(_DOWN_LINE.match(w[4]) for ws in lines for w in ws):
            continue
        clues = _CLUE_ENUM.split(whole)[:-1]
        if len(clues) < CLUE_BLOCK_ENUMS:
            continue
        counts = sorted(len(re.sub(r"^\W*\d{1,2}\b", "", c).split()) for c in clues)
        if counts[len(counts) // 2] >= CLUE_BLOCK_WORDS:
            return lone[0] if lone else anywhere[0]
    return None


#: How like the cited number's figures a heading's must read to be that number's heading (SequenceMatcher ratio): a misread digit
#: or one figure more or less ("5478" read "54178", "9154" for 9153) stands, another number does not.
CITED_FIGURES_LIKE = 0.75
#: A title line's words: "CROSSWORD PUZZLE No. 2,341", "TO-DAY'S CROSSWORD PUZZLE", "Daily Telegraph Crossword Puzzle No. 3,616"; and
#: its figures after "No".
CITED_TITLE_WORDS = re.compile(r"cr[o0]ss\s?w[o0]rd|puzz", re.IGNORECASE)
CITED_TITLE_NUMBER = re.compile(r"n[o0x]\W{0,3}\s*([\dTIlSO][\dTIlSO,.\s]{1,7}[\dTIlSO])", re.IGNORECASE)
CITED_NOT_TITLE = re.compile(r"solution|yesterday|quick|concise|winners|prize\W{0,3}comp", re.IGNORECASE)
#: A title with no "No" before its figures, the FT Saturday's "CROSSWORD 13,O31 SET BY MUDD" (an O for a nought, the words run
#: together at times): the figures stand between the title word and "set by", so a winners' list line ("Crossword 13,019: M Baylor")
#: and a prize form's ("marked Crossword 13,031 on the envelope") are none.
CITED_TITLE_BARE = re.compile(r"cr[o0]ss\s?w[o0]rd\W{0,3}\s*([\dTIlSO][\dTIlSO,.\s]{1,7}[\dTIlSO])\s*set\s*by", re.IGNORECASE)
#: The title of a puzzle of another series that shares the page ("POLYMATH 493 SET BY FALCON" beside "CROSSWORD 13,031 SET BY MUDD",
#: every FT Saturday 2005-10): the name, its number and "set by". The block that title heads is that series' puzzle, never the
#: cited one's (other_series_titles, other_headed, other_series_grid).
OTHER_SERIES_TITLE = re.compile(r"\b(polymath)\W{0,3}[\dTIlSO,.]{1,6}\s*set\s*by", re.IGNORECASE)
#: A figure's look-alikes in a heading's number, read as the figures they stand for.
FIGURE_LIKE = str.maketrans("OoIlS", "00115")


def cited_placed(n, day, held, paper):
    """(number, None) a cited number `n` (vouched by the neighbouring issues) files as for `day`, or (None, why): not the number of a
    puzzle filed for another day. Its order among the filed ones and its step with them are telegraph_number_off's / ft_count_off's."""
    if n in held and held[n] != day:
        return None, f"No {n} is already filed for {held[n]}, not {day}"
    return n, None


def cited_figures_agree(digits, number):
    """Whether a heading's `digits` read as cited `number`'s figures, loosely (CITED_FIGURES_LIKE)."""
    digits = re.sub(r"\D", "", (digits or "").translate(FIGURE_LIKE))
    return len(digits) >= 2 and SequenceMatcher(None, digits, str(number)).ratio() >= CITED_FIGURES_LIKE


def other_series_titles(reads):
    """[(box, name)] of each line of the cached whole-page `reads` that is the title of another series' puzzle (OTHER_SERIES_TITLE): a
    page that prints two crosswords (the FT Saturday's Polymath left of the cryptic) holds the one's title over its own block."""
    out = []
    for words in reads:
        for ws in printed_lines(words):
            m = OTHER_SERIES_TITLE.search(" ".join(w[4] for w in ws))
            if m:
                out.append((box_of(ws), m.group(1).lower()))
    return out


def box_gap(a, b):
    """How far apart boxes `a` and `b` stand (0 where they meet)."""
    return math.hypot(max(a[0] - b[2], b[0] - a[2], 0), max(a[1] - b[3], b[1] - a[3], 0))


def other_headed(blocks, titles, bands_of):
    """{block: name} of the lattice `blocks` another series' title heads: each of `titles` ([(box, name)], other_series_titles) heads
    the one block it stands in a title band of (`bands_of(block)`) that is nearest to it, none where it stands in no block's bands."""
    out = {}
    for box, name in titles:
        near = [(box_gap(box, tuple(g)), tuple(g)) for g in blocks if any(box_within(box, band) for band in bands_of(g))]
        if near:
            out[min(near)[1]] = name
    return out


def cited_headings(lines, number):
    """[(box, kind, agrees)] the headings printed `lines` hold: the Telegraph's cryptic row "No. N ACROSS" (telegraph_loose_heading; kind
    "across") and a title line "CROSSWORD PUZZLE No. N" (kind "title", the figures none when the page prints none); `agrees` whether
    the figures read as cited `number`'s."""
    out = []
    found = telegraph_loose_heading(lines)
    if found is not None and found[1]:
        out.append((found[0], "across", cited_figures_agree(found[1], number)))
    elif found is not None:
        out.append((found[0], "across", False))
    # CITED_WINDOWS: the heading as the tail of a line the column before it ran into ("strip and the Gulf of Akaba. Mr. No. 9711 ACROSS"),
    # which telegraph_loose_heading's short-line rule drops: its figures are the tail's, a DOWN line at its height beside it.
    quick = quick_rows(lines)
    downs = [box_of(ws) for ws in lines if TELEGRAPH_DOWN_LINE.match(" ".join(w[4] for w in ws))]
    for ws in lines:
        if len(" ".join(w[4] for w in ws)) < TELEGRAPH_HEAD_LEN:
            continue
        tail = clue_text.heading_tail([w[4] for w in ws], TELEGRAPH_HEAD_LEN)
        if tail is None:
            continue
        box = box_of(ws[tail[0]:])
        if not on_quick_row_or_under(box, quick) and any(abs(dn[1] - box[1]) <= TELEGRAPH_PAIR_Y and dn[0] > box[0] for dn in downs):
            out.append((box, "across", cited_figures_agree(tail[1], number)))
    for ws in lines:
        text = " ".join(w[4] for w in ws)
        if not CITED_TITLE_WORDS.search(text) or CITED_NOT_TITLE.search(text) or len(text) > 80:
            continue
        m = CITED_TITLE_BARE.search(text) or CITED_TITLE_NUMBER.search(text)
        figures = clue_text.number_figures(m.group(1)) if m else ""
        out.append((box_of(ws), "title", bool(figures) and cited_figures_agree(figures, number)))
    return out


def title_over_box(block, img):
    """A title box over lattice `block` when the page prints none: a line's height, as wide as the block, standing just clear over it
    (locate_grid wants a grid wholly under its title)."""
    h = max(24, img.width // 90)
    return (block[0], max(0, block[1] - 8 - h), block[2], max(1, block[1] - 8))


def box_within(box, band):
    """Whether the middle of `box` lies in `band` (both (x0, y0, x1, y1))."""
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return band[0] <= cx <= band[2] and band[1] <= cy <= band[3]


def block_cut(words, band):
    """Whether the heading clue_block_heading puts over the printed `words` of `band` ((x0, y0, x1, y1)) stands on the band's top edge: the
    first clue line it heads is no more than a line under the band's top, so the clue block runs on over the band (its first lines are in
    the band over it) and the box is a clue line's, not the block's heading. False where no run of clue counts gives a box."""
    words = [w for w in words if len(w) >= 5]
    if len(words) < 2:
        return False
    lines = printed_lines(words)
    box = clue_block_heading(lines, quick_rows(lines))
    return box is not None and box[3] + 5 - band[1] < window_measure(words)[0]


def cut_band_lines(read, band):
    """The printed lines of `band` read by `read(box) -> words` joined with the bands directly over it (the band's own width and height)
    for as long as the clue block runs to the top edge (block_cut): one more band a time, to the first gap over the block's first line or
    the page top (a band reaching y 0 is the last). `read` is cited_box's band_words of one reader."""
    words = list(read(band))
    top = tuple(band)
    while top[1] > 0 and block_cut(words, top):
        up = (top[0], max(0, top[1] - (top[3] - top[1])), top[2], top[1])
        more = list(read(up))
        if not more:
            break
        words = more + words
        top = (top[0], up[1], top[2], top[3])
    return printed_lines(words)


#: A heading that is not the cryptic's: the Quick's ("Yesterday's Quick Solution").
CITED_NOT_SOLUTION = re.compile(r"qu[il1]ck|q\w{2}ck|yester|y\w{3}rd", re.IGNORECASE)
#: A prize heading's words ("SOLUTION COMPETITION OF APRIL 4-5", "PRIZE SOLUTION"): the Saturday prize's solution, TELEGRAPH_PRIZE_DAYS on.
CITED_PRIZE_WORD = ("competition", "prize")


def cited_solution_word(text):
    """Whether `text` reads as the word "solution" (its first eight letters, so "SOLUTIONNo.10.501" does; "resolution" does not)."""
    word = re.sub(r"[^a-z]", "", text.lower())[:8]
    return len(word) >= 5 and not word.startswith("re") and like(word, "solution")


def cited_prize_dated(day):
    """Whether a prize heading on the page of `day` can be numbered by date: TELEGRAPH_PRIZE_DAYS before it is a Saturday, the prize
    puzzle's day (1935-05-24's report of No. 2,997 is nine days after a Wednesday, and was taken for that day's 2994)."""
    return (day - datetime.timedelta(days=TELEGRAPH_PRIZE_DAYS)).weekday() == 5


def cited_prize_heading(words, grid):
    """The nearest line over `grid` ((x0, y0, x1, y1)), in its column, that says "competition" or "prize" and prints a number of three
    or more figures ("Prize Competition No. 2,997", over the winners' names and the solution's own heading); "" when none does."""
    slack = (grid[2] - grid[0]) / 4
    over = [w for w in words if grid[0] - slack <= (w[0] + w[2]) / 2 <= grid[2] + slack and w[3] <= grid[1] + 4]
    found = []
    for ln in printed_lines(over) if over else []:
        text = " ".join(w[4] for w in ln)
        said = any(like(re.sub(r"[^a-z]", "", w.lower()), m) for w in text.split() for m in CITED_PRIZE_WORD)
        if said and re.search(r"\d[,.\s]?\d\d", text) and not CITED_NOT_SOLUTION.search(text):
            found.append((max(w[3] for w in ln), text))
    return max(found)[1] if found else ""


def cited_heading_number(texts, evidence, number, printed_only=False):
    """The number a solution heading (its words as each reader read them over the grid, `texts`) is of: the figures printed when a reader
    read them clean as one of the paper's measured lags before `number` (all such readers agreeing), else `evidence`
    (cited_evidence_number) when no reader printed figures that disagree with it (cited_figures_agree), no figures read at all being no
    disagreement; with no evidence, the one number solution_number repairs the figures to, among SOLUTION_LAGS before `number`. None where
    it cannot be pinned. `printed_only`: none but figures read clean (a prize box no date pins, cited_prize_dated)."""
    lags = SOLUTION_LAGS + HOLIDAY_LAGS + TELEGRAPH_PRIZE_LAGS + (PRIZE_LAG,)
    runs = []
    for text in texts:
        found = [re.sub(r"\D", "", r) for r in re.findall(r"\d(?:[\d,.\s]*\d)?", text)]
        found = [f for f in found if len(f) >= 3]
        runs.append(max(found, key=len) if found else "")
    clean = {int(r) for r in runs if r.isdigit() and number - int(r) in lags}
    if len(clean) == 1:
        return clean.pop()
    if clean or printed_only:
        return None
    if evidence is not None:
        return evidence  # (figures read clean as no number a lag before are a misread of it: the heading is the issue before's)
    expected = {number - lag for lag in SOLUTION_LAGS}
    read = {solution_number(r, expected) for r in runs if r}
    return read.pop() if len(read) == 1 and None not in read else None


def title_over_paper(paper):
    """`paper` read with its clue lists under its grid (clues_above off): a copy, the one Paper never changed."""
    import copy
    other = copy.copy(paper)
    other.clues_above = False
    return other


#: The last puzzle number the title prints without a thousands comma.
SMALL_TOP = 1099
#: How far a small title's number may stray from times1930_expected_number's (the Gale pages skip a few more
#: closed days than TIMES_1930_CLOSED holds).
SMALL_SLACK = 12
#: The 1930-33 title as the OCR reads it, its words often run together ("THETIMESCROSSWORDPUZZLENo.357"): a
#: 1-3 digit number, not the head of a "1,041".
TITLE_SMALL = re.compile(r"cross\s?w[o0]rd\W{0,3}\s*p\w{2,5}\W{0,3}\s*n[o0x]\W{0,3}\s*(\d{1,4})(?![\d,]|\.\d)", re.IGNORECASE)
#: "SOLUTION OF PUZZLE No. 356", under the clues.
SOLUTION_SMALL = re.compile(r"^\W*(?:\S{1,2}\s+)?s[o0]luti[o0]n\s*(?:[o0][fpv]|t[o0])\s*p\w{2,5}\W{0,3}\s*[nx][o0x]\W{0,3}\s*(\d{1,4})(?![\d,]|\.\d)(?!\W{0,3}\s*w[il1]{2})",
                            re.IGNORECASE)
#: The footer under the clues: "Solution of puzzle No. 357, will appear in The Times to-morrow", the puzzle on
#: its page in figures.
FOOTER_SMALL = re.compile(r"s[o0]luti[o0]n\s*[o0][fpv]\s*p\w{2,5}\s*n[o0x]\W{0,3}\s*(\d{3,4})\W{0,3}\s*w[il1]{2}", re.IGNORECASE)
#: The printed heading with "SOLUTION OF" lost to a misread or a column break ("PUZZLE No.60", "ZZLE NO. 29",
#: "UZZLENo.574"; the small capitals only, so not the footer's "puzzle No. 75, will appear"), its number maybe
#: split by a space ("No. 3 25" for 325). 11-16: 44 Gale Times pages of 1930-32 had no heading small_titles
#: took (no "SOLUTION OF" in either read, or only one read of it), their title unread.
HEADING_FRAGMENT = re.compile(r"P?U?Z?ZL[EN]\W{0,3}\s*[NX][O0]?\W{0,3}\s*([\dSGBOIlTZ]{1,4})(?:\s([\dSGBOIlTZ]{1,3}))?(?![\dSGBOIlTZ,]|\.\d)(?!\W{0,3}\s*W[IL1]{2})")
#: The figures each letter of a heading's number may stand for ("S" is a 5 or an 8: "1S6" for 186, "5S3" for 583).
HEADING_ALTS = {"S": "58", "G": "6", "B": "8", "O": "0", "I": "1", "l": "1", "T": "7", "Z": "2"}
#: How far a heading's number plus one may stray from the date's number when only one read gives it (drift runs
#: -3 to -7 in 1932: the pages skip more closed days than TIMES_1930_CLOSED holds).
SMALL_LONE = 8


def heading_figures(digits, want):
    """The number the heading's `digits` (figures and the letters HEADING_ALTS names) read as that puts
    number + 1 nearest `want`: ("1S6", 187) is 186."""
    best = None
    for combo in itertools.product(*(HEADING_ALTS.get(c, c) for c in digits)):
        n = int("".join(combo))
        if best is None or abs(n + 1 - want) < abs(best + 1 - want):
            best = n
    return best


#: A word of a title's "THE TIMES", ahead of its "Crossword".
TITLE_LEAD =re.compile(r"\W*(?:t[hb]?[eo]|t[il1]m\w{0,4})\W*$", re.IGNORECASE)


def small_titles(reads, day, leaf):
    """([{"number", "leaf", "box"}], [{"number", "leaf", "box"}]) of the title and the solution headings of a
    1930-33 Gale Times leaf read from its page readers' `reads` (lists of (x0, y0, x1, y1, text) words):
    a title (TITLE_SMALL) within SMALL_SLACK of the number `day` implies (times1930_expected_number) that at
    least two prints back: reads of the title, of the footer's figures (FOOTER_SMALL), of a solution heading
    (SOLUTION_SMALL) one SOLUTION_LAGS before it; one title only (the best backed, none on a tie). Its solution
    headings are those SOLUTION_LAGS before it. The boxes are the first read's. With no such title, ([], the
    heading) of the one solution heading two reads give, a day before the date's number, that no footer
    figures name another puzzle than (the title unread, boxed over the grid by solution_titled)."""
    want = times1930_expected_number(day)
    titles, sols, feet = {}, {}, {}
    for words in reads:
        lines = printed_lines(words)
        lines += [ln[k:] for ln in lines for k in range(1, len(ln)) if HEADING_START.match(ln[k][4])]
        # A title set on two lines ("THE TIMES SCrossword" over "PUZZLE No.382"): the pair is one line.
        lines += [a + b for a, b in zip(lines, lines[1:])
                  if re.search(r"cross\s?w\S*$", " ".join(str(w[4]) for w in a), re.IGNORECASE)
                  and 0 <= b[0][1] - a[0][3] <= 2 * (a[0][3] - a[0][1])]
        seen = set()
        for ws in lines:
            text = " ".join(str(w[4]) for w in ws).replace("$", "S")
            heading = SOLUTION_SMALL.match(text)
            num = int(heading[1]) if heading else None
            hits = []
            t = None if heading else TITLE_SMALL.search(text)
            if not t:  # a heading's "PUZZLE No. 60" without its "SOLUTION OF", or its number split by a space
                frag = HEADING_FRAGMENT.search(text)
                if frag:
                    a, b = frag[1], frag[2] or ""
                    f = heading_figures(a, want)
                    if b and abs(heading_figures(a + b, want) + 1 - want) < abs(f + 1 - want):
                        f = heading_figures(a + b, want)
                    if num is None or abs(f + 1 - want) < abs(num + 1 - want):
                        num = f
            if num is not None:
                hits.append((sols, num, 0))
            hits += [(feet, int(m[1]), 0) for m in [FOOTER_SMALL.search(text)] if m]
            if t:  # the title's box opens on the "THE TIMES" ahead of "Crossword"
                at = [len(" ".join(str(w[4]) for w in ws[:j])) + (j > 0) for j in range(len(ws))]
                k = max([j for j, a in enumerate(at) if a <= t.start()] or [0])
                while k > 0 and TITLE_LEAD.match(str(ws[k - 1][4])):
                    k -= 1
                hits.append((titles, int(t[1]), k))
            for table, n, k in hits:
                if (id(table), n) not in seen:
                    seen.add((id(table), n))
                    table.setdefault(n, []).append(box_of(ws[k:]))
    backed = {n: len(titles.get(n, ())) + len(feet.get(n, ())) + sum(len(sols.get(n - lag, ())) for lag in SOLUTION_LAGS)
              for n in titles if 0 < n <= SMALL_TOP and abs(n - want) <= SMALL_SLACK}
    backed = {n: v for n, v in backed.items() if v >= 2}
    best = sorted(backed.values(), reverse=True)
    if best and best[1:2] != best[:1]:
        n = next(k for k, v in backed.items() if v == best[0])
        return ([{"number": n, "leaf": leaf, "box": tuple(titles[n][0])}],
                [{"number": s, "leaf": leaf, "box": tuple(sols[s][0])} for s in sorted(sols) if n - s in SOLUTION_LAGS])
    # No title read twice or beside a heading: the solution headings two reads give (the day before's, within
    # SMALL_SLACK of the date's number) and no footer figures naming another puzzle, a title not read but for
    # its number (solution_titled boxes it over the grid the heading is printed under).
    # (read once, a heading naming the very number before the date's stands too: one reader lost the other's.)
    heads = [s for s, b in sols.items() if (len(b) >= 2 or -SMALL_LONE <= s + 1 - want <= 1) and 0 < s + 1 <= SMALL_TOP
             and abs(s + 1 - want) <= SMALL_SLACK
             and all(n == s + 1 for n in feet)]
    heads.sort()
    if len(heads) == 2 and heads[1] - heads[0] == 5:  # (a Saturday's prize heading beside the day before's)
        heads = heads[1:]
    if len(heads) > 1 and want - 1 in heads:  # (a title's "PUZZLE No. 75" read beside the heading's 74)
        heads = [want - 1]
    if len(heads) != 1:
        return [], []
    return [], [{"number": s, "leaf": leaf, "box": tuple(sols[s][0])} for s in sorted(sols) if heads[0] - s in (0, 5)]


_INDY_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
                "november", "december")


def indy_dated_number(text, day, want):
    """The puzzle number in the whole-page read line `text` ("Cryptic Crossword #795311 April 2012", the number run
    into the printed day) of the heading printed under `day`'s date, within the paper's slack of `want`; None where
    the line holds no such heading or the date it prints is not `day`'s. A date that agrees is the second witness."""
    m = re.search(r"#\s*(\d{4,7})\s*(\d{1,2})?\s*([A-Za-z]{3,9})\s*(20\d\d)", text)
    if not m or m[3].lower() != _INDY_MONTHS[day.month - 1] or int(m[4]) != day.year:
        return None
    digits, ds = m[1], str(day.day)
    if m[2]:
        if m[2] != ds:
            return None
    elif digits.endswith(ds) and len(digits) > len(ds):
        digits = digits[:-len(ds)]
    n = int(digits)
    return n if abs(n - want) <= GALE_INDEPENDENT.slack else None


#: The 2004-05 Independent's number line under "THE MONDAY CROSSWORD": "No. 5455 Monday 12 April" (the readers drop the
#: "No." or run it all together: "5455Monday12April"), also "No 7294, 2 March".
_INDY_DAY_NUMBER = re.compile(r"(?<!\d)(\d{4})\s*[,.]?\s*(?:(mon|tues|wednes|thurs|fri|satur|sun)day\W{0,3}\s*)?"
                              r"(\d{1,2})\s*([A-Za-z]{3,9})\b", re.IGNORECASE)


def indy_day_number(text, day, want):
    """The puzzle number of the "No. 5455 Monday 12 April" line `text` where the date it prints (its day of the month, its
    month and, if given, its weekday) is `day`'s and the number is within the paper's slack of `want`; None otherwise.
    The date that agrees is the second witness."""
    for m in _INDY_DAY_NUMBER.finditer(text):
        if m[4].lower() != _INDY_MONTHS[day.month - 1] or int(m[3]) != day.day:
            continue
        if m[2] and ("mon", "tues", "wednes", "thurs", "fri", "satur", "sun")[day.weekday()] != m[2].lower():
            continue
        n = int(m[1])
        if abs(n - want) <= GALE_INDEPENDENT.slack:
            return n
    return None


#: The Independent's 1993-94 heading, split over lines: "THE INDEPENDENT Crossword" in big capitals, and apart from it (under it,
#: or on the ACROSS/DOWN heading row of the Saturday prize crossword, under the entry coupon) its number, then the setter:
#: "No. 2297 ... by Aelred" (read "o.2297", "[o. 2297", "0. 2297"). No line carries both, so independent_headings found none, the
#: readers also running the neighbouring column's words onto the banner's line (r314 11-27: 186 of 188 pages 1993-12..1994-12, a
#: crossword on each). INDY_TWO_LINE_TITLE opens the banner, INDY_TWO_LINE_NUMBER the number line.
INDY_TWO_LINE_TITLE = re.compile(r"INDEP", re.IGNORECASE)
#: The number's figures are any count up to four (INDY_NUMBER_FIGURES): the paper numbered 1-999 in its first three years (1986-89),
#: and the paper's slack round the date's number is what keeps a stray figure out.
INDY_TWO_LINE_NUMBER = re.compile(r"^\W{0,3}(?:[Nn]|\[|\()?[A-Za-z0]?[.,:;]?\s*(\d{1,4})(?!\d)(.*)$")
INDY_TWO_LINE_STRICT = re.compile(r"^\W{0,3}[Nn][oO0][.,:;]?\s*(\d{1,4})(?!\d)(.*)$")
#: The setter's "by": a word of its own or glued to a capitalised name ("byPhi", the run-together reader).
INDY_BY = re.compile(r"\W*[bB][yY](?:\b|(?=[A-Z]))")
#: How far under its banner's top, in banner heights, the number line may stand (the Saturday coupon between them: 5 heights).
INDY_TWO_LINE_REACH = 10


def indy_banner_text(line):
    """Whether `line` holds "INDEPENDENT CROSSWORD" as the readers misspell it: after an INDEP... stem, within ten letters, a run of
    nine letters at most two edits (substitutions, drops, additions) from CROSSWORD ("CROSSWDRD", "GROSSWORD", "Crossword")."""
    u = re.sub(r"\W", "", line).upper()
    for m in INDY_TWO_LINE_TITLE.finditer(u):
        rest = u[m.end():m.end() + 17]
        for k in range(0, 9):
            for n in (8, 9, 10):
                if k + n <= len(rest) and edit_distance_within(rest[k:k + n], "CROSSWORD", 2):
                    return True
    return False


def edit_distance_within(a, b, limit):
    """Whether the Levenshtein distance of `a` and `b` is at most `limit`."""
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1] <= limit


def indy_stacked_banners(lines):
    """[box] of each banner printed on two lines, "THE INDEPENDENT" over "CROSSWORD" (the 1987-88 heading: the readers give a line
    each): a line with the INDEP stem (INDY_TWO_LINE_TITLE) and, starting under it within its own height and no further left than
    half its width before it, no further right than its right edge, a line of nine letters at most two edits from CROSSWORD."""
    box = box_of
    out = []
    for top in lines:
        if not INDY_TWO_LINE_TITLE.search(re.sub(r"\W", "", " ".join(str(w[4]) for w in top))):
            continue
        tx0, ty0, tx1, ty1 = box(top)
        for low in lines:
            letters = re.sub(r"\W", "", " ".join(str(w[4]) for w in low)).upper()
            lx0, ly0, lx1, ly1 = box(low)
            if low is not top and 8 <= len(letters) <= 10 and edit_distance_within(letters, "CROSSWORD", 2) \
                    and 0 <= ly0 - ty0 <= 2 * (ty1 - ty0) and tx0 - (tx1 - tx0) / 2 <= lx0 and lx1 <= tx1 + (tx1 - tx0) / 2:
                out.append((min(tx0, lx0), ty0, max(tx1, lx1), ly1))
                break
    return out


def indy_two_line(lines, want, whole=None):
    """[(number, box)] of the split Independent headings in `lines`: a line opening "No. NNNN" (any misread of "No", or none),
    NNNN within the paper's slack of `want`, with "by <setter>" after it on the line or beside it on the same row, under a
    line holding INDEPENDENT CROSSWORD (INDY_TWO_LINE_TITLE: its top above the number line's, within INDY_TWO_LINE_REACH of its
    heights, the number's left edge not right of the banner's right). A set `whole` is added the numbers whose line opens with a
    clean "No." (INDY_TWO_LINE_STRICT), the setter's "by" and the banner all present: a heading read whole by one reader."""
    def text(ws):
        return " ".join(str(w[4]) for w in ws)

    box = box_of
    banners = [box(ws) for ws in lines if indy_banner_text(text(ws))] + indy_stacked_banners(lines)
    found = []
    for ws in lines:
        for k in range(len(ws)):
            # Opening the line the number may be misread to "o.2297"; run on after a clue's words it needs its "No".
            m = (INDY_TWO_LINE_NUMBER if k == 0 else INDY_TWO_LINE_STRICT).match(" ".join(str(w[4]) for w in ws[k:k + 3]))
            if not m or abs(int(m[1]) - want) > GALE_INDEPENDENT.slack:
                continue
            nx0, ny0, nx1, ny1 = box(ws[k:k + 2])
            by = re.match(INDY_BY, text(ws[k:]).split(m[1], 1)[1].lstrip(" .,:;")) or any(
                re.match(INDY_BY, text(o)) and o[0][0] >= nx1 - 5 and abs(box(o)[1] - ny0) <= ny1 - ny0
                for o in lines if o is not ws)
            if not by:
                continue
            for bx0, by0, bx1, by1 in banners:
                if by0 < ny0 and ny0 - by0 <= INDY_TWO_LINE_REACH * (by1 - by0) and nx0 <= bx1:
                    found.append((int(m[1]), (bx0, by0, max(bx1, nx1), ny1)))
                    if whole is not None and k == 0 and INDY_TWO_LINE_STRICT.match(" ".join(str(w[4]) for w in ws[:3])):
                        whole.add(int(m[1]))
                    break
            break
    return found


def far_title_band(img, band, frame):
    """Whether `band` is the far band ocr_titles (the code of `frame`, band_words' caller) reads for the grid it is at: title_bands' last."""
    if frame.f_code.co_name != "ocr_titles" or not frame.f_locals.get("far"):
        return False
    grid, paper = frame.f_locals.get("g"), frame.f_locals.get("paper")
    return grid is not None and paper is not None \
        and tuple(band) in {tuple(b) for b in title_bands(img, grid, True, paper.title_heights)[3:]}


def boxes_overlap(a, b, share=0.5):
    """Whether boxes `a` and `b` (x0, y0, x1, y1) overlap by at least `share`
    of the smaller's area."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return False
    return w * h >= share * min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]), key=abs)


#: The fewest vertical and the fewest horizontal rules (rule_runs) a grid's
#: ink crosses: a 13x13 has 14 of each, a photograph or a column of type few
#: or none (and a ruled table many more of one than the other).
GRID_RULES = 8


def grid_ruled(img, box):
    """Whether the ink of `box` on `img` is ruled like a crossword grid:
    GRID_RULES vertical and horizontal rules, neither twice the other's number."""
    import numpy as np
    gray = np.asarray(img.crop(box).convert("L"), dtype=np.uint8)
    ink = gray < trove_grid.otsu(gray)
    v, h = len(rule_runs(ink)), len(rule_runs(ink.T))
    return v >= GRID_RULES and h >= GRID_RULES and 0.5 <= v / h <= 2


def grid_lined(img, box):
    """grid_ruled, or the box's ink ruled evenly across and down (inset_grid's test, on a 1/2 subsample):
    a 1940s Times grid whose blocks break its rules runs none through 70% of its rows, while a photo
    beside it can (1941-01-27: grid-first kept only the photo's windows, and read no title)."""
    import numpy as np
    if grid_ruled(img, box):
        return True
    gray = np.asarray(img.crop(box).convert("L"), dtype=np.uint8)
    ink = (gray < trove_grid.otsu(gray))[::2, ::2].astype(np.uint8)
    return inset_grid((0, 0, 2 * ink.shape[1], 2 * ink.shape[0]), ink, 2)


def early_band_words(img, which, state, stop):
    """(words, whole) of ocr_clues.windowed_words(img, which, [the whole of img], state), read in the likeliest heading lines' order
    (the tallest first, then the narrowest: a title is set larger than the clues round it, and short) in small groups, each line
    padded to the widest of the batch it belongs to in the whole read, so each reads as it does there. Stops once `stop(words so
    far)` holds, giving the box of the title it found, and the lines round that box (around) are read too: (those words, False). Else all of them, (the whole read's words, True). The order changes only when a read ends."""
    import numpy as np
    crop = img.convert("RGB")
    if not crop.width or not crop.height:
        return [], True
    crop = crop.resize((crop.width * ocr_clues.UPSCALE, crop.height * ocr_clues.UPSCALE))
    if ocr_clues.too_thin(crop.width, crop.height, which):
        return [], True
    up = ocr_clues.UPSCALE
    det = ocr_clues.engine("ch")
    import hashlib
    key = hashlib.sha1(crop.tobytes()).hexdigest()
    seen = getattr(state, "detected", None)
    if seen is None or seen[0] != key:
        im = det.load_img(np.asarray(crop))
        raw_h, raw_w = im.shape[:2]
        im, ratio_h, ratio_w = det.preprocess(im)
        op = {"preprocess": {"ratio_h": ratio_h, "ratio_w": ratio_w}}
        im, op = det.maybe_add_letterbox(im, op)
        boxes, _ = det.auto_text_det(im)
        seen = state.detected = (key, im, boxes, None if boxes is None else det._get_origin_points(boxes, op, raw_h, raw_w))
    _, im, boxes, origin = seen
    if boxes is None:
        return [], True
    sizes = []
    for p in boxes:
        w = int(max(np.linalg.norm(p[0] - p[1]), np.linalg.norm(p[2] - p[3])))
        h = int(max(np.linalg.norm(p[0] - p[3]), np.linalg.norm(p[1] - p[2])))
        sizes.append((h, w) if h * 1.0 / w >= 1.5 else (w, h))
    ratios = [w / float(h) for w, h in sizes]
    eng = ocr_clues.engine(which)
    rec = eng.text_rec
    order = np.argsort(np.array(ratios))
    num = rec.rec_batch_num
    _, height, width = rec.rec_image_shape[:3]
    batch_of, widest = {}, {}
    for beg in range(0, len(boxes), num):
        batch = [int(i) for i in order[beg:beg + num]]
        for i in batch:
            batch_of[i] = beg
        widest[beg] = max([width / height] + [ratios[i] for i in batch])
    read = {}

    def words_of():
        out = []
        for i in sorted(read):
            text, score = read[i][0], read[i][1]
            if float(score) >= eng.text_score:
                xs, ys = origin[i][:, 0].tolist(), origin[i][:, 1].tolist()
                out.append((int(min(xs) / up), int(min(ys) / up), int(max(xs) / up), int(max(ys) / up), text))
        return out
    def recognise(group):
        for b in sorted({batch_of[i] for i in group}):
            mine = [i for i in group if batch_of[i] == b]
            crops = eng.get_crop_img_list(im, [boxes[i] for i in mine])
            norm = np.concatenate([rec.resize_norm_img(c, widest[b])[np.newaxis, :] for c in crops]).astype(np.float32)
            preds = rec.session(norm)[0]
            for i, res in zip(mine, rec.postprocess_op(preds, False, wh_ratio_list=[ratios[i] for i in mine],
                                                       max_wh_ratio=widest[b])):
                read[i] = res

    def around(box):
        """The unread lines a title's setter or number may stand in, by the reach ft_headings gives its number line: level with the
        title, or under it (top from half its height down to max(80, 1.5 heights) under its foot, over its centre within 150)
        or beside it (top within half its height, at most twice its width right)."""
        h = max(box[3] - box[1], 1)
        cx = (box[0] + box[2]) / 2
        out = []
        for i in range(len(boxes)):
            if i in read:
                continue
            x0, x1 = origin[i][:, 0].min() / up, origin[i][:, 0].max() / up
            y0, y1 = origin[i][:, 1].min() / up, origin[i][:, 1].max() / up
            level = y0 < box[3] and y1 > box[1]
            under = box[1] + h / 2 <= y0 <= box[3] + max(80, 1.5 * h) and x0 - 150 <= cx <= x1 + 150
            beside = abs(y0 - box[1]) <= h / 2 and 0 <= x0 - box[2] <= 2 * (box[2] - box[0])
            if level or under or beside:
                out.append(i)
        return out
    tall = sorted(range(len(boxes)), key=lambda i: (-(origin[i][:, 1].max() - origin[i][:, 1].min()),
                                                    origin[i][:, 0].max() - origin[i][:, 0].min()))
    for beg in range(0, len(tall), 4):
        recognise(tall[beg:beg + 4])
        if beg + 4 < len(tall):
            hit = stop(words_of())
            if hit:
                # The title's setter and number lines round it (ft_headings reads them off the title's row and the lines under and beside it).
                recognise(around(hit))
                return words_of(), False
    return words_of(), True


#: The least share of its box a grid's ink fills: a frame round a panel
#: (3%) is not a grid; grids fill 35-45%, but one with stippled grey blocks
#: thresholds to specks and fills 13% (the 1980 Times, 15,200).
GRID_FILL = 0.1
#: The fewest rules across and down an inset-block grid's box shows: runs of
#: its columns (rows) whose ink, each pixel's two neighbours either side
#: joined (a rule a pixel askew), fills INSET_RULE_SHARE of the box, at
#: least INSET_EVEN of the gaps between them within a quarter of their
#: median. The 1939-49 Times's 15x15 shows 8-10 (its rules every cell or
#: two where blocks break them); a photograph, an advertisement's panel or
#: a column of type 1 or 2.
INSET_RULES = 7
INSET_RULE_SHARE = 0.35
INSET_EVEN = 0.6
#: How far over and under a grid its title is looked for when archive.org's
#: text has none: the 1995 Times prints it 250px over the grid.
#: KEPT as pixels (11-25 audit): it is the depth of the title's own type at the scan size, not a share of the grid
#: (the half-grid-width bands beside it already are): 297 of 300 cached title bands would change under a grid-width
#: share (0.51 of the median grid), and 261 of 300 Gale Telegraph leaves (200 of 300 Gale Times) are not 3296 wide so
#: a leaf-width share moves the band too; each moved band is a title-cache miss no offline cache can judge.
TITLE_REACH = 300


def inset_grid(box, ink, step):
    """Whether grid-shaped `box`, its own patch of the 1/step subsampled `ink` (0/1, uint8) under
    GRID_FILL, is a grid whose blocks are inset in their cells (INSET_FILL): its box's ink, every patch
    in it, fills GRID_FILL and is ruled evenly across and down (even_rules)."""
    import numpy as np
    cv2 = ocr_clues.capped_cv2()
    x0, y0, x1, y1 = (v // step for v in box)
    sub = ink[y0:y1, x0:x1]
    if not sub.size or float(sub.mean()) < GRID_FILL:
        return False
    k = np.ones((1, 5), np.uint8)
    return even_rules(cv2.dilate(sub, k).mean(axis=0)) and even_rules(cv2.dilate(sub, k.T).mean(axis=1))


def even_rules(share):
    """Whether a box's ink profile `share` (each column's, or row's, share inked) shows INSET_RULES runs
    of at least INSET_RULE_SHARE, INSET_EVEN of the gaps between their middles within a quarter of the
    median gap."""
    import numpy as np
    full = np.concatenate(([False], share >= INSET_RULE_SHARE, [False]))
    edges = np.flatnonzero(full[1:] != full[:-1])
    mids = (edges[::2] + edges[1::2]) / 2
    if len(mids) < INSET_RULES:
        return False
    gaps = np.diff(mids)
    pitch = float(np.median(gaps))
    return float(np.mean(np.abs(gaps - pitch) <= 0.25 * pitch)) >= INSET_EVEN


def title_bands(img, grid, far=False, heights=1):
    """The crops a grid's title is read in, in turn: over and under it,
    TITLE_REACH deep, half the grid's width wider each side (the Guardian's
    title runs left of its grid); then a grid's width left of it, from its
    top down TITLE_REACH (the 1983-86 FT's "F.T. CROSSWORD" over "PUZZLE
    No. 5,607" heads the clue column beside the grid); with `far`, last, a
    grid's height over it (a Gale page's Saturday prize title, over its
    entry form), or `heights` of them as wide as the band over it (a Gale
    Telegraph's "No. 15,301 ACROSS", over the clue columns over its grid)."""
    x0, y0, x1, y1 = grid
    xa, xb = max(0, x0 - (x1 - x0) // 2), min(img.width, x1 + (x1 - x0) // 2)
    return ((xa, max(0, y0 - TITLE_REACH), xb, y0), (xa, y1, xb, min(img.height, y1 + TITLE_REACH)),
            (max(0, x0 - (x1 - x0)), y0, x0, min(img.height, y0 + TITLE_REACH))) \
        + (() if not far else ((x0, max(0, y0 - (y1 - y0)), x1, y0),) if heights == 1
           else ((xa, max(0, y0 - heights * (y1 - y0)), xb, y0),))


#: Heading words as our readers misread them on a Gale page ("Cressword",
#: "Solotion"), read as the word.
OCR_MISREADS = ((re.compile(r"cr[eo0]s{1,2}w[o0]rd", re.IGNORECASE), "Crossword"),
                (re.compile(r"s[o0]l[uo0]ti[o0]n", re.IGNORECASE), "Solution"))
#: A word (RapidOCR's: a phrase) a heading opens on: a line our readers ran a clue column into
#: ("27 Order observed in 16 con- Solution to Puzzle No 17,246") is read
#: from each.
HEADING_START = re.compile(r"\W*(?:the|solution)\b", re.IGNORECASE)


def mend_misreads(text):
    for pattern, word in OCR_MISREADS:
        text = pattern.sub(word, text)
    return text


#: A word our readers read where a solution heading starts ("Solution", or a
#: RapidOCR phrase holding it: "grass Solution to Puzzle No 17,245").
SOLUTION_WORD = re.compile(r"\bsolution\b", re.IGNORECASE)
#: A word a heading could be, however misread: a number of four digits or
#: more ("17,554", "17.58l" reads "17.58"), or "solution", "crossword" or
#: "puzzle" as our readers misread them.
HEADING_HINT = re.compile(r"\d[\d,.' ]{2,}\d|s[o0]l[uo0]t|cr[o0e]ss|puzz|pvzz", re.IGNORECASE)
#: How far a hint's strip reaches past its word: this many pixels at
#: SCAN_WIDTH left and right, this many of its heights over and under.
#: Already shares: 150 px at SCAN_WIDTH is scaled by img.width / SCAN_WIDTH at its use, the 1 is a multiple of the
#: word's own height. Spelling the first as a fraction rounds int() down by a pixel on a 3296 page (0.04551 * 3296 =
#: 149.99), so the pages it changes are not none; KEPT.
HINT_PAD = (150, 1)


def hint_strips(img, words):
    """The bands (x0, y0, x1, y1) round each of `words` HEADING_HINT
    matches, padded by HINT_PAD and clipped to the page, those that
    overlap merged, so no word is read twice."""
    k = img.width / SCAN_WIDTH
    bands = []
    for x0, y0, x1, y1, text in words:
        if HEADING_HINT.search(text):
            h = y1 - y0
            bands.append([max(0, int(x0 - HINT_PAD[0] * k)), max(0, int(y0 - HINT_PAD[1] * h)),
                          min(img.width, int(x1 + HINT_PAD[0] * k)), min(img.height, int(y1 + HINT_PAD[1] * h))])
    merged = True
    while merged:
        merged = False
        for i, a in enumerate(bands):
            for b in bands[i + 1:]:
                if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                    a[:] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                    bands.remove(b)
                    merged = True
                    break
            if merged:
                break
    return sorted(tuple(b) for b in bands)


#: The Gale Sunday Times pages (1997 to 2005-09-11) whose winners box "Crossword No 4134" (the puzzle three weeks
#: back, no colon after it) was taken as the page's title: the solution heading prints the number before the true
#: title's, "Solution No 4136" on 2005-09-04's (FP1803553431), so the true title is 4137, not the box's 4134.
#: 1995-96 pages too (the filer kept adding 1996 files two numbers low, 3652-54 three: 3644-3680 renumbered by date
#: on 11-16): the box there two weeks back (SUNDAY_WINNERS_BACK).
SUNDAY_WINNERS_DAYS = (datetime.date(1995, 1, 1), datetime.date(2005, 9, 11))
SUNDAY_WINNERS_BACK = datetime.date(1997, 1, 1)
#: 2002-11-10 (No 3990) to 2005-09-04 (No 4137) the Sunday Times numbered one a week, no gaps.
SUNDAY_WEEKLY_DAYS = (datetime.date(2002, 11, 10), datetime.date(2005, 9, 4))
SUNDAY_WEEKLY_FIRST = 3990


def sunday_winners_mended(titles, sols, paper, day):
    """`titles` ([(number, box, setter, readers)]) of a Gale Sunday Times page of SUNDAY_WINNERS_DAYS whose only
    solution heading M numbers the title the winners box three weeks back left standing (M - 2) mended to M + 1,
    the number after the heading, when no title reads so already and M + 1 lies within SUNDAY_TIMES_SLACK of the
    date's number."""
    seen = {n for n, _ in sols}
    if paper is GALE_SUNDAY_TIMES and day is not None and len(seen) != 1 \
            and SUNDAY_WEEKLY_DAYS[0] <= day <= SUNDAY_WEEKLY_DAYS[1] and day.weekday() == 6:
        # SUNDAY_WEEKLY: no (or two) solution headings read on the page: the number runs weekly.
        want = SUNDAY_WEEKLY_FIRST + (day - SUNDAY_WEEKLY_DAYS[0]).days // 7
        if any(t[0] == want for t in titles):
            return [t for t in titles if t[0] != want - 3]
        return list({t[0]: t for t in ((want, *t[1:]) if t[0] == want - 3 else t for t in titles)}.values())
    if paper is not GALE_SUNDAY_TIMES or day is None or not SUNDAY_WINNERS_DAYS[0] <= day <= SUNDAY_WINNERS_DAYS[1] \
            or len(seen) != 1:
        return titles
    want = next(iter(seen)) + 1
    if abs(want - sunday_times_expected_number(day)) > SUNDAY_TIMES_SLACK:
        return titles
    low = (want - 3,) if day >= SUNDAY_WINNERS_BACK else (want - 3, want - 2)
    if any(t[0] == want for t in titles):
        return [t for t in titles if t[0] not in low]
    return list({t[0]: t for t in ((want, *t[1:]) if t[0] in low else t for t in titles)}.values())


def paired_titles(titles, sols, paper, day):
    """{number} of the titles ocr_headings' readers read (`titles`, {number: reads}) that a solution
    heading read on the page (`sols`, {number: reads}, any reader's) numbers the puzzle before, each
    within the paper's slack of the number `day` implies (any, with no day): two lines of the page
    agree on it where no reader read either for half of READERS. A 1940 Gale page's title runs past
    its grid's band, its whole-page read alone holding the number, by one reader of three
    (1940-03-08: RapidOCR ch's "THETIMESCROSSWORDPUZZLENo.3,134", en5's "No. 3,I34"), and its
    solution heading by another (en5's "Solution Of Puzzle No. 3,133", ch's "SoLuTIoN. Or"): neither
    stood, so the page filed nothing."""
    return {n for n in titles if n - 1 in sols
            and (day is None or abs(n - paper.expected(day)) <= paper.slack)}


#: The strip under a Times title that the day before's solution heading is
#: printed in, under the clues (the heading and its grid where archive.org's
#: text holds no word of them and grids_on finds no solution grid: 1986-08-12,
#: 1996-02-09): from this far left of the title to this far right of its
#: left edge, in pixels at SCAN_WIDTH, down to the page's foot.
TITLE_STRIP = (40, 900)


def title_strips(img, boxes):
    """The bands (x0, y0, x1, y1) under each title box in `boxes`
    (TITLE_STRIP)."""
    k = img.width / SCAN_WIDTH
    left, right = (int(v * k) for v in TITLE_STRIP)
    return [(max(0, int(b[0]) - left), int(b[3]), min(img.width, int(b[0]) + right), img.height)
            for b in boxes if b and int(b[3]) < img.height]


def entry_cells(e):
    """The (x, y) cells of puzzle entry `e`, first to last."""
    x, y, across = e["position"]["x"], e["position"]["y"], e["direction"] == "across"
    return [(x + i * across, y + i * (not across)) for i in range(e["length"])]


def guardian_agrees(digits, number):
    """Whether the `digits` the OCR kept of a title's number can be `number`'s: they run through its digits in
    order ("1085" in 13085), are one digit off it (37293 for 17293), or are it with a digit too many ("219369":
    the comma read as a 9 in 21369)."""
    text, it = str(number), iter(str(number))
    return all(c in it for c in digits) or len(digits) == len(text) and sum(a != b for a, b in zip(digits, text)) <= 1 \
        or len(digits) == len(text) + 1 and any(digits[:k] + digits[k + 1:] == text for k in range(len(digits)))


#: A Nation heading as nation_headings reads it (NATION_TITLE), found anywhere in a line (a neighbouring column's words run on before it),
#: with the word's halves joined by a hyphen, a space or nothing ("Cross-Word Puzzle No. 28" of the 1943-44 issues), "Puzzle" run on to the
#: word or the number ("Cross-WordPuzzleNo.45by JACK BARRETT"), and the figures as a reader mistakes them (clue_text.digits_read, figures_like: "1i50", "No.8o0"),
#: one of them at least a printed digit ("Puzzle in", "Puzzle solved", the s of "Crossword Puzzles" are no number).
#: Kept apart from NATION_TITLE, which scan()'s key and solution_key hash.
NATION_HYPHEN_TITLE = re.compile(r"(?:^|\W)cr[o0]ss[\s-]?w[o0]rd\s*puzz\w{1,3}\W{0,3}(?:n[o0c]\W{0,3})?\s*(?=[Il|iTSOoz,.]*\d)([\dIl|iTSOoz][\dIl|iTSOoz,.]{0,5})(?![\dIl|iTSOoz])",
                                 re.IGNORECASE)


def nation_hyphen_numbers(lines):
    """{number: box} of each line of `lines` holding a NATION_HYPHEN_TITLE heading, its figures read through clue_text's misread-figure
    tables (one to four of them: a Nation number)."""
    out = {}
    for ws in lines:
        m = NATION_HYPHEN_TITLE.search(" ".join(w[4] for w in ws))
        digits = re.sub(r"\D", "", clue_text.figures_like(clue_text.digits_read(m.group(1)))) if m else ""
        if 1 <= len(digits) <= 4:
            out.setdefault(int(digits), box_of(ws))
    return out


#: A Nation answer list's headings run on to the first answer with dashes, "ACROSS:--1 ATMOSPHERE": list_runs'
#: LIST_ITEM wants a space, comma or stop before a number, so the dashes go.
NATION_LIST_HEAD = re.compile(r"\b(across|down)\b\s*[:;.]?\s*[-–—_~=]*\s*", re.IGNORECASE)


def nation_list_text(text):
    """A VLM reading `text` of a Nation solution list with each ACROSS or DOWN heading's dashes dropped
    (NATION_LIST_HEAD), so list_runs reads the first answer after it."""
    return NATION_LIST_HEAD.sub(lambda m: m.group(1) + ": ", text)


def nation_list_windows(img, box):
    """The one box of a Nation page its solution list prints in: the column under the heading `box`, a heading's
    width either side of its middle, down to the page's foot."""
    w = max(box[2] - box[0], 1)
    cx = (box[0] + box[2]) / 2
    return [(max(0, int(cx - 0.9 * w)), max(0, box[1] - 40), min(img.width, int(cx + 0.9 * w)), img.height)]


def issues_between(a, b):
    """How many issues (six a week, none on Sunday) follow day `a` up to and
    including the later day `b`."""
    weeks, rest = divmod((b - a).days, 7)
    return weeks * 6 + sum((a + datetime.timedelta(days=i)).weekday() != 6 for i in range(1, rest + 1))


def box_lattice(img, box):
    """Whether the ink of `box` on page `img` shows a crossword's lattice (trove_grid.lattice)."""
    return trove_grid.lattice(img.crop(tuple(box)))


#: How many days after a Saturday puzzle its prize solution prints (the Monday week after).
TELEGRAPH_PRIZE_DAYS = 9
#: A Quick caption printed over two lines ("QUICK" above "CROSSWORD", the 1970s' layout): the two words, the second a line
#: under the first within QUICK_STACK_DROP px and QUICK_STACK_SHIFT px of its left, read as one caption.
QUICK_WORD = re.compile(r"^\W*q\w{0,2}c?k\W*$", re.IGNORECASE)
CROSSWORD_WORD = re.compile(r"^\W*c\w{0,2}[o0]ss\w{0,4}\W*$", re.IGNORECASE)
QUICK_STACK_DROP, QUICK_STACK_SHIFT = 60, 150


def quick_captions(lines):
    """[box] of each Quick crossword caption in printed `lines`: a line whose text matches QUICK_CAPTION, or a lone QUICK
    word with a lone CROSSWORD word just under it (QUICK_STACK_DROP, QUICK_STACK_SHIFT). Read-time (tele_quick_title)."""
    boxes = [box_of(ws) for ws in lines if QUICK_CAPTION.search(" ".join(w[4] for w in ws))]
    words = [w for ws in lines for w in ws]
    for q in (w for w in words if QUICK_WORD.match(w[4])):
        for c in (w for w in words if CROSSWORD_WORD.match(w[4])):
            if -10 <= c[1] - q[3] <= QUICK_STACK_DROP and abs(c[0] - q[0]) <= QUICK_STACK_SHIFT:
                boxes.append((min(q[0], c[0]), q[1], max(q[2], c[2]), c[3]))
    return boxes


#: A "Solution" word run into its connective and the next word ("SolutiontoCrossword 21,584", 2000-11-28).
SOLUTION_GLUED = re.compile(r"^(\W*\S{5,9}?)(t[o0]|[o0][fl])((?:cr|p)\S{3,8})?$", re.IGNORECASE)
#: How many lines under a host's heading line with no number host_heading_lines joins it to, for the
#: number: 1980's "Solution of Puzzle No" over "15,294"; 1973's "The Solution of", "Puzzle No.", "13,313".
HEADING_RUN = 2


def solution_like(text):
    """Whether OCR word (or phrase) `text` holds a "Solution" word as our readers misread one in a host's
    small type ("SoL.UTION", "SoLuTinN", "Solltion", "SLuTIoN", "sSolution": the clue column's last
    letter run on): SOLUTION_WORD, or a word of 6-10 letters and no digit, its first an "s", like
    "solution" at 0.75 (not "evolution", "resolution"), or one run into its connective (SOLUTION_GLUED)."""
    if SOLUTION_WORD.search(text):
        return True
    for tok in text.split():
        if not 6 <= len(tok) <= 24 or tok.lstrip("\"'([-:.,|")[:1] not in ("s", "S") or re.search(r"\d", tok):
            continue  # no letters enough, or not opening at an "s" (most of a page's ~10k words)
        g = SOLUTION_GLUED.match(tok) if len(tok) > 10 else None
        letters = re.sub(r"[^a-z]", "", (g[1] if g and g[3] else tok).lower())
        if 6 <= len(letters) <= 10 and letters[0] == "s" and SequenceMatcher(None, letters, "solution").ratio() >= 0.75:
            return True
    return False


def marked_solution(text):
    """`text` with each solution_like word that SOLUTION_WORD misses read as "Solution", so solution_bands
    starts a band at it."""
    return re.sub(r"\S+", lambda m: m[0] if SOLUTION_WORD.search(m[0]) or not solution_like(m[0]) else "Solution", text)


def split_words(ln):
    """Line `ln` with each word of several (a RapidOCR phrase: "The Solution of") split at its spaces, its
    box cut across by the letters, and a glued "SolutiontoCrossword" (SOLUTION_GLUED) as its three."""
    out = []
    for w in ln:
        parts = w[4].split()
        if len(parts) > 1:
            per, at = (w[2] - w[0]) / max(len(w[4]), 1), 0
            for p in parts:
                at = w[4].index(p, at)
                out.append((int(w[0] + per * at), w[1], int(w[0] + per * (at + len(p))), w[3], p))
                at += len(p)
        else:
            out.append(w)
    words = []
    for w in out:
        g = SOLUTION_GLUED.match(w[4]) if len(w[4]) > 10 and not re.search(r"\d", w[4]) else None
        words += [(*w[:4], g[1]), (*w[:4], g[2]), (*w[:4], g[3])] if g and g[3] and solution_like(g[1]) else [w]
    return words


def host_heading_lines(lines, pool=None):
    """`lines` as a host's misread headings read as solution_headings knows them (split_words), and each
    with a solution_like word and no digit after it joined to the HEADING_RUN lines under it in `pool`
    (the page's lines; `lines` when None) up to the first holding a digit, if any: "Solution of Puzzle
    No" over "15,294" (1980) reads "Solution of Puzzle No 15,294"; "The Solution of" over "Puzzle No."
    over "13,313" (1973) "The Solution of Puzzle No. 13,313"."""
    pool = lines if pool is None else pool
    out = [split_words(ln) for ln in lines]
    for ln, words in zip(lines, list(out)):
        at = next((k for k, w in enumerate(words) if solution_like(w[4])), None)
        if at is None or any(re.search(r"\d", w[4]) for w in words[at:]):
            continue
        run, cur = list(words), ln
        for _ in range(HEADING_RUN):
            under = lines_under(pool, cur)[:1]
            if not under:
                break
            cur = under[0]
            run += split_words(cur)
            if any(re.search(r"\d", w[4]) for w in cur):
                out.append(run)
                break
    return out


def prize_headings(lines, prize):
    """[(number, box)] of the LOOSE_SOLUTION headings in `lines` ("Solution to Crossword 22,845") whose
    number reads clean, digit for digit, as one of `prize` (a Monday's Saturday prize numbers): no
    repair, so a misread of another number never stands for one."""
    found = []
    for ws in lines:
        for k in range(len(ws)):
            text = ""
            for j in range(k, len(ws)):
                text = (text + " " + ws[j][4]).strip()
                m = LOOSE_SOLUTION.match(text)
                if not m or not like(m[1], "solution") or not (m[3] and like(m[3], "crossword")):
                    continue
                read = re.sub(r"[\s,.]", "", m[4])
                if read.isdigit() and int(read) in prize:
                    found.append((int(read), box_of(ws[k:j + 1])))
                break
    return found


#: A Gale Times host's heading that names its puzzle by the day: "Solution to yesterday's" and "Solution to
#: last Saturday's" (2002-04 Saturdays) over "Crossword 22,204", "Crossword 22,199". Its "Solution"
#: capitalised: prose's "the solution to yesterday's crisis" is none. (2012-13's "The Solution to
#: yesterday's" prints no number and has no grid under it: the ink there is a 142x20 rule.)
DAY_HEADING = re.compile(r"^\W*((?-i:S)\S{5,9})\s+t\S?\s+(?:yesterday|last\s+saturday)\W{0,2}s\W*$", re.IGNORECASE)
#: The "Crossword 22,204" line under a DAY_HEADING (a mark may be glued on: "Crossword.21,677").
CROSSWORD_UNDER = re.compile(r"^\W*([A-Za-z]\S{5,10}?)[\s.,:;\-]*(\d[\d\s.,]{3,7}?)\W*$")


def day_headings(lines, pool, expected):
    """[(number, box)] of the DAY_HEADING headings in `lines` with "Crossword N" under them in `pool` (the
    nearest line under holding words below the heading's own span, those words alone: a two-column band's
    "Crossword 22,204 Crossword 22,199" under "Solution to yesterday's Solution to last Saturday's"), N one
    of `expected` (solution_number)."""
    found = []
    for ln in lines:
        words = split_words(ln)
        for k in range(len(words)):
            for span in (3, 4):
                head = words[k:k + span]
                m = len(head) == span and DAY_HEADING.match(" ".join(w[4] for w in head))
                if not m or not like(m[1], "solution") or re.search(r"\d", m[1]):
                    continue
                x0, x1, h = head[0][0], head[-1][2], head[0][3] - head[0][1]
                top, foot = min(w[1] for w in head), max(w[3] for w in head)
                under = []  # (not lines_under: "Crossword 22,204" opens above the foot "yesterday's" sets)
                for u in sorted((u for u in pool if u is not ln and (top + foot) / 2 < box_of(u)[1] <= foot + 2 * h),
                                key=lambda u: box_of(u)[1]):
                    under = [w for w in split_words(u) if x0 - h <= (w[0] + w[2]) / 2 <= x1 + h]
                    if under:
                        break
                c = CROSSWORD_UNDER.match(" ".join(w[4] for w in under))
                n = c and like(c[1].lower(), "crossword") and solution_number(c[2], expected)
                if n:
                    found.append((n, box_of(head + under)))
    return found


#: How far past a heading word, in its heights, the next word on its line may start and be the heading's:
#: a band's line runs on into the column beside it ("Solution OF PUZZLE" then, 94 px on, "DORKING-REIGATE").
COLUMN_GAP = 1.5
#: A deferral's words after a heading's number ("Solution of Puzzle No. 12,747 will appear on Wednesday",
#: read "willappearon", "will annear", "1 Bnnear"): that host prints no grid for it.
DEFERRED = re.compile(r"will|[a-z][pn]{2}[ec]ar", re.IGNORECASE)


def column_headings(lines, pool, expected, deferred=None, champion=()):
    """[(number, box)] of the headings in `lines` set in a narrow column, a band's line running on into the
    one beside it: from each solution_like word, the words on its line up to a gap of COLUMN_GAP heights,
    joined to the rows under it in `pool` (the page's or band's lines) whose words start within two
    heights left of the heading (of a short word just before it: "The") and centre within three right of
    it, up to HEADING_RUN rows and the
    first holding a number (two digits or more: a speck under a misread "3.24" is no digit of it, 1942-06-01),
    read as solution_at reads a line (`expected`, solution_number). Paul 10-26:
    25 unanswered Times puzzles' hosts read their heading's words, never linked: 1950's "SOLUTION OF
    PUZZLE" over "No. 6,235." beside an advertisement column, 1970's "The Solution to Crossword" over
    "12,475, the fourth entry", 1976-86's "Solution of Puzzle No" over "14,322". None where words like
    "will appear" follow its number (DEFERRED: 1971-04-19, 1981-01-10 print no grid): its number is added
    to `deferred` (a set, when given) for the caller to refuse it from every other read of the leaf too
    (one read "will annear" as "1 Bnnear"). solutions_only's alone: scan() reaches none of it."""
    words = list({tuple(w): None for u in pool for w in split_words(u)})
    found = []
    for ln in lines:
        for w in split_words(ln):
            if not solution_like(w[4]) or re.search(r"\d", w[4]):
                continue
            h = max(w[3] - w[1], 1)
            mid = (w[1] + w[3]) / 2
            run = [w]
            # the next word on its row, in any line of `pool` (a band may split the row), up to its number: the
            # next column's clue number is none of it ("No. 4,14" then "5 A wooden-headed fellow": 4,145, 1943-06-09)
            def next_on_row(cur, seen):
                nxt = [v for v in words if -h <= v[0] - cur[2] <= COLUMN_GAP * h and v[0] > cur[0]
                       and abs((v[1] + v[3]) / 2 - mid) <= h / 2 and v not in seen]
                return min(nxt, key=lambda v: v[0]) if nxt else None
            while len(re.findall(r"\d", run[-1][4])) < 2:
                v = next_on_row(run[-1], run)
                if v is None:
                    break
                run.append(v)
            beyond = []  # the words on past its number, for DEFERRED alone ("No 15.419 will appear")
            for _ in range(3):
                v = next_on_row((beyond or run)[-1], run + beyond)
                if v is None:
                    break
                beyond.append(v)
            # the column's left from a short word just before ("The", "he": 1970's number sets under it)
            lead = [v for v in words if len(v[4]) <= 3 and 0 <= w[0] - v[2] <= COLUMN_GAP * h
                    and abs((v[1] + v[3]) / 2 - mid) <= h / 2]
            x0, x1 = min([w[0]] + [v[0] for v in lead]), max(v[2] for v in run)
            top, foot, rows = w[1], max(v[3] for v in run), []
            for _ in range(HEADING_RUN + 1):
                cand = [v for v in words if (v[1] + v[3]) / 2 > (top + foot) / 2 + h / 2 and v[1] <= foot + 1.5 * h
                        and v[0] >= x0 - 2 * h and (v[0] + v[2]) / 2 <= x1 + 3 * h]
                if not cand:
                    break
                first = min(v[1] for v in cand)
                row = sorted((v for v in cand if v[1] <= first + h / 2), key=lambda v: v[0])
                rows.append(row)
                top, foot = min(v[1] for v in row), max(v[3] for v in row)
            text = [(*v[:4], v[4] if re.search(r"\d", v[4]) else v[4].lstrip(".,:;'-") or v[4]) for v in run]
            for k, row in enumerate([[]] + rows[:HEADING_RUN]):
                text += row
                if not any(re.search(r"\d", v[4]) for v in text):
                    continue
                end = solution_at(text, 0, expected, champion=champion)
                if end is not None and not column_heading_like(text[:end[1] + 1], end[0]):
                    end = None
                if end is not None:
                    n, j = end
                    after = text[j + 1:] + (rows[k] if k < len(rows) else []) + (beyond if k == 0 else [])
                    if not any(DEFERRED.search(v[4]) for v in after):
                        found.append((n, box_of(text[:j + 1])))
                    elif deferred is not None:
                        deferred.add(n)
                    break
                if any(len(re.findall(r"\d", v[4])) >= 2 for v in text):
                    break  # its number read but none expected: no speck under it read on ("3.24" + "7": 3,747)
    return found


def column_heading_like(words, n):
    """Whether column_headings' joined heading `words` (up to its number, read as `n`) reads as one: a
    word like "Puzzle" or "Crossword" in it, and its number's digits all of `n`'s but one at most, not
    junk solution_at repairs ("Solution gto 4, (6" over a speck "6": 4,061, 1943-05-01)."""
    named = any(like(re.sub(r"[^a-z]", "", w[4].lower()), m) for w in words for m in ("puzzle", "crossword"))
    return named and len(re.findall(r"\d", "".join(w[4] for w in words))) >= len(str(n)) - 1


#: The 2007-14 Gale Times heading by the day: "Monday's Solution 23,792", "Wednesday's solution 24,105",
#: "Yesterday's solution 25,814" read glued ("Yesterday'ssolution25,814") or cut ("ay's", "terday's"):
#: a day's "...day's" (or its "ay's"), a "solution" word, its number read clean.
DAY_SOLUTION = re.compile(r"^\W*[A-Za-z]{0,7}?(?:day|ay)\W{0,2}s?\s*(s[o0]l[a-z]{3,6}?)\s*(\d{2}[,.]\d{3})(?![\d,.]?\d)",
                          re.IGNORECASE)


def named_day_headings(lines, expected):
    """[(number, box)] of the DAY_SOLUTION headings in `lines` whose "solution" word reads like one and
    whose number, read digit for digit, is one of `expected`: no repair (a misread of another number never
    stands for one). Paul 10-26: 6 unanswered 2007-14 Times puzzles' hosts read "Monday's Solution 23,792"
    (2007-12-26: the Christmas issue gap), "Wednesday's" or a glued "Yesterday'ssolution25,814", which
    YESTERDAY_SOLUTION (spaced, "yesterday" whole) misses. solutions_only's alone."""
    found = []
    for ln in lines:
        ws = split_words(ln)
        for k in range(len(ws)):
            for j in range(k, min(len(ws), k + 3)):
                m = DAY_SOLUTION.match(" ".join(v[4] for v in ws[k:j + 1]))
                if m and like(m[1].lower(), "solution") and number_of(m[2]) in expected:
                    found.append((number_of(m[2]), box_of(ws[k:j + 1])))
                    break
    return found
