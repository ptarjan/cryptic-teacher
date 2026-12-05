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

STAR_LEAD (the same pages): a clue's opening "12 * Text" is a printed asterisk (the preamble explains it); the filer's
text cleaning cut every one. The asterisk goes back on a clue (as its first character, "*Text", as the page's clues
are filed by hand) where at least STAR_READERS readers read it between the clue's number and its words.

The functions are pure (words in, text out); file_archive_org_puzzles.preamble_read calls them on the readers the clue
read voted.
"""
import re
import statistics

import gale_preamble as gp
import ocr_clues
import quotes

#: A line over the heading is the preamble's when it is no further than this share of the clue lines' height
#: under the line above it, its left edge within PRE_LEFT of that height of the heading's, its height within
#: PRE_SIZE of the clue lines' median.
PRE_GAP, PRE_LEFT, PRE_SIZE = 0.6, 0.8, (0.75, 1.35)
#: The lines of a prize notice's or an entry form's: a postal address, "send", an envelope, a postcode.
ADDRESS = re.compile(r"\b(?:send|post(?:ed)?|address|envelope|competition|prize|winners?|Editor|Bridge|London|"
                     r"Southwark|solutions?\s+(?:to|must|should))\b|\b[A-Z]{1,2}\d{1,2}\s?\d[A-Z]{2}\b", re.IGNORECASE)
#: A line that is a clue's: it opens on its number, or ends on its count.
CLUE_LINE = re.compile(r"^\W{0,2}\d{1,2}\b|\(\s*\d[\d,\-\s]*\)?\W*$")
#: A clue's opening number, a star, and its words ("12 * Text", "12*Text").
STAR_LEAD = re.compile(r"^\W{0,2}(\d{1,2})\s?[*∗✱]\s?(?=\S)")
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


def column_limit(words, left, right):
    """The x the heading column's text stops at: the left edge of the nearest clue column right of `left` in the window
    (boxes opening on a clue number, at least a third of the window's width from `left`), else `right`."""
    far = left + (right - left) / 3
    starts = [w[0] for w in words if w[0] >= far and w[0] < right and re.match(r"\W{0,2}\d{1,2}\b", w[4])]
    return min(starts) - 5 if starts else right


def stack_over(words, heading, window):
    """[(y0, text)] the preamble's lines of one reader, top down (possibly none): `words` its (x0, y0, x1, y1, text) boxes,
    `heading` the (y0, y1, x0, x1, text) line of the ACROSS heading, `window` the (x0, x1) of the column it heads."""
    wx0, wx1 = window
    wx1 = column_limit(words, heading[2], wx1)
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
        if (gap > PRE_GAP * med or abs(w[0] - heading[2]) > PRE_LEFT * med
                or not PRE_SIZE[0] * med <= w[3] - w[1] <= PRE_SIZE[1] * med
                or gp.TITLE.search(text) or gp.NOTICE_START.search(text) or gp.FORM.match(text)
                or ADDRESS.search(text) or CLUE_LINE.search(text) or not re.search(r"[A-Za-z]{2}", text)):
            break
        out.insert(0, (w[1], text))
        top = w[1]
    return out


#: An instruction is a sentence: at least PRE_WORDS words, over half of them lower-case words ("SP FOR 18A", a clue's hint
#: set in capitals, is none).
PRE_WORDS = 5


def sentence(text):
    """Whether `text` reads as a sentence of instruction: PRE_WORDS words or more, most of them words in lower case."""
    words = text.split()
    lower = [w for w in words if re.fullmatch(r"\W*[a-z]+[a-z'\u2019-]*\W*", w)]
    return len(words) >= PRE_WORDS and 2 * len(lower) > len(words)


def preamble(readers, grid_windows):
    """The page's printed instruction (a string) or None. `readers` {reader: (words, columns)}: each reader's boxes
    and its columns() output ([[(y0, y1, x0, x1, text)]]); `grid_windows` the clue windows' (x0, x1, ...)."""
    texts, fams = [], []
    for name, (words, cols) in readers.items():
        head = next((ln for col in cols for ln in col if re.match(r"\W*ACROSS\W*$", ln[4], re.IGNORECASE)), None)
        win = head and next(((w[0], w[1]) for w in grid_windows if len(w) >= 4 and w[0] - 5 <= head[2] < w[1]), None)
        if not win:
            continue
        rows = stack_over(words, head, win)
        texts.append(gp.joined([(y, y, t) for y, t in rows]) if rows else "")
        fams.append(ocr_clues.family(name))
    got = [(t, f) for t, f in zip(texts, fams) if t]
    if not got or len(got) * 2 <= len(texts):
        return None
    text = gp.vote([t for t, _ in got], [f for _, f in got])
    if not text or not sentence(text) or gp.NOT_PREAMBLE.search(text) or not gp.OPENED.match(text) \
            or gp.CAPITAL_INSIDE.search(text) or gp.COMMA_CAPITAL.search(text) or gp.HANGING.search(text) \
            or gp.AMBIGUOUS.search(text):
        return None
    return quotes.typeset(quotes.unwide(text))


def starred(cols_by_reader):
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
                m = STAR_LEAD.match(ln[4])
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
    stars = starred(cols_by_reader)
    lit = []
    for e in puzzle.get("entries") or ():
        clue = e.get("clue")
        if isinstance(clue, dict) and clue.get("text") and (e.get("number"), str(e.get("direction")).lower()) in stars \
                and not clue["text"].startswith("*"):
            clue["text"] = "*" + clue["text"]
            lit.append(f"{e['number']}-{e['direction']}")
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
            held = json.load(open(path))
        except (OSError, ValueError):
            continue
        words = [tuple(w) for w in held.get("words") or ()]
        head = next((w for w in words if w[4].strip().upper() == "ACROSS"), None)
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
