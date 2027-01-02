"""A clue's words as several readings print them: a lost or garbled line found again, a cut line's words put back, two readings
laid beside each other, and which wording is kept when they differ.

Split off tools/file_archive_org_puzzles.py ("an edition", "the per-edition queue") unchanged, which imports every name back.
Nothing here imports it. A test that patches a name moved here patches it here: the functions beside it look it up in this
module.
"""
import contextlib
import contextvars
import copy
import functools
import itertools
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

import clue_text
import crop_window
import enumeration
import file_trove_puzzles as ftp
import ocr_clues
import ocr_retry
import punctuation
import source_rows
import vlm_reader as vlm
from fa_lights import TOOL
from fa_page import CLUE_COUNT_END, NUMBERED_LINE, _COUNT_END, lost_numbers_inside
from file_penguin_puzzle import separators
from groups import entry_id
from interleaved import CLUE_TOKEN, _REFERS, interleaved_clues
from ocr_clues import READERS, suspect

#: The narrowest crop (pixels) alone_words reads.
MIN_TILE = 16


def count_closed_text(text, enum, cells, count_from, others):
    """`text` cut where its own count closes it (mend_run_on_clues.closed_range: the one count that fills the light, or a
    count never read with capital words ending the text), the same text when nothing follows the count or the cut is
    not clear; a line end's half word before the whole word goes too (whole_words). Any paper; the filed files are
    mended by the same rules."""
    import mend_run_on_clues as mend
    text = mend.whole_words(text)[0] if text else text
    try:
        got = mend.closed_range(text or "", str(enum) if enum else None, cells, count_from, others)
    except mend.Refused:
        return text
    return mend.cutter(got[0])(text)[0] if got else text


def words_of(text):
    """A clue's letters and digits, lower case, accents folded, for comparing readings."""
    return re.sub(r"[^a-z0-9]+", "", unicodedata.normalize("NFKD", (text or "").lower()))


#: LOST_LINE (read-time; any paper whose page has its columns' lines): a light no reading laid a clue on, whose clue's
#: line the readers lost whole (no reader's column has its number: the print's gap between the clues either side of it) or
#: kept as a number and a count with no words between ("13 (6,5)."), is read again in its own band: the page's pixels
#: between the previous clue's last line and the next clue's first line (the clue's own line when the readers kept it
#: wordless), the column's width, by each Tesseract variant of ocr_retry. At most LOST_LINE_MOST lights a page; the band
#: must measure LOST_LINE_LEAST to LOST_LINE_MOST_LINES of its neighbours' line heights, the variants must agree
#: (LOST_LINE_ALIKE, two of them), and the text must close on a count that fills the light.
LOST_LINE_MOST, LOST_LINE_LEAST, LOST_LINE_MOST_LINES, LOST_LINE_ALIKE = 3, 0.8, 5.0, 0.92
#: LOST_EDGE (LOST_LINE's band for a direction's first or last light): the room a last clue's line is looked for in when nothing
#: stands under it, in lines of the column's own height.
LOST_EDGE_LINES = 3


def lost_line_text(img, band, lid, cells, tail=""):
    """The clue the variants read in `band` of `img` for light `lid` of `cells` squares, with its enumeration, or None:
    one text that LOST_LINE_ALIKE-alike another variant's prints, led by the number, its words held as a pick's are
    (ocr_clues.held), closed on a count that fills the light."""
    outs = ocr_retry.read_line(img, (*band, ""))
    texts = [t for t in outs.values() if t.strip()]
    best = None
    for i, t in enumerate(texts):
        mine = ocr_retry.words_of(t)
        alike = sum(SequenceMatcher(None, mine, ocr_retry.words_of(o)).ratio() >= LOST_LINE_ALIKE
                    for j, o in enumerate(texts) if j != i)
        if mine and alike and (best is None or alike > best[0]):
            best = (alike, t)
    if best is None:
        return None
    text = re.sub(r"\s+", " ", (best[1] + " " + tail).strip()).strip()
    if not re.match(rf"\W{{0,3}}0?{lid.split('-')[0]}\b", text):
        return None
    count = re.search(r"\(\s*(\d{1,2}(?:\s*[,\-]\s*\d{1,2})*)\s*\)\W{0,2}$", text)
    if not count or clue_text.count_total(count.group(1)) != cells:
        return None
    body = ocr_clues.clean(ocr_clues.strip_count(clue_text.head_off(text)))
    if len(re.findall(r"[A-Za-z]{2,}", body)) < 2 or re.search(r"(?<![\w(,\-])\d{1,2}\s+[A-Za-z]", body):
        return None
    body = ocr_clues.held(body, [])
    if not body or not ocr_clues.tokens(body) or ocr_clues.merged(body):
        return None
    return body, re.sub(r"\s", "", count.group(1))


#: COLUMN_BREAK (LOST_LINE's band for a clue set across two columns): the light's clue head stands at the foot of the column
#: of the clue before it and its tail (the line(s) closing on a count, no number) at the top of the column of the clue after it,
#: where lost_line_band wants both in one column. LOST_BREAK_TAIL lines at most are taken as the tail.
LOST_BREAK_TAIL = 3


def lost_line_split(cols, lid, lengths):
    """((y0, y1, x0, x1), tail) of the head of clue `lid` set across a column break, or None: the clue before it ends on a
    count in one column of a reader, the clue after it opens another column of that reader whose lines above its number
    (no number of their own, at most LOST_BREAK_TAIL, each within 1.6 line heights of the next) close on a count; the head
    band is the room under the last line of the clue before it (to the next line of its column, else LOST_EDGE_LINES lines)."""
    n, direction = lid.split("-")
    names = sorted(int(k.split("-")[0]) for k in lengths if k.endswith("-" + direction))
    before = [m for m in names if m < int(n)][-1:]
    after = [m for m in names if m > int(n)][:1]
    if not before or not after:
        return None
    for reader in ("ch", "en5", "times", "djvu"):
        if reader not in cols:
            continue
        one = {reader: cols[reader]}
        a_lines, _ = ocr_retry.clue_lines(one, f"{before[0]}-{direction}")
        b_lines, _ = ocr_retry.clue_lines(one, f"{after[0]}-{direction}")
        if not a_lines or not b_lines or not re.search(r"\)\W*$", str(a_lines[-1][4])):
            continue
        a, b = a_lines[-1], b_lines[0]
        col_a = next((c for c in cols[reader] if a in c), None)
        col_b = next((c for c in cols[reader] if b in c), None)
        if col_a is None or col_b is None or col_a is col_b:
            continue
        above = sorted((l for l in col_b if l[1] <= b[0] + 1 and l is not b), key=lambda l: l[0])
        height = sorted(l[1] - l[0] for l in b_lines)[len(b_lines) // 2]
        tail, edge = [], b
        for line in reversed(above):
            if len(tail) >= LOST_BREAK_TAIL or re.match(r"\W{0,2}\d", str(line[4])) or edge[0] - line[1] > 0.6 * height:
                break
            tail.insert(0, line)
            edge = line
        if not tail or not re.search(r"\(\s*\d{1,2}(?:\s*[,\-]\s*\d{1,2})*\s*\)\W{0,3}$", str(tail[-1][4])):
            continue
        if height <= 0 or any(l in b_lines for l in tail):
            continue
        later = sorted((l for l in col_a if l is not a and l[0] >= a[1]), key=lambda l: l[0])
        top = a[1]
        bottom = later[0][0] if later else a[1] + LOST_EDGE_LINES * height
        if not LOST_LINE_LEAST * height <= bottom - top <= LOST_LINE_MOST_LINES * 1.3 * height:
            continue
        x0, x1 = min(l[2] for l in col_a), max(l[3] for l in col_a)
        if x1 - x0 >= MIN_TILE and bottom - top >= MIN_TILE / 2:
            return (top, bottom, x0, x1), " ".join(str(l[4]).strip() for l in tail)
    return None


#: COLUMN_TOP (LOST_LINE's band for a clue whose head the column's window cut): the clue before the light ends a column on a
#: count, the clue after it is the first numbered line of the next column, and the light's own number and first line(s) stand
#: above that column's first read line (cut off by the window's top edge, or lost): no reader printed its number. The band
#: runs from LOST_EDGE_LINES line heights over the column's first line (the page's own pixels, the reader's window being no
#: guide there) down to the first line of the clue after it; lost_line_text keeps a text only when it opens on the light's
#: number, two variants agree and its count fills the light.
def lost_line_top(cols, lid, lengths):
    """(y0, y1, x0, x1) of the room over the column that opens with the clue after light `lid`, or None."""
    n, direction = lid.split("-")
    names = sorted(int(k.split("-")[0]) for k in lengths if k.endswith("-" + direction))
    before = [m for m in names if m < int(n)][-1:]
    after = [m for m in names if m > int(n)][:1]
    if not before or not after:
        return None
    for reader in ("ch", "en5", "times", "djvu"):
        if reader not in cols:
            continue
        one = {reader: cols[reader]}
        a_lines, _ = ocr_retry.clue_lines(one, f"{before[0]}-{direction}")
        b_lines, _ = ocr_retry.clue_lines(one, f"{after[0]}-{direction}")
        if not a_lines or not b_lines or not re.search(r"\)\W*$", str(a_lines[-1][4])):
            continue
        a, b = a_lines[-1], b_lines[0]
        col_a = next((c for c in cols[reader] if a in c), None)
        col_b = next((c for c in cols[reader] if b in c), None)
        if col_a is None or col_b is None or col_a is col_b:
            continue
        above = [l for l in col_b if l is not b and l[0] < b[0]]
        if any(re.match(r"\W{0,2}\d", str(l[4])) for l in above):
            continue
        height = sorted(l[1] - l[0] for l in b_lines)[len(b_lines) // 2]
        if height <= 0:
            continue
        top = min([l[0] for l in above] + [b[0]]) - LOST_EDGE_LINES * height
        top = max(top, 0)
        if not LOST_LINE_LEAST * height <= b[0] - top <= LOST_LINE_MOST_LINES * 1.3 * height:
            continue
        x0, x1 = min(l[2] for l in col_b), max(l[3] for l in col_b)
        if x1 - x0 >= MIN_TILE and b[0] - top >= MIN_TILE / 2:
            return (int(top), int(b[0]), int(x0), int(x1))
    return None


#: LOST_SIDE (LOST_LINE's band across two print columns): a gap band as wide as a column of lines that two printed columns share
#: (a reader's line run across the gutter: "4 There's one thing 22 Weaver who was translated (6)." with the next row of both
#: columns lost) reads as the left column's text then the right's, so the right clue's number does not open it. The band is read
#: again in each piece the page's own pixels part at a vertical gutter (a clear run of LOST_SIDE_GUTTER line heights through
#: the whole band), at most LOST_SIDE_PIECES pieces of at least LOST_SIDE_WIDE line heights; lost_line_text keeps a text only
#: when it opens on the light's number and closes on a count that fills it, so a piece of the other column reads nothing.
LOST_SIDE_GUTTER, LOST_SIDE_WIDE, LOST_SIDE_PIECES, LOST_SIDE_INK = 0.6, 4.0, 3, 128


def lost_line_pieces(img, band, height):
    """The (y0, y1, x0, x1) pieces of `band` that vertical gutters part (LOST_SIDE), right to left, or [] when the band has none
    (or `img` is not a page image)."""
    try:
        import numpy as np
        y0, y1, x0, x1 = (int(v) for v in band)
        ink = (np.asarray(img.crop((x0, y0, x1, y1)).convert("L")) < LOST_SIDE_INK).any(axis=0)
    except Exception:  # not an image, or no pixels: the band has no pieces
        return []
    if height <= 0 or len(ink) < 2:
        return []
    cuts, i = [], 0
    while i < len(ink):
        if ink[i]:
            i += 1
            continue
        j = i
        while j < len(ink) and not ink[j]:
            j += 1
        if i > 0 and j < len(ink) and j - i >= LOST_SIDE_GUTTER * height:
            cuts.append((i, j))
        i = j
    edges = [0] + [v for a, b in cuts for v in (a, b)] + [len(ink)]
    pieces = [(x0 + edges[k], x0 + edges[k + 1]) for k in range(0, len(edges), 2) if edges[k + 1] - edges[k] >= LOST_SIDE_WIDE * height]
    if len(pieces) < 2:
        return []
    return [(y0, y1, a, b) for a, b in reversed(pieces)][:LOST_SIDE_PIECES]


#: GARBLED_LINE (read-time; every paper whose page has its columns' lines): the page's only blanks are clues one flagged word
#: blocks ("'bk': not a word", "both read 'bk', not a word", "'l0ve': a digit inside a word", "'ab': a stray letter", "'Mc': a
#: letter lost from a name"): every reader printed the word garbled, so no vote between them can mend it. The clue's own line
#: band (the lines of its number to its count in a reader's column, the column's width) is read again, by each Tesseract variant
#: (lost_line_text) and, when those leave it blank, by the VLM crop (vlm.read of that band alone, as LOST_LINE's band is read).
#: The new text is kept only when it leads with the light's number, closes on a count that fills the light, passes unfit_held
#: (no word suspect() flags), and reads like the line the readers printed (AGREE_SIMILAR of its words, so a neighbour's clue or
#: an invention is never laid). At most LOST_LINE_MOST lights a page, and only when every blank of the page is such a clue.
#: GARBLED_KIND (the same reread for the same kind of blank: the readers printed the clue's own line and the verdict names a flaw in
#: it, not a line lost or a count that does not fit): the vote's "no other reading has 'w'" (one word a reader alone printed),
#: bled()'s "holds a bracket it never pairs: '...'" (a count torn open, or a speck) and "starts mid-clue" (the opening lost, the
#: line begins small). Cached verdicts of Gale Telegraph 1930-49 (1-3 blanks, 100 of 396 pages): 17 more pages, 27 lights, take the
#: reread (10 pages did before); the band the readers' lines give it and the reread's own gates (garbled_accept) decide the rest.
GARBLED_WHY = re.compile(r"(?:both read )?(['\"]).+?\1(?::|, )")
GARBLED_KIND_WHY = re.compile(r"(?:(?:no other reading has|holds a bracket it never pairs:) (['\"]).+?\1|starts mid-clue)$")


def garbled_kind(why):
    """Whether blank reason `why` is one of GARBLED_KIND's: the vote's lone word, a bracket never paired, an opening lost."""
    return bool(GARBLED_KIND_WHY.match(str(why or "")))


def garbled_blank(why):
    """Whether blank reason `why` names a flaw in a clue the readers printed (one flagged word, or GARBLED_KIND's), not a lost line
    or a bad count."""
    return bool(GARBLED_WHY.match(str(why or ""))) or garbled_kind(why)


def garbled_band(cols, lid):
    """((y0, y1, x0, x1), the readers' line text) of clue `lid`'s own lines in the first reader's column that has them, or None.
    BAND_WIDTH: the band's width is that of the print column as the readers measured it, not the first reader's alone: a reader's
    column ends where its window did, so a clue's lines are cut mid-word there ("Not the first time, obvi"), and the other readers'
    columns of the same print column (their x ranges meet the first's) hold the rest. The band's rows and text are the first reader's."""
    try:
        cut = cols_cut(cols, lid)  # CROP_CUT: a number inside a box joined across a gutter opens the line the reread reads
    except (TypeError, ValueError, IndexError, AttributeError):
        cut = cols
    band = None
    for reader in ("ch", "en5", "times", "djvu"):
        if reader not in cut:
            continue
        own, _ = ocr_retry.clue_lines({reader: cut[reader]}, lid)
        found = next((col for col in cut[reader] if own and any(line in col for line in own)), None)
        if not own or not found:
            continue
        if cut[reader] is not cols[reader]:
            left = min(l[2] for l in own)
            found = [l for l in found if l[2] >= left - (l[1] - l[0])]  # the cut's right piece, not the left column's lines
        x0, x1 = min(l[2] for l in found), max(l[3] for l in found)
        if x1 - x0 < MIN_TILE:
            continue
        if band is None:
            band = [(min(l[0] for l in own), max(l[1] for l in own), x0, x1), " ".join(str(l[4]) for l in own)]
        elif x0 < band[0][3] and x1 > band[0][2]:  # BAND_WIDTH: the same print column, as another reader's window ended it
            band[0] = (band[0][0], band[0][1], min(band[0][2], x0), max(band[0][3], x1))
    return tuple(band) if band else None


#: GARBLED_VOUCH: the flags a reread's word may stand against when an OCR reader's own lines spell it letter for letter. The reread
#: (the VLM's blind reading of the clue's band, or Tesseract's) is the second reader beside the OCR reader that printed the word the
#: same: a name, a foreign or dialect word, a spelling the lexicon lacks, a word the setter does repeat. Not the specks (a stray mark, a
#: digit, a lone letter: a letter-spaced word is respaced, never taken as printed).
GARBLED_VOUCH = ("not a word", "a word misread as a name", "a letter lost from a name", "an apostrophe for a letter",
                 "a capital inside a word", "an earlier word repeated inside the clue")
REPEATED = ocr_clues.EARLIER_REPEAT
GARBLED_FLAG = re.compile(r"^(['\"])(.+)\1: (.+)$")
#: CLOSEUP_CONTEXT: "a digit inside a word" ("IQ=150", "non-22dns", ".25 + n = 64") stands when the reread and an OCR reader print it
#: alike between the same two words: two readings agree on it, as agreed_tokens' VLM + one reader do for a stray letter or a name.
#: A lone letter ("s", a lost apostrophe) is not taken: the reading would have to be mended, not kept as it stands.
GARBLED_CONTEXT = ("a digit inside a word",)


#: LOOKALIKE_FOLD: a reread (the VLM's close-up) and an OCR reader that differ in no more than the print's lookalikes read alike: the
#: multiplication sign and x, 1/I/l, 0/O. The text kept is always the reread's own. Measured on the VLM corpus, the readers are the
#: ones that slip ("Iay down", "2l across", "3ft x 2ft"). A reread's own 1 or 0 folds only in a token of figures alone: in a token with
#: letters ("E11", "M1", "1S") it is the digit inside a word that GARBLED_CONTEXT must see printed alike, not a reader's letter.
def alike_word(word):
    """`word` (lower case) with the lookalikes folded: the multiplication sign is x, 1 and l are i, 0 is o."""
    return re.sub(r"[1l]", "i", str(word).replace("\u00d7", "x")).replace("0", "o")


def alike_foldable(word):
    """Whether a reread's `word` may stand for a reader's lookalikes: no 1 or 0 in a token that holds letters too (LOOKALIKE_FOLD)."""
    return not (re.search(r"[01]", word) and re.search(r"[a-z]", word))


def words_alike(text, reread=False):
    """words_of(`text`) with the lookalikes folded (LOOKALIKE_FOLD); a `reread`'s tokens that alike_foldable refuses are left as they
    stand. Compared with the other reading's words_alike when words_of differ."""
    text = unicodedata.normalize("NFKD", str(text or "").lower()).replace("\u00d7", "x")
    return "".join(alike_word(tok) if not reread or alike_foldable(tok) else tok for tok in re.findall(r"[a-z0-9]+", text))


def context_alike(mine, key, theirs):
    """Whether the token `key` of the reread's words `mine` stands in the reader's words `theirs` between the same neighbours
    (a neighbour absent where `key` opens or closes the clue). Tokens that differ only in lookalikes are the same (LOOKALIKE_FOLD)."""
    def same(a, b):
        return a == b or (alike_foldable(a) and alike_word(a) == alike_word(b))
    for k, word in enumerate(mine):
        if word != key:
            continue
        left, right = mine[k - 1] if k else None, mine[k + 1] if k + 1 < len(mine) else None
        if not any(same(key, w) and (left is None or (i and same(left, theirs[i - 1])))
                   and (right is None or (i + 1 < len(theirs) and same(right, theirs[i + 1]))) for i, w in enumerate(theirs)):
            return False
    return key in mine


def garbled_vouchable(why):
    """Whether blank reason `why` flags a word GARBLED_VOUCH lets a reread's agreement with an OCR reader stand."""
    why = str(why or "")
    return why.startswith("both read ") or any(why.endswith(f": {flag}") for flag in GARBLED_VOUCH)


GARBLED_END = 3


def garbled_ends_alike(body, readers, cells):
    """Whether a reread `body` that closes on no count ends where the clue does: its last GARBLED_END words (all of them when the clue
    is that short, at least two) are those an OCR reader's own lines end on, that reader's lines closing on a count that fills `cells`,
    or two readers' lines ending alike where neither printed the count."""
    mine = re.findall(r"[a-z]+(?:'[a-z]+)?", body.lower())
    if len(mine) < 2:
        return False
    uncounted = 0
    for text in readers:
        closing = re.search(r"\(\s*(\d{1,2}(?:\s*[,\-]\s*\d{1,2})*)\s*\)\W{0,2}$", str(text))
        if closing and clue_text.count_total(closing.group(1)) != cells:
            continue
        cut = str(text)[:closing.start() if closing else None].lower()
        # a word the print broke at a line's end ("Con- fucianist") is one word in the reread: the reader's text is tried as it stands and joined
        for theirs in (cut, re.sub(r"(?<=[a-z])-\s+(?=[a-z])", "", cut)):
            theirs = re.findall(r"[a-z]+(?:'[a-z]+)?", theirs)
            n = min(GARBLED_END, len(mine), len(theirs))
            if n >= 2 and mine[-n:] == theirs[-n:]:
                if closing:
                    return True
                uncounted += 1
                break
    return uncounted >= 2


def garbled_box(box, size):
    """`box` (x0, y0, x1, y1) of a clue's band grown to the VLM's least crop (vlm.MIN_BOX) about its centre, kept inside the page
    of `size`: a one-line clue's band is far under it, and vlm.too_small() then left the clue unasked. The crop holds a neighbour's line
    or two; garbled_own() cuts the reply to the clue's own lines."""
    need_w, need_h = vlm.MIN_BOX
    out = list(box)
    for a, b, need, room in ((0, 2, need_w, size[0]), (1, 3, need_h, size[1])):
        extra = need - (out[b] - out[a])
        if extra > 0:
            out[a] = max(0, min(out[a] - extra // 2 - 1, room - need))
            out[b] = min(room, max(out[b], out[a] + need))
    return tuple(int(v) for v in out)


#: a line that is a count or its end alone ("(7)", "3, 5 or 2, 6)"), not one opening on a clue's number (CUT_COUNTLESS)
COUNT_LINE = re.compile(r"\W{0,3}\d{1,2}(?:\s*(?:[,\-]|or)\s*\d{1,2})*\s*\)")


def garbled_own(text, lid, cells, readers=()):
    """`text`, a reread of a clue's band, cut to the clue's own lines when the band held more: from the line that opens on the light's
    number to the first line closing on a count that fills `cells` (a neighbour's line over it or under it, the band's overreach).
    CLOSEUP_OWN: a reply that already opens on the number is cut too when its clue closes before the reply ends (the clue below
    stood under it: "15 Nroht the skate (9). / 3 In fiction they went abroad / (9)"), and a line that opens on another clue's number
    ends the span before its count is looked at (13's lost count, then "14 Easy to understand (5)" with the same count, ran
    two clues together). A reply with no such span is returned as it was.
    CUT_COUNTLESS: a count line ("(7)", "3, 5 or 2, 6)") is no line opening on light 7 or 3; and where the clue's own lines, under a
    neighbour's tail, close on no count at all, they are still cut above the line opening on a later clue's number. Lines that only run to the reply's end may be a column's foot, the clue going on in the next column ("15 With
    her this"), which two readers end alike too: those are cut only when a reader of `readers` (their texts of the clue) ends on the
    same words and a count that fills the light. garbled_accept then asks of the cut what it asks of any countless reply."""
    text = str(text or "")
    number = lid.split("-")[0]
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return text
    for i, ln in enumerate(lines):
        if not re.match(rf"\W{{0,3}}0?{number}\b", ln) or COUNT_LINE.match(ln):
            continue
        end, counted = None, False
        for j in range(i, len(lines)):
            if j > i and re.match(r"\W{0,3}\d{1,2}\b\s*[A-Za-z]", lines[j]):
                if int(re.match(r"\W{0,3}(\d+)", lines[j]).group(1)) > int(number):
                    end = j
                break
            closing = re.search(r"\(\s*(\d{1,2}(?:\s*[,\-]\s*\d{1,2})*)\s*\)\W{0,2}$", lines[j])
            if closing and clue_text.count_total(closing.group(1)) == cells:
                return " ".join(lines[i:j + 1])
            counted = counted or bool(closing)
        if not i or counted:
            return text  # CUT_COUNTLESS cuts a clue that printed no count: one with a count that does not fill stays as it was
        cut = " ".join(lines[i:end])
        sure = [r for r in readers if re.search(r"\(\s*\d{1,2}(?:\s*[,\-]\s*\d{1,2})*\s*\)\W{0,2}$", str(r))]
        return cut if end or garbled_ends_alike(cut, sure, cells) else text
    return text


def garbled_readers(cols, lid):
    """Each reader's own lines of clue `lid` as one text a reader (the readers' columns `cols`, cut as garbled_band cuts them)."""
    try:
        cut = cols_cut(cols, lid)
    except (TypeError, ValueError, IndexError, AttributeError):
        cut = cols
    out = []
    for reader in cut:
        own, _ = ocr_retry.clue_lines({reader: cut[reader]}, lid)
        if own:
            out.append(" ".join(str(l[4]) for l in own))
    return out


def garbled_vouched(body, readers, enum, cells, printed, model=True):
    """(why, vouched): unfit_held()'s refusal of `body` (None when it passes) once each flagged word GARBLED_VOUCH names, which an
    OCR reader of `readers` (their texts of the clue) spells letter for letter as often as `body` does, is taken as printed;
    `vouched` the words so taken. A word said again inside the clue is no fault to suspect(), but a model can double one: where
    strays() flags it, an OCR reader must print it as often."""
    def ours(t):
        return [r.strip(ocr_clues.EDGE).lower() for r in str(t).split()]

    mine, vouched = ours(body), []
    while True:
        held = [*printed, *vouched]
        why = unfit_held(body, enum, cells, held)
        if not why:
            raw = body.split()
            again = [raw[k] for k, w in ocr_clues.strays(body) if w == REPEATED]
            once = next((t for t in again if not any(ours(r).count(k) >= mine.count(k) for k in ours(t) for r in readers)), None)
            return (f"{once!r}: {REPEATED}" if once else None), vouched
        flag = GARBLED_FLAG.match(why)
        if not flag or flag.group(3) not in (*GARBLED_VOUCH, *GARBLED_CONTEXT) or len(vouched) > 4 or flag.group(2) in vouched:
            return why, vouched
        key = flag.group(2).strip(ocr_clues.EDGE).lower()
        if not model and ocr_clues.ocr_alone(key):
            return why, vouched  # LOOK_ALIKE: a CPU reread and an OCR reader are OCR both; the VLM's reread (`model`) is not
        if flag.group(3) in GARBLED_CONTEXT:
            if not any(context_alike(mine, key, ours(t)) for t in readers) or not reader_equals(body, readers):
                return why, vouched
        elif not any(ours(t).count(key) >= mine.count(key) for t in readers):
            return why, vouched
        vouched.append(flag.group(2))


CLUE_NUMBER_WORD = r"(?<![\w(,\-])\d{1,2}\s+[A-Za-z]"


def reader_equals(body, readers):
    """Whether an OCR reader of `readers` (their texts of the clue) has the words of the reread `body` and no others (CLOSEUP_NUMBER:
    a number or an odd token stands only on the two readings agreeing on the whole clue, as the BAND_ASK `exact` rule asks)."""
    mine = words_alike(body, reread=True)
    for r in readers:
        text = ocr_clues.clean(ocr_clues.strip_count(clue_text.head_off(r)))
        if words_of(text) == words_of(body) or words_alike(text) == mine:  # LOOKALIKE_FOLD
            return True
    return False


def numbers_held(body, readers):
    """Whether every number that opens a word inside the reread `body` ("with 13 expression", "5 dn. of 13 ac.") stands in an OCR
    reader of `readers` (its texts of the clue) before the same word: the two readings print the reference alike, so it is the
    clue's own and no neighbour's number run in (CLOSEUP_NUMBER)."""
    def toks(t):
        return [w.strip(ocr_clues.EDGE).lower() for w in str(t).split()]
    mine = [w.strip(ocr_clues.EDGE).lower() for w in body.split()]
    found = [(mine[k], mine[k + 1]) for k in range(len(mine) - 1) if re.fullmatch(r"\d{1,2}", mine[k]) and re.match(r"[a-z]", mine[k + 1])
             and not (k and mine[k - 1].endswith((",", "-")))]
    if not found or re.match(r"\W*(?:(?:and|or)\s+|&\s*)?\d", body):
        return False  # a shared head's rest ("and 6 A chance", "13 & 14 What one means") is the clue's head, not its words
    return all(any((n, w) in list(zip(toks(t), toks(t)[1:])) for t in readers) for n, w in found) and reader_equals(body, readers)


#: COUNT_LABEL: the word-count label a count may carry ("(two words-6.6)", "(three words\u2014 3, 2, 5)": the 1930s-50s Telegraph's way
#: of printing a phrase's count), before the figures. One owner for CROP_END and the close-up's gate.
COUNT_LABEL = r"[a-z]{2,5}\s+w[a-z]{3,4}\s*[-,.:\u2013\u2014]*\s*"
#: LABELLED_COUNT (read-time; the close-up's reread and its readers, no scan, solution or key reads it). The gate read a count as
#: figures alone, so a reread ending "(two words\u20148, 5)" had no count ("no count, and two readers' lines do not end as it does") and
#: a reader's line kept the label as words the reread lacked ("no OCR reader's words equal it"). The label is no word of the clue:
#: it is taken off both before they are judged; the figures, the words and every test are as they were.
LABELLED_COUNT = re.compile(r"(\(\s*)" + COUNT_LABEL + r"(?=\d{1,2}(?:\s*[,\-]\s*\d{1,2})*\s*\))", re.I)


def unlabelled(text):
    """`text` with each count's word-count label taken off ("(two words-4, 2)" is "(4, 2)")."""
    return LABELLED_COUNT.sub(r"\1", str(text or ""))


def garbled_accept(text, lid, cells, printed, theirs, readers=(), vouched=None, exact=False, refused=None, model=True):
    """(body, count) of reread `text` of clue `lid` (a light of `cells` squares) when it is whole, clean and like `theirs`, else None.
    The reread is cut to the clue's own lines (garbled_own). With `readers` (the OCR readers' texts of the clue) a flagged word an
    OCR reader prints just so stands (garbled_vouched), and the words so taken are appended to the `vouched` list given.
    CLOSEUP_WHY: a refusal appends the test that refused the reread to the `refused` list given (record only)."""

    def no(test):
        if refused is not None:
            refused.append(test)
        return None

    text, theirs, readers = unlabelled(text), unlabelled(theirs), [unlabelled(r) for r in readers]
    text = re.sub(r"\s+", " ", str(garbled_own(text, lid, cells, readers) or "")).strip()
    if not re.match(rf"\W{{0,3}}0?{lid.split('-')[0]}\b", text):
        return no("reply does not open on the number")
    count = re.search(r"\(\s*(\d{1,2}(?:\s*[,\-]\s*\d{1,2})*)\s*\)\W{0,2}$", text)
    if count and clue_text.count_total(count.group(1)) != cells:
        return no("its count does not fill the light")
    body = ocr_clues.clean(ocr_clues.strip_count(clue_text.head_off(text)))
    if count:
        enum = re.sub(r"\s", "", count.group(1))
    elif garbled_ends_alike(body, readers, cells):
        enum = ocr_clues.GridCount(cells)  # GARBLED_COUNTLESS: the light's own length, as a count the print lost is taken
    else:
        return no("no count, and two readers' lines do not end as it does")
    # LONE_JOINED: a letter-spaced word ("h u m", "M e d iterranean") is closed up when the lexicon has it and an OCR reader's
    # whole clue then has the reread's letters, spacing aside (reader_equals): the two readings differ only in where the spaces go
    joined = ocr_clues.spaced_joined(ocr_clues.lone_joined(body))
    if joined.split() != body.split() and reader_equals(joined, readers):
        body = joined
    if len(re.findall(r"[A-Za-z]{2,}", body)) < 2 or (re.search(CLUE_NUMBER_WORD, body) and not numbers_held(body, readers)):
        return no("fewer than two words, or a number before a word no reader holds")  # a number before a word is a neighbour's clue run in, unless an OCR reader holds it so too (a reference: "with 13 expression")
    why, taken = garbled_vouched(body, readers, enum, cells, printed, model)
    if why or not body or not ocr_clues.tokens(body) or ocr_clues.merged(body) or ocr_clues.spaced_runs(body.split()):
        return no(f"word check: {why}" if why else "merged or letter-spaced words")  # a letter-spaced word ("A m p h i b i a n") is respaced, never filed as it stands
    if SequenceMatcher(None, words_of(body), words_of(clue_text.head_off(str(theirs)))).ratio() < AGREE_SIMILAR:
        return no("unlike the reader's words")
    if exact and not reader_equals(body, readers):
        return no("no OCR reader's words equal it")  # BAND_ASK: the reread and an OCR reader are the two readers: a word they differ on is no clue
    if vouched is not None:
        vouched.extend(taken)
    return body, enum


def tiled(columns, lines, lid, lengths):
    """Whether the `lines` of clue `lid` (ocr_retry.clue_lines of one reader's `columns`) stand between the lines of the clues of the
    lights either side of it in the clue list, with no line over: the clue before ends on the line above its first and the clue after
    opens on the line under its last, in the one column; across a column's break (the neighbour's lines in another column) the clue is
    that column's first or last line, under its heading. A neighbour whose lines the reader lost, or one line standing between, is no
    sequence: the clue may be a run's tail or hold a neighbour's words."""
    number, way = lid.split("-")
    names = sorted(int(k.split("-")[0]) for k in lengths if k.endswith("-" + way))
    col = next((c for c in columns if lines and lines[0] in c), None)
    if col is None or any(line not in col for line in lines):
        return False
    first, last = col.index(lines[0]), col.index(lines[-1])
    if last - first != len(lines) - 1:
        return False

    def neighbour(n):
        return ocr_retry.clue_lines({"ch": columns}, f"{n}-{way}")[0]

    before = [m for m in names if m < int(number)][-1:]
    after = [m for m in names if m > int(number)][:1]
    if before:
        a = neighbour(before[0])
        if not a or not re.search(r"\)\W*$", str(a[-1][4])):
            return False
        if a[-1] in col:
            if col.index(a[-1]) != first - 1:
                return False
        elif first and not ocr_retry.HEADING_START.match(str(col[first - 1][4])):
            return False
    elif first and not ocr_retry.HEADING_START.match(str(col[first - 1][4])):
        return False
    if after:
        b = neighbour(after[0])
        if not b:
            return False
        if b[0] in col:
            if col.index(b[0]) != last + 1:
                return False
        elif last != len(col) - 1:
            return False
    elif last + 1 < len(col) and ocr_retry.NUMBERED_LINE.match(str(col[last + 1][4])) is None \
            and not ocr_retry.HEADING_START.match(str(col[last + 1][4])):
        return False
    return True


#: BAND_ASK (read-time, any paper whose page has its columns' lines; no scan, solution or key reads it). Measured on the 210 unfiled
#: pages whose only blanks are 1-3 lights "no reading laid a clue on it" (318 lights, 12-15): for 200 of them a page reader prints a
#: line opening on the number, so lost_lines skipped the light (lost_line_band: a reader that has the line is not rereading it) and
#: garbled_lines refused the page (every blank had to be a flagged word's), so no reread ever read the band. Such a light whose own
#: lines a reader's columns hold under its heading, between its neighbours' lines (tiled), is read from that band as a flagged
#: word's clue is (Tesseract variants, then the VLM crop), and the reread is taken only when its words are an OCR reader's words
#: exactly (garbled_accept's `exact`): the reread and that reader are the two readers, a word they differ on is refused.
#: TWO_PLACED (read-time, any paper whose page has its columns' lines; no scan, solution or key reads it). BAND_ASK asked only for a light
#: whose own lines stand tiled between its neighbours' lines in one reader, so a light whose neighbour's line a reader lost (or ends on
#: no count, or sits in the next column) was never asked, though two page readers each printed the light's own lines. Placement is
#: then settled by the two readers instead: each reader's own lines for the light (under its heading, ocr_retry.clue_lines) close on a
#: count that fills the light, and lie at the same place on the page (their rows and their columns overlap). The words are not
#: judged here: the close-up still has to equal an OCR reader's words exactly (garbled_accept's `exact`), as for a tiled band.
def placed_alike(a, b):
    """Whether line sets `a` and `b` ((y0, y1, x0, x1, text) lines of two readers) cover the same place: rows overlapping by more
    than half of the shorter set's height, columns overlapping."""
    ya, yb = (min(l[0] for l in a), max(l[1] for l in a)), (min(l[0] for l in b), max(l[1] for l in b))
    xa, xb = (min(l[2] for l in a), max(l[3] for l in a)), (min(l[2] for l in b), max(l[3] for l in b))
    rows = min(ya[1], yb[1]) - max(ya[0], yb[0])
    return rows > min(ya[1] - ya[0], yb[1] - yb[0]) / 2 and min(xa[1], xb[1]) > max(xa[0], xb[0])


def two_placed(cols, lid, cells):
    """{reader: columns} of the readers whose own lines for clue `lid` close on a count filling its `cells` and lie where another
    reader's do (TWO_PLACED); {} when only one reader holds such lines."""
    own = {}
    for reader in ("ch", "en5", "times", "djvu"):
        if reader not in cols:
            continue
        try:
            lines, _ = ocr_retry.clue_lines({reader: cols[reader]}, lid)
            count = CROP_END.search(" ".join(str(l[4]) for l in lines)) if lines else None
            if count and clue_text.count_total(count.group(1)) == cells:
                own[reader] = lines
        except (TypeError, ValueError, IndexError, AttributeError):
            continue
    return {r: cols[r] for r, a in own.items() if any(o != r and placed_alike(a, b) for o, b in own.items())}


def band_readers(cols, lid, lengths, two=False):
    """{reader: columns} of the readers whose own lines for clue `lid` stand tiled between its neighbours' (tiled): the band's cols.
    With `two`, the readers whose lines two readers place alike (two_placed) are the band's too."""
    out = {}
    if two and lengths.get(lid):
        out.update(two_placed(cols, lid, lengths[lid]))
    for reader in ("ch", "en5", "times", "djvu"):
        if reader not in cols:
            continue
        try:
            lines, _ = ocr_retry.clue_lines({reader: cols[reader]}, lid)
            if lines and tiled(cols[reader], lines, lid, lengths):
                out[reader] = cols[reader]
        except (TypeError, ValueError, IndexError, AttributeError):
            continue
    return out


def fill_blanks(verdict, puzzle, v, p):
    """(verdict, puzzle): `puzzle` with each light it left without a clue given the one read `(v, p)` of the same grid laid
    there; a clue `puzzle` holds is never changed, and a clue it already holds at another light is not laid twice."""
    def lid(e):
        return f"{e['number']}-{e['direction']}"

    def text(e):
        return ((e.get("clue") or {}).get("text") or "").strip()
    if p is None or p.get("grid") != puzzle.get("grid"):
        return verdict, puzzle
    theirs = {lid(e): e for e in p.get("entries") or ()}
    held = [ocr_letters(text(e)) for e in puzzle.get("entries") or () if text(e)]
    entries, took = [], []
    for e in puzzle.get("entries") or ():
        got = theirs.get(lid(e))
        if not text(e) and not e.get("group") and got and text(got) and not got.get("group") \
                and got.get("length") == e.get("length") and lid(got) not in (v.get("blank") or {}):
            letters = ocr_letters(text(got))
            if not any(h and (h == letters or len(min(h, letters, key=len)) >= 12 and (h in letters or letters in h)) for h in held):
                held.append(letters)
                took.append(lid(e))
                e = got
        entries.append(e)
    if not took:
        return verdict, puzzle
    out = dict(verdict, agreed=(verdict.get("agreed") or 0) + len(took), hungFilled=sorted(took))
    blank = {k: why for k, why in (verdict.get("blank") or {}).items() if k not in took}
    out.pop("blank", None)
    if blank:
        out["blank"] = blank
    return out, dict(puzzle, entries=entries)


#: EDGE_EXTENDED (every paper, read-time, after the window is chosen): a clue line a window cut at its right edge ("1 Obvious fool,
#: he's a sort" for "... a sort of detective", times-22989: the clues-above window ended OVERHANG past the grid, its DOWN column
#: runs 130 px further, and 13 clues lost their ends while every light still counted) is not the print. The same page's cached
#: readings (rapid/{edition}_{number}.{reader}.json, every window each kept) hold the line whole in a wider window: a line of a
#: window that ends at its right edge (crop_window.EDGE, as window_cut) and the line of a wider window at the same place (left
#: edge within 6 px, top within 8) that goes on from the same words (all of the cut line's words alike but its last, which the
#: longer one's starts with) are one line cut and whole. A clue holding the cut line's last words (its last word and the two
#: before it, once) is laid with the longer line's words from there: only where they are letters (no digit, a count or a stray
#: mark is no word), at most EDGE_EXTRA of them. The longer, print-agreeing reading wins; every other clue stays as it was; no
#: grid, scan or solution key reads this.
EDGE_EXTRA = 4
_EDGE_HEAD = re.compile(r"^\W{0,2}(\d{1,2})\W{0,2}\s*(?=[A-Z\"'\u2018\u201c(])")


def _edge_words(text):
    """[(word, letters and digits of it, lower case)] of `text`, the clue's number off its front; a dash or stop is no word."""
    text = text.strip()
    m = _EDGE_HEAD.match(text)
    text = text[m.end():] if m else text
    return [(w, n) for w, n in ((w, re.sub(r"[\W_]+", "", w).lower()) for w in text.split()) if n]


#: CUT_SHORT (every paper, read-time, edge_lines): a window's right edge cuts a line it leaves no box touching. The cut word is not boxed
#: at all when only a stub of it stood inside the window (telegraph-9372's 21 down "A mischievous child" ends 22 px inside the window's
#: edge, the wider window's line goes on "reveals one" past it), so "the line runs to the window's edge" missed 61 of the 70 lines held
#: cut on 54 Telegraph pages. A line of a window that ends short of the edge is one line cut and whole with a longer line of a wider window
#: (the same rules as for a line that touches the edge) where that longer line runs past this window's right edge: nothing but the window
#: can have kept the words, as no print ends at one window's edge and reaches past it.
CUT_SHORT = True


def edge_lines(windows, short=False):
    """[(a, b, n, aw, bw)] for each pair of lines of `windows` ([(right edge, [(x0, y0, x1, y1, text)])], each a window's
    reading) that EDGE_EXTENDED says are one line cut (`a`, `aw` its n words) and whole (`b`, `bw`): the line, its words
    and the longer line's, as boxes."""
    out = []
    for right, lines in windows:
        for wide, others in windows:
            if wide <= right + 8:
                continue
            for a in lines:
                if a[0] >= right - crop_window.EDGE or (a[2] < right - crop_window.EDGE) != short:
                    continue
                aw = _edge_words(a[4])
                n = len(aw)
                if n < 2:
                    continue
                for b in others:
                    if abs(b[0] - a[0]) > 6 or abs(b[1] - a[1]) > 8 or b[2] <= a[2] + 8 or b[2] >= wide - crop_window.EDGE:
                        continue
                    if short and not b[2] > right:
                        continue  # CUT_SHORT: a line ending short of the edge is cut too where the longer line runs past it
                    bw = _edge_words(b[4])
                    if len(bw) < n or [t for _, t in bw[:n - 1]] != [t for _, t in aw[:n - 1]] \
                            or not bw[n - 1][1].startswith(aw[-1][1]) or (len(bw) == n and bw[n - 1][1] == aw[-1][1]):
                        continue
                    tail = [w for w, _ in bw[n - 1:]]
                    if len(tail) > EDGE_EXTRA or any(re.search(r"\d", t) for _, t in bw[n - 1:]) \
                            or not any(len(t) >= 2 and t.isalpha() for _, t in bw[n - 1:]):
                        continue
                    out.append((a, b, n, aw, bw))
    return out


@functools.lru_cache(maxsize=4)
def _pitch_once(windows):
    """_pitch of one page's `windows` (as tuples), measured once for all the clues laid from them."""
    return _pitch(windows)


def lines_below(windows, line, geo):
    """The first two words of each line `windows` read under the box `line` at the page's pitch and indent `geo` (_pitch) that goes
    on with its clue: none of a line that opens another clue or is its count alone."""
    pitch, indent, itol = geo
    mid = (line[1] + line[3]) / 2
    words = set()
    for _, found in windows:
        for b in found:
            if abs((b[1] + b[3]) / 2 - mid - pitch) < 0.3 * pitch and -itol < b[0] - line[0] < indent + itol:
                text = str(b[4]).strip()
                opening = tuple(itertools.takewhile(bool, ("" if t[0] in "([{\uff08" else _squeeze(t) for t in text.split()[:2])))
                # a count alone or a clue's number is no more of the clue; a longer figure ("1910 (5)") is a word of it
                if opening and not re.fullmatch(r"\d{1,2}", opening[0]) and _clue_number(text) is None:
                    words.add(opening)
    return words


def rest_after(extra, rest, windows, lines):
    """The words of `rest` (the clue's, after the cut line's last word) that still follow once that line is laid whole, `extra`
    its words past the cut one (LINE_UNDER). `lines`: the cut line's boxes."""
    geo = _pitch_once(tuple((right, tuple(found)) for right, found in windows)) if rest and lines else None
    if geo is None:
        return rest
    under = [lines_below(windows, ln, geo) for ln in set(lines)]
    words = {w for u in under for w in u}
    at = next((k for k in range(len(rest)) if any(all(_held_word(_joined([w]), u) for w, u in zip(rest[k:], opening))
                                                  for opening in words)), None)
    if not at or not extra:
        return rest
    return rest[at:] if len(_joined(extra)) > len(_joined(rest[:at])) + 1 else rest


def short_laid(text, laid, lines, number):
    """`laid` (edge_laid's clue from CUT_SHORT's pairs) where it is a clue the readers' own line of it agrees with, else `text`: the laid clue
    repeats no two words in a row that `text` did not ("we should get we should along": the tail's words were the clue's already), and no
    reader that has the clue's line (_cut_seen) shows it still lacking a word of that line (a tail laid in a clue that is not that line's)."""
    if laid == text:
        return text
    def pairs(t):
        w = _clue_letters(t)
        return [x for x in zip(w, w[1:])]
    after = pairs(laid)
    if any(after.count(x) > max(pairs(text).count(x), 1) for x in after):
        return text
    seen = _cut_seen(lines, number, "".join(_clue_letters(laid)))
    return text if any(s[4] is not None for s in seen) else laid


def edge_reach(windows, box, pad=0):
    """`box` (x0, y0, x1, y1), a clue column's crop (vlm_reader.boxes), moved out at its right edge to the far end of
    each line inside it that a wider window reads longer (edge_lines), `pad` beyond it: the column's print is as wide as
    its longest line anywhere in the page's cached readings, and a crop cut where the narrowest window ended shows the
    VLM (and the pick) the same short lines the readers read. `box` itself when no line of it is read longer."""
    x0, y0, x1, y1 = box
    far = [b[2] for a, b, _, _, _ in [*edge_lines(windows), *(edge_lines(windows, True) if CUT_SHORT else ())] if x0 <= a[0] < x1 and y0 <= a[1] and a[3] <= y1 and a[2] <= x1 + pad]
    return (x0, y0, max([x1] + [f + pad for f in far]), y1)


def _joined(ws):
    return "".join(re.sub(r"[\W_]+", "", w).lower() for w in ws)


#: CUT_CLUE: a clue whose first line the reading used cut short, while each reader's cached windows read that printed line with a whole word
#: more than the clue holds (telegraph-7402's "This sets an example to writers" for "... to young writers": the page curl blurs a line's last
#: words at the gutter, the readers disagree there and the vote drops them, the rest still reading as words), is no clue to file as whole.
#: Letters only: the clue's and the line's words are compared with spaces, marks and the count off ("a stop" and "astop", "F i e l d" are the
#: same), a word the line spells one letter off the clue's ("lifting"/"Hfting") is the clue's own, and the line's own last word is never
#: held against the clue (a window's edge cuts it too: "a" for "are", "m" for "matter"). The first word of the line the clue does not
#: hold must be the same whole word (alike within a letter) in the longest line of EVERY reader that has the clue's line: one reader's
#: lone extra word is no proof, a neighbour column's words glued on a line (not the same word in both readers) is none either.
_CUT_OPEN = re.compile(r"^\W{0,2}(\d{1,2})\W{0,2}\s*(\S.*)$")


def _cut_alike(a, b):
    return a == b or ocr_clues.within_one(a, b)


def _line_words(text):
    """(number, the letter-only words, which of them open a capital mid-sentence, those words as printed) of a window line's text after
    its number, cut off at a figure (a count, the next clue's number glued on). A capital after a lowercase word with no stop between is
    another print's (a footer or an advertisement glued on: "unknown The Sunday", "Stygian Solution of Puzzle No"), not the clue's own
    next words."""
    m = _CUT_OPEN.match(text)
    if not m:
        return None, [], [], []
    ws, caps, raw, prev = [], [], [], ""
    for w in m.group(2).split():
        if re.search(r"\d", w):
            break
        letters = re.sub(r"[\W_]+", "", w).lower()
        if letters:
            ws.append(letters)
            raw.append(w)
            caps.append(bool(re.match(r"\W*[A-Z]", w)) and bool(prev) and not re.search(r"[.?!:;]\W*$", prev) and prev[-1:].islower())
        prev = w
    return int(m.group(1)), ws, caps, raw


def _held_word(part, word, own=False):
    """Whether the clue's letters `part` are the line's `word` up to a misread: a letter off. The line's first two words say which clue it
    is, so a letter off a short one is another word ("as" and "st"); once the line is the clue's (`own`) a letter off any word is a
    misread ("lop" for "top")."""
    return bool(part) and (part == word or ((own or len(word) > 3) and ocr_clues.within_one(part, word)))


def _missing_at(mine, ws, caps=()):
    """(whether the clue's letters `mine` (one string) are the clue of the line `ws` (its words), the first word of `ws` the clue does not
    hold at the place the line leaves it, that word's place in `ws`, the clue's letters before it), or None, len(ws) and the letters
    held when it holds them all. The line's last word is never held against the clue (the window's edge may cut it); a word the clue
    spells otherwise (a reader's "H" for the print's "li") but whose next word the clue holds right after it is a misread, no word
    the clue lacks."""
    at = 0
    for k, w in enumerate(ws[:-1]):
        for size in (len(w), len(w) - 1, len(w) + 1):
            if size > 0 and _held_word(mine[at:at + size], w, k >= 2):
                at += size
                break
        else:
            if k < 2:
                return False, None, k, at  # the line's first two words are not the clue's: another clue's line (the same number across)
            nxt = ws[k + 1]
            skip = next((off for off in (len(w), len(w) - 1, len(w) + 1)
                         if off > 0 and mine[at + off:at + off + len(nxt)]
                         and (_held_word(mine[at + off:at + off + len(nxt)], nxt, True) or nxt.startswith(mine[at + off:at + off + len(nxt)])
                              or mine[at + off:at + off + len(nxt)].startswith(nxt))), None)
            if skip is None or len(nxt) < 2:
                return (not (caps and caps[k])), w, k, at
            at += skip
    return len(ws) >= 3, None, len(ws), at


def _missing_word(mine, ws, caps=()):
    """(whether the clue's letters `mine` are the clue of the line `ws`, the first word of `ws` the clue lacks or None): _missing_at's first two."""
    return _missing_at(mine, ws, caps)[:2]


def _cut_lines(readers):
    """[{number: [(words, capitals, the words as printed, whether the line runs to its window's right edge, its box)]}] a reader of
    `readers` (cached_readers'): each window's numbered lines (_line_words), the edge flag as edge_lines tells a line a window cut."""
    out = []
    for windows in readers:
        lines = {}
        for right, found in windows:
            for ln in found:
                number, ws, caps, raw = _line_words(ln[4])
                if number is not None and ws:
                    lines.setdefault(number, []).append((ws, caps, raw, ln[2] >= right - crop_window.EDGE, tuple(ln[:4])))
        out.append(lines)
    return out


def _cut_seen(lines, number, mine):
    """[(words, capitals, as printed, edge, the first word the clue lacks or None, its place in the words, the clue's letters before it,
    reader, box)] for each reader of `lines` (_cut_lines') that has the clue `mine`'s line: its longest line of the clue's number that is the
    clue's (_missing_at)."""
    seen, held = [], []
    for who, by in enumerate(lines):
        best, own = None, []
        for ws, caps, raw, edge, box in by.get(number, ()):
            same, gone, k, at = _missing_at(mine, ws, caps)
            if same:
                own.append((ws, caps, raw, edge, gone, k, at, who, box))
                if best is None or len(ws) > len(best[0]):
                    best = own[-1]
        if best is not None:
            seen.append(best)
            held.append(own)
    return _cut_agreed(seen, held)


def _cut_agreed(seen, held):
    """`seen` (_cut_seen's, a reader's longest line of the clue) with each reader's line another reader's line repeats in place of
    its longest (CUT_AGREED): `held` is every line of the clue each reader of `seen` has, in any window. A reader's longest line is
    often the window that misread the clue's tail ("lictie mor"), while the same reader's other windows and the other reader's
    print it alike ("is little more"); the words two readers set alike from the clue's break to the line's end are the print's,
    not the longest reader's slip. The tail most readers share stands (the longer on a tie) and a reader that has it lays it; a
    clue no two readers print alike in any window is left as it was."""
    if len(seen) < 2:
        return seen
    votes = {}
    for own in held:
        for s in own:
            if s[4] is not None:
                votes.setdefault((tuple(s[0][s[5]:]), s[6]), set()).add(s[7])
    shared = [(len(who), len(tail), tail, at) for (tail, at), who in votes.items() if len(who) >= 2]
    if not shared:
        return seen
    _, _, tail, at = max(shared)
    out = []
    for s, own in zip(seen, held):
        same = [o for o in own if o[4] is not None and (tuple(o[0][o[5]:]), o[6]) == (tail, at)]
        out.append(max(same, key=lambda o: len(o[0])) if same else s)
    return out


def _cut_shown(seen):
    """Whether `seen` (_cut_seen's) shows the clue cut: two readers at least hold its line, each the clue lacking a word of it, the same
    word (alike within a letter) in every one."""
    shown = [s[4] for s in seen]
    return len(shown) >= 2 and all(g is not None for g in shown) and all(_cut_alike(shown[0], g) for g in shown[1:])


def _clue_letters(text):
    return [re.sub(r"[\W_]+", "", w).lower() for w in text.split()]


def cut_mended_text(readers, puzzle):
    """{"N-direction": the clue's words laid whole} of each clue of `puzzle` that cut_clues finds cut and cut_laid (CUT_MEND) lays whole
    from the same `readers`' lines (the tail two readers print alike, CUT_AGREED). {} where none."""
    lines = _cut_lines(readers)
    out = {}
    for e in puzzle.get("entries") or ():
        text = str((e.get("clue") or {}).get("text") or "")
        words = _clue_letters(text)
        if len(words) < 2:
            continue
        seen = _cut_seen(lines, e.get("number"), "".join(words))
        if not _cut_shown(seen):
            continue
        new = cut_laid_settled(text, seen, lines, readers, e.get("number"))
        if new != text:
            out[f"{e['number']}-{e.get('direction')}"] = new
    return out


#: HELD_CUT (held_cut; tools/reasons' held_cut due): a held puzzle's page is read again where its own cached words show a column cut:
#: a clue listed as filed cut, or one lacking a word every reader's line holds (CUT_CLUE) whose line a window also cut inside a word
#: (cut_in_word). CUT_CLUE alone is not proof: a line run into the next column or an advertisement holds words the clue lacks too.
@functools.lru_cache(maxsize=None)
def cut_listed():
    """{puzzle id: [(light "14a", the clue as filed cut, the print's)]} of tools/data/cut_clue_ids.tsv: clues a replay of cached words
    read longer, each checked against the print."""
    out = {}
    for line in (Path(__file__).resolve().parent / "data" / "cut_clue_ids.tsv").read_text().splitlines()[1:]:
        pid, light, old, new = line.split("\t")
        out.setdefault(pid, []).append((light, old, new))
    return out


def _cut_inside(lines, number, seen):
    """Whether `lines` (_cut_lines') hold the line of `seen` (one of _cut_seen's) again as a window cut it inside a word: on the same
    row, stopping at that window's edge short of `seen`'s line, the same words up to a last one that is only the start of the word
    there. It must reach the word the clue lacks."""
    ws, gone, k, box = seen[0], seen[4], seen[5], seen[8]
    if gone is None:
        return False
    for by in lines:
        for short, _, _, edge, at in by.get(number, ()):
            n = len(short)
            if (edge and max(2, k) <= n <= min(k + 1, len(ws)) and short[:-1] == ws[:n - 1] and short[-1] != ws[n - 1]
                    and ws[n - 1].startswith(short[-1]) and at[2] < box[2] and box[1] < (at[1] + at[3]) / 2 < box[3]):
                return True
    return False


#: RELAY (every paper, read-time, _cut_judged's last step): a clue held cut (cutClues) is laid again whole from the page's cached lines. For
#: most cut clues BOTH readers (ch, en5) hold the whole clue in some window: the line that starts with the clue's number and first letters,
#: then each line under it in the clue's column (the page's own pitch and indent, read off its numbered lines and the line under each) down to
#: the line that ends on a count. A line is the clue's where no window's edge cut it. A line stands where a variant of it (any window) is
#: letter for letter the other reader's (spaces, marks and case off), else word by word where each word is one both readers print or, where
#: they differ, the one of the two that is a known word (RELAY_WORDS); a hyphen at a line's end is joined to the next line's word as CUT_MEND does
#: (_known). The clue is taken only where one reader's count sums to the light's length (a linked group's), no suspect word stands, and every
#: line is so settled: else it stays cut. The old text need hold none of the new words (a held copy is often damaged), but its head must.
_COUNT_LETTER = re.compile(r"\s[(\uff08\[][A-Za-z][)\uff09\]]\W{0,2}$")
RELAY_WORDS = True
_COUNT_TAIL = re.compile(r"\s*[(\uff08\[{]?\s*(\d{1,2}(?:\s*[,.\-\u2013:;]\s*\d{1,2})*)\s*[)\uff09\]]?\s*$")


def _squeeze(text):
    return re.sub(r"[\W_]+", "", text.lower())


def _clue_number(text):
    """The number a printed line opens a clue with, or None: a count alone on its line ("(7)", "{7,3") opens none."""
    number, words = _line_words(text)[:2]
    return number if words and re.search(r"[A-Za-z]", " ".join(words)) and not re.match(r"\s*[(\uff08\[{]", text) else None


def _pitch(lines_by_window):
    """(pitch, indent, indent tolerance) of a reader's print: the median vertical step and left shift from a numbered line to the unnumbered line
    under it that ends on a count (a two-line clue's second line), over every window; None where fewer than 5 such pairs."""
    dys, dxs = [], []
    for _, found in lines_by_window:
        ordered = sorted(found, key=lambda ln: (ln[1], ln[0]))
        for a in ordered:
            if _clue_number(a[4]) is None or _COUNT_END.search(a[4]):
                continue
            under = [b for b in ordered if 10 < (b[1] + b[3] - a[1] - a[3]) / 2 < 45 and -10 < b[0] - a[0] < 60]
            if under:
                b = min(under, key=lambda ln: (ln[1] + ln[3]))
                if _clue_number(b[4]) is None and re.search(r"[)\uff09]\s*$", b[4]):  # a clue's last line: it ends on the count
                    dys.append((b[1] + b[3] - a[1] - a[3]) / 2)
                    dxs.append(b[0] - a[0])
    if len(dys) < 5:
        return None
    dys.sort()
    dxs.sort()
    pitch, indent = dys[len(dys) // 2], dxs[len(dxs) // 2]
    spread = sorted(abs(x - indent) for x in dxs)[len(dxs) // 2]
    return pitch, indent, max(0.6 * pitch, 3 * spread)


def _joined_rows(windows, limit=None):
    """`windows` ([(right edge, lines)]) with each printed line whole (a piece starting at `limit` or beyond, the column's own right edge
    (_column_edge), joins no line: it is the print beside the column): a reader boxes one line in pieces where its words stand apart, so the
    pieces on one row of one column are joined, and a line running over the next column's left edge is left out, as is a line the window's
    edge cut. A column's left edge is where numbered lines of three rows or more start, from the first of them down to the last: the
    solution printed under the clues has columns of its own."""
    heads = sorted((ln[0], (ln[1] + ln[3]) / 2) for _, found in windows for ln in found if _clue_number(ln[4]) is not None)
    edges, run = [], []
    for x, y in [*heads, (float("inf"), 0)]:
        if run and x - run[-1][0] > 6:
            near = []
            for b in [*sorted(b for _, b in run), float("inf")]:
                if near and b - near[-1] > 150:  # a clue runs to five lines or so: a longer gap is another column's
                    if 1 + sum(q - p > 10 for p, q in zip(near, near[1:])) >= 3:
                        edges.append((run[0][0], near[0] - 10, near[-1] + 10))
                    near = []
                near.append(b)
            run = []
        run.append((x, y))
    out = []
    for right, found in windows:
        rows = []
        for ln in sorted(found, key=lambda w: w[0]):
            mid = (ln[1] + ln[3]) / 2
            for row in rows:
                last = row[-1]
                if abs((last[1] + last[3]) / 2 - mid) < 8 and ln[0] > last[2] - 8 and _clue_number(ln[4]) is None \
                        and (limit is None or ln[0] < limit) \
                        and not any(row[0][0] + 60 < x <= ln[0] + 12 and top < mid < low for x, top, low in edges):
                    row.append(ln)
                    break
            else:
                rows.append([ln])
        for row in rows:
            x0, x1 = row[0][0], row[-1][2]
            mid = (row[0][1] + row[0][3]) / 2
            if x1 >= right - crop_window.EDGE or any(x0 + 60 < x < x1 - 12 and top < mid < low for x, top, low in edges):
                continue
            out.append((x0, min(w[1] for w in row), x1, max(w[3] for w in row), " ".join(w[4] for w in row)))
    return out


def _column_edge(windows, x0, indent, itol):
    """The right edge of the column whose clue lines start at x `x0` (and at `x0` + `indent` for the lines under them), measured from the
    page's own boxed lines, or None: the furthest x that the ends of three distinct printed rows share (a justified column's full lines),
    where no more than a tenth of the rows run past it (a ragged column has none; one line over is the print beside the column)."""
    rows = {}
    for right, found in windows:
        for ln in found:
            if (abs(ln[0] - x0) <= 14 or abs(ln[0] - x0 - indent) <= itol) and ln[2] < right - crop_window.EDGE:
                rows.setdefault((round((ln[1] + ln[3]) / 16), round(ln[0] / 28)), []).append(ln[2])
    ends = sorted(sorted(v)[len(v) // 2] for v in rows.values())
    for e in reversed(ends):
        if sum(abs(x - e) <= 8 for x in ends) >= 3:
            return e if sum(x > e + 12 for x in ends) * 10 <= len(ends) else None
    return None


def _one_line(a, b, pitch):
    """Whether the boxes `a` and `b` are one printed line read twice (two windows, two boxings): within half the line pitch of each
    other and overlapping across."""
    return abs((a[1] + a[3] - b[1] - b[3]) / 2) < pitch / 2 and min(a[2], b[2]) > max(a[0], b[0])


#: LIGATURE_READ (relay only): the print's "fi" and "ffi" are one piece of type, which both RapidOCR readers take for one letter
#: ("nnally", "omcer", "ofcer", "frm", "Alter" for "filter"), alike, so no vote can put it back. (read, printed).
LIGATURE_READS = (("m", "ffi"), ("n", "fi"), ("f", "ffi"), ("f", "fi"))


def _ligature_word(word, mid):
    """`word` with the ligature a reader took for one letter put back (LIGATURE_READ): a word no list has that exactly one of
    LIGATURE_READS makes a known one; `mid` (the word opens no sentence), a capital "A" before letters that "fi" makes a word
    ("a Arm holder": "a firm holder") is the ligature though the word read is one. Else `word` as read."""
    m = re.fullmatch(r"([^A-Za-z]*)([A-Za-z]+(?:['\u2019]s)?)([^A-Za-z]*)", word)
    if not m:
        return word
    front, core, back = m.groups()
    low = core.lower()
    if mid and re.fullmatch(r"A[a-z]{2,}", core) and _known(core) and _known("fi" + low[1:]):
        return f"{front}fi{low[1:]}{back}"
    if len(core) < 3 or back.startswith("-") or _known(core) or mid and core[0].isupper():  # "Nico" is a name, not "Fico"  # "fre-" of "fre- quently" is a broken word's front
        return word
    got = {low[:x.start()] + printed + low[x.end():] for read, printed in LIGATURE_READS for x in re.finditer(read, low)}
    got = [g for g in got if _known(g)]
    if len(got) != 1:
        return word
    return front + (got[0][0].upper() + got[0][1:] if core[0].isupper() else got[0]) + back


def _ligatured_line(text):
    words = text.split()
    return " ".join(_ligature_word(w, bool(i) and not re.search(r"[.?!:\"'\u201d\u2019\u2014-]$", words[i - 1]))
                    for i, w in enumerate(words))


def _line_body(text, first, last):
    """`text`'s words, the clue's number off a first line's front and the count off a last line's end."""
    if first:
        m = _CUT_OPEN.match(text)
        text = m.group(2) if m else text
    if last:
        text = _COUNT_LETTER.sub("", _COUNT_TAIL.sub("", text))
    return _ligatured_line(text.replace("_", " ").strip())


def _known_as(text, seen):
    """`text` where each of its words is a known word that the other reader's `seen` prints in its place with at most one letter otherwise
    (spaces apart, which RapidOCR's first reader often drops); None where any is not."""
    left, words = _squeeze(seen), text.split()
    for w in words:
        a = _squeeze(w)
        if not a:
            continue
        if left.startswith(a):
            left = left[len(a):]
        elif len(a) > 2 and _known(w):
            n = next((n for n in (len(a), len(a) - 1, len(a) + 1) if len(left) >= n and ocr_clues.within_one(a, left[:n])), None)
            if n is None:
                return None
            left = left[n:]
        else:
            return None
    return text if words and len(left) <= 1 else None


def _settled_line(mine, other):
    """The words of the line as the readers `mine` and `other` (two lists of variants' bodies) agree on it, or None: a variant of one that is
    letter for letter one of the other's (the other's spelling), else RELAY_WORDS: the variants word for word, each word the readers print alike
    or, where they differ, the known one of the two."""
    seen = {}
    for t in other:
        seen.setdefault(_squeeze(t), []).append(t)
    # a variant a window cut short is no line: one the other readings run past (by a tenth) is not the print's. Of the variants both readers
    # print, the one with the fewest words no list knows, then the one most windows print
    most = max([len(_squeeze(t)) for t in [*mine, *other]] or [0])
    both = [t for t in mine if _squeeze(t) in seen and _squeeze(t) and len(_squeeze(t)) * 10 >= most * 9]
    if both:
        def rank(t):
            unknown = sum(not _known(w) for w in t.split() if re.search(r"[A-Za-z]", w))
            return unknown, -(sum(_squeeze(o) == _squeeze(t) for o in mine) + len(seen.get(_squeeze(t), ())))
        best = min(both, key=rank)
        fixed = rank(best)[0] and next((g for a, b in ((mine, other), (other, mine)) for t in a for u in b
                                        for g in [_known_as(t, u)] if g and not rank(g)[0]), None)
        return fixed or seen[_squeeze(best)][0]  # a misreading both make in one window ("Itaiy") gives way to a known word another prints
    if not RELAY_WORDS:
        return None
    for u in other:
        for t in mine:
            got = _known_as(u, t) or _known_as(t, u)
            if got:
                return got
    for t in mine:
        for u in other:
            if min(len(_squeeze(t)), len(_squeeze(u))) * 10 < most * 9:
                continue
            a, b = t.split(), u.split()
            if len(a) != len(b) or not a:
                continue
            new = []
            for x, y in zip(a, b):
                if _squeeze(x) == _squeeze(y):
                    new.append(y)
                elif _known(x) != _known(y):
                    new.append(x if _known(x) else y)
                else:
                    break
            else:
                return " ".join(new)
    return None


def _tidy(text):
    """A relaid clue without the marks a reader strays: a lone "#" for the print's "a" (a printed "&" stays), an opening brace, a quote that closes nothing at the end,
    a stop standing alone."""
    words = [("a " + w[1:] if len(w) > 2 and w[1:] != "a" else "a") if re.match(r"^#\w*$", w) else w.replace("{", "") for w in text.split()]
    text = " ".join(w for w in words if w and w != ".")
    if text.endswith('"') and text.count('"') % 2:
        text = text[:-1].rstrip()
    return text


def _holds_words(whole, part):
    """Whether `whole` has the words of `part` in order: a cut clue laid whole keeps what was read of it. A letter's difference is allowed, as
    is the tail of a word the print broke at a line's end ("key's" of "monkey's"), and one word of a letter or two that is a misreading
    ("gain 8" of "gain a great success")."""
    words, at, spare = [_squeeze(w) for w in whole.split()], 0, 1
    for w in map(_squeeze, part.split()):
        if not w:
            continue
        k = next((k for k in range(at, len(words)) if w == words[k] or len(w) > 1 and (
            words[k].endswith(w) or len(words[k]) > 2 and ocr_clues.within_one(w, words[k]))), None)
        if k is not None:
            at = k + 1
        elif len(w) <= 2 and spare and (not _known(w) or w not in ("a",) and len(w) == 1):
            spare -= 1  # a held misreading of a longer word, not a short word the laid clue lacks ("to", "it")
        else:
            return False
    return True


def _relay_doubt(new, held):
    """Whether the clue `new` laid by the relay holds what no line of a clue holds, that its held text `held` lacks: a figure standing alone
    (a misread "a": "Something 8 mathematician"; "15 across" is a clue's name), a word one "rn" for "m" off a commoner one ("tumed" for
    "turned": both readers print the same slip, and the word list holds it), or a place and a prize winner's name ("Northampton: Mrs. M.
    Mellows," printed under the puzzle)."""
    have = {_squeeze(w) for w in held.split()}
    words = new.split()
    for i, w in enumerate(words):
        a = _squeeze(w)
        if a in have:
            continue
        if re.fullmatch(r"\d{1,2}", w) and not re.match(r"(?i)(across|down|ac|dn|d|a)\b", " ".join(words[i + 1:i + 2])):
            return True
        uni = ocr_clues.clue_lm()[0]
        for j, c in enumerate(a):
            if c == "m" and len(a) > 3 and uni.get(a[:j] + "rn" + a[j + 1:], 0) > 3 * uni.get(a, 0):
                return True
    return bool(re.search(r"\b[A-Z][a-z]+: (?:Mr|Mrs|Miss|Dr)\b", new) and not re.search(r"\b[A-Z][a-z]+: (?:Mr|Mrs|Miss|Dr)\b", held))


def _repeats(new, held):
    """Whether the clue `new` laid whole only repeats letters of its held text `held` where it adds a word: a word that stands again beside a
    held word that is it, or that starts (before it) or ends (after it) with it, is a fused or split form of the held word laid twice ("A
    Across" for "Across", "one one type", "a ascot", "Composer-a a Frenchman"), not a word the clue lost. A printed "&" the laid text has
    lost is refused too."""
    if held.count("&") > new.count("&"):
        return True
    have = [_squeeze(w) for w in held.split() if _squeeze(w)]
    laid = [_squeeze(w) for w in new.split() if _squeeze(w)]
    kept, k = [], 0
    for w in laid:
        if k < len(have) and w == have[k]:
            kept.append(True)
            k += 1
        else:
            kept.append(False)
    for i, w in enumerate(laid):
        if kept[i]:
            continue
        before, after = (laid[i - 1] if i and kept[i - 1] else None), (laid[i + 1] if i + 1 < len(laid) and kept[i + 1] else None)
        if before and (w == before or len(before) > len(w) and before.endswith(w)):
            return True
        if after and (w == after or len(after) > len(w) and after.startswith(w)):
            return True
    return False


def _held_swaps(whole, part):
    """[(index in whole.split(), held word)] of the words of `whole` (a clue laid whole, _holds_words of `part`, the clue as held) that stand for
    a held word of `part` a letter off, the held word a known one, and `whole`'s word not the held one. Both readers may share a slip
    ("quarreis", "preclous") that the clue held read right: then the laid word is no word. Where the laid word IS a known word ("of" for the
    held "on", "sing" for "song", "causes" for "cause:") the two spellings are one word each, the readers' pair against the held one, and
    nothing cached tells which is the print: _held_spelling does not choose, relaid_clues leaves such a clue as held (_held_conflicts)."""
    words, out = whole.split(), []
    held = [(w, _squeeze(w)) for w in part.split() if _squeeze(w)]
    laid = [_squeeze(w) for w in words]
    # the two clues' words aligned first: only a held word with no place of its own stands against a laid one, so a word the
    # laid clue adds is never read as a misspelling of a later held word ("in the making, or breaking, of": "or" is not "of")
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, [h[1] for h in held], laid, autojunk=False).get_opcodes():
        if tag != "replace":
            continue
        k = j1
        for h, sq in held[i1:i2]:
            m = next((j for j in range(k, j2) if laid[j] and ocr_clues.within_one(sq, laid[j])), None)
            if m is not None:
                # (a capitalised word is one too where the laid word is a word: "in France" held, "in Prance" laid)
                if _known(h.lower()) or h[:1].isupper() and _known(words[m].lower()):
                    out.append((m, h))
                k = m + 1
    return out


def _held_spelling(whole, part):
    """`whole` with each word that stands for a held word of `part` a letter off spelt as held where the held word is a known word and the laid
    word is not (_held_swaps): both readers may share a slip ("quarreis", "preclous"), the clue held read that word right. A laid word that is
    a word itself stays (_held_conflicts)."""
    words = whole.split()
    for k, h in _held_swaps(whole, part):
        if not _known(words[k].lower()):
            words[k] = h
    return " ".join(words)


def _held_conflicts(whole, part, printed=None):
    """Whether `whole` has a known word where `part` holds another known word a letter off: the readers' word against the filed one, which of
    them is the print is not told by the cached lines, so the clue is not laid (it stays as held, for a reread). With `printed`
    (relay_printed: HELD_GONE) only where a reader prints the held word itself: a held word neither reader prints is the damaged copy's."""
    words = whole.split()
    return any(_known(words[k].lower()) and (printed is None or _squeeze(h) in printed) for k, h in _held_swaps(whole, part))


#: HELD_GONE (relaid_clues, read-time, any paper; no scan, solution or key reads it). RELAY refused a clue it had laid from two readers' lines
#: whenever the held copy held a word the laid clue lacks (_holds_words) or a known word a letter off (_held_conflicts), though the held copy
#: is the damaged one: 107 of 660 cut clues on 336 held pages (12-20, heldcut_NOTES.md), the held words fragments ("ab" for "about it"), a
#: split word ("be hind"), neighbour words glued in ("artist's model?") or words lost, while the print (small crops of 12) was the relay's.
#: Rule: a held word the laid clue lacks (the held words laid out as _holds_words does, or the held letters being the laid clue's first
#: letters) is the damaged copy's when NEITHER of the two readers prints it in any line of the clue's own lines (relay_printed); a reader
#: printing it keeps the clue as held. The relay's own conditions (two readers' settled lines, a count that fills the light) stand.
HELD_GONE = True


def _held_gone(whole, part, printed):
    """Whether every word of the held clue `part` that `whole` (laid from the readers' lines) lacks is one the readers do not print
    (`printed`, relay_printed's), in `whole`'s order otherwise: the held letters read as one run are the laid clue's first letters (a split
    or cut word), or each held word is a laid word (_holds_words' matching) or a word no reader prints."""
    if not HELD_GONE or printed is None:
        return False
    laid = [_squeeze(w) for w in whole.split() if _squeeze(w)]
    held = [_squeeze(w) for w in part.split() if _squeeze(w)]
    # a word the laid clue has that the held clue lacks is a word of the language: both readers may share a slip ("Cominonwealth"), and
    # where the held word is the right one nothing cached says so
    if any(not w.isdigit() and not _known(re.sub(r"'?s?$", "", w)) and not _known(w) for w in laid if w not in held):
        return False
    if not held or not laid or "".join(laid).startswith("".join(held)):
        return bool(held and laid)
    at = 0
    for w in held:
        k = next((k for k in range(at, len(laid)) if w == laid[k] or len(w) > 1 and (
            laid[k].endswith(w) or len(laid[k]) > 2 and ocr_clues.within_one(w, laid[k]))), None)
        if k is not None:
            at = k + 1
        elif w in printed:
            return False
    return True


def _broken(word):
    """Whether the hyphenated `word` is one word broken at a line's end with a letter misread: joined up it is a letter off a word
    the corpus's clues print ("affect-ins": "affecting")."""
    core = re.sub(r"^[^\w']+|[^\w']+$", "", word).lower()
    if not re.fullmatch(r"[a-z]{3,}-[a-z]{1,4}", core):
        return False
    joined, uni = core.replace("-", ""), ocr_clues.clue_lm()[0]
    return any(w in uni for i in range(len(joined) + 1) for c in "abcdefghijklmnopqrstuvwxyz"
               for w in (joined[:i] + c + joined[i + 1:], joined[:i] + c + joined[i:]))


def suspect_relay_ok(new, held, bad, printed, band=frozenset()):
    """The clue to lay for the held clue `held`, whose words `bad` (suspect's tokens) OCR made up, given `new` (relaid_text's) and
    `printed` (relay_printed's) and `band` (relay_band's), or None. Every word of `new` is one (no stray sign; a word `held` lacks is in the word list); a
    held word that is not one of `bad` and that `new` has nowhere is one no reader prints in the clue's lines; a made-up word is
    not simply left out between two words `new` keeps (the print has a word there: "its head lt raise" is not "its head raise");
    and no known word of `new` stands against another known held word a letter off (_held_conflicts)."""
    if not new or new == held or printed is None or suspect(new) or _relay_doubt(new, held) or _repeats(new, held):
        return None
    have = {_squeeze(w) for w in held.split()}
    for w in new.split():
        if not re.search(r"\w", w):
            if not re.fullmatch(r"[-\u2010-\u2015&.,;:!?'\"\u2018\u2019\u201c\u201d()*]+", w):
                return None  # "$" for the print's "t"
        elif _squeeze(w) not in have and not re.search(r"\d", w) and (not _known(w) or _broken(w)):
            return None
    words = [w for w in held.split() if _squeeze(w)]
    laid = [_squeeze(w) for w in new.split() if _squeeze(w)]
    # a laid word the held clue lacks is no stub of a made-up one ("st Of" where "sto" stood, "gon" for "gone"; a made-up
    # word taken apart, "in the" for "inthe", runs on in the held letters), and no two halves of one word ("accord ing")
    stubs = [p for w in words if any(w == b or len(b) > 2 and b in w for b in bad) for p in map(_squeeze, re.split(r"[^\w']+", w)) if p]
    uni = ocr_clues.clue_lm()[0]
    run = "".join(map(_squeeze, held.split()))
    if any(n not in have and any(p != n and p.startswith(n) for p in stubs) and not (i + 1 < len(laid) and n + laid[i + 1] in run)
           for i, n in enumerate(laid)):
        return None
    if any((a not in have or b not in have) and uni.get(a + b, 0) > uni.get(b, 0) for a, b in zip(laid, laid[1:])):
        return None
    sound = [w for w in words if w not in bad and not any(len(b) > 2 and b in w for b in bad)]
    # HELD_PIECES: two laid words run together ("aboutwith") and the front of a word broken at a line's end ("tar-" of "target")
    # are not words the laid clue lacks
    pairs = {a + b for a, b in zip(laid, laid[1:])}
    sound = [w for w in sound if not (_squeeze(w) in pairs or re.search(r"[A-Za-z]-$", w) and any(n.startswith(_squeeze(w)) for n in laid))]
    for w in map(_squeeze, sound):
        if (w in printed or w in band) and not any(w == n or len(w) > 2 and (n.endswith(w) or ocr_clues.within_one(w, n)) for n in laid):
            return None
    for tag, i1, i2, _, _ in SequenceMatcher(None, [_squeeze(w) for w in words], laid, autojunk=False).get_opcodes():
        # a lone letter left out with nothing in its place is a word of the print misread ("to b important": "to be")
        if tag == "delete" and any(re.fullmatch(r"[B-HJ-NP-Zb-hj-np-z]", w) for w in words[i1:i2]):
            return None
        # (a count misread in its bracket, "(b)", is no word of the print)
        if tag == "delete" and i2 - i1 == 1 and words[i1] not in sound and re.search(r"[A-Za-z]", words[i1]) \
                and not re.fullmatch(r"[(\uff08\[{][^\s]{0,3}[)\uff09\]}]?", words[i1]):
            return None
    kept = " ".join(sound)
    # a held word a letter off the laid one stands against it whether or not a reader prints it: nothing here says which is the print
    if _held_conflicts(new, kept):
        return None
    new = _held_points(_held_spelling(new, kept), sound)
    return None if suspect(new) or new == held else new


def _held_points(new, sound):
    """`new` with the held clue's stop on each word both set with a stop after it (`sound`: the held words that are not made up, in
    order): only the made-up words were in doubt, and the readers' lines misread a comma as a full stop ("of course. lie"). A word
    one of them sets with no stop, or with other letters or case, stays as laid."""
    words, stop = new.split(), re.compile(r"(.*\w)([.,;:!?]+)[-\u2010-\u2015]?")
    for tag, i1, i2, j1, _ in SequenceMatcher(None, [_squeeze(w) for w in sound], [_squeeze(w) for w in words], autojunk=False).get_opcodes():
        for k in range(i2 - i1 if tag == "equal" else 0):
            held, laid = stop.fullmatch(sound[i1 + k]), stop.fullmatch(words[j1 + k])
            if held and laid and held[1] == laid[1]:
                words[j1 + k] = held[1] + held[2]
    return " ".join(words)


def _reads_after(a, b, near):
    """Whether the line starting at `b` (x, y) is read after the one at `a`: lower in the same column (starts within `near` across), else in
    a column to the right."""
    return b[1] > a[1] if abs(a[0] - b[0]) <= near else b[0] > a[0]


def _relay_enum(chain, cells):
    """The count a relay chain's last line ends on that fills `cells`, spelled as filed ("5,4", "3-6"), or None."""
    for w in chain[-1]:
        m = _COUNT_TAIL.search(w[4])
        if m and sum(map(int, re.findall(r"\d+", m.group(1)))) == cells:
            return ",".join("-".join(re.findall(r"\d+", part)) for part in re.split(r"[,.:;]", m.group(1)))
    return None


def _blank_word(word):
    """Whether `word` may stand in a clue laid from lines alone: a figure or a mark, a known word, or one's possessive."""
    if not re.search(r"[A-Za-z]", word):
        return True
    owner = re.match(r"(.+?)['\u2019]s\W*$", word)
    return _known(word) or bool(owner) and _known(owner.group(1))


def _blank_covered(readers, chain, text, geo):
    """Whether `text` holds every known word the `readers`' windows box on the rows of `chain` (its lines), inside their column: a row
    joined from a justified line's pieces can leave a piece out, and both readers' rows then agree on the rest ("Arranged claim on the
    highest point" for "... on unit for the highest point", telegraph-10457). `geo`: (pitch, indent, indent tolerance)."""
    pitch, indent, itol = geo
    x0 = chain[0][0][0]
    end = max([w[2] for row in chain for w in row] + [_column_edge(w, x0, indent, itol) or 0 for w in readers[:2]])
    whole, ones = _squeeze(text), len(re.findall(r"(?<![\w'])[aAI](?![\w'])", text))
    mids = [(row[0][1] + row[0][3]) / 2 for row in chain]
    for windows in readers[:2]:
        for _, found in windows:
            alone = 0
            for w in found:
                if w[0] < x0 - 14 or w[0] > end or not any(abs((w[1] + w[3]) / 2 - mid) < pitch / 2 for mid in mids):
                    continue
                alone += len(re.findall(r"(?<![\w'])[aAI](?![\w'])", w[4]))
                if any(len(t) > 1 and _known(t) and _squeeze(t) not in whole for t in re.findall(r"[A-Za-z]+", w[4])):
                    return False
            if alone > ones:
                return False
    return True


def heads_restored(d, hit, puzzle):
    """(puzzle, n): `puzzle` with the first line(s) of each clue it lost whole laid (LOST_HEAD, at the filing): where the Tesseract
    reading and a RapidOCR reader print the one whole clue, the filed words its tail (mend_garbled_clues.restoration), the clue is that
    text, set through definitions.set_clue_text as edge_extended does, so the page is filed whole and no reread or close-up is waited
    for. A clue whose text will not set stays as it was, and lost_heads holds it."""
    if not isinstance(puzzle, dict) or d is None or not hit or hit.get("number") is None:
        return puzzle, 0
    import copy
    import definitions
    import mend_garbled_clues as mg
    try:
        times = mg.times_readings(f"{d.name}_{hit['number']}", None, max(e["number"] for e in puzzle["entries"]))
        texts = {entry_id(e): str((e.get("clue") or {}).get("text") or "") for e in puzzle["entries"]}
        entries, n = [], 0
        for e in puzzle["entries"]:
            new = mg.restoration(e, times, [t for k, t in texts.items() if k != entry_id(e)])[0] if times else None
            if new is None:
                entries.append(e)
                continue
            kept, e = e, copy.deepcopy(e)
            try:
                definitions.set_clue_text(e, new, f"{e.get('number')}-{e.get('direction')}")
            except (ValueError, KeyError, TypeError):
                entries.append(kept)
                continue
            if e["clue"].get("asPrinted"):
                e["clue"]["asPrinted"] = ocr_clues.printed_in(new, e["clue"]["asPrinted"])
                if not e["clue"]["asPrinted"]:
                    del e["clue"]["asPrinted"]
            entries.append(e)
            n += 1
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError):
        return puzzle, 0
    return ({**puzzle, "entries": entries} if n else puzzle), n


def lost_heads(d, hit, puzzle):
    """["N-direction"] of each clue of `puzzle` whose first line(s) the reading lost whole (LOST_HEAD): the Tesseract reading and a RapidOCR
    reader print one clue under the light's own number, closed by its count, of which the clue is the tail (mend_garbled_clues.restoration).
    CUT_CLUE cannot see it: it holds a clue to the line the number heads, and a clue with that line gone has no word of it. [] where the
    page has no cached reading of its own."""
    if d is None or not hit or hit.get("number") is None:
        return []
    import mend_garbled_clues as mg
    try:
        times = mg.times_readings(f"{d.name}_{hit['number']}", None, max(e["number"] for e in puzzle["entries"]))
        return [f"{e['number']}-{e.get('direction')}" for e in puzzle["entries"] if mg.restoration(e, times)[0] is not None]
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError):
        return []


#: CUT_MEND (every paper, read-time, in edge_extended): a clue CUT_CLUE shows cut (the print's first line holds words the clue lacks)
#: gets those words. telegraph-9001's 8 across "That a skipper should have clear" for "... have one is clear": the vote dropped "one is",
#: both readers' lines hold them (127 of the 141 clues held so are no window's edge: the line ends inside its window, so EDGE_EXTENDED's
#: wider window has nothing to add, and its laying wants the cut line's last words in the clue). The words laid are the printed line's
#: from the clue's break to its line's end, kept only where (1) two readers of different engines (ocr_clues.FAMILIES: RapidOCR's
#: ch and en5 share a detector and its misreads, Tesseract is the other) print them letter for letter, (2) each is a known word (a shared
#: misread is no word: "ia depresaion", "ngures"), none opens a capital mid-sentence (another print glued on), (3) the clue's own words
#: after the break line up in order with the line's (a word the clue already holds, within a letter, keeps the clue's spelling; a clue
#: word that is none of the line's, after the break, is the clue's next line, kept after the laid words, and none of those is a word
#: laid), (4) the line's last word stands only where the line does not run to its window's right edge (the window cut it) or the clue
#: already holds it; one that ends in a hyphen is joined to the clue's next word as a known word, else nothing is laid. The clue must
#: then hold the line (_missing_at). Anything else stays as it was, and the page stays held.
def _hyphen_end(word):
    return bool(re.search(r"[-\u2010-\u2015]\W*$", word))


def _known(raw):
    """Whether the printed word `raw` is a known word (each part of a hyphenated one), a stop or quote off its ends."""
    core = re.sub(r"^[^\w']+|[^\w']+$", "", raw)
    parts = [p for p in re.split(r"[-\u2010-\u2015]", core) if p]
    return bool(parts) and all(ocr_clues.is_word(p) for p in parts)


def _two_off(a, b):
    """Whether the spellings `a` and `b` are the same word misread: within a letter, or two for words of five letters or more."""
    if ocr_clues.within_one(a, b):
        return True
    return min(len(a), len(b)) >= 5 and any(ocr_clues.within_one(a[:i] + a[i + 1:], b) or ocr_clues.within_one(a, b[:i] + b[i + 1:])
                                             for i in range(max(len(a), len(b))))


def _doubled(held, last, nxt):
    """Whether the clue's word `held` at the break (the line's own word there) may as well have opened the clue's next line, the corpus's
    clues printing `last` then `held` then `nxt` more often than `last` then `nxt`: the laid words would then lack it before `nxt`."""
    _, pairs, _ = ocr_clues.clue_lm()
    return min(pairs.get(f"{last} {held}", 0), pairs.get(f"{held} {nxt}", 0)) > pairs.get(f"{last} {nxt}", 0)


def _cut_alignment(rest, line, cut=False):
    """{place in `line`: place in `rest`} of the longest run of `rest`'s words that stand in order among `line`'s (a letter off for a word
    over three letters; with `cut` (the line's last word is no whole word: a window's edge or a hyphen cut it) the line's last word may be
    the start of the clue's)."""
    def alike(r, t, last):
        return r == t or (len(t) > 3 and ocr_clues.within_one(r, t)) or (cut and last and len(t) >= 2 and r.startswith(t))
    n, m = len(rest), len(line)
    best = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for t in range(m - 1, -1, -1):
            best[i][t] = max(best[i + 1][t], best[i][t + 1], best[i + 1][t + 1] + 1 if alike(rest[i], line[t], t == m - 1) else 0)
    out, i, t = {}, 0, 0
    while i < n and t < m:
        if alike(rest[i], line[t], t == m - 1) and best[i][t] == best[i + 1][t + 1] + 1:
            out[t] = i
            i, t = i + 1, t + 1
        elif best[i + 1][t] >= best[i][t + 1]:
            i += 1
        else:
            t += 1
    return out


#: A later line of a clue: the clue's own lines under its numbered first line, in its column, down to the column's next number.
_LATER_WIDTH = 120


def _later_lines(readers, number, box):
    """([(reader, window's right edge, the line's words, whether its window cut it, its box)] each later line of the clue `number` whose
    first line stands at `box`, in any window of `readers` holding that first line), whether that first line ends on the clue's count (no
    line follows). The later lines are those under the first line, in its column (left from just short of the first line's to
    _LATER_WIDTH right of it), down to the first line headed by a number or ending on a count. A line's words are its letters
    only, cut at a figure (as _line_words)."""
    found_first, counted, out = False, False, []
    for who, windows in enumerate(readers):
        for right, found in windows:
            ordered = sorted(found, key=lambda ln: (ln[1], ln[0]))
            first = next((ln for ln in ordered if abs(ln[0] - box[0]) <= 6 and abs(ln[1] - box[1]) <= 8 and _line_words(ln[4])[0] == number), None)
            if first is None:
                continue
            found_first = True
            counted = counted or bool(_COUNT_END.search(first[4]))
            if _COUNT_END.search(first[4]):
                continue
            for ln in ordered:
                if ln[1] <= first[1] + 8 or not first[0] - 6 <= ln[0] <= first[0] + _LATER_WIDTH:
                    continue
                if _line_words(ln[4])[0] is not None:
                    break
                words = []
                for w in ln[4].split():
                    if re.search(r"\d", w):
                        break
                    if letters := re.sub(r"[\W_]+", "", w).lower():
                        words.append(letters)
                if sum(map(len, words)) >= 3:
                    out.append((who, right, tuple(words), ln[2] >= right - crop_window.EDGE, tuple(ln[:4])))
                if _COUNT_END.search(ln[4]):
                    break  # the clue's last line
    return out, found_first and counted


def _in_clue(line, clue, at):
    """The place in `clue`'s words after which the words of `line` (a later line) are all found in order from place `at`, or None: a word
    is held when the clue has it, a letter off for one over three letters, the line's first word a clue word's end (a word broken at the
    line before: "ernment" of "government") and its last word a clue word's start ("gov")."""
    for k, w in enumerate(line):
        for i in range(max(at - 1, 0) if k == 0 else at, len(clue)):
            c = clue[i]
            broken = k == 0 and len(w) >= 3 and len(c) > len(w) and c.endswith(w)  # the word the line before broke
            if i < at and not broken:
                continue
            if c == w or (len(w) > 3 and ocr_clues.within_one(c, w)) or (k == len(line) - 1 and len(w) >= 2 and c.startswith(w)) or broken:
                at = i + 1
                break
        else:
            return None
    return at


def _later_settled(readers, number, box, new):
    """Whether each later line of the clue `number` (first line at `box`) is settled (CUT_LATER) and the clue `new` holds its words: two
    readers print the line alike in windows that did not cut it, and its words stand in `new` in order. A mend lays the words a cut
    line's readers print, so a window that cut the first line cut the lines under it too; the first line's agreement says nothing of
    them. A clue whose first line ends on its count has none; a later line no cached window covers is not settled (no line is found
    for a clue that goes on)."""
    lines, counted = _later_lines(readers, number, box)
    if counted:
        return True
    clusters = []
    for ln in sorted(lines, key=lambda x: x[4][1]):
        for c in clusters:
            if abs(c[0][4][1] - ln[4][1]) <= 8:
                c.append(ln)
                break
        else:
            clusters.append([ln])
    if not clusters:
        return False
    clue = [w for w in (re.sub(r"[\W_]+", "", t).lower() for t in new.split()) if w]
    at = 0
    for c in clusters:
        by = {}
        for who, _, words, edge, _ in c:
            if not edge:
                by.setdefault(words, set()).add(who)
        # the longest line two readers print alike stands for the line
        sure = [w for w, who in by.items() if len(who) >= 2]
        if not sure:
            return False
        at = _in_clue(max(sure, key=lambda w: sum(map(len, w))), clue, at)
        if at is None:
            return False
    return True


def cut_laid_settled(text, seen, lines, readers, number):
    """cut_laid's clue (CUT_MEND), kept only where every later line of the clue is settled too (_later_settled); else `text`."""
    new = cut_laid(text, seen, [ln for by in lines for ln in by.get(number, ())])
    if new != text and not _later_settled(readers, number, seen[0][8], new):
        return text
    return new


def _swapped(pair, used, size):
    """(pair with each clue word it leaves unpaired matched to the line word standing in its place, {those line words' places}), or
    (None, set()) where a gap between two paired words (or the break and the first) holds other than one clue word against one line
    word. `pair` is _cut_alignment's {place in the line: place in the clue's words after its break}, `used` the clue words it spans,
    `size` the line's words."""
    by_clue = {i: t for t, i in pair.items()}
    out, swapped = dict(pair), set()
    for i in range(used):
        if i in by_clue:
            continue
        before = max((j for j in by_clue if j < i), default=-1)
        after = min((j for j in by_clue if j > i), default=used)
        t0 = by_clue.get(before, -1)
        t1 = by_clue.get(after, size)
        if after - before != 2 or t1 - t0 != 2:
            return None, set()
        out[t0 + 1] = i
        swapped.add(t0 + 1)
    return out, swapped


def _end_settled(group, rivals):
    """Whether a line of `rivals` (_whole_end's) that no window's edge cut, at the same place as the line `group` holds, prints the
    very words of it: the window that cut the last word is not the only one, another has room after it (CUT_EDGE_SETTLED)."""
    ws, box = group[0][0], group[0][8]
    whole = "".join(ws)
    return any(not edge and abs(at[0] - box[0]) <= 6 and abs(at[1] - box[1]) <= 8 and "".join(other) == whole
               for other, _, _, edge, at in rivals)


def _whole_end(group, rivals):
    """Whether no other reading of the line `group` (_cut_seen's entries of readers that agree on it) reads its last word otherwise: each line
    of `rivals` (every reader's and window's lines of the clue's number) at the same place (left within 6 px, top within 8, as edge_lines)
    that no window's edge cut and that goes the same way up to the last word prints that word as the group does."""
    ws, box = group[0][0], group[0][8]
    whole = "".join(ws)
    before = whole[:len(whole) - len(ws[-1])]
    for other, _, _, edge, at in rivals:
        found = "".join(other)
        if not edge and abs(at[0] - box[0]) <= 6 and abs(at[1] - box[1]) <= 8 and len(found) > len(before) and found.startswith(before) \
                and found != whole:
            return False
    return True


def cut_laid(text, seen, rivals):
    """`text` with the words CUT_MEND lays (the printed line's, from the clue's break to its end) where `seen` (_cut_seen's: each reader's
    line of the clue) shows the clue cut and its readers agree; `text` itself where any rule holds it back. `rivals`: every reader's and
    window's lines of the clue's number (_cut_lines')."""
    words = text.split()
    norm = _clue_letters(text)
    if len(words) < 2 or not all(norm) or not _cut_shown(seen):
        return text
    groups = {}
    for s in seen:
        groups.setdefault((tuple(s[0][s[5]:]), s[6]), []).append(s)
    sure = [g for g in groups.values() if len(g) >= 2]
    if len(sure) != 1:
        return text
    group = sure[0]
    line, at = group[0][0][group[0][5]:], group[0][6]
    # each word as the readers print it: the spelling most print, the first of them when they split
    printed = [max((g[2][g[5] + i] for g in group), key=lambda w: sum(o[2][o[5] + i] == w for o in group)) for i in range(len(line))]
    printed = [re.sub(r"^[^\w'\"\u2018\u201c(\[]+", "", w) for w in printed]
    capital = [any(g[1][g[5] + i] for g in group) for i in range(len(line))]
    j, held = 0, 0
    while j < len(norm) and held < at:
        held += len(norm[j])
        j += 1
    if held != at:
        return text
    pair = _cut_alignment(norm[j:], line, any(g[3] for g in group) or _hyphen_end(printed[-1]) or not _known(printed[-1]))
    used = max(pair.values(), default=-1) + 1
    swapped = set()
    if len(pair) != used:
        # CUT_SWAP: one clue word between two held words that stands where the line has one other word is that word misread
        # or spliced in (both readers print the line's), not a word the print has; two or more such words stay no knowing.
        pair, swapped = _swapped(pair, used, len(line))
        if pair is None or any(capital[i] or not _known(printed[i]) for i in swapped):
            return text  # a word of the clue between its break and its next held word is none of the line's: no knowing which is right
    tail = words[j + used:]
    laid = [i for i in range(len(line)) if i not in pair]
    last = len(line) - 1
    joined = None
    if last in laid:
        if (any(g[3] for g in group) and not _end_settled(group, rivals)) or not _whole_end(group, rivals):
            return text  # a window's edge cut the line's last word, or a reading of the line prints it otherwise
        stem = re.sub(r"[-\u2010-\u2015]\W*$", "", printed[last])
        if _hyphen_end(printed[last]):
            if not tail or not _known(stem + tail[0]):
                return text
            joined = stem + tail[0]
            laid.remove(last)
        elif tail and _known(stem + tail[0]):
            if _known(stem):
                return text  # a word the line broke without a hyphen the reader saw ("twink" and "ling"): which it is cannot be told
            joined = stem + tail[0]  # the line's last piece is no word of its own ("holi" and "day"): the print's break, joined
            laid.remove(last)
    if not (laid or joined) or any(capital[i] or not _known(printed[i]) for i in laid):
        return text
    if any(_two_off(r, line[i]) or ocr_clues.within_one(r, line[i][:len(r)]) for r in norm[j + used:] for i in laid):
        return text  # the clue goes on with a word it would then print twice (a misreading of it), or the start of a laid word cut off ("note", "nothing")
    if joined is None and tail and j and _doubled(norm[j - 1], line[last], norm[j + used]):
        return text  # the clue's word at the break may as well start its next line: "a stand for" and "a canopy", not "a stand for canopy"
    uni = ocr_clues.clue_lm()[0]

    def spelt(i):
        """the clue's word at line place i, or the line's where the readers print another word that the corpus's clues print oftener
        ("him" for the clue's "hin", "in" for "ir"): the clue's spelling stands over a reader's only where it is the commoner word."""
        mine = words[j + pair[i]]
        if norm[j + pair[i]] != line[i] and _known(printed[i]) and uni.get(line[i], 0) > uni.get(norm[j + pair[i]], 0):
            return printed[i]
        return mine
    out = [*words[:j], *(spelt(i) if i in pair and i not in swapped else printed[i]
                         for i in range(len(line)) if joined is None or i != last)]
    new = " ".join([*out, *([joined, *tail[1:]] if joined is not None else tail)])
    letters = "".join(_clue_letters(new))
    if not all(_missing_word(letters, s[0], s[1]) == (True, None) for s in group) or not _words_listed(new, group):
        return text
    return new


def _words_listed(new, group):
    """Whether every lower-case word of the laid clue `new` (each part of a hyphenated one) is in the word list the clue checks use
    (_known), or is printed alike by two of `group`'s readers of different engines (ocr_clues.FAMILIES): a shared misread of one engine
    is no second vote. A clue the mend lays holds no word the print's own readers could have invented."""
    names = list(READERS)
    for token in new.split():
        core = re.sub(r"^[^\w']+|[^\w']+$", "", token)
        if not core or not core[0].islower():
            continue
        for part in (p for p in re.split(r"[-\u2010-\u2015]", core) if p.isalpha()):
            if _known(part):
                continue
            engines = {ocr_clues.FAMILIES.get(names[g[7]]) for g in group if part.lower() in [re.sub(r"\W+", "", w).lower() for w in g[0]]}
            if len(engines - {None}) < 2:
                return False
    return True


def verdict_refused_blank(verdict, puzzle, causes=("no-reading-parses", "quick-set")):
    """Whether the layout's own window `verdict` gave no reading to keep (refused for one of `causes`, no puzzle): it parsed nothing
    ("no reading parses") or only the Quick's list ("quick-set"), so a window that parsed (poor as it is) is the page's reading, and
    the one the VLM is shown first (ALT_PARSED: 2003-07-03's plain window read 19 clues of 38 lights while the layout's window
    refused; the VLM pass read the layout's again and the page stayed refused. QUICK_DROPPED: the VLM pass dropped the "numbered"
    window's cryptic it was handed first for the layout's Quick set: Telegraph 1950-10-02 34 lights, refused)."""
    return puzzle is None and verdict.get("cause") in causes


def fuller_clue(a, b, others):
    """Whether clue text `b` is `a` made whole: fuller_reading (the held words kept in order, words no other clue has added), or the same
    words with a bare number out of them (the next column's number that was glued in)."""
    if not (a and b and a != b):
        return False
    if len(b) < len(a):
        return b == " ".join(re.sub(r"(?<=[\s,;.])\d+(?=\s)", " ", a).split())
    return len(b) > len(a) and bool(fuller_reading(a, b, others, ()))


def fuller_merge(puzzle, more):
    """`puzzle` with each clue `more` reads fuller (fuller_clue) laid in its place, and how many: the other clues, the blanks and the
    verdict are the first read's, so nothing it had is lost."""
    now = {entry_id(e): ((e.get("clue") or {}).get("text") or "") for e in more["entries"]}
    merged, n = copy.deepcopy(puzzle), 0
    for e in merged["entries"]:
        lid = entry_id(e)
        text = (e.get("clue") or {}).get("text") or ""
        if fuller_clue(text, now.get(lid, ""), {k: t for k, t in now.items() if k != lid}):
            e["clue"]["text"] = now[lid]
            n += 1
    return merged, n


def vlm_carried(v):
    """COLUMN_GLUE: whether verdict `v` is a read no scan reader's own list parsed in ("unparsed" names every RapidOCR
    reader it read, and the reading filed names the VLM): a window cut across the print's columns (a clue block of four
    columns read as two, its crop's lines running straight across them) gives every reader's lines joined across the
    gutters, which none parses, while the VLM, shown each double-width column, read the rows of both side by side and
    the readings joined a continuation line of one column to another's clue (times-2844's 1a took 18a's words, 9a and
    22a swapped "resolute"), a list that counts and fits the grid. Such a read is not settled while another window of the
    page can be read, and loses a tie in score to one a reader parsed (times-2844: the "halves"/"quarters" window)."""
    if not isinstance(v, dict):
        return False
    unparsed, readings = v.get("unparsed") or {}, v.get("readings") or ()
    return "vlm" in readings and len(unparsed) >= 2 and all(k in unparsed for k in readings if k != "vlm") \
        and not v.get("refused")


#: TITLE_QUARTERS_FIRST (the windows "titlequarters" and "titlequartersheads", _read_window's alt kinds): the four-column read of a
#: clues-above page whose title heads its grid and whose ink under the grid holds the three gutters of four clue columns. Failure
#: shapes, Gale Telegraph 1930-37 (~30 pages "no reading parses", clue lists in four columns under the grid, ACROSS over the first
#: two, DOWN under it and on in the third and fourth): the window was queued at the front by _read_page_routed but then pushed behind
#: the ringed, numbered, hang and grow windows (each inserted at the front later), whose OCR spent the optional share before it was
#: reached: of 32 such pages 21 have no cached window under their grid at all, though 23 show both the title-over-grid and the
#: four-gutter ink evidence (the other 9 are not helped here). Read-time only: no scan, solution or key reads it.
TITLE_QUARTERS_KINDS = ("titlequarters", "titlequartersheads")


def alt_rank(kind):
    """The order of the alternate windows' kinds in read_page's loop: LATTICE_FIRST (the lattice window, offered only when the located grid
    read no lattice and another box is the lattice near the title), then the title quarters, the ringed window, the rest."""
    return -1 if kind == "latticegrid" else 0 if kind in TITLE_QUARTERS_KINDS else 1 if kind in (RING_ALT, LEFT_OVER) else 2


def carry_preamble(verdict, puzzle, seen):
    """PREAMBLE_CARRY: a winning window that read no printed note (puzzle["preamble"]) takes the first one another window read
    in the same call found (ftcryptic-7325: the gutter window began 67 px above ACROSS and lost the note the default window saw),
    on the puzzle and its verdict both. A note the winner read stands."""
    if puzzle is None or puzzle.get("preamble"):
        return
    for v, p in seen:
        if p is not None and p is not puzzle and p.get("preamble"):
            puzzle["preamble"] = p["preamble"]
            verdict["preamble"] = (v or {}).get("preamble") or p["preamble"]
            return


def pooled_laid(best, seen):
    """The clues laid by `best` (a verdict) and then by every verdict in `seen` ((verdict, puzzle) pairs): light -> (text, count, group), the
    first window to lay a light holding it (LEND_POOL); None when none laid any."""
    out = dict(best.get("_laid") or {})
    for v, _ in seen:
        for lid, t in (v.get("_laid") or {}).items():
            out.setdefault(lid, t)
    return out or None


def late_lent(best, seen):
    """The lights `best` (a verdict) left blank "no reading laid a clue on it" that another window of `seen` ((verdict, puzzle) pairs)
    laid with text and no group (lend_laid then checks the count against the grid); empty when none (LEND_LATE)."""
    want = {lid for lid, why in (best.get("blank") or {}).items() if str(why).startswith("no reading laid a clue on it")}
    out = set()
    for v, _ in seen:
        if v is best:
            continue
        for lid, t in (v.get("_laid") or {}).items():
            if lid in want and t and (t[0] or "").strip() and not t[2]:
                out.add(lid)
    return out


def lend_laid(laid, blank, lent, uncounted=False, lengths=None):
    """(laid, blank, {lights}) with each blank light that `lent` (another window's laid
    clues, light -> (text, count, group)) has a clue for, of the same count, laid with
    that clue: the VLM is then asked only for what no window has read yet. `uncounted`:
    a blank light laid with no count at all takes the lent clue's count too. With `lengths`
    (light -> cells, the grid's) a light the read held no entry for, or one whose count differs, takes the lent
    clue when its count fills the light's cells (LEND_POOL)."""
    laid, blank, got = dict(laid), dict(blank), set()
    for lid in list(blank):
        theirs, mine = lent.get(lid), laid.get(lid)
        if theirs and (theirs[0] or "").strip() and mine is not None and \
                (theirs[1] == mine[1] or (uncounted and not mine[1] and theirs[1])):
            laid[lid] = (theirs[0], theirs[1] if uncounted else mine[1], mine[2])
            del blank[lid]
            got.add(lid)
        elif lengths and theirs and (theirs[0] or "").strip() and not theirs[2] and not (mine and mine[2]) and theirs[1] \
                and ftp.count(theirs[1]) == lengths.get(lid):
            laid[lid] = (theirs[0], theirs[1], None)
            del blank[lid]
            got.add(lid)
    return laid, blank, got


def ocr_letters(text):
    """The lower-case letters of a clue's text, its words' shape and spacing aside."""
    return re.sub(r"[^a-z]", "", ocr_clues.clean(text or "").lower())


def mid_other(read, laid, blank, parse, lengths):
    """(laid, blank) with each light the vote left blank "starts mid-clue" laid from the one reading that printed its
    clue whole, when another reading's clue for the light is only that clue's tail (a reader lost the clue's first line
    of two: "ingit! (9)" for "One with line, famous for shoot-ing it! (9)"): the whole one's count fills the light and the
    vote of the other readings, run as relaid() runs it, keeps its words. Gale Sunday Telegraph's two readers print no
    third to outvote the one that lost the line, which relaid() (RELAID_READINGS) needs."""
    laid, blank = dict(laid), dict(blank)
    parsed = {k: (parse(t)[0] if t.strip() else None) for k, t in read.items()}
    for lid in sorted(blank):
        if blank[lid] != "starts mid-clue":
            continue
        group = (laid.get(lid) or ("", None, None))[2]
        if group or not lengths.get(lid):
            continue
        n, direction = lid.split("-")
        cells = lengths[lid]
        own = {k: next((c for c in (p or {}).get(direction, ()) if c["tokens"] and int(n) in c["tokens"][0]
                        and len(c["tokens"]) == 1 and c["see"] is None), None) for k, p in parsed.items()}
        lower = r"[^A-Za-z\"'(]*[a-z]"
        fit = lambda c: any(clue_text.count_total(e) == cells for e in c.get("enums") or ())
        # A tail: the lower-case clue a reading prints for the light (its number read), or one no number heads whose
        # count fills it ("told (6)" between 23 and 25).
        tails = {ocr_letters(c["text"]) for c in own.values() if c is not None and ocr_letters(c["text"])
                 and re.match(lower, ocr_clues.clean(c["text"]))}
        numberless = [(k, c) for k, p in parsed.items() for c in (p or {}).get(direction, ())
                      if not (c["tokens"] and c["tokens"][0]) and c["see"] is None and ocr_clues.tokens(c["text"])]
        tails |= {ocr_letters(c["text"]) for k, c in numberless if fit(c) and re.match(lower, ocr_clues.clean(c["text"]))
                  and ocr_letters(c["text"])}
        own = {k: c for k, c in own.items() if c is not None and ocr_clues.tokens(c["text"])}
        # The light after's clue as the readings print it: a reading that lost the count between two clues printed
        # them as one ("Bring out criminal when told American volume ...").
        later = sorted(int(k.split("-")[0]) for k in lengths if k.endswith("-" + direction) and int(k.split("-")[0]) > int(n))[:1]
        after = {ocr_letters(c["text"]) for p in parsed.values() for c in (p or {}).get(direction, ())
                 if later and c["tokens"] and c["tokens"][0] and len(c["tokens"]) == 1 and later[0] in c["tokens"][0]}
        # MID_NUMBERLESS: a reading that lost the clue's number printed its head: the one numberless clue (no
        # number, no See) whose words end in the tail the other readings hold, cut off the clue after it.
        loose = {}
        for k, c in numberless:
            if not tails or not fit(c):
                continue
            words = ocr_clues.clean(c["text"]).split()
            for cut in range(len(words), 0, -1):
                head = ocr_letters(" ".join(words[:cut]))
                rest = ocr_letters(" ".join(words[cut:]))
                if any(head.endswith(t) and len(head) > len(t) for t in tails) \
                        and (cut == len(words) or any(len(a) >= 6 and rest.startswith(a[:6]) for a in after)):
                    loose[f"{k}#"] = dict(c, text=" ".join(words[:cut]))
                    break
        if len(loose) == 1:
            own.update(loose)
        for k, clue in sorted(own.items()):
            whole = ocr_clues.clean(clue["text"])
            fill = sorted(ocr_clues.shape(e) for e in clue.get("enums") or () if clue_text.count_total(e) == cells)
            if not fill or not re.match(r"[A-Z\"'(\u2018\u201c]", whole):
                continue
            # Another reading prints the clue's end (its letters and digits, however it spaces them) but not its
            # start: "ingit!(9)" for "shooting it!", "0verlookedonparade?" for "Overlooked on parade?".
            end = re.sub(r"[^a-z]", "", whole.lower())[-5:]
            if len(end) < 5 or not any(end in re.sub(r"[^a-z0-9]", "", t.lower()) for j, t in read.items() if j != k):
                continue
            others = [t for j, t in read.items() if j != k and t.strip()]
            got, why = ocr_clues.reconcile({lid: (whole, fill[0], None)}, others, lengths)
            text, count, _ = got[lid]
            if str(why.get(lid, "")).startswith("no other reading has"):
                # The other readings lost the clue's first line, so none has its opening words: the one reading's
                # (a reader of its own) stand, its words all known (suspect), the clue's end borne out above.
                text = whole
            if not text or ocr_clues.fault(text, count, cells) or ocr_clues.suspect(text) or \
                    (lid in why and text != whole) or ocr_clues.split_added(whole, text):
                continue
            laid[lid] = (text, count, None)
            del blank[lid]
            break
    return laid, blank


#: How alike (ratio of the lower-case letters alone) two readers' lines must be for split_glued() to part one's glued
#: words at the other's word breaks.
GLUED_ALIKE = 0.85
#: The fewest letters in a run that is no word for it to be taken for words run together.
GLUED_RUN = 12
#: The fewest letters in a run that is no word for split_glued_line() to part it when every part it makes is a listed word
#: (a shorter run than GLUED_RUN: "totheland", "earntfrom", "ofdrinks"); the other reader's breaks still say where.
GLUED_SHORT = 6
GLUED_TOKEN = re.compile(r"[A-Za-z']+")
#: Read-time switch of the glued-word split (ungluing()); `n` counts the lines the current read split.
_UNGLUE = {"on": False, "n": 0}


def _letter_breaks(line):
    """(letters, breaks): the lower-case letters of `line` and the letter indexes where a word of it starts."""
    letters, breaks, prior = [], [], False
    for ch in line:
        if "a" <= ch.lower() <= "z":
            if not prior:
                breaks.append(len(letters))
            letters.append(ch.lower())
            prior = True
        elif ch not in "'’":
            prior = False
    return "".join(letters), breaks


def split_glued_line(line, other):
    """`line` with each word of it run together (a letter run of GLUED_RUN or more that is no word) parted at the word breaks
    of `other`, another reader's line of the same print (GLUED_ALIKE alike by letters): the breaks `other` has are mapped
    onto `line`'s letters through the aligned blocks, and a space goes only inside a glued run, before a letter. A line
    with no glued run, or no break to map, comes back as it was. It reads the two lines alone, whatever the paper."""
    runs = [m for m in GLUED_TOKEN.finditer(line)
            if len(re.sub(r"[^A-Za-z]", "", m.group())) >= GLUED_SHORT and not ocr_clues.is_word(m.group().lower())]
    if not runs:
        return line
    starts, seen = {}, 0  # the letter index each short run starts at (GLUED_SHORT), for its parts' check below
    for pos, ch in enumerate(line):
        starts[pos] = seen
        seen += "a" <= ch.lower() <= "z"
    a, _ = _letter_breaks(line)
    b, breaks = _letter_breaks(other)
    sm = SequenceMatcher(None, a, b, autojunk=False)
    if sm.ratio() < GLUED_ALIKE:
        return line
    to_a = {}  # b's letter index -> a's
    for tag, a1, a2, b1, b2 in sm.get_opcodes():
        for j in range(b1, b2):
            if tag == "equal":
                to_a[j] = a1 + (j - b1)
            elif tag == "replace" and a2 > a1:
                to_a[j] = a1 + min(a2 - a1 - 1, int((j - b1) * (a2 - a1) / (b2 - b1)))
            else:
                to_a[j] = a1
    cut = {to_a[j] for j in breaks if j in to_a and 0 < to_a[j] < len(a)}
    for m in runs:
        letters = re.sub(r"[^A-Za-z]", "", m.group())
        if len(letters) >= GLUED_RUN:
            continue
        # A shorter run is parted only where every part is a listed word of two letters or more: the other reader's breaks
        # alone are not proof for a run that may be one rare word.
        lo = starts[m.start()]
        inside = sorted(c - lo for c in cut if lo < c < lo + len(letters))
        edges = [0] + inside + [len(letters)]
        parts = [letters[x:y].lower() for x, y in zip(edges, edges[1:])]
        if not inside or any(len(x) < 2 or not ocr_clues.is_word(x) for x in parts):
            cut -= {lo + c for c in inside}
    runs = [m for m in runs if len(re.sub(r"[^A-Za-z]", "", m.group())) >= GLUED_RUN
            or any(starts[m.start()] < c < starts[m.start()] + len(re.sub(r"[^A-Za-z]", "", m.group())) for c in cut)]
    if not runs:
        return line
    spans = [(m.start(), m.end()) for m in runs]
    out, i = [], 0
    for pos, ch in enumerate(line):
        if "a" <= ch.lower() <= "z":
            if i in cut and out and out[-1].isalpha() and any(s < pos < e for s, e in spans):
                out.append(" ")
            i += 1
        out.append(ch)
    return "".join(out)


def split_glued(texts):
    """(texts, n): each reader's lines with its glued words parted at the word breaks of the best-like line of another reader
    (split_glued_line); n lines changed. A line with no glued word is left alone, so a page no reader ran words together
    on reads as it did."""
    lines = {k: t.splitlines() for k, t in texts.items() if t.strip()}
    out, n = dict(texts), 0
    for k, mine in lines.items():
        new = []
        for ln in mine:
            fixed = ln
            if re.search(r"[A-Za-z']{%d,}" % GLUED_SHORT, ln):
                best = (GLUED_ALIKE, None)
                a = _letter_breaks(ln)[0]
                for k2, theirs in lines.items():
                    if k2 == k:
                        continue
                    for other in theirs:
                        b = _letter_breaks(other)[0]
                        if not b or abs(len(a) - len(b)) > 0.15 * len(a) + 2:
                            continue
                        m = SequenceMatcher(None, a, b, autojunk=False)
                        if m.real_quick_ratio() >= best[0] and m.quick_ratio() >= best[0]:
                            r = m.ratio()
                            if r > best[0] or (r == best[0] and best[1] is None):
                                best = (r, other)
                if best[1] is not None:
                    fixed = split_glued_line(ln, best[1])
            n += fixed != ln
            new.append(fixed)
        out[k] = "\n".join(new)
    return out, n


#: A clue number a reader prints at a line's start (1-2 digits, then the clue's words), for number_restored().
LEAD_NUMBER = re.compile(r"[\s\[|]*(\d{1,2})\.?\s+(?=[A-Za-z\"'\u2018\u201c(])")


def number_restored(cols):
    """({reader: columns}, n): each reader's column line that opens a clue with no number (the line before it ends with a
    count, it starts with a letter or quote, and no number stands in front of it) given the number another reader prints at that
    row's start: a line of another reader that overlaps its rows by half its height, starts within one line's height of its
    left edge and opens on a clue number. Every reader that has a number there must have the same one. The words stay
    the reader's own; only the number lost with the line's first box comes from the second reader, so the clue is
    found under its number in the reader whose words it has (a number box read apart by one reader, glued or lost by
    another: Sunday Telegraph 1984-10-28's "Mean to affirm how old you are" ch/en5, whose "4" only the word reader read).
    Lines of a column's first row, after a line with no count, and lines already numbered stay as read. It reads
    the columns alone, whatever the paper."""
    out, n = {}, 0
    if not isinstance(cols, dict) or len(cols) < 2:
        return out, n
    for k, mine in cols.items():
        if not isinstance(mine, (list, tuple)):
            continue
        fresh, changed = [], False
        for col in mine:
            col = list(col)
            for i in range(1, len(col)):
                prev, line = col[i - 1], col[i]
                text = str(line[4])
                if LEAD_NUMBER.match(text) or re.match(r"[\s\[|]*\d", text) or not re.match(r"[\s\[|]*[A-Za-z\"'\u2018\u201c(]", text) \
                        or not CLUE_COUNT_END.search(str(prev[4]).strip()):
                    continue
                height = max(1, line[1] - line[0])
                said = set()
                for k2, theirs in cols.items():
                    if k2 == k or not isinstance(theirs, (list, tuple)):
                        continue
                    for col2 in theirs:
                        for other in col2:
                            if min(line[1], other[1]) - max(line[0], other[0]) >= 0.5 * height \
                                    and abs(other[2] - line[2]) <= height and (m := LEAD_NUMBER.match(str(other[4]))):
                                said.add(int(m.group(1)))
                if len(said) == 1:
                    col[i] = (*line[:4], f"{said.pop()} {text.lstrip()}", *line[5:])
                    changed = True
                    n += 1
            fresh.append(col)
        if changed:
            out[k] = fresh
    return out, n


#: The most tokens of another reader's line that one flagged token of a line may stand for (respace_flagged()).
RESPACE_TOKENS = 8
#: The fewest letters and figures a flagged token holds for respace_flagged() to part it on one confirmed neighbour: a
#: shorter one needs both its neighbours (the words either side) confirmed.
RESPACE_SHORT = 5


def _alnum(text):
    """The lower-case letters and figures of `text` alone."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _flagged(text):
    """The words of `text` ocr_clues.suspect() flags, bracket faults (a fragment's own) apart."""
    return [f for f in ocr_clues.suspect(text) if "bracket" not in f[1]]


def respace_flagged(texts):
    """(texts, n): each reader's line with each token ocr_clues.suspect() flags (a word run into the next over a mark,
    "land:a", "least),oneof", "mostof", "of1") put as another reader prints it: where a run of two to RESPACE_TOKENS tokens of
    another reader's lines holds the same letters and figures, in the same order, as the flagged token, and suspect() flags
    nothing in that run, and the words either side of the token are the run's (one side at least; both for a token of fewer than
    RESPACE_SHORT letters and figures), the token is replaced by that run. The letters and figures stay the reader's own (they
    are equal); only the gaps and marks come from the other reader, so the two readers agree on every letter of the word. A
    token no other reader prints so, and a line with no flagged token, stay as read. It reads the lines alone, whatever the
    paper."""
    toks = {k: [ln.split() for ln in t.splitlines()] for k, t in texts.items() if t.strip()}
    out, n = dict(texts), 0
    for k, lines in toks.items():
        new = []
        for ws in lines:
            res, i = [], 0
            while i < len(ws):
                w = ws[i]
                run = None
                mine = _alnum(w)
                if mine and _flagged(w):
                    left = _alnum(ws[i - 1]) if i else ""
                    right = _alnum(ws[i + 1]) if i + 1 < len(ws) else ""
                    for k2, theirs in toks.items():
                        if k2 == k or run:
                            continue
                        for ts in theirs:
                            for a in range(len(ts)):
                                joined = ""
                                for b in range(a, min(len(ts), a + RESPACE_TOKENS)):
                                    joined += _alnum(ts[b])
                                    if len(joined) > len(mine) or not mine.startswith(joined):
                                        break
                                    if joined != mine or b == a:
                                        continue
                                    before = _alnum(ts[a - 1]) if a else ""
                                    after = _alnum(ts[b + 1]) if b + 1 < len(ts) else ""
                                    sides = (bool(left) and left == before) + (bool(right) and right == after)
                                    if (sides >= 2 or (sides and len(mine) >= RESPACE_SHORT)) \
                                            and not _flagged(" ".join(ts[a:b + 1])):
                                        run = ts[a:b + 1]
                                    break
                                if run:
                                    break
                            if run:
                                break
                if run:
                    res += run
                    n += 1
                else:
                    res.append(w)
                i += 1
            new.append(" ".join(res) if res != ws else None)
        out[k] = "\n".join(nw if nw is not None else ln for nw, ln in zip(new, texts[k].splitlines()))
    return out, n


@contextlib.contextmanager
def ungluing():
    """Reads inside it part each reader's glued words at another reader's breaks (split_glued) before voting."""
    was, _UNGLUE["on"], _UNGLUE["n"] = _UNGLUE["on"], True, 0
    try:
        yield _UNGLUE
    finally:
        _UNGLUE["on"] = was


#: NOTICE_TAIL (a read-time alternate, columns() and _read_best): a clue column right of the grid that opens on print that is no
#: clue (the prize winners' notice, a solutions-line box) then white space then NOT a numbered clue but the carried tail of the
#: clue the column before ended in, the numbered clues of the column after it, ended the column at the notice and laid none of
#: them ("no reading laid a clue on it" on each, Guardian 1998-03-02 No 21,211: 20, 21 and 23 down, the third column's).
#: Rule (any paper whose page measures it: a third column under such print): when a poor read met that layout (columns() counts
#: it in "seen", acting only when "on"), the page is read again with the column restarted at the line after the gap, and that
#: read is kept only if it scores better (crop_window.score). A page that reads whole or has no such column is never read twice.
_NOTICE_TAIL = {"on": False, "seen": 0}


def notice_tail_line(col, line):
    """Whether `line`, opening past a gap on a column's kept print with no clue number, is where the column's clues restart: an
    unheaded line with a numbered clue after it in `col`. Counts the layout when read as it is; True only inside notice_tail_read()."""
    if clue_text.heading_of(line[4]) or not any(NUMBERED_LINE.match(o[4]) for o in col if o[0] > line[0]):
        return False
    _NOTICE_TAIL["seen"] += 1
    return _NOTICE_TAIL["on"]


#: How like another reading's clue for a light must be (ocr_clues.similar of the lower-case text) for vote_other() to count
#: that reading as printing the clue.
VOTE_OTHER_ALIKE = 0.7


def vote_other(read, laid, blank, parse, lengths):
    """(laid, blank) with each light the vote left blank "no other reading has 'word'" laid again with each reading's own
    clue for it in turn as the clue voted (the others the voters), the first that wins and passes. The page's list is
    led by one reader (led_list) and its clue is the one voted: that reader's glued or garbled word ("movnga problem")
    aligns so the clue's last word pairs with nothing and no reader has it, though a reader that spelt the clue whole
    ("moving a problem") is borne out by both the others (Gale Sunday Telegraph 1984-06-24 9 across). The 2-reader rule
    stands: another reading must print a like clue for the light (VOTE_OTHER_ALIKE) and the vote must hold every word
    of it, as relaid()'s does (which asks a reprint's reading too)."""
    laid, blank = dict(laid), dict(blank)
    parsed = {k: (parse(t)[0] if t.strip() else None) for k, t in read.items()}
    for lid in sorted(blank):
        if not str(blank[lid]).startswith("no other reading has"):
            continue
        group = (laid.get(lid) or ("", None, None))[2]
        if group or not lengths.get(lid):
            continue
        n, way = lid.split("-")
        cells = lengths[lid]
        own = {k: next((c for c in (p or {}).get(way, ()) if c["tokens"] and int(n) in c["tokens"][0]
                        and len(c["tokens"]) == 1 and c["see"] is None), None) for k, p in parsed.items()}
        own = {k: c for k, c in own.items() if c is not None and ocr_clues.tokens(c["text"])}
        words = {k: ocr_clues.clean(c["text"]).lower() for k, c in own.items()}
        same = {k: sum(w == o for o in words.values()) for k, w in words.items()}
        for k, clue in sorted(own.items(), key=lambda kc: (-same[kc[0]], kc[0])):
            whole = ocr_clues.clean(clue["text"])
            fill = sorted(ocr_clues.shape(e) for e in clue.get("enums") or () if clue_text.count_total(e) == cells)
            if not fill or not re.match(r"[A-Z\"'(‘“]", whole):
                continue
            if not any(ocr_clues.similar(words[j], words[k]) >= VOTE_OTHER_ALIKE for j in own if j != k):
                continue
            others = [t for j, t in read.items() if j != k and t.strip()]
            got, why = ocr_clues.reconcile({lid: (whole, fill[0], None)}, others, lengths)
            text, count, _ = got[lid]
            if lid in why or not text or ocr_clues.fault(text, count, cells) or ocr_clues.suspect(text) \
                    or ocr_clues.split_added(whole, text):
                continue
            laid[lid] = (text, count, None)
            del blank[lid]
            break
    return laid, blank


#: The alternative window's kind (_read_window_routed's alt).
RING_ALT = "ringed"
#: LEFT_OVER (left_over_columns, any paper whose lists are not set over the grid alone; read-time only: no scan, solution or key
#: reads it): the title over the whole block, the grid at its foot on the right, the clue columns over the grid AND left of it,
#: running on down beside it (Gale Sunday Times 1943-05-16: five columns, two of them left of the grid, the second a narrow strip
#: beside the solution of the week before; 1945-09-16: three, one left of the grid). The layout's own window takes the grid as
#: under its title and reads under it and one column left of it, so the columns over the grid were never read ("no reading
#: parses"), or took the title's first word alone and found no grid under it. The window "leftover", tried only after a default
#: read refused for either, reads each column of the block from the ACROSS heading down, the grid blanked.
LEFT_OVER = "leftover"
#: How like the other readings' clue of its number a clue must read to agree.
AGREE_SIMILAR = 0.5
#: The count may carry the print's own word-count label ("(two words-6.6)", "(three words-3, 2, 5)": the 1930s-50s Telegraph's
#: way of printing a phrase's count): the figures after it are the count, as clue_text.WORDS_COUNT reads the label the other way.
CROP_END = re.compile(r"\(\s*(?:" + COUNT_LABEL + r")?(\d{1,2}(?:\s*[,.\-]\s*\d{1,2})*)\s*\)\W*$", re.I)


#: CROP_CUT (crop_laid, any paper; read-time only: no scan, solution or key reads it): the recogniser's boxes join a line of one print
#: column to the same line of the next, so the light's number stands inside a box after other text ("well as flowers (5)33 That bit of
#: hair": Telegraph 1941-12-23's 33 across, the page's only blank) and no reader's line opens on it: clue_lines found no line, and
#: crop_laid, LOST_LINE and GARBLED_LINE all read none (cropLaid 0 of 56 1930-41 Telegraph rows; of 63 blank lights on pages of six
#: or fewer, a line opens on the number for 18 in the ch reader's columns, 35 hold no such line). LOST_CUT cuts such boxes too, but only
#: in the alternate window after a poor read, so a page one clue short never gets it. The cut is LOST_CUT's (lost_numbers_inside, the
#: share of the box's width the number starts at); the lines under it that reach past the cut keep what lies right of it, those that
#: end before it (the left column's alone) are left out.
def cols_cut(cols, lid):
    """`cols` with, in each reader's columns, the line that holds clue `lid`'s number inside its text after other text cut there
    (CROP_CUT): the tail opens on the number, the lines under it keep their part right of the cut; the same columns where no line
    holds it, and every reader's columns that have a line opening on it as they are."""
    n = int(lid.split("-")[0])
    out = {}
    for reader, columns in cols.items():
        if ocr_retry.clue_lines({reader: columns}, lid)[0]:
            out[reader] = columns
            continue
        cut_columns = []
        for col in columns:
            kept, edge = [], None
            for line in col:
                text = str(line[4])
                width = line[3] - line[2]
                if edge is None:
                    inside = [m for m in lost_numbers_inside(text) if m[2] == n]
                    if len(inside) != 1 or width <= 0:
                        kept.append(line)
                        continue
                    start, end, _ = inside[0]
                    edge = line[2] + width * start / len(text)
                    kept.append((line[0], line[1], line[2], edge - 1, text[:start].rstrip()))
                    kept.append((line[0], line[1], edge, line[3], f"{n} {text[end:].strip()}"))
                    continue
                if line[3] <= edge + (line[1] - line[0]):
                    continue  # the left column's line alone
                if line[2] < edge - (line[1] - line[0]) and width > 0:
                    k = text.rfind(" ", 0, int(len(text) * (edge - line[2]) / width) + 1)
                    kept.append((line[0], line[1], edge, line[3], text[k + 1:].strip() if k >= 0 else text))
                    continue
                kept.append(line)
            cut_columns.append(kept)
        out[reader] = cut_columns
    return out


#: COUNT_SPLICED: the early Times prints a clue's word count spelled in its own bracket ("(two words)"), then the
#: letter count ("(6,5)"). A bracket that closes a clue's text holds only "(NUMBER words)". Another word inside it is a
#: neighbouring column's line laid where the bracket should close ("A blooming fire-iron (two words hood)": "hood" ended
#: clue 14, "discover a doctor of divinity in a false-hood", which the row beside it printed), or the bracket's "words" read
#: as another word ("(two respect)"). The second shape stands only where the clue's count has as many parts as the number
#: says, so a modern clue's "(two of them)" is none.
#: The total alone after the words ("(Two words 7)") is a count, not a spliced line. So is "each" alone, of a clue with two
#: answers ("(two words each*)").
SPELT_COUNT = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}
_SPELT = "(?:" + "|".join(SPELT_COUNT) + ")"
COUNT_WORDS_OPEN = re.compile(r"\(\s*(" + _SPELT + r")\s+words?\s+(?!\d{1,2}\s*\))(?!each\b[^A-Za-z()]*\))(?!of\s+"
                              + _SPELT + r"(?:\s+letters?)?\s*\))(?=[^()\s,;:\-–—])[^()]*\)(?=[^A-Za-z]*$)", re.I)
COUNT_WORD_MISREAD = re.compile(r"\(\s*(" + _SPELT + r")\s+(?!words?\b)[A-Za-z][^()]*\)(?=[^A-Za-z]*$)", re.I)


def count_spliced(text, enum=None):
    """The reason (str) when the clue `text` closes on a spelled word count with other words inside its bracket (COUNT_SPLICED),
    else None. `enum` is the clue's count. A clue seen printed so, letter for letter (source_rows.seen_print: "(two words
    with old-fashioned spelling of the first)", Listener 157), is not refused."""
    text = text or ""
    if source_rows.seen_print(text):
        return None
    if COUNT_WORDS_OPEN.search(text):
        return "words stand inside its spelled word count: a neighbouring column's line"
    m = COUNT_WORD_MISREAD.search(text)
    if m and enum and len(re.findall(r"\d+", str(enum))) == SPELT_COUNT[m.group(1).lower()]:
        return "its spelled word count holds another word where 'words' is: a neighbouring column's line"
    return None


def unfit_held(text, enum, cells, printed=()):
    """ocr_clues.unfit(), except that a lone letter the clue's `printed` tokens hold (held_strays) is no stray:
    the clue's other flags, its count and its bleeding still refuse it. A word count with a neighbour's words in it
    (count_spliced) refuses it too."""
    why = ocr_clues.unfit(text, enum, cells, printed)
    if not why and (spliced := count_spliced(text, enum)):
        return spliced
    if not why or not printed or not why.endswith(": a stray letter"):
        return why
    if why := ocr_clues.fault(text, enum, cells, printed):
        return why
    odd = [(raw, w) for raw, w in ocr_clues.suspect(text, printed=printed) if not (w == "a stray letter" and raw in printed)]
    return f"{odd[0][0]!r}: {odd[0][1]}" if odd else None


def words_run(a, b):
    """Whether clue texts `a` and `b` are one clue's words: the same letters, or the words of one in the other's in order (a
    clue cut at a line's end or one that lost a middle line is a run of the whole). The join of a reading with the stored
    copy took only readings that spell most shared clues alike, so a reading cut in half its clues was no join (telegraph-18448:
    14 of 28 clues cut, the copy whole)."""
    if words_of(a) == words_of(b):
        return True
    x, y = (re.findall(r"[a-z0-9]+", words_spaced(t)) for t in (a, b))
    if not x or not y:
        return False
    short, long_ = (x, y) if len(x) <= len(y) else (y, x)
    rest = iter(long_)
    return all(w in rest for w in short)


def words_spaced(text):
    """A clue's lower-case words, accents folded, marks as spaces."""
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", (text or "").lower()))


#: Words a clue needs before a second light holding them in order is that clue read twice.
READ_TWICE_WORDS = 4


def read_twice(puzzle):
    """[(entry id, entry id)] of the lights of one length and count whose clues are one clue's words, one with a word or more the other
    lacks (words_run): a clue laid on a second light, whose own clue is lost (independent-7472: 21 across held 6 down's "Rocket's hot
    air got in spirals"). Of 108,937 filed puzzles 47 hold such a pair, nearly all of them this fault (12-18). Equal words are
    fetch_puzzle.duplicated_clues' question; a pair that differs by a number only ("a posh carriage", "a posh 25 carriage") is the
    setter's. So is a pair both marked `printedRepeat` (read on each light twice, one a look at the page: "Mixed in 31 across",
    "Also mixed in 31 across"). Which light is wrong is not known here, so the page is held and no clue is blanked."""
    lights = [(entry_id(e), e.get("length"), (e.get("clue") or {}).get("enumeration"),
               re.findall(r"[a-z0-9]+", words_spaced((e.get("clue") or {}).get("text"))))
              for e in puzzle.get("entries") or () if isinstance(e.get("clue"), dict)]
    printed = {entry_id(e) for e in puzzle.get("entries") or ()
               if isinstance(e.get("clue"), dict) and e["clue"].get("printedRepeat")}
    out = []
    for i, (a, n, count, mine) in enumerate(lights):
        for b, m, count_, other in lights[i + 1:]:
            if {a, b} <= printed or (n, count) != (m, count_) or min(len(mine), len(other)) < READ_TWICE_WORDS:
                continue
            plain = [[w for w in t if not w.isdigit()] for t in (mine, other)]
            if plain[0] != plain[1] and words_run(" ".join(mine), " ".join(other)):
                out.append((a, b))
    return out


def holds_words(new, held, printed=()):
    """Whether the clue `new` holds every word of `held` in order but the words OCR made up in it (suspect): the clue it completes (one cut
    short) or mends (a word misread or split), no other. A clue a union replaces that loses words is two readers' shared slip."""
    odd = {tok.lower() for tok, _ in suspect(held, printed=printed)}
    mine = iter(re.findall(r"[a-z0-9]+", words_spaced(new)))
    return all(w in mine for w in re.findall(r"[a-z0-9]+", words_spaced(held)) if w not in odd)


def named_lights(old):
    """{light} of the file `old` a source_clue_wrong / setter_error row names: its words are a correction's, never a misread,
    so no reread or mend path may blank the clue or drop the annotation (mend_held, fetch_puzzle.mend_left_counts)."""
    from fetch_puzzle import SOURCE_CLUE_WRONG, load_source_table
    import source_rows
    source_rows.refresh_rows()
    errors = load_source_table("setter_error")
    keys = {entry_id(e): (old.get("id"), entry_id(e)) for e in old.get("entries") or ()}
    return {lid for lid, key in keys.items() if key in SOURCE_CLUE_WRONG or key in errors}


def collapse_held_spaces(old):
    """{light: its clue now} after cutting each run of spaces in `old`'s
    clue texts to one (enumeration.collapse_entry_spaces), in place."""
    return {entry_id(e): e["clue"]["text"] for e in old.get("entries") or ()
            if enumeration.collapse_entry_spaces(e)}


def spaces_collapsed(was, now):
    """Whether `now` is the held `was` with its runs of spaces cut to one
    and nothing else changed (enumeration.collapse_spaces)."""
    return bool(was and now and now != was and enumeration.collapse_spaces(was)[0] == now)


def lone_stops_dropped(was, now):
    """Whether `now` is `was` with one or more stops after a lone letter
    (ocr_clues.LONE_STOP) gone and nothing else changed: the vote's speck
    removal ("A. Frontier" to "A Frontier"), not a reader's marks."""
    lone = re.compile(ocr_clues.LONE_STOP)
    return lone.sub("", was) == lone.sub("", now) and len(lone.findall(was)) > len(lone.findall(now))


def mends(w, v, was):
    """Whether the held clue `was`'s token `w`, no word, reads `v` mended: a
    letter misread in a word ("Fudqe", "Aristic"), a figure misread digit
    for digit ("58" to "56"), a lone figure read for the letter it looks
    like ("3 state", not "£1"), or a speck glued to a word or figure
    ("2to", "E25"). A figure that loses or gains a digit ("1961" to "196")
    is no mend."""
    lw, lv = w.lower(), v.lower()
    if any(c.isdigit() for c in lw + lv):
        if lw.isdigit() and lv.isdigit():
            return len(lw) == len(lv) and ocr_clues.within_one(lw, lv)
        if lw.isdigit():
            return ocr_clues.digit_word(lw, lv) and not re.search(r"[£$€]\s*" + re.escape(w) + r"\b", was)
        return re.sub(r"\d", "", lw) == lv and ocr_clues.known(lv) or re.sub(r"\D", "", lw) == lv
    return not ocr_clues.known(lw) and ocr_clues.within_one(lw, lv) and ocr_clues.known(lv)


#: A figure with its ordinal ending ("1st", "22nd"): a word of the print, not a figure with a speck.
ORDINAL = re.compile(r"\d+(?:st|nd|rd|th)$", re.I)

#: Two or more single letters each followed by a dot: an abbreviation ("A.B.", "R.N.").
DOTTED_INITIALS = re.compile(r"(?<![A-Za-z])(?:[A-Za-z]\.){2,}")


def regressions(was, now, printed=()):
    """[(kind, held token, new token)] where the clue text `now` reads worse
    than the held `was`, a word the print gave and the reread loses:
    "edge", a held word (or ordinal, "1st") whose new token is the same cut
    at its start or end ("1st" to "st", "heart" to "hear", "highly" to
    "ighly"); "nonword", a held lexicon word that becomes a token the
    lexicon does not know ("Humpty" to "Humply", "to" to "0") while the
    words around it stand. A token `printed` (its asPrinted) keeps is the
    print's."""
    seen = " ".join(printed or ()).lower()
    old_t = [m.group() for m in CLUE_TOKEN.finditer(was or "")]
    new_t = [m.group() for m in CLUE_TOKEN.finditer(now or "")]
    # The letters of a dotted abbreviation ("A.B.", "R.N.") are no word cut at an edge: "and" to "A.B." (times-2396 24d).
    initials = {t.group() for run in DOTTED_INITIALS.finditer(now or "") for t in CLUE_TOKEN.finditer(run.group())}
    found = []
    for op, i1, i2, j1, j2 in SequenceMatcher(None, [w.lower() for w in old_t], [w.lower() for w in new_t],
                                              autojunk=False).get_opcodes():
        if op != "replace":
            continue
        gained = new_t[j1:j2]
        for k, a in enumerate(old_t[i1:i2]):
            la = a.lower()
            if not (ocr_clues.is_word(la) or ORDINAL.match(a)):
                continue
            # A word split in two ("bath-room", "be come") is not cut: its rest follows.
            # A word glued to its neighbour ("fora a" to "for a", "pre prehistoric" to "pre historic") is mended, not cut.
            after = old_t[i1 + k + 1].lower() if i1 + k + 1 < len(old_t) else None
            before = old_t[i1 + k - 1].lower() if i1 + k >= 1 else None
            hit = next((("edge", a, b) for b in gained if 0 < len(b) < len(a) and not (len(b) == 1 and b in initials)
                        and (la.startswith(b.lower()) or la.endswith(b.lower()))
                        and la[len(b):] != after and la[:len(la) - len(b)] != before
                        and not any(ocr_clues.within_one(la, (b + c).lower()) or ocr_clues.within_one(la, (c + b).lower())
                                    for c in gained if c is not b)), None)
            if hit is None and len(gained) == i2 - i1 == 1 and not ocr_clues.is_word(gained[k].lower()) \
                    and la not in gained[k].lower():  # "Windblow" to "Windblown", "ret" to "Surete" add letters
                hit = ("nonword", a, gained[k])
            if hit and not (seen and re.search(r"\b" + re.escape(hit[2].lower()) + r"\b", seen)):
                found.append(hit)
    return found


#: Below this likeness (clue_text.likeness) a reading of a held clue is another clue's words.
REWRITE_LIKENESS = 0.5


def words_dropped(was, now):
    """WORDS_KEPT: [the words (CLUE_TOKEN, lower-cased) of the held clue text `was` that the shorter reread `now` lacks]; [] where `now`
    is not the shorter. A word the reread spells a letter off (a word of 4 letters or more: "Frencb" read as "French") or sets
    in other spaces ("hydro gen" as "hydrogen") is a word it has, not one it dropped."""
    old = [m.group().lower() for m in CLUE_TOKEN.finditer(was or "")]
    new = [m.group().lower() for m in CLUE_TOKEN.finditer(now or "")]
    if not new or len(new) >= len(old):
        return []
    out = []
    for op, i1, i2, j1, j2 in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if op not in ("delete", "replace"):
            continue
        rest = old[i1:i2]
        for v in new[j1:j2]:  # a word the reread has: the held word a letter off, or the held words run together or apart
            for at in range(len(rest)):
                size = next((r for r in range(1, len(rest) - at + 1) if (rest[at] == v or len(rest[at]) > 3 and len(v) > 3 if r == 1 else True)
                             and ocr_clues.within_one("".join(rest[at:at + r]), v)), 0)
                if size:
                    del rest[at:at + size]
                    break
        out += rest
    return out


#: NEIGHBOUR_TAIL (mend_held and keep_held_clues, any paper): the fewest letters a stray last word has to be taken for the second
#: half of another clue's word, the fewest that word has before it, and the fewest letters of a whole held clue that is such a tail.
TAIL_WORD_LETTERS, TAIL_STEM_LETTERS, TAIL_CLUE_LETTERS = 4, 3, 8


def neighbour_tail(was, now, others):
    """NEIGHBOUR_TAIL: whether the held clue text `was` holds the end of another clue's line-broken word, which the reread `now` does
    not: `was` is all the tail of a clue of `others` (the reread's other clues' texts), opening inside one of its words ("tremely
    learned ?" of "... extremely learned?"), or `was` is `now` and one more word, the second half of one of their words ("a little less
    goats" beside "Provided by scapegoats", "in Hants monies" beside "Dramatic harmonies")."""
    old = [m.group().lower() for m in CLUE_TOKEN.finditer(was or "")]
    new = [m.group().lower() for m in CLUE_TOKEN.finditer(now or "")]
    if not old or not new:
        return False
    words = [[m.group().lower() for m in CLUE_TOKEN.finditer(t)] for t in others if t]
    whole = "".join(old)
    if len(whole) >= TAIL_CLUE_LETTERS and whole != "".join(new):
        for theirs in words:
            joined = "".join(theirs)
            starts = {sum(map(len, theirs[:k])) for k in range(len(theirs))}
            if joined.endswith(whole) and len(joined) > len(whole) and len(joined) - len(whole) not in starts:
                return True
    if len(old) != len(new) + 1 or old[:-1] != new or len(old[-1]) < TAIL_WORD_LETTERS:
        return False
    return any(w.endswith(old[-1]) and len(w) - len(old[-1]) >= TAIL_STEM_LETTERS for theirs in words for w in theirs)


def _printed_take(word, pool):
    """Whether `pool` (a list of squeezed words, changed in place) has `word` (CLUE_TOKEN, lower-cased) or, for a word of 4 letters or
    more, a spelling a letter off or the word run into its neighbour's front or end ("articleleft"): that one is taken out of it (the
    neighbour's letters stay)."""
    squeezed = _squeeze(word)
    for k, w in enumerate(pool):
        if w == squeezed or len(squeezed) > 3 and len(w) > 3 and ocr_clues.within_one(w, squeezed):
            del pool[k]
            return True
        if len(squeezed) > 3 and len(w) > len(squeezed) and (w.startswith(squeezed) or w.endswith(squeezed)):
            pool[k] = w[len(squeezed):] if w.startswith(squeezed) else w[:-len(squeezed)]
            return True
    return False


def words_printed(was, now, spans):
    """WORDS_KEPT: whether every reader of `spans` ([[squeezed words of the clue's own lines] a reader, or None where it holds no such
    lines], clue_spans') prints, in those lines, the words the shorter reread `now` dropped from the held `was` (words_dropped): two
    readers at least, each holding every dropped word in its span beside the words `now` keeps. Where a reader lacks the span, or
    prints no such word, the reread stands: it may be the clean one that left another clue's words out."""
    lost = words_dropped(was, now)
    if not lost or len(spans) < 2 or any(s is None for s in spans):
        return False
    for span in spans:
        pool = list(span)
        for m in CLUE_TOKEN.finditer(now or ""):
            _printed_take(m.group().lower(), pool)
        if not all(_printed_take(w, pool) for w in lost):
            return False
    return True


def rewritten(was, now):
    """Whether the reading `now` of the held clue `was` is other words
    altogether (clue_text.likeness under REWRITE_LIKENESS): a reread laid
    another clue's or the page's text on the light ("Bill's relations" to
    "Virtue"). Neither blank."""
    return bool((was or "").strip() and (now or "").strip()) and clue_text.likeness(was, now) < REWRITE_LIKENESS


def cut_short(was, now, others):
    """Whether the reading `now` is only some of the held clue `was`'s own words in their order, a column's heading among them or
    not, and the words it lacks stand in no clue of `others` (drops_orphans): that clue cut, however little is left of it, and
    not the other clue rewritten() takes it for ("Neigh?" of "Does it tell when to say "Neigh "?")."""
    old, new = ([m.group().lower() for m in CLUE_TOKEN.finditer(t or "")] for t in (was, now))
    ops = {op for op, *_ in lost_ops(old, new)}
    return "equal" in ops and ops <= {"equal", "delete"} and drops_orphans(was, now, others)


#: COLUMN_GLUE_DROPPED: a held clue that took a neighbouring column's lines in (times-2844, Gale Times 1939-04-01: 1a
#: "Messengers take a don't seem to get letter to Miss much fun out of Lamb's father in cards", the VLM's reading of
#: a double-width crop joining the rows of two columns) is taken back by the reread's clean clue when what the
#: reread lacks is a run of two or more of the held words that another clue of the file has, word for word, in a
#: row (18a "Messengers take a letter to Miss Lamb's father in Latin"), and what it gains is at most COLUMN_GLUE_GAIN
#: dictionary words. rewritten()'s likeness gate does not hold such a clue: the glue is much of its words.
COLUMN_GLUE_GAIN = 3


def glue_tokens(text):
    """The lower-cased CLUE_TOKENs of `text`, a clue number the reader glued to the word after it ("20if" for "20 If") read as
    that word: the neighbouring clue's line then matches the same words in the clue it is lifted from (GLUE_NUMBER_TOKEN)."""
    return [re.sub(r"^\d{1,2}(?!(?:st|nd|rd|th)\b)(?=[^\W\d_])", "", m.group().lower()) or m.group().lower() for m in CLUE_TOKEN.finditer(text or "")]


def glue_dropped(was, now, others, printed=()):
    """Whether the clue `now` is the held clue `was` with the lines of other clues taken out (COLUMN_GLUE_DROPPED):
    `others` are the file's other clues' texts; every run of held tokens `now` lacks lies in one of them in a row
    (or is a fragment, a non-word, that a gained word completes), one such run being two tokens or more; `now` is
    clean (not suspect, bled, stray, nor a punctuation fault)."""
    import difflib
    if not (was or "").strip() or not (now or "").strip() or now == was:
        return False
    if ocr_clues.suspect(now, printed=printed) or ocr_clues.bled(now, printed) or ocr_clues.stray(now) \
            or punctuation.faults(now):
        return False
    old, new = glue_tokens(was), glue_tokens(now)
    rows = [glue_tokens(t) for t in others]

    def inside(run):
        return any(r[k:k + len(run)] == run for r in rows for k in range(len(r) - len(run) + 1))
    gained, long_run = 0, False
    for op, i0, i1, j0, j1 in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        gone, came = old[i0:i1], new[j0:j1]
        gained += len(came)
        # A word cut at a line's end with the neighbour's line inside it ("sub the pace (two words) division" for
        # "subdivision", times-1756): the run between its two halves is the glue.
        if len(came) == 1 and len(gone) > 3 and gone[0] + gone[-1] == came[0]:
            gone = gone[1:-1]
        # A fragment a gained word completes ("frater" for "fraternize"), or a run the file's other clues have.
        if gone and not inside(gone) and not (came and all(any(c.startswith(g) or c.endswith(g) for c in came) for g in gone)):
            return False
        # What a clean clue gains is words: "frena" for "from a", "42" for a held word are a worse reading (12-04 sample).
        if came and not all(ocr_clues.is_word(c) for c in came):
            return False
        # A clue's last words ("in tins", "three words") that another clue has too are its own: glue sits inside a line.
        if i1 == len(old) and len(gone) <= 2 and j1 == len(new) and not came:
            return False
        # Two words or more in a row: a lone word another clue has too ("5down", "hidden", "recipe") is the clue's own.
        long_run = long_run or inside(gone) and len(gone) >= 2
    return long_run and gained <= COLUMN_GLUE_GAIN


def end_completed(was, now, printed=()):
    """Whether the clue `now` is the held clue `was` with its last word, cut at a line's end, whole ("A terrific come" to
    "A terrific comedown", "They're so crush" to "They're so crushing"): every word before it the same, the last a
    dictionary word the held one starts, `now` clean. tail_restored() asks a lost word besides, since a held word can be
    a word itself; the caller asks a file known to be cut (COLUMN_GLUE_FILE) instead."""
    if not (was or "").strip() or not (now or "").strip() or ocr_clues.suspect(now, printed=printed) \
            or ocr_clues.bled(now, printed) or ocr_clues.stray(now) or punctuation.faults(now):
        return False
    old = [m.group().lower() for m in CLUE_TOKEN.finditer(was)]
    new = [m.group().lower() for m in CLUE_TOKEN.finditer(now)]
    return len(old) == len(new) > 1 and old[:-1] == new[:-1] and old[-1] != new[-1] \
        and new[-1].startswith(old[-1]) and ocr_clues.is_word(new[-1])


#: A clue ending on one of these words is cut short (796 8d "Finished about": its "13" lost): a word that needs another after it.
DANGLING_END = re.compile(r"\b(?:a|an|the|of|to|in|on|at|by|for|from|with|and|or|but|as|is|are|that|which|who|when|if|than|into|"
                          r"about|over|under|up|out|off|down|across|between|against|after|before|through|upon|see|one)$", re.I)

#: POINTER_CLUE: a whole clue that sends the solver to another light ("See 17 Across"): its last word is no cut end.
POINTER_CLUE = re.compile(r"\W*see\s+\d{1,2}\s*(?:across|down)\W*", re.I)

#: What the print sets after a clue's words: its count, "(two words)", "(anag.)", "(hyphen)". Many clues of a list have the same
#: one, so it is no neighbour's line.
CLUE_NOTE = re.compile(r"\(\s*(?:\d{1,2}(?:\s*[,-]\s*\d{1,2})*|(?:two|three|four|five|six|seven|eight)\s+words|anag(?:ram|\.)?|"
                       r"hyphen(?:ed|ated)?)\s*\)", re.I)
#: A bracketed note with other words read into it ("(anag wick suit three.)"): the print sets only the note there.
BROKEN_NOTE = re.compile(r"\(\s*(?:anag(?:ram)?|hyphen(?:ed|ated)?)\b[^()]*\)", re.I)
#: Function words DANGLING_END does not list, since a clue may end on one ("What one goes without").
FUNCTION_WORDS = {"without", "within", "among", "behind", "beyond", "beside", "beneath", "below", "above", "until", "since", "while"}


def function_word(w):
    """Whether the word `w` sits in any clue: DANGLING_END's, _REFERS' or FUNCTION_WORDS'."""
    return bool(w.lower() in FUNCTION_WORDS or DANGLING_END.match(w) or _REFERS.search(w))


def gains_neighbour(was, now, others):
    """Whether the reread `now` holds words of another of its clues (`others`) that the held `was` lacks: the reread joined the columns,
    so it is no better than the held clue ("H and Y twice (two words)" to "H and Y twice writings (6)", 9 across's last line:
    times-2736, 12-05)."""
    toks = lambda t: [m.group().lower() for m in CLUE_TOKEN.finditer(t or "")]
    old, new = toks(CLUE_NOTE.sub(" ", was or "")), toks(CLUE_NOTE.sub(" ", now or ""))
    pool = [toks(t) for t in others.values()]
    # OWNED_GAIN: a gained run is a neighbour's when ONE other clue has it: a word that stands in several clues ("this", the "anag" of a
    # note read without its brackets) is no clue's own, and the reread that gained it joined no column (times-940's 18 down, "to" and "this").
    return any(op in ("insert", "replace") and not all(map(function_word, new[j0:j1]))
               and sum(1 for t in pool if token_run(new[j0:j1], t)) == 1
               for op, _, _, j0, j1 in SequenceMatcher(None, old, new, autojunk=False).get_opcodes())


def cut_fragments(runs, texts):
    """The words of the deleted `runs` (lists of lower-case tokens, each a run of words the reread leaves out of a held clue) that
    are a cut word's fragment placed in another clue of `texts` (CUT_FRAGMENT): a run whose first word ends a longer word of
    another clue, the run's other words following that word there ("gests conviction" of 7 down's held text, 1 down's "it
    suggests conviction": its line ended "sug-"), or whose last word starts a longer word those words precede there. A
    fragment alone, with no word of its run beside it, places nothing: a short word ends many others. The two halves of
    a word that HALVES_DROPPED places together need no run, they are the whole word's."""
    toks = lambda t: [m.group().lower() for m in CLUE_TOKEN.finditer(BROKEN_NOTE.sub(" ", CLUE_NOTE.sub(" ", t or "")))]
    lists = [toks(t) for t in texts]
    out = set()
    for run in runs:
        if len(run) < 2:
            continue
        for t in lists:
            for i, w in enumerate(t):
                if w != run[0] and w.endswith(run[0]) and t[i + 1:i + len(run)] == run[1:] \
                        or w != run[-1] and w.startswith(run[-1]) and i >= len(run) - 1 and t[i - len(run) + 1:i] == run[:-1]:
                    out.update(run)
    return out


def lost_ops(old, new):
    """The word diff of the held tokens `old` and the reread's `new` (SequenceMatcher opcodes), where held words that gave way to
    fewer words, all of them a column's heading (scan_queue.HEADING_RUN), are a deletion: the heading mends nothing (times-3916
    12a "Does it tell when to say "Neigh "?" read as "Down Neigh?"). The same letters in other spaces ("dow n") are no loss."""
    from scan_queue import HEADING_RUN
    return [("delete" if op == "replace" and j1 - j0 < i1 - i0 and HEADING_RUN.fullmatch(" ".join(new[j0:j1]))
             and "".join(old[i0:i1]) != "".join(new[j0:j1]) else op, i0, i1, j0, j1)
            for op, i0, i1, j0, j1 in SequenceMatcher(None, old, new, autojunk=False).get_opcodes()]


def drops_orphans(was, now, others):
    """Whether the reread `now` deletes words of the held `was` that stand in no other clue of the reread (`others`, {light: text}):
    a word that moved to its own clue is a neighbour's, one that stands nowhere is lost. A column mix that two held clues share (the
    run "want to get game crest?" held by 18 down and by 21 down, times-1162) is dropped from both by each taking the other as its
    owner, and a clue read short is no better than the held one ("A great help if you", telegraph-2197's "In two ways this",
    times-1752's "Saintly": 12-05). Only a deletion counts (lost_ops): a replaced word is a misreading mended, and the clue's own words and
    its notes ("(anag.)", also one a neighbour's words were read into) are left out of the comparison."""
    toks = lambda t: [m.group().lower() for m in CLUE_TOKEN.finditer(BROKEN_NOTE.sub(" ", CLUE_NOTE.sub(" ", t or "")))]
    old, new = toks(was), toks(now)
    kept = set(new).union(*[content_words(t) for t in others.values()])
    ops = lost_ops(old, new)
    # HALVES_DROPPED: the two halves of a word another clue holds whole ("war-" / "ren" and its "warren") are not lost.
    words = {w for t in others.values() for w in toks(t)}
    gone = [w for op, i0, i1, _, _ in ops if op == "delete" for w in old[i0:i1]]
    kept |= {x for a, b in zip(gone, gone[1:]) if a + b in words for x in (a, b)}
    kept |= cut_fragments([old[i0:i1] for op, i0, i1, _, _ in ops if op == "delete"], others.values())
    return any(op == "delete" and any(w not in kept for w in content_words(" ".join(old[i0:i1])))
               for op, i0, i1, _, _ in ops)


def stub_of(held, region):
    """The words of `region` (reread tokens) that complete the held token `held` as a cut word's stub, or None: `held` is made of whole
    words of `region`, in order, and at least one piece that is the start ("per" of "perhaps") or the end ("merce" of "commerce",
    "ner" of "corner") of a longer dictionary word, the words between the pieces the reread's own ("in", "poets", "corner" for
    "inner"). Whole words only is a word the reread broke in two ("fashion-" "able"), not a stub."""
    def go(rest, k, partial, used):
        if not rest:
            return used if partial else None
        for m in range(k, len(region)):
            w = region[m]
            if w == rest[:len(w)] and w != rest:
                found = go(rest[len(w):], m + 1, partial, used + [w])
                if found is not None:
                    return found
            if len(w) > len(rest) and ocr_clues.is_word(w) and (w.startswith(rest) or w.endswith(rest)):
                return used + [w]
        return None
    return go(held, 0, False, [])


def own_words(words, names=()):
    """Whether every one of `words` (a reread's gained tokens, in order) is a word a clue holds: a dictionary word, "a" or "i", or a
    number standing after a gained word in the same run ("sort of 26"), or a name (`names`: a word the reread sets with a capital and
    lower-case letters after it, three letters or more: "Wilson", "Shavian"), never a stray letter or figure, a joined line or a speck."""
    for n, w in enumerate(words):
        if w.isdigit():
            if n == 0 or words[n - 1].isdigit() or not ocr_clues.is_word(words[n - 1]):
                return False
        elif not (ocr_clues.is_word(w) or w in ("a", "i") or w in names) or len(w) == 1 and w not in ("a", "i"):
            return False
    return True


def fuller_reading(was, now, others, printed=()):
    """Whether the reread clue `now` is the held clue `was` read fuller (FULLER_READING): every held word stands in `now`, in order, and
    what `now` has besides is no other clue's. A held word `now` lacks is not lost when it is the stub of a longer form at that place
    (stub_of: "per" in "perhaps, who offered", "inner" in "in Poets' Corner", "merce" in "French commerce"). The words `now` adds are
    its own words (own_words) and no run of them is a run of another clue of `others` ({light: text}, the file's other clues, held and
    reread) laid in this one; a gained content word that no other clue has settles it; two or more, all of them another clue's, are a neighbour's.
    `now` is clean (not suspect, bled, stray, nor a punctuation fault)."""
    if not (was or "").strip() or not (now or "").strip() or now == was or ocr_clues.suspect(now, printed=printed) \
            or ocr_clues.bled(now, printed) or ocr_clues.stray(now) or punctuation.faults(now) or furniture_gained(was, now):
        return False
    a = [m.group().lower() for m in CLUE_TOKEN.finditer(BROKEN_NOTE.sub(" ", CLUE_NOTE.sub(" ", was)))]
    b = [m.group().lower() for m in CLUE_TOKEN.finditer(BROKEN_NOTE.sub(" ", CLUE_NOTE.sub(" ", now)))]
    capped = [m.group() for m in CLUE_TOKEN.finditer(BROKEN_NOTE.sub(" ", CLUE_NOTE.sub(" ", now)))]
    names = {m.group().lower() for m in CLUE_TOKEN.finditer(now) if len(m.group()) >= 3 and m.group()[:1].isupper() and m.group()[1:].islower()}
    gained, changed = [], False
    for op, i0, i1, j0, j1 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        changed = True
        region = b[j0:j1]
        if j0 == 0 and region and clue_text.heading_of(region[0].upper()):
            return False  # a list's heading ("DOWN") ahead of the clue is the page's furniture
        if op == "delete":
            return False
        if j0 == 0 and j1 < len(b) and capped[j1][:1].isupper() and capped[j1] != "I" and op == "insert" and len(region[0]) <= 3:
            return False  # STRAY_BEFORE_CAPITAL: words put ahead of a capitalised first word ("IS What organised") are the column's, not the clue's
        if op == "insert" and j1 < len(b) and len(region[-1]) > 1 and b[j1] != region[-1] and b[j1].startswith(region[-1]):
            return False  # STUB_BESIDE_WORD: the line-end half of a word laid in beside the word whole ("wan wandering", "In- inflame") is a stray
        if op == "insert" and j0 == len(a) and now.startswith(was.rstrip()) and re.search(r"(?:[.?!]|\(anag\.?\))[\s\"')]*$", was):
            return False  # TAIL_AFTER_END: words after a clue already ended (". ? !", "(anag.)") are the next line's, not a longer clue
        if op == "insert" and (j0 > 0 and region[0].startswith(b[j0 - 1]) or j1 < len(b) and region[-1] == b[j1]):
            return False  # DOUBLED_WORD: a word laid in beside the same word, or one it begins ("the the", "a aa"), is a line read twice
        if op == "insert" and j0 > 0 and any(len(w) > 1 and w[:1].isupper() for w in capped[j0:j1]):
            return False  # a capitalised word laid in mid-clue is the neighbouring column's line start ("kind Peel of rubber"), as ft_cut_restored holds
        if op == "replace":
            used = []
            for at, h in enumerate(a[i0:i1], i0):
                done = stub_of(h, region)
                # one reread word completing two held words ("a" "wait" read "await") is a joined line, not a stub
                if done is None or any(w in used for w in done):
                    return False
                rest = h[len("".join(done[:-1])):]
                if at and ocr_clues.is_word(rest) and len(done[-1]) == len(rest) + 1 and done[-1].endswith(rest) and a[at - 1][-1:] == done[-1][0]:
                    return False  # STUB_IS_WORD: a held word the reread lengthens by the last letter of the word before it ("Fancies" "one" "sone") was a word, not a stub
                used.extend(done)
            region = [w for w in region if w not in used]
        if not own_words(region, names):
            return False
        gained.extend(region)
    if not changed:
        return False
    # A word the reread broke in two ("sug" "gests") is the reader's slip, not the fuller clue: joined, a fragment and the word after it
    # make a word. A figure it gained stands at the clue's end or before "across"/"down" ("sort of 26", "7 across"), else it is a clue's
    # number opening another line ("A picturesque 29 corps").
    if any(not ocr_clues.is_word(x) and ocr_clues.is_word(x + y) for x, y in zip(b, b[1:])):
        return False
    if any(w in ("across", "down") and w not in a[:2] for w in b[:2]):
        return False  # a list's heading ahead of the clue ("And across Dramatic ...") is the page's furniture
    if any(w.isdigit() and w not in a and k + 1 < len(b) and b[k + 1] not in ("across", "down") for k, w in enumerate(b)):
        return False
    pool = {w for t in others.values() for w in CLUE_TOKEN.findall((t or "").lower())}
    new = content_words(" ".join(gained))
    # A run of gained words that is a run of another clue, word for word, is that clue's line.
    for n in range(2, len(gained) + 1):
        for k in range(len(gained) - n + 1):
            run = gained[k:k + n]
            if content_words(" ".join(run)) and any(" ".join(run) in " ".join(m.group().lower() for m in CLUE_TOKEN.finditer(t or ""))
                                                     for t in others.values()):
                return False
    # One gained word another clue has too ("poets", "sea") is chance; two or more, every one of them another clue's, are its words.
    return len(new) < 2 or not new <= pool


def foreign_count(text, cells):
    """Whether the clue `text` ends on a printed count that does not fill its `cells`: another clue's line end."""
    m = re.search(r"\((\d{1,2}(?:\s*[,-]\s*\d{1,2})*)\)\W*$", text or "")
    return bool(m and cells and sum(int(n) for n in re.findall(r"\d+", m[1])) != cells)


def reread_clean(text, enum, cells, others, printed=(), paired=True):
    """Whether the reread clue `text` passes what the write gate asks of a new clue: ocr_clues.unfit (bleeding, a count that
    fills `cells`, words no lexicon knows, a stray letter), punctuation.faults, not one of `others`' ({light: text}) mixed
    clues (interleaved_clues), its brackets and double quotes paired (unless `paired` is off: a held clue's one stray quote or
    bracket is a mark the reader left, no sign of a cut end), and not ending on a dash, comma or open bracket."""
    if not (text or "").strip() or unfit_held(text, enum, cells, printed) or punctuation.faults(text) or foreign_count(text, cells) \
            or interleaved_clues({**others, "": text}).get("") or DANGLING_END.search(text.rstrip(" .?!")) and not POINTER_CLUE.fullmatch(text) \
            or any(" ".join(t.lower().split()) == " ".join(text.lower().split()) for t in others.values()):
        return False
    return (not paired or text.count("(") == text.count(")") and len(re.findall(r"[\"\u201c\u201d]", text)) % 2 == 0) \
        and not re.search(r"[-\u2010-\u2014,;:(\[]\s*$", text)


def token_run(ws, tokens):
    """Whether the words `ws` stand together, in order and whole, in the list `tokens`."""
    return any(tokens[k:k + len(ws)] == ws for k in range(len(tokens) - len(ws) + 1))


def inside_replaced(ws, came, pool, letters, plain):
    """Whether the held words `ws` that the reread's `came` replaces hold a run of words (glued_run's test: part of another
    clue's letters, a word that is no function word) whose removal leaves words that are the reread's, as clue_text.likeness
    counts (REWRITE_LIKENESS): a neighbour's words set in the middle of a clue's own, whose last line the held read garbled
    too ("transfer for the barrister nation" for "transformation": the "for the barrister" is 26 across's)."""
    for a in range(len(ws)):
        for b in range(a + 1, len(ws) + 1):
            rest = ws[:a] + ws[b:]
            if not rest or not any(plain(w) for w in ws[a:b]):
                continue
            part = letters(ws[a:b])
            if any(part in p for p in pool) and clue_text.likeness(" ".join(rest), " ".join(came)) >= REWRITE_LIKENESS \
                    and letters(rest) != letters(ws):
                return True
    return False


def covered_by_pieces(ws, pool, letters, plain):
    """Whether the words `ws` split into two pieces or more, each one's letters (`letters`) part of a string of `pool`
    and holding a word `plain` accepts, one piece being two words or more (glued_run)."""
    n = len(ws)
    ok = lambda i, j: any(plain(w) for w in ws[i:j]) and any(letters(ws[i:j]) in p for p in pool)
    # reach[j]: the longest piece of a cover of ws[:j] (0 when none)
    reach = [None] * (n + 1)
    reach[0] = 0
    for j in range(1, n + 1):
        for i in range(j):
            if reach[i] is not None and ok(i, j):
                reach[j] = max(reach[j] or 0, reach[i], j - i)
    return reach[n] is not None and reach[n] >= 2 and not ok(0, n)


def content_words(text):
    """The dictionary words of `text` that are no function word (DANGLING_END's, _REFERS'), lower-cased."""
    return {m.group().lower() for m in CLUE_TOKEN.finditer(text or "")
            if ocr_clues.is_word(m.group().lower()) and not function_word(m.group())}


def fragment_ends(old, now):
    """{light} of the held file `old` whose clue is the reread's `now` ({light: clue}) but for its last word, which the held read
    cut short or garbled to a fragment no word list knows ("Chinaman's rc" for "reward", "no ous" for "doubt": the hyphenated
    line's first half, a letter misread): the reread's last word is longer and a word, the held one is no word (ocr_clues.is_word)
    or one no clue of the corpus uses, and the reread clue passes reread_clean. Not a clue with an annotation nor one a
    source_clue_wrong / setter_error row names. Any paper."""
    from fetch_puzzle import SOURCE_CLUE_WRONG, load_source_table
    rows = set(SOURCE_CLUE_WRONG) | set(load_source_table("setter_error"))
    entries = {entry_id(e): e for e in old.get("entries") or ()}
    uni = ocr_clues.clue_lm()[0]
    toks = lambda t: [m.group().lower() for m in CLUE_TOKEN.finditer(t or "")]
    out = set()
    for lid, e in entries.items():
        was, c = (e.get("clue") or {}).get("text") or "", now.get(lid)
        if c is None or c["text"] == was or e.get("annotation") or (old.get("id"), lid) in rows:
            continue
        a, b = toks(was), toks(c["text"])
        if not (len(a) == len(b) > 1 and a[:-1] == b[:-1] and len(b[-1]) > len(a[-1]) and ocr_clues.is_word(b[-1])
                and not (ocr_clues.is_word(a[-1]) and uni.get(a[-1], 0))):
            continue
        cells = sum((entries.get(g) or {}).get("length") or 0 for g in (e.get("group") or [lid]) if g in entries) or e.get("length")
        others = {k: x["text"] for k, x in now.items() if k != lid}
        if reread_clean(c["text"], c.get("enumeration"), cells, others, c.get("asPrinted") or ()):
            out.add(lid)
    return out


def borrowed_run(was, now, others):
    """Whether every content word the reread `now` deletes from the held clue `was` stands in a run of words `was` shares with another
    HELD clue of `others` ({light: text}) (BORROWED_RUN): two content words in a row, or three words one of them a content word (a pair
    such as "the garden" two clues have by chance), held by both clues
    ("by the shorter promontory" of times-1107's 17 and 20 down, "Second naked performance coat required" of independent-8119's 20 and
    21 down). The held file itself then prints one clue's line twice, whatever the reread says, so the words were a neighbour's laid
    in this clue; a word that merely occurs in another clue is no such run. Another clue that holds all of `was` is the one with the
    neighbour laid in it, not `was` (independent-8119's 21 down, whole in 20 down): it lends `was` nothing. The half of a word cut at a line end goes with its run
    (cut_fragments)."""
    toks = lambda t: [m.group().lower() for m in CLUE_TOKEN.finditer(BROKEN_NOTE.sub(" ", CLUE_NOTE.sub(" ", t or "")))]
    old = toks(was)
    shared = set()  # places in `old`
    for t in others.values():
        if token_run(old, toks(t)):
            continue
        for i, _, n in SequenceMatcher(None, old, toks(t), autojunk=False).get_matching_blocks():
            told = len(content_words(" ".join(old[i:i + n])))
            if told >= 2 or told and n >= 3:
                shared.update(range(i, i + n))
    gone = [(i0, i1) for op, i0, i1, _, _ in SequenceMatcher(None, old, toks(now), autojunk=False).get_opcodes() if op == "delete"]
    halves = cut_fragments([old[i0:i1] for i0, i1 in gone], others.values())
    lost = [k for i0, i1 in gone for k in range(i0, i1) if content_words(old[k])]
    return any(k in shared for k in lost) and all(k in shared or old[k] in halves for k in lost)


def neighbour_words_dropped(old, now):
    """[lights] of the held file `old` whose clue the reread's `now` (a reading, or {light: clue}) replaces because the held
    clue is the reread's with words added that stand in another clue of the file (NEIGHBOUR_WORDS): the reread clue passes
    reread_clean and its words are the held clue's with some taken out (nothing gained, nothing reordered), every content word taken out
    stands in another clue of the held file or of the reread (and there is one: a function word, a figure or a fragment goes with its run). The
    held words were then the print's other columns' lines laid in this clue, which the reread, with the columns apart, lacks. A
    reread that loses words no other clue has (a clue read short) is no evidence and leaves the held clue, as one whose count it
    lost, one with an annotation (written against the held words), unless the words taken out are a run it shares with another held
    clue (borrowed_run: the annotation was written against a neighbour's words), or one a source_clue_wrong / setter_error row names."""
    from fetch_puzzle import SOURCE_CLUE_WRONG, load_source_table
    rows = set(SOURCE_CLUE_WRONG) | set(load_source_table("setter_error"))
    if "entries" in now:
        now = {entry_id(e): e["clue"] for e in now.get("entries") or () if isinstance(e.get("clue"), dict) and e["clue"].get("text")}
    entries = {entry_id(e): e for e in old.get("entries") or ()}
    toks = lambda t: [m.group().lower() for m in CLUE_TOKEN.finditer(t or "")]
    texts = {k: c["text"] for k, c in now.items()}
    held_texts = {k: (e.get("clue") or {}).get("text") or "" for k, e in entries.items()}
    out = set()
    # The clue with the most words taken out is decided first: the words of its held text, once it is replaced, stand in the file no
    # more, so a neighbour's lost word cannot be placed in it (times-940: 8 down's "dogs are in the war- ... ren already hidden" are
    # 2 down's, whose reread lost the "hidden" 8 down's held text still has; 2 down keeps its own).
    removed = lambda k: len(toks(held_texts[k])) - len(toks(now[k]["text"])) if k in now else 0
    for lid, e in sorted(entries.items(), key=lambda it: (-removed(it[0]), it[0])):
        was, c = held_texts[lid], now.get(lid)
        if c is None or not was or c["text"] == was or (old.get("id"), lid) in rows:
            continue
        if e.get("annotation") and not borrowed_run(was, c["text"], {k: t for k, t in held_texts.items() if k != lid}):
            continue
        if (e.get("clue") or {}).get("enumeration") and not c.get("enumeration"):
            continue
        a, b = toks(was), toks(c["text"])
        if not b or len(b) >= len(a):
            continue
        gone, runs, ok = [], [], True
        for op, i0, i1, j0, j1 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if op == "delete":
                gone.extend(a[i0:i1])
                runs.append(a[i0:i1])
            elif op != "equal":
                ok = False
                break
        if not ok or not gone:
            continue
        # STANDS_IN_FILE: a word stands in another clue of the file when the held or the reread text of that light has it (a reread
        # that read the other clue short has not lost the word out of the file: the held clue still holds it).
        pool = {w for src in ({k: t for k, t in held_texts.items() if k not in out}, texts) for k, t in src.items() if k != lid
                for w in toks(t)}
        # HALVES_DROPPED: the two halves of a word another clue holds whole ("war-" ending one print line, "ren" opening the next:
        # the other clue's "warren") are taken out together, each on the other's word.
        halves = {x for a, b in zip(gone, gone[1:]) if a + b in pool for x in (a, b)}
        # CUT_FRAGMENT: a run that begins with the end of a word another clue holds ("gests conviction", "suggests conviction").
        halves |= cut_fragments(runs, [t for k, t in {**{k: t for k, t in held_texts.items() if k not in out}, **texts}.items() if k != lid])
        # A function word, a figure or a fragment no word list knows goes with its run; each content word has to stand in another clue.
        lost = content_words(" ".join(g for g in gone if g not in halves))
        if not (lost or halves) or not lost <= pool:
            continue
        cells = sum((entries.get(g) or {}).get("length") or 0 for g in (e.get("group") or [lid]) if g in entries) or e.get("length")
        others = {k: t for k, t in texts.items() if k != lid}
        if reread_clean(c["text"], c.get("enumeration"), cells, others, c.get("asPrinted") or ()):
            out.add(lid)
    return out


def trimmed_lights(old, puzzle, replaced=None):
    """{light: text} of the held file `old`'s clues that the reread `puzzle` has only the neighbour's words out of (TRIMMED_HELD):
    the held clue with each run of words the reread lays in ANOTHER clue of its own taken out, and the words that stand in no
    clue of the reread left in. neighbour_words_dropped takes the reread's clue whole when every deleted word is placed, and
    mend_lights leaves the held clue whole when one is lost (drops_orphans), so a spliced clue the reread also read short stayed
    spliced (times-940's 5d "China town, to find bred in the", whose reread "China town." lost nothing 17d's own words do not hold,
    and 8d "City famed for its dogs are in the war-good temper, ren already hidden"). A run is placed when it holds a content
    word and every content word of it (or the two halves of a word at a line end) stands in another clue of the reread; a run holding a
    word no other clue has is the clue's own and stays. Nothing gained, nothing reordered in the reread, or the held clue is left."""
    from fetch_puzzle import SOURCE_CLUE_WRONG, load_source_table
    rows = set(SOURCE_CLUE_WRONG) | set(load_source_table("setter_error"))
    now = {entry_id(e): e["clue"] for e in puzzle.get("entries") or () if isinstance(e.get("clue"), dict) and e["clue"].get("text")}
    # `replaced`: the clues the reread takes whole (mend_lights'), whose held words stand in the file no more; by default the
    # neighbour_words_dropped ones.
    replaced = neighbour_words_dropped(old, puzzle) if replaced is None else replaced
    out = {}
    for e in old.get("entries") or ():
        lid, was = entry_id(e), (e.get("clue") or {}).get("text") or ""
        c = now.get(lid)
        if c is None or not was or c["text"] == was or e.get("annotation") or (old.get("id"), lid) in rows \
                or (e.get("clue") or {}).get("enumeration") != c.get("enumeration"):
            continue
        spans = [(m.start(), m.end(), m.group().lower()) for m in CLUE_TOKEN.finditer(was)]
        a, b = [t for _, _, t in spans], [m.group().lower() for m in CLUE_TOKEN.finditer(c["text"])]
        ops = SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
        if not b or any(op not in ("equal", "delete") for op, *_ in ops):
            continue
        others = {k: t["text"] for k, t in now.items() if k != lid}
        # STANDS_IN_FILE: the held words of the other lights too (neighbour_words_dropped's pool).
        held_others = [(f.get("clue") or {}).get("text") or "" for f in old.get("entries") or ()
                       if entry_id(f) != lid and entry_id(f) not in replaced]
        pool = {w for t in [*others.values(), *held_others] for w in CLUE_TOKEN.findall(t.lower())}
        gone = [w for op, i0, i1, _, _ in ops if op == "delete" for w in a[i0:i1]]
        halves = {x for u, v in zip(gone, gone[1:]) if u + v in pool for x in (u, v)}
        # Each deleted run is cut into the stretches between its own words (a content word no other clue has: "for its" of
        # "for its dogs are in the war-"); a stretch holding a word another clue has goes, its function words with it.
        cut = []
        for op, i0, i1, _, _ in ops:
            if op != "delete":
                continue
            start, placed = i0, False
            for k in range(i0, i1 + 1):
                own = k < i1 and a[k] not in halves and a[k] in content_words(a[k]) and a[k] not in pool
                if k == i1 or own:
                    if placed:
                        cut.append((start, k))
                    start, placed = k + 1, False
                elif a[k] in halves or a[k] in content_words(a[k]):
                    placed = True
        if not cut:
            continue
        text, last = [], 0
        for i0, i1 in cut:
            text.append(was[last:spans[i0][0]])
            last = spans[i1 - 1][1]
            if was[last:last + 1] == "-":
                last += 1  # the hyphen a line end left on the half
        text.append(was[last:])
        text = re.sub(r"\s+", " ", "".join(text))
        text = re.sub(r"\s+([,.;:?!])", r"\1", text)
        text = re.sub(r"[,;:]\s*([.?!])", r"\1", text)
        text = text.strip(" ,;")
        if text and text[-1] not in ".?!" and c["text"].rstrip()[-1:] in (".", "?", "!"):
            text += c["text"].rstrip()[-1]
        if text and text != was and CLUE_TOKEN.search(text):
            out[lid] = text
    return out


#: CROSS_LEVEL: set by decide() / guard_held() to the reading's verdict["crossLevel"] ({light: [line words]}, level_lines).
CROSS_LEVEL = contextvars.ContextVar("CROSS_LEVEL", default=None)


def spans_level(a0, a1, b0, b1):
    """Whether two vertical spans of line boxes overlap as lines of one row: the middle of either lies inside the other."""
    return b0 <= (a0 + a1) / 2 <= b1 or a0 <= (b0 + b1) / 2 <= a1


def line_words(text):
    """The words of a column line `text` with its number and count off, lower-cased, as one string: "23 Fashion of woe" and
    "trouble (7)." give "fashion of woe" and "trouble"."""
    text = re.sub(r"\s*\([^()]*\)\W*$", "", re.sub(r"^[\W\d]+", "", text or ""))
    return " ".join(m.group().lower() for m in CLUE_TOKEN.finditer(text))


def own_lines(text, col):
    """The lines of the column `col` (columns()' (y0, y1, x0, x1, text) rows) whose letters, number and count off (line_words),
    are part of the clue `text`'s letters: the clue's own lines in that column (three letters or more). A line that is a
    column's heading is no clue's own, though a clue read with it run in holds its letters: taken for one, "DOWN" in the next
    column made the clue's true first line, level with it, another column's (times-3916 12a)."""
    key = lambda t: re.sub(r"[\W_]+", "", (t or "").lower())
    whole = key(text)
    return [ln for ln in col if len(key(line_words(ln[4]))) >= 3 and key(line_words(ln[4])) in whole
            and not clue_text.HEADING_LINE.match(ln[4])]


def level_lines(cols, laid):
    """{light: [line words]}: for each clue of `laid` ({light: (text, ...)}), the whole lines (line_words) of the other clue
    columns that stand level (spans_level) with one of the clue's own lines (own_lines), from each reader's `cols`
    ({reader: columns()}). The page's measured evidence for a neighbouring column's line that a held clue holds whole."""
    out = {}
    for columns_ in cols.values():
        for lid, laid_ in laid.items():
            text = laid_[0] if laid_ else None
            if not (text or "").strip():
                continue
            for side, col in enumerate(columns_):
                mine = own_lines(text, col) if col else []
                for other, col2 in enumerate(columns_):
                    for ln in col2 if mine and other != side else ():
                        if line_words(ln[4]) and any(spans_level(ln[0], ln[1], m[0], m[1]) for m in mine):
                            out.setdefault(lid, set()).add(line_words(ln[4]))
    return {lid: sorted(ws) for lid, ws in out.items()}


def stray_only(was, now, level):
    """Whether the held clue text `was` differs from the reread's `now` only by stretches of the held clue that are each the
    whole words of one line in `level` (a set of line_words strings), where the reread has words of its own or the held clue
    ends (its count aside): a clue that merely loses a word from its middle is no evidence."""
    import difflib
    toks = lambda t: [m.group().lower() for m in CLUE_TOKEN.finditer(t or "")]
    old, new = toks(was), toks(now)
    ops = [o for o in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes() if o[0] != "equal"]
    return bool(ops) and all(i1 > i0 and " ".join(old[i0:i1]) in level
                             and (j1 > j0 or all(w.isdigit() for w in old[i1:])) for _, i0, i1, j0, j1 in ops)


def crossed_replaced(old, now, level=None):
    """{lights} of the held file `old` whose clue holds a whole line of another column, the reread's `now` ({light: clue})
    clean of it: the held and the reread text differ only by stretches that are each the words of one line `level` ({light:
    [line words]}, the read's level_lines, else CROSS_LEVEL) puts in another column level with the clue's own lines (times-2381
    17d: "(two trouble)", "trouble (7)" the last line of 23a, for "(two words)"), the reread having words of its own there or
    the held clue ending there (stray_only). The reread clue passes reread_clean; not a clue a source_clue_wrong /
    setter_error row names. An annotated clue goes too, as glue_mended's."""
    level = CROSS_LEVEL.get() if level is None else level
    if not level:
        return set()
    from fetch_puzzle import SOURCE_CLUE_WRONG, load_source_table
    rows = set(SOURCE_CLUE_WRONG) | set(load_source_table("setter_error"))
    entries = {entry_id(e): e for e in old.get("entries") or ()}
    out = set()
    for lid, e in entries.items():
        was, c = (e.get("clue") or {}).get("text") or "", now.get(lid)
        if c is None or c["text"] == was or not level.get(lid) or (old.get("id"), lid) in rows \
                or (e.get("clue") or {}).get("enumeration") and not c.get("enumeration") or not stray_only(was, c["text"], set(level[lid])):
            continue
        cells = sum((entries.get(g) or {}).get("length") or 0 for g in (e.get("group") or [lid]) if g in entries) or e.get("length")
        others = {k: x["text"] for k, x in now.items() if k != lid}
        if reread_clean(c["text"], c.get("enumeration"), cells, others, c.get("asPrinted") or ()):
            out.add(lid)
    return out


def count_tail_lights(old, now):
    """{light} of the held file `old` whose clue holds its own count with words after it ("paper holder (8,3) ance
    arm.": a clue's text ends at its count, clue_text.cut_at_count) where the reread's clue `now` ({light: clue}) is
    those words before the count and no more: the print's line, taken whatever the held clue's annotation (it was
    written against the words before the count, which stand)."""
    key = lambda t: re.sub(r"[\W_]+", "", (t or "").lower())
    out = set()
    for e in old.get("entries") or ():
        lid, was = entry_id(e), e.get("clue") or {}
        text, enum = was.get("text") or "", was.get("enumeration")
        c = now.get(lid)
        if not text or not enum or c is None or not (c.get("text") or "").strip():
            continue
        cut = clue_text.cut_at_count(text, enum)
        if cut != text and key(cut) and key(cut) == key(clue_text.cut_at_count(c["text"], enum)):
            out.add(lid)
    return out


#: RUN_ON_REPLACED: a held clue that holds another light's whole clue (an OCR run-on that
#: tools/mend_run_on_clues.py could not cut: tools/data/run_on_clues_unmended.tsv lists them, and any other held clue
#: that holds one is the same) is replaced by the reread's clue for the light whenever that clue is clean (not suspect,
#: bled, stray, nor a punctuation fault), prints a count that fills the light's cells, and holds no other light's whole
#: clue itself. corrects() lets a clue gain one word at most and rewritten() refuses a likeness under REWRITE_LIKENESS,
#: so a clue that lost the whole of a neighbour's clue was refused as a rewrite. Paper-blind: the test is the text.
RUN_ON_LISTED = Path(__file__).resolve().parent / "data" / "run_on_clues_unmended.tsv"


@functools.lru_cache(maxsize=1)
def run_on_listed():
    """{(puzzle id, "<number>-<direction>")} of the clues RUN_ON_LISTED names (read once)."""
    out = set()
    try:
        lines = RUN_ON_LISTED.read_text(encoding="utf-8").splitlines()
    except OSError:
        return frozenset()
    for line in lines:
        cols = line.split("\t")
        m = re.fullmatch(r"(\d+)([ad])", cols[1]) if len(cols) >= 2 and not line.startswith("#") else None
        if m:
            out.add((cols[0], f"{m[1]}-{'across' if m[2] == 'a' else 'down'}"))
    return frozenset(out)


def holds_other_clue(text, others):
    """Whether `text` holds the whole clue of one of the lights in `others` ({light: clue text}) as a run of its
    words (mend_run_on_clues.hits: at least MIN_WORDS words and MIN_LETTERS letters; a copy twice counts)."""
    import mend_run_on_clues
    try:
        _, found = mend_run_on_clues.hits(text, {k: (v, None) for k, v in others.items() if (v or "").strip()})
    except mend_run_on_clues.Refused:
        return True
    return bool(found)


def run_on_replaced(puzzle_id, lid, was, now, cells, held_others, now_others, printed=()):
    """Whether the reread clue `now` ({"text", "enumeration"}) of light `lid` replaces the held text `was`
    (RUN_ON_REPLACED): `was` is listed in run_on_listed() or holds another light's whole held clue
    (`held_others`, {light: text}); `now` is clean, its enumeration's counts total `cells`, it differs from `was`
    in words it shares at least one of four letters with, and it holds no other light's whole clue of the
    reread (`now_others`) nor of the held file."""
    text = (now or {}).get("text") or ""
    if not (was or "").strip() or not text.strip() or text == was or not cells:
        return False
    if sum(enumeration.counts((now or {}).get("enumeration"))) != cells:
        return False
    if (puzzle_id, lid) not in run_on_listed() and not holds_other_clue(was, held_others) \
            and count_closed_text(was, (now or {}).get("enumeration"), cells, None, {}) == was:
        return False
    if ocr_clues.suspect(text, printed=printed) or ocr_clues.bled(text, printed) or ocr_clues.stray(text) \
            or punctuation.faults(text) or holds_other_clue(text, {**held_others, **now_others}):
        return False
    long_words = lambda t: {m.group().lower() for m in CLUE_TOKEN.finditer(t) if len(m.group()) >= 4}
    return bool(long_words(was) & long_words(text))


def run_on_lights(old, puzzle):
    """{light: its reread clue} of `puzzle` ({"clue", ...} per entry) that replace the held file `old`'s clue
    (run_on_replaced), for lights of both; the held entries stay as they are."""
    held = {entry_id(e): e for e in old.get("entries") or ()}
    held_text = {k: (e.get("clue") or {}).get("text") or "" for k, e in held.items()}
    now_clue = {entry_id(e): e["clue"] for e in puzzle.get("entries") or () if isinstance(e.get("clue"), dict) and e["clue"].get("text")}
    now_text = {k: c["text"] for k, c in now_clue.items()}
    out = {}
    for lid, e in held.items():
        if lid not in now_clue or not held_text[lid]:
            continue
        cells = sum((held.get(g) or {}).get("length") or 0 for g in (e.get("group") or [lid]) if g in held) or e.get("length")
        if run_on_replaced(old.get("id"), lid, held_text[lid], now_clue[lid], cells,
                           {k: v for k, v in held_text.items() if k != lid},
                           {k: v for k, v in now_text.items() if k != lid}, now_clue[lid].get("asPrinted") or ()):
            out[lid] = now_clue[lid]
    return out


def flawed_lights(puzzle):
    """{light: why} of the clues puzzle_integrity says to file blank (Finding) when `puzzle`, as read, is written: the gate is asked
    of a dry-run write of a copy, so the writer's own mends have run, as they will. {} when the write would be refused for anything
    else, or none."""
    import puzzle_integrity
    import tempfile
    from fetch_puzzle import write_puzzle_file
    try:
        with tempfile.TemporaryDirectory() as scratch:
            write_puzzle_file(Path(scratch) / f"{puzzle['id']}.json", copy.deepcopy(puzzle), generator=TOOL, dry_run=True)
    except puzzle_integrity.RefusedWrite as e:
        return puzzle_integrity.blankable_lights(e.flags)
    except Exception:  # a trial that cannot be judged blanks nothing
        return {}
    return {}


def grid_count_over(held, now):
    """Whether the clue `now` takes its count from the grid (no reader printed
    one) where the `held` clue's printed count has word breaks it drops."""
    return now.get("countFrom") == "grid" and held.get("countFrom") != "grid" \
        and enumeration.structure_lost(held.get("enumeration"), now.get("enumeration"))


def breaks_lost(was, now, answer):
    """Whether the enumeration `now` drops word breaks of the held `was`
    (enumeration.structure_lost) that the light's `answer` bears out
    (enumeration.answer_breaks), for other breaks: the reread took a
    neighbour's count ("2,3,2,3,2" over ONTHEUPANDUP to "5,7", The Times
    18,561). A lone count ("5,2" to "7") is no slip: the paper prints one
    over answers other puzzles break (CATCHUP "(7)", TIMEWORN "(8)",
    SHEEPSHEARING "(13)"), and the held breaks were the corpus's guess
    (fetch_puzzle.settled_breaks), not the print; a lone count no reader
    printed is grid_count_over's."""
    return len(enumeration.counts(now)) > 1 and enumeration.structure_lost(was, now) \
        and enumeration.answer_breaks(was, answer, ocr_clues.is_word)


def count_slipped(held, now, answer):
    """Whether the clue `now`'s count is a reread's slip over the `held`
    clue's (breaks_lost, grid_count_over): the held count stands."""
    return breaks_lost(held.get("enumeration"), now.get("enumeration"), answer) or grid_count_over(held, now)


def held_count(clue, held):
    """`clue` with the `held` clue's count, its marks and its countFrom."""
    clue = {k: v for k, v in clue.items() if k not in ("enumeration", "separators", "countFrom")}
    return {**clue, **{k: held[k] for k in ("enumeration", "separators", "countFrom") if k in held}}


def regressed(was, now, printed=()):
    """Whether the reread `now` loses print the held `was` read right
    (regressions): the held clue stays."""
    return bool(regressions(was, now, printed))


#: The most words a line's cut-off end may restore in one clue (tail_restored).
TAIL_RESTORED_WORDS = 8


def tail_restored(old, new, held=""):
    """Whether the words `new` (lower-cased tokens of a reread's clue) are the held `old` with the end of a
    line it lost put back: `old` reads `new` up to a point, a word there cut short (a fragment of the word
    `new` has, "tr" for "trouble") or none, a run of at most TAIL_RESTORED_WORDS words `new` has missing,
    and every word after it as `new` has it (or none after: the clue's own end cut off). The 2014 Times'
    clue window ended inside its down column, so each line that ran to its edge lost its last letters and
    words ("Humorist overwhelmed by tr to become brighter"); the lost words must all be dictionary words
    and a fragment that is a word itself must lose a word besides (so "has" is never "hasten" alone).
    Without a cut word, only words after the held clue's end count: a run put between held words ("by fiddler"
    to "by For the fiddler") or one word gained anywhere ("out of sen service", "I have oil cut") is
    corrects()'s own business, with its fragment, opener and corpus-pair checks."""
    n = 0
    while n < len(old) and n < len(new) and old[n] == new[n]:
        n += 1
    if n == len(old):
        gap = new[n:]
        # A held clue that ends on a stop ("Skim.", "Give out in time.") is whole: the words after it are the
        # next line's or a neighbouring column's prose (times-204, 1930-09-27), never a lost line end.
        if held.rstrip().endswith((".", "!", "?")):
            return False
        return 1 < len(gap) <= TAIL_RESTORED_WORDS and all(ocr_clues.is_word(w) for w in gap)
    # Only a cut word marks a line end lost inside the clue: old[n] is the start of the word new[n] (cut short).
    # A run of words put between two intact held words ("by fiddler" to "by For the fiddler", times-18379) is a
    # neighbour's stray print, never a lost line end, so it is not taken.
    if n >= len(old) or n >= len(new) or not len(old[n]) < len(new[n]) or not new[n].startswith(old[n]):
        return False
    rest = old[n + 1:]
    at = n + 1
    for k in range(0, TAIL_RESTORED_WORDS + 1):
        if new[at + k:] != rest or at + k > len(new):
            continue
        gap = new[at:at + k]
        if not ocr_clues.is_word(new[n]) or ocr_clues.is_word(old[n]) and not gap:
            continue
        if all(ocr_clues.is_word(w) for w in gap):
            return True
    return False


def line_ends_restored(old, new):
    """Whether the words `new` (lower-cased tokens of a reread's clue) are the held `old` with line ends put back: every
    held token stands in `new` in order, as itself or (a fragment of 3+ letters that is no word) as the start or end of a
    longer word of it (a line-end hyphen's halves: "tained" for "sustained"), and the tokens `new` adds are all
    dictionary words. Only a reading that widened the first column's rows (UNDER_WIDE) is asked: the held clue was cut at
    a column edge the print runs past, so its lost words are whole words of the clue's own lines ("Spectacles that bring
    tears to | the eyes ?")."""
    if len(new) <= len(old):
        return False
    j, hit = 0, set()
    for w in old:
        k = next((k for k in range(j, len(new)) if new[k] == w), None)
        if k is None and len(w) >= 3 and not ocr_clues.is_word(w):
            k = next((k for k in range(j, len(new)) if len(new[k]) > len(w) and (new[k].endswith(w) or new[k].startswith(w))), None)
        if k is None:
            return False
        hit.add(k)
        j = k + 1
    return all(ocr_clues.is_word(w) for k, w in enumerate(new) if k not in hit)


def furniture_gained(was, now):
    """Whether the reread clue `now` has page furniture the held `was` lacks (PAGE_FURNITURE): empty brackets ("()", a count read as
    nothing), a bare "*" or a trailing backslash, or an upper-case word of three letters or more ("JOTTER PAD", "INDSOLVE": an answer line or a heading)."""
    caps = lambda t: [m.group() for m in re.finditer(r"\b[A-Z]{3,}\b", t or "")]
    return ("()" in now and "()" not in was) or (re.search(r"(?:^|\s)\*(?:\s|$)|\\\s*$", now) is not None and not re.search(r"(?:^|\s)\*(?:\s|$)|\\\s*$", was)) \
        or bool(set(caps(now)) - set(caps(was)))


def link_group(entry, new_entry, lights):
    """Give the held lead `entry` the reading's group, and the tail lights the marks of its count, in place."""
    entry["group"] = list(new_entry["group"])
    try:
        seps = separators(entry["group"], lights, entry["clue"]["enumeration"])
    except SystemExit:
        return
    for g in entry["group"]:
        target = lights[g].get("clue") if isinstance(lights[g].get("clue"), dict) else None
        if target is None:
            continue
        if seps.get(g):
            target["separators"] = seps[g]
        else:
            target.pop("separators", None)


#: FT_CUT_RESTORED: a held Gale FT clue whose first line's tail was lost (FT_LEAD_ONE's cut window: "Fool pickpockets
#: ment (8)" for "Fool pickpockets with deferred payment", "Intend one entering receive care" for "... entering asylum to
#: receive care") is taken by the reread's whole clue. corrects() takes one gained dictionary word at most, so a clue
#: that lost two or three words stayed cut through the FT_LEAD_ONE reread (2006-10-14, 19:51). The held words all
#: stand in the new clue in order (a fragment of one, "ment", standing for the new word it ends), the gain lies in at
#: most FT_CUT_GAPS runs between held words, and every gained word is a dictionary word of the clue's own.
FT_CUT_GAPS = 2


def ft_cut_restored(publisher, was, now, printed=()):
    """Whether the clue `now` restores the words a Gale FT's held clue `was` lost: `publisher` is the Financial
    Times; the held tokens stand in `now` in order, a fragment (non-word of 3+ letters) as the end or start of
    one of its words; what `now` adds is dictionary words in at most FT_CUT_GAPS runs; and `now` is clean
    (not suspect, bled, stray, nor a punctuation fault)."""
    if publisher != "Financial Times" or not (was or "").strip() or not (now or "").strip() or now == was:
        return False
    if ocr_clues.suspect(now, printed=printed) or ocr_clues.bled(now, printed) or ocr_clues.stray(now) \
            or punctuation.faults(now) or clue_text.gains_glitch(was, now):
        return False
    old = [m.group().lower() for m in CLUE_TOKEN.finditer(was)]
    new = [m.group().lower() for m in CLUE_TOKEN.finditer(now)]
    if len(new) <= len(old):
        return False
    j, hit, gaps, last, cut = 0, [], 0, -1, False
    for w in old:
        k = next((k for k in range(j, len(new)) if new[k] == w), None)
        if k is None and len(w) >= 3:
            k = next((k for k in range(j, len(new)) if len(new[k]) > len(w) and (new[k].endswith(w) or new[k].startswith(w))), None)
            cut = cut or k is not None
        if k is None:
            return False
        if k != last + 1:
            gaps += 1
        hit.append(k)
        last, j = k, k + 1
    if hit[0] != 0 or last != len(new) - 1:
        return False  # a cut loses the middle, never the clue's head or tail
    tok = [m.group()[:1] for m in CLUE_TOKEN.finditer(now)]
    gained = [(k, new[k]) for k in range(len(new)) if k not in hit]
    # A capitalised word gained inside the clue is the neighbouring column's print run in ("kind Peel of
    # rubber", "by Desk, musical instrument", 10-24: ftcryptic-4624) unless a held fragment shows the clue
    # really was cut there: only then is a name the lost words'.
    return bool(gained) and gaps <= FT_CUT_GAPS and not any(fragment_gained(new, k) for k, _ in gained) and all(
        ocr_clues.is_word(w) and (cut or not tok[k].isupper()) or tok[k].isupper() and cut for k, w in gained)


#: FT_FRAGMENTS_MENDED: a held Gale FT clue with words cut INSIDE it (2003-12-10: "Express disapproval, ing
#: prohibition, for prim", "Moving boats with po from port", "do wi out", "good st for baby", "unchar 100 in type of
#: bog", "the p-1 on gas") the reread reads whole. ft_cut_restored needs more words, and corrects() at most one:
#: these clues keep the same count of words, the cut ones standing as fragments, so they survived every clean reread.
#: Each held token stands in the new clue in order: as the word itself, as the start or end of the very next word (two
#: letters short of it at least; a misread last letter of a start, "unchar" for "unchanged", excepted), or as the start and
#: the end of a word two held tokens cut ("wi" "out" for "without"); a held token with a digit the new clue lacks is a speck, taken
#: beside a fragment or a gained word. At least one token is a fragment or a speck.
FT_FRAGMENT_LEFT = 2


def ft_fragment_of(w, word):
    """Whether the held token `w` is a fragment of `word`: its start or end (FT_FRAGMENT_LEFT letters short at least),
    or (5+ letters) its start but for a misread last letter."""
    if len(word) - len(w) < FT_FRAGMENT_LEFT or len(w) < 2 or not w.isalpha():
        return False
    return word.startswith(w) or word.endswith(w) or (len(w) >= 5 and word.startswith(w[:-1]))


def fragment_gained(words, k):
    """Whether the word `words[k]`, one a reading gained over a held clue, is the start or end of a longer neighbour
    ("dorm dormitory": the line-broken "dormi-" read beside the whole word) and no pair the corpus's clues print
    ("the theatre"): corrects() refuses the same gain, and a held clue lacking it is the print's whole word."""
    _, pairs, _ = ocr_clues.clue_lm()
    v = words[k]
    for n in (k - 1, k + 1):
        if 0 <= n < len(words) and len(words[n]) > len(v) >= 2 and (words[n].startswith(v) or words[n].endswith(v)):
            if not pairs.get(f"{words[n]} {v}" if n < k else f"{v} {words[n]}"):
                return True
    return False


def ft_fragments_mended(publisher, was, now, printed=()):
    """Whether the clue `now` mends the words a Gale FT's held clue `was` has cut inside it (FT_FRAGMENTS_MENDED):
    `publisher` is the Financial Times; `now` is clean (not suspect, bled, stray, a punctuation fault or a glitch
    gained); every held token stands in it in order (see above) with a fragment or speck among them; what `now` adds
    is dictionary words in at most FT_CUT_GAPS runs; its head and tail are the held clue's."""
    if publisher != "Financial Times" or not (was or "").strip() or not (now or "").strip() or now == was:
        return False
    if ocr_clues.suspect(now, printed=printed) or ocr_clues.bled(now, printed) or ocr_clues.stray(now) \
            or punctuation.faults(now) or clue_text.gains_glitch(was, now):
        return False
    old = [m.group().lower() for m in CLUE_TOKEN.finditer(was)]
    new = [m.group().lower() for m in CLUE_TOKEN.finditer(now)]
    if not old or not new:
        return False
    j, i, hit, damage, specks, gaps, last = 0, 0, set(), 0, [], 0, -1
    kinds = {}
    while i < len(old):
        w, k = old[i], next((k for k in range(j, len(new)) if new[k] == old[i]), None)
        if k is not None:
            take = 1
        elif j < len(new) and i + 1 < len(old) and len(old[i]) >= 2 and len(old[i + 1]) >= 2 and new[j].startswith(old[i]) \
                and new[j].endswith(old[i + 1]) and len(old[i]) + len(old[i + 1]) <= len(new[j]):
            k, take = j, 2
            damage += 1
        elif j < len(new) and ft_fragment_of(w, new[j]):
            k, take = j, 1
            damage += 1
        elif any(c.isdigit() for c in w):
            specks.append(i)
            i += 1
            continue
        else:
            return False
        if k != last + 1:
            gaps += 1
        hit.update(range(k, k + 1))
        kinds[i] = k
        last, j = k, k + 1
        i += take
    if not damage and not specks or not hit or 0 not in hit or last != len(new) - 1:
        return False
    # A speck lies beside a fragment or where the new clue gained a word: before or after a gap.
    placed = sorted(kinds.items())
    for s in specks:
        before = max((k for i2, k in placed if i2 < s), default=-1)
        after = min((k for i2, k in placed if i2 > s), default=len(new))
        if after - before <= 1 and not any(ft_fragment_of(old[i2], new[k]) for i2, k in placed if abs(i2 - s) == 1):
            return False
    tok = [m.group()[:1] for m in CLUE_TOKEN.finditer(now)]
    gained = [(k, new[k]) for k in range(len(new)) if k not in hit]
    runs = sum(1 for k, _ in gained if k - 1 not in hit and (k - 1, new[k - 1]) not in gained)
    return runs <= FT_CUT_GAPS and not any(fragment_gained(new, k) for k, _ in gained) \
        and all(ocr_clues.is_word(w) or tok[k].isupper() for k, w in gained)


def one_gained(was, now):
    """Whether the clue text `now` holds a figure 0 or 1 for the letter O or I ("1am", "c0mmand",
    clue_text.ZERO_ONE) that the held `was` lacks: no route of keep_held_clues or corrected_clues (a run-on, glue or
    splice mend, an FT cut restored) may take it over a held "I am" (times-2161 26-across, 12-05)."""
    return clue_text.gains_glitch(was, now, ("h:zero-one",)) is not None
