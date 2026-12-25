"""The instruction a newspaper crossword prints between its heading and the ACROSS list, and the asterisks its clues print.

PREAMBLE_OVER (any paper whose clue column opens on lines over its ACROSS heading): columns() drops the lines over the
column's first heading ("the column's first line is ACROSS, DOWN or a clue"), so a printed instruction such as "Asterisked
clues have something in common and are not further defined" (FT No 13,359) was never filed. The rule, measured on the
page's own words and nothing else: the preamble is the unbroken stack of lines standing directly over the ACROSS heading
in the heading's column, flush with the heading's left edge, of the clue lines' print size, no further apart than a
line (PRE_GAP of its height). The stack ends at the first line that fails any of these, or is the title (it opens a
crossword's title row or names the setter: gale_preamble.TITLE, set in larger print), a prize notice, a postal address, a
clue (it opens on a number or ends on a count). A neighbouring article or advertisement is told by its gap, its left
edge and its size. The text stands only where two readers of different engines agree on it word for word
(gale_preamble.vote, the Listener's rule) and it passes the Listener's misread guards.

PREAMBLE_COLUMN (the same pages): the stack is flush with the clue column (the leftmost clue openings under the heading, clue_left), not
with the ACROSS heading, which a paper may centre over its column (FT No 11,303, 20 August 2003: a bold note one column wide, heading
centred under it); the column ends at the next column's clue numbers (CLUE_ROWS openings at one left edge, column_limit), not a
third of the window away, and a line may stand a whole line (WIDE_GAP) over the heading, as full_width's may.

FULL_WIDTH (the same rule, a note printed over both clue columns): a note two lines wide under the grid, flush with the clue block's
left edge (the ACROSS heading may stand centred over its column, not flush) and ending inside the window, is taken by full_width where
it has more lines than the heading column's stack; the block's left edge is the leftmost clue opening under the heading, so an
advertisement's figures beside the column do not move it. The same size, gap, title, notice, address and clue guards apply.

STAR_LEAD (the same pages): a clue's opening "12 * Text" is a printed asterisk (the preamble explains it); the filer's
text cleaning cut every one. A star printed before the number ("*11 Permit", FT 1989: STAR_BEFORE) counts the same. The asterisk goes back on a clue (as its first character, "*Text", as the page's clues
are filed by hand) where at least STAR_READERS readers read it between the clue's number and its words.

The functions are pure (words in, text out); file_archive_org_puzzles.preamble_read calls them on the readers the clue
read voted.
"""
import re
import statistics
from collections import Counter

import boilerplate
import gale_preamble as gp
import ocr_clues
import quotes
from groups import entry_id

#: A line over the heading is the preamble's when it is no further than this share of the clue lines' height
#: under the line above it, its left edge within PRE_LEFT of that height of the heading's, its height within
#: PRE_SIZE of the clue lines' median.
PRE_GAP, PRE_LEFT, PRE_SIZE = 0.6, 0.8, (0.75, 1.35)
#: A note over both columns (full_width) may stand a whole line over the heading or the line above it: a word-level reader's
#: boxes are tight to the letters, so the space a heading sets round itself is wider in them than in a line reader's.
WIDE_GAP = 1.0
#: ... and its left edge within WIDE_LEFT of that height of the clue block's (a starred clue's star, or a note set in larger print,
#: hangs a little way out).
WIDE_LEFT = 1.5
#: The clue openings that make a block's left edge (clue_left).
CLUE_ROWS = 3
#: The lines of a prize notice's or an entry form's: a postal address, "send", an envelope, a postcode.
ADDRESS = re.compile(r"\b(?:send|post(?:ed)?|address|envelope|competition|prize|winners?|Editor|Bridge|London|"
                     r"Southwark|solutions?\s+(?:to|must|should))\b|\b[A-Z]{1,2}\d{1,2}\s?\d[A-Z]{2}\b", re.IGNORECASE)
#: A line that is a clue's: it opens on its number, or ends on its count.
#: An advertisement or a marketing consent line (the Independent's "You would like to receive additional offers and information sent
#: by Independent Print Limited") is no setter's note.
ADVERT = re.compile(r"\badditional\s+offers\b|\bPrint\s+Limited\b|\bsent\s+by\s+(?:The\s+)?Independent\b|\bunsubscribe\b|\bterms\s+and\s+conditions\b|"
                    r"\bwww\.|\.co\.uk\b|\bsubscri(?:be|ption)\b", re.IGNORECASE)
CLUE_LINE = re.compile(r"^\W{0,2}\d{1,2}\b|\(\s*\d[\d,\-\s]*\)?\W*$")
#: A clue's opening number, a star, and its words ("12 * Text", "12*Text").
STAR_LEAD = re.compile(r"^\W{0,2}(\d{1,2})\s?[*∗✱]\s?(?=\S)")
#: A clue's printed star before its number ("*1 Swallowing", "*11 Permit": the FT of 1989 stars them so).
STAR_WORD = re.compile(r"\bstar(?:red|s)?\b|\basterisk|[*∗✱]", re.IGNORECASE)
STAR_BEFORE = re.compile(r"^[*∗✱]\s?(\d{1,2})(?=\D)")
#: A clue's opening: its number, then letters ("1 Glorify", "*11 Permit", "1Glorify").
CLUE_OPEN = re.compile(r"^\W{0,2}\d{1,2}(?=\D)\W{0,2}\s*[A-Za-z]{2}")
#: A clue number standing alone in a word box.
NUMBER_BOX = re.compile(r"^\W{0,2}\d{1,2}\W{0,2}$")
STAR_READERS = 2


def rows_of(boxes):
    """`boxes` ((x0, y0, x1, y1, text), a line's or a word's each) joined into rows: boxes whose centres stand within half
    the shorter one's height of the row's are one row (a word-level reader's line is its words)."""
    rows = []
    for w in sorted(boxes, key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        for r in rows:
            if abs((w[1] + w[3]) / 2 - (r[1] + r[3]) / 2) <= 0.5 * min(w[3] - w[1], r[3] - r[1]):
                r[:] = [min(r[0], w[0]), min(r[1], w[1]), max(r[2], w[2]), max(r[3], w[3]), r[4] + [w]]
                break
        else:
            rows.append([w[0], w[1], w[2], w[3], [w]])
    return [(r[0], r[1], r[2], r[3], " ".join(x[4] for x in sorted(r[4], key=lambda x: x[0]))) for r in rows]


def column_limit(words, left, right, med=None):
    """The x the text of the clue column opening at `left` stops at: the left edge of the nearest other clue column right of it in
    the window, else `right`. A column is CLUE_ROWS boxes opening on a clue number at one left edge (within a line's height `med`),
    at least three lines right of `left`; without `med` (the old call) the column must stand a third of the window's width away."""
    if med is None:
        far = left + (right - left) / 3
        starts = [w[0] for w in words if w[0] >= far and w[0] < right and re.match(r"\W{0,2}\d{1,2}\b", w[4])]
        return min(starts) - 5 if starts else right
    xs = sorted(w[0] for w in words if left + 3 * med <= w[0] < right and re.match(r"\W{0,2}\d{1,2}\b", w[4]))
    col = next((x for x in xs if sum(1 for y in xs if x <= y <= x + med) >= CLUE_ROWS), None)
    return col - 5 if col is not None else right


def openers(boxes, med):
    """The boxes of `boxes` that open a clue: "1 Glorify" in one box, or a lone number with a box carrying letters within a
    line's height to its right and level with it (an advertisement's figure beside the column has none)."""
    out = []
    for w in boxes:
        text = w[4].strip()
        if w[3] <= w[1]:
            continue
        if CLUE_OPEN.match(text) or (NUMBER_BOX.match(text) and any(
                v is not w and 0 <= v[0] - w[2] <= med and abs((v[1] + v[3]) / 2 - (w[1] + w[3]) / 2) <= 0.5 * med
                and re.search(r"[A-Za-z]{2}", v[4]) for v in boxes)):
            out.append(w)
    return out


def clue_left(boxes, heading, med):
    """The x the clue block's left edge stands at: the leftmost x, left of the heading's centre, at which at least CLUE_ROWS
    clue openings under the heading start within a line's height of it, or None. A lone figure at the window's edge has no
    such company."""
    centre = (heading[2] + heading[3]) / 2
    xs = sorted(w[0] for w in openers([w for w in boxes if (w[1] + w[3]) / 2 > heading[1] and w[0] <= centre], med))
    return next((x for x in xs if sum(1 for y in xs if x <= y <= x + med) >= CLUE_ROWS), None)


def beside(boxes, left, row, med):
    """Whether a clue column right of the block's left edge has a clue opening level with `row` ((x0, y0, x1, y1, text)):
    the line is then one of a column's own, not a note over the columns. A column is three or more openings at one left edge."""
    cols = [w for w in openers(boxes, med) if w[0] > left + 3 * med]
    return any(row[1] <= (w[1] + w[3]) / 2 <= row[3] and sum(1 for v in cols if v is not w and abs(v[0] - w[0]) <= med) >= 2
               for w in cols)


def full_width(boxes, heading, window, med):
    """[(y0, text)] the lines of a note printed over the whole clue block (both columns), top down, as stack_over takes
    them: the lines standing directly over the heading, flush with the clue block's left edge (the heading may stand
    centred, not flush) and ending inside the window, with no clue column's opening level with them; the same size, gap and
    line guards."""
    left = clue_left(boxes, heading, med)
    if left is None:
        return []
    top = heading[0]
    wx1 = window[1]
    rows = rows_of([w for w in boxes if left - WIDE_LEFT * med <= w[0] < wx1 and w[3] > w[1]])
    over = sorted((w for w in rows if w[2] <= wx1 + 10 and w[3] <= top + 0.3 * med), key=lambda w: -w[3])
    out = []
    for w in over:
        gap = top - w[3]
        if gap < -0.5 * med:
            continue
        text = w[4].strip()
        if (gap > WIDE_GAP * med or abs(w[0] - left) > WIDE_LEFT * med
                or not PRE_SIZE[0] * med <= w[3] - w[1] <= PRE_SIZE[1] * med
                or gp.TITLE.search(text) or gp.NOTICE_START.search(text) or gp.FORM.match(text)
                or ADDRESS.search(text) or CLUE_LINE.search(text) or not re.search(r"[A-Za-z]{2}", text)
                or beside(boxes, left, w, med)):
            break
        out.insert(0, (w[1], text))
        top = w[1]
    return out


#: A box that ends within this many line heights of the window's right edge and is narrower than CRUMB lines is a crumb of the
#: next print column the crop cut through ("Co", "Hig" down the 1988-06-03 window's edge), no word of the window's.
CRUMB = 2.0
#: A byline ("Set by Cinephile"): no instruction, and no part of one.
#: A clue's opening number inside a line (" 25 I, giving place to"): the line runs on into the next print column, whose clue is level
#: with it; "1 across" and "3 Down" are a note's own references.
MID_CLUE = re.compile(r"\s\d{1,2}\s*(?!(?i:across|down)\b)[A-Z]")
BYLINE = re.compile(r"\bset\s+by\b|^\W*by\s+[A-Z]", re.IGNORECASE)


def top_over(boxes, heading, window, med):
    """[(y0, text)] the lines of a note printed over the grid, between the title and byline and the grid, when nothing stands
    directly over the heading (stack_over's note and full_width's): the window's rows over the heading, minus the crumbs of a
    neighbouring column its right edge cut, are cut into runs by the rows that are not an instruction's (a title, a byline, a
    prize notice, an address, a clue's number or count, a different size, or no letters) and by a gap over a line or a left
    edge a line off the run's; the note is the one run that reads as a sentence. None (no lines) where a clue opens over the heading
    (a second list stands there, and its lines run on), or where two runs read as sentences (news text, not the setter's) or a run follows the note closely (its rest, perhaps)."""
    wx0, wx1 = window
    # The note stands flush with the clue block's left edge (a neighbouring article's lines level with the heading do not).
    # What a neighbouring feature prints left of that edge (a sudoku's letters beside an Independent on Sunday column) is cut
    # before the boxes are joined into rows, as full_width cuts it: joined, each line of the note started at the letter.
    left = clue_left(boxes, heading, med)
    if left is None:
        return []
    keep = [w for w in boxes if max(wx0 - 5, left - WIDE_LEFT * med) <= w[0] < wx1 and w[3] > w[1]
            and not (w[2] >= wx1 - 0.5 * med and w[2] - w[0] < CRUMB * med)]
    over = [w for w in keep if w[3] <= heading[0] + 0.3 * med]
    # A number a word-level reader boxes mid-line ("all the 13 letters"), a word hard on its left, opens no clue.
    if any(not any(v is not o and 0 <= o[0] - v[2] <= med and abs((v[1] + v[3]) / 2 - (o[1] + o[3]) / 2) <= 0.5 * med
                   for v in over) for o in openers(over, med)):
        return []
    runs, run = [], []
    for w in sorted(rows_of(over), key=lambda r: r[1]):
        text = w[4].strip()
        if (not PRE_SIZE[0] * med <= w[3] - w[1] <= PRE_SIZE[1] * med
                or gp.TITLE.search(text) or BYLINE.search(text) or gp.NOTICE_START.search(text) or gp.FORM.match(text)
                or ADDRESS.search(text) or CLUE_LINE.search(text) or MID_CLUE.search(text) or not re.search(r"[A-Za-z]{2}", text)):
            runs.append(run)
            run = []
            continue
        if run and (w[1] - run[-1][3] > WIDE_GAP * med or abs(w[0] - run[0][0]) > PRE_LEFT * med):
            runs.append(run)
            run = []
        run.append(w)
    runs.append(run)
    notes = [r for r in runs if r and abs(r[0][0] - left) <= WIDE_LEFT * med
             and sentence(gp.joined([(w[1], w[1], w[4].strip()) for w in r]))]
    if len(notes) != 1:
        return []
    # A line of another run right under the note's last one (a centred last line, off the run's left edge) may be the note's own
    # rest: no part of a note is taken.
    last = notes[0][-1]
    if any(r and r is not notes[0] and last[1] < r[0][1] <= last[3] + WIDE_GAP * med for r in runs):
        return []
    return [(w[1], w[4].strip()) for w in notes[0]]


def stack_over(words, heading, window):
    """[(y0, text)] the preamble's lines of one reader, top down (possibly none): `words` its (x0, y0, x1, y1, text) boxes,
    `heading` the (y0, y1, x0, x1, text) line of the ACROSS heading, `window` the (x0, x1) of the column it heads. A note
    printed over both columns (full_width) stands where it has more lines than the heading column's stack. The note is
    flush with the clue column (PREAMBLE_COLUMN) or with the heading: the longer stack stands (one cut short by the other's edge is a part)."""
    col, head = _stack_over(words, heading, window, True), _stack_over(words, heading, window, False)
    return head if sum(len(t) for _, t in head) > sum(len(t) for _, t in col) else col


def _stack_over(words, heading, window, column):
    """stack_over's rule with the note's left edge the clue column's (`column`) or the heading's."""
    wx0, wx1 = window
    boxes = words
    # PREAMBLE_COLUMN: the note stands flush with the clue column (its numbers), not with the ACROSS heading, which may be
    # centred over the column; the column ends at the next column's clue numbers.
    below_all = [w for w in words if wx0 - 5 <= w[0] < wx1 and w[1] >= heading[1] - 2 and w[3] > w[1]]
    left = heading[2]
    if column and len(below_all) >= 3:
        med0 = statistics.median(w[3] - w[1] for w in below_all)
        cl = clue_left(boxes, heading, med0)
        if cl is not None and cl <= heading[2] + PRE_LEFT * med0:
            left = cl
        wx1 = column_limit(words, left, wx1, med0)
    else:
        wx1 = column_limit(words, left, wx1)
    top = heading[0]
    words = rows_of([w for w in words if wx0 - 5 <= w[0] < wx1 and w[3] > w[1]])
    below = [w for w in words if wx0 - 5 <= w[0] < wx1 and w[1] >= heading[1] - 2 and w[3] > w[1]]
    if len(below) < 3:
        return []
    med = statistics.median(w[3] - w[1] for w in below)
    over = sorted((w for w in words if wx0 - 5 <= w[0] < wx1 and w[2] <= wx1 + 10 and w[3] <= top + 0.3 * med and w[3] > w[1]),
                  key=lambda w: -w[3])
    out = []
    for w in over:
        gap = top - w[3]
        if gap < -0.5 * med:
            continue  # a twin box of the line taken (another crop of it)
        text = w[4].strip()
        if (gap > (WIDE_GAP if column else PRE_GAP) * med or abs(w[0] - left) > PRE_LEFT * med
                or not PRE_SIZE[0] * med <= w[3] - w[1] <= PRE_SIZE[1] * med
                or gp.TITLE.search(text) or gp.NOTICE_START.search(text) or gp.FORM.match(text)
                or ADDRESS.search(text) or ADVERT.search(text) or CLUE_LINE.search(text) or not re.search(r"[A-Za-z]{2}", text)):
            break
        out.insert(0, (w[1], text))
        top = w[1]
    wide = full_width(boxes, heading, window, med)
    if not out and not wide:
        return top_over(boxes, heading, window, med)
    return wide if len(wide) > len(out) else out


#: An instruction is a sentence: at least PRE_WORDS words, over half of them lower-case words ("SP FOR 18A", a clue's hint
#: set in capitals, is none).
PRE_WORDS = 5
#: The Times's standing note under its 1930s heading ("NOTE.-Figures in parentheses denote the number of letters in the words
#: required.") explains the counts and is no setter's instruction; nor is the Sunday Telegraph's over two
#: puzzles of one grid ("Pick which one you want to complete. The same frame is used for either.").
COUNTS_NOTE = re.compile(r"^\W*NOTE\W+(?:The\s+)?figures\s+in\s+parentheses\b|\bpick\s+which\s+one\s+you\s+want\b", re.IGNORECASE)


def sentence(text):
    """Whether `text` reads as a sentence of instruction: PRE_WORDS words or more, most of them words in lower case."""
    words = text.split()
    lower = [w for w in words if re.fullmatch(r"\W*[a-z]+[a-z'\u2019-]*\W*", w)]
    return len(words) >= PRE_WORDS and 2 * len(lower) > len(words)


def clue_block(head, grid_windows):
    """(x0, x1) the clue block the heading `head` ((y0, y1, x0, x1, text)) stands in, or None: from the left edge of the clue
    window its left edge is in to the furthest edge a word may end at in the windows that open at that window's top (a
    window's third element: the columns under a grid are windows of one top, the first allowed to run to the last's edge).
    PREAMBLE_BLOCK: the window of the column alone ended at the gutter, so a note printed over both columns (ending past it)
    was no line "inside the window" and every such note was dropped by the live read, though cached() and the tests, which
    are given the whole clue box, read it (FT No 7,386, 6 November 1990, Gale HS2302346369)."""
    mine = next((w for w in grid_windows if len(w) >= 4 and w[0] - 5 <= head[2] < w[1]), None)
    if mine is None:
        return None
    same = [w[2] for w in grid_windows if len(w) >= 4 and w[3] == mine[3] and w[2] is not None]
    return mine[0], max([mine[1], *same])


def word_ends(text):
    """The places `text` ends a word, counted in its characters without the spaces."""
    return {len("".join(text.split()[:i + 1])) for i in range(len(text.split()))}


def spaced_as_most(text, others):
    """`text` with a space at each place two or more of the `others` end a word that it runs on. No character changes."""
    counts = Counter(c for o in others for c in word_ends(gp.respaced(text, o)))
    letters = "".join(text.split())
    cuts = sorted(word_ends(text) | {c for c, n in counts.items() if n >= 2})
    return " ".join(letters[a:b] for a, b in zip([0, *cuts], cuts))


def preamble(readers, grid_windows):
    """The page's printed instruction (a string) or None. `readers` {reader: (words, columns)}: each reader's boxes
    and its columns() output ([[(y0, y1, x0, x1, text)]]); `grid_windows` the clue windows' (x0, x1, ...)."""
    texts, fams = [], []
    for name, (words, cols) in readers.items():
        head = next((ln for col in cols for ln in col if re.match(r"\W*ACROSS\W*$", ln[4], re.IGNORECASE)), None)
        win = head and clue_block(head, grid_windows)
        if not win:
            continue
        rows = stack_over(words, head, win)
        texts.append(gp.joined([(y, y, t) for y, t in rows]) if rows else "")
        fams.append(ocr_clues.family(name))
    got = [(t, f) for t, f in zip(texts, fams) if t]
    if not got or len(got) * 2 <= len(texts):
        return None
    # The vote prints a stretch in the first reading's spacing, which may run words together ("wordplaywith").
    got[0] = (spaced_as_most(got[0][0], [t for t, _ in got[1:]]), got[0][1])
    text = gp.vote([t for t, _ in got], [f for _, f in got])
    if not text:
        # The vote takes the first reading's spacing as the base: one that runs words together ("the13lettersnotindicated")
        # lines up with no other, so a failed vote is taken again with the reading of most words first.
        spaced = sorted(got, key=lambda g: -len(g[0].split()))
        text = gp.vote([t for t, _ in spaced], [f for _, f in spaced])
    # boilerplate.find: the paper's prize rubric, or clue lines taken for a note. Such a stack climbed out of the clues or into
    # the notice, so none of it is filed.
    if not text or not sentence(text) or boilerplate.find(text) or COUNTS_NOTE.search(text) or ADVERT.search(text) \
            or gp.NOT_PREAMBLE.search(text) or not gp.OPENED.match(text) \
            or gp.CAPITAL_INSIDE.search(text) or gp.COMMA_CAPITAL.search(text) or gp.HANGING.search(text) \
            or gp.AMBIGUOUS.search(text):
        return None
    return quotes.typeset(quotes.unwide(text))


def starred(cols_by_reader, before=True):
    """{(number, direction)} of the clues at least STAR_READERS readers read a star after the number of. `cols_by_reader`
    {reader: columns() output}; the direction is the heading the line stands under ("across", "down")."""
    from clue_text import heading_of
    seen = {}
    for cols in cols_by_reader.values():
        mine = set()
        way = None
        for col in cols:
            for ln in col:
                head = heading_of(ln[4])
                if head:
                    way = head.lower()
                    continue
                m = STAR_LEAD.match(ln[4]) or (before and STAR_BEFORE.match(ln[4]))
                if m and way:
                    mine.add((int(m.group(1)), way))
        for k in mine:
            seen[k] = seen.get(k, 0) + 1
    return {k for k, n in seen.items() if n >= STAR_READERS}


def apply(puzzle, cols_by_reader, readers, windows):
    """Lay the preamble and the printed stars on `puzzle` (in place). Never replaces a preamble the puzzle holds. Returns
    (preamble or None, [starred lights])."""
    text = None if puzzle.get("preamble") else preamble(readers, windows)
    if text:
        puzzle["preamble"] = text
    # A mark before a number is a speck as often as a star (the 1930s Times): it is one where the instruction speaks of stars.
    stars = starred(cols_by_reader, before=bool(STAR_WORD.search(puzzle.get("preamble") or "")))
    lit = []
    for e in puzzle.get("entries") or ():
        clue = e.get("clue")
        if isinstance(clue, dict) and clue.get("text") and (e.get("number"), str(e.get("direction")).lower()) in stars \
                and not clue["text"].startswith("*"):
            clue["text"] = "*" + clue["text"]
            lit.append(entry_id(e))
    return text, lit


def cached(rapid_dir, key):
    """The instruction the cached clue-window words of page `key` ("2010-04-14_13359", CROPS/rapid) hold over their ACROSS
    heading, voted as preamble() votes, or None (also with fewer than two cached readers): the rows a reread is due for."""
    import json
    import os
    readers, box, shown = {}, None, False
    for tag in ("en5", "ch", "times-c8d8d4712b"):
        path = os.path.join(rapid_dir, f"{key}.{tag}.json")
        try:
            with open(path) as f:
                held = json.load(f)
        except (OSError, ValueError):
            continue
        words = [tuple(w) for w in held.get("words") or ()]
        # The heading is set in capitals: a word-level reader's "Across" opening a note is not it.
        heads = [w for w in words if w[4].strip().upper() == "ACROSS"]
        head = next((w for w in heads if w[4].strip().isupper()), None) or next(iter(heads), None)
        if head and held.get("box"):
            readers[tag.split("-")[0]] = (words, [[(head[1], head[3], head[0], head[2], head[4])]])
            box = held["box"]
            # The two RapidOCR readers are read first: a page where neither shows a line over the heading is none (the
            # Tesseract file, the largest, is only opened for a page that may hold one).
            shown = shown or bool(stack_over(words, readers[tag.split("-")[0]][1][0][0], (held["box"][0], held["box"][2])))
        if tag == "ch" and not shown:
            return None
    if len(readers) < 2:
        return None
    return preamble(readers, [(box[0], box[2], box[2], box[1])])
