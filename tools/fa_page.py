"""A page's print, before any clue is read off it: the ink's extent, the columns and gutters under and beside a grid, the
windows a clue list is cut in, the strips cut again where one was clipped, and the clue lines laid in order.

Split off tools/file_archive_org_puzzles.py ("the page") unchanged, which imports every name back. Nothing here imports it. A
test that patches a name moved here patches it here: the functions beside it look it up in this module.
"""
import collections
import contextvars
import json
import math
import re

import clue_repair
import clue_text
import crop_window
import file_trove_puzzles as ftp
import ios_columns
import ocr_clues
import reconstruct_grid as rg
import scan_queue
import trove_grid
import vlm_reader as vlm
from clue_text import HEADING_ALONE, OPENING_NUMBER, OPENING_SPECK, heading_of
from fa_papers import GALE_SUNDAY_TELEGRAPH
from ocr_clues import READERS, edits, is_word, rank

#: A column line that ends the clues.
STOP = re.compile(r"^\W*(solution|yesterday\W?s\s+solution|crossword|concise|times\s+two|the\s+times\s+crossword|the\s+solution\s+(?:to|of)"
                  r"|championship|jumbo|\w{0,10}\s+(of|to)\s+puzzle|\S{4,9}\s+t[ao]m+or+ow|publ\w+\s+by"
                  r"|\S+\s+cr[o0]s+w[o0u]r?d\W+\w{2,5}\s+\d+)\b", re.I)
#: A line opening on a lowercase word ("championship. possibly (4).") runs
#: on a clue from the line above: a notice opens on a capital.
CONTINUED = re.compile(r"\W*[a-z]{4,}\b")
#: The solution heading under a column, its opening misread ("cotution of
#: Puzzle No 13.682", "^j^on D f Puzzle No 13.682", 1974): no clue's line
#: ends on a puzzle's number.
PUZZLE_NO = re.compile(r"\bp[uo]\S{2,4}\s+n[o0]\.?\s*\d{1,2}\s?[.,]?\s?\d{3}\W{0,2}$", re.I)
#: A clue's count closing a line ("(6.3.6).", "(4-4)"): the line is a clue's last, never a notice's.
#: Gale 1982-12-15's 5 down, "Producers of the original / Jumbo?(6.3.6).", read as a STOP line, ended
#: the down column there: no reading laid 6-21 down.
CLUE_COUNT_END = re.compile(r"\(\s*\d{1,2}(?:\s*[,.\-]\s*\d{1,2})*\s*\)\W{0,2}$")


def stops(text):
    """Whether a column line ends the clues: a STOP line, never a clue's
    run-on line nor one closed by a clue's count, or one ending on a
    puzzle's number."""
    return bool(STOP.match(text)) and not CONTINUED.match(text) and not CLUE_COUNT_END.search(text) \
        or bool(PUZZLE_NO.search(text))


#: A text line's box height, in pixels, up to which the pixel thresholds below stand as set (GAP 80, ACROSS_GUTTER 60, ...):
#: about the 92nd percentile of the page medians over 3,000 cached filed and refused pages 1930-2019 (their median is 24,
#: the 25th-90th 20-29; the readers differ, Tesseract-model "times7" boxes 19, RapidOCR's 25-26). Pages set in larger
#: type (the 1996-2002 Gale Times at 33-36, the 1991 Times at 48) get the same number of lines.
TYPICAL_LINE = 30
#: The pixels a page's median line height may stand over TYPICAL_LINE before it counts as larger print: the median of word
#: boxes jitters by a pixel or two between readers and recognisers, and at 31-35 px (a few percent over) the thresholds'
#: scaling only moved a gutter or gap cut by a word (3 of 71 filed pages' changes lost one clue, none above 35 px).
LINE_JITTER = 2


def at_line(px, height):
    """`px`, a distance set at TYPICAL_LINE high text, for text `height` px high (a page's median line height, as
    columns() measures it, less LINE_JITTER): the same number of lines, never less than `px` (a page of finer print
    keeps today's threshold). As given when no height was measured. Read-time only: nothing reached from scan() calls
    it."""
    return max(px, px * (height - LINE_JITTER) / TYPICAL_LINE) if height else px


#: How far, in pixels at TYPICAL_LINE high text (2 1/2 lines), a line must start left of the split between two
#: columns and run on right of it to be printed across both (a centred
#: notice); a right-hand clue's outdented number starts a pixel or two left (at_line()).
ACROSS_GUTTER = 60


def ink_box(img, close=0):
    """The largest patch of ink in a PIL image, as (x0, y0, x1, y1), or None;
    with `close`, gaps up to that many pixels across closed first (a frame
    the scan broke)."""
    import numpy as np
    gray = np.asarray(img.convert("L"), dtype=np.uint8)
    ink = gray < trove_grid.otsu(gray)
    if close:
        cv2 = ocr_clues.capped_cv2()
        ink = cv2.morphologyEx(ink.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((close, close), np.uint8)) > 0
    return trove_grid.largest_component(ink)


def grid_shaped(box):
    """Whether an ink box is a grid's size and shape at the scans' 3296px
    page width."""
    if box is None:
        return False
    gw, gh = box[2] - box[0], box[3] - box[1]
    return 500 <= gw <= 1100 and 0.85 <= gw / max(gh, 1) <= 1.18


#: The page width grid_shaped() is measured at.
SCAN_WIDTH = 3296
#: What every grid shape test but grid_shaped (whose pixel sizes the scan keys hash) shares: a grid is square, and
#: its width is a share of a width measured on the page the caller already has, never a count of pixels (a page is
#: scanned 2640-4986px wide). The title's width where the title is the page's own measure (the TLS's title is
#: ~500px over a 720-1090px grid, 0.8-2.0 of it, 11-24 offline; the 1940-41 Times's small-printed pages'
#: grid is 0.7-1.05 of it), the page's where it is not (the Independent's 1996-2002 titles are a bare "No 3043",
#: 207-340px over the same 720-745px grid, the 2005-15 ones 1100px: its grid is 17-37% of the page).
GRID_ASPECT = (0.85, 1.18)


def squared(gw, gh):
    """Whether a box gw wide and gh tall has a grid's aspect (GRID_ASPECT, width over height)."""
    return GRID_ASPECT[0] <= gw / max(gh, 1) <= GRID_ASPECT[1]


def sized_for(box, measure, share):
    """Whether `box` is a grid's shape (squared) with a width between share[0] and share[1] of `measure`, a
    width in the box's own pixels (the title's, or the page's)."""
    if box is None or not measure:
        return False
    gw, gh = box[2] - box[0], box[3] - box[1]
    return squared(gw, gh) and share[0] <= gw / measure <= share[1]


#: A grid right of its title (GRID_RIGHT) as a share of the title's width: the strict test's floor and the loose
#: ceiling the TLS's 15x15 needs, at the TLS's ~500px title.
TITLE_GRID_SHARE = (0.7, 3.0)


def wide_shaped(title):
    """The shape test, (img, box) -> bool, of a grid beside the clues `title` heads: sized_for() its width."""
    return lambda img, box: sized_for(box, title[2] - title[0], TITLE_GRID_SHARE)


#: How many times wider than the grid under a title a grid left of it must be
#: for the one under it to be a solution's, not the puzzle.
LIVE_OVER_SOLUTION = 1.5
#: The share of a strip's pixel rows a column of ink must fill to be a
#: rule running down through it.
RULE_SHARE = 0.7
#: The fewest rules crossing a row of cells: a 15x15 grid's has 16, less
#: those its blocks join.
MIN_RULES = 8
#: How deep, in pitches between the rules crossing it, a grid's last row of
#: cells is, with the foot frame under it.
ROW_DEPTH = (0.75, 1.5)
#: The least pitch, as a share of the grid's width: a 27x27 grid's.
MIN_PITCH = 0.03


def rule_runs(ink):
    """[(x0, x1)] of each run of columns of a strip of ink that fill
    RULE_SHARE of its rows: the vertical rules (and blocks) crossing it."""
    import numpy as np
    full = np.concatenate(([False], ink.mean(axis=0) >= RULE_SHARE, [False]))
    edges = np.flatnonzero(full[1:] != full[:-1])
    return list(zip(edges[::2].tolist(), edges[1::2].tolist()))


def cells_under(ink, foot):
    """Whether the strip of `ink` under row `foot` is a row of cells:
    MIN_RULES rules cross it, and it is as deep as the pitch between them.
    A clue line touching the grid has no rules crossing it, or is shallower."""
    import numpy as np
    runs = rule_runs(ink[foot + 1:])
    if len(runs) < MIN_RULES:
        return False
    gaps = [g for g in np.diff([a for a, _ in runs]) if g >= MIN_PITCH * ink.shape[1]]
    if not gaps:
        return False
    pitch = float(np.median(gaps))
    return ROW_DEPTH[0] * pitch <= ink.shape[0] - foot - 1 <= ROW_DEPTH[1] * pitch


#: The least share of a grid's width its title must span over it for offset_under() to take it
#: as the grid under the title, and how far under the title's foot (a share of the grid's width)
#: its top may start (1940-10-04: 25px).
OFFSET_UNDER_SHARE = 0.5
OFFSET_UNDER_GAP = 0.1
SMALL_GRID_SHARE = (0.7, 1.05)


def small_grid(width, title, box):
    """Whether ink `box` under `title`, on a page `width` px wide, is a small-printed page's grid
    (SMALL_PAGE_FIRST_YEARS): sized_for() the title's width (SMALL_GRID_SHARE), and straddling the title's middle.
    `width` is the page's, no longer measured against: the title is."""
    if box is None or title is None or not width:
        return False
    return sized_for(box, title[2] - title[0], SMALL_GRID_SHARE) and box[0] < (title[0] + title[2]) / 2 < box[2]


def offset_under(title, box):
    """`box` when it is the grid under `title` though locate_grid() did not take it so, else None:
    its top lies within the title's line (box[1] at or under the title's top, at most
    OFFSET_UNDER_GAP of its width under its foot), it starts right of the title's left edge, and
    the title spans OFFSET_UNDER_SHARE of its width. See band_grid()."""
    if box is None:
        return None
    x0, y0, x1, y1 = title
    gw = box[2] - box[0]
    if gw <= 0 or not y0 <= box[1] <= y1 + OFFSET_UNDER_GAP * gw or not x0 < box[0]:
        return None
    return box if min(x1, box[2]) - box[0] >= OFFSET_UNDER_SHARE * gw else None


#: A grid's black cells print every other cell, so its dark rows and columns (over LATTICE_DARK of a window's width) come as
#: a run of equal cells at twice the cell's pitch; LATTICE_RUNS the fewest such runs of a 13-15 cell grid.
LATTICE_DARK, LATTICE_RUNS = 0.3, 5


def lattice_runs(profile, dark=LATTICE_DARK):
    """[(start, end)] of the runs of `profile` at or over `dark`."""
    out, start = [], None
    for i, v in enumerate(list(profile) + [0]):
        if v >= dark and start is None:
            start = i
        elif v < dark and start is not None:
            out.append((start, i - 1))
            start = None
    return out


def year_in(years, name):
    """Whether the edition folder `name` (its date) falls in `years`, a (first, last) pair of year strings. A layout's years
    ORDER its candidate among a paper's (the page's own years first); the page's evidence accepts or refuses it."""
    return years[0] <= name[:4] <= years[1]


#: The Gale Telegraph's Saturday Prize Crossword from 1999-10 (every one read "no reading parses": the
#: clues-above layout read the 30px between title and grid): the title sits on the grid's top, the
#: across column left of the grid, the down column right of it. SIDES_BAND: the most the grid's top
#: may lie under the title's foot, and SIDES_LEFT the least the left column's width as a share of the
#: grid's, both at SCAN_WIDTH.
SIDES_BAND, SIDES_LEFT = 150, 0.3
#: Where the gutter between a Sunday Telegraph page's ACROSS and DOWN columns, both right of the grid, lies as a
#: share of the grid's width beyond its right edge (1993-11-14 and 12-05: ACROSS 972-1320, DOWN from 1347, grid
#: 229-949: 0.53); sunday_gutter() moves it to the least crossed run once the lines are read.
SUNDAY_GUTTER = 0.53
WEEKDAY_NEAR = (0.7, 0.3)


def sides_columns(img, grid, title, x0, paper, right_of=False, drop=None):
    """(x0, (right edge,), bottom) of a Gale Telegraph page whose clue columns stand either side of its
    grid (SIDES_BAND), else None. `right_of` (a Sunday Telegraph 1987-98 page, SUNDAY_RIGHT): a grid with no
    room left of it for the across column (its left under SUNDAY_SIDES_LEFT of its width) has both columns
    right of it, the crop reaching a grid's width beyond it. `drop` (a weekday Telegraph page,
    WEEKDAY_RIGHT_DROP) ends that crop that share of the grid's width under the grid, short of the Quick's clues."""
    if paper.key not in ("galetelegraph", "galesundaytelegraph"):
        return None
    k = img.width / SCAN_WIDTH
    gw = grid[2] - grid[0]
    # A weekday page (`drop`) sets its grid 0.2-0.6 of its width in from the page's edge and 0.1-0.3 of it under the
    # title (2000-11-23: 143 in, 183 under; 2000-12-07 405 in, 74 under): WEEKDAY_NEAR.
    near = drop is not None and grid[0] < WEEKDAY_NEAR[0] * gw and -0.1 * gw <= grid[1] - title[3] <= WEEKDAY_NEAR[1] * gw
    if right_of and (grid[0] < SUNDAY_SIDES_LEFT * gw and grid[1] - title[3] <= SIDES_BAND * k or near):
        return 0, (min(img.width, int(grid[2] + 5 + gw + 60)), int(grid[2] + SUNDAY_GUTTER * gw)), \
            min(img.height, int(grid[3] + (drop if drop is not None else 1.8) * gw))
    if grid[1] - title[3] > SIDES_BAND * k or grid[0] - x0 < SIDES_LEFT * gw:
        return None
    edge = grid[2] + 5 + (grid[0] - 5 - x0) + 60
    # A column wider than the grid's (SUNDAY_QUICKIE_LEFT) mirrors past the page's edge: cut there.
    return x0, (min(img.width, edge) if grid[0] - x0 > gw else edge,), min(img.height, int(grid[3] + 1.8 * gw))


#: The Gale Sunday Telegraph's Two-in-One prize crossword (1987-05-10: every full read "no reading parses", its
#: crop the winners' list under the grid): the across column stands left of the grid, the down column right of it,
#: the title over the grid's top left, so the title's own left edge is no guide to the column's. The left column's
#: width as a share of the grid's (measured 0.50 on 1987-05-10: column 283-600, grid 640-1358).
SUNDAY_SIDES_LEFT = 0.52
#: A line that is only an ACROSS or DOWN heading, as OCR reads it.
CLUE_HEADING = re.compile(r"^\W*(ACROSS|DOWN)\W*$", re.I)

#: A line that opens the Two-in-One's straightforward set: its "Quickie No. 5" heading, or the advert over it.
QUICKIE_HEADING = re.compile(r"^\W*quickie\b|^\W*clues\s*for\s*a?\s*simpler\b", re.I)
SUNDAY_QUICKIE_LEFT = 1.1
#: A clue list whose clues average fewer words than this (over at least QUICK_CLUES) is a Quickie, not cryptic.
QUICK_WORDS, QUICK_CLUES = 3.0, 16


def quick_set(parsed):
    """Whether `parsed` ({"across": [...], "down": [...]}, parse()) is a straightforward (Quickie) clue set: its
    clues are short plain definitions, not wordplay (the 1976-77 pages' averaged 1.4 to 2.2 words, the cryptic 5+)."""
    texts = [c.get("text") or "" for v in parsed.values() for c in v]
    return len(texts) >= QUICK_CLUES and sum(len(t.split()) for t in texts) < QUICK_WORDS * len(texts)


#: Papers whose Gale reader has filed Concise sets as cryptics (Independent on Sunday 2011-1130, 2012-1149, ...): the
#: write-time guard concise_gale refuses a list averaging under QUICK_WORDS over QUICK_CLUES non-blank clues.
CONCISE_GUARDED = frozenset({"galeindependent", "galeindysunday", "galeindyprize", "galetelegraph",
                             "galesundaytelegraph"})

#: Papers whose page prints the Quick beside the cryptic, so the reader may lay ONE of the two lists of the Quick (Telegraph
#: 2000: the whole Quick under the cryptic's grid, 46 files of 15566; Sunday Telegraph 1995-2000: the cryptic's Across with
#: the Quickie's Down, 39 of 2029, sundaytel-2049): a list of one direction with QUICK_DIRECTION_CLUES or more clues
#: averaging under QUICK_WORDS words is refused too, whatever the other direction holds. Measured on every filed file of the
#: two series: 47 Telegraph and 40 Sunday Telegraph files have a list under 3 words a clue, none of the 35058 other lists of 8+
#: clues does (the nearest, 3.1, are quick-like halves: telegraph-12824/12853 Down, sundaytel-1940 Down); other papers are not measured.
DIRECTION_GUARDED = frozenset({"galetelegraph", "galesundaytelegraph"})
QUICK_DIRECTION_CLUES = 8


def concise_gale(paper, parsed, fitted=False):
    """Whether `parsed` is a Concise clue set read for a CONCISE_GUARDED paper (blank clues not counted), or, for a
    DIRECTION_GUARDED paper, has one direction's list that is (a Quick's Down laid beside the cryptic's Across).

    `fitted`: every clue of `parsed` sits on a light of the puzzle's own grid by its number with a printed count that
    fills it, both directions. A Quick's list laid beside the Across agrees with neither, so one direction's terse
    clues are then the setter's; a whole list that is terse is still a Quick's (its own grid fits it too)."""
    if paper.key not in CONCISE_GUARDED:
        return False
    texts = [t for v in parsed.values() for c in v if (t := c.get("text") or "").strip()]
    if len(texts) >= QUICK_CLUES and sum(len(t.split()) for t in texts) < QUICK_WORDS * len(texts):
        return True
    if fitted or paper.key not in DIRECTION_GUARDED:
        return False
    for v in parsed.values():
        words = [len(t.split()) for c in v if (t := c.get("text") or "").strip()]
        if len(words) >= QUICK_DIRECTION_CLUES and sum(words) < QUICK_WORDS * len(words):
            return True
    return False


#: A line that is the capitals ACROSS and at most three short words more, no digit or count: a heading with a
#: neighbour column's words glued on (a clue line opens on its number, a wrapped one is never in capitals).
QUICKIE_ACROSS = re.compile(r"^\W*ACROSS\b(?:\s+[^\s\d()]{1,5}){0,5}\W*$")

#: A line of a clue list that opens on its number and a word (the DOWN list's clue lines).
SUNDAY_CLUE_NUMBER = re.compile(r"^\s*(\d{1,2})\s*[A-Za-z]")
#: The Sunday Telegraph's competition notice heading as OCR garbles it ("CROsSIWORD COMPETITION No.732", "CRO5SIWORDCOMPETITIONNO.795").
SUNDAY_NOTICE_HEADING = re.compile(r"w[o0]rd\W*c[o0]mp|c[o0]mpet[il1]t[il1][o0]n\W*n[o0]\b")

#: The 1960s Sunday Telegraph's "PRIZE WINNERS OF No. 322" notice (OCR: "PRIZeWiNNERS OF No."), or its Quickie's "Quickie No. 57"
#: heading glued mid-line to an advert's words ("Quickie'No. 57 terms..": QUICKIE_HEADING wants it at a line's start), spaces dropped.
SUNDAY_PRIZE_NOTICE = re.compile(r"pr[il1]ze\W*w[il1]nners\W*of|quick[il1]e\W{0,2}no\W{0,2}\d")


def sunday_notice_end(line, last, later=()):
    """Whether `line` after a DOWN heading ends the cryptic DOWN list of a Sunday Telegraph page: the competition notice's
    heading, or a clue numbered 1-2 after one of 16 or more (the Quickie's list restarts at 1, its heading lost) unless
    the next numbered line of `later` goes on past `last` (SUNDAY_RESTART: a "17" read as "1", 19 and 18 follow)."""
    squeezed = line.lower().replace(" ", "")
    if SUNDAY_NOTICE_HEADING.search(squeezed) or SUNDAY_PRIZE_NOTICE.search(squeezed):
        return True
    m = SUNDAY_CLUE_NUMBER.match(line)
    if not (m and last >= 16 and int(m.group(1)) <= 2):
        return False
    for after in later:
        nxt = SUNDAY_CLUE_NUMBER.match(after)
        if nxt:
            return int(nxt.group(1)) <= last
    return True


#: A line opening on ACROSS or DOWN and a colon with words after it: the printed solutions of the Quickie, not a clue list's heading.
SOLUTION_BLOCK = re.compile(r"^\W*(?:ACROSS|DOWN)\s*:\s*\S", re.I)

#: A line opening on a clue list's ACROSS or DOWN heading, its first clue maybe on the row after it (not a SOLUTION_BLOCK's colon).
CLUE_HEAD_WORD = re.compile(r"^\W*(?:ACROSS|DOWN)\b(?!\s*:)", re.I)


def first_clue_set(text):
    """`text` cut where a second ACROSS heading follows a DOWN one: the Two-in-One crossword prints its
    cryptic clues, then the straightforward set for the same grid, which are not the puzzle's clues."""
    seen, out = [], []
    last = 0
    lines = text.splitlines()
    skipping = False
    for at, line in enumerate(lines):
        # The solutions of the Quickie printed under the clues ("Across: 7 Dog (9) 8 Fiend (5)", "Down:1 Swindle (5) 2 Padre (8)"):
        # a heading with its words after a colon, no clue list's own (those stand alone), leaves out the lines up to the next heading
        # (2000-10-01: the DOWN column ran on into them, 25 Quickie words laid as the cryptic's Down clues).
        if seen and SOLUTION_BLOCK.match(line.strip()):
            skipping = True
            continue
        if skipping:
            if not CLUE_HEAD_WORD.match(line.strip()):
                continue
            skipping = False
        # The 1975-79 print runs the cryptic DOWN list into the "CROSSWORD COMPETITION No. N" notice and the Quickie's
        # clues under it, headed only by a "Quickie No." the OCR often garbles away (SUNDAY_NOTICE_CUT).
        if "DOWN" in seen and sunday_notice_end(line, last, lines[at + 1:at + 8]):
            break
        if "DOWN" in seen:
            m = SUNDAY_CLUE_NUMBER.match(line)
            last = int(m.group(1)) if m else last
        # The 1972-77 print heads its straightforward set "Quickie No. 5" under an advert "clues for a simpler crossword".
        if QUICKIE_HEADING.match(line.strip()):
            break
        m = CLUE_HEADING.match(line.strip())
        # The Quickie's ACROSS heading read with the neighbouring column's words glued on ("ACROSS Hisa", "ACROSS
        # has His a r": the 1980s page's right column starts at that line, its "Quickie No" heading over the window).
        if not m and "DOWN" in seen and QUICKIE_ACROSS.match(line.strip()):
            break
        if m:
            word = m.group(1).upper()
            if word == "ACROSS" and "DOWN" in seen:
                break
            seen.append(word)
        out.append(line)
    return "\n".join(out)


#: A Quick's clue set printed run on under the cryptic's columns opens "ACROSS 1 Incessantly (3,3,4) 6" / "DOWN 1 Too (4) 2": the
#: heading, a number and its word on one line (the Gale Sunday Telegraph Two-in-One, 1995-2000), where the cryptic's own headings
#: stand alone. QUICKIE_WORD: the "Quickie No. 1494" band over that set.
RUN_ON_HEAD = re.compile(r"^\W*(?:ACR[O0]SS|D[O0]WN)\s*[:.;]?\s*\d{1,2}\s*[A-Za-z]", re.I)
QUICKIE_WORD = re.compile(r"qu[il1]c?k[il1]e", re.I)
#: A clue's count within such a line, and how many of them make it a clue set.
RUN_ON_COUNT, RUN_ON_COUNTS = re.compile(r"[(\uff08]\s*\d"), 2


def run_on_head(text):
    """Whether the line `text` is a run-on set's heading (RUN_ON_HEAD) and no clue's own end ("across 28 Epithet for the", "down 9
    across (5)"): a heading opens with a capital."""
    return bool(RUN_ON_HEAD.match(str(text))) and re.sub(r"^\W+", "", str(text))[:1].isupper()


def heading_way(text):
    """"A" or "D": the direction the heading `text` opens with (its first letter that can be read as one)."""
    return re.sub(r"^\W+", "", str(text))[:1].upper()


def run_on_foot(lines, grid=None):
    """The y at which a run-on Quick clue set starts in the words of `lines` ([[word]]), on any paper: the highest RUN_ON_HEAD
    line standing under a heading of its own line (CLUE_HEADING) of the SAME direction over the same column (a second list
    claiming the first one's numbers; a cryptic's own DOWN read onto its first clue stands under an ACROSS alone), or the
    QUICKIE_WORD between the two, right of the `grid` where its box is known. It is a clue set only where RUN_ON_COUNTS clue
    counts stand in its column from it down: the last puzzle's solution runs on the same way ("ACROSS: 5 Total, 8 Purse", the
    Times to 1976) and prints none. None where the window holds no such line."""
    words = [w for ws in lines for w in ws]
    heads = [w for w in words if CLUE_HEADING.match(str(w[4]).strip())]
    runs = []
    for w in words:
        if not run_on_head(w[4]):
            continue
        over = [h[3] for h in heads if w[0] <= (h[0] + h[2]) / 2 <= w[2] and h[3] < w[1] and heading_way(h[4]) == heading_way(w[4])]
        if over and sum(len(RUN_ON_COUNT.findall(str(v[4]))) for v in words
                        if v[1] >= w[1] and w[0] <= (v[0] + v[2]) / 2 <= w[2]) >= RUN_ON_COUNTS:
            runs.append((w[1], max(over)))
    if not runs:
        return None
    foot, head = min(runs)
    return min([foot] + [w[1] for w in words if (grid is None or w[0] > grid[2]) and head < w[1] < foot and QUICKIE_WORD.search(str(w[4]))])


def run_on_text_cut(text):
    """`text`, one column's reply, ended at its first RUN_ON_HEAD line whose direction already has a heading of its own line over
    it (run_on_foot's rule on a reply with no boxes), or at the QUICKIE_WORD line between the two; `text` itself otherwise."""
    lines, seen, band = (text or "").split("\n"), set(), None
    for at, line in enumerate(lines):
        if CLUE_HEADING.match(line.strip()):
            seen.add(heading_way(line))
            band = None
        elif seen and len(line) < 40 and QUICKIE_WORD.search(line) and band is None:
            band = at
        elif run_on_head(line) and heading_way(line) in seen \
                and len(RUN_ON_COUNT.findall(" ".join(lines[at:]))) >= RUN_ON_COUNTS:
            return "\n".join(lines[:at if band is None else band])
    return text


def run_on_clues(lines):
    """The clue texts of a run-on set's `lines` ([text], one column's in print order): "DOWN: 1 Funny (8) 2 Error (4) 3" / "Swiss
    river (6)" gives Funny, Error, Swiss river."""
    return [m.strip() for m in re.findall(r"(?<!\d)\d{1,2}\W{0,2}\s*([A-Za-z][^()]*?)\s*\(\s*\d", " ".join(lines))]


def sunday_left(grid, quickie=False, k=1.0):
    """The x where the Sunday Telegraph's left clue column starts, from its grid (SUNDAY_SIDES_LEFT; a page
    before SUNDAY_QUICKIE_END, `quickie`: SUNDAY_QUICKIE_LEFT)."""
    wide = max(SUNDAY_QUICKIE_LEFT * (grid[2] - grid[0]), SUNDAY_WIDE_LEFT * k) if quickie else 0
    return max(0, int(grid[0] - (wide or SUNDAY_SIDES_LEFT * (grid[2] - grid[0]))))


#: Before SUNDAY_QUICKIE_END the cryptic clue column is about 700 px wide at SCAN_WIDTH whatever the grid's size
#: (1970-03-08: x 201-885 beside a grid from x 900; 1973-05-06: x 270-970 beside one from x 1000, 460 wide), so
#: SUNDAY_QUICKIE_LEFT's 1.1 grids (506 px of the later, smaller grid) cut the column's left off: every clue's number
#: and first words were lost ("cannot find a clue number at: 'wear can be the bane of seers!'"), 97 of the 100
#: 1970-74 pages refused "no reading parses". The column starts this far (px at SCAN_WIDTH) left of the grid; the title-edge lead cut is dropped.
SUNDAY_WIDE_LEFT = 650


def indy_three_words(words, full=None):
    """Whether `words` (x0, y0, x1, y1, text) hold three print columns of clue-number starts, evenly pitched."""
    top = min((w[1] for w in words), default=0)
    groups = []
    for x in sorted(w[0] for w in words if w[1] >= top + 20 and _INDY_NUMBER_START.match(w[4])):
        if groups and x - groups[-1][-1] <= INDY_COLUMN_SNAP:
            groups[-1].append(x)
        else:
            groups.append([x])
    kept = [g for g in groups if len(g) >= INDY_COLUMN_MIN]
    if len(kept) != 3 or min(len(g) for g in kept) < (INDY_THREE_FULL if full is None else full):
        return False
    heads = [g[len(g) // 2] for g in kept]
    return pitch_even(heads)


#: INDY_RIGHT_RISE: the Gale Independent 2011-13's three clue columns right of the grid (pitch 350) with print above its
#: top continuing in the second and third: right_columns' RIGHT_RISE (50) cut the window through the first line of those
#: columns (2012-02-24: "Resinentgroup" 15px tall at the window's top, 25 across; "itwassaidis", 9 down) and the numbers
#: and head lines above it were never read ("no reading laid a clue on it", 1 light). With the window INDY_RIGHT_RISE over
#: the grid 2012-02-24 read 30 of 30 lights agreed (28 of 30 before).
INDY_RIGHT_RISE = 150
INDY_RIGHT_FIRST_YEARS = ("2011", "2013")
INDY_WIDE_LEAD_FIRST_YEARS = ("2005", "2008")
INDY_WIDE_LEAD_RATIO = 2.0


def indy_wide_lead(paper, d, gbox, title, flat=False):
    """Whether the Independent page `d` (grid `gbox`, title box `title`) has a title INDY_WIDE_LEAD_RATIO grids' widths wide
    over a grid set in from its left edge (indented_column()): its clue columns left of the grid, never a third one under it.
    The years only ORDER it: the page's own years' plain window is read so, the others' only as the window after it (`flat`:
    the ("plain", "flat") alt, tried where the plain window's read is poor)."""
    return paper.key == "galeindependent" and (flat or year_in(INDY_WIDE_LEAD_FIRST_YEARS, d.name)) \
        and gbox is not None and bool(title) and title[2] - title[0] >= INDY_WIDE_LEAD_RATIO * (gbox[2] - gbox[0]) \
        and indented_column(title, gbox) is not None


def indy_title_kept(paper, lead, title, margin=40):
    """`lead` (trimmed_lead()'s (x0, top)) with an Independent page's x0 held at its title's left edge less `margin` at most:
    print under the title from its left edge on is the column the title heads."""
    if paper.key != "galeindependent" or not lead or not title:
        return lead
    return (min(lead[0], max(0, title[0] - margin)), lead[1])


def indy_indent_lead(paper, gbox, title, img):
    """Whether the Independent page (grid `gbox`, title box `title`, scan `img`) has its grid set in from its title's left edge
    (indented_column()) and the strip left of the grid under the title inked like text (RIGHT_INK of its pixels dark)."""
    if paper.key != "galeindependent" or gbox is None or not title:
        return False
    lead = indented_column(title, gbox)
    if lead is None or gbox[0] - 5 - lead[0] < 2 or gbox[3] - title[3] < 2:
        return False
    strip = img.crop((lead[0], title[3], gbox[0] - 5, min(img.height, gbox[3]))).convert("L")
    return sum(strip.histogram()[:128]) >= RIGHT_INK * strip.width * strip.height


def indy_rise(paper, d, raised=False):
    """The `rise` of right_columns for a Gale Independent page of 2011-13 (INDY_RIGHT_RISE), else RIGHT_RISE; the other years'
    pages read it as the window after the layout's (`raised`: the "rise" alt, tried where the layout's read is poor)."""
    if paper.key == "galeindependent" and (raised or year_in(INDY_RIGHT_FIRST_YEARS, d.name)):
        return INDY_RIGHT_RISE
    return RIGHT_RISE


INDY_THIRD_GAP, INDY_THIRD_REACH, INDY_THIRD_MIN = 60, 260, 2
#: How far right of the grid's edge (px) a third column's lines start at most: 2004-07-21's at 57, none of an article's at 444.
INDY_THIRD_NEAR = 150
#: INDY_THIRD_LATE (r303: ~25 Gale Independent 2012-13 rows, 1-9 down and the across list's last two "no reading laid a clue on
#: it"): the 2012-13 page's third column stands beside the grid its whole height (2012-08-20: x 1695, y 1291-2278, over a grid
#: ending y 2062), the across list's last clues, the DOWN heading (a 97 px gap) and 1 to 9 down over the grid's foot, so the
#: plain window under it began at the foot with the column's tail alone. The 2004 chain (gap 60, reach 260) reaches it by
#: INDY_THIRD_LATE_GAP and INDY_THIRD_LATE_REACH for the years of INDY_THIRD_LATE.
INDY_THIRD_LATE, INDY_THIRD_LATE_GAP, INDY_THIRD_LATE_REACH = ("2010", "2013"), 110, 900


def indy_third_default(d):
    """Whether the edition folder `d`'s page reads its third column's top by default (INDY_THIRD_TOP, INDY_THIRD_LATE's years);
    the other years are offered it as the "thirdtop" window after a poor read."""
    return d is not None and (d.name[:4] == "2004" or INDY_THIRD_LATE[0] <= d.name[:4] <= INDY_THIRD_LATE[1])


def indy_third_top(words, x0, gy1, gap=INDY_THIRD_GAP, reach=INDY_THIRD_REACH):
    """The y a third clue column beside a grid whose foot is `gy1` begins at, over the foot's own window: the top of the
    chain of lower-case-worded lines of `words` ((x0, y0, x1, y1, text)) starting at or right of `x0`, each within
    INDY_THIRD_GAP of the next down to the foot, INDY_THIRD_MIN lines at least; None when none stands over the foot."""
    foot = gy1 - 5
    ys = sorted({round(float(w[1])) for w in words if x0 <= float(w[0]) < x0 + INDY_THIRD_NEAR and float(w[1]) < foot
                 and float(w[1]) >= gy1 - reach and re.search(r"[a-z]{3}", str(w[4]))}, reverse=True)
    ref, top, count = foot, None, 0
    for y in ys:
        if ref - y > gap:
            break
        ref, top, count = y, y, count + 1
    return top - 8 if top is not None and count >= INDY_THIRD_MIN and top - 8 < foot - 8 else None


def sunday_lead_best(paper, d):
    """Whether page `d` is a Gale Sunday Telegraph one of 1975-89 (SUNDAY_LEAD)."""
    return paper.key == GALE_SUNDAY_TELEGRAPH.key and "1975" <= d.name[:4] <= "1989"


def sunday_single_laid(read, laid, blank, parse, lengths):
    """(laid, blank) with each light of a Sunday Telegraph 1975-89 page no reading laid a clue on laid from the one reading
    that printed it under its number with a count that fills the light (ocr_clues.relaid wants a second reading to print
    a like clue under that number, and the noisier readers lost the number: 1984-06-24's 5 down), the words put to the
    other readings (reconcile) and checked (fault, suspect) as relaid's are."""
    bare = {lid for lid, why in blank.items() if why == "no reading laid a clue on it"}
    if not bare:
        return laid, blank
    was = ocr_clues.RELAID_READINGS
    ocr_clues.RELAID_READINGS = 0
    try:
        return ocr_clues.relaid(read, laid, blank, parse, lengths, bare=bare)
    finally:
        ocr_clues.RELAID_READINGS = was


REREAD_TELE_LEFT = "2026-11-20T03:33:00+00:00"


def tele_left_due(row):
    """Whether Gale Telegraph ledger `row` (1985-2000), read before REREAD_TELE_LEFT, holds a verdict whose grid was unread
    for "the white cells span N rows and N-1 columns" (the first column of the grid cut off)."""
    rel = (row or {}).get("edition") or ""
    if not re.match(r"GaleTelegraph(198[5-9]|199\d|2000)", rel) or "inputs" not in row \
            or not scan_queue.read_before(row, scan_queue.when(REREAD_TELE_LEFT)):
        return False
    for v in row.get("verdicts") or ():
        m = re.match(r"the white cells span (\d+) rows and (\d+) columns", str(v.get("imageUnread") or ""))
        if m and int(m.group(2)) == int(m.group(1)) - 1 and int(m.group(1)) in trove_grid.SIZES:
            return True
    return False


def clues_left(grid, title, margin=40):
    """The x where the two clue columns over a clues-above grid start:
    `margin` left of the grid, or of the title ("No. 15,302 ACROSS" heads
    the across column) when it starts further left. The 1970s Telegraph
    indents its grid under the clues, the Quick crossword's clues in the
    gap: a crop from the grid's edge cut every across clue's number off."""
    return min(grid[0] - margin, title[0] - margin)


#: TELE_LEFT_CUT: a Gale Telegraph 1969-77 page whose clue columns over the grid start left of clues_left()'s edge (the grid's
#: left less the margin, or the title's: 1974-09-25 grid from x 423, edge 383, the ACROSS lines' numbers and first letters from
#: x 313) was read from a crop that cut every ACROSS line's first 6-7 letters, its number with them: "cannot find a clue
#: number at: 'lesmanfound under net (12)'", ~49 pages refused "no reading parses". The edge is MEASURED from the ink: when
#: print crosses it (the dark share of its pixel columns over the columns' height, TELE_CUT_INK) the edge moves left to the
#: white gutter, the first run of TELE_CUT_GAP px (at SCAN_WIDTH) without ink, less TELE_CUT_PAD; no gutter within
#: TELE_CUT_REACH of the grid's width leaves it (0.2 left a 1970-74 page whose ACROSS column starts 0.28 grids left of the edge, 1972-05-05: gutter at x 240, edge 439, "illed at drawing" and no numbers, "no ACROSS and DOWN lists"; TELE_REACH_WIDE: 0.5). Read-time only: no scan key moves.
TELE_CUT_INK, TELE_CUT_GAP, TELE_CUT_PAD, TELE_CUT_REACH = 0.02, 14, 6, 0.5

#: TELE_RULE_GUTTER: a thin rule printed inside the gutter between two page columns (1942-11-24: 3 px of ink, 12 and 14 px blank either
#: side, TELE_CUT_GAP being 20 there) split the gutter in two runs each too short for tele_left_edge's TELE_CUT_GAP, so the walk went on
#: over the neighbour column, found no gutter and left the edge inside the clue column's numbers: its first column lost every clue number
#: and no list parsed (about 50 Telegraph pages of 1942-43). A run of ink columns no wider than TELE_CUT_RULE px (at SCAN_WIDTH) with blank
#: columns on both sides (each a third of the gap at least) is the gutter's own rule, no print.
TELE_CUT_RULE = 3


def bridge_rules(ink, rule, side):
    """`ink` (the ink share of each pixel column) with every run of inked columns at most `rule` wide, blank (under TELE_CUT_INK) for at
    least `side` columns on both sides, set blank: a rule standing in a gutter, not print."""
    out = list(ink)
    n, i = len(ink), 0
    while i < n:
        if ink[i] < TELE_CUT_INK:
            i += 1
            continue
        j = i
        while j < n and ink[j] >= TELE_CUT_INK:
            j += 1
        before = 0
        while before < i and ink[i - before - 1] < TELE_CUT_INK:
            before += 1
        after = 0
        while j + after < n and ink[j + after] < TELE_CUT_INK:
            after += 1
        if j - i <= rule and before >= side and after >= side:
            for m in range(i, j):
                out[m] = 0.0
        i = j
    return out


def tele_left_edge(img, x0, top, grid):
    """`x0` (clues_left()) of the clue columns over a Gale Telegraph grid, moved left to the white gutter before the leftmost
    ink of the lines that cross it (TELE_LEFT_CUT), else `x0`: the rows from `top` to the grid's top, the pixel columns
    walked leftward from `x0`; the first TELE_CUT_GAP px wide run holding under TELE_CUT_INK ink ends the print."""
    from PIL import Image
    x0, top = int(x0), max(0, int(top))
    k = img.width / SCAN_WIDTH
    gap, reach = max(2, int(TELE_CUT_GAP * k)), int(TELE_CUT_REACH * (grid[2] - grid[0]))
    lo = max(0, x0 - reach - gap)
    if x0 < 1 or grid[1] - top < 100 or x0 - lo < 2 * gap:
        return x0
    band = img.crop((lo, top, x0 + 2, int(grid[1]))).convert("L").point(lambda v: 255 if v < 128 else 0)
    ink = [v / 255 for v in band.resize((band.width, 1), Image.BOX).getdata()]
    here = x0 - lo
    if ink[here] < TELE_CUT_INK and ink[here + 1] < TELE_CUT_INK:
        return x0  # no print crosses the edge: not cut
    ink = bridge_rules(ink, max(1, int(TELE_CUT_RULE * k)), max(1, gap // 3))
    blank = 0
    for x in range(here, -1, -1):
        if ink[x] >= TELE_CUT_INK:
            blank = 0
            continue
        blank += 1
        if blank >= gap:
            return max(0, lo + x - TELE_CUT_PAD) if x > 0 else x0
    return x0


#: HUNG_NUMBERS: four clue columns under a grid (ACROSS over the first two, DOWN under it and on) hang their numbers left of
#: the grid, further than the margin of a paper whose lists usually stand over it (15 px), so the crop began between column 1's
#: numbers and its words: no number on any of its lines, the column skipped as no clue or dropped as prose, never shown to the
#: VLM (1930-31 Telegraph). A constant 40 px does not do: the column rule stands 34-56 px left of the text and reads as a "1"
#: before a number, or the numbers reach further still. The edge is MEASURED: the text's left edge is where the pixel columns
#: under the grid turn inked after the rightmost white run (HUNG_GAP px, under HUNG_GAP_INK) from HUNG_TEXT left and right of
#: the grid's edge; a margin that stops short of HUNG_EDGE[0] left of the text is widened to the whitest pixel column HUNG_EDGE
#: left of it, between the numbers and the rule. Read over HUNG_DEPTH of the grid's width under its foot (below it the book
#: notice's box inks the gap). All in px at SCAN_WIDTH. tele_left_edge walks to a 14 px gutter, wider than any here; ft_hang
#: needs a first column with no number at all and a read already made. Read-time only: no scan key moves. In hung_fill's
#: read alone (HUNG_QUARTERS): every other window keeps its paper's margin.
HUNG_TEXT, HUNG_EDGE, HUNG_GAP, HUNG_GAP_INK, HUNG_CLEAR = (45, 30), (28, 34), 5, 0.05, 0.02
HUNG_DEPTH = 0.38
#: A column rule alone never widens the margin: what the wider crop takes in (from the measured edge to HUNG_PEEK right of
#: the old one, as deep as the lists, QUARTER_SHALLOW) must hold numbers: HUNG_ROWS runs of pixel rows or more, each
#: HUNG_DIGIT_HIGH high and HUNG_DIGIT_WIDE or more across (the two digits of a number up to HUNG_DIGIT_GAP apart), pixel
#: columns inked over HUNG_STROKE of the height left out. A rule is one such column, one run the strip's height, or
#: narrower than a digit. Numbers the old margin already holds (a digit's edge alone past it) are no run either.
HUNG_ROWS, HUNG_PEEK, HUNG_DIGIT_WIDE, HUNG_DIGIT_GAP, HUNG_DIGIT_HIGH, HUNG_STROKE = 3, 6, 5, 8, (7, 24), 0.8


def hung_rows(dark, k):
    """The numbered rows of `dark` (pixel rows of booleans, a strip of the page at a text column's left; HUNG_ROWS)."""
    rows = [[x for x, on in enumerate(row) if on] for row in dark]
    inked = {}
    for row in rows:
        for x in row:
            inked[x] = inked.get(x, 0) + 1
    stroke = {x for x, n in inked.items() if n > HUNG_STROKE * len(rows)}
    found, run = 0, []  # run: (row, first x, last x) of the widest cluster of each inked pixel row
    for y, row in enumerate(rows + [[]] * 3):
        clusters = []
        for x in (x for x in row if x not in stroke):
            if clusters and x - clusters[-1][1] - 1 <= HUNG_DIGIT_GAP * k:
                clusters[-1][1] = x
            else:
                clusters.append([x, x])
        if clusters:
            run.append((y, *max(clusters, key=lambda c: c[1] - c[0])))
        elif run and y - run[-1][0] > 1:  # one faded pixel row does not end a number
            high = run[-1][0] - run[0][0] + 1
            wide = max(r[2] for r in run) - min(r[1] for r in run) + 1
            found += HUNG_DIGIT_HIGH[0] * k <= high <= HUNG_DIGIT_HIGH[1] * k and wide >= HUNG_DIGIT_WIDE * k
            run = []
    return found


def hung_edge(ink, gx0, x0, k):
    """The left edge a crop from `x0` needs to hold the clue numbers hung left of the text under a grid whose left edge is
    `gx0`, else `x0` (HUNG_NUMBERS). `ink`: {x: share of the pixel column under the grid that is dark}; `k`: the scan's px
    per px at SCAN_WIDTH."""
    text, run = None, 0
    for x in range(int(gx0 - HUNG_TEXT[0] * k), int(gx0 + HUNG_TEXT[1] * k)):
        if ink.get(x, 0) < HUNG_GAP_INK:
            run += 1
            continue
        if run >= max(2, round(HUNG_GAP * k)):
            text = x
        run = 0
    if text is None or x0 <= text - HUNG_EDGE[0] * k:
        return x0
    left, right = max(0, int(text - HUNG_EDGE[1] * k)), int(text - HUNG_EDGE[0] * k)
    if not any(ink.get(x, 0) >= HUNG_CLEAR for x in range(right, text - max(2, round(HUNG_GAP * k)))):
        return x0  # nothing hangs there
    edge = min(range(left, right + 1), key=lambda x: (ink.get(x, 0), -x))
    return min(x0, edge) if ink.get(edge, 0) < HUNG_CLEAR else x0


def hung_margin(img, grid, margin):
    """`margin`, the paper's, widened to hold the clue numbers hung left of the first of four clue columns under `grid`
    (hung_edge)."""
    import numpy as np
    gx0, _, gx1, gy1 = (int(v) for v in grid)
    k = img.width / SCAN_WIDTH
    lo, hi = max(0, gx0 - int(80 * k)), min(img.width, gx0 + int(40 * k))
    top, foot = gy1 + int(25 * k), min(img.height, gy1 + int(QUARTER_SHALLOW * (gx1 - gx0)))
    edge_rows = int(HUNG_DEPTH * (gx1 - gx0)) - int(25 * k)
    if foot <= top or edge_rows <= 0 or hi <= lo:
        return margin
    dark = np.asarray(img.crop((lo, top, hi, foot)).convert("L")) < SUB_INK
    x0 = gx0 - margin
    edge = hung_edge(dict(zip(range(lo, hi), dark[:edge_rows].mean(axis=0).tolist())), gx0, x0, k)
    if edge >= x0 or hung_rows(dark[:, max(0, edge - lo):max(0, x0 + round(HUNG_PEEK * k) - lo)].tolist(), k) < HUNG_ROWS:
        return margin
    return gx0 - edge


#: How far right of the grid a clue line under it may end when it starts
#: well inside the grid's width (a skewed page's long line overhangs the
#: grid): the reach of the crop the RapidOCR readers read (rapid_lines()).
#: A word starting nearer the grid's edge than ACROSS_GUTTER is held to the
#: window's right edge, so a speck in the margin beside it joins no clue.
RIGHT_REACH = 30

#: The 1945-49 Times prints its last clues in a strip between the title and
#: the grid (1945-07-12: 26 and 27 down; 1945-08-10: 20, 21, 23, 24, 27 down):
#: every window began at the grid's foot or the title's foot, left of the grid,
#: and read none of it. The strip lies over the grid, from the title's foot
#: (STRIP_TITLE px up, the title box is a little tall) to the grid's top,
#: and is at least STRIP_MIN px high (anything less is paper between them).
#: 10-28: the 1940-44 Times sets its last down clues so too (1942-06-20: 22, 23, 25, 27 down in two short
#: columns over the grid's top right; 1941-11-15: 20-26 down): 149 unfiled 1940-44 Gale pages blanked only
#: that list's tail ("no reading laid a clue on it"), STRIP_TAIL rereads them.
STRIP_YEARS = ("1940", "1950")
STRIP_TITLE, STRIP_MIN, STRIP_INK, STRIP_RULE = 2, 30, 0.02, 0.6
#: Its columns split at a run of STRIP_GUTTER pixel columns holding next to no ink
#: (a rule between them does not break it), STRIP_EDGE from either end of it.
STRIP_GUTTER, STRIP_EDGE = 20, 60


def strip_over(img, grid, title, year):
    """(top, bottom, [x between columns]) of the clue strip over a 1945-49
    Times grid, or None when the page has none: the band from the title's foot
    to the grid's top is inked like text and at least STRIP_MIN px high."""
    if not STRIP_YEARS[0] <= year < STRIP_YEARS[1]:
        return None
    import numpy as np
    gx0, gy0, gx1, _ = grid
    top, bottom = title[3] - STRIP_TITLE, gy0 - 3
    if bottom - top < STRIP_MIN or bottom - top > 0.25 * (gx1 - gx0):
        return None
    ink = np.asarray(img.crop((gx0 - 5, top, gx1 + 15, bottom)).convert("L")) < 128
    if ink.mean() < STRIP_INK:
        return None
    share = ink.mean(axis=0)
    blank = share < 0.03
    runs, i = [], 0
    while i < len(blank):
        if not blank[i]:
            i += 1
            continue
        j = i
        while j < len(blank) and blank[j]:
            j += 1
        if runs and i - runs[-1][1] <= 5:
            runs[-1][1] = j
        else:
            runs.append([i, j])
        i = j
    # A gutter holds the rule printed between the columns (a short clue's
    # line end leaves a blank as wide); failing a rule, only a wide blank is one.
    inner = [(lo, hi) for lo, hi in runs if STRIP_EDGE <= (lo + hi) // 2 <= len(blank) - STRIP_EDGE]
    ruled = [(lo, hi) for lo, hi in inner if hi - lo >= STRIP_GUTTER and (share[lo:hi] > STRIP_RULE).any()]
    cuts = [gx0 - 5 + (lo + hi) // 2 for lo, hi in ruled or [r for r in inner if r[1] - r[0] >= 2 * STRIP_GUTTER]]
    return top, bottom, cuts


#: GROWN_BOX (windows(), any paper; read-time only: no scan, solution or key reads it; Telegraph 1963-10-12): a ("grow", step) read
#: moved its crop out at the edges the print ran to (window_grown) and so READ the lists' lines over the window's top, but the windows
#: columns() cuts the words into stayed where the layout put them: every word over the old top (or left of the old left edge, right of
#: the right) was dropped there as before, so the grown read laid exactly the clues the plain one did (1963-10-12, window "grow": the
#: title box taken for a clue line, 25 across, left the top at y 3685 over lists that start at 2988: 11 clues of 34 lights, as before).
#: rapid_lines notes the edges it moved (moved_edges); windows() moves the same edges of the window's outer sides out to them, the
#: top not into the grid under which the window stands (a window under the grid starts at its foot), and columns() the foot.
GROWN_BOX = contextvars.ContextVar("GROWN_BOX", default=None)


def moved_edges(held, box, grown):
    """(left, top, right, foot) of the crop `grown` where it moved out from `box`, else None, widened by the `held` ones (the same
    read's other readers)."""
    held = held or (None,) * 4
    pick = (min, min, max, max)
    return tuple(h if a == b else (c if h is None else pick[i](h, c))
                 for i, (a, b, c, h) in enumerate(zip(box, grown, grown, held)))


def grown_edges(wins, grid):
    """`wins` (windows()) with the outer edges of its main windows moved out to the edges GROWN_BOX holds: the first window's left,
    every window's top (but under the grid), the last window's right."""
    moved = GROWN_BOX.get()
    main = [w for w in wins if len(w) == 4]
    if not moved or not main:
        return wins
    left, right = min(w[0] for w in main), max(w[1] for w in main)
    out = []
    for w in wins:
        if len(w) != 4:
            out.append(w)
            continue
        x0, x1, edge, top = w
        if moved[0] is not None and x0 == left:
            x0 = min(x0, moved[0])
        if moved[2] is not None and x1 == right:
            x1, edge = max(x1, moved[2]), max(edge, moved[2])
        if moved[1] is not None and top < grid[3] - 5:
            top = min(top, moved[1])
        out.append((x0, x1, edge, top))
    return out


#: Where a clue starts inside a recogniser's line: its number ("12", "l4",
#: "I6", "18:") and a capital.
#: A stop may close the line before it with no space ("out-. .23' Fires", Gale 1956-02-16's 23 down).
#: A clue's number may carry one stray mark in front of two digits ("l33 If the use": clue_text.LEAD_NUMBER_START),
#: but not a "!" before two digits: marked_starts (MARKED_RISING) cuts that only where the number rises, and drops the mark.
NEXT_CLUE = re.compile(rf"(?<=[\s\-.])(?:\d{{1,2}}|[IlJ|!]\d|\d[IlsSoO]|(?!!){clue_text.LEAD_NUMBER_START})"
                       r"\W{0,2}\s*[A-Z\"'\u2018\u201c]")
#: The solution box's heading ("SOLUTION OF PUZZLE No. 7,091", read "SoLUTioN'orPuzzLB"), which the
#: 1950s Times sets in the row of the clue beside it: a cut like a clue's number (Gale 1952-12-13's 8 down).
SOLUTION_HEAD = re.compile(r"(?<=[\s.\-])s[o0]l[ui]t[il1]?[o0]n\W*[o0]\w?\W*p[uv]zz", re.IGNORECASE)
#: A clue's number in a line read across a gutter with the column's rule (or a speck in the gutter) read
#: as a mark glued to it, after a space: "gripping show '22 Noisome to us, the good earth ? (5).", "3 She
#: would put off ·21 Hades as a home of the arts (6).", "5 The party in defeat '25 Not very friendly, this
#: cactus (5).". NEXT_CLUE wants a space, dash or stop before the number, so split_across left the line
#: whole: the next column's clue was lost into the one before, and with one reader of two splitting it no
#: vote laid it (failure shapes r26, 10-28: Gale 1961-64's last down clues, "no reading laid a clue on
#: it", the biggest blank on unplanned unfiled Times pages). Only a rule's marks (an
#: apostrophe, a middle dot, a bar), the number then a space, and only where the rest of the line is a
#: whole clue, its count closing it (MARKED_CLOSE): a fragment cut so ("(6, '20 Rotter for whom a young",
#: "'17 Ruth uses a book of"), a colon, star or quote mark (":9: Platre (7.2.5).", "\"19 Ostensible slight
#: (7).") moved other clues in the vote (A/B over 451 pages: 26 lights lost). The mark is cut off with the
#: left half.
MARKED_NEXT = re.compile(r"(?<=\s)['‘’·|](?=\d{1,2}\.?\s+[A-Z\"'‘“])")
#: MARKED_HYPHEN: the rest may instead end on a word broken at the column's foot ("19 His type was photo-"), a
#: wrapped clue's first line having no count yet: the 1935-05-13 Times' "Heights of literary ·19 His type was photo-"
#: stayed whole, wider than either sub-column, and its clues 1 and 19 across were lost to every reading.
MARKED_CLOSE = re.compile(r"(?:\(\s*\d{1,2}(?:\s*[,.\-]\s*\d{1,2})*\s*\)\W*|[A-Za-z]-)$")

#: MARKED_RISING: a rule read as "!", "[" or "(" before a clue's number ("Engage a building !17 Grenade burst with",
#: Gale Times 1935-06-24; "[21", "(22" 1939-08-03) cuts the row too, one or two digits, and the rest of the row may
#: end on a lower-case word (a wrapped clue's first line, no count yet) if the number rises on the row's earlier
#: ones (a row's own numbers, if any, all under it).
MARKED_RISING = re.compile(r"(?<=\s)['‘’·|!\[(](?=(\d{1,2})\s+[A-Z\"'‘“])")
#: A lower-case word, then at most one stray token (a count's garbled "1": 1938-02-17 "'23 Problematic Jove 1").
#: Behind the older marks (' ‘ ’ · |) only the stray token's form is taken (a fragment ending on a bare word moved votes).
MARKED_OPEN = re.compile(r"[a-z]{2,}(?:\s+\S)?$")
MARKED_OPEN_STRAY = re.compile(r"[a-z]{2,}\s+\S$")

#: BARRED_GLUED (r222): the next column's clue number set right after the last word of the clue before it, with the rule's bar
#: or a comma or colon between and no space ("surprising|23 Famous peak dis-", "Isle|26 \"The", "occupants,17 Domestic celebra-",
#: "shaped:27 Gassed."): MARKED_NEXT wants a space before its mark and NEXT_CLUE one before the number, so split_across left the
#: Gale Times 1930-35 row whole and the clue was laid by no reading. The number must rise on the row's earlier ones and the rest
#: of the row end whole (a count, a broken word, a lower-case word, or one word and its stop).
BARRED_GLUED = re.compile(r"(?<=[A-Za-z,.:;?!)])(?:\|(?=\d{1,2}\.?\s?[A-Z\"'‘“(])|[,:;]\s?(?=(?:\d{1,2})\s[A-Z\"'‘“][a-z]))")
BARRED_WHOLE = re.compile(r"\s?(\d{1,2})\.?\s?[A-Z\"'‘“(].*")
BARRED_WORD = re.compile(r"[A-Za-z'\-]{3,}[.!?]$")


def barred_starts(text, taken=()):
    """{a clue number's place in `text`: its mark's (the number's own, behind a comma or colon)} for each BARRED_GLUED start
    not in `taken`, whose number rises on the row's earlier ones and whose rest ends whole."""
    out = {}
    for m in BARRED_GLUED.finditer(text):
        got = BARRED_WHOLE.match(text, m.end())
        if not got:
            continue
        s = got.start(1)
        rest = text[s:]
        if s in taken or s in out or not (MARKED_CLOSE.search(rest) or MARKED_OPEN.search(rest) or BARRED_WORD.search(rest.split(None, 1)[-1])):
            continue
        earlier = [int(n) for n in re.findall(r"(?<![\d(])(\d{1,2})(?=\s?[A-Z\"'])", text[:m.start()])]
        if earlier and int(got.group(1)) <= max(earlier):
            continue
        out[s] = m.start() if text[m.start()] == "|" else s
    return out


def marked_starts(text):
    """{a clue number's place in `text`: its mark's} for each MARKED_NEXT start NEXT_CLUE does not read
    (a bar it reads as a number's 1, "|5 Clue", stays its), the rest of the line closed by a count (or a broken word;
    or, behind a "!", "[" or "(" mark, a rising number and a lower-case word: MARKED_RISING), and each barred_starts
    number glued to the word before it (BARRED_GLUED)."""
    plain = {m.start() for m in NEXT_CLUE.finditer(text)}
    out = _marked_starts(text, plain)
    out.update(barred_starts(text, {*plain, *out}))
    return out


def _marked_starts(text, plain):
    out = {m.start() + 1: m.start() for m in MARKED_NEXT.finditer(text)
           if m.start() not in plain and MARKED_CLOSE.search(text, m.end())}
    for m in MARKED_RISING.finditer(text):
        if m.start() in plain or m.start() + 1 in out:
            continue
        rest = text[m.end():]
        if not (MARKED_CLOSE.search(rest)
                or (MARKED_OPEN if text[m.start()] in "![(" else MARKED_OPEN_STRAY).search(rest)):
            continue
        earlier = [int(n) for n in re.findall(r"(?<![\d(])(\d{1,2})(?=\s+[A-Z])", text[:m.start()])]
        if earlier and int(m.group(1)) <= max(earlier):
            continue
        out[m.start() + 1] = m.start()
    return out


#: QUARTER_GLUED: a clue's number glued to the words before it with no space, in a row read across a gutter by one box
#: (Gale Times 1939-08-10's "13Upset the cider on|20It does at noon(6)" over its third and fourth columns, "1Entertaining151"
#: over its first and second): NEXT_CLUE wants a space before the number, so split_across left the row whole, a box wider than
#: its column that no column's window held, and the clues 13 and 20 down, 1 across were lost to that reading. The number
#: (one or two digits, then a capital and a lower-case letter) after a letter or a rule's bar, or the last two or three
#: digits of a row ending in them after a letter, starts the next column's clue.
GLUED_NEXT = re.compile(r"(?<=[A-Za-z?!.,;|¦)])(\d{1,2})(?=[A-Z\"'‘“][a-z])|(?<=[A-Za-z])(\d{2,3})$")

GLUED_I = re.compile(r"\d{2}1")


def glued_starts(text):
    """{a glued clue number's place in `text`: where the clue before it ends (its bar before it dropped)} for each
    GLUED_NEXT start."""
    out = {}
    for m in GLUED_NEXT.finditer(text):
        s = m.start(1) if m.group(1) else m.start(2)
        out[s] = s - 1 if text[s - 1] in "|¦" else s
    return out


#: A line's opening as far as a linked clue's last number: a speck, then its numbers ("1 25, ").
LINKED_HEAD = re.compile(r"(\W*(?:\S\s+)?)\d{1,2}\s?,\s?(?:\d{1,2}\s?,\s?)*")
#: How far, in pixels at TYPICAL_LINE high text (3 1/3 lines), from a gutter a clue's number in a line read across
#: it may be placed by its share of the line's characters (at_line()).
SPLIT_SLACK = 80
#: The most a row may lie over a gutter, as a share of its width left of it, to be a
#: column's row spilled over it and not a notice across both columns (split_across).
SPLIT_SPILL = 0.35

#: A clue number set right after the rule's bar between two columns, no space between them ("theyare|23Perhaps").
BAR_NEXT = re.compile(r"[|¦!lI](?=\d{1,2}\s?[A-Z\"'‘“])")
#: UNDER_GLUED: the same number with no bar and no space after the last word of the column before it ("would17.A", "of22.Paddy's":
#: columns a narrow gutter apart read as one box); the cut falls before the number, nothing dropped.
NUMBER_GLUED = re.compile(r"(?<=[^\W\d_])(?=\d{1,2}[.,]?\s?[A-Z\"'‘“])")

#: The prize notice set right of a DOWN column that stands beside the solution box (1966-04-24: "16 Advocate the
#: possibility of bear-|Five book tokens each valued 1 1s. are"), a bar, bracket or space before it.
NOTICE_NEXT = re.compile(r"(?:\s[|¦!\[\]}↑1Il]\s?|[|¦!\[\]}↑]\s?|\s)(?=Five\s?b[o0]{2}k)", re.I)


def under_unglued(ws, gutters, height=None, numbers=False, only=False):
    """`ws` with each word read across a gutter whose text holds the next column's number glued to a bar
    (RapidOCR reads the rows of SUNDAY_UNDER's columns under the grid as one word, "theyare|23Perhapsthe...",
    4068 px wide pages, no space between them: split_across needs one) cut at the bar nearest the gutter by
    the share of the characters, the bar dropped. A word that runs from a DOWN column into the prize notice
    set beside it (NOTICE_NEXT) is cut before the notice, the clue's piece ending at the gutter."""
    out = []
    gutter, slack = at_line(ACROSS_GUTTER, height), at_line(SPLIT_SLACK, height)
    for w in ws:
        for x in gutters:
            if not (w[0] < x and w[2] > x + gutter):
                continue
            text, width = w[4], w[2] - w[0]
            at = [] if only else [(abs(w[0] + width * m.start() / len(text) - x), m.start(), m.start() + 1, False)
                                  for m in BAR_NEXT.finditer(text)]
            at += [(abs(w[0] + width * m.start() / len(text) - x), m.start(), m.start(), False) for m in NUMBER_GLUED.finditer(text)] \
                if numbers or only else []
            at += [] if only else [(abs(w[0] + width * m.start() / len(text) - x), m.start(), m.end(), True)
                                   for m in NOTICE_NEXT.finditer(text)]
            near = min((a for a in at if a[0] <= slack), default=None)
            if near is None or not text[:near[1]].strip() or not text[near[2]:].strip():
                continue
            s, e, notice = near[1], near[2], near[3]
            cut = w[0] + width * s / len(text)
            out.append((w[0], w[1], min(w[2], cut, x) if notice else min(w[2], cut), w[3], text[:s].rstrip()))
            w = (max(w[0], x + 1 if cut < x else cut), w[1], w[2], w[3], text[e:].lstrip())
        out.append(w)
    return out


#: STRADDLE_OPENS, STRADDLE_NUMBER: a row's own opening clue number, and a later clue number (one or two digits after a space, a
#: dash, a stop or a quote mark, not inside a count's bracket) followed by a space and a word of any case.
STRADDLE_OPENS = re.compile(r"\W{0,2}\d{1,2}\s+\S")
STRADDLE_NUMBER = re.compile(r"(?:(?<=[\s\-.])|(?<=[\"'\u2018\u2019\u201c\u201d]))(\d{1,2})(?=\s+[A-Za-z\"'\u2018\u201c])")


def measured_columns(words):
    """[(x0, x1, [words top to bottom])] of the print `words` (x0, y0, x1, y1, text) hold: a column is a run of words whose x extents
    overlap with no gap between them over the whole window (the white a gutter leaves), so the page's own gutters set its columns."""
    spans = []
    for w in sorted(words, key=lambda w: w[0]):
        if spans and w[0] <= spans[-1][1]:
            spans[-1][1] = max(spans[-1][1], w[2])
        else:
            spans.append([w[0], w[2]])
    return [(a, b, sorted((w for w in words if a <= w[0] and w[2] <= b), key=lambda w: w[1])) for a, b in spans]


def clipped_top_strips(words, box):
    """[(x0, y0, x1, y1)] strips of the page, one for each column of `words` (read in `box`) whose first line the box's top edge cuts:
    a column's first line stands closer under the edge than its own lines are apart (the median step between its line tops), at
    most half as far as any other column's first line, and opens mid-clue (no clue number, no heading), so the clue's lead lines lie above the edge. The strip is the column's x extent,
    from as far above the edge as the column is tall to one step under it (the first line is read again in it, to anchor the lines
    above). A column of fewer than three lines is no measure and gives none."""
    out = []
    every = measured_columns(words)
    for x0, x1, col in every:
        if len(col) < 3:
            continue
        tops = [w[1] for w in col]
        step = sorted(b - a for a, b in zip(tops, tops[1:]))[(len(tops) - 2) // 2]
        first = col[0]
        # The edge cuts the line that touches it: no other column of the page stands so close under the edge (a column set
        # after its heading, or after the clue above it in the last column, stands a margin under it; a cut one has none).
        near = first[1] - box[1]
        if step <= 0 or near >= step or STRADDLE_OPENS.match(first[4]) or clue_text.heading_of(first[4]) \
                or re.match(r"\W{0,3}\d{1,2}\b", first[4]) \
                or any(c[2] is not col and c[2] and 2 * near > c[2][0][1] - box[1] for c in every):
            continue
        out.append((x0, max(0, int(box[1] - (col[-1][3] - first[1]))), x1, int(box[1] + step)))
    return out


def lift_walk(words, found, box):
    """(`words` with the lead lines `found` (the words read in a clipped_top_strips strip) that run on above the column's first line,
    {(x0, x1): the top of the highest line the column has now}). Going up from the column's first line, each line of `found` in the
    column's x extent that ends no more than one line height above the line under it and is no heading, until the first that does
    not. Words of `found` over a word already read are dropped."""
    out = list(words)
    cut = {(s[0], s[2]) for s in clipped_top_strips(words, box)}
    tops = {}
    for x0, x1, col in measured_columns(words):
        if (x0, x1) not in cut:
            continue
        height = sorted(w[3] - w[1] for w in col)[len(col) // 2]
        top = col[0][1]
        for w in sorted((w for w in found if x0 - height <= w[0] and w[2] <= x1 + height and w[3] <= top + height // 2),
                        key=lambda w: -w[3]):
            if top - w[3] > height or clue_text.heading_of(w[4]) or any(_overlap(w, o) > 0.5 for o in out):
                break
            out.append(w)
            top = w[1]
        tops[(x0, x1)] = top
    return out, tops


def lifted_words(words, found, box):
    """`words` with the lead lines `found` (the words read in a clipped_top_strips strip) that run on above the column's first line
    (lift_walk's)."""
    return lift_walk(words, found, box)[0]


def lift_unit(words, st, box):
    """The line step (px) of the column the strip `st` of clipped_top_strips(words, box) lifts lines for: its median line step (the
    strip's foot stands one over the edge), or the median word height where that is more (a column read as one line of words a few px
    apart, or two columns' lines taken as one, gives a step of 3 px, but lift_walk's gaps are measured in the height)."""
    step = st[3] - int(box[1])
    for x0, x1, col in measured_columns(words):
        if (x0, x1) == (st[0], st[2]):
            step = max(step, sorted(w[3] - w[1] for w in col)[len(col) // 2])
    return max(1, step)


#: RULE_BAR_CUT (split_across; Gale Telegraph 1941-43 "ringed" pages, 1943-06-28 5513 and 1941-04-01 4819): the printed rule between two narrow
#: justified columns is read as a bar inside the box that spans them ("18 Behind to the last two| at in the embassy (7)": the
#: second column's first line and the third's second; "source|13\"Steak,": the first column's last line and a clue wrapped
#: at a comma). split_across cut a row only at a clue number near the gutter (NEXT_CLUE, MARKED_NEXT, BARRED_GLUED, which also
#: wants the rest of the row to end whole) or a row's short spill (SPLIT_SPILL), so a row whose far half was a clue's wrapped
#: line, or whose number's clue wrapped at a comma, stayed whole: its text, laid on the wrong light's count by every reading,
#: lost the clue ("no reading laid a clue on it"). A bar or broken bar (RULE_BAR) with print on both sides of it, standing within
#: the gutter's slack by its share of the row's characters, is that rule: the cut is there when no clue number cuts the row.
RULE_BAR = re.compile(r"[|\u00a6]")


def split_across(ws, gutters, height=None):
    """`ws` with each word read across a gutter (RapidOCR reads two
    columns' rows as one line where the gutter is narrow: "11 Scandinavian
    has no right to 12 Sympathetic type") cut at the clue number placed
    nearest that gutter, the halves either side of it. A line with no clue
    number near the gutter (a notice printed across both) stays whole. A
    word taller than `height` (a line's) spans two rows set at different
    heights: each half is given that height about its middle, so the line
    printed under either half is not read as a second copy of it."""
    out = []
    gutter, slack = at_line(ACROSS_GUTTER, height), at_line(SPLIT_SLACK, height)
    for w in ws:
        if height and w[3] - w[1] > height:
            mid = (w[1] + w[3]) / 2
            tall = (w[0], mid - height / 2, w[2], mid + height / 2, w[4])
        else:
            tall = w
        for x in gutters:
            if not (w[0] < x and w[2] > x + gutter):
                continue
            text, width = w[4], w[2] - w[0]
            starts = []
            plain = {m.start() for m in [*NEXT_CLUE.finditer(text), *SOLUTION_HEAD.finditer(text)]}
            # A number after a rule's mark (marked_starts) is cut there, the mark left with the half
            # before it and dropped from it.
            marked = {s: at for s, at in marked_starts(text).items() if at not in plain}
            glued = {s: at for s, at in glued_starts(text).items() if s not in plain and s not in marked}
            marked.update(glued)
            for s in [*sorted(plain), *sorted(marked)]:
                head = LINKED_HEAD.fullmatch(text[:s])
                if head:
                    # A linked clue's later number ("25, 21 Hamlet"): its clue opens at the list's
                    # first, after a speck at most ("1 25, 21": Gale 1963-07-01's 25 down).
                    s = len(head.group(1))
                if s:
                    starts.append(s)
            at = [(abs(w[0] + width * s / len(text) - x), s) for s in starts]
            near = min((a for a in at if a[0] <= slack), default=None)
            if near is None:
                # RULE_BAR_CUT: the rule's own bar, read inside the box where it crosses the gutter, is the cut whatever follows it.
                bars = {m.end(): m.start() for m in RULE_BAR.finditer(text) if text[:m.start()].strip() and text[m.end():].strip()}
                near = min(((abs(w[0] + width * s / len(text) - x), s) for s in bars if abs(w[0] + width * s / len(text) - x) <= slack),
                           default=None)
                if near is not None:
                    marked[near[1]] = bars[near[1]]
            barred = near is not None and near[1] in marked and RULE_BAR.match(text, marked[near[1]]) is not None
            straddled = False
            if near is None and w[0] < x - gutter and STRADDLE_OPENS.match(text):
                # A row that opens on its own clue number and holds, at the gutter, a second number and a word (any case, a mark
                # before it) is two columns' first lines read as one: NEXT_CLUE wants a capital after the number and a space
                # before it, so "4 Done by turnspits ? 22 i.e., three ells" and "in-\"'22 Joseph" were left whole, the left
                # clue lost to its neighbour (times-9843 4 down, times-10283 6 down).
                near = min(((abs(w[0] + width * m.start(1) / len(text) - x), m.start(1)) for m in STRADDLE_NUMBER.finditer(text)
                            if text[:m.start(1)].strip() and abs(w[0] + width * m.start(1) / len(text) - x) <= slack), default=None)
                straddled = near is not None
            if near is None and w[0] < x - gutter and w[2] - x <= SPLIT_SPILL * (x - w[0]) and " " in text:
                # A row's end that spilled over a narrow gutter ("(25 and part back (4,3,4) up!",
                # the next column's "Shut up! (4,4)" ending), not a notice printed across both
                # (which lies far into the next column): cut at the space nearest the gutter, so
                # the row is not taken for a notice that ends the column (FT 1981).
                spaces = [i for i, c in enumerate(text) if c == " "]
                cut = min(spaces, key=lambda i: abs(w[0] + width * i / len(text) - x))
                if abs(w[0] + width * cut / len(text) - x) <= slack and text[:cut].strip() and text[cut:].strip():
                    out.append((w[0], tall[1], x - 1, tall[3], text[:cut].rstrip()))
                    w = tall = (x, tall[1], w[2], tall[3], text[cut:].lstrip())
                    continue
            if near is None:
                if x - w[0] <= gutter and w[2] - x > x - w[0]:
                    # Starting just left of the gutter and lying mostly right
                    # of it: a skewed page's right-column line, its left edge
                    # drifted over the straight gutter.
                    w, tall = (x,) + w[1:], (x,) + tall[1:]
                continue
            # The quote mark the print set between the columns stays with neither half ("in-\"'22 Joseph"); a hyphen is the word's.
            left = text[:marked.get(near[1], near[1])].rstrip()
            out.append((w[0], tall[1], x - 1, tall[3], left.rstrip(" \"'\u2018\u2019\u201c\u201d") if straddled else left))
            rest = text[near[1]:].lstrip() if barred else text[near[1]:]
            if near[1] in glued and GLUED_I.fullmatch(rest):
                # The row's end is the next clue's number and the "I" opening it read as a 1 ("151" for "15 I").
                rest = rest[:-1] + " I"
            w = tall = (x, tall[1], w[2], tall[3], rest)
        out.append(w)
    return out


#: A clue's number glued to the last word of the clue before it in a line read across a gutter ("confused25
#: Sanctimonious", "gardener?24 You might"): SUNDAY_BAND's pages, three narrow columns to a row.
BAND_GLUED = re.compile(r"(?<=[A-Za-z?!.)\]'])(\d{1,2})(?=\s?[A-Z\"'])")

BAND_PUZZLE_NUMBER = re.compile(r"\W*(?:No\W*)?\d,?\d{3}\W*", re.I)


def band_unglued(ws, gutters):
    """`ws` with a space put before the glued clue number of each word that stands across one of `gutters`."""
    # (The puzzle's number printed after its ACROSS heading, "ACROSS 2921", is no clue's: no clue number has four digits.)
    return [(*w[:4], BAND_GLUED.sub(r" \1", w[4])) if any(w[0] < x < w[2] for x in gutters) else w
            for w in ws if not BAND_PUZZLE_NUMBER.fullmatch(w[4])]


#: Marks left of the numbers that make a strip of the page's own: so many go whatever they read as (a digit strip).
EDGE_MARKS = 6


def without_edge_marks(lines, win):
    """`lines` without the short marks (1-3 characters: "2", "NN", "11") the scan holds just left of the first of four
    clue columns' numbers, which each opened a line of its own text as a lost clue number (Gale Times 1934-12-03: a strip
    of digits at x 2016-2039, the numbers starting at 2041). A mark ends at least 2px left of where the column's numbers
    start (their median). EDGE_MARKS of them are a strip and all go. Fewer go only where they also end left of the
    nearest number above and below: on a tilted scan a real "1" or "a" can stand left of the median, never of its
    neighbours ("ns" of the print beside the column, Gale Times 1935-09-28, took the first word's place and drew the
    VLM's crop over that print: "on us the roof")."""
    x0, x1, _, top = win[:4]
    opens = sorted((w[1], w[0]) for ws in lines for w in ws
                   if x0 <= w[0] < x1 and w[1] >= top and CLUE_OPENS.match(w[4]))
    if len(opens) < 3:
        return lines
    edge = sorted(x for _, x in opens)[len(opens) // 2]
    def mark(w):
        return x0 <= w[0] and w[2] <= edge - 2 and w[1] >= top and len(w[4]) <= 3
    def clear(w):
        above = [x for y, x in opens if y <= w[1]][-1:]
        below = [x for y, x in opens if y >= w[1]][:1]
        return all(w[2] <= x - 2 for x in above + below)
    strip = sum(mark(w) for ws in lines for w in ws) >= EDGE_MARKS
    return [[w for w in ws if not (mark(w) and (strip or clear(w)))] for ws in lines]


#: A line that opens on a clue's number and a capital ("21 US aid distributed about").
NUMBERED_LINE = re.compile(r"\d{1,2}\s+[A-Z\"'‘“]")

#: r302: the Gale Sunday Times 2000-06 pages stand the first clue 85 px under its column's ACROSS/DOWN heading (2004-12-12:
#: ACROSS ends y 3889, "1 He entertains Queen" starts 3974), over GAP's 80, so each column was cut after its heading and
#: no clue was read ("no ACROSS and DOWN lists under the grid"). A column holding only its heading reaches this much further.
HEADING_ROOM = 40


def heading_room(kept, line, last, height=None):
    """HEADING_ROOM (at_line()) when `kept` is one heading line alone and `line` (the column's next) is no stop, else 0."""
    if len(kept) == 1 and clue_text.heading_of(kept[0][4]) in ("ACROSS", "DOWN") and not stops(line[4]) \
            and re.match(r"\W{0,2}\d{1,2}\b", line[4]):
        return at_line(HEADING_ROOM, height)
    return 0


def joined_through(box, x, words, measured=False):
    """Whether `words` (boxes of a word-level reading) standing in `box`'s row run on across the gutter `x` with no more
    white between them than a word space: one of them stands across `x`, or the nearest word ends left of it and the
    nearest next begins right of it within one word height (MEASURED_GUTTER: whatever the white, `x` being the page's own gutter).
    False with no word in the row (no evidence)."""
    row = [w for w in words if box[0] <= (w[0] + w[2]) / 2 <= box[2]
           and min(w[3], box[3]) - max(w[1], box[1]) > 0.5 * (w[3] - w[1])]
    if not row:
        return False
    if any(w[0] < x < w[2] for w in row):
        return True
    before = [w[2] for w in row if w[2] <= x]
    after = [w[0] for w in row if w[0] >= x]
    height = sorted(w[3] - w[1] for w in row)[len(row) // 2]
    return bool(before) and bool(after) and not measured and min(after) - max(before) <= height


def across_notices(readings, gutters, word_level=(), measured=False, glued=()):
    """[(x0, y0, x1, y1)] of the boxes of `readings` ({reader: rows of (x0, y0, x1, y1, text)}) printed across one of
    `gutters` (the x's between adjacent clue windows) as a notice, not as two columns' rows read as one box
    (NOTICE_BOXES): the box starts at_line(ACROSS_GUTTER) left of the gutter and ends as far right of it after
    split_across has cut it at any clue number near the gutter, and the words of the `word_level` readers in its row run
    on across the gutter (joined_through). Two columns' continuation lines read as one box have the gutter's white
    between their words, and are no notice. `glued`: the gutters under_unglued cuts a box at before a clue number glued to the last
    word of the column before it ("would17.A": two columns' lines read as one box, no notice: UNDER_GLUED_NOTICE)."""
    if not gutters:
        return []
    words = [w for name in word_level for ws in readings.get(name, ()) for w in ws]
    out = []
    for lines in readings.values():
        heights = sorted(w[3] - w[1] for ws in lines for w in ws)
        height = heights[len(heights) // 2] if heights else None
        reach = at_line(ACROSS_GUTTER, height)
        for ws in lines:
            for w in split_across(under_unglued(ws, glued, height, only=True) if glued else ws, gutters, height):
                if heading_of(w[4]):
                    continue
                # NOT_TEXT_BOX: a box whose letters would each stand wider than a line is tall (the tesseract reading of a printed rule
                # across the columns' heads: ".rnoce" over 485 px, 30 high, 1942-11-02) is no printed notice, and its "notice" took
                # the ACROSS heading and the first lines under it out of the columns.
                if (w[2] - w[0]) > (w[3] - w[1]) * len(str(w[4]).strip()):
                    continue
                for x in gutters:
                    if w[0] < x - reach and w[2] > x + reach and joined_through(w, x, words, measured):
                        out.append(tuple(w[:4]))
                        break
    return out


def gap_rows(words, gutters, measured=False):
    """((y0, y1, x), ...) of the rows of `words` (boxes of a word-level reading) that have white at a gutter of `gutters`: a row
    (words whose boxes share over half a word's height) with no word across the gutter, a word ending at or left of it and one
    starting at or right of it, more than the median word height apart (joined_through's word space)."""
    words = sorted((w for w in words if w[3] > w[1]), key=lambda w: (w[1] + w[3]) / 2)
    if not words or not gutters:
        return ()
    height = sorted(w[3] - w[1] for w in words)[len(words) // 2]
    rows = []
    for w in words:
        last = rows[-1] if rows else None
        if last and min(w[3], last[0][3]) - max(w[1], last[0][1]) > 0.5 * (w[3] - w[1]):
            last.append(w)
        else:
            rows.append([w])
    out = []
    for row in rows:
        for x in gutters:
            if any(w[0] < x < w[2] for w in row):
                continue
            before = [w[2] for w in row if w[2] <= x]
            after = [w[0] for w in row if w[0] >= x]
            if before and after and (measured or min(after) - max(before) > height):
                out.append((min(w[1] for w in row), max(w[3] for w in row), x))
    return tuple(out)


def joined_boxes(boxes, words):
    """The boxes of `boxes` (a recogniser's, (x0, y0, x1, y1, text)) that a row of `words` (the word-level reading's) shows
    to be two columns' lines: in the box's row, two neighbouring words with more than the median word height of white
    between them inside the box's x's (gap_rows' measure, any gutter)."""
    words = [w for w in words if w[3] > w[1]]
    if not words:
        return []
    height = sorted(w[3] - w[1] for w in words)[len(words) // 2]
    out = []
    for b in boxes:
        row = sorted((w for w in words if b[0] <= (w[0] + w[2]) / 2 <= b[2]
                      and min(w[3], b[3]) - max(w[1], b[1]) > 0.5 * (w[3] - w[1])), key=lambda w: w[0])
        if " " in str(b[4]).strip() and any(q[0] - p[2] > height for p, q in zip(row, row[1:])):
            out.append(b)
    return out


def joined_cut(ws, gaps, gutters, height=None):
    """`ws` (one row's boxes, split_across's) with each box that runs across one of `gutters` over a row of `gaps`
    (JOINED_GAPS) cut at the gutter: its text at the same share of its width, snapped to the nearest space, each half in
    its own column. The same list when none is."""
    if not gaps:
        return ws
    reach = at_line(ACROSS_GUTTER, height)
    out, changed = [], False
    for w in ws:
        rest = [w]
        for x in gutters:
            nxt = []
            for v in rest:
                text = str(v[4])
                if not (v[0] < x - reach and v[2] > x + reach and " " in text.strip()
                        and any(g[2] == x and min(v[3], g[1]) - max(v[1], g[0]) > 0.5 * (v[3] - v[1]) for g in gaps)):
                    nxt.append(v)
                    continue
                share = len(text) * (x - v[0]) / (v[2] - v[0])
                spaces = [i for i, c in enumerate(text) if c == " " and text[:i].strip() and text[i:].strip()]
                if not spaces:
                    nxt.append(v)
                    continue
                at = min(spaces, key=lambda i: abs(i - share))
                nxt.append((v[0], v[1], x - 1, v[3], text[:at].rstrip(), *v[5:]))
                nxt.append((x, v[1], v[2], v[3], text[at:].lstrip(), *v[5:]))
                changed = True
            rest = nxt
        out.extend(rest)
    return out if changed else ws


def notice_dropped(ws, notices):
    """`ws` (one row's boxes) without the boxes that stand inside a notice box of `notices` (their centre within its
    x's, their rows overlapping by more than half the box's height), the notice's own box kept."""
    keep = []
    for w in ws:
        mid = (w[0] + w[2]) / 2
        inside = tuple(w[:4]) not in notices and any(
            n[0] <= mid <= n[2] and min(w[3], n[3]) - max(w[1], n[1]) > 0.5 * (w[3] - w[1]) for n in notices)
        if not inside:
            keep.append(w)
    return keep if len(keep) != len(ws) else ws


#: STRAY_RUNS (PRINT_BESIDE): a row of a clue column holds only the clue's own line: its boxes run on from the
#: column's edge with a word space between them. A box set more than at_line(ACROSS_GUTTER) right of the boxes before it
#: in the same window and row is other print beside the column (the graphic's letters beside the Times 2006 columns,
#: "get-" / "ting medal (4)" with a "G" 105 px right of it and "against the current" with an "H": times-23318's 2 down
#: read "against the current H trend"): the row's longest run is the clue's line, the runs before it stay (a clue's number
#: set apart from its words) and a run after it goes unless it is a clue's count. A window where three or more such runs
#: open on a clue's number is two clue columns read as one window (a joined read, JOINED_ROWS): left whole.
STRAY_NUMBERED = 3


def stray_runs(rows, height=None):
    """`rows` (the boxes of each row of one clue window) without the runs STRAY_RUNS sets apart; the same list when none."""
    gap = at_line(ACROSS_GUTTER, height)
    cut, numbered = [], 0
    for part in rows:
        runs = []
        for w in sorted(part, key=lambda b: b[0]):
            if runs and w[0] - max(b[2] for b in runs[-1]) <= gap:
                runs[-1].append(w)
            else:
                runs.append([w])
        cut.append(runs)
        numbered += sum(1 for r in runs[1:] if NUMBERED_LINE.match(" ".join(str(b[4]) for b in r)))
    if numbered >= STRAY_NUMBERED or all(len(r) < 2 for r in cut):
        return rows
    out = []
    for part, runs in zip(rows, cut):
        if len(runs) < 2:
            out.append(part)
            continue
        size = [len(re.sub(r"\W", "", " ".join(str(b[4]) for b in r))) for r in runs]
        main = size.index(max(size))
        keep = [b for k, r in enumerate(runs) for b in r
                if k <= main or CLUE_COUNT_END.search(" ".join(str(c[4]) for c in r))]
        out.append(keep)
    return out


#: HUNG_QUARTERS: set for hung_fill's read alone, the four-column window of a title-over page read for the lights the chosen
#: window left blank. Every change for that layout is made under it (the measured left edge HUNG_NUMBERS, the gutters
#: sought no deeper than the lists, no column dropped as prose, one misread number, a DOWN heading over the third column),
#: so the windows a page is judged by are read as before and no clue they file is lost.
HUNG_QUARTERS = contextvars.ContextVar("HUNG_QUARTERS", default=False)


def head_over(word):
    """Whether `word` (x0, y0, x1, y1, text) is a list heading (clue_text.heading_of)."""
    return bool(clue_text.heading_of(str(word[4]).strip()))


def wide_over(wide, ws):
    """Whether the row `ws` (word boxes) stands over the row `wide` = (y, x) (UnderEdges.above) gives: its middle is over y."""
    return bool(wide and ws and (min(w[1] for w in ws) + max(w[3] for w in ws)) / 2 < wide[0])


_OPENING_NUMBER = re.compile(r"\W{0,2}(\d{1,2})(?=\s*$|\s*[A-Za-z\"'\u2018\u201c])")


def opening_numbers(boxes):
    """[(box, its clue number)] of the `boxes` (x0, y0, x1, y1, text) that open a clue line: a number alone or ahead of words."""
    out = []
    for w in boxes:
        m = _OPENING_NUMBER.match(str(w[4]))
        if m:
            out.append((w, int(m.group(1))))
    return out


_SOLUTION_WORD = re.compile(r"^\W*s[o0][l1][ui]t[il1]?[o0]n\b", re.IGNORECASE)
_SOLUTION_PUZZLE = re.compile(r"^\W*s[o0][l1][ui]t[il1]?[o0]n\W*(?:t[o0]|[o0]f)\W*p[uv]zz", re.IGNORECASE)


def under_solution(boxes, height=None):
    """The (left, foot, right) of each "SOLUTION TO PUZZLE" heading among `boxes` (x0, y0, x1, y1, text): its row's print from
    the word "Solution" on, whether one box or a word each (SUB_SOLVED)."""
    out = []
    for head in boxes:
        if not _SOLUTION_WORD.match(str(head[4])):
            continue
        row = [head]
        for w in sorted(boxes, key=lambda w: w[0]):
            if w is not head and w[0] > head[0] and w[0] - row[-1][2] <= 2 * (height or 0) \
                    and min(w[3], head[3]) - max(w[1], head[1]) > 0.5 * (w[3] - w[1]):
                row.append(w)
        if _SOLUTION_PUZZLE.match(" ".join(str(w[4]) for w in row)):
            out.append((head[0], max(w[3] for w in row), max(w[2] for w in row)))
    return out


def median_height(readings):
    """The median box height of `readings` (lists of rows of boxes), as columns() measures a line: None when there are none."""
    heights = sorted(w[3] - w[1] for rows in readings for ws in rows for w in ws)
    return heights[len(heights) // 2] if heights else None


def word_boxes(rapid):
    """The boxes of the word-level readings (ocr_clues.TESS_MODELS) among `rapid` ({reader: rows of boxes})."""
    return [w for name, rows in rapid.items() if name in ocr_clues.TESS_MODELS for ws in rows for w in ws]


def reader_rows(rapid, words):
    """[rows of boxes] of the readings among `rapid` ({reader: rows of boxes}) that are word-level (`words` True: ocr_clues.TESS_MODELS)
    or line-level (the others): the readings SUB_WORDY tells apart."""
    return [rows for name, rows in rapid.items() if (name in ocr_clues.TESS_MODELS) == words]


def _whole(w):
    """Whether nothing printed after the box `w` can go on its line: it ends on a clue's count, or is a list's heading."""
    text = str(w[4])
    return bool(_COUNT_END.search(text) or clue_text.heading_of(text))


def past_last_edge(ws, read, x0, right, height):
    """The boxes of the row `ws` that start in the ringed last column [x0, right] and end past `right` by no more than a line, their
    middle inside it, but not the end of a box of `read` (the row before any cut) that ran in from more than a line left of the
    column (RING_LAST_EDGE)."""
    line = height or 0
    ran_in = [o for o in read if o[0] < x0 - line and o[2] > right]
    return [w for w in ws if x0 <= w[0] and right < w[2] <= right + line and (w[0] + w[2]) / 2 < right
            and not any(o[2] == w[2] and o[1] < w[3] and w[1] < o[3] for o in ran_in)]


def line_continued(w, kept, gutter, word=r"\w\w"):
    """Whether the box `w` (x0, y0, x1, y1, text) is a word (holding `word`) that follows one of `kept` (boxes of the window's print)
    on its line within `gutter` px (LINE_CONTINUED)."""
    if not re.search(word, str(w[4])):
        return False
    return any(v is not w and v[2] <= w[0] + 1 and w[0] - v[2] <= gutter
               and min(v[3], w[3]) - max(v[1], w[1]) > 0.5 * (w[3] - w[1]) for v in kept)


#: SUB_FOOT (pooled_sub_cuts, any paper; telegraph-8038, 8039, 8230, 9018, measured on the cached words): a ringed or grown window's
#: reading reaches down beside the grid, where the Quick crossword's list is set further right than the DOWN column over it, and the
#: Quick's numbers cut every DOWN line over the grid: "8 Compensation for the ruin of one's / wardrobe?" read "Compensation for the /
#: wardrobe?", the line ends left in a column of their own. A cut cuts clue lines where both hold: the window's own clue print (over
#: the foot of its clue lists, window_feet) does not measure it, and that print's numbered lines run across it (runs_over). Such a
#: cut still parts the columns (leaving it out ran the heading and the print beside the grid into the list); only a box past it that
#: goes on a line from before it, a line-height's space at most and opening no clue number, stays with that line (_cut_rows),
#: unless that line is whole (_whole). No box leaves a line it was in.
def window_feet(wins, grid, above=None, left=None, right=None, clues=False):
    """The y under which columns() lays no word in each window of `wins` (windows()' tuples); with `clues`, the y each window's clue
    lists end at: the same, but a ringed column over the grid (its middle within the grid's width) holds them over the grid only."""
    gx0, gy0, gx1, gy1 = grid
    bottom = gy0 - 3 if above else right[2] if right else left[2] if left else gy1 + 1.8 * (gx1 - gx0)
    if not (above or right or left) and (GROWN_BOX.get() or (None,) * 4)[3] is not None:
        bottom = max(bottom, GROWN_BOX.get()[3])  # GROWN_BOX: the list the grown crop read on under the window's foot
    ringed = clues and getattr(left, "ink_edges", False)
    return [gy0 - 3 if ringed and gx0 < (w[0] + w[1]) / 2 < gx1 else w[4] if len(w) > 4 else bottom for w in wins]


def run_on_only(without, laid):
    """`laid`'s columns with only the lines that are `without`'s, as they were or run on, each of those once. A word that leaves
    its sub-column for its line can take with it the white space that ended that column above the list printed beside it, and
    the list's lines came in (telegraph-8038's Quick crossword). A count closes a clue, so a run-on that brings one is taken only
    where the line under it opens the next: elsewhere it is another row's, and cut the clue off there (telegraph-8074's 4 Down)."""
    spare = collections.Counter(line[4] for col in without for line in col)
    was_of = {}
    for whole in (True, False):
        for col in laid:
            for line in col:
                if id(line) in was_of:
                    continue
                was = line[4] if whole else max((o for o in spare if spare[o] and o and line[4].startswith(o + " ")), key=len, default=None)
                if was is not None and spare[was]:
                    spare[was] -= 1
                    was_of[id(line)] = was
    out = [[line for line in col if id(line) in was_of] for col in laid]
    for col in out:
        for k, (line, under) in enumerate(zip(col, col[1:])):
            if (_COUNT_END.search(line[4]) and not _COUNT_END.search(was_of[id(line)])
                    and not (_OPENING_NUMBER.match(under[4]) or clue_text.heading_of(under[4]))):
                col[k] = (*line[:4], was_of[id(line)])
    return out


def keeps_lines(old, new):
    """Whether the column text `new` is `old` with lines run on: each line of `old` inside one of its lines, its lines opening as
    lines of `old` in `old`'s order, the headings the same lines. A column the run-on took for a page's prose, or out of it, is
    not that."""
    olds, news = old.split("\n"), new.split("\n")
    after = iter(olds)  # each `any` takes up where the last one stopped
    return ([o for o in olds if clue_text.heading_of(o)] == [n for n in news if clue_text.heading_of(n)]
            and all(any(o in n for n in news) for o in olds)
            and all(any(n == o or o and n.startswith(o + " ") for o in after) for n in news if n))


def ft_stray_top(col, line, gap):
    """Whether `line` of the column `col` (columns()' merged rows, top down) lies over the column's ACROSS heading with
    more than `gap` of white space before that heading (the line just above it, whatever it is, ends over the gap): a
    clue never stands over its own list's heading, so such a line is other print."""
    heads = [o for o in col if o[0] > line[0] and clue_text.heading_of(o[4]) == "ACROSS"]
    if not heads:
        return False
    head = heads[0]
    above = [o for o in col if o[0] < head[0]]
    return bool(above) and head[0] - above[-1][1] > gap and line in above


def sunday_notice_line(text):
    """Whether `text` is a Sunday Telegraph competition notice's heading (sunday_notice_end's, no clue number to test)."""
    squeezed = text.lower().replace(" ", "")
    return bool(SUNDAY_NOTICE_HEADING.search(squeezed) or SUNDAY_PRIZE_NOTICE.search(squeezed))


def tail_spliced(cols, left):
    """`cols` (columns()) of a SUNDAY_TAIL page with the DOWN tail column's clue lines moved to where the first column's
    notice begins: the left column runs on past its last clue into the last week's prize winners (1969-04-06: 22 down, then
    "PRIZEWINNERS OF No. 424", y 5706) while the tail (23, 24 down, y 5231) stands beside its first clues, so read in column
    order the notice ended the list before the tail began."""
    if len(cols) < 2 or not cols[0] or not cols[1] or not re.match(r"\W*\d", cols[1][0][4]):
        return cols
    notice = next((i for i, ln in enumerate(cols[0]) if sunday_notice_line(ln[4])), None)
    if notice is None:
        return cols
    stop = next((i for i, ln in enumerate(cols[1]) if sunday_notice_line(ln[4])), len(cols[1]))
    return [cols[0][:notice] + cols[1][:stop], cols[0][notice:] + cols[1][stop:]] + list(cols[2:])


def down_at(lines, grid, gutters):
    """The y of the DOWN heading over the 1930 Times' first two columns,
    the median of every reading's, or None when none read it."""
    gx0, _, _, gy1 = grid
    ys = sorted(w[1] for ws in lines for w in ws
                if gx0 - 40 <= w[0] < gutters[1] and w[1] > gy1 and heading_of(w[4]) == "DOWN")
    return ys[len(ys) // 2] if ys else None


#: The VLM's own note where a line ran across the columns ("A man about town across the columns"): never a clue's words.
VLM_NOTE = re.compile(r"[ \t]*[\[(]?\x00?across the columns[\])]?", re.I)


def vlm_note_cut(text):
    """`text`, a VLM answer, without its "across the columns" notes (VLM_NOTE)."""
    return VLM_NOTE.sub("", text or "")


def four_plan(boxes, only, width):
    """[(heading, box)] of vlm_four's reading, in its order: `boxes` (vlm.boxes() of the four columns) each kept when `only`
    (the indexes to read; None: all) holds its index, the list heading ("ACROSS", "DOWN") that opens the first and third of
    the `width` columns standing before it, `box` None for a column the VLM is shown nothing of."""
    plan = []
    for k, box in enumerate(boxes):
        if only is not None and k not in only:
            continue
        heading = ("ACROSS", "DOWN")[k // 2] if k in (0, 2) and k < width else None
        if heading or box:
            plan.append((heading, box))
    return plan


def vlm_four(img, cols, only=None):
    """The VLM's reading of the 1930 clues: each of columns_of_four()'s
    columns (`cols`, every reading's) read on its own, in that order, the
    list headings put back where they open the first and third. `only`:
    the indexes of the columns to read (None: all). The columns are
    independent asks: all are spooled in one pass and waited for once
    (vlm.read_all), not each alone (WAIT_ONCE: a page's 4-7 columns waited
    one after another held a unit's slot ~220 s of a ~440 s read)."""
    width = max(len(c) for c in cols)
    plan = four_plan(vlm.boxes(img, [None] * width, cols), only, width)
    read = iter(vlm.read_all([vlm.crop(img, box) for _, box in plan if box]))
    parts = []
    for heading, box in plan:
        if heading:
            parts.append(heading)
        if box:
            parts.append(next(read))
    return "\n".join(p for p in parts if p)


def cut_at_gutters(ws, gutters, height=None):
    """`ws` with each word still read across a gutter (two columns' rows
    run into one, "1WinneroftheoGanymedetothe") cut there, at the space
    nearest its share of the characters, or at that share: no notice is
    printed across the 1930 columns but the one under them (FOUR_STOP)."""
    out = []
    for w in ws:
        for x in gutters:
            if not (w[0] < x - at_line(ACROSS_GUTTER, height) and w[2] > x + at_line(ACROSS_GUTTER, height)) or heading_of(w[4]):
                continue
            at = round(len(w[4]) * (x - w[0]) / (w[2] - w[0]))
            spaces = [m.start() for m in re.finditer(r"\s", w[4]) if abs(m.start() - at) <= 3]
            at = min(spaces, key=lambda k: abs(k - at)) if spaces else at
            out.append((w[0], w[1], x - 1, w[3], w[4][:at].strip()))
            w = (x, w[1], w[2], w[3], w[4][at:].strip())
        out.append(w)
    return out


def ruled_apart(ws):
    """`ws` with each word read across a column rule ("22Thedesert'sone|32
    Split thisaim and") cut at the "|" the rule reads as, each piece's
    x placed by its share of the characters."""
    out = []
    for w in ws:
        parts = re.split(r"\s*\|\s*", w[4])
        if len(parts) < 2:
            out.append(w)
            continue
        width = w[2] - w[0]
        for m in re.finditer(r"[^|]+", w[4]):
            if m[0].strip():
                x0 = w[0] + width * (m.start() + len(m[0]) - len(m[0].lstrip())) / len(w[4])
                out.append((round(x0), w[1], round(w[0] + width * m.end() / len(w[4])), w[3], m[0].strip()))
    return out


#: The rarest two-letter word word_split() cuts out: "me" and "no", never
#: "ut" ("entertainmeut" is a misread, not "entertain me ut").
SHORT_RANK = 1000


def word_split(word):
    """The fewest lexicon words, commonest first on a tie, that `word` is
    run together from ("hadelevenofthese" is "had eleven of these"), or
    None. A lone letter is a word only as "a" or "I", two letters only
    within SHORT_RANK."""
    low, best = word.lower(), [None] * (len(word) + 1)
    best[0] = (0, 0.0, [])
    for i in range(1, len(word) + 1):
        for j in range(max(0, i - 20), i):
            piece = low[j:i]
            if best[j] is None or (len(piece) == 1 and piece not in "ai") or not is_word(piece) \
                    or (len(piece) == 2 and (rank(piece) or SHORT_RANK + 1) > SHORT_RANK):
                continue
            c = (best[j][0] + 1, best[j][1] + math.log(rank(piece) or 10 ** 6), best[j][2] + [word[j:i]])
            if best[i] is None or c[:2] < best[i][:2]:
                best[i] = c
    return best[-1][2] if best[-1] else None


def spaced(text):
    """A reading with the words RapidOCR ran together on the small 1930
    print ("Thesepeopleare", "isno") put apart: a run of letters the
    lexicon lacks that splits whole into its words."""
    def one(m):
        word = m[0]
        if len(word) < 4 or ocr_clues.known(word):
            return word
        parts = word_split(word)
        return " ".join(parts) if parts else word
    # A clue's number run into its first word ("25Holdsan") parts first.
    text = re.sub(r"(?m)^(\W{0,2}\d{1,2}[.,]?)(?=[A-Za-z])", r"\1 ", text)
    # A speck between two words ("flat.and", "for.misdeed"), and a quote or
    # bracket run onto the word before it ("in“The", "sire?(anag.)").
    text = re.sub(r"(?<=[a-z]{2})[.,·](?=[a-z]{2})", " ", text)
    text = clue_text.space_before_quote(text)
    # Half a word broken over a line end ("esta-", "blished") is no run.
    return re.sub(r"(?<![\w\-])[A-Za-z]+(?:'[a-z]+)?(?![\w\-])", lambda m: m[0] if text[:m.start()].endswith(("-\n", "- ")) else one(m), text)


def counted(text, grid):
    """A 1930 column text with each clue's count put after it from the
    scanned grid, as later papers print it, for the parse that ends a clue
    at its count: a clue starts at a line opening on a number that names a
    light of its list above the last clue's; other lines carry it on.

    A clue whose number was lost runs into the clue before it, and the
    count, being the grid's, cannot show it. So the list must name the
    grid's lights in order: a clue followed by one of a later light than
    the next (a light skipped), or by one of its own or an earlier light,
    or ending its list before the list's last light, may hold another's
    text and is dropped, its light and the skipped ones left to the other
    readings or blank. The grid's light list says where a lost number
    was: a line opening on a capital after a clue's full stop, or on a
    misread number holding the next light's ("151 Meta-" for 15), starts
    the next light's clue."""
    lights = {(n, d): len(cells) for (n, d), cells in rg.light_cells(grid).items()}
    sections = []  # [heading, [[number, lines, guessed, dropped]]]
    for line in text.splitlines():
        heading = heading_of(line)
        if heading:
            sections.append([heading, []])
            continue
        if not sections:
            continue
        section, clues = sections[-1][0].lower(), sections[-1][1]
        last = clues[-1][0] if clues else 0
        nxt = min((n for n, d in lights if d == section and n > last), default=None)
        # The number, maybe run into its first word: "25Recipient", "21.Measures".
        m = OPENING_NUMBER.match(line)
        m = m if m and re.search(r"\d", m[1]) else None
        read = [n for n in (ftp.readings(m[1]) if m else ()) if (n, section) in lights]
        nums = sorted(n for n in read if n > last)
        # A number read with a speck ("151", "128") holding the next light's.
        speck = OPENING_SPECK.match(line)
        if nums:
            clues.append([nums[0], [line[m.end():]], False, False])
        elif read and clues:
            # A number at or before the last clue's: this list is out of
            # step with the grid here. When it is the last clue's guessed
            # number, the guess split one clue in two and this is its own.
            clues[-1][3] = True
            if clues[-1][2] and last in read:
                clues.append([last, [line[m.end():]], False, False])
            else:
                clues[-1][1].append(line)
        elif speck and nxt and str(nxt) in speck[1]:
            clues.append([nxt, [line[speck.end():]], False, False])
        elif re.match(r"\W{0,2}[A-Z]", line) and nxt and (
                re.search(r"[.!?][\"'\u2019\u201d)]?$", clues[-1][1][-1]) if clues else True):
            # A capital after a clue's full stop, or opening the list,
            # starts the next clue, its number lost ("light.. /
            # Slender-waisted."): the next light's.
            clues.append([nxt, [line.strip()], True, False])
        elif clues:
            clues[-1][1].append(line)
    out = []
    for heading, clues in sections:
        out.append(heading)
        order = sorted(n for n, d in lights if d == heading.lower())
        for k, (n, _, _, _) in enumerate(clues):
            after = [x for x in order if x > n]
            follows = clues[k + 1][0] if k + 1 < len(clues) else None
            if after[:1] != [follows] if follows else after:
                clues[k][3] = True
        # A guessed number counts on from the clue before, so a break after
        # it may lie anywhere back to the last number read: the clues
        # between are dropped with it.
        for k in range(len(clues) - 1, 0, -1):
            if clues[k][3] and clues[k][2]:
                clues[k - 1][3] = True
        out += [f"{n} " + "\n".join(lines) + f" ({lights[(n, heading.lower())]})"
                for n, lines, _, bad in clues if not bad]
    return "\n".join(out)


#: KEPT with the days (round 5 audit): width does not separate the days. Of 1938-09..1940-02 Times grid crops (cached PNG headers)
#: the median is 1,330 px every month, Sep 1938 - Jul 1939 included (quartered by quarter_print/quarter_gutters, not here), so a width
#: rule would move ~400 filed pages' primary split, unreadable offline.
#: Where, as shares of the grid's width from its left edge, each of the four columns' three gutters may lie.
QUARTER_SPANS = ((0.15, 0.35), (0.4, 0.6), (0.65, 0.85))
#: WINDOWS_BY_MEASURE: the four-column "quarters" window is tried on any page whose ink under the grid holds a gutter
#: at each of these shares of the grid's width (quarter_gutters), within QUARTER_SLACK of it, however white
#: (QUARTER_WHITE: the share of a pixel column's rows inked) the column.
QUARTER_AT = (0.25, 0.5, 0.75)
QUARTER_SLACK = 0.1
QUARTER_WHITE = 0.05


def block_wide(img, grid, lead, margin):
    """Whether the layout's crop under `grid` after the `lead` column (an (x, y) or None: from the grid's margin)
    is wider, at read_words' UPSCALE, than the RapidOCR down-scale cap (ocr_clues.RAPID_MAX_SIDE): the page-wide
    read that scales the clue block's columns down, so the block alone is read at full size ("block")."""
    left = lead[0] if lead else grid[0] - margin
    return (min(img.width, grid[2] + RIGHT_REACH) - left) * ocr_clues.UPSCALE > ocr_clues.RAPID_MAX_SIDE


def block_try(img, grid, lead, margin):
    """Whether the "block" and "halves" windows are tried on a Gale Times page, by measure on the page: its crop is
    wider than the RapidOCR cap (block_wide) or its ink under the grid has the four columns' gutters (quarter_gutters)."""
    return block_wide(img, grid, lead, margin) or quarter_gutters(img, grid)


#: SUB_COLUMNS: the Gale Times 1930-39's ACROSS and DOWN lists are each set in two narrow sub-columns, and the
#: recognisers' boxes join a line of one to the same line of the next ("1 Where the optimist ; 19 It's in
#: flight (5).", "7A current"), losing or gluing the second one's number: on the 1930-33 pages one down light
#: numbered 18-23 at the foot of the left sub-column stood "no reading laid a clue on it" (253 unfiled 1930-39
#: rows with 1-2 blank lights after CLUE_BLOCK). The window "halves" cuts the clue block at its three white
#: gutters, found in the page's ink (not from the recognisers' word boxes, which the joined lines cross):
#: the pixel columns of the crop under the grid (SUB_DEPTH of the grid's width) holding the least ink inside
#: each QUARTER_SPANS share, the middle of the widest such run.
SUB_DEPTH = 1.8
SUB_INK = 128


def ink_quarters(img, grid):
    """(first, second, third gutter, right edge) of the four sub-columns of a Gale Times clue block under
    `grid`, a tuple as under_quarters' is: each gutter in its QUARTER_SPANS share of the grid's width where the
    page's ink under the grid is least (the middle of the longest run of the least inked pixel columns)."""
    return ink_cuts(img, grid)[0]


#: TITLE_QUARTERS_SHALLOW: the book notice and the prize winners' under a title-over page's clue lists run across the columns,
#: so ink measured SUB_DEPTH grid widths deep found the first gutter inked (0.06-0.16 against QUARTER_WHITE) and the page was
#: never read in four columns (1930-31 Telegraph, its Fridays above all). For hung_fill's read the gutters are sought again in
#: the QUARTER_SHALLOW of a grid width the lists themselves fill.
QUARTER_SHALLOW = 0.55


def title_quarters(img, grid):
    """Whether the ink under a title-over page's `grid` shows four clue columns, down to SUB_DEPTH or QUARTER_SHALLOW."""
    return quarter_gutters(img, grid) or quarter_gutters(img, grid, QUARTER_SHALLOW)


def quarter_gutters(img, grid, depth=None):
    """Whether the ink under `grid` holds all three gutters of four clue columns: each ink_quarters cut within
    QUARTER_SLACK of QUARTER_AT's share of the grid's width, and the pixel columns about the first two (a few px) white
    (QUARTER_WHITE of their rows inked). `depth` as ink_cuts'."""
    cuts, share, gx0 = ink_cuts(img, grid, depth)
    width = grid[2] - grid[0]
    if width <= 0 or not len(share):
        return False
    for n, (cut, at) in enumerate(zip(cuts, QUARTER_AT)):
        if abs((cut - gx0) - at * width) > QUARTER_SLACK * width:
            return False
        k = int(cut - gx0)
        near = share[max(0, k - 2):k + 3]
        if n < 2 and (not len(near) or near.min() > QUARTER_WHITE):
            return False
    return True


def ink_cuts(img, grid, depth=None):
    """(ink_quarters' tuple, the share of each pixel column under `grid` inked, the grid's left edge), over `depth`
    (SUB_DEPTH) of the grid's width under its foot."""
    import numpy as np
    gx0, _, gx1, gy1 = grid
    width = gx1 - gx0
    ink = np.asarray(img.crop((int(gx0), int(gy1) + 5, int(gx1) + 15, min(img.height, int(gy1 + (depth or SUB_DEPTH) * width)))).convert("L")) < SUB_INK
    share = ink.mean(axis=0) if ink.size else np.zeros(int(width) + 15)
    cuts = []
    for lo, hi in QUARTER_SPANS:
        a, b = int(lo * width), int(hi * width)
        part = share[a:b]
        if not len(part):
            cuts.append(gx0 + (a + b) // 2)
            continue
        low = part <= part.min() + 0.01
        best, run = (0, a), None
        for k, flag in enumerate(list(low) + [False]):
            if flag:
                run = k if run is None else run
            elif run is not None:
                best = max(best, (k - run, a + (run + k) // 2))
                run = None
        cuts.append(gx0 + best[1])
    return tuple(cuts) + (gx1 + 15,), share, gx0


def crossing_words(lines, grid, x):
    """How many words of `lines` under the grid (its foot down 1.8 grid widths) have `x` inside them: a gutter between
    two clue columns has none (the whitest x is what under_gutter() seeks)."""
    gx0, _, gx1, gy1 = grid
    bottom = gy1 + 1.8 * (gx1 - gx0)
    return sum(1 for ws in lines for w in ws if gy1 <= w[1] < bottom and w[0] < x < w[2])


#: The second clue column under a grid opens where at least OPEN_ROWS of its rows' clue openings
#: (CLUE_OPENING) start within OPEN_ALIGN px of each other, OPEN_SPAN (shares of the grid's width from
#: its left edge) along; rows OPEN_ROW px apart are two. When the gutter under_gutter() found lies over
#: OPEN_MISS px right of it, the second column's lines start inside the first column's window, and a line
#: read across both ("of the Alpine shep-  26 Is about to study good pictures (5).", its "26" 83 px from
#: the gutter, past SPLIT_SLACK) is taken for a notice that ends the column: the gutter is sought in the
#: OPEN_REACH px left of the openings instead. Gale 1963-10-07: printed gutter ~770 px, sought in the
#: grid's middle fifth (785-929) at 864, so no reading laid 14-22 down. A page of more columns (the
#: 1939-47 Times' four, or a window under a grid guessed wrong) shows openings further right too, and
#: keeps its gutter.
OPEN_ROWS, OPEN_ALIGN, OPEN_ROW, OPEN_SPAN, OPEN_MISS, OPEN_REACH = 2, 15, 12, (0.2, 0.8), 60, 60

#: OPEN_NUMBERS (r317: ~100 Gale Independent 1996-2005 rows, a DOWN light or two "no reading laid a clue on it", 2004-12-21 No 5672's
#: 5 down): the print sets its clue numbers as boxes of their own (x 1787-1802, the words from 1830) in a column that opens inside
#: the first column's window; under_gutter() put its gutter in the numbers' own gap (1825, 38 px right of the opening, under
#: OPEN_MISS), so the second column's numbers read into the first column's lines and its clues had none ("speaking at speed (9) 24",
#: "1" "2" "3"... left over). column_start(bare=True) counts a number box whose row neighbour right of it opens with a capital.
_BARE_NUMBER = re.compile(r"\W{0,3}\d{1,2}\W{0,2}$")
_WORD_OPENS = re.compile(r"[A-Z\"'\u2018\u201c]")


def row_next(lines, w):
    """The box of `lines` nearest right of box `w` on its row (sharing over half its height), or None."""
    half = (w[3] - w[1]) / 2
    right = [o for ws in lines for o in ws if o[0] >= w[2] and min(o[3], w[3]) - max(o[1], w[1]) > half]
    return min(right, key=lambda o: o[0]) if right else None


def number_cut(lines, start, top, bottom, split):
    """Whether `split` runs between the number boxes opening the column at `start` and their words: on OPEN_ROWS or more rows
    the bare number there ends left of `split` and its row's next box begins right of it."""
    cut = 0
    for ws in lines:
        for w in ws:
            if top <= w[1] < bottom and abs(w[0] - start) <= OPEN_ALIGN and _BARE_NUMBER.match(str(w[4])):
                nxt = row_next(lines, w)
                if nxt is not None and w[2] < split <= nxt[0] and _WORD_OPENS.match(str(nxt[4])):
                    cut += 1
    return cut >= OPEN_ROWS


#: How far over the grid's top, and under its foot as a share of its height,
#: clue columns left of the grid may run.
LEFT_RISE, LEFT_DROP = 80, 0.3


def left_bottom(grid):
    return grid[3] + LEFT_DROP * (grid[3] - grid[1])


#: The share of a Beelzebub grid's width the third clue column under it runs right of the grid's left edge
#: (1996-03-10: x 985-1330 of a grid 972-1696 wide; the entry notice and the winners' list stand beside it from 1350).
IOS_THIRD = 0.5


def ios_third_right(grid):
    """The x where the third clue column under a Beelzebub grid ends."""
    return int(grid[0] + IOS_THIRD * (grid[2] - grid[0]))


def ios_fit_left(every, grid, layout, title, img):
    """The columns of a pre-1995 Beelzebub page fitted to the words of its wide read (ios_columns.fit) as an IosLeft
    running to the page's foot, or None when the words show no clue block."""
    edges = ios_columns.fit([w for ws in every for w in ws], layout, grid, title[3], img.height, img.width)
    if not edges or len(edges) < 3:
        return None
    out = ios_columns.IosLeft((edges[0], edges[1], img.height))
    out.edges, out.top = edges, title[3]
    if layout == "wrap":
        # IOS_WRAP: the first column left of the grid and the fourth right of it from the title's foot, the second and
        # third (the third may overhang the grid by a word's end) under the grid's foot.
        e = edges
        out.panes = [(e[0], e[1], e[1], title[3]), (e[1], e[2], e[2], grid[3] - 5),
                     (e[2], e[3], e[3] + 25, grid[3] - 5), (e[3], e[4], e[4], title[3])]
    if layout == "left":
        out.under = ios_third_right(grid)
    return out


#: How far under the grid's foot, as a share of its height, the one clue
#: column left of a Times Saturday prize grid runs (DOWN goes on past the
#: grid, beside the solution grids under it).
COLUMN_DROP = 1.1


def left_heads(lines, grid, heading=HEADING_ALONE):
    """The words of `lines` that head a clue column left of `grid` (left_column()): an ACROSS or DOWN (`heading`) alone on its
    line, within a grid's width left of the grid, from LEFT_RISE over its top to its foot."""
    gx0, gy0, gx1, gy1 = grid
    return [ws[0] for ws in lines if len(ws) == 1 and heading.match(ws[0][4])
            and gx0 - (gx1 - gx0) <= ws[0][0] and ws[0][2] < gx0
            and gy0 - LEFT_RISE <= ws[0][1] < gy1]


def left_column(lines, grid, margin=60, heading=HEADING_ALONE):
    """(x0, None, bottom) of the one clue column left of a grid whose title
    is over it (the 1987 Times Saturday prize: ACROSS level with the grid's
    top, DOWN running on under its foot, the last puzzles' solutions under
    the grid), from `margin` left of the column's heading; None when no
    ACROSS or DOWN alone on its line (`lines`, the djvu text's) lies within
    a grid's width left of the grid, from LEFT_RISE over its top to its
    foot (a heading under the grid, outdented or not, heads the columns
    under it)."""
    gx0, gy0, gx1, gy1 = grid
    gh = gy1 - gy0
    heads = left_heads(lines, grid, heading)
    if not heads:
        return None
    return max(0, min(w[0] for w in heads) - margin), None, gy1 + COLUMN_DROP * gh


def live_lattice(blocks, title, located):
    """The box of the live grid among lattice `blocks` ([box], lattice_blocks) of a page whose `title` box heads a located grid
    `located` (the box read as the grid), else None: the widest block that is not `located`, stands left of the title's middle, has
    the title's line within its height, and is LIVE_OVER_SOLUTION times as wide as `located`."""
    if located is None or not title:
        return None
    mid = (title[0] + title[2]) / 2
    wide = LIVE_OVER_SOLUTION * (located[2] - located[0])
    held = [b for b in blocks if tuple(b) != tuple(located) and b[2] <= mid and b[1] <= title[3] and b[3] >= title[1]
            and b[2] - b[0] >= wide]
    return max(held, key=lambda b: b[2] - b[0]) if held else None


def left_edge_print(rapid, grid, margin):
    """Whether any reader's lines of the default window under `grid` (rapid_lines' [[word]] per reader) hold print touching
    its left edge, `margin` left of the grid (window_touch)."""
    box = (max(0, grid[0] - margin), grid[3], grid[2] + RIGHT_REACH, grid[3] + 1.8 * (grid[2] - grid[0]))
    return any("L" in window_touch(box, [w for ws in lines for w in ws]) for lines in rapid.values())


#: The 2014 Times pages (Gale, from about 2014-02): the grid at the page's
#: foot with the two clue columns right of it, the second ending
#: RIGHT_SPAN of the grid's width from its right edge (a rule and the
#: solution grid, or an advert box, start just past it), the columns' gutter
#: between RIGHT_GUTTER of that span; the clues rise RIGHT_RISE over the
#: grid's top (the headings) and run RIGHT_DROP of its height under its foot.
RIGHT_SPAN, RIGHT_GUTTER, RIGHT_RISE, RIGHT_DROP = 1.055, (0.35, 0.65), 50, 0.3
#: How much of that strip must be ink for it to hold clues.
RIGHT_INK = 0.03
#: The Gale FT's clue columns right of its grid start at the title's line, above the grid's top by the title's
#: height and the gap under it, over RIGHT_RISE: the crop (and every window) began a line or two under the
#: ACROSS heading and lost 1 across, 6 across, ... ("no reading laid a clue on it", 797 of 1,418 blank-clue
#: 2000-09 rows; the page's ACROSS heading 53-76 px over the crop's top). The columns start FT_RISE_PAD over the
#: title's top, FT_RISE_MAX over the grid at most.
FT_RISE_PAD, FT_RISE_MAX = 60, 300
#: The Gale FT's clue columns run RIGHT_DROP of the grid's height under its foot, and the down list's last clue or
#: two ran on under that cut (2010-12-13's 6 down, a line under the crop's foot: "no reading laid a clue on it",
#: the single blank down clue of 67 FT rows): they run FT_DROP of it, to the page's foot at most.
FT_DROP = 0.55

#: FT_EDGE_CLEAR: a Gale FT page's second clue column can run past right_columns' fixed span (2003-12-10: the grid
#: 290-1010, x1 1769, the second column's lines to x 1800 and the third's 1825-2200): every window cut those lines
#: through their last word ("prim", "good st", "unchar", "churc" for primates, start, uncharged, church) and the
#: third column (FT_THIRD_WIDTH) at x 2165. The x1 and the third column's edge move out to the first ink-free pixel
#: column (FT_EDGE_BLANK px wide, none inked FT_EDGE_CLEAR of its height) within FT_EDGE_REACH grid widths; a gutter
#: already at the edge stays where it is.
FT_EDGE_REACH, FT_EDGE_BLANK, FT_EDGE_INK = 0.12, 6, 0.004
#: FT_EDGE_FAR: a column edge (the second column's far edge, 2004-10-13 No 11659: x 1682 of a second column inked to 1773, the grid
#: 716 wide: 91 px, 0.13 grids, past FT_EDGE_REACH) that finds no ink-free pixel columns within FT_EDGE_REACH cut the column's lines
#: through their last words and opened the third column over their tails (FT_THIRD_OPENING lost, "19 Sailor's songs" blank with
#: 22-27 down). The search goes on to FT_EDGE_FAR of the grid's width when the near one finds none.
FT_EDGE_FAR = 0.22


def ft_clear_edge(img, grid, x, top, bottom):
    """`x`, or the first x past it (FT_EDGE_REACH of the grid's width at most) from which FT_EDGE_BLANK pixel columns
    of the page between `top` and `bottom` are free of ink (so x lies in a gutter), as the columns' edge."""
    import numpy as np
    x, top, bottom = int(x), max(0, int(top)), min(img.height, int(bottom))
    ink = None
    for reach in (FT_EDGE_REACH, FT_EDGE_FAR):
        far = min(img.width, x + int(reach * (grid[2] - grid[0])) + FT_EDGE_BLANK)
        if far - x <= FT_EDGE_BLANK or bottom <= top:
            return x
        ink = (np.asarray(img.crop((x, top, far, bottom)).convert("L")) < 128).mean(axis=0) > FT_EDGE_INK
        for i in range(0, len(ink) - FT_EDGE_BLANK + 1):
            if not ink[i:i + FT_EDGE_BLANK].any():
                return x + i + FT_EDGE_BLANK // 2
    return x


def ft_foot(img, grid, right):
    """`right` (right_columns' tuple) for a Gale FT page with its foot FT_DROP of the grid's height under it,
    its far edge x1 moved out to the gutter (ft_clear_edge) its second column's lines end at."""
    x1, bottom, *rest = right
    bottom = min(img.height, max(bottom, int(grid[3] + FT_DROP * (grid[3] - grid[1]))))
    return (ft_clear_edge(img, grid, x1, grid[1], grid[3]), bottom, *rest)


#: SUNTEL_FOOT: the Gale Sunday Telegraph 1995-99's clue columns right of its left-edge grid run on under the
#: RIGHT_DROP cut (1999-09-05: grid y 3911-4677, crop foot 4906, "30 Got even" read at 4868 over the cut): the last
#: 1-3 down and across clues of 52 + 4 pages stood "no reading laid a clue on it". They run SUNTEL_DROP of the
#: grid's height under it, to the page's foot at most.
SUNTEL_DROP = 0.8


def suntel_foot(img, grid, right):
    """`right` (right_columns' tuple) for a Gale Sunday Telegraph page with its foot SUNTEL_DROP of the grid's height under it."""
    x1, bottom, *rest = right
    return (x1, min(img.height, max(bottom, int(grid[3] + SUNTEL_DROP * (grid[3] - grid[1])))), *rest)


#: FT_THIRD_RISING: stray print over a Gale FT third column's first clue (a masthead's "Emdex Trd.", 2004-11-24: y 4276 over
#: "18 It could require serum" at 4425) made its first line open on no clue number, and the whole column (18-27 down) was
#: dropped. A column whose lines open on at least FT_THIRD_RISING clue numbers rising line by line is a clue column
#: whatever stands over it (columns() drops the stray lines before the first numbered one).
FT_THIRD_RISING = 3


def ft_third_numbered(words):
    """Whether the lines of `words` (a window's (x0, y0, x1, y1, text) boxes) open on at least FT_THIRD_RISING clue numbers
    that rise from line to line."""
    nums, rows = [], []
    for w in sorted(words, key=lambda w: (w[1], w[0])):
        if rows and abs(w[1] - rows[-1][0][1]) < 0.6 * max(8, w[3] - w[1]):
            rows[-1].append(w)
        else:
            rows.append([w])
    texts = []
    for row in rows:
        line = " ".join(w[4] for w in sorted(row, key=lambda w: w[0]))
        m = re.match(r"\W{0,2}(\d{1,2})(?:\s|[A-Z\"'])", line)
        if m:
            nums.append(int(m.group(1)))
            texts.append(line)
        elif texts:
            texts[-1] += " " + line
    # FT_THIRD_COUNTED: a clue ends in its letter count "(8)"; a bridge column's numbered hands ("1 S NB 2NT NB") do not.
    counted = sum(bool(re.search(r"\(\s*\d[\d,\-\s]*\)?\W*$", t)) for t in texts)
    return len(nums) >= FT_THIRD_RISING and all(a < b for a, b in zip(nums, nums[1:])) and counted >= len(texts) / 2


def ft_rise(paper, grid, title):
    """The `rise` of right_columns for a page of `paper` with its title box `title`: the Gale FT's reach to
    FT_RISE_PAD over the title (FT_RISE_MAX at most, RIGHT_RISE at least), RIGHT_RISE for every other paper."""
    if paper.key != "galeft" or not title:
        return RIGHT_RISE
    return min(FT_RISE_MAX, max(RIGHT_RISE, int(grid[1] - title[1] + FT_RISE_PAD)))


#: INDY_SIDE_RIGHT: the Gale Independent 2000-04 page whose grid stands left of its title (locate_grid's "left") with the
#: clue columns right of the grid, under the title (2001-02-26 No 4480: grid x 270-1364, title 1391-2192, ACROSS at 1533, three
#: columns from x 1391): only the Times-family pages read the strip right of a "left" grid, the Independent's were read from a
#: crop left of it (0-247 px, no words: "too few neighbouring white cells" and "no reading parses", ~48 pages 2001-03).
INDY_SIDE_FIRST_YEARS = ("2000", "2004")


def indy_side_right(paper, d, gbox, title, kind=None):
    """Whether the Independent page `d` (grid `gbox`, title box `title`) has its clue columns right of a grid left of its title.
    The years only ORDER it: the page's own years' layout is read so, the others' as the "sideright" window after it.
    The title's width (a wide title heading the columns) is the evidence only the layout's own read asks for: the "sideright"
    window, kept only once it scores better than a poor default read (_read_best), needs just a title standing right of the
    grid (2006-03-17: a 370 px title right of a 722 px grid, its clue columns from x 3074 right beside the grid)."""
    return (kind == "sideright" and alt_window_paper(paper)
            or paper.key == "galeindependent" and year_in(INDY_SIDE_FIRST_YEARS, d.name)) \
        and gbox is not None and bool(title) and title[0] >= gbox[2] - 40 \
        and (kind == "sideright" or title[2] - title[0] >= 0.6 * (gbox[2] - gbox[0]))


#: How far in from the right clue columns' far edge (right_columns()), as a
#: share of the grid's width, right_foreign() looks for other print the
#: window cut into.
RIGHT_FOREIGN = 0.2


def right_foreign(rapid, grid, right):
    """(right, rapid): `right` (right_columns()'s (x1, bottom)) with x1 pulled
    in to the gutter before the column of other print its window reached
    into (crop_window.foreign_edge, off each reader's words: the rightmost
    any finds, so one word-level reading's chance run of blanks inside the
    clues cuts nothing), and every reading (`rapid`: {reader: [[word]]}) without the
    boxes past it; as they were when none did. right_columns()' span is a
    share of the grid's width, so on the 2005 Times page it ended inside the
    advert or solution box beside DOWN, whose line ends read into the clues
    level with them (20 down's "Books Fi") and left the last clue on no light."""
    x1, bottom, *rise = right
    reach = RIGHT_FOREIGN * (grid[2] - grid[0])
    cuts = [c for c in (crop_window.foreign_edge([w for ws in lines for w in ws], x1, reach)
                        for lines in rapid.values()) if c is not None and c > grid[2]]
    if not cuts:
        return right, rapid
    cut = max(cuts)
    return (cut, bottom, *rise), {k: [ws for ws in lines if ws and ws[0][0] < cut] for k, lines in rapid.items()}


INDY_PAGE_SHARE = (0.10, 0.425)


def loose_shaped(img, box):
    """Whether `box` on page `img` is a grid's shape (square) and INDY_PAGE_SHARE of the page's width: the
    Independent's page is scanned at 2640-4986px with the grid 17-37% of its width (shaped_on's floor refused
    2011's 722px grid on a 4986px page), and its title no measure of it (sized_for)."""
    return sized_for(box, img.width, INDY_PAGE_SHARE)


def otsu_cut(img, box):
    """Otsu's grey cut of the crop `box` of `img` (a grid: black cells on paper), 0-255."""
    hist = img.crop(box).convert("L").histogram()
    total, whole = sum(hist), sum(i * n for i, n in enumerate(hist))
    best, cut, below, below_sum = -1.0, 128, 0, 0
    for t in range(256):
        below += hist[t]
        below_sum += t * hist[t]
        if below == 0 or below == total:
            continue
        a, b = below_sum / below, (whole - below_sum) / (total - below)
        spread = below * (total - below) * (a - b) ** 2
        if spread > best:
            best, cut = spread, t + 1
    return cut


#: The Gale Independent sets its clues in three print columns right of some grids (2011-12-09: clue numbers at x 957,
#: 1311 and 1667 of a page whose grid ends at 911, 350px apart, 70-100px gutters), while right_gutter gave two windows:
#: the second held two print columns, its rows read across (the "27 King removed from" of one beside "Confirm users are"
#: of the next), the clues ran into each other and no reading laid them ("across clue [] names no light"). A clue-number
#: start (INDY_COLUMN_MIN of them within INDY_COLUMN_SNAP px of one x, over every reading) marks a print column.
INDY_COLUMN_MIN, INDY_COLUMN_SNAP = 4, 30
INDY_COLUMN_THIN = 0.5
_INDY_NUMBER_START = re.compile(r"\d{1,2}(?![\d,\-)])")
#: INDY_THREE_FULL: the starts of clue numbers a print column holds at least for indy_three_read() to count it.
INDY_THREE_FULL = 6

#: INDY_STRAY_STARTS (r318: Gale Independent "no reading parses" pages, 2003-09-06 first: ACROSS at x 986 holding 42
#: number starts, DOWN at x 1341 holding 31, the old gutter at 1703): a column's lines hold a few numbers mid-line
#: ("11 1 Empress", a split count) that fall near one x by chance (4 starts at x 1076, 3 at 1428), and indy_two_columns()
#: wanted EXACTLY two groups of INDY_COLUMN_MIN starts left of the gutter, so it read the strays for columns, cut nothing,
#: and the window held both print columns glued row by row ("no ACROSS and DOWN lists under the grid"). A group of starts
#: thinner than INDY_COLUMN_THIN of the second biggest (the smaller of two real columns) is no print column.
INDY_STRAY_STARTS = True


def indy_print_groups(groups):
    """The `groups` (indy_starts()) that are print columns: INDY_COLUMN_MIN starts or more, and with more than two such,
    INDY_COLUMN_THIN of the second biggest's starts at least (INDY_STRAY_STARTS)."""
    kept = [g for g in groups if len(g) >= INDY_COLUMN_MIN]
    if INDY_STRAY_STARTS and len(kept) > 2:
        second = sorted(len(g) for g in kept)[-2]
        kept = [g for g in kept if len(g) >= INDY_COLUMN_THIN * second]
    return kept


#: The Gale Independent 2010-14's page with ONE clue column right of its grid (the third, from the title's line down;
#: the rest of the strip is a chess column or other print) and the first two under the grid's foot, ACROSS opening
#: the first: right_columns() took the strip for the clue lists, indy_columns() found one print column, and the
#: layout read the strip alone (the ACROSS list's first 15 and the down list's end laid no clue, "no reading laid a
#: clue on it": 2012-10-22 read 16 of 31 clues) or the plain window alone (the third column's lost: 1-down to 26-across
#: blank). The two windows' words, each read already, are joined and the layout set as two under and a third beside
#: (windows_of's third), the third's head one pitch right of the second's (INDY_UNDER_PITCH, of that pitch).
INDY_UNDER_PITCH = 0.3
_INDY_LETTERS = re.compile(r"[A-Za-z]{2}")


def indy_texty(words, start):
    """Whether number-start box `start` of `words` opens a line of words: letters in its own text, or in the nearest box right
    of it (its x0 not inside it) whose rows share more than half of `start`'s height."""
    if _INDY_LETTERS.search(str(start[4])):
        return True
    half = (start[3] - start[1]) / 2
    right = [w for w in words if w[0] >= start[2] and min(w[3], start[3]) - max(w[1], start[1]) > half]
    return bool(right) and bool(_INDY_LETTERS.search(str(min(right, key=lambda w: w[0])[4])))


def indy_starts(words, x0, x1, y0, y1, texty=False):
    """The sorted x's of the clue-number starts (_INDY_NUMBER_START) of `words` in x0 <= x < x1, y0 <= y <= y1, grouped
    within INDY_COLUMN_SNAP px: [[x]], each group a print column's. With `texty`, only the starts that open a line of words."""
    groups = []
    for x in sorted(w[0] for w in words if x0 <= w[0] < x1 and y0 <= w[1] <= y1 and _INDY_NUMBER_START.match(str(w[4]))
                    and (not texty or indy_texty(words, w))):
        if groups and x - groups[-1][-1] <= INDY_COLUMN_SNAP:
            groups[-1].append(x)
        else:
            groups.append([x])
    return groups


def pitch_even(heads, floor=150):
    """Whether the three column heads `heads` are evenly pitched: the two pitches within a quarter of the larger
    and neither under `floor` px."""
    pitch = (heads[1] - heads[0], heads[2] - heads[1])
    return min(pitch) >= floor and abs(pitch[0] - pitch[1]) <= 0.25 * max(pitch)


def indy_near(grid, group):
    """Whether a print column whose number starts are `group` (indy_starts' x's) begins left of where windows_of() opens a
    third column (the grid's edge + 15): its first numbers would stand outside it."""
    return bool(group) and min(group) < grid[2] + 15


def indy_under_heads(words, gx0, gx1, gy1, margin, texty=False):
    """The x's of the print columns of clue numbers (INDY_COLUMN_MIN starts or more) in `words` under the grid x gx0-gx1, foot
    gy1, from `margin` left of it and 1.8 grid widths deep."""
    return [g[len(g) // 2] for g in indy_starts(words, gx0 - margin, gx1 + 5, gy1, gy1 + 1.8 * (gx1 - gx0), texty)
            if len(g) >= INDY_COLUMN_MIN]


def indy_under_pitch(under, head, acr, one=False):
    """The pitch of the clue columns under a grid (`under`: indy_under_heads') and the one right of it (`head`), or None when
    they are not evenly pitched: the last two under columns' pitch at least 150 px and the beside column's one more of it
    (within INDY_UNDER_PITCH). INDY_UNDER_TEXT (`one`): ONE column under the grid, the ACROSS heading's x's `acr` over its numbers,
    its continuation the column right of the grid: their pitch is the pitch."""
    if one and len(under) == 1:
        pitch = head - under[0]
        return pitch if pitch >= 150 and any(abs(x - under[0]) <= INDY_COLUMN_SNAP for x in acr) else None
    if len(under) < 2:
        return None
    pitch = under[-1] - under[-2]
    if pitch < 150 or abs((head - under[-1]) - pitch) > INDY_UNDER_PITCH * pitch:
        return None
    return pitch


def indy_span_end(words, head, top, bottom, x1):
    """The right end of the print column `words` (x0, y0, x1, y1, text) hold from the clue numbers' x `head`, rows `top` to `bottom`: the
    first measured_columns span of the words from `head` on (the bare clue numbers left out: a white strip stands between a number and its
    line), when a white strip closes it before `x1` (the window's crop edge); None when the span runs to `x1` or past it (no strip between
    the column and the print beside it: nothing measured)."""
    spans = measured_columns([w for w in words if w[0] >= head - INDY_COLUMN_SNAP and top <= w[1] <= bottom
                              and not LEVEL_NUMBER.fullmatch(str(w[4]))])
    return spans[0][1] if spans and spans[0][1] < x1 else None


#: INDY_LEAD_FOREIGN (r305: ~60 Gale Independent 1995-2014 rows, 2-7 lights "no reading laid a clue on it"): the clue window right
#: of the grid opens at the grid's edge, and a column of other print (the Saturday's "Last Saturday's solution" box and prize
#: rules, 2014-11-08: x 975-1230 against ACROSS's numbers at 1262) stands in it left of the first clue column. Its lines share
#: rows with the clues, so each row read "next Friday receive copies of the 22 Regalia from electrified": the number no longer
#: opened its line and 22, 24, 25 across laid on no light. The boxes left of the first print column of clue numbers (one of at
#: least INDY_COLUMN_MIN starts, not thinner than INDY_COLUMN_THIN of the biggest) are dropped when INDY_LEAD_FOREIGN_MIN or more
#: stand wholly left of it, the cut midway between that print's far edge and the column's numbers.
INDY_LEAD_FOREIGN_MIN = 2 * INDY_COLUMN_MIN


def lead_foreign_cut(words, left, top, x1, bottom):
    """The x left of which `words` (every reading's boxes of the clue window x `left` to `x1`, `top` to `bottom`) are other
    print: the middle of the gap between a column of at least INDY_LEAD_FOREIGN_MIN boxes ending left of the first print
    column of clue numbers and that column's numbers; None when there is no such column."""
    groups = [g for g in indy_starts(words, left, x1, top, bottom) if len(g) >= INDY_COLUMN_MIN]
    if not groups:
        return None
    big = max(len(g) for g in groups)
    groups = [g for g in groups if len(g) >= INDY_COLUMN_THIN * big]
    edge = min(groups[0])
    stands = [w for w in words if left <= w[0] and w[2] < edge - INDY_COLUMN_SNAP / 3 and top <= w[1] <= bottom]
    if len(stands) < INDY_LEAD_FOREIGN_MIN:
        return None
    return (max(w[2] for w in stands) + edge) / 2


#: INDY_BAND_CUT: a Gale Independent window right of its grid whose clue print stands in ONE narrow column (every list, ACROSS
#: and DOWN, 1998-09-28 No 3727: x 980-1330 under a title at 970) with a column of other print (a results table, an article:
#: x 1756 on) far right of it inside the same window, a blank band between them, many line heights wide: right_foreign()
#: looks for other print only within a fifth of a grid's width of the window's edge, the table's numbered lines
#: ("2 M Schumacher") ran into the DOWN list, its parse failed and 1-7 down, 26 and 27 across were laid by no reading
#: ("no reading laid a clue on it", ~11 pages 1996-99). The window is cut at the middle of a blank x-run (over every
#: reading's boxes) at least INDY_BAND_HEIGHTS median box heights wide and INDY_BAND_INNER times wider than any blank run left
#: of it, with INDY_COLUMN_MIN clue-number starts left of it and INDY_BAND_RIGHT boxes right of it, fewer than INDY_COLUMN_MIN
#: of which open as a numbered clue (crop_window.CLUE_OPENING: a third clue column, not other print).
INDY_BAND_HEIGHTS, INDY_BAND_INNER, INDY_BAND_RIGHT = 2.5, 2.0, 2
#: INDY_BAND_PROSE (r314: ~35 Gale Independent 2010-12 pages, 1, 5, 9-17 across and 22 or 24 down "no reading laid a clue on it"):
#: the clue column (x 1875-2475 on 2010-07-12 No 7406) stands left of two article columns in the same window (x 2606-4070), the
#: blank band between them only ~3 line heights wide (131 px at 43), so the article's lines ran row by row into the clue
#: column's ("1 I invested in shares, reached 25 he'd get a proper job. losing 1000"), the ACROSS list's head was lost and the
#: DOWN list stopped "cannot find a clue number at: 'legal at all, since if he wasn't legally'" (2010-09-13). A band of
#: 2.5+ line heights suffices when the print right of it is prose: under INDY_COLUMN_MIN tokens ending in a count ("(4,5)")
#: there (a clue column's lines each end in one: 8-28 on the filed 2004-05 pages' second columns, 0-1 on all 106 measured
#: prose ones). The 5.0 of the 1990s page, which carried a results table, is just the first such band.
_INDY_COUNT_END = re.compile(r"\(\d{1,2}(?:[,\-.]\d{1,2})*[).]?$|^\d{1,2}(?:[,\-]\d{1,2})*\)$")


def indy_band_edge(words):
    """The x of the middle of the blank band (see INDY_BAND_CUT) of `words` (every reading's boxes), or None."""
    import statistics
    ws = [w for w in words if w[2] > w[0]]
    if len(ws) < 5 * INDY_COLUMN_MIN:
        return None
    height = statistics.median(w[3] - w[1] for w in ws)
    lo, hi = int(min(w[0] for w in ws)), int(max(w[2] for w in ws))
    covered = [False] * (hi - lo + 1)
    for w in ws:
        for x in range(int(w[0]) - lo, int(w[2]) - lo):
            covered[x] = True
    inner, x = 0, 0
    while x < len(covered):
        if covered[x]:
            x += 1
            continue
        end = x
        while end < len(covered) and not covered[end]:
            end += 1
        a, b = x + lo, end + lo
        x = end
        if a <= lo or b > hi:
            continue
        if b - a >= INDY_BAND_HEIGHTS * height and b - a >= INDY_BAND_INNER * max(inner, 1) \
                and sum(1 for w in ws if w[2] <= a and _INDY_NUMBER_START.match(str(w[4]))) >= INDY_COLUMN_MIN \
                and sum(1 for w in ws if w[0] >= b) >= INDY_BAND_RIGHT \
                and sum(1 for w in ws if w[0] >= b and crop_window.CLUE_OPENING.match(str(w[4]))) < INDY_COLUMN_MIN \
                and sum(1 for w in ws if w[0] >= b and _INDY_COUNT_END.search(str(w[4]))) < INDY_COLUMN_MIN:
            return (a + b) // 2
        inner = max(inner, b - a)
    return None


def indy_band_cut(rapid, right):
    """(right, rapid) with the window cut at indy_band_edge() of its boxes (every reader's), as they were when there is none."""
    cut = indy_band_edge([w for lines in rapid.values() for ws in lines for w in ws])
    if cut is None or cut >= right[0]:
        return right, rapid
    return (cut, *right[1:]), {k: [ws for ws in lines if ws and ws[0][0] < cut] for k, lines in rapid.items()}


#: INDY_UNDER_SPLIT: the Gale Independent 2011-12's page with three clue columns under its grid (numbers at x 170, 420, 671 on
#: 2012-02-13, pitch 250) and other print right of them (weather, x 981): over_gutters() split the span to the print's far
#: edge in thirds (585, 957, 1399), so the first window held columns one and two row by row (column one's lines reach x 415,
#: column two's numbers start 420) and the last window only the weather: the page's first down clue was read by no
#: reading, "no reading laid a clue on it". With three evenly pitched heads of number starts in the first two windows, the
#: first window holding two, the gutters are cut just left of the second and third heads and the last window ends a
#: pitch and a tenth right of the third head (INDY_UNDER_GAP, INDY_UNDER_END).
INDY_UNDER_GAP, INDY_UNDER_END = 4, 1.1
INDY_LATE_GUTTER = True


def indy_under_columns(lines, grid, split, margin):
    """`split` (over_gutters') with its gutters cut at the left edges of the clue numbers of three evenly pitched print
    columns under the grid when its first window holds two of them, or `split` as it was."""
    gx0, _, gx1, gy1 = grid
    words = [w for ws in lines for w in ws]
    heads = [g[len(g) // 2] for g in indy_starts(words, gx0 - margin, split[1], gy1, gy1 + 1.8 * (gx1 - gx0))
             if len(g) >= INDY_COLUMN_MIN]
    if len(heads) == 3 and INDY_LATE_GUTTER and heads[1] >= split[0] and heads[2] < split[1]:
        # INDY_LATE_GUTTER: the second gutter lies right of the third column's numbers (3 evenly pitched heads, the first
        # gutter fine): those numbers joined the second column's window and their clues laid on no light.
        pitch = (heads[1] - heads[0], heads[2] - heads[1])
        if pitch_even(heads):
            return (split[0], heads[2] - INDY_UNDER_GAP, min(split[2], int(heads[2] + INDY_UNDER_END * pitch[1])))
        return split
    if len(heads) != 3 or not heads[1] < split[0]:
        return split
    if not pitch_even(heads):
        return split
    pitch = (heads[1] - heads[0], heads[2] - heads[1])
    return (heads[1] - INDY_UNDER_GAP, heads[2] - INDY_UNDER_GAP, min(split[2], int(heads[2] + INDY_UNDER_END * pitch[1])))


#: UNDER_THREE (r364: Beelzebub 1223, 1231, 1299 and 881's twins, filed with a neighbouring column's line in 24 clues, "Chapter
#: lacking interest including British food" for "... about physicist"): three print columns of clue numbers stand under a grid
#: and inside its width (x 999, 1254, 1509 under a grid 1001-1721, pitch 255), no third column overhanging it (overhang() None),
#: so the default read cut TWO windows at the grid's middle (1351): the first held print columns one and two, and every row where
#: a line of each stood level (within the row's jitter) was read as one line, the second column's words inserted in the first's
#: clue ("some (6) losing good areas of skin", "22 Chapter lacking interest including British"). Readings that agree on the
#: joined text vote it in, so nothing looked poor. The page's own evidence is the clue numbers: with three evenly pitched
#: print columns of number starts (each at least INDY_COLUMN_MIN starts, strays thinner than half the third biggest dropped) and the
#: middle gutter between the second and third, the windows are cut just left of the second and third columns' numbers
#: (INDY_UNDER_GAP), the last ending where the crop does (RIGHT_REACH past the grid). The paper does not matter: any two-window
#: read whose words show three evenly pitched number columns holds two print columns in its first window.
UNDER_THREE = True


def under_three(lines, grid, split, margin):
    """`split` (a number: the gutter between two windows under the grid) as the three windows' tuple (first, second, end)
    cut at the left edges of the clue numbers of three evenly pitched print columns under the grid when the old gutter lies
    between the second and third (UNDER_THREE), or `split` as it was."""
    if not UNDER_THREE or split is None or isinstance(split, tuple):
        return split
    gx0, _, gx1, gy1 = grid
    groups = [g for g in indy_starts([w for ws in lines for w in ws], gx0 - margin, gx1 + 5, gy1, gy1 + 1.8 * (gx1 - gx0))
              if len(g) >= INDY_COLUMN_MIN]
    if len(groups) > 3:
        # A short last list (5 clues of 30) is a column: the thin test is against the third biggest, as indy_columns().
        big = sorted(len(g) for g in groups)[-3]
        groups = [g for g in groups if len(g) >= INDY_COLUMN_THIN * big]
    heads = [g[len(g) // 2] for g in groups]
    if len(heads) != 3 or not pitch_even(heads) or not heads[1] < split < heads[2]:
        return split
    cuts = (heads[1] - INDY_UNDER_GAP, heads[2] - INDY_UNDER_GAP)
    # UNDER_THREE_WHITE: a cut is a gutter, which no more words cross than cross the gutter under_gutter() found. Number-like
    # starts that are no clue's (the letters of a solution grid under the lists, read as digits: independent-326, 1987-10-24, a
    # "column" at x 406 inside the ACROSS list) set a cut through a column of clue lines, which the windows then split in two.
    # "More than twice the gutter's, plus one": a cut through a list is crossed by a word on most of its lines, a true cut
    # by stray ones (a heading, a stretched word) at about the rate the gutter is; 2 against 1 (telegraph-10253) is that noise.
    white = crossing_words(lines, grid, split)
    if any(crossing_words(lines, grid, c) > 2 * white + 1 for c in cuts):
        return split
    return (*cuts, gx1 + RIGHT_REACH)


#: ROUTE_NOTE (read-time, any Independent read; no scan, solution or key reads it; independent-326, 1987-10-24, filed with the line ends
#: of its ACROSS lists lost and DOWN lines dropped whole, as if the first two windows were cut near x 493 and 788, while the cached readers
#: and the VLM hold every word, and no window choice reproduced it from cached words): the verdict says how the window it read was chosen,
#: kind, how many words every reading held, over (overhang's x), right, third and the cuts each window's edges came to, and the unit's
#: log prints it once for the window that won (_read_best_windows), so the next live read names the route.
def route_note(kind, every, over, right, third, split, edges):
    """One readable line: the window kind, the words of every reading, over/right/third as chosen, the split and the window edges."""
    def short(v):
        return "-" if not v else (str(tuple(int(x) if isinstance(x, (int, float)) else x for x in v)) if isinstance(v, (tuple, list)) else str(v))
    words = sum(len(ws) for ws in every)
    return (f"kind={kind or 'default'} words={words} over={short(over)} right={short(right)} third={short(third)} "
            f"split={short(split)} edges={[tuple(int(x) for x in e) for e in edges]}")


def indy_under_numbers(lines, grid, split, margin):
    """`split` (over_gutters') with its first gutter cut just left of the second print column's clue numbers when it lies
    right of them (INDY_NUMBER_GUTTER), or `split` as it was."""
    if not isinstance(split, tuple) or len(split) != 3:
        return split
    gx0, _, gx1, gy1 = grid
    groups = indy_starts([w for ws in lines for w in ws], gx0 - margin, split[1], gy1, gy1 + 1.8 * (gx1 - gx0))
    groups = [g for g in groups if len(g) >= INDY_COLUMN_MIN]
    if not groups:
        return split
    heads = [g[len(g) // 2] for g in groups if 2 * len(g) >= max(len(h) for h in groups)]
    cut = heads[1] - INDY_UNDER_GAP if len(heads) == 2 else None
    if cut is None or not cut < split[0] or not heads[1] < split[0] or not pitch_even([heads[0], cut, split[1]]):
        return split
    return (cut, split[1], split[2])


#: INDY_PAIR_PEAK, INDY_PAIR_THIN: a column's number starts within INDY_PAIR_PEAK px of one x (every reading's words hold
#: numbers inside clue text too, spread over the whole band: a head is a peak of at least INDY_PAIR_MIN starts), and the
#: third peak is under INDY_PAIR_THIN of the second's.
INDY_PAIR_PEAK, INDY_PAIR_MIN, INDY_PAIR_THIN, INDY_PAIR_APART = 6, 25, 0.85, 150


def indy_pair_heads(words, x0, x1, y0, y1):
    """The x's of the (at most two) strongest peaks of clue-number starts of `words` in x0 <= x < x1, y0 <= y <= y1,
    left to right, INDY_PAIR_APART px apart, the second at least INDY_PAIR_MIN starts and the next peak under INDY_PAIR_THIN of
    it; else []."""
    xs = sorted(w[0] for w in words if x0 <= w[0] < x1 and y0 <= w[1] <= y1 and _INDY_NUMBER_START.match(str(w[4])))
    peaks = []
    for n, x in sorted(((sum(1 for y in xs if abs(y - x) <= INDY_PAIR_PEAK), x) for x in xs), reverse=True):
        if all(abs(x - q) > INDY_PAIR_APART / 3 for _, q in peaks):
            peaks.append((n, x))
    if len(peaks) < 2 or peaks[1][0] < INDY_PAIR_MIN or len(peaks) > 2 and peaks[2][0] >= INDY_PAIR_THIN * peaks[1][0]:
        return []
    heads = sorted(x for _, x in peaks[:2])
    return heads if heads[1] - heads[0] >= INDY_PAIR_APART else []


def indy_under_pair(lines, grid, split, margin):
    """`split` (over_gutters') with its second gutter cut just left of the clue numbers of the second of TWO print columns
    under the grid (indy_pair_heads) when those numbers lie left of the old gutter (INDY_PAIR), else `split` as it was."""
    gx0, _, gx1, gy1 = grid
    words = [w for ws in lines for w in ws]
    heads = indy_pair_heads(words, gx0 - margin, split[1], gy1, gy1 + 1.8 * (gx1 - gx0))
    if not heads or not heads[1] < split[1]:
        return split
    return (min(split[0], int(heads[0] - INDY_UNDER_GAP)), int(heads[1] - INDY_UNDER_GAP),
            min(split[2], int(heads[1] + INDY_UNDER_END * (heads[1] - heads[0]))))


#: The Times' three clue columns under a grid (Gale, ~2006-12 to 2013, where
#: a box of text sits beside the grid): they are each a third of the span from
#: the grid's left edge to where the ink under it ends (overhang()), so the
#: third column overhangs the grid. The band under the grid's foot, from
#: OVER_BAND of the grid's width right of its edge, is inked like text only
#: there (a two-column page's margin is clean paper and binder holes).
OVER_BAND, OVER_DEPTH, OVER_INK = (0.08, 0.3), (0.05, 0.6), 0.03
#: How far past the grid's edge, as a share of its width, the third column
#: may end; the window (px) and ink share that make an x a column's.
OVER_REACH, OVER_WINDOW, OVER_COLUMN_INK = 0.7, 9, 0.04


def overhang(img, grid):
    """The x where a third clue column under `grid` ends (it overhangs the
    grid's right edge), or None for the usual two columns: the band right of
    the grid's edge and under its foot is inked like text (OVER_INK of it)
    and the page leaves room there."""
    gx0, gy0, gx1, gy1 = grid
    gw = gx1 - gx0
    box = (int(gx1 + OVER_BAND[0] * gw), int(gy1 + OVER_DEPTH[0] * gw),
           int(gx1 + OVER_BAND[1] * gw), int(gy1 + OVER_DEPTH[1] * gw))
    if box[2] > img.width or box[3] > img.height:
        return None
    band = img.crop(box).convert("L")
    if sum(band.histogram()[:128]) < OVER_INK * band.width * band.height:
        return None
    # Where the columns end: the last x whose neighbourhood is inked like
    # text, out to OVER_REACH (a speck or a punched hole is not a column).
    from PIL import Image
    x0, far = int(gx1 + OVER_BAND[0] * gw), min(img.width, int(gx1 + OVER_REACH * gw))
    strip = img.crop((x0, box[1], far, int(gy1 + OVER_DEPTH[1] * gw))).convert("L").point(lambda v: 255 if v < 128 else 0)
    ink = [v / 255 for v in strip.resize((strip.width, 1), Image.BOX).getdata()]
    ends = [x for x in range(len(ink)) if sum(ink[x:x + OVER_WINDOW]) >= OVER_WINDOW * OVER_COLUMN_INK]
    return x0 + ends[-1] + OVER_WINDOW if ends else None


#: INDY_DEEP_OVER: how far under the grid (a share of its width) the band for a third clue column is looked at when the
#: band beside the grid's foot is blank (a solution box or white space stands there, the column starting under it).
OVER_DEEP = 1.0


def overhang_deep(img, grid):
    """overhang()'s answer for a third clue column starting lower than OVER_DEPTH under the grid: the band beside the
    foot is not inked like text (overhang() None) but the band under it, to OVER_DEEP of the grid's width, is. The x where
    the column ends, or None."""
    gx0, _, gx1, gy1 = grid
    gw = gx1 - gx0
    x0, far = int(gx1 + OVER_BAND[0] * gw), min(img.width, int(gx1 + OVER_REACH * gw))
    top, foot = int(gy1 + OVER_DEPTH[1] * gw), int(gy1 + OVER_DEEP * gw)
    if foot > img.height or int(gx1 + OVER_BAND[1] * gw) > img.width:
        return None
    band = img.crop((x0, top, int(gx1 + OVER_BAND[1] * gw), foot)).convert("L")
    if sum(band.histogram()[:128]) < OVER_INK * band.width * band.height:
        return None
    from PIL import Image
    strip = img.crop((x0, top, far, foot)).convert("L").point(lambda v: 255 if v < 128 else 0)
    ink = [v / 255 for v in strip.resize((strip.width, 1), Image.BOX).getdata()]
    ends = [x for x in range(len(ink)) if sum(ink[x:x + OVER_WINDOW]) >= OVER_WINDOW * OVER_COLUMN_INK]
    return x0 + ends[-1] + OVER_WINDOW if ends else None


def lead_column(title, grid, margin=40):
    """(x0, top) of the clue column under a title printed left of its grid
    (the 1983-86 FT: ACROSS and the first DOWN clues there, the rest in the
    two columns under the grid): the column is centred under the title and
    ends at the grid's left edge, so it starts as far left of the title's
    middle, less `margin`."""
    cx = (title[0] + title[2]) / 2
    return max(0, int(2 * cx - grid[0]) - margin), title[3]


#: How far right of its title's left edge, as a share of the grid's width,
#: a grid under its title starts when a clue column is printed left of it.
TITLE_INDENT = 0.15

#: How wide a gap (a share of the grid's width) the title's words may leave
#: when title_left() walks its line leftward, and the ink share of a pixel
#: column that makes it the line's.
TITLE_GAP, TITLE_COL_INK = 0.07, 0.04


def title_left(img, title, grid):
    """`title` with its left edge moved out to where its printed line starts: a
    title the readers read from its second word ("CROSSWORD PUZZLE NO. 10,136"
    of "THE TIMES CROSSWORD ...", the 1962-11-02 Times) sits level with its grid,
    so indented_column() found no column left of it and the clue column was
    never cropped (every read there was refused "no reading parses")."""
    from PIL import Image
    x0, y0, x1, y1 = title
    gap = int(TITLE_GAP * (grid[2] - grid[0]))
    band = img.crop((0, y0, x0, y1)).convert("L").point(lambda v: 255 if v < 128 else 0)
    if band.width < 1:
        return title
    ink = [v / 255 for v in band.resize((band.width, 1), Image.BOX).getdata()]
    edge, blank = x0, 0
    for x in range(x0 - 1, -1, -1):
        if ink[x] >= TITLE_COL_INK:
            edge, blank = x, 0
        else:
            blank += 1
            if blank > gap:
                break
    return (edge, y0, x1, y1)


def indented_column(title, grid, margin=40):
    """(x0, top) of the clue column left of a grid under its title, set in
    from the title's left edge by TITLE_INDENT or more (the Times to
    1967-04-10: ACROSS and the first DOWN clues there, the rest in the
    columns under the grid, as lead_column()'s), else None. The column's
    numbers stand out left of the title by up to half the indent."""
    indent = grid[0] - title[0]
    if indent < TITLE_INDENT * (grid[2] - grid[0]):
        return None
    return max(0, int(title[0] - indent / 2) - margin), title[3]


#: Ink share of a pixel column under which it is a gutter's, the narrowest
#: gutter (pixels, at a 4300px page) trimmed_lead() trusts, and how far into
#: the column's span (a share of it) it looks for one.
GUTTER_INK = 0.1
GUTTER_MIN = 6
#: The widest rule (pixels) a gutter may hold.
GUTTER_RULE = 5
#: and the widest a rule printed heavy may be when its pixel columns average
#: is inked at least GUTTER_RULE_INK down the window (the 1948-11-10 Times:
#: a 7px rule between the small ads and the clue column, its two margins
#: each under GUTTER_MIN wide, so no gutter was found and the ad's line ends
#: ran into the ACROSS list: no list parsed).
GUTTER_RULE_THICK = 8
GUTTER_RULE_INK = 0.3
GUTTER_SPAN = 0.4
#: The print left of a gutter is a column of text (a share of GUTTER_DENSE
#: ink over GUTTER_LEFT pixels at least), not the sparse numbers' margin the
#: clue column hangs its text from (the 1951 Times' gap after "12").
GUTTER_LEFT = 40
GUTTER_DENSE = 0.12
#: and at least this share of those pixel columns carry ink: the margin
#: before a column of numbers is blank in part of them.
GUTTER_SOLID = 0.75


def edge_candidates(img, grid, lead):
    """[x]: the gutters left and right of lead's x0 (crop_window), the
    window's other left edges when its own fails its check."""
    x0, top = lead
    # Reach 500, not 300: a 1947 Times page with ACROSS and DOWN in two columns
    # left of the grid has its lead edge at the gutter between them, and the
    # ACROSS column's own left gutter is 350px further left (times-5369).
    return crop_window.edge_candidates(img, (max(0, x0 - 600), top, grid[0], grid[3]), x0, reach=500)


def far_edges(img, box, nominal):
    """[x]: the gutters near `nominal` with print left of them only (the far
    edge of a clue column), nearest first, the window's other right edges
    when its own fails its check."""
    return crop_window.edge_candidates(img, box, nominal, side="left")[1:]


def trimmed_lead(img, grid, lead):
    """`lead` (lead_column()'s (x0, top)) with x0 moved right to the gutter
    between the clue column and the column of print left of it, when its
    window reaches into that neighbour: lead_column() centres the window under
    the title, which on the 1945-49 Times pages starts it 100px or more left
    of the clue column (the 1949-11-19 ACROSS column reads with the small ads'
    line ends running through it, and no list parses). The gutter is the
    first run of GUTTER_MIN pixel columns with next to no ink, after dense print (from
    the title's foot to the grid's foot) in the first GUTTER_SPAN of the
    window; with none, `lead` stands."""
    import numpy as np
    x0, top = lead
    edge = grid[0]
    if edge - x0 < 200 or grid[3] <= top:
        return lead
    ink = np.asarray(img.crop((x0, top, edge, grid[3])).convert("L")) < 128
    share = ink.mean(axis=0)
    blank = share < GUTTER_INK
    last = GUTTER_SPAN * len(share)
    # A thin rule inside the gutter (inked down part of its height) does not
    # break it: gaps of GUTTER_RULE pixels or less between blank runs close;
    # failing that, a heavy rule's (GUTTER_RULE_THICK) too.
    best = None
    for thick in (False, True):
        runs, i = [], 0
        while i < len(blank):
            if not blank[i]:
                i += 1
                continue
            j = i
            while j < len(blank) and blank[j]:
                j += 1
            gap = i - runs[-1][1] if runs else 0
            if runs and (gap <= GUTTER_RULE or (thick and gap <= GUTTER_RULE_THICK
                                                and share[runs[-1][1]:i].mean() >= GUTTER_RULE_INK)):
                runs[-1][1] = j
            else:
                runs.append([i, j])
            i = j
        for lo, hi in runs:
            if lo >= last:
                break
            left = share[max(lo - GUTTER_LEFT, 0):lo]
            if hi - lo >= GUTTER_MIN and len(left) == GUTTER_LEFT and left.mean() >= GUTTER_DENSE \
                    and (left >= GUTTER_INK).mean() >= GUTTER_SOLID:
                best = hi
                break
        if best:
            break
    return (x0 + best - 2, top) if best else lead


#: IOS_ACROSS: a Gale Independent on Sunday 2001-09 page sets its Beelzebub's lists in three columns left of the grid
#: under the title (2006-09-03: title x 215-846, columns from 215, 520 and 820, the grid from 1134), ACROSS in the
#: first. trimmed_lead cut the window at the first gutter, x 520, and the ACROSS column was never read (1-30 across
#: "no reading laid a clue on it", 39 pages). The window starts at the title's printed left edge, and where it is
#: IOS_THREE grid widths wide or more it holds three columns.
#: IOS_LEAD: the window moves out to the title edge when trimmed_lead cut IOS_LEAD_GAP (40) px or more off it, not 120: the 2005-06 pages
#: trimmed 65-95 px inside their title edge, which cut the ACROSS column's first characters and its first column's clues.
IOS_LEAD_GAP, IOS_THREE, IOS_OUTDENT = 40, 1.1, 20


def ios_lead_left(img, title, grid, lead):
    """`lead` with its x0 moved out to the title's printed left edge (title_left, less IOS_OUTDENT for the outdented
    numbers) when trimmed_lead cut IOS_LEAD_GAP px or more of the page's print off its left."""
    edge = title_left(img, title, grid)[0] - IOS_OUTDENT
    return (max(0, edge), lead[1]) if lead[0] - edge >= IOS_LEAD_GAP else lead


#: A lead window (indented_column) whose left edge runs through its own clue column's numbers: the
#: 1940-45 Times sets ACROSS and DOWN in two columns left of the grid, its numbers outdented further
#: left of the title than indented_column's half indent (Gale 1944-12-09: x0 1118, the numbers from
#: 1100, so "10 White wine", "11 How Mr. Dawkins", "12 Showy" read "0 White", "1 How", "2 Showy" and
#: 10, 11, 12, 14, 18 across were laid on no light), or whose title was read from its second word
#: (1945-08-09: "THE" lost, x0 inside the ACROSS column, trimmed_lead cut at its gutter with DOWN,
#: and 1-19 across went unread). 10-28 census (failure shapes): 17 unfiled 1940-45 Gale pages so,
#: most of their across list "no reading laid a clue on it", none filed. lead_retried reads such a
#: window again from LEAD_CUT_REACH px left of the edge at most (the clearest pixel column there,
#: where the neighbour's print ends: the gap is 2-8px), or from its title's printed left edge
#: (title_left), and keeps the read only when fewer light numbers go unread (unread_numbers).
LEAD_CUT_REACH = 40
#: Boxes a reading starts at the window's left edge (within a pixel) that make it cut there.
LEAD_CUT_BOXES = 2


def lead_cut_edge(img, grid, lead, rapid):
    """The x of the clearest pixel column (the rightmost with ink under crop_window.CLEAR, else the
    least inked) within LEAD_CUT_REACH left of lead window `lead`'s x0, from its top to the grid's
    foot, when a reading of `rapid` ({reader: lines}) starts LEAD_CUT_BOXES or more boxes at x0 (the
    edge cut them); else None."""
    import numpy as np
    x0, top = int(lead[0]), int(lead[1])
    if not any(sum(1 for ws in lines for w in ws if w[0] <= x0 + 1) >= LEAD_CUT_BOXES for lines in rapid.values()):
        return None
    lo = max(0, x0 - LEAD_CUT_REACH)
    if x0 - lo < 2 or grid[3] <= top:
        return None
    share = (np.asarray(img.crop((lo, top, x0, int(grid[3]))).convert("L")) < 128).mean(axis=0)
    clear = [i for i, s in enumerate(share) if s < crop_window.CLEAR]
    return lo + (clear[-1] if clear else int(share.argmin()))


def read_cache(cache_path):
    """The JSON a reader's cache file holds, or None when it is missing or
    unreadable: a read killed mid-write (rc=-9) left an empty file, and
    every later one of the page died on it (JSONDecodeError) instead of
    reading the page again. band_words (the scan's heading bands, the
    JSONDecodeError seen in scan_unit) still reads its cache bare: a change
    there moves scan_key and rescans every Gale edition."""
    try:
        return json.loads(cache_path.read_text())
    except (OSError, ValueError):
        return None


GROWN = {}


def grow_saturated(boxes, step):
    """Whether the grown read at `step` (`boxes`: GROWN_LAST's, by step) cropped what the read at half its step did, so that a read at
    twice `step` crops it too (every touching edge is at the image's edge, or moves no further)."""
    now, before = boxes.get(step), boxes.get(step // 2) if step > 1 else None
    return now is not None and now == before


def window_measure(words):
    """(line, char, number, column, extent) in px of a window's `words` ((x0, y0, x1, y1, text) lines): the median line height, the
    median width of a character of a line of four or more, the median width of a bare clue number (twice a character when none),
    the median line width, and the print's height."""
    def median(xs, default):
        xs = sorted(xs)
        return xs[len(xs) // 2] if xs else default
    line = max(1, median([w[3] - w[1] for w in words], 1))
    long = [(w[2] - w[0]) / len(str(w[4]).strip()) for w in words if len(str(w[4]).strip()) >= 4]
    char = max(1, median(long, line / 2))
    number = median([w[2] - w[0] for w in words if re.fullmatch(r"\d{1,2}", str(w[4]).strip())], 2 * char)
    column = median([w[2] - w[0] for w in words], 0)
    extent = max([w[3] for w in words], default=0) - min([w[1] for w in words], default=0)
    return line, char, number, column, extent


def window_touch(box, words):
    """The edges ("L", "R", "B", "T") of window `box` that its `words` run to, no room beside, under or over them for one more
    character (window_measure's) or line: the window cut the print there."""
    words = [w for w in words if len(w) >= 5]
    if len(words) < 2:
        return set()
    line, char, _, _, _ = window_measure(words)
    out = set()
    if min(w[0] for w in words) - box[0] < char:
        out.add("L")
    if box[2] - max(w[2] for w in words) < char:
        out.add("R")
    if box[3] - max(w[3] for w in words) < line:
        out.add("B")
    if min(w[1] for w in words) - box[1] < line:
        out.add("T")  # GROW_TOP: no room for another line above; the lists run on over the window's top
    return out


#: GROW_WIDE (window_grown, every paper, read-time only: no scan, solution or key reads it; Gale Sunday Times 1934-09-30 and 119 other
#: unfiled 1930-58 Telegraph and Sunday Times pages, 889 blank lights "no reading laid a clue on it", 694 of them DOWN, 76 pages blank
#: in DOWN alone): the DOWN list runs on in further columns past the window's right edge (Sunday Times: three narrow columns under the
#: grid, the window ending inside the first; x 2417-3110, window to 2514). GROW_EDGE moved that edge out a median word's width (114
#: px), and a page's windows stop at VLM_WINDOWS, so the step 2 and 4 reads that would have reached the columns never came: the
#: grown read held the same one column and the same lights blank. A window whose print runs to its right edge is moved out the
#: window's own width, as many print columns again as it holds, where a word's width stood for a column.
#: GROW_WIDE_LEFT (the same measure at the left edge; Gale Sunday Times 1951-01-14, 1358, cached words: every window of the page held
#: print at its left edge, the DOWN list's first column cut mid-line, x 3122-3552 beside the lists at 3465-4300, and the left edge moved
#: out a clue number and a character, 43 px, where the column is a window's width further): a window whose print runs to its left edge
#: is moved out as far as one whose print runs to its right, never less than the number and its space.
GROW_WIDE = True


def window_grown(box, words, size, step):
    """(box moved out `step` measures at each edge window_touch says the print runs to, clamped to the image `size`; the edges
    that still touch with page beyond them): left by a clue number and its space, or (GROW_WIDE) the window's width, right by a
    line's width or the window's width, under by the print's height."""
    touch = window_touch(box, words)
    if not touch:
        return tuple(box), set()
    line, char, number, column, extent = window_measure([w for w in words if len(w) >= 5])
    x0, y0, x1, y1 = box
    if "L" in touch:
        x0 = max(0, int(x0 - step * max(number + char, (box[2] - box[0]) if GROW_WIDE else 0)))  # GROW_WIDE_LEFT: as the right edge
    if "R" in touch:
        x1 = min(size[0], int(x1 + step * max(column, line, (box[2] - box[0]) if GROW_WIDE else 0)))  # GROW_WIDE
    if "B" in touch:
        y1 = min(size[1], int(y1 + step * max(extent, line)))
    if "T" in touch:
        y0 = max(0, int(y0 - step * max(extent, line)))  # GROW_TOP: over by the print's height too
    room = {e for e, ok in (("L", x0 > 0), ("R", x1 < size[0]), ("B", y1 < size[1]), ("T", y0 > 0)) if e in touch and ok}
    return (x0, y0, x1, y1), room


def grown_window(box, cached, size, step):
    """`box` grown (window_grown) from the words the cache file `cached` holds for that window; `box` where it holds none."""
    for o in [cached, *(cached.get("more") or ())]:
        try:
            if tuple(o["box"]) == tuple(box):
                return window_grown(box, [tuple(w) for w in o["words"]], size, step)[0]
        except (KeyError, TypeError, IndexError):
            continue
    return tuple(box)


def grow_note(which, box, words, size):
    """GROWN[which]: the edges of window `box` its `words` still run to with page beyond them (the grown read's own check)."""
    GROWN[which] = window_grown(box, words, size, 1)[1]


#: A clue line's opening number, or a linked clue's numbers ("25, 21 Hamlet"), after marks.
ALONE_OPENING = re.compile(r"\W{0,3}(\d{1,2}(?:\s?,\s?\d{1,2})*)")


#: CENTRED_WORDS: a word whose centre stands in a clue column's window but whose box overhangs the window's edge by at most
#: one median line height (the head number of a clue 5 px left of its gutter, a head line's box ending past the column's
#: right edge) is cut to the window's edge: columns() takes words by their left edge and drops those ending past the right
#: edge, so the head fell to the neighbouring window and was dropped there, and the clue read "starts mid-clue".
def centred_lines(lines, wins):
    """`lines` (rows of (x0, y0, x1, y1, text)) with each word's box cut to the edges of the window of `wins`
    ((x0, x1, right, top[, foot]) each) holding its centre, when it overhangs them by at most the median line height;
    the same list when no word does."""
    heights = sorted(w[3] - w[1] for ws in lines for w in ws)
    if not heights:
        return lines
    reach = heights[len(heights) // 2]
    out, changed = [], False
    for ws in lines:
        row = []
        for w in ws:
            mid = (w[0] + w[2]) / 2
            for win in wins:
                x0, x1, edge = win[0], win[1], win[2]
                if x0 <= mid < x1:
                    lo = x0 if 0 < x0 - w[0] <= reach else w[0]
                    hi = edge if 0 < w[2] - edge <= reach and edge > lo else w[2]
                    if (lo, hi) != (w[0], w[2]):
                        w, changed = (lo, w[1], hi, *w[3:]), True
                    break
            row.append(w)
        out.append(row)
    return out if changed else lines


#: TIDIED_WORDS (read-time, tried after a poor read, kept only if _read_best scores it better; every paper offered the alternate
#: windows): a clue column's lines the first read could not parse, because of two kinds of stray print the reader's boxes carry:
#: (1) margin marks, the specks of the paper's edge, left of the column's numbers (Gale 1958-07-05: "f", "dd", "n", "s" at x 462-482
#: beside numbers at 501, and "e : 20" read as one box, so the "20" light opened no line); (2) a box that opens a numbered clue
#: in one column and runs on across the gutter into the next column's line (1959-04-17: "6 We are in contact . : accoutrements
#: (5)." x 509-1021), which columns() reads as a notice printed across both columns and ends the column on, so every clue under it
#: is lost. A mark is a box of at most two characters, or the leading specks of a box that reaches a clue number, lying left of the
#: column's own number edge (the median left edge of its numbered lines) by TIDIED_OUTSIDE of a line height; the straddling box is
#: cut at the gutter, its text at the same share of its width (snapped to a word break), each piece in its column.
TIDIED_OUTSIDE, TIDIED_NUMBERED_MIN = 0.5, 3
#: A speck is one or two letters with marks after them, or marks alone; specks are parted by spaces only (the marks class
#: excludes whitespace, so no space can be read either as a mark or as a separator: no exponential backtracking).
TIDIED_SPECKS = re.compile(r"\s*(?:[A-Za-z]{1,2}[^\w\s]*|[^\w\s]+)(?:\s+(?:[A-Za-z]{1,2}[^\w\s]*|[^\w\s]+))*\s+(?=\d{1,2}\b)")


def tidied_lines(lines, wins, lights=()):
    """`lines` (rows of (x0, y0, x1, y1, text)) with the margin marks left of each window's number edge dropped and a numbered
    clue's box that runs across a window's right edge into the next window cut there (TIDIED_WORDS), and, for the light numbers
    `lights` no box opens a line on, the box holding that number inside its text cut there (LOST_CUT, lost_cut); the same list
    when no word changed."""
    done = _tidied_lines(lines, wins)
    return lost_cut(done, lights) if lights else done


def _tidied_lines(lines, wins):
    heights = sorted(w[3] - w[1] for ws in lines for w in ws)
    if not heights:
        return lines
    height = heights[len(heights) // 2]
    edges = []
    for win in wins:
        starts = sorted(w[0] for ws in lines for w in ws if win[0] <= (w[0] + w[2]) / 2 < win[1]
                        and re.match(r"\d{1,2}\s+\S", str(w[4])) and win[0] <= w[0] < win[1])
        edges.append(starts[len(starts) // 2] if len(starts) >= TIDIED_NUMBERED_MIN else None)
    out, changed = [], False
    num_edges = number_edges(lines, height)
    for ws in lines:
        row = []
        for w in ws:
            text = str(w[4])
            k = next((i for i, win in enumerate(wins) if win[0] <= (w[0] + w[2]) / 2 < win[1]), None)
            if k is not None and edges[k] is not None:
                edge = edges[k]
                if w[2] <= edge - TIDIED_OUTSIDE * height and len(re.sub(r"\W", "", text)) <= 2:
                    changed = True
                    continue
                if w[0] < edge - TIDIED_OUTSIDE * height and (m := TIDIED_SPECKS.match(text)):
                    cut = w[0] + (w[2] - w[0]) * m.end() / max(len(text), 1)
                    w, text, changed = (min(max(cut, w[0]), w[2] - 1), *w[1:4], text[m.end():], *w[5:]), text[m.end():], True
            nxt = next((win for win in wins if win is not None and 0 <= win[0] - wins[k][1] <= 5), None) if k is not None else None
            if nxt is not None and w[2] > wins[k][1] + height and w[0] < wins[k][1] - height and NUMBERED_LINE.match(text):
                at = int(len(text) * (wins[k][1] - w[0]) / (w[2] - w[0]))
                gaps = [i for i, c in enumerate(text) if c == " "]
                if gaps:
                    at = min(gaps, key=lambda i: abs(i - at))
                    row.append((w[0], w[1], wins[k][1], w[3], text[:at].strip(), *w[5:]))
                    row.append((nxt[0], w[1], w[2], w[3], text[at:].strip(), *w[5:]))
                    changed = True
                    continue
            row.append(w)
        if row and len(num_edges) > 1:
            cut = edge_cut(row, num_edges, height)
            if cut is not row:
                row, changed = cut, True
        if row:
            out.append(row)
    return out if changed else lines


#: LOST_CUT (any paper, read-time only: no scan, solution or key reads it; rides TIDIED_WORDS' alternate window, so it is tried after
#: a poor read and kept only if _read_best scores it better). The recogniser's boxes join a line of one print column to the same
#: line of the next across a gutter too narrow for the detector, so a column's clue number stands inside a box ("1 A handy weapon
#: 18 The watery end of", "No,notabitofi7 Ournets", "2lThisbitof": 1932-33 Gale Telegraph) and no box opens a line on it: its light
#: reads "no reading laid a clue on it". split_across and edge_cut cut only at a window's gutter or a column's number edge, and
#: the page's own edges are missing when every line of a column is joined to its neighbour's. Measured on the cached words of the
#: 81 unfiled, refused or unwritten Gale Telegraph 1930s pages that hold such lights (679 blank lights; 386 had a number opening a line
#: in some cached window): this cut opens 133 more (386 of 679 to 519, 50 pages gain), the 213 such 1930-59 Sunday Times
#: pages 57 more of 1,782 (703 to 760). The page's own light numbers say what to look for: a number of `lights` that no box of the
#: reading opens a line on (opening_numbers), standing after other text in exactly one box of the reading (a number found in two
#: boxes is left, as is one in "(5)" or before Across/Down), read as a digit or the letter a digit is misread as (number_value: "l7",
#: "2l", "ll", "i7") and followed by a capital, a quote or the box's end, is cut there at its share of the box's width, as
#: split_across places a cut: the box's first part keeps its words, the rest opens on the number. A box cut twice is cut at each.
LOST_TOKEN = re.compile(r"(?<![\d(])([0-9lIi|Oo]{1,2})(?![\d)])(?=\s?[A-Z\"'‘“]|\s*$)")
LOST_REFER = re.compile(r"\s?(?:Across|Down|Ac|Dn)\b", re.I)


def number_value(token):
    """The clue number `token` (one or two characters) reads as, or None: a lone digit, or two characters of which one is a digit or
    both are the strokes a 1 is misread as (l, I, i, |: clue_text.digits_read); a letter alone is no number."""
    if len(token) == 1 and not token.isdigit():
        return None
    if len(token) == 2 and not (any(c.isdigit() for c in token) or all(c in "lIi|" for c in token)):
        return None
    digits = clue_text.digits_read(token)
    return int(digits) if digits.isdigit() and digits[0] != "0" else None


def lost_numbers_inside(text):
    """[(start, end, number)] of the clue numbers `text` holds after other text, as LOST_CUT reads them."""
    out = []
    for m in LOST_TOKEN.finditer(text):
        token = m.group(1)
        value = number_value(token)
        # Strokes alone ("ll", "ii") glued to a letter are the word's own ("Bill Smith", "Hawaii").
        if value is not None and text[:m.start()].strip() and not LOST_REFER.match(text, m.end()) \
                and (any(c.isdigit() for c in token) or not text[m.start() - 1].isalpha()):
            out.append((m.start(), m.end(), value))
    return out


def lost_cut(lines, lights):
    """`lines` (rows of (x0, y0, x1, y1, text)) with each box that holds, inside its text, a number of `lights` no box opens a line on
    cut there (LOST_CUT); the same list when none is."""
    # LOST_BOTH: a number that heads an ACROSS and a DOWN light needs two lines opening on it: one line does not account for both
    # (`lights` a Counter or a list of numbers says how many lights bear each; a set counts one each, as before).
    opened = collections.Counter(n for ws in lines for _, n in opening_numbers(ws))
    lost = {n for n, need in collections.Counter(lights).items() if opened[n] < need}
    if not lost:
        return lines
    found = {}
    for i, ws in enumerate(lines):
        for j, w in enumerate(ws):
            for start, end, value in lost_numbers_inside(str(w[4])):
                if value in lost:
                    found.setdefault(value, []).append((i, j, start, end))
    cuts = {}
    for value, at in found.items():
        if len(at) == 1:
            i, j, start, end = at[0]
            cuts.setdefault((i, j), []).append((start, end, value))
    if not cuts:
        return lines
    out = []
    for i, ws in enumerate(lines):
        row = []
        for j, w in enumerate(ws):
            if (i, j) not in cuts:
                row.append(w)
                continue
            text, width = str(w[4]), w[2] - w[0]
            marks = sorted(cuts[(i, j)])
            xs = [w[0] + width * start / len(text) for start, _, _ in marks]
            first = rule_residue(text[:marks[0][0]].rstrip())
            row.append((w[0], w[1], xs[0] - 1, w[3], first, *w[5:]))
            for k, (start, end, value) in enumerate(marks):
                stop = marks[k + 1][0] if k + 1 < len(marks) else len(text)
                rest = text[end:stop].strip() if k + 1 == len(marks) else rule_residue(text[end:stop].rstrip()).strip()
                row.append((xs[k], w[1], xs[k + 1] - 1 if k + 1 < len(marks) else w[2], w[3], f"{value} {rest}".strip(), *w[5:]))
        out.append(row)
    return out


#: EDGE_CUT (r373; rides TIDIED_WORDS' alternate window, so it is tried only after a poor read, kept only if _read_best scores it
#: better, every paper offered the alternate windows; no scan key moves): a recogniser's box that runs across a print column's
#: number edge is two columns' lines read as one. Telegraph 1932-49 pages, the newest 40 first reads: ~26 lost clues "no reading
#: laid a clue on it", and of 8 pages examined the cached words of 3 held the lost clue in a joined box that columns() then took
#: for a notice or left in the wrong column: 1943-06-28's 18 across, "18 Behind to the last two| at in the embassy (7)" x 3861-4544
#: (the second column's first line, level with the ACROSS heading, joined to the line beside it: the word-level reading's gap
#: there is 16 px, under a word's height, so JOINED_GAPS saw no white), 1943-06-25's "2 Not the kind of peoplei4 With it a
#: graduate27 The last ..." x 3498-4574 (three columns' first lines, each number glued to the word before it with a space after
#: it: GLUED_NEXT wants none), 1942-06-17's "accepted33 Choose". split_across cuts only at the windows' gutters, and tidied_lines
#: only where a window starts within 5 px of the box's own window's right edge; the print's columns do not always stand on them.
#: The page measures its own columns: the left edge shared by TIDIED_NUMBERED_MIN or more lines that open a clue (the median of
#: each run of edges within one ACROSS_GUTTER of each other) is a column's number edge. A box that starts a gutter left of such an
#: edge and ends a gutter right of it cannot be one column's line: it is cut there, at the clue number near the edge
#: (split_across's cut, plus a number glued to the word before it behind a space: GLUED_SPACED), else, when the box itself opens
#: a clue, at the space nearest its share of the width (the rest is the clue before it, carried over from the column before).
#: A box that opens no clue and holds no number at the edge (a notice printed across the columns) is left whole.
GLUED_SPACED = re.compile(r"(?<=[A-Za-z?!.,;|¦)])(\d{1,2})(?=\s[A-Z\"'‘“])")
#: Rule marks the print's column rule leaves at the end of the half before the cut.
EDGE_RULE = "|¦ "

#: A line that opens on a clue's number and a capital, a reader's space after the number lost or not ("27The last of").
NUMBERED_EDGE = re.compile(r"\d{1,2}\s*[A-Z\"'‘“]")
#: RULE_RESIDUE: the print's column rule, cut with the half before it, reads as a letter a vertical stroke looks like, glued to that
#: half's last word ("two|" by one reader, "twoL" by the other; "peoplei"): the word without it is the lexicon's, and with it is not.
RULE_GLYPHS = "iIlL1"


def rule_residue(text):
    """`text`, the half of a box before a column edge it was cut at, without the rule's marks at its end: EDGE_RULE, and a last
    word of three or more letters ending in one of RULE_GLYPHS that the lexicon lacks and has without it."""
    text = text.rstrip(EDGE_RULE)
    m = re.search(r"[A-Za-z]{3,}$", text)
    if m and m.group()[-1] in RULE_GLYPHS and not ocr_clues.is_word(m.group()) and ocr_clues.is_word(m.group()[:-1]):
        return text[:-1].rstrip(EDGE_RULE)
    return text


def number_edges(lines, height):
    """[x] the left edge of each print column of `lines` (rows of (x0, y0, x1, y1, text)): the median left edge of each run of at
    least TIDIED_NUMBERED_MIN boxes that open a clue (NUMBERED_EDGE), the run's edges within at_line(ACROSS_GUTTER) of each other."""
    reach = at_line(ACROSS_GUTTER, height)
    starts = sorted(w[0] for ws in lines for w in ws if NUMBERED_EDGE.match(str(w[4])))
    edges, run = [], []
    for x in [*starts, None]:
        if run and (x is None or x - run[-1] > reach):
            if len(run) >= TIDIED_NUMBERED_MIN:
                edges.append(run[len(run) // 2])
            run = []
        if x is not None:
            run.append(x)
    return edges


def edge_cut(ws, edges, height):
    """`ws` (one row's boxes) with each box that starts at least at_line(ACROSS_GUTTER) left of a column number edge of `edges`
    (number_edges) and ends as far right of it cut there (EDGE_CUT); `ws` itself when none is."""
    reach, slack = at_line(ACROSS_GUTTER, height), at_line(SPLIT_SLACK, height)
    out, changed = [], False
    for w in ws:
        rest = [w]
        for e in edges:
            nxt = []
            for v in rest:
                text = str(v[4])
                if not (v[0] < e - reach and v[2] > e + reach and text.strip()):
                    nxt.append(v)
                    continue
                x = e - 4
                # Only a box that opens a clue is cut at a number by split_across: the run-in solution under the lists
                # ("2. Archaic; 3. Door; 4. Retinue") holds numbers at every edge and is no clue's line.
                pieces = split_across([v], [x], height) if NUMBERED_LINE.match(text) else [v]
                if len(pieces) > 1:
                    nxt.extend([(*p[:4], rule_residue(str(p[4])), *p[5:]) for p in pieces[:-1]] + pieces[-1:])
                    changed = True
                    continue
                width = v[2] - v[0]
                share = len(text) * (x - v[0]) / width
                glued = [m.start(1) for m in GLUED_SPACED.finditer(text)
                         if abs(v[0] + width * m.start(1) / len(text) - x) <= slack and text[:m.start(1)].strip()]
                spaces = [i for i, c in enumerate(text) if c == " " and text[:i].strip() and text[i:].strip()]
                if glued:
                    at = min(glued, key=lambda i: abs(i - share))
                elif NUMBERED_LINE.match(text) and spaces:
                    at = min(spaces, key=lambda i: abs(i - share))
                else:
                    nxt.append(v)
                    continue
                nxt.append((v[0], v[1], x - 1, v[3], rule_residue(text[:at]), *v[5:]))
                nxt.append((x, v[1], v[2], v[3], text[at:].lstrip(), *v[5:]))
                changed = True
            rest = nxt
        out.extend(rest)
    return out if changed else ws


#: WIDEN_WINDOW (an alternate window, read-time, no scan key moves): a window under the grid whose right edge runs through a
#: clue column. The window ends RIGHT_REACH past the grid, and a page whose clue columns stand wider than its grid (1944-06-27:
#: grid x 3212-4014, four columns of 235 px at pitch 250 from x 3245 to 4240) gives that last column to the window as slivers
#: ("SO", "3T", "W": CUT or more boxes ending on the edge, crop_window.cut_edge's words test), so every reader's list lacks a
#: column and refuses "no ACROSS and DOWN lists" (the 2-reader rule needs two readings of one list). The window is widened to the
#: next column the evenly pitched number columns left of the slivers imply, and every reader reads it. Tried after a poor read,
#: kept only if _read_best scores it better.
WIDEN_HEADS = 2


def widen_right(words, x1, top, bottom):
    """The x of the right edge a window cut at `x1` should have, when its `words` (one reading's boxes) show slivers of a clue
    column on that edge (crop_window.CUT boxes ending at it, started before it) and at least WIDEN_HEADS columns of clue numbers
    left of the slivers stand evenly pitched: that column's number x plus the pitch past the last full column's number, or None."""
    edge = crop_window.EDGE
    cut = [w for w in words if w[2] >= x1 - edge and w[0] < x1 - edge and top <= w[1] <= bottom]
    if len(cut) < crop_window.CUT:
        return None
    # The slivers are the boxes that began in the column the edge cut: a box begun further left that runs to the edge is a
    # line of the column before it, its number glued to its words and a clue's reference run on past the edge
    # ("13Equipmentmadefrom24", 1943-06-24 x 3875-4269), which would hide that column's numbers from the heads.
    last = max(w[0] for w in cut)
    slivers = [w for w in cut if last - w[0] <= INDY_COLUMN_SNAP]
    if len(slivers) < crop_window.CUT:
        return None
    start = min(w[0] for w in slivers)
    groups = [g for g in indy_starts(words, 0, start - INDY_COLUMN_SNAP, top, bottom) if len(g) >= INDY_COLUMN_MIN]
    heads = [g[len(g) // 2] for g in groups]
    if len(heads) < WIDEN_HEADS or any(b - a < 150 for a, b in zip(heads, heads[1:])):
        return None
    pitch = sorted(b - a for a, b in zip(heads, heads[1:]))
    pitch = pitch[len(pitch) // 2]
    if any(abs((b - a) - pitch) > 0.25 * pitch for a, b in zip(heads, heads[1:])):
        return None
    if abs(start - (heads[-1] + pitch)) > 0.25 * pitch:
        return None  # the slivers are not the next column of the pitch
    right = heads[-1] + 2 * pitch - INDY_UNDER_GAP
    # A column the edge cut leaves most of itself past it: a gain under half a pitch is the same window read again.
    return right if x1 + pitch / 2 <= right <= x1 + pitch else None


def unread_numbers(grid, cols):
    """The light numbers of `grid` (a read grid's rows) no reading of `cols` ({reader: [[(y0, y1,
    x0, x1, text)] per column]}, columns()) opens a clue line on, nor reads as a clue's number
    inside one (NEXT_CLUE: two columns' rows read as one line)."""
    want = {n for n, _ in rg.light_cells(grid)}
    seen = set()
    for reading in cols.values():
        for col in reading:
            for line in col:
                text = str(line[4])
                opening = ALONE_OPENING.match(text)
                if opening:
                    seen.update(int(x) for x in re.findall(r"\d+", opening.group(1)))
                for m in NEXT_CLUE.finditer(text):
                    number = re.match(r"\d{1,2}", m.group())
                    if number:
                        seen.add(int(number.group()))
    return want - seen


#: SOLO_READ: the Gale Times years whose single-reader clues (a light number one reading opens a clue on, no
#: other: the vote's "no other reading has 'The'") are read alone by the other readers, and the most such numbers
#: of a page that are (a page whose readers disagree on more is not the whole crop's slip).
SOLO_YEARS, SOLO_MOST = ("1930", "1949"), 8


def solo_numbers(grid, cols):
    """{reader: the light numbers of `grid` it opens no clue line on that exactly one other reading of `cols`
    does} for each RapidOCR reader (READERS, no Tesseract model) that has some, when the page has at most
    SOLO_MOST such numbers (unread_numbers' test, one reader at a time)."""
    unseen = {w: unread_numbers(grid, {w: cols[w]}) for w in READERS if w in cols}
    every = {n for u in unseen.values() for n in u}
    one = {n for n in every if sum(n not in u for u in unseen.values()) == 1}
    if not one or len(one) > SOLO_MOST:
        return {}
    return {w: u & one for w, u in unseen.items() if u & one and w not in ocr_clues.TESS_MODELS}


#: A solo number's place inside a row: an optional stray mark or "1", the number, a capital.
def solo_cut(rapid, numbers):
    """`rapid` ([[word]]) with each word holding a clue number of `numbers` after other text ("17 He makes the door
    22 He was engineer") cut there into two words at the character share of the number, the stray mark before it
    dropped. `rapid` itself when none was cut."""
    out, cut = [], False
    for line in rapid:
        row = []
        for w in line:
            text, hit = str(w[4]), None
            for n in sorted(numbers):
                for m in re.finditer(rf"(?<!\d)[|!Il1]?{n}(?!\d)\s?(?=[A-Z\"'\u2018\u201c])", text):
                    if text[:m.start()].strip() and re.search(r"\d\s?[A-Z\"']", text[:m.start()] + text[m.start():m.start() + 4]):
                        hit = (m, n) if hit is None or m.start() < hit[0].start() else hit
            if hit is None:
                row.append(w)
                continue
            m, n = hit
            x = w[0] + (w[2] - w[0]) * m.start() / len(text)
            row.append((w[0], w[1], x - 1, w[3], text[:m.start()].rstrip()))
            row.append((x, w[1], w[2], w[3], text[m.start() + m.group().index(str(n)):]))
            cut = True
        out.append(row)
    return out if cut else rapid


def _overlap(a, b):
    """The share of the smaller of boxes `a` and `b` ((x0, y0, x1, y1, ...)) that both cover."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    least = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return w * h / least if least > 0 else 0.0


#: A clue number read alone ("25"), and how far past its box the line it opens may start.
CLUE_NUMBER_ALONE, NUMBER_GAP = re.compile(r"\W*(\d{1,2})\W*"), 40


def numbers_joined(words):
    """`words` (x0, y0, x1, y1, text) with each clue number read as a box of its own joined to the
    line it opens (level with it, starting at most NUMBER_GAP past it), the line's own copy of the
    number's last figures dropped: RapidOCR read 1961-03-10's 25 down, alone, as "25" over "5 Mock
    at 'the Rock, going East (4).", which opens no clue 25."""
    out, used = [], set()
    for i, n in enumerate(words):
        bare = CLUE_NUMBER_ALONE.fullmatch(str(n[4]))
        if not bare or i in used:
            continue
        mid = (n[1] + n[3]) / 2
        beside = [j for j, w in enumerate(words) if j != i and j not in used and w[1] <= mid <= w[3]
                  and n[0] < w[0] <= n[2] + NUMBER_GAP and not CLUE_NUMBER_ALONE.fullmatch(str(w[4]))]
        if not beside:
            continue
        j = min(beside, key=lambda j: words[j][0])
        digits, text = bare.group(1), str(words[j][4]).lstrip()
        for k in range(len(digits), 0, -1):
            if text.startswith(digits[-k:]) and not text[k:k + 1].isdigit():
                text = text[k:].lstrip()
                break
        w = words[j]
        out.append((n[0], min(n[1], w[1]), w[2], max(n[3], w[3]), f"{digits} {text}"))
        used.update((i, j))
    return out + [w for i, w in enumerate(words) if i not in used]


def glued_a(line):
    """`line` with a clue's opening "A" run into the next word parted:
    "15 Adanger out east" is "15 A danger out east", unless the whole is a
    misspelling of a commoner word ("Arived"). A word the lexicon lacks
    (is_word's closed list: "whore", "togo") has no rank, and ranks below
    every word it has. The lexicon is why this is the archive filer's hook
    into clue_text.tidy_ocr_clues."""
    glued = re.match(r"^(\d{1,2}(?:,\s?\d{1,2})*\s+)A([a-z]{3,})\b", line)
    word = glued and glued.group(2)
    if glued and is_word(word) and not is_word("a" + word) and not any(
            (rank(e) or 10 ** 9) < (rank(word) or 10 ** 9) for e in edits("a" + word) if e != word):
        return f"{glued.group(1)}A {line[glued.end(1) + 1:]}"
    return line


#: A clue's count printed right after its number and run into its first word ("1(9)A small measure", the Gale Times of
#: June 1933: 1933-06-01 "1(9)A small measure (17(7)Not necessaril"), a stray "(" before the next number allowed.
_COUNT_FIRST = re.compile(r"(?<![\d(])\(?(\d{1,2})\s?\((\d{1,2}(?:[,-]\s?\d{1,2})*)\)(?=\s*[A-Za-z\"'#.|])")
#: A heading line ending a clue's stretch of text (the DOWN list's, between two clues).
_COUNT_FIRST_HEAD = re.compile(r"(?:\n|\s)\s*(?:ACROSS|DOWN)\b[^\n]*\s*\Z")
#: The least such clues in a column text for it to be a count-first print.
COUNT_FIRST_MIN = 4


def count_first(text):
    """Column text `text` with each clue's count moved from behind its number to the end of its words ("1(9)A small
    measure 17(7)Not" -> "1 A small measure (9) 17 Not (7)"), where the text holds COUNT_FIRST_MIN clues printed so
    (COUNT_FIRST's pages): the list reads as every other, a count closing its clue. Any other text as it was."""
    marks = list(_COUNT_FIRST.finditer(text))
    if len(marks) < COUNT_FIRST_MIN:
        return text
    out = [text[:marks[0].start()]]
    for i, m in enumerate(marks):
        seg = text[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(text)]
        head = _COUNT_FIRST_HEAD.search(seg)
        body, rest = (seg[:head.start()], seg[head.start():]) if head else (seg, "")
        gap = body[len(body.rstrip()):] or " "
        out.append(f"{m.group(1)} {body.strip()} ({m.group(2)}){gap}{rest}")
    return "".join(out)


def tidy(text, ones=True):
    """A column text with OCR's commonest slips in the print's shape undone
    (clue_text.tidy_ocr_clues, the one pipeline every OCR source shares): a
    brace or square bracket read for a round one, a clue number run into
    its first word, and a number lost altogether (a line starting a word
    straight after a line that ended on a count) marked "?", which
    file_trove_puzzles.match places by the grid alone. A count printed right
    after its number is moved behind its clue first (count_first)."""
    return clue_text.tidy_ocr_clues(and_counts(count_first(text)), line_hook=glued_a, ones=ones)


#: AND_COUNT (read-time: parse() only): a count the print joins with "and" or "&" ("(3 and 2)", "(5and 2)", "(8,2 and 4)", "(two words,5 and 3)")
#: is one bracket the clue parse ends the clue at, but a bracket opened fullwidth, broken over two lines or longer than twelve characters
#: with a word count in front was read as its tail, "and 2)", the clue the figure 2 for a count, so the list stopped "cannot find a clue
#: number at: ' and (2)'" or the clue was refused for a count that fits no light (the Nation's 1943-49 pages). Written as one round bracket
#: of figures ("(8,2,4)"), a count the light must fit like any other. A bracket holding anything but figures, an optional word count and "and" between two figures is left as printed.
AND_COUNT = re.compile(r"[(\uff08]\s*(?:(?:one|two|three|four|five|six|seven|eight|nine|\d{1,2})\s+words?\s*[,.:;-]?\s*)?"
                       r"(\d{1,2}(?:\s*[,.\-]\s*\d{1,2})*)\s*(?:and|&)\s*(\d{1,2})\s*[)\uff09]", re.IGNORECASE)


def and_counts(text):
    """`text` with each AND_COUNT bracket as one round bracket of its figures ("(8,2,4)")."""
    def figures(m):
        return "(" + "".join(m.group(1).split()) + "," + m.group(2) + ")"
    return AND_COUNT.sub(figures, text)


#: A count with no words before it, first in a list ("ACROSS" then "4)": the tail of a clue whose words lie in the
#: column before, cut off here), which counts_mended reads as "(?)", a clue's unread count: nothing precedes it to
#: close, so the list stopped "cannot find a clue number at: '(?) 10 Alternative'" (Gale Sunday Times 1980-11-16, read
#: ok with 19 clues when the count was dropped). Dropped from the head of a list; the clues after it parse as before.
ORPHAN_COUNT_HEAD = re.compile(r"\A\s*\(\?\)[ \t]*\n?")


def parse_text(text, ones=True):
    """parse() made afresh."""
    secs = ftp.sections(tidy(text, ones))
    if secs is None:
        return None, "no ACROSS and DOWN lists under the grid"
    parsed = {}
    for direction, t in secs.items():
        parsed[direction], why = ftp.clues(ORPHAN_COUNT_HEAD.sub("", t, count=1), see=ones, tails=ones)
        if why:
            return None, f"{direction} clues do not parse: {why}"
    return clue_repair.split_run_on(parsed)[0], None


#: LOST_WHY (record only: no clue, light or file moves): a light left blank "no reading laid a clue on it" carries, on the
#: verdict as `lostWhy`, what each reading held for it: the entry it parsed for that number and direction (opening words,
#: count) with why it was not laid (the count is not the light's, the whole list refused by ftp.match with its message,
#: else voted out), or, where it parsed none under that direction, the entry it parsed for the number under the other
#: direction's heading, else the raw line opening on that number ("(list not tried)" when no list was led by that reading,
#: so its line was only found in its text, never parsed), else "no line". Each reading's note is
#: cut at LOST_WHY_CHARS and at most LOST_WHY_LIGHTS lights are noted, a ledger being copied over a slow link.
LOST_WHY_REASON = "no reading laid a clue on it"
LOST_WHY_LIGHTS = 6
LOST_WHY_CHARS = 80
LOST_WHY_WORDS = 3
OTHER_WAY = {"across": "down", "down": "across"}


def lost_seen(tried):
    """{reading: ({(number, direction): (opening words, [counts])}, refusal)} of the lists led_list tried (the `tried`
    tuples of _read_page), as parsed and laid: `refusal` is ftp.match's message for the whole list, None when it lay.
    Taken when the lists are tried, before later steps edit them. Nothing is parsed or matched again."""
    out = {}
    for t in tried:
        reading, parsed, refusal = t[4][0], t[5], t[7]
        found = {}
        for direction in ("across", "down"):
            for clue in (parsed or {}).get(direction) or ():
                words = " ".join(str(clue.get("text") or "").split()[:LOST_WHY_WORDS])[:24]
                counts = sorted(str(e) for e in clue.get("enums") or ())
                for number in (clue.get("tokens") or [()])[0]:
                    found.setdefault((number, direction), (words, counts))
        out.setdefault(reading, (found, str(refusal) if refusal else None))
    return out


def lost_line(text, number, way, both):
    """What the raw column `text` holds for a light none of its parsed entries names: the line opening on `number`
    (a number on two lights opens two lines, the across list's first), else "no line"; "line?" when only one line
    opens on a number two lights bear, as it may be the other light's."""
    opens = [ln.strip() for ln in str(text or "").splitlines() if re.match(rf"\s*{number}(?!\d)", ln)]
    if not opens:
        return "no line"
    pick = opens[1] if both and way == "down" and len(opens) > 1 else opens[0]
    return f'line{"?" if both and len(opens) == 1 else ""} "{pick[:30]}"'


def lost_why(blank, lengths, seen, read):
    """{light: {reading: note}} for the lights of `blank` left "no reading laid a clue on it": `seen` is lost_seen's,
    `read` {reading: its text}, `lengths` {light: cells}. At most LOST_WHY_LIGHTS lights, each note LOST_WHY_CHARS
    characters. Empty when nothing is blank so."""
    out = {}
    for lid in sorted(blank, key=lambda k: (int(k.split("-")[0]), k)):
        if len(out) >= LOST_WHY_LIGHTS:
            break
        if not str(blank[lid]).startswith(LOST_WHY_REASON):
            continue
        number, way = int(lid.split("-")[0]), lid.split("-")[1]
        both = f"{number}-across" in lengths and f"{number}-down" in lengths
        notes = {}
        for reading, text in read.items():
            tried = reading in seen
            found, refusal = seen.get(reading, ({}, None))
            entry = found.get((number, way))
            if entry is None and (number, OTHER_WAY[way]) in found:
                # LOST_WHY_OTHER: the reading's list holds the number under the other direction's heading (a clue of the
                # other list, or this one's list cut short by a heading read in its words), so none is parsed for this light.
                words, counts = found[(number, OTHER_WAY[way])]
                note = f'{OTHER_WAY[way]}-list "{words}" ({"/".join(counts) if counts else "no count"})'
                note += " (both lights)" if both else " (only this one)"
            elif entry is None:
                note = lost_line(text, number, way, both)
                if not tried:
                    note += " (list not tried)"  # no list led by this reading: its line was never parsed, only found in its text
            else:
                words, counts = entry
                note = f'"{words}" ({"/".join(counts)})' if counts else f'"{words}" (no count)'
                differs = False
                try:
                    differs = bool(counts) and lengths.get(lid) not in {ftp.count(e) for e in counts}
                except Exception:
                    pass
                if differs:
                    note += f" vs {lengths.get(lid)}"
                if refusal:
                    note += "; refused: " + (refusal[len(lid) + 1:].strip() if refusal.startswith(lid) else refusal)
                elif not differs:
                    note += "; voted out"
            notes[reading] = note[:LOST_WHY_CHARS]
        out[lid] = notes
    return out


LOST_TEXT_CHARS = 8000
LOST_TEXT_REFUSAL = 300
LOST_TEXT_WORDS = 40


def lost_text_record(read, tried, verdict, blank, lengths, alt):
    """The record lost_text_save keeps for one window's read: `read` {reading: column text}, `tried` _read_page's lists,
    `verdict`, `blank` {light: why}, `lengths` {light: cells}, `alt` the window."""
    lists = []
    for t in tried:
        parsed = t[5] or {}
        lists.append({
            "order": list(t[4]), "laid": t[6] is not None, "refusal": str(t[7])[:LOST_TEXT_REFUSAL] if t[7] else None,
            "parsed": {way: [[sorted(n for tok in (c.get("tokens") or ()) for n in tok), sorted(str(e) for e in c.get("enums") or ()),
                              str(c.get("text") or "")[:LOST_TEXT_WORDS]] for c in parsed.get(way) or ()]
                       for way in ("across", "down")}})
    return {"alt": str(alt), "window": verdict.get("window"), "readings": verdict.get("readings"), "grid": verdict.get("grid"),
            "texts": {k: v[:LOST_TEXT_CHARS] for k, v in read.items()}, "tried": lists,
            "unparsed": {k: str(v)[:LOST_TEXT_REFUSAL] for k, v in (verdict.get("unparsed") or {}).items()},
            "blank": {lid: str(why)[:LOST_TEXT_REFUSAL] for lid, why in blank.items()},
            "lengths": {lid: lengths.get(lid) for lid in blank}}


#: A word of up to four lower-case letters read at a row's start, left of a clue's number ("ook 1 Understood
#: I'm parking": the edge of the print beside the 2005-06 FT's clue columns, read at the crop's left edge, joined
#: to the row and the list stopped "cannot find a clue number"): dropped by merge_rows. Nothing precedes a clue's number.
SPECK_HEAD, CLUE_OPENS = re.compile(r"[a-z]{1,4}"), re.compile(r"\d{1,2}\s+[A-Za-z\"']")


def bridged_split(row):
    """[pieces] of `row` (merge_rows' pieces, (y0, y1, x0, x1, text)) as one list, or split into the printed rows it
    bridged: a row's band grows with each piece, so a tall box (or one on the band's edge) draws the line above or below
    into it ("10 Pancake, (8) perhaps, put into": the (8) ends the clue above). Two pieces of one printed row never
    share more than half the narrower one's width, so a row holding such a pair is split: each piece joins the piece
    nearest to its left that holds the other's middle in its band, the rest start rows."""
    def clash(a, b):
        return min(a[3], b[3]) - max(a[2], b[2]) > 0.5 * min(a[3] - a[2], b[3] - b[2])
    if not any(clash(a, b) for i, a in enumerate(row) for b in row[i + 1:]):
        return [row]
    head = list(range(len(row)))

    def root(i):
        while head[i] != i:
            i = head[i]
        return i
    for j, p in enumerate(row):
        near = None
        for i, q in enumerate(row):
            if q[2] < p[2] and q[3] - p[2] <= 0.5 * (p[3] - p[2]) and (
                    q[0] <= (p[0] + p[1]) / 2 <= q[1] or p[0] <= (q[0] + q[1]) / 2 <= p[1]) \
                    and (near is None or abs(p[2] - q[3]) < near[0]):
                near = (abs(p[2] - q[3]), i)
        if near:
            head[root(j)] = root(near[1])
    parts = {}
    for i, p in enumerate(row):
        parts.setdefault(root(i), []).append(p)
    return sorted(parts.values(), key=lambda r: sum(p[0] + p[1] for p in r) / len(r)) if len(parts) > 1 else [row]


LEVEL_NUMBER = re.compile(r"\W*\d{1,2}\W*")
#: PRINTED_HEADING (quarter_reading_order, quarter_headless_order): a line is the print's ACROSS or DOWN heading only when it is not lower
#: case and not single letters spaced apart. The last word of a clue's wrapped line ("... ment about 28 / down", "... 26 / across": 1933-07-14, 171 such
#: lines in 506 Telegraph pages, every one lower case, none set off by white space) and a few spaced grid letters ("A R E S S",
#: the fuzzy reading of ACROSS) were taken for headings, so a page whose DOWN heading the window cut away (the headless window)
#: was never put back in print order: its second column's ACROSS clues stood in the DOWN list, "6" after "36" ran on into 36.
PRINTED_HEADING = True


def printed_heading(text):
    """"ACROSS" or "DOWN" for a column line that is the list's heading as the print sets it (clue_text.heading_of, not lower
    case ("down" ending a clue's line) and not single letters spaced apart ("A R E S S")); else None."""
    word = text.strip()
    if PRINTED_HEADING and (not word or word.islower() or (len(word.split()) > 1 and all(len(w) == 1 for w in word.split()))):
        return None
    return clue_text.heading_of(word)


def quarter_lead(line):
    """The clue number a column line (columns()'s) opens with, else None."""
    m = re.match(r"[\s\[|]*(\d{1,2})(?=$|[^\d)\],.])", line[4])
    return int(m.group(1)) if m else None


#: QUARTER_MISREAD: one number of a column's part that falls out of the list's order ("14 Material" read "4 Material" between 13
#: and 22) refused the whole band order, and the second column's ACROSS clues were parsed under DOWN (1931-12-18 No 1939). Of
#: QUARTER_MISREAD_LEAST numbers or more, one may be out (in hung_fill's read alone, HUNG_QUARTERS).
QUARTER_MISREAD_LEAST = 5


def quarter_rising(nums):
    """`nums` if they never fall; less the one number whose leaving makes them so (QUARTER_MISREAD); else None."""
    def rises(seq):
        return not any(b < a for a, b in zip(seq, seq[1:]))
    if rises(nums):
        return nums
    if HUNG_QUARTERS.get() and len(nums) >= QUARTER_MISREAD_LEAST:
        for i in range(len(nums)):
            rest = nums[:i] + nums[i + 1:]
            if rises(rest):
                return rest
    return None


def quarter_bands_rise(over0, under0, over1, under1):
    """Whether the clue numbers of a first-two-columns band layout (the ACROSS lists' ends over a cut, the DOWN list's start under it:
    `over0`/`under0` the first column's, `over1`/`under1` the second's) rise as the two lists do: each part rising, the first column's
    ACROSS carried on at the top of the second, the DOWN list starting again under the cut and carried on below it."""
    over0, under0 = quarter_rising(over0), quarter_rising(under0)
    return bool(over0 and under0 and over1 and under1) and under0[0] < over0[-1] and under1[0] > under0[-1] \
        and over1[0] > over0[-1]


def quarter_descents(cols):
    """How many times the clue numbers of `cols` read in order fall by 4 or more (a list restarting): a page printed ACROSS then DOWN
    falls once; a page whose lists are mixed, more."""
    seq = [n for c in cols for n in map(quarter_lead, c) if n is not None]
    return sum(1 for a, b in zip(seq, seq[1:]) if a - b >= 4)


#: Two clues read as one: a count, or a clue's number and capital, inside the
#: text. Never laid by position, where the count that ends it proves nothing.
RUN_ON = re.compile(r"\(\s*\d|[?!.,;)]\s+\d{1,2}\s+[A-Z]")

LOOSE_UNCOUNTED = True
#: ONE_MISFIT (lay_loose): a numberless run as long as its free lights, every count fitting its light but one, lays the
#: fitting clues and leaves the misfit's light blank (the run laid nothing before: one misread or misprinted count
#: blocked it whole).
ONE_MISFIT = True

#: LINKED_RUNS (lay_loose): a numberless run of clues with more free lights than clues, where the clues' counts fill the
#: free lights in order, a clue taking one light or several neighbouring ones (a linked clue whose "1, 5" lost its
#: comma and read as no number: 1947-11-22's "1 5 Did it indicate ... (9, 5)" over 1 and 5 across, 9 + 5 letters).
LINKED_RUNS = True


def linked_runs(clues, candidates, lights, way):
    """[[light numbers] each clue takes] when the clues (each with counts) fill one candidate list of free lights
    exactly, in order, one way only, with at least one clue taking two or more lights; else None."""
    for free in candidates:
        if not free or len(free) <= len(clues) or not all(c["enums"] for c in clues):
            continue
        size = [len(lights[(n, way)]) for n in free]

        # ways(j, at): how many ways (counted to 2, "several") clues j.. fill free[at:] exactly; each (j, at) is solved once,
        # so the search is clues x lights deep, not the compositions of the lights (a page of many numberless clues
        # over many free lights ran for an hour as a bare recursion).
        memo = {}

        def ways(j, at):
            if j == len(clues):
                return int(at == len(free))
            if (j, at) not in memo:
                total = 0
                for r in range(1, len(free) - at - (len(clues) - j - 1) + 1):
                    cells = sum(size[at:at + r])
                    if any(ftp.count(e) == cells for e in clues[j]["enums"]):
                        total = min(2, total + ways(j + 1, at + r))
                        if total > 1:
                            break
                memo[(j, at)] = total
            return memo[(j, at)]

        if ways(0, 0) == 1:
            at, taken_runs = 0, []
            for j in range(len(clues)):
                for r in range(1, len(free) - at - (len(clues) - j - 1) + 1):
                    cells = sum(size[at:at + r])
                    if any(ftp.count(e) == cells for e in clues[j]["enums"]) and ways(j + 1, at + r):
                        taken_runs.append(free[at:at + r])
                        at += r
                        break
            return taken_runs
    return None


def linked_tail_numbers(text, tails):
    """`text` of a linked clue without the clue numbers of its tail lights `tails` that open it ("14 Alfred's company
    ..." over lights 12 and 14: the 14 is the print's number for the run's second light), in order, each once."""
    rest = text
    for n in tails:
        m = re.match(rf"\s*{n}\s+(?=\S)", rest)
        if m:
            rest = rest[m.end():]
    return rest


def gapped_align(enums, lengths):
    """The indices into `lengths` (light lengths, in list order) that clues with count readings `enums` (one list per
    clue, in list order) take, when exactly one order-keeping choice of that many lights gives each clue a light one of
    its counts fills; else None (no choice, or several: the counts alone do not say which light a clue is)."""
    k, m = len(enums), len(lengths)
    if not k or m <= k or any(not e for e in enums):
        return None
    ok = [[any(ftp.count(e) == lengths[i] for e in enums[j]) for i in range(m)] for j in range(k)]
    # ways[j][i]: choices that lay clues j.. on lights i.. (clue j on a light >= i)
    ways = [[0] * (m + 1) for _ in range(k + 1)]
    for i in range(m + 1):
        ways[k][i] = 1
    for j in range(k - 1, -1, -1):
        for i in range(m - 1, -1, -1):
            ways[j][i] = ways[j][i + 1] + (ways[j + 1][i + 1] if ok[j][i] else 0)
    if ways[0][0] != 1:
        return None
    pick, i = [], 0
    for j in range(k):
        while not (ok[j][i] and ways[j + 1][i + 1]):
            i += 1
        pick.append(i)
        i += 1
    return pick


def misfit_duplicate(clue, laid_clues):
    """MISFIT_DUPLICATE: whether a misfit clue (its number names no free light its count fills) only repeats a clue this list
    already laid by its number: its words (letters and digits, six at least) lie inside a laid clue's or a laid clue's inside
    its. Such a repeat is the same print read twice (a misread number beside the true one); taking a free light by count alone
    would put one clue on two lights and blank both ("the same clue as N-down"), so it stays unlaid, as before MISFIT_ALONE."""
    from fetch_puzzle import clue_words
    mine = clue_words(clue["text"])
    if len(mine) < ORDER_PLACED_MIN:
        return False
    for other in laid_clues:
        words = clue_words(other["text"])
        if len(words) >= ORDER_PLACED_MIN and (mine in words or words in mine):
            return True
    return False


def loose_repeat(lid, value, loose):
    """LOOSE_REPEAT: whether a clue another reading placed by count (a numberless or misfit clue) on the free light `lid`
    only repeats a clue an earlier reading already laid on another light of the same direction (MISFIT_DUPLICATE across
    readings: lay_loose checks one list's own clues, the merge sees them all). One print read twice would stand on two lights
    and one_light_each would blank both ("the same clue as N-down"); the repeat stays unlaid, its light left to the readers."""
    way = lid.split("-")[1]
    return misfit_duplicate({"text": value[0]}, [{"text": v[0]} for k, v in loose.items()
                                                   if k != lid and k.split("-")[1] == way and v[0]])


def lay_loose(parsed, grid, taken=None, plain=False, fits_alone=False, gapped=False):
    """({light: (text, enumeration, group)}, [clues not laid]): each clue laid
    alone on the light its number names in its list's direction, when its
    number reads one way that names a light not yet taken and one of its
    count readings fills that light; a linked clue on the lights its numbers
    name, when one count fills them all. "See" clues are not laid.
    With `taken` (the lights every reading laid by number), clues whose
    numbers were lost or misread also take the lights their laid neighbours
    leave between them, one each in order: the lights outside `taken`, or
    failing that every light this reading left free, when there are as many
    lights as clues and each count fills its light."""
    parsed = ftp.split_shared(parsed)  # a second head on one number is the light's alsoLeads (ftp.shared_clues)
    lights = rg.light_cells(grid)
    length = {f"{n}-{d}": len(c) for (n, d), c in lights.items()}
    pointers = ftp.pointer_lights(parsed)
    out, bad = {}, []
    for direction in ("across", "down"):
        at = {}  # the clue's place in its list -> the light number it took
        misfit = set()  # MISFIT_ALONE: clues whose number names no free light, or none their count fills
        for k, clue in enumerate(parsed[direction]):
            if len(clue["tokens"]) > 1 and clue["see"] is None:
                # A linked clue ("9 & 12"): each number names one free light
                # in the list's direction, and one count fills them all.
                # The tails read "See 9", as the paper's own files have it.
                # A tail the list's direction does not number is the other
                # direction's light, as ftp.match takes it ("26, 30 Women
                # who might get hung up" over 26 down and 30 across, its
                # across list's "30 See 26": Gale 1966-12-24, 1964-11-24).
                other = "down" if direction == "across" else "across"
                names = []
                ways = clue.get("ways") or []
                for t, tok in enumerate(clue["tokens"]):
                    # LABEL_WAY: a direction word after a later number ("16, 4 Across") names that number's light, so a
                    # number both directions carry is not taken for the list's own direction.
                    way = ways[t] if t and t < len(ways) else None
                    if way and way != direction:
                        ns = [(n, way) for n in tok if (n, way) in lights and f"{n}-{way}" not in out]
                        names.append(ns)
                        continue
                    ns = [(n, direction) for n in tok if (n, direction) in lights and f"{n}-{direction}" not in out]
                    if t and not ns and not any((n, direction) in lights for n in tok):
                        ns = [(n, other) for n in tok if (n, other) in lights and f"{n}-{other}" not in out]
                    names.append(ns)
                ids = [f"{ns[0][0]}-{ns[0][1]}" for ns in names if len(ns) == 1]
                cells = sum(len(lights[(int(i.split("-")[0]), i.split("-")[1])]) for i in ids)
                fits = [e for e in clue["enums"] if ftp.count(e) == cells]
                if len(ids) == len(names) == len(set(ids)) and len(fits) == 1 \
                        and not ftp.misread_head(ids, clue["enums"], length, parsed, pointers):
                    out[ids[0]] = (clue["text"], fits[0], ids)
                    for tail in ids[1:]:
                        out[tail] = (f"See {ids[0].split('-')[0]}", None, None)
                    at[k] = int(ids[0].split("-")[0])
                else:
                    bad.append(f"{direction} {[sorted(t) for t in clue['tokens']]}")
                continue
            names = [n for n in clue["tokens"][0]
                     if (n, direction) in lights and f"{n}-{direction}" not in out]
            if len(clue["tokens"]) != 1 or clue["see"] is not None or len(names) != 1:
                bad.append(f"{direction} {sorted(clue['tokens'][0])}")
                if len(clue["tokens"]) == 1 and clue["see"] is None and clue["tokens"][0] and not names:
                    misfit.add(k)
                continue
            lid = f"{names[0]}-{direction}"
            fits = [e for e in clue["enums"] if ftp.count(e) == len(lights[(names[0], direction)])]
            if plain and len(fits) != 1 and not RUN_ON.search(clue["text"]):
                # A print with no counts (PLAIN_LAID): the number the grid's light carries is the clue's,
                # whatever digit the OCR read after it ("17 7 In depressions"), laid with no count.
                out[lid] = (clue["text"], None, None)
                at[k] = names[0]
                continue
            if len(fits) != 1:
                bad.append(lid)
                if not fits:
                    misfit.add(k)
                continue
            out[lid] = (clue["text"], fits[0], None)
            at[k] = names[0]
        # Clues whose numbers were lost or misread ("Made to smile ... (6)"
        # or "74 Made ..." between 1 and 9, or after the list's last laid
        # clue) take the lights their laid neighbours in the list leave free
        # between them, in order, when there are as many of each and every
        # count fills its light.
        clues = parsed[direction]
        if taken is None:
            continue
        laid_at = sorted(at)
        for lo_k, hi_k in zip([-1] + laid_at, laid_at + [len(clues)]):
            between = list(range(lo_k + 1, hi_k))
            if not between or any(len(clues[j]["tokens"]) != 1 or clues[j]["see"] is not None
                                  or RUN_ON.search(clues[j]["text"]) for j in between):
                continue
            lo = at[lo_k] if lo_k >= 0 else 0
            hi = at[hi_k] if hi_k < len(clues) else math.inf
            # The lights no reading laid by number, else every light this
            # reading left free: one clue a light either way.
            free = [sorted(n for (n, d) in lights if d == direction and lo < n < hi
                           and f"{n}-{d}" not in out and (f"{n}-{d}" not in taken or every))
                    for every in (False, True)]
            free = next((f for f in free if len(f) == len(between)), None)
            if free is None and LOOSE_UNCOUNTED and not plain:
                # LOOSE_UNCOUNTED: in a print whose clues end in counts, a line with no count (a stray figure, a price
                # under the list: 2003-08-25's "2.53" after the last across clue) is no clue; the counted clues alone
                # are laid when they are as many as the free lights (each count still has to fill its light).
                between = [j for j in between if clues[j]["enums"]]
                free = next((f for f in [sorted(n for (n, d) in lights if d == direction and lo < n < hi
                                                and f"{n}-{d}" not in out and (f"{n}-{d}" not in taken or every))
                                         for every in (False, True)] if f and len(f) == len(between)), None)
            runs = None
            if free is None and LINKED_RUNS and not plain:
                runs = linked_runs([clues[j] for j in between],
                                   [sorted(n for (n, d) in lights if d == direction and lo < n < hi
                                           and f"{n}-{d}" not in out and (f"{n}-{d}" not in taken or every))
                                    for every in (False, True)], lights, direction)
            if runs:
                # LINKED_RUNS: a numberless run with more free lights than clues, one clue's count the length of
                # two or more neighbouring free lights: its head is the first of them, the rest read "See <head>".
                for j, ns in zip(between, runs):
                    cells = sum(len(lights[(n, direction)]) for n in ns)
                    fit = [e for e in clues[j]["enums"] if ftp.count(e) == cells]
                    ids = [f"{n}-{direction}" for n in ns]
                    if len(ns) == 1:
                        out[ids[0]] = (clues[j]["text"], fit[0], None)
                    else:
                        # LINKED_TAIL_NUMBERS: "12 14 Alfred's company ..." read its head's number as the clue's and kept
                        # the tail's ("14") as the first word: the numbers that name the run's own tail lights, opening
                        # the text, are the print's clue numbers, not words.
                        text = linked_tail_numbers(clues[j]["text"], ns[1:])
                        out[ids[0]] = (text, fit[0], ids)
                        for tail in ids[1:]:
                            out[tail] = (f"See {ns[0]}", None, None)
                continue
            if free is None and gapped and not plain:
                # GAPPED_ALIGN: more free lights than numberless clues (a clue lost whole between two laid
                # neighbours): the clues take the free lights in order when exactly one order-keeping choice of
                # lights gives every clue a light its count fills (gapped_align); more than one is no answer.
                for every in (False, True):
                    cand = sorted(n for (n, d) in lights if d == direction and lo < n < hi
                                  and f"{n}-{d}" not in out and (f"{n}-{d}" not in taken or every))
                    pick = gapped_align([clues[j]["enums"] for j in between], [len(lights[(n, direction)]) for n in cand])
                    if pick:
                        for j, i in zip(between, pick):
                            n = cand[i]
                            out[f"{n}-{direction}"] = (clues[j]["text"], next(e for e in clues[j]["enums"] if ftp.count(e) == len(lights[(n, direction)])), None)
                        break
                continue
            if free is None:
                continue
            fits = [[e for e in clues[j]["enums"] if ftp.count(e) == len(lights[(n, direction)])]
                    for j, n in zip(between, free)]
            if plain:
                # PLAIN_BETWEEN: a print with no counts has none to fit, so each clue whose number was lost takes
                # the light its place in the list gives it, with no count.
                fits = [f if len(f) == 1 else [None] for f in fits]
            if all(len(f) == 1 for f in fits):
                for j, n, f in zip(between, free, fits):
                    out[f"{n}-{direction}"] = (clues[j]["text"], f[0], None)
            elif ONE_MISFIT and not plain and len(between) >= 4 and sum(not f for f in fits) == 1 \
                    and all(len(f) == 1 for f in fits if f):
                for j, n, f in zip(between, free, fits):
                    if f:
                        out[f"{n}-{direction}"] = (clues[j]["text"], f[0], None)
        if fits_alone:
            # NUMBERLESS_FIT: a clue still numberless (its number lost, so no neighbour pair holds it in order) takes
            # the one free light its count fills when no other free light in the direction has that length and no
            # other numberless clue wants it: a clue's own words only (a capital opens them; a tail begins lower case).
            # MISFIT_ALONE: a clue whose number names no free light its count fills (the number misread: "24" read "14", a
            # duplicate of the clue that does fit, or the light's length off) is read as numberless: its count alone chooses.
            free = [n for (n, d) in sorted(lights) if d == direction and f"{n}-{d}" not in out and f"{n}-{d}" not in taken]
            wants = []
            for j, clue in enumerate(clues):
                if j in at or len(clue["tokens"]) != 1 or (clue["tokens"][0] and j not in misfit) or clue["see"] is not None \
                        or RUN_ON.search(clue["text"]) or not clue["text"][:1].isupper():
                    continue
                if j in misfit and misfit_duplicate(clue, [clues[k] for k in at]):
                    continue
                cand = [(n, e) for n in free for e in clue["enums"] if ftp.count(e) == len(lights[(n, direction)])]
                # RUN_ON_MISFIT: a clue whose own number names a light still free that its count does not fill, and whose
                # count fills a light no clue of the list is numbered for, is no clue to lay there: the list lost its own
                # count and the next clue's number, and read the two as one ("3 Appropriate Eastern garment" + "Bung
                # rudely loosened ... (8)" laid on 4-down by its count: independent-2207). Both lights stay for the other
                # readings; the write gate refuses the glued text laid anyway (puzzle_integrity.check_new_interleaved).
                named = {n for c in clues for t in c["tokens"] for n in t}
                if j in misfit and any((n, direction) in lights and f"{n}-{direction}" not in out for n in clue["tokens"][0]) \
                        and cand and all(n not in named for n, _ in cand):
                    continue
                if len({n for n, _ in cand}) == 1 and sum(len(lights[(m, direction)]) == len(lights[(cand[0][0], direction)])
                                                          for m in free) == 1 and len(cand) == 1:
                    wants.append((j, cand[0][0], cand[0][1]))
            if len({n for _, n, _ in wants}) == len(wants):
                for j, n, e in wants:
                    out[f"{n}-{direction}"] = (clues[j]["text"], e, None)
    return out, bad


#: ORDER_PLACED: the shortest clue words (letters and digits) two texts must share, one inside the other, to be the same clue.
ORDER_PLACED_MIN = 6


def order_placed(read, laid, fits, parse):
    """The lights one_light_each may keep, besides `fits`: for each clue laid on two or more lights of one direction, the one
    light the readings' own order puts it on. A list prints its clues in number order, so a reading that holds the clue's words
    under a misread number ("1" for "7") still has it between its neighbours' numbers: the lights of the duplicate group
    strictly between the nearest numbered clue before it and the nearest after it in that reading. When every reading
    holding the words (two at least) names the same one light that way, and none a second, that light keeps the clue and the
    others are filed blank as before. A group `fits` already settles is left to it."""
    from fetch_puzzle import clue_words, duplicated_clues
    entries = [{"number": int(lid.split("-")[0]), "direction": lid.split("-")[1], "clue": {"text": t}}
               for lid, (t, _, _) in laid.items() if t]
    placed = set()
    for ids in duplicated_clues(entries, one_list=True):
        if any(lid in fits for lid in ids):
            continue
        direction = ids[0].split("-")[1]
        words = clue_words(laid[ids[0]][0])
        if len(words) < ORDER_PLACED_MIN:
            continue
        votes = {}
        for name, t in read.items():
            parsed = parse(t)[0] if t.strip() else None
            lst = (parsed or {}).get(direction) or []
            for k, c in enumerate(lst):
                mine = clue_words(c["text"])
                if len(mine) < ORDER_PLACED_MIN or not (mine in words or words in mine):
                    continue
                def number(j):
                    toks = lst[j]["tokens"]
                    return next(iter(toks[0])) if len(toks) == 1 and len(toks[0]) == 1 and lst[j]["see"] is None else None
                lo = next((number(j) for j in range(k - 1, -1, -1) if number(j) is not None), None)
                hi = next((number(j) for j in range(k + 1, len(lst)) if number(j) is not None), None)
                if lo is None or hi is None:
                    break
                inside = [lid for lid in ids if lo < int(lid.split("-")[0]) < hi]
                if len(inside) == 1:
                    votes.setdefault(inside[0], set()).add(name)
                break
        if len(votes) == 1:
            lid, who = next(iter(votes.items()))
            if len(who) >= 2:
                placed.add(lid)
    return placed


#: A line's end on the clue's count: "(7)", "(5, 4)", a reader's "\uff087)" or "7)".
_COUNT_END = re.compile(r"[(\uff08]?\s*\d{1,2}(?:\s*[,.\-]\s*\d{1,2})*\s*[)\uff09]\s*$")
#: ALT_WINDOW_PAPERS: the Gale daily and Sunday cryptic papers (the Mephisto, Listener, Jumbo and TLS readers are their own).
#: An alternate clue window (underleft, neargrid, deepover, thirdtop, headleft/headwide, sideright) is offered to each of them
#: whose page MEASURES the layout it reads (grid side, overhang, gutter, heading position), tried only after a poor default
#: read and kept only if _read_best scores it better, so no paper's filed page can get worse: the paper is not the evidence.
ALT_WINDOW_PAPERS = frozenset({"gale", "galeft", "galeindependent", "galetelegraph", "galesundaytelegraph", "galesundaytimes",
                               "galeindysunday", "galeindyprize"})


def alt_window_paper(paper):
    """Whether `paper` is offered the alternate windows its page's measured layout calls for (ALT_WINDOW_PAPERS)."""
    return paper.key in ALT_WINDOW_PAPERS
