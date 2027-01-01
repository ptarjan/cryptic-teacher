#!/usr/bin/env python3
"""The Times Jumbo cryptics (1997-2014) read from the Saturday Times pages
tools/gale_fetch.py downloads from Gale's Times Digital Archive, one
GALE_<docId>.pdf each in <Gale crosswords>/TimesJumbo/Fetched (no edition
layout, like the Listener's and the Times' Fetched folders).

A page's citation ('"Jumbo Crossword 392." Times, 9 Mar. 2002, p. 68')
gives its date and mostly its number ("Jumbo Crossword." alone from 2012: the
number is then read off the page's prize text, "sent to: Jumbo 1,033"; gale_jumbo's
date_of is a holiday out at times, so it is never taken). The clue lists are
cut and read as tools/gale_listener.py reads a Saturday Times page's Listener
block (its title words swapped for "Jumbo Crossword"), the grid is read off
the page's largest square patch of ink (trove_grid), and a light the clues
do not reach is filed blank, so only a puzzle with every clue filed (fa.complete).
The file is first unsolved; puzzles/timesjumbo's held numbers are never
written over. The solution is printed in a later issue (a "Solution to Jumbo
477" article to 2003, a grid on an "Answers" page after), fetched into
TimesJumbo/Solutions: once a page is there a filed puzzle is read again
(fa.JUMBO_SOLUTION), the page found by the number in its title or, untitled,
by its date, and the grid on it whose blocks are the puzzle's read; only a
light that fits the grid and its crossings is filled, a blank one only.

    python3 tools/gale_jumbo_read.py read NAME     # read one saved page
    python3 tools/gale_jumbo_read.py plan          # the pages not yet read

The standing pass plans each unread page as a unit (tools/edition_queue.py,
paper "listener", rel "jumbo:NAME"), ahead of the Listener's own pages.
"""
import bisect
import datetime
import json
import os
import re
import sys
from pathlib import Path
import dashes
import quotes
import downloads
import gale_inbox as gi
import gale_log
import gale_read
import file_archive_org_puzzles as fa

from gale_read import down_row, unreadable_due

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
SERIES = "timesjumbo"
TOOL = "tools/gale_jumbo_read.py"
SAVED = downloads.TIMES_JUMBO_FETCHED
STORE = Path(os.path.expanduser("~/.cache/gale_jumbo"))
LEDGER = "ledger.jsonl"
#: Bumped when the reading changes, so every page is read again.
VERSION = 12  # v12 WIDE_KEPT_TALL: gale_tls_read.layout_pick keeps the tall layout block when the side-by-side set reads worse
PREFIX = "jumbo:"
CITED = re.compile(r'^\W*"([^"]*)"\s*Times\b\W*([0-3]?\d)\s+' + gi.MON + r"\s*(\d{4})", re.IGNORECASE)
CITED_NUMBER = re.compile(r"jumbo\s+cross\s?w[a-z]{0,3}d\W{0,3}(?:n(?:[o0]|umber)\W{0,3})?(\d[\d,. ]{0,5})", re.IGNORECASE)
ENTRY = re.compile(r"sent\s+to\W+jumbo\s+(?:cross\s?word\s+)?(\d[\d,. ]{0,5})", re.IGNORECASE)
TITLE_WORD = re.compile(r"^\W*j?umbo\W*$", re.IGNORECASE)
#: The Jumbo numbers the Times printed to 2014 (No 1124 ran on 20 Dec 2014).
NUMBERS = range(100, 1200)
#: Bumped when the number reading changes: only the pages refused for want of a number are read again.
NUMBER_FIX = 2
NO_NUMBER = "no Jumbo number in the citation or the prize text"
NO_LISTS = "no Jumbo clue lists found on the page"
#: Bumped when the grid reading changes (GRID_SCALED: the crop read at the narrower widths and the pale
#: reading too, as every other paper's grid is): only the pages refused "grid unread" are read again.
GRID_FIX = 1
GRID_UNREAD = "grid unread"
#: A grid on the page, as shares of the leaf's width (the median Jumbo solution leaf is 4,775 px wide, so
#: 600-3,600 px there): 23x23 or 27x27 cells, whatever the scan's scale.
GRID_SHARE = (0.125, 0.75)


def grid_px(img, share=GRID_SHARE):
    """(least, most) width in pixels of a grid on the leaf `img`."""
    return round(share[0] * img.width), round(share[1] * img.width)
SOLUTIONS = downloads.TIMES_JUMBO_SOLUTIONS
DOCS = Path(os.path.expanduser("~/.cache/gale_inbox/docs.json"))
SOLVED = "solved.jsonl"
#: Bumped when the solution reading changes, so every filed puzzle is tried again.
#: SOLVED_VERSION 4: the solution grid is read with the cell classifier and the clues' counts (read_crop), as the Times and
#: Gale grids are everywhere else (fa.CELLS_CLASSIFIED). Read without it, a word recogniser's whole-light reading stood
#: whenever the word list knew it, and no light's cells were checked: timesjumbo-445's 2-down was filed CATER where the
#: grid prints CHILL (cells C-H-I-L-L, every crossing agreeing), and 21 of its 72 lights stayed blank (long phrases,
#: BICYCLE). A puzzle solved at an older version is read again once, its held answers (but not a hand-read one) taken
#: over by the classified reading where that answers the light (solve_puzzle replace).
SOLVED_VERSION = 4
SOLUTION_PREFIX = PREFIX + "solution:"
#: "Solution to Bank Holiday Jumbo 168", "Jumbo Corssword 169": the number after the word Jumbo.
SOLUTION_REF = re.compile(r"\bjumbo\b\D{0,30}?(\d[\d,. ]{0,5})", re.IGNORECASE)
DOC_ID = re.compile(r"[A-Z]{2,6}\d{9,10}")
#: An untitled (Answers) page printing a puzzle's solution is issued within this many days after it.
WINDOW_DAYS = 35
#: The share of a solution grid's cells that must be block or light as the puzzle's grid has them.
FIT = 0.97
#: Bumped when solution_box judges the fit otherwise, so the pages refused for want of the puzzle's blocks are judged again.
#: FIT_FIX 1: a tie between two grids of the puzzle's blocks (the Cryptic's and the Times2's under one heading each) is told apart
#: by a title set beside the grid as well as over it (951, 1054, 896: refused as tied, though filed whole at version 3).
FIT_FIX = 1


def figure(text):
    return gale_read.figure(text, NUMBERS)


def cite_of(cite):
    """(number or None, date) the page's citation gives, or None."""
    return gale_read.cite_of(cite, CITED, CITED_NUMBER, figure)


def page_files(saved=SAVED):
    return gale_read.page_files(saved)


def load_ledger(store=STORE):
    return gale_read.load_rows(Path(store) / LEDGER)


def append_row(row, store=STORE):
    gale_read.append_row(Path(store) / LEDGER, row)


def read_done(row):
    """Whether a ledger row is a verdict of this VERSION: a crashed attempt (a "failed" row, no
    version while under CRASH_LIMIT) is not, so the page comes back as due."""
    if down_row(row) or unreadable_due(row) or proved_due(row) or gale_read.gate_due(row):
        return False
    if row and row.get("refused") == NO_NUMBER and row.get("numbered") != NUMBER_FIX:
        return False  # refused before the number reading was mended (NUMBER_FIX)
    if row and str(row.get("refused") or "").startswith(GRID_UNREAD) and row.get("gridded") != GRID_FIX:
        return False  # refused before the grid reading was mended (GRID_FIX)
    if row and row.get("opensFix", 0) < OPENS_FIX and not row.get("whole") and not row.get("refused") \
            and row.get("file") in opens_fix_names():
        return False  # read before the lines opening on a bare clue number were taken for the clue columns' (OPENS_FIX)
    if row and row.get("vlmAllFix", 0) < VLM_ALL_FIX and not row.get("whole") and not row.get("refused") \
            and row.get("file") in vlm_all_names():
        return False  # read with more blank lights than the VLM's cap, so its columns were never asked (VLM_ALL_FIX)
    if row and row.get("vlmColumns") and not row.get("whole") and row.get("printedFix") != PRINTED_FIX \
            and not row.get("refused"):
        return False  # read before the VLM's agreeing spelling of a word the lexicon lacks was kept (PRINTED_FIX)
    if row and row.get("hangFix", 0) < HANG_FIX and not row.get("refused") and row.get("file") in hang_fix_names():
        return False  # read before a DOWN list's hanging second lines were kept with it (HANG_FIX)
    if answer_due(row):
        return False  # read before the blog's answers laid a clue on a blank light by its count and fit (ANSWER_FIX)
    if vlm_pick_due(row):
        return False  # read before the VLM's clue under a number was told from the Concise's and its repeated copies were one (VLM_PICK_FIX)
    if strip_due(row):
        return False  # read before the OCR of each strip the VLM saw was a second reader of its words (STRIP_FIX)
    if lost_short_due(row):
        return False  # read before a count-short light's clue was read again with its count's wrapped tail (LOST_SHORT)
    if dispute_due(row):
        return False  # read before a disputed word's clue, or a lists-found page's suspect clues, was read again in its band (DISPUTE_FIX)
    if lost_many_due(row):
        return False  # read before every blank light of a page with its lists found was read again in its band (LOST_MANY)
    if lost_due(row):
        return False  # read before a lost or suspect clue was read again in its own band (LOST_FIX)
    if window_read_due(row):
        return False  # refused "no reading parses" before the lists were looked for over the whole page (WINDOW_READ)
    if resume_due(row):
        return False  # read with fewer clues than lights before a column's text between clues was stepped over (RESUME_FIX)
    if row and row.get("headsFix", 0) < CRYPTIC_HEADS_FIX and row.get("refused") == CONCISE_REFUSAL \
            and row.get("file") in cryptic_heads_names():
        return False  # refused as the Concise's before a "Cryptic clues" title's lost headings were supplied (CRYPTIC_HEADS_FIX)
    if title_due(row):
        return False  # refused as the Concise's or for no lists before the page's titles were told by their measures (TITLE_FIX)
    if column_due(row):
        return False  # refused as the Concise's before a masked reading was kept whole or not, and the lists beside the grid told apart (COLUMN_FIX)
    if origin_due(row):
        return False  # a corrected write read before each clue's line was asked its list (ORIGIN_FIX)
    if page_lists_due(row):
        return False  # read with lights whose list was not found, before the page's own columns told the Concise's lists (PAGE_LISTS)
    if number_due(row):
        return False  # read before a garbled clue number was put back where the grid's numbering and the clue's count allow one reading (NUMBER_GRID)
    if pick_due(row):
        return False  # read before the Concise's lists were told from the cryptic's by the page's own facts (PICK_FIX)
    if position_due(row):
        return False  # read before untitled ACROSS headings were told by their place on the page (POSITION_FIX)
    if list_due(row):
        return False  # read before a direction's lines were cut at the Concise's runs (LIST_FIX)
    if print_due(row):
        return False  # a clue read off the print by eye was filed after the page's last read (PRINT_FIX)
    if mask_due(row):
        return False  # read before a column of the Concise's clues laid on the Jumbo's lights was blanked off the page (MASK_FIX)
    return gale_read.standing(row, VERSION)


#: PICK_FIX 1: a Times Jumbo page prints the Times2 Concise's lists as well (862, 820, 798, 1012, 871, 896, 885, 928, 949's
#: downs; 530, 591, 506, 527's across; 109), on the same grid with the same counts, so any list lays on the lights. The
#: cryptic's is told from the Concise's by the page's own facts, whatever headings the OCR kept: (1) a ACROSS / DOWN heading
#: under a printed "T2 / times2 / Concise clues" title is the Concise's (concise_owned), and a "Cryptic clues" title whose own
#: headings are lost has them supplied (cryptic_heads, every read now); (2) the lists standing under a Concise title are
#: blanked off the cut (concise_cuts); (3) where the block still holds several sets, its runs of clue numbers are paired
#: A1 D1 A2 D2 and the pair whose clues run longer is the cryptic's (cryptic_pair). The rows of PICK_FILE (a committed list
#: nothing writes) without pickFix are due, whatever their other stamps.
PICK_FIX = 1
PICK_FILE = ROOT / "tools" / "data" / "jumbo_pick_fix.json"
_PICK_NAMES = None


def pick_names():
    """The bare GALE_*.pdf names PICK_FIX is due on (PICK_FILE; none when it is missing)."""
    global _PICK_NAMES
    if _PICK_NAMES is None:
        _PICK_NAMES = gi.committed_names(PICK_FILE)
    return _PICK_NAMES


def pick_due(row):
    """Whether a ledger row is a read PICK_FIX is due on (see PICK_FIX)."""
    return bool(row and row.get("pickFix", 0) < PICK_FIX and not row.get("failed") and row.get("file") in pick_names())


#: NUMBER_GRID 1: the OCR garbles a clue number of a Jumbo's list ("11" read "I" or "1", "51" read "5", "17" read "[7"), and the line
#: then joins the clue above it or reads as no clue at all. Where the grid's numbering has one number of the direction between the
#: numbers read above and below, and the clue's printed count is the length of that light, the token is put right
#: (gale_listener.mend_grid_numbers, run on the page's words and on every enlarged reading of a column or crop). The rows of
#: NUMBER_FILE (a committed list nothing writes) without numberGrid are due, whatever their other stamps.
NUMBER_GRID = 1
NUMBER_FILE = ROOT / "tools" / "data" / "jumbo_number_grid.json"
_NUMBER_NAMES = None


def number_names():
    """The bare GALE_*.pdf names NUMBER_GRID is due on (NUMBER_FILE; none when it is missing)."""
    global _NUMBER_NAMES
    if _NUMBER_NAMES is None:
        _NUMBER_NAMES = gi.committed_names(NUMBER_FILE)
    return _NUMBER_NAMES


def number_due(row):
    """Whether a ledger row is a read NUMBER_GRID is due on (see NUMBER_GRID)."""
    return bool(row and row.get("numberGrid", 0) < NUMBER_GRID and not row.get("failed") and row.get("file") in number_names())


#: MASK_FIX due: the pages of MASK_FILE (tools/data/jumbo_concise_columns.json, the filed puzzles clue_cutoff's concise
#: measure found, by their page's file name) and any read page whose clues outnumber its lights by MASK_CLUES (two
#: sets of lists were read), whole or not, not yet read with MASK_FIX.
MASK_FILE = ROOT / "tools" / "data" / "jumbo_concise_columns.json"
MASK_CLUES = 1.2
_MASK_NAMES = None


def mask_names():
    global _MASK_NAMES
    if _MASK_NAMES is None:
        _MASK_NAMES = gi.committed_names(MASK_FILE)
    return _MASK_NAMES


def mask_due(row):
    """Whether a ledger row is a read MASK_FIX is due on (see MASK_FILE)."""
    if not row or row.get("maskFix", 0) >= MASK_FIX or row.get("failed") or row.get("refused") == NO_NUMBER:
        return False
    if row.get("file") in mask_names():
        return True
    return bool(row.get("lights")) and row.get("clues", 0) >= MASK_CLUES * row["lights"]


def list_due(row):
    """Whether a ledger row is a read LIST_FIX is due on: the pages MASK_FIX is (mask_due: the committed list of filed
    Jumbos holding the Concise's clues, any read page whose clues outnumber its lights by MASK_CLUES) not yet read with it."""
    if not row or row.get("listFix", 0) >= LIST_FIX or row.get("failed") or row.get("refused") == NO_NUMBER:
        return False
    if row.get("file") in mask_names():
        return True
    return bool(row.get("lights")) and row.get("clues", 0) >= MASK_CLUES * row["lights"]


#: RESUME_FIX 1: a page whose columns are interrupted by text between clues (a prize box, an advert: a gap or a
#: notice's words ended the column there, the clues under it never read) is read again with gale_listener.RESUME_LISTS
#: (resume_retry), kept only where it leaves fewer lights blank. Due: a page read to a verdict that is no refusal
#: and not whole, left blank lights, with fewer clues read than the grid has lights (the measured sign of
#: clues lost, not of count-short or misread ones), not yet read with the retry.
RESUME_FIX = 1


def resume_due(row):
    """Whether a ledger row is a read RESUME_FIX is due on (see RESUME_FIX)."""
    return bool(row and row.get("resumeFix", 0) < RESUME_FIX and not row.get("whole") and not row.get("refused")
                and row.get("blank") and not row.get("failed") and row.get("clues", 0) < row.get("lights", 0))


#: WINDOW_READ 1 (r350; Mephisto "refused: no reading parses", 172 pages 1960-99: the cut's block held no ACROSS/DOWN pair
#: or numbered column the readers could parse, an advert or rules block taken for the lists, so every reading was "no words"
#: and no light was ever laid; a refused page never reached WINDOW, whose trial runs only on a laid page). A page whose
#: every reading failed to parse is read again with the lists looked for over the whole page outside the grid
#: (gale_listener.times_block over whole_page_cut: the Listener's own heading / number-column finder picks the lists
#: wherever they stand), kept only when that reading parses where the cut's did not, so a page never reads worse. The rule
#: is the measured refusal, not a paper or a year: every Gale reader that cuts its lists around a read grid and refuses
#: "no reading parses" (Mephisto, Jumbo, TLS) takes it. Due: a row refused "no reading parses" not yet read with it.
WINDOW_READ = 1
NO_PARSE_REFUSAL = "no reading parses"
#: r351 (Mephisto "no clue list on the page", 51 pages 1950-2009, all read before WINDOW_READ): the same window is tried for the
#: other refusal that says the cut's block holds no list at all (no Across/Down heading and no numbered column in it, so the
#: cut missed the lists, which stand elsewhere on the page). A refusal "no clue list on the page" (with or without the
#: "see page" tail) is read again once with the whole-page window, kept only where it parses, so no page reads worse.
NO_LIST_REFUSAL = "no clue list on the page"


def window_refused(refused):
    """Whether a refusal says the cut's block held no list the readers parse (NO_PARSE_REFUSAL, NO_LIST_REFUSAL)."""
    refused = str(refused or "")
    return refused == NO_PARSE_REFUSAL or refused.startswith(NO_LIST_REFUSAL)


def window_read_due(row):
    """Whether a ledger row is a read WINDOW_READ is due on (see WINDOW_READ)."""
    return bool(row and row.get("windowRead", 0) < WINDOW_READ and window_refused(row.get("refused"))
                and not row.get("failed"))


def whole_page_cut(img, box):
    """(box, masks) of the whole page with the grid at `box` masked white: the lists wherever they stand. Needs no edition dir."""
    x0, y0, x1, y1 = box
    return (0, 0, img.width, img.height), [(x0 - 2, y0 - 2, x1 + 2, y1 + 2)]


def window_retry(gl, img, key, box, lengths, read, laid, times_read=None):
    """(read, laid, [block] or None): the reading as it stands when it laid lights, else (every reading refused "no
    reading parses") the reading of the lists found over the whole page outside the grid at `box` where that parses."""
    if laid is not None or not window_refused(read.get("refused")):
        return read, laid, None
    block = gl.times_block(img, key, whole_page_cut(img, box), gl.page_words(img, key))
    if not block:
        return read, laid, None
    again, laid2 = (times_read or gl.times_read)([block], lengths)
    if laid2 is None:
        return read, laid, None
    return again, laid2, [block]


#: ANSWER_FIX 1: a puzzle whose answers are already known from a blog's grid (tools/times_grids.py rebuilds the Times
#: Jumbo's from timesforthetimes' answer posts: file_georgeho_puzzles.blog_answers, the one loader of them) lays its read
#: clues by those answers. The vote's clues that belong to no light of their direction (the number misread: 783's "14 down" for
#: a 24) and the clues another cut of the page read for a light the first left blank are the candidates; a blank light takes
#: the one whose count fills the light and, where several candidates fill it, the one whose wordplay shows the light's answer
#: (clue_answer_fit.shows_answer: a hidden word, an anagram, an acrostic). Used only when the blog's answers are this page's
#: grid's: every light the list has is one of the grid's at its own length (a list may lack lights, only those it has are
#: used), so another puzzle's answers never lay a clue. A page not whole
#: with such answers, read before, is read again once (answer_due).
ANSWER_FIX = 1
_BLOG_ANSWERS = {}


def blog_answers():
    """{puzzle id: {(number, direction): answer}} of the blog's parsed posts (file_georgeho_puzzles.blog_answers), read once."""
    if "all" not in _BLOG_ANSWERS:
        try:
            import file_georgeho_puzzles
            _BLOG_ANSWERS["all"] = file_georgeho_puzzles.blog_answers()
        except (OSError, ValueError, ImportError):
            _BLOG_ANSWERS["all"] = {}
    return _BLOG_ANSWERS["all"]


def known_answers(number, lengths):
    """{light id: answer letters} the blog gives Jumbo `number`, when its list is this grid's: every light it lists is one of the
    grid's and the answer is that light's length. The list may lack lights (the post printed a word-play with no answer for it,
    or an answer the parse could not take whole: 891's "SASH / CORD", 984's "HITCHCOCK (film director)"); it is used for the
    lights it has. A listed light the grid has no such light for, or of another length, makes the list another puzzle's
    (or a misprint of this one's): {}. The proof is the lengths: each of a list's ~60 answers must equal its light's."""
    got = blog_answers().get(f"{SERIES}-{number}") or {}
    out = {f"{n}-{d}": re.sub(r"[^A-Za-z]", "", a or "").upper() for (n, d), a in got.items()}
    if not out or not set(out) <= set(lengths) or any(len(a) != lengths[k] for k, a in out.items()):
        return {}
    return out


def answer_due(row):
    """Whether a ledger row is a read ANSWER_FIX is due on: a verdict not whole and not failed, read before it, of a number
    the blog answers (known_answers needs the grid's lights: the row's own count of lights stands in for them: a list longer
    than it cannot be this grid's, a shorter one may be, it lacks lights)."""
    if not row or row.get("answerFix", 0) >= ANSWER_FIX or (row.get("whole") and not row.get("refusedWrite")) \
            or row.get("failed") or row.get("version") is None:
        return False  # (a whole page the write gate refused is read again too: TEXT_COUNT's 854)
    if not str(row.get("number") or "").isdigit() or row.get("refused") in (NO_NUMBER,) or str(row.get("refused") or "").startswith(GRID_UNREAD):
        return False
    got = blog_answers().get(f"{SERIES}-{int(row['number'])}")
    return bool(got) and (not row.get("lights") or len(got) <= row["lights"])


def count_of(text, enum):
    """(text without its closing count, the count's total) of a voted clue: the laid count, else the one its text ends in."""
    import clue_text
    cut, own = fa.enumeration.split(text or "")
    return (cut or "", clue_text.count_total(str(enum) if enum else own))


def answer_laid(voted, alternatives, laid, blank, lengths, answers):
    """(laid, blank, {light}) with each blank light of `blank` given the clue that fits its known answer (ANSWER_FIX):
    candidates are the vote's clues under a number the grid has no light of in that direction, and the texts the page's other
    cuts read for that light (`alternatives`: times_read's); a candidate must fill the light (its count's total), pass
    ocr_clues.suspect, and not already stand on another light. Of several the one whose wordplay shows the answer
    (clue_answer_fit.shows_answer) takes it; a light two candidates still fit alike stays blank."""
    import clue_answer_fit
    laid, blank, got = dict(laid), dict(blank), set()
    standing = {" ".join((t or "").split()).lower() for t, _, _ in laid.values() if t}
    pool = {}  # light id -> [(text, enum, group)]
    for key, (text, enum, group) in sorted(voted.items()):
        if key in lengths or not (text or "").strip():
            continue
        body, total = count_of(text, enum)
        for lid in blank:
            if lid in answers and lid.split("-")[1] == key.split("-")[1] and lengths.get(lid) == total:
                pool.setdefault(lid, []).append((body, enum or None, group))
    for alt in alternatives or ():
        for lid in blank:
            if lid not in answers:
                continue  # (a partial list: a light the blog gives no answer for is left to the other readers)
            text, enum, group = (alt.get("laid") or {}).get(lid, ("", None, None))
            body, total = count_of(text, enum)
            if body.strip() and total == lengths.get(lid):
                pool.setdefault(lid, []).append((body, enum or None, group))
    for lid in sorted(pool):
        fits = []
        for body, enum, group in pool[lid]:
            if " ".join(body.split()).lower() in standing or fa.ocr_clues.suspect(body) or any(
                    body == f[0] for f in fits):
                continue
            fits.append((body, enum, group))
        shown = [f for f in fits if clue_answer_fit.shows_answer(f[0], answers[lid])]
        pick = shown if shown else fits
        if len(pick) == 1:
            body, enum, group = pick[0]
            laid[lid] = (body, enum or fa.ocr_clues.GridCount(lengths[lid]), group)
            standing.add(" ".join(body.split()).lower())
            blank.pop(lid, None)
            got.add(lid)
    return laid, blank, got


#: PRINT_FIX 1: a clue the OCR cannot read at all (the count read as letters, a line lost) but a person read off the page's
#: print by eye stands in PRINT_FILE (tools/data/jumbo_print_clues.json: {"puzzle number": {"light": "the clue as printed,
#: its count last"}}), and print_laid lays it on its light in every read, so a reread keeps it. The print is the last word
#: on a light it names: it replaces whatever the readers laid there. Its count must fill the light, or the light is left as
#: it was and blank for that reason. A page of the table not whole and not read since PRINT_FIX is due (print_due).
PRINT_FIX = 1
PRINT_FILE = ROOT / "tools" / "data" / "jumbo_print_clues.json"
_PRINT_CLUES = None
NO_PRINT_COUNT = "the clue read off the print has no count"


def print_clues():
    """{puzzle number: {light: clue as printed}} of PRINT_FILE (empty when it is missing)."""
    global _PRINT_CLUES
    if _PRINT_CLUES is None:
        try:
            _PRINT_CLUES = {int(n): dict(lights) for n, lights in json.loads(PRINT_FILE.read_text()).items()}
        except (OSError, ValueError):
            _PRINT_CLUES = {}
    return _PRINT_CLUES


def print_due(row):
    """Whether a ledger row is a read PRINT_FIX is due on: a page of PRINT_FILE's puzzles left not whole, not read since."""
    return bool(row and row.get("printFix", 0) < PRINT_FIX and not row.get("whole") and not row.get("refused")
                and not row.get("failed") and row.get("number") in print_clues())


def print_laid(number, laid, blank, lengths):
    """(laid, blank, {light}) with the clues of puzzle `number` in PRINT_FILE laid (PRINT_FIX): a light the grid has, whose
    printed count fills it. The others stay as they were; a named light the count does not fit is blank with that why."""
    import clue_text
    laid, blank, put = dict(laid), dict(blank), set()
    for lid, printed in sorted(print_clues().get(number, {}).items()):
        if lid not in lengths:
            continue
        text, enum = fa.enumeration.split(printed)
        if not text or not enum:
            blank[lid] = NO_PRINT_COUNT
        elif clue_text.count_total(enum) != lengths[lid]:
            blank[lid] = f"the clue read off the print has count ({enum}), not the light's {lengths[lid]}"
        else:
            laid[lid] = (text, fa.ocr_clues.shape(enum), (laid.get(lid) or ("", None, None))[2])
            blank.pop(lid, None)
            put.add(lid)
    return laid, blank, put


#: LOST_FIX 1 (r344; Gale TLS 1995-2014 pages unfiled with one light blank "no clue read for it" / "no reading laid a
#: clue on it" (42 of 80) or one clue suspect (49 of 106 unfit), the Jumbo's readers share the layout): a clue the page's
#: readers lost whole (its number's line missing from the list: a gap between the neighbours' lines) or kept wordless,
#: and a laid clue ocr_clues.suspect flags, are read again in their own band of the page by every Tesseract variant of
#: ocr_retry (fa.lost_line_band / lost_line_text, the rule Gale's daily papers already use as LOST_LINE), kept only
#: when two variants print it alike, it opens on the light's number, closes on a count that fills the light and no
#: word of it is suspect. A light the band does not settle stays as it was, so no page reads worse.
#: Due: a page read to a verdict that is no refusal and not whole, with 1-3 blank lights of those reasons (or, with
#: no blank light, 1-3 suspect clues in the verdict's `unfit`), not yet read since LOST_FIX.
LOST_FIX = 1
LOST_WHYS = ("no reading laid a clue on it", "no clue read for it")
LOST_MOST = 3
#: LOST_MANY 1 (r344; Mephisto 4+ blank pages (102) and 2-3 blank pages (51) "no reading laid a clue on it", Jumbo 4+ (30)):
#: the band re-read of LOST_FIX is capped at LOST_MOST lights, but a page whose lists were found (the readers laid a clue
#: on LISTS_FOUND of its lights) and still has blank lights of LOST_WHYS has single clues the vote dropped (two readings
#: never spelt one alike, its number's line lost), not lost lists: each is read again in its own band, however many,
#: the same two-variants-alike test as LOST_FIX settling it, so a light the band does not settle stays blank and the page
#: never reads worse. Every paper whose reader lays lights on a grid and counts lights found (Mephisto, Jumbo, TLS) takes it.
LOST_MANY = 1


def lost_found(agreed, lights):
    """Whether a page's lists count as found: the readers laid a clue on LISTS_FOUND of its lights."""
    return bool(lights) and (agreed or 0) >= LISTS_FOUND * lights


def lost_most(agreed, lights):
    """The most blank lights of LOST_WHYS read again in their bands: LOST_MOST, or every light where the lists are found."""
    return lights if lost_found(agreed, lights) else LOST_MOST


def lost_many_due(row):
    """Whether a ledger row is a read LOST_MANY is due on: not whole, no refusal, lists found, with a blank light of
    LOST_WHYS the LOST_FIX read (at most LOST_MOST blank lights, all of those reasons) did not already try."""
    if not row or row.get("lostMany", 0) >= LOST_MANY or row.get("whole") or row.get("refused") or row.get("failed"):
        return False
    blank, why = row.get("blank"), row.get("why")
    if row.get("version") is None or not isinstance(blank, list) or not isinstance(why, dict) or not lost_found(
            row.get("agreed"), row.get("lights")):
        return False
    lost = [lid for lid in blank if str(why.get(lid, "")).startswith(LOST_WHYS)]
    return bool(lost) and not (row.get("lostFix", 0) >= LOST_FIX and len(blank) <= LOST_MOST and len(lost) == len(blank))


#: LOST_SHORT 1 (r345; Jumbo 1995-2009 pages unfiled with "its count (5) is short of the light's 13", 16 with 4+ blank
#: lights and 9 with 1-3): a clue whose count wraps onto a second printed line ("... (5," over "8)") was cut where the
#: second line opens on figures, the column finder taking "8)" for the next clue's number, so the clue kept the count's
#: head and the light stood short. Every Tesseract page reader that numbers clue lines by their opening figures does
#: the same (Jumbo, TLS and the Mephisto share lost_filled). The rule: a line opening on figures closed by ")" before
#: any letter is the tail of the count above, not a clue's number, so the light's band (short_band) takes the lines
#: down to the one closing the count and is read again by the Tesseract variants (lost_line_text: two variants alike,
#: opening on the light's number, a count filling the light); a light the band does not settle stays blank, so no page
#: reads worse. Jumbo pages are due via tools/data/jumbo_lost_short.json (the ledger's unfiled pages with lists found
#: and a count-short light); a page of any paper read from now on takes the rule in lost_filled.
LOST_SHORT = 1
LOST_SHORT_FILE = ROOT / "tools" / "data" / "jumbo_lost_short.json"
_LOST_SHORT_NAMES = None
SHORT_RE = re.compile(r"^its count \(.*\) is short of the light's \d+$")
#: A line opening on a count's tail: figures (with "," or "-") closed by ")" before any letter.
COUNT_TAIL = re.compile(r"^\W{0,2}\d{1,2}(?:\s*[,\-]\s*\d{1,2})*\s*\)")
SHORT_LINES = 6


def lost_short_names():
    """The bare GALE_*.pdf names LOST_SHORT is due on (LOST_SHORT_FILE; none when it is missing)."""
    global _LOST_SHORT_NAMES
    if _LOST_SHORT_NAMES is None:
        _LOST_SHORT_NAMES = gi.committed_names(LOST_SHORT_FILE)
    return _LOST_SHORT_NAMES


def lost_short_due(row):
    """Whether a ledger row is a read LOST_SHORT is due on: not whole, refused or failed, not read since, and either a page
    of LOST_SHORT_FILE or (measured, for every reader that stamps lostShort: Jumbo, TLS, Mephisto) one left with a blank
    light whose reason is a count short of its light (SHORT_RE), at most lost_most such lights."""
    if not row or row.get("lostShort", 0) >= LOST_SHORT or row.get("whole") or row.get("refused") or row.get("failed"):
        return False
    if row.get("file") in lost_short_names():
        return True
    blank, why = row.get("blank"), row.get("why")
    if row.get("version") is None or not isinstance(blank, list) or not isinstance(why, dict):
        return False
    short = [lid for lid in blank if SHORT_RE.match(str(why.get(lid, "")))]
    return bool(short) and len(short) <= max(lost_most(row.get("agreed"), row.get("lights")), LOST_MOST)


def short_band(cols, lid, lengths):
    """(y0, y1, x0, x1) of the printed lines of the count-short light `lid` in `cols` ({reader: [column: [line]]}),
    or None: from the line opening on its number down to the line closing a count that fills the light, over lines
    opening on a count's tail (COUNT_TAIL) and none opening on another clue's number or a heading (SHORT_LINES at most)."""
    n, direction = lid.split("-")
    cells = lengths.get(lid)
    for reader in ("ch", "en5", "times", "djvu"):
        for col in cols.get(reader) or ():
            seen, got = None, []
            for line in col:
                text = str(line[4])
                head = re.match(r"\W*(across|down)\b", text, re.I)
                if head:
                    seen = head.group(1).lower()
                if not got:
                    if seen == direction and re.match(rf"\W*0?{n}\b", text):
                        got.append(line)
                    continue
                if head or (re.match(r"\W*\d{1,2}\b", text) and not COUNT_TAIL.match(text)) or len(got) >= SHORT_LINES:
                    break
                got.append(line)
                found = re.findall(r"\(\s*(\d{1,2}(?:\s*[,\-]\s*\d{1,2})*)\s*\)", " ".join(str(l[4]) for l in got))
                if found and fa.clue_text.count_total(found[-1]) == cells:
                    break
            if len(got) > 1 and any(COUNT_TAIL.match(str(l[4])) for l in got[1:]):
                x0, x1 = min(l[2] for l in col), max(l[3] for l in col)
                band = (min(l[0] for l in got), max(l[1] for l in got), x0, x1)
                if x1 - x0 >= fa.MIN_TILE and band[1] - band[0] >= fa.MIN_TILE / 2:
                    return band
    return None


#: DISPUTE_FIX 1 (r351; Gale TLS pages 1991-2014 unfiled with ONE blank light, 44 of 45 for a word the readers disputed
#: in a clue they DID read: "both read 'bk', not a word" 8, "no other reading has 'say'" 8, "readings differ: Bronte /
#: Bront" 6, "its count (4) is short of the light's 10" 6, "the clue's end/start is lost" 6, "a quotation it never closes"
#: 3; none lost its line, so the lost-line rule of LOST_FIX never read them; and Jumbo pages 1997-2005 unfiled "other",
#: every light laid and no blank light (27), whole false because fa.complete found a suspect word: a page whose lists were
#: found kept only LOST_MOST suspect clues read again in their band). The rule, for every reader that shares lost_filled
#: (TLS, Jumbo, Mephisto): a blank light whose reason is a disputed word (DISPUTE_WHYS) is read again in the band of its
#: own clue lines by every Tesseract variant (as a suspect clue is), and where the page's lists are found (lost_found) the
#: suspect clues read again are every one of the page's, not LOST_MOST; kept only when two variants print the clue alike,
#: it opens on the light's number, closes on a count that fills the light and no word of it is suspect, so a light the
#: band does not settle stays as it was and no page reads worse.
#: Due: a page not whole, not refused, not read since DISPUTE_FIX, whose blank lights (1-3, or any number where the lists
#: are found) include a disputed word, or with no blank light and its lists found.
DISPUTE_FIX = 1
DISPUTE_WHYS = ("both read ", "readings differ", "no other reading has", "the clue's end is lost", "the clue's start is lost",
                "a quotation it never closes", "a capital inside a word", "runs on into the next clue", gale_read.GATE_WHY)


def dispute_due(row):
    """Whether a ledger row is a read DISPUTE_FIX is due on (see DISPUTE_FIX)."""
    if not row or row.get("disputeFix", 0) >= DISPUTE_FIX or row.get("whole") or row.get("refused") or row.get("failed"):
        return False
    blank, why = row.get("blank"), row.get("why")
    if row.get("version") is None or not isinstance(blank, list) or not isinstance(why, dict):
        return False
    if not blank:
        return lost_found(row.get("agreed"), row.get("lights"))
    if len(blank) > lost_most(row.get("agreed"), row.get("lights")):
        return False
    return any(str(why.get(lid, "")).startswith(DISPUTE_WHYS) for lid in blank)


def lost_due(row):
    """Whether a ledger row is a read LOST_FIX is due on (see LOST_FIX)."""
    if not row or row.get("lostFix", 0) >= LOST_FIX or row.get("whole") or row.get("refused") or row.get("failed"):
        return False
    if row.get("version") is None:
        return False
    blank = row.get("blank") or []
    why = row.get("why") or {}
    if blank:
        return len(blank) <= LOST_MOST and all(str(why.get(lid, "")).startswith(LOST_WHYS) for lid in blank)
    return 1 <= len((row.get("unfit") or {}).get("suspect") or {}) <= LOST_MOST


def lost_columns(blocks, gl):
    """[(image, {"times": [[heading line, *across lines], [heading line, *down lines]]})] of each block's clue lists
    (gale_listener.page_columns), each opened by a heading line so ocr_retry.clue_lines knows its direction."""
    out = []
    for bimg, bkey in blocks:
        try:
            lists = gl.page_columns(gl.page_words(bimg, bkey))
        except (OSError, RuntimeError, ValueError):
            lists = None
        if not lists or len(lists) != 2 or not all(lists):
            continue
        cols = []
        for name, lines in zip(("ACROSS", "DOWN"), lists):
            first = lines[0]
            cols.append([(first[0] - 1, first[0], first[2], first[3], name), *lines])
        out.append((bimg, {"times": cols}))
    return out


def lost_filled(blocks, laid, blank, lengths, gl, most=LOST_MOST):
    """(laid, blank, {light}) with each blank light of LOST_WHYS (at most `most`: lost_most), and each laid clue
    ocr_clues.suspect flags (at most LOST_MOST), read again in its own band (LOST_FIX, LOST_MANY); a light not settled
    stays as it was."""
    import subprocess
    todo = sorted(lid for lid, why in blank.items() if str(why).startswith(LOST_WHYS) and lid in lengths)
    short = sorted(lid for lid, why in blank.items() if SHORT_RE.match(str(why)) and lid in lengths)
    if short and len(todo) + len(short) <= max(most, LOST_MOST):
        todo = sorted([*todo, *short])  # LOST_SHORT: count-short lights ride along where no more than `most` lights are read
    weak = sorted(lid for lid, (text, _, _) in laid.items()
                  if text and lid in lengths and lid not in blank and fa.ocr_clues.suspect(text))
    disputed = sorted(lid for lid, why in blank.items() if str(why).startswith(DISPUTE_WHYS) and lid in lengths)
    if disputed and len(todo) + len(disputed) <= max(most, LOST_MOST):
        todo = sorted([*todo, *disputed])  # DISPUTE_FIX: a disputed word's clue is read again in its own lines' band
    if not (todo or weak) or len(todo) > max(most, LOST_MOST if short else 0) or len(weak) > max(most, LOST_MOST):
        return laid, blank, set()
    laid, blank, got = dict(laid), dict(blank), set()
    columns = lost_columns(blocks, gl)
    for lid in [*todo, *weak]:
        for bimg, cols in columns:
            try:
                if lid in blank and lid in short:
                    band = short_band(cols, lid, lengths)
                elif lid in blank and lid not in disputed:
                    band = fa.lost_line_band(cols, lid, lengths)
                else:
                    lines, _ = fa.ocr_retry.clue_lines(cols, lid)
                    col = next((c for c in cols["times"] if lines and lines[0] in c), None)
                    band = (min(l[0] for l in lines), max(l[1] for l in lines), min(l[2] for l in col),
                            max(l[3] for l in col)) if lines and col else None
                    if band and (band[3] - band[2] < fa.MIN_TILE or band[1] - band[0] < fa.MIN_TILE / 2):
                        band = None
                read = fa.lost_line_text(bimg, band, lid, lengths[lid]) if band else None
            except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
                read = None
            if read:
                laid[lid] = (read[0], read[1], (laid.get(lid) or (None, None, None))[2])
                blank.pop(lid, None)
                got.add(lid)
                break
    return laid, blank, got


def lost_reread(verdict, blocks, laid, blank, lengths, gl):
    """lost_filled of a page whose reading laid `verdict`'s "agreed" clues, with every stamp of the rereads it makes: the one
    place a read of any paper sets them, so none is left due (lost_due, lost_many_due, dispute_due, lost_short_due) for a
    reread it has had. It is made with no blank light too: a suspect clue is read again in its lines."""
    laid, blank, lost = lost_filled(blocks, laid, blank, lengths, gl, lost_most(verdict.get("agreed", 0), len(lengths)))
    verdict.update(lostFix=LOST_FIX, lostMany=LOST_MANY, disputeFix=DISPUTE_FIX, lostShort=LOST_SHORT)
    if lost:
        verdict["lostLine"] = sorted(lost)
    return laid, blank, lost


#: Bumped when a page left with blank lights is read again with the clue-column finder widened to the Jumbo's own
#: numbering (opens_retry). Only the pages in tools/data/jumbo_opens_fix.json (a committed list nothing writes: the
#: pages whose reading the retry mends, found by reading every open page with the retry off and on) are read again.
OPENS_FIX = 1
OPENS_FIX_FILE = ROOT / "tools" / "data" / "jumbo_opens_fix.json"
_OPENS_FIX_NAMES = None


def opens_fix_names():
    """The bare GALE_*.pdf names OPENS_FIX is due on (OPENS_FIX_FILE; none when it is missing)."""
    global _OPENS_FIX_NAMES
    if _OPENS_FIX_NAMES is None:
        _OPENS_FIX_NAMES = gi.committed_names(OPENS_FIX_FILE)
    return _OPENS_FIX_NAMES


#: VLM_ALL_FIX 1: the VLM is asked the clue columns holding a blank light of a page whose lists were found (the OCR
#: laid a clue on at least half the lights) whatever the count of blank lights: the cap of VLM_BLANKS left 87 pages
#: with 17+ blank lights (count-short, run-on, lost-number lights beside a mostly read list) unasked, though the
#: ask is a strip per column, not per light, and vlm_laid lays only a clue its count fills the light of and the
#: page's own OCR spells. Only the pages in tools/data/jumbo_vlm_all.json (a committed list nothing writes: the
#: ledger's unfiled rows read with that many blank lights, no VLM ask and lists found) are read again.
VLM_ALL_FIX = 1
VLM_ALL_FILE = ROOT / "tools" / "data" / "jumbo_vlm_all.json"
_VLM_ALL_NAMES = None
#: Bumped when a DOWN list whose lines hang left of its clue numbers (a Jumbo's second lines start at the column's edge)
#: is cut at that edge, not at the numbers (gale_listener.down_left / hanging_left): the cut at the numbers dropped
#: every second line crossing it as a title over both columns and gave the column's other second lines to the lines
#: beside them (675's 1 across took 1 down's "upsetting auntie"). Only the pages in tools/data/jumbo_hang_fix.json (a
#: committed list nothing writes: the pages whose cached readings' clue text the new cut changes) are read again.
HANG_FIX = 1
HANG_FIX_FILE = ROOT / "tools" / "data" / "jumbo_hang_fix.json"
_HANG_FIX_NAMES = None


def hang_fix_names():
    """The bare GALE_*.pdf names HANG_FIX is due on (HANG_FIX_FILE; none when it is missing)."""
    global _HANG_FIX_NAMES
    if _HANG_FIX_NAMES is None:
        _HANG_FIX_NAMES = gi.committed_names(HANG_FIX_FILE)
    return _HANG_FIX_NAMES


#: The share of a page's lights the OCR laid a clue on at which its lists count as found.
LISTS_FOUND = 0.5


def vlm_all_names():
    """The bare GALE_*.pdf names VLM_ALL_FIX is due on (VLM_ALL_FILE; none when it is missing)."""
    global _VLM_ALL_NAMES
    if _VLM_ALL_NAMES is None:
        _VLM_ALL_NAMES = gi.committed_names(VLM_ALL_FILE)
    return _VLM_ALL_NAMES


def vlm_cap(agreed, lights):
    """The most blank lights the VLM is asked a page's columns for: VLM_BLANKS, or any count where the OCR laid a
    clue on LISTS_FOUND of the lights (the lists are found: the blanks are single clues' faults, not lost lists)."""
    return max(lights, VLM_BLANKS) if lights and agreed >= LISTS_FOUND * lights else VLM_BLANKS


def due_reason(row):
    """Why plan_pages reads a page: ASKED_REASON for a re-read asked for (request_page: not the low-yield Gale-fetch
    reason, and read first), else gale_read.due_reason."""
    return ASKED_REASON if row and row.get("asked") else gale_read.due_reason(row, VERSION)


#: The reason of a page a re-read was asked of (fa's "annotation asked": evidence, rank 1, not low-yield).
ASKED_REASON = "annotation asked"


def request_page(number, why, store=STORE):
    """Ask for the Jumbo page of puzzle `number` to be read again: the page's newest ledger row is appended once more,
    unread (version None) and marked "asked" (due_reason, asked_units: the page is planned as "annotation asked" and
    leads the reads, as a hintRedo does for the archive's editions). The next read's row has no mark, so it closes the
    request. Returns the request ({"id", "filer": "jumbo", "source": the page's name, "why"}), or None when no page was
    read for the number or it is already asked and not read since."""
    # a row naming an edition folder (file_typed_pages) is no saved page of ours to read again
    rows = [r for r in load_ledger(store).values() if r.get("number") == number and r.get("date") and "/" not in r["file"]]
    if not rows:
        return None
    row = max(rows, key=lambda r: bool(r.get("whole")))
    if row.get("asked") and not read_done(row):
        return None
    append_row({**row, "asked": sorted(set(why)), "version": None}, store)
    return {"id": f"timesjumbo-{number}", "filer": "jumbo", "source": row["file"], "why": sorted(set(why))}


#: The `why` of a request (request_page) for a page whose puzzle's answers are held already (a blog gives them): its read files the
#: puzzle whole, with no solve and no solution page.
ANSWERS_KNOWN = "blog answers known"


def asked_units(store=STORE, why=None):
    """The units (PREFIX + page name) of the pages whose newest row is a request not read since; with `why`, those asked for it."""
    return [PREFIX + n for n, r in load_ledger(store).items()
            if r.get("asked") and not read_done(r) and (why is None or why in r["asked"])]


def plan_pages(saved=SAVED, store=STORE):
    """One unit per saved page not read at VERSION (or whose last attempt crashed), newest first."""
    rows = load_ledger(store)
    return gale_read.plan_pages(PREFIX, page_files(saved), lambda n: read_done(rows.get(n)), lambda n: due_reason(rows.get(n)),
        filed=gale_read.filed_whole(SERIES, Path(store) / LEDGER))


def plan(saved=SAVED, store=STORE, solutions=SOLUTIONS, docs=DOCS):
    """The pages not yet read, then the filed puzzles whose solution page is on disk."""
    return plan_pages(saved, store) + plan_solutions(store, solutions, docs)


# ------------------------------------------------------------ the solution pages

_LISTED = {}
#: The citations read off the solution PDFs, in the store (load_titles).
TITLES = "solution_titles.json"


def citation(cite):
    """(title, date) of a Gale citation ('"Answers." Times, 15 Nov. 2014, p. 152'), or None."""
    return gale_read.cited(cite, CITED)


def title_number(title):
    """The Jumbo number a solution page's title names ("Solution to Bank Holiday Jumbo 168"), or None:
    an "Answers" page's number is only in its text, so it links by date and the grid's blocks."""
    m = SOLUTION_REF.search(title or "")
    return figure(m.group(1)) if m else None


def doc_titles(docs=DOCS):
    """{doc id: (issue date, title)} of docs.json's jumbo-solution rows. It is a log (gale_log: a JSON object, then a line
    a change), so json.loads refuses it whenever a lookup was added since its last fold."""
    out = {}
    for key, val in gale_log.under(gale_log.rows(Path(docs)), "TTDA/jumbo-solution/"):
        if not isinstance(val, dict) or not val.get("doc"):
            continue
        m = DOC_ID.search(str(val["doc"]).upper())
        try:
            day = datetime.date.fromisoformat(key.rsplit("/", 1)[1])
        except ValueError:
            continue
        if m:
            out[m.group(0)] = (day, val.get("title") or "")
    return out


def load_titles(store):
    """{solution PDF name: [size, ISO date or None, title]} of the citations read off the PDFs before."""
    try:
        held = json.loads((Path(store) / TITLES).read_text())
    except (OSError, ValueError):
        return {}
    return held if isinstance(held, dict) else {}


def save_titles(titles, store):
    """Keep `titles` (load_titles' shape) for the next process, over whatever another wrote meanwhile."""
    path = Path(store) / TITLES
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f"{TITLES}.{os.getpid()}")
    part.write_text(json.dumps({**load_titles(store), **titles}))
    os.replace(part, path)


def solution_files(folder=SOLUTIONS, docs=DOCS, store=None):
    """[(name, issue date, title)] of the solution PDFs, by date. The folder is listed once per
    process (again only when its mtime moves: the fetch is still adding files), the date and title
    from docs.json, else the PDF's own citation, read once and kept in `store` (None: this process only):
    every restart of the queue read hundreds of whole PDFs off the share again."""
    folder = Path(folder)
    try:
        stamp = folder.stat().st_mtime_ns
    except OSError:
        return []
    held = _LISTED.get(str(folder))
    if held is None or held[0] != stamp:
        names = sorted(p.name for p in folder.iterdir() if p.suffix.lower() == ".pdf" and not p.name.startswith("."))
        held = _LISTED[str(folder)] = (stamp, names, {})
    titled = doc_titles(docs)
    kept = load_titles(store) if store and len(held[2]) < len(held[1]) else {}
    fresh = {}
    out = []
    for name in held[1]:
        if name not in held[2]:
            m = DOC_ID.search(name.upper())
            found = titled.get(m.group(0)) if m else None
            if found is None:
                size = (folder / name).stat().st_size  # a PDF caught half written is read again once it has grown
                row = kept.get(name)
                if not row or row[0] != size:
                    data = (folder / name).read_bytes()
                    cite = citation(gi.pdf_text(data, pages=4))  # the citation sits on a later page of a Gale PDF
                    row = fresh[name] = [len(data), cite[1].isoformat() if cite else None, cite[0] if cite else ""]
                found = (datetime.date.fromisoformat(row[1]), row[2]) if row[1] else None
            held[2][name] = found
        if held[2][name]:
            out.append((name, *held[2][name]))
    if fresh and store:
        save_titles(fresh, store)
    return sorted(out, key=lambda r: (r[1], r[0]))


def load_solved(store=STORE):
    return gale_read.load_rows(Path(store) / SOLVED, "number")


def append_solved(row, store=STORE):
    gale_read.append_row(Path(store) / SOLVED, row)


def candidates(row, files):
    """The names of the solution pages that may print the puzzle `row` (a ledger row: number, date):
    those titled with its number, and the untitled ones (an Answers page) issued within WINDOW_DAYS after it."""
    day = datetime.date.fromisoformat(row["date"])
    out = []
    for name, issued, title in files:
        n = title_number(title)
        if n is not None:
            if n == row["number"]:
                out.append(name)
        elif 0 < (issued - day).days <= WINDOW_DAYS:
            out.append(name)
    return out


def filed_rows(store=STORE):
    """The ledger rows of the puzzles filed whole: by this tool (wrote), or by hand (a whole row whose
    puzzle file exists in the puzzles store; one stat per such row)."""
    from fetch_puzzle import puzzle_path
    out = []
    for r in load_ledger(store).values():
        if not (r.get("whole") and r.get("number") and r.get("date")):
            continue
        if r.get("wrote") or puzzle_path(SERIES, r["number"]).exists():
            out.append(r)
    return out


#: The refusal solve_puzzle gives when no tried solution page has the puzzle's blocks.
NO_BLOCKS = "no solution page has the puzzle's blocks"


def stale_reading(last):
    """Whether the solved row `last` ({} when none) was made by an older reading than SOLVED_VERSION's. A row
    refused for want of a page with the puzzle's blocks (NO_BLOCKS) is not stale at a newer cell reader: that fit is
    judged before any cell is read, so only a solution page it has not tried (the callers' tried-set test) or a
    better judging of the fit (FIT_FIX) can change it. Every such refusal was read again at each bump and refused
    again (SOLVED_VERSION 4: 36 of 36)."""
    if str(last.get("refused") or "").startswith(NO_BLOCKS) and last.get("version"):
        return last.get("fitFix", 0) < FIT_FIX
    return last.get("version") != SOLVED_VERSION


def settled(number):
    """Whether puzzle `number`'s file has every light answered, not off a solution page (origin "published"): solve_puzzle
    fills only blank lights there (keep), so a page can change nothing. 12-10: 18 of 27 solution reads were of such files."""
    from fetch_puzzle import puzzle_path
    try:
        puzzle = json.loads(puzzle_path(SERIES, number).read_text())
    except (OSError, ValueError):
        return False
    entries = puzzle.get("entries") or ()
    return bool(entries) and all(e.get("solution") for e in entries) and (puzzle.get("solutions") or {}).get("origin") != "published"


def plan_solutions(store=STORE, solutions=SOLUTIONS, docs=DOCS):
    """One unit per filed puzzle with a solution page on disk that was not tried at SOLVED_VERSION, unless its answers
    are settled() (a TIE_FIX retake, which may clear them, aside)."""
    rows = filed_rows(store)
    if not rows:
        return []
    files = solution_files(solutions, docs, store)
    if not files:
        return []
    done = load_solved(store)
    out = []
    for r in sorted(rows, key=lambda r: r["date"], reverse=True):
        cands = candidates(r, files)
        last = done.get(r["number"]) or {}
        tie = r["number"] in tie_numbers() and last.get("tieFix", 0) < TIE_FIX
        if cands and (tie or ((stale_reading(last) or set(cands) - set(last.get("tried") or ())) and not settled(r["number"]))):
            out.append({"rel": SOLUTION_PREFIX + str(r["number"]), "rank": fa.RANKS[fa.JUMBO_SOLUTION],
                        "reason": fa.JUMBO_SOLUTION, "needs": []})
    return out


def grid_candidates(img, share=GRID_SHARE):
    """[box] of the grid-sized ink on a solution page: page_grids' boxes and every square patch of ink
    (a Times page prints its grid ~38% of the page wide; page_grids keeps the widest *lattice-like* box,
    which can be a photo or a text block, and then never offers the real grid). The block fit judges them."""
    out = [list(b) for b in gi.page_grids(img)]
    for b in fa.grids_on(img, shaped=gi.square):
        b = list(b)
        if not any(max(abs(x - y) for x, y in zip(b, o)) < 0.05 * (b[2] - b[0]) for o in out):
            out.append(b)
    px = grid_px(img, share)
    return [b for b in out if px[0] <= b[2] - b[0] <= px[1]]


def solution_box(path, grid, store=STORE, share=GRID_SHARE, scale=1):
    """(block agreement, page index, box) of the grid-sized ink on a solution page whose blocks are the
    puzzle's `grid`'s, or None. The page's grid-shaped boxes are kept in the store."""
    import numpy as np
    from PIL import Image
    import archive_org_jumbo as aj
    import trove_solution_ocr
    cache =Path(store) / "solboxes2" / f"{Path(path).stem}.json"
    pages = gi.images(Path(path))
    if cache.exists():
        boxes = json.loads(cache.read_text())
    else:
        boxes = [[i, b] for i, (img, _) in enumerate(pages) for b in grid_candidates(img, share)]
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(boxes))
    fitted = []
    for i, box in boxes:
        crop = pages[i][0].crop(tuple(box)).convert("L")
        gray = np.asarray(crop.resize((crop.width * scale, crop.height * scale), Image.LANCZOS) if scale > 1 else crop)
        fits = []
        try:
            fits.append(aj.block_fit(gray, grid, trove_solution_ocr.lattice(gray, len(grid), tight=True)))
        except ValueError:
            pass
        # A crop whose frame is no clean rules (a top rule too thin to count: lattice() starts a row
        # low): the reader's own framings, as read_framed matches them, are fitted too.
        try:
            fits += [trove_solution_ocr.block_agreement(g, grid, (ys, xs))
                     for g, ys, xs in trove_solution_ocr.framings(gray, grid)]
        except ValueError:
            pass
        fit = max(fits, default=None)
        if fit is None:
            continue
        fitted.append((fit, i, tuple(box)))
    if not fitted:
        return None
    top = max(fitted)
    if top[0] < FIT:
        return top
    # SOLUTION_TIE: two grids with the puzzle's blocks fit alike (a page of Answers prints "Solution to Cryptic Jumbo 856" and
    # "Solution to Times2 Jumbo 856", one grid set under each, both on the Jumbo's lattice): the one under the Times2's
    # heading is not the cryptic's. Told apart by the headings over them, else refused, never taken by order.
    tied = []
    for f in sorted((f for f in fitted if f[0] >= top[0] - SOLUTION_TIE), reverse=True):
        if not any(f[1] == g[1] and box_overlap(f[2], g[2]) > 0.5 for g in tied):
            tied.append(f)
    if len(tied) > 1:
        tied = told_apart(tied, pages)
    return tied[0] if len(tied) == 1 else None


#: SOLUTION_TIE 1: grids whose block agreement is within this of the best are alike.
SOLUTION_TIE = 0.02
TIE_FIX = 1
TIE_FILE = ROOT / "tools" / "data" / "jumbo_solution_ties.json"
_TIE_NUMBERS = None
CONCISE_HEAD = re.compile(r"\b(?:t2|times\s?2|concise|quick)\b|times\?", re.IGNORECASE)


def tie_numbers():
    """The Jumbo numbers TIE_FIX is due on (TIE_FILE: the filed puzzles whose solution page, in the store's boxes, holds
    two grids of one size: read once before the tie was told apart)."""
    global _TIE_NUMBERS
    if _TIE_NUMBERS is None:
        _TIE_NUMBERS = gi.committed_names(TIE_FILE)
    return _TIE_NUMBERS


def box_overlap(a, b):
    """The share of the smaller box `a` or `b` that the other covers."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return max(0, w) * max(0, h) / max(1, min(area(a), area(b)))


def told_apart(tied, pages):
    """[the one of the fits `tied` ((fit, page index, box)) set under no Times2 / T2 / Concise heading], else the one set
    under a "Cryptic" heading, else []: the words of the lines just over each box (the title and the winner's line)."""
    import gale_listener as gl
    heads = []
    for f in tied:
        img = pages[f[1]][0]
        words = gl.page_words(img, gl.image_key(img))
        lh = gl.line_height(words)
        box = f[2]
        # A Times page sets the title either over the grid or beside it, level with its top edge ("Solution to Cryptic Jumbo
        # 951" to the right of its grid, 951 and 1054): the words just right of the box, up to a width of it or to the next
        # tied grid's left edge on that row, are its heading too.
        right = min([box[2] + (box[2] - box[0])]
                    + [g[2][0] - lh for g in tied if g[1] == f[1] and g[2][0] >= box[2] and g[2][1] < box[3] and g[2][3] > box[1]])
        text = " ".join(w[4] for w in sorted(words, key=lambda w: (w[1], w[0]))
                        if (box[1] - 4 * lh <= w[3] <= box[1] + lh / 2 and box[0] - 2 * lh <= w[0] <= box[2])
                        or (box[1] - lh <= w[1] <= box[1] + 3 * lh and box[2] <= w[0] < right))
        heads.append((f, text))
    plain = [f for f, t in heads if not CONCISE_HEAD.search(t)]
    if len(plain) == 1:
        return plain
    cryptic = [f for f, t in heads if re.search(r"cryptic", t, re.IGNORECASE) and not CONCISE_HEAD.search(t)]
    return cryptic if len(cryptic) == 1 else []


def read_crop(path, index, box, crop, grid, enums=None):
    """{light id: answer} read off the solution grid at `box` of page `index` of `path`, saved as `crop`: the cells
    classified (the print is the Times'), the clues' counts `enums` ({(number, direction): enumeration}) fitting what
    it then leaves unread."""
    import trove_solution_ocr
    crop.parent.mkdir(parents=True, exist_ok=True)
    gi.images(Path(path))[index][0].crop(tuple(box)).save(crop)
    answers, _ = trove_solution_ocr.read_answers(crop, grid, tight=True, classify=True, enums=enums)
    return {f"{n}-{d}": w for (n, d), w in answers.items()}


def solve_puzzle(old, names, solutions=SOLUTIONS, store=STORE, finder=None, reader=None, tool=TOOL, retake=False, replace=False, reshape=None):
    """(verdict, new puzzle or None): `old`, the held puzzle this tool filed, with the answers of the
    solution page among `names` whose grid has its blocks. Only a blank light takes an answer that
    fits (merge_answers keep: blog and hand answers stand); refused when the reading does not fit the
    grid's lights and crossings. `finder` and `reader` stand in for the image work."""
    import copy
    import trove_solution_ocr
    finder, reader = finder or solution_box, reader or read_crop
    verdict = {"tried": list(names)}
    grid = trove_solution_ocr.puzzle_grid(old)
    best = None
    for name in names:
        found = finder(Path(solutions) / name, grid, store)
        if found and (best is None or found[0] > best[0][0]):
            best = (found, name)
    if best is None or best[0][0] < FIT:
        verdict["refused"] = NO_BLOCKS + (f" (best {best[0][0]:.2f})" if best else "")
        return verdict, None
    (fit, index, box), name = best
    verdict.update(solutionFrom=name, fit=round(fit, 3))
    crop = Path(store) / "solutions" / f"{Path(name).stem}_{old['id']}.png"
    kw = {"enums": {(e["number"], e["direction"]): (e.get("clue") or {}).get("enumeration") for e in old["entries"]}} \
        if reader is read_crop else {}
    answers = {k: v for k, v in reader(Path(solutions) / name, index, box, crop, grid, **kw).items() if v}
    if not answers:
        verdict["refused"] = "no answer read off the solution grid"
        return verdict, None
    old = reshape(old) if reshape else old  # the lights the printed solution's own blocks cut (gale_tls_read.reshaped)
    if not fa.fits_lights(old["entries"], answers):
        verdict["refused"] = "the reading does not fit the grid's lights and crossings"
        return verdict, None
    reading = copy.deepcopy(old)
    for e in reading["entries"]:
        e["solution"] = answers.get(fa.entry_id(e))
    new = copy.deepcopy(old)
    held = {fa.entry_id(e): e["solution"] for e in old["entries"] if e.get("solution")}
    if retake and 2 * sum(1 for k, a in answers.items() if held.get(k) and held[k] != a) > len(held):
        # TIE_FIX: most held answers disagree with the grid now chosen, so they are another puzzle's (the Times2's grid taken
        # for the cryptic's): they are cleared and the chosen grid's answers fill the lights. A held file that mostly agrees is
        # merged as ever (keep: a blog's or a hand's answers stand).
        verdict["retaken"] = True
        for e in new["entries"]:
            e["solution"] = None
    # `replace`: a puzzle solved by the unclassified reader (older SOLVED_VERSION) takes the classified reading's answers over its
    # own where they differ (a blog's answers, origin "writeup", stand); merge_answers still leaves a hand-read light (solutions.hand) and a held answer its crossings back.
    replace = verdict.get("retaken") or (replace and (old.get("solutions") or {}).get("origin") == "published")
    changed = fa.merge_answers(new, reading, tool=tool, keep=not replace)
    verdict["read"] = len(answers)
    verdict["filled"] = len(changed)
    return verdict, (new if changed else None)


def solve_unit(rel, store=STORE, solutions=SOLUTIONS, docs=DOCS):
    """Take the solution page's answers into the filed puzzle `rel` ("jumbo:solution:N") names; the
    solved ledger row appended. Returns "read" or "current"."""
    from fetch_puzzle import puzzle_path
    from puzzle_io import read_puzzle_file
    n = int(rel[len(SOLUTION_PREFIX):])
    row = next((r for r in filed_rows(store) if r["number"] == n), None)
    names = candidates(row, solution_files(solutions, docs, store)) if row else []
    last = load_solved(store).get(n) or {}
    retake = n in tie_numbers() and last.get("tieFix", 0) < TIE_FIX
    todo = [x for x in names if x not in (last.get("tried") or ())] if not stale_reading(last) and not retake else names
    if not todo:
        return "current"
    verdict = {"number": n, "version": SOLVED_VERSION, "tieFix": TIE_FIX, "fitFix": FIT_FIX}
    target = puzzle_path(SERIES, n)
    old = read_puzzle_file(target) if target.exists() else None
    if old is None or (old.get("source") or {}).get("acquiredBy") != TOOL:
        verdict.update(tried=names, refused="the puzzle is not held as this tool filed it")
    else:
        # A retaken grid that replaces most held answers is refused by the write gate (check_rewrite): the verdict's "retaken"
        # lists it, to be checked against the print before its answers are withdrawn.
        gale_read.take_solution(verdict, last, todo, lambda: solve_puzzle(
            old, todo, solutions, store, retake=retake, replace=0 < last.get("version", 0) < SOLVED_VERSION), target, old, TOOL)
    append_solved(verdict, store)
    print(json.dumps(verdict))
    return "read"


def links(files, dated):
    """{page name: [numbers]} of the solution pages `files` that `dated` ({number: puzzle date}) puzzles link to."""
    out = {}
    for name, issued, title in files:
        n = title_number(title)
        out[name] = [k for k, d in sorted(dated.items())
                     if (n == k if n is not None else 0 < (issued - d).days <= WINDOW_DAYS)]
    return out


def grid_boxes(img, share=GRID_SHARE):
    """The page's grid-shaped patches of ink, largest first."""
    px = grid_px(img, share)
    boxes = [b for b in gi.page_grids(img) if px[0] <= b[2] - b[0] <= px[1]]
    return sorted(boxes, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]), reverse=True)


def extra_boxes(img, boxes, share=GRID_SHARE):
    """The page's square patches of ink in GRID_SHARE that `boxes` do not hold, largest first."""
    px = grid_px(img, share)
    squares = [b for b in fa.grids_on(img, shaped=gi.square) if px[0] <= b[2] - b[0] <= px[1]
               and not any(abs(b[0] - o[0]) < 20 and abs(b[1] - o[1]) < 20 for o in boxes)]
    return sorted(squares, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]), reverse=True)


def grid_box(img):
    """The page's largest grid-shaped patch of ink, or None."""
    return next(iter(grid_boxes(img)), None)


#: A Jumbo's lattice is 23x23 or 27x27: a 15x15 on the page (the Times' own cryptic) is another puzzle.
JUMBO_SIZES = (23, 27)


def pick_grid(boxes, reader, pads=(6, 0.08), sizes=JUMBO_SIZES, whose="a Jumbo's"):
    """(box, grid, None) of the first of `boxes` (largest first) whose `reader(box, pad)` ((grid, why)) reads a
    lattice of one of `sizes` (a Jumbo's by default; gale_tls_read passes its own, `whose` naming the puzzle in the
    refusal of another size), each tried with every pad (pixels, or a share of the box's width: a box cut short of the
    lattice reads "larger than the frame" until it is widened); else (None, None, why of the first refusal)."""
    first = None
    for box in boxes:
        for pad in pads:
            g, why = reader(box, pad if pad >= 1 else int(pad * (box[2] - box[0])))
            if g and len(g) in sizes:
                return box, g, None
            if first is None:
                first = why if not g else f"the grid on the page is {len(g)}x{len(g)}, not {whose}"
            if g:
                break  # a smaller lattice reads the same at any pad
    return None, None, first


#: The number printed beside the prize text or the banner: "Jumbo 1,033", "Jumbo Crossword 139, The Times"
#: (the words may end a line and the number open the next), "JUMBO CROSSWORD 1.68".
NUMBER_FORMS = (
    ENTRY,
    re.compile(r"\bj[a-z]{1,2}bo\b[^\n]{0,160}\n?[^\n]{0,12}?cross\s?word\s*\(?(\d[\d,.]{0,4})\)?,?\s+The\s+Times", re.IGNORECASE),
    re.compile(r"\bj[a-z]{1,2}bo\s+cross\s?word\s*(?:n[o0]\W{0,3})?\(?(\d[\d,.]{0,4})\)?(?!\d)", re.IGNORECASE),
    # "sent to: Jumbo\n1104, The Times" / "to: Jumbo 1,019, The\nTimes" ("sent" lost or the line broken)
    re.compile(r"\bj[a-z]{1,2}bo\W{0,3}\s*(\d,?\d{2,3})\s*,\s*The\b", re.IGNORECASE),
    re.compile(r"\bj[a-z]{1,2}bo\b[^\n]{0,60}\n[^\n]{0,60}?(?<![\d,.])(\d,?\d{2,3}),\s*The\s+Times", re.IGNORECASE),
    # the address begins with the paper's section: "Jumbo 191, Weekend, The Times", "Bank Holiday Jumbo (303), Weekend"
    # (or its post code, or the "J" of Jumbo lost: "umbo 978, I'he Times")
    re.compile(r"\bj?[a-z]{0,2}umbo\W{0,3}\(?(\d,?\d{2,3})\)?\s*[,;.]\s*(?:Weekend\b|E98\b|I'he\b)", re.IGNORECASE),
    # the "Jumbo" word lost from the line: "sent to: 1,025, The\nTimes, 3 Thomas More Square"
    re.compile(r"(?<![\d,.])(\d,\d{3}|\d{3}),\s*The\s+Times,?\s*\d?\s*(?:Thomas|London|1 Pennington)", re.IGNORECASE),
)


#: A heading naming another puzzle's SOLUTIONS ("Bank Holiday Jumbo Crossword 1,029 solutions", "Solution to
#: Cryptic Jumbo 1,029"): its number is never the page's puzzle's own (1031's page was filed as 1029). The prize
#: text's "send your solution to: Jumbo 1,031" and "... to Jumbo 339, The Times" are addresses, not headings.
SOLUTIONS_HEADING = re.compile(
    r"\bj?[a-z]{0,2}bo(?:[ \t]+cross[ \t]?word)?[ \t]*\(?\d[\d,.]{0,4}\)?[ \t]*solutions?\b"
    r"|\bsolutions?\s+(?:to|of)\s+(?:[\w'’-]+\s+){0,4}?j[a-z]{1,2}bo(?:\s+cross\s?word)?"
    r"\s*\(?\d(?:[\d,.]{0,3}\d)?\)?(?![\d]|[,.]\d|\s*,\s*(?:The|Weekend)\b)", re.IGNORECASE)


def number_in_text(text):
    """The Jumbo number the page's OCR text prints, or None."""
    text = SOLUTIONS_HEADING.sub(" ", text or "")
    for form in NUMBER_FORMS:
        for m in form.finditer(text):
            if figure(m.group(1)):
                return figure(m.group(1))
    return None


#: A dated page counted from must lie within this of the page counted (holidays the count mispredicts add up).
COUNT_SPAN = datetime.timedelta(weeks=14)


def counted_number(day, known):
    """The Jumbo number of the issue of `day` counted from the dated numbers `known` ([(date, number)] read
    off other pages): forward from the nearest one before and back from the nearest one after, over the
    Saturdays and bank holidays between (gale_jumbo.days), taken only when both counts agree."""
    import gale_jumbo
    before = max(((d, n) for d, n in known if d < day), default=None)
    after = min(((d, n) for d, n in known if d > day), default=None)
    if not before or not after or day - before[0] > COUNT_SPAN or after[0] - day > COUNT_SPAN:
        return None
    up = before[1] + len(gale_jumbo.days(before[0], day)) - 1
    down = after[1] - (len(gale_jumbo.days(day, after[0])) - 1)
    return up if up == down and up in NUMBERS and day in gale_jumbo.days(day, day) else None


#: {page's file name: [number printed, the puzzle's own number, how it is known]} of the pages that print another puzzle's
#: number (a header reprinted from the week before), or whose printed number the OCR misses (both numbers then the same). Read before the citation, which repeats the print, on every read.
NUMBER_WRONG_FILE = ROOT / "tools" / "data" / "jumbo_number_wrong.json"
_NUMBER_WRONG = None


def numbers_wrong():
    global _NUMBER_WRONG
    if _NUMBER_WRONG is None:
        _NUMBER_WRONG = json.loads(NUMBER_WRONG_FILE.read_text(encoding="utf-8"))
    return _NUMBER_WRONG


def known_numbers(store=STORE):
    """[(date, number)] of the pages the ledger read a number off (the citation or the prize text), or a page of
    NUMBER_WRONG_FILE gives."""
    got = sorted((datetime.date.fromisoformat(r["date"]), r["number"]) for r in load_ledger(store).values()
                 if r.get("number") and r.get("date") and r.get("numberFrom") in ("citation", "prize text", "looked"))
    return drop_strays(got)


#: A dated number whose offset from the weekly count is this far from its neighbours' is a misread (a digit
#: dropped: "111" for 1111, "101" for 1011), and would poison the counts made from it.
STRAY_OFFSET = 30


def drop_strays(got):
    """`got` ([(date, number)] by date) less the numbers a dropped digit put far off their neighbours' count."""
    off = [n - d.toordinal() // 7 for d, n in got]
    keep = []
    for i, pair in enumerate(got):
        near = sorted(off[max(0, i - 4):i] + off[i + 1:i + 5])
        if not near or abs(off[i] - near[len(near) // 2]) <= STRAY_OFFSET:
            keep.append(pair)
    return keep


def number_of(img, key, cited, words, known=None, name=None):
    """(number, how) of the page file `name`, or (None, None)."""
    import ocr_clues
    if name in numbers_wrong():
        return numbers_wrong()[name][1], "looked"
    if cited and cited[0]:
        return cited[0], "citation"
    n = number_in_text(ocr_clues.lines_of(words))
    # the count from the dated pages either side (a holiday week that disagrees gives none) stands for a garbled
    # title and prize text, and over a misread prize-text digit ("956" for 996); the 1997 holiday specials are numberless
    if known is None:
        known = known_numbers()
    counted = counted_number(cited[1], known) if cited else None
    if counted and counted != n:
        return counted, "dated count"
    return (n, "prize text") if n else (None, None)


CRYPTIC_WORD = re.compile(r"^\W*cryptic\W*$", re.IGNORECASE)
CLUES_WORD = re.compile(r"^\W*clues\W*$", re.IGNORECASE)


#: TITLE_FIX 1: the "Cryptic clues" and "times2 clues" titles are set in a typewriter face the page OCR often garbles
#: ("oryptio clues", "times clues"), so the exact words above are missed and the page's one readable ACROSS / DOWN pair, the
#: Concise's, is cut as the Jumbo's (779, 750: refused as the Concise's with the cryptic lists on the page). A title is told by
#: its own measures: its "clues" word is set larger than the page's lines (`titled`: 0.62 to 1.04 line heights for "clues" in
#: the prose of the 86 pages measured, 1.21 or more for every title), and its word before is alike the Concise's names
#: (concise_alike: a digit, or LINE_ALIKE of the spelling of one) or nearer "cryptic" than any of them (cryptic_alike). The
#: loose titles are looked for only where the exact ones are missing. A page whose clue lists the headings find none of is no
#: longer refused at once: its lists are looked for by shape (layout_retry) and over the whole page (window_retry) first.
TITLE_TALLER = 1.1
TITLE_FIX = 1


def title_due(row):
    """Whether a ledger row is a read TITLE_FIX is due on: a page refused as the Concise's or for no clue lists, read before the
    page's titles were told by their measures (the measured symptom, no page list)."""
    return bool(row and row.get("titleFix", 0) < TITLE_FIX and not row.get("failed")
                and row.get("refused") in (CONCISE_REFUSAL, NO_LISTS))
#: COLUMN_FIX 1: a page refused as the Concise's is read again where the refusal had a cause the page's print does not bear out.
#: (1) A reading made with the Concise's lists blanked off the page (concise_masks) that no longer holds a run of short clues is
#: the cryptic's reading, whole or not: it is kept with its blank lights (the Concise's clues are not in it), where it used to be
#: dropped for the unmasked reading's refusal as the Concise's whenever a light was left blank (530: masked 111 -> 106 agreed
#: clues, 6 blank). (2) A list stands in a column of its own on each side of the grid (text_columns), so a Concise's list set
#: against the grid with no gutter between them (924's times2 list, 29 px from the grid) is told from the cryptic's and blanked.
#: A ledger row refused CONCISE_REFUSAL not stamped columnFix is read again (column_due).
COLUMN_FIX = 1


def column_due(row):
    """Whether a ledger row is a read COLUMN_FIX is due on: a page refused CONCISE_REFUSAL, read before it."""
    return bool(row and row.get("columnFix", 0) < COLUMN_FIX and not row.get("failed") and row.get("refused") == CONCISE_REFUSAL)


CONCISE_NAMES = ("t2", "times2", "concise", "quick")


def concise_alike(text):
    """Whether a title word read as `text` is the Concise's ("times" for "times2", "tumes2", "12"): CONCISE_TITLE, a digit,
    or a spelling alike one of CONCISE_NAMES (LINE_ALIKE, text_alike_line's measure)."""
    import difflib
    letters = re.sub(r"[^a-z0-9]", "", (text or "").lower())
    return bool(letters) and (bool(CONCISE_TITLE.match(text or "")) or any(c.isdigit() for c in letters)
                              or any(difflib.SequenceMatcher(None, letters, n).ratio() >= LINE_ALIKE for n in CONCISE_NAMES))


def cryptic_alike(text):
    """Whether a title word read as `text` is nearer "cryptic" than any of CONCISE_NAMES (by spelling, no bar on how near: "oryptio",
    "ryDtc") and is not the Concise's (concise_alike)."""
    import difflib
    letters = re.sub(r"[^a-z]", "", (text or "").lower())
    near = lambda name: difflib.SequenceMatcher(None, letters, name).ratio()
    return bool(letters) and not concise_alike(text) and near("cryptic") > max(near(n) for n in CONCISE_NAMES)


def titled(words):
    """[(word before, box)] of the "clues" lines of `words` set larger than the page's lines (a title): the word just left of
    each "clues" word on its line (None when there is none) and the line's box (its first word to the "clues")."""
    import gale_listener as gl
    lh = gl.line_height(words)
    out = []
    for c in words:
        if not CLUES_WORD.match(c[4]) or c[3] - c[1] <= TITLE_TALLER * lh:
            continue
        mid = (c[1] + c[3]) / 2
        h = c[3] - c[1]
        before = [o for o in words if abs((o[1] + o[3]) / 2 - mid) < h / 2 and 0 <= c[0] - o[2] < 2 * h and re.search(r"\w", o[4])]
        w = max(before, key=lambda o: o[0]) if before else None
        out.append((w[4] if w else None, (w[0] if w else c[0], c[1], c[2], c[3])))
    return out


def cryptic_titles(words):
    """The boxes of each "Cryptic clues" line on a page's words (a "Cryptic Jumbo" in the prize text has no
    "clues" after it). Some Jumbo pages (2009's) print the Times2 Concise's lists beside the cryptic's, each
    headed "Cryptic clues" or "Concise clues" over its ACROSS heading, at the same height. Where none reads so (TITLE_FIX),
    the large "clues" lines (titled) whose word is nearer "cryptic" than a Concise name (cryptic_alike) are the cryptic's."""
    out = []
    for w in words:
        if not CRYPTIC_WORD.match(w[4]):
            continue
        h = w[3] - w[1]
        mid = (w[1] + w[3]) / 2
        nxt = [o for o in words if CLUES_WORD.match(o[4]) and abs((o[1] + o[3]) / 2 - mid) < h / 2
               and 0 <= o[0] - w[2] < 2 * h]
        if nxt:
            out.append((w[0], w[1], max(o[2] for o in nxt), w[3]))
    if out:
        return out
    return [box for t, box in titled(words) if t and cryptic_alike(t)]


#: A "Cryptic clues" title's ACROSS and DOWN headings stand within this many line heights under it.
HEADS_REACH = 8
#: CRYPTIC_HEADS_FIX 1: a page whose lists were read as the Concise's (refused CONCISE_REFUSAL) though it prints a
#: "Cryptic clues" title is read again with that title's missing ACROSS/DOWN headings supplied (cryptic_heads).
#: Only the pages in CRYPTIC_HEADS_FILE (a committed list nothing writes: the ledger's concise-refused pages with
#: such a title whose reading it mends) are read again.
CRYPTIC_HEADS_FIX = 1
CRYPTIC_HEADS_FILE = ROOT / "tools" / "data" / "jumbo_cryptic_heads.json"
_CRYPTIC_HEADS_NAMES = None


def cryptic_heads_names():
    """The bare GALE_*.pdf names CRYPTIC_HEADS_FIX is due on (CRYPTIC_HEADS_FILE; none when it is missing)."""
    global _CRYPTIC_HEADS_NAMES
    if _CRYPTIC_HEADS_NAMES is None:
        _CRYPTIC_HEADS_NAMES = gi.committed_names(CRYPTIC_HEADS_FILE)
    return _CRYPTIC_HEADS_NAMES


def headless_titles(words, gl, heads_of=None):
    """The "Cryptic clues" titles (cryptic_titles) of `words` with no ACROSS or no DOWN heading
    (gale_listener.times_heads) within HEADS_REACH line heights under them: [(title box, [missing heading])]."""
    lh = gl.line_height(words)
    heads = (heads_of or gl.times_heads)(words, lh)
    out = []
    for title in cryptic_titles(words):
        near = [w for w in heads if title[3] <= w[1] <= title[3] + HEADS_REACH * lh]
        missing = [name for name in ("ACROSS", "DOWN")
                   if not any((gl.times_heading(w[4]) or "") == name for w in near)]
        if missing:
            out.append((title, missing))
    return out


def concise_owned(heads, words, lh):
    """`heads` (gale_listener.times_heads' boxes) without those that head the Concise's lists (PICK_FIX): a heading within
    HEADS_REACH line heights under a printed "T2 / times2 / Concise clues" title, that title being the nearest to its left
    of the page's titles ("Cryptic clues" or a Concise's) that have it in reach. A pair headed so is never the cryptic's."""
    concise = concise_titles(words)
    if not concise:
        return heads
    titles = [(t, True) for t in concise] + [(t, False) for t in cryptic_titles(words)]
    out = []
    for w in heads:
        mine = [(t, theirs) for t, theirs in titles if t[3] <= w[1] <= t[3] + HEADS_REACH * lh and t[0] <= w[0] + lh]
        if mine and max(mine, key=lambda m: m[0][0])[1]:
            continue
        out.append(w)
    return out


#: POSITION_FIX 1: a Times Jumbo page prints the Concise's lists after the cryptic's (beside them at the same height, or under
#: them), each pair under its ACROSS heading. Where the page's titles tell them apart (concise_owned, cryptic_titles) they do; where
#: the grey typewriter titles are lost to the OCR (891's "Cryptic clues" and "times2 clues") both pairs stand untitled and the
#: cut under the title-less fallback took the ACROSS heading "nearest the top", a tie between two at one height that fell to the
#: concise's strip at the right (891 downs 2-5, 928, 949, 871). The page's own layout settles it: of the untitled ACROSS headings
#: the first in reading order (the top one, or at one height the left one) is the cryptic's, and every later one, with the DOWN
#: heading nearest it, heads the Concise's lists (position_owned). A page that prints a "Cryptic clues" title is told by it alone.
#: The pages of POSITION_FILE (a committed list nothing writes: the pages whose cut it changes) without positionFix are due.
POSITION_FIX = 1
POSITION_FILE = ROOT / "tools" / "data" / "jumbo_position_fix.json"
_POSITION_NAMES = None
CONCISE_HEADING = "T2"  # what position_owned leaves of a heading that heads the Concise's lists: no heading word
SAME_HEIGHT = 2  # line heights: two headings this near in height stand side by side


def position_names():
    """The bare GALE_*.pdf names POSITION_FIX is due on (POSITION_FILE; none when it is missing)."""
    global _POSITION_NAMES
    if _POSITION_NAMES is None:
        _POSITION_NAMES = gi.committed_names(POSITION_FILE)
    return _POSITION_NAMES


def position_due(row):
    """Whether a ledger row is a read POSITION_FIX is due on (see POSITION_FILE)."""
    return bool(row and row.get("positionFix", 0) < POSITION_FIX and not row.get("failed") and row.get("file") in position_names())


def position_owned(heads, words, lh, gl):
    """`heads` ((x0, y0, x1, y1, text) boxes of a page's ACROSS / DOWN headings, none yet told by a title) with those that head
    the Concise's lists by position (POSITION_FIX) no longer headings (their text CONCISE_HEADING). A heading that heads a list has clue-numbered lines under it (a word "AROSE"
    in the preamble or another puzzle's "(CROSS" has none and is no list's, left as it is). Of the ACROSS headings that do, the
    first in reading order stands (the top one; at one height, within SAME_HEIGHT line heights, the left one): every other is the
    Concise's, with the DOWN heading each of those pairs with (the nearest under it or right of it) that no standing ACROSS pairs with. A page with a single such ACROSS heading and no DOWN heading left of it is returned as it is."""
    def heads_list(w):
        return gl.numbered_share(words, w[0] - lh, w[0] + 8 * lh, w[3], w[3] + 12 * lh) >= gl.TIMES_NUMBERED

    across = [w for w in heads if gl.times_heading(w[4]) == "ACROSS" and heads_list(w)]
    downs = [w for w in heads if gl.times_heading(w[4]) == "DOWN"]

    def partner(a):
        """The DOWN heading of the list pair `a` heads (gale_listener._times_box's rule): the nearest under it in its column or
        right of it, or in a column right of it at any level."""
        return min((w for w in downs if w[0] >= a[0] - 2 * lh and (w[1] > a[3] or w[0] > a[0] + 3 * lh)),
                   key=lambda w: abs(w[0] - a[0]) + abs(w[1] - a[1]), default=None)

    # A DOWN heading with a list under it, wholly left of every ACROSS heading and the partner of none, is the first pair's, its
    # ACROSS heading lost to the OCR (891's, read as a word of the clue line beside it): the ACROSS headings standing are after it,
    # and the lost one is supplied above the first of the clue numbers that run down to the DOWN heading.
    paired = [partner(a) for a in across]

    def supplied(d):
        """The ACROSS heading lost over the DOWN heading `d`'s column: the list of clue numbers (MASK_LINES at least) running down to
        `d` in its column, the heading just over the first of them; None where no such list stands there."""
        numbers = sorted((w for w in words if d[0] - lh <= w[0] <= d[0] + 3 * lh and w[3] <= d[1] and gl.LINE_NUMBER.match(w[4])),
                         key=lambda w: -w[1])
        top, seen = d[1], 0
        for w in numbers:
            if top - w[3] > BAND_GAP * lh:
                break
            top, seen = w[1], seen + 1
        return (d[0], top - 1.5 * lh, d[2], top - 0.5 * lh, "ACROSS") if seen >= MASK_LINES else None

    orphans = [(d, got) for d in downs if across and heads_list(d) and all(d[2] <= a[0] for a in across)
               and not any(d is q for q in paired) and (got := supplied(d))]

    def before(a, b):
        """Whether the ACROSS heading `a` stands before `b` in the page's reading order."""
        mid = lambda w: (w[1] + w[3]) / 2
        if abs(mid(a) - mid(b)) < SAME_HEIGHT * lh:
            return a[2] <= b[0]
        return mid(a) < mid(b)

    if orphans:
        later = list(across)
    elif len(across) < 2:
        return list(heads)
    else:
        later = [w for w in across if any(o is not w and before(o, w) for o in across)]
    mine = [partner(a) for a in across if a not in later]
    gone = [d for d in (partner(a) for a in later) if d is not None and not any(d is m for m in mine)]
    # The Concise's headings stay on the page as boxes (the cut's right edge stops at a column that holds one) but head no list
    return [(*w[:4], CONCISE_HEADING) if w in later or any(w is d for d in gone) else w for w in heads] + [got for _, got in orphans]


def cryptic_heads(heads_of, gl):
    """gale_listener.times_heads as a wrapper: a "Cryptic clues" title whose headings the OCR lost (set in a
    reversed-out bar, read "es") gets them supplied just under it, at its left edge, so that the cut under that
    title is the cryptic lists' and not the next ACROSS/DOWN pair on the page, the T2 Jumbo's concise lists
    printed further down."""
    def wrapped(words, lh):
        out = concise_owned(list(heads_of(words, lh)), words, lh)
        if not cryptic_titles(words):  # a page's own "Cryptic clues" title tells its lists; the layout does where none reads
            out = position_owned(out, words, lh, gl)
        for title, missing in headless_titles(words, gl, lambda w, h: concise_owned(list(heads_of(w, h)), w, h)):
            for i, name in enumerate(("ACROSS", "DOWN")):
                if name in missing:
                    y = title[3] + lh * (0.5 + i * 1.5)
                    out.append((title[0], y, title[0] + lh, y + lh, name))
        return out
    return wrapped


def with_fallback_title(titles, width):
    """gale_listener.times_titles' boxes, then a title-less one across the page's top: a page whose title
    is set in a graphic (read "Christmas . Jumbo" or not at all) still has its headings. A page with a
    "Cryptic clues" line has those boxes alone: the title-less cut takes the heading pair nearest the top,
    which may be the Concise's beside it."""
    def wrapped(words):
        return cryptic_titles(words) or titles(words) + [(0, 0, width, 0)]
    return wrapped


def widest_cuts(cuts, gl):
    """gale_listener.times_cuts as a wrapper: the cuts under each title in turn (the page's own, then the
    title-less one across its top), the widest-boxed cut's list returned. The 1997-98 Jumbo sets its title
    in the preamble beside and below the clue headings, so the headings below the title are only last
    week's solutions (a small box) while the title-less cut holds the Jumbo's own lists."""
    def wrapped(words):
        shown = gl.times_titles(words)
        best = []
        try:
            for title in shown:
                gl.times_titles = lambda _w, t=title: [t]
                got = cuts(words)
                if got and (not best or area(got[0][0]) > area(best[0][0])):
                    best = got
        finally:
            gl.times_titles = shown_titles
        return best
    shown_titles = gl.times_titles
    return wrapped


#: A cut's right edge is moved out to the next gutter over the cut's whole height by at most this share of its width.
REACH_SHARE = 1.2


def reaching_cuts(cuts, gl, grid=None):
    """gale_listener.times_cuts as a wrapper: each cut's box widened on the right to the first gutter no word
    crosses over the box's whole height. times_cut measures its gutters in a band under the ACROSS heading,
    where the lines are short, so the 1990s lists' long clues ("undisciplined, oremoting (4,5)") run past the
    box's edge and are clipped, their counts lost: the light's count read short ("(5)" for a 9-letter light)
    or no count read at all. The widening is at most REACH_SHARE of the box's width, and none where the edge
    already stands in a gutter."""
    def wrapped(words):
        lh = gl.line_height(words)
        out = []
        if grid:
            # The puzzle's own grid is no list: its words are left out of the cut, and a cut it lies in
            # (1997-01-03's lists stand beside it) has it blanked.
            words = [w for w in words if not (grid[0] <= (w[0] + w[2]) / 2 <= grid[2]
                                              and grid[1] <= (w[1] + w[3]) / 2 <= grid[3])]
        for box, masks in cuts(words):
            gs = gl.gutters(words, box[1], box[3], gl.TIMES_GUTTER * lh)
            right = box[2]
            if not any(a <= right <= b for a, b in gs):
                nxt = next((a for a, _ in gs if a > right), None)
                if nxt is not None and nxt - right <= REACH_SHARE * (right - box[0]):
                    right = int(nxt + lh / 4)
            # The columns on right of it that hold clue lines over the box's whole height (times_cut tests
            # them over a band under the headings, where a column set beside the grid or the preamble has none).
            after = [g for g in gs if g[0] >= right - lh]
            for (_, left), (edge, _) in zip(after, after[1:]):
                if gl.numbered_share(words, left, edge, box[1], box[3]) < gl.TIMES_NUMBERED:
                    break
                right = int(edge + lh / 4)
            if right != box[2]:
                box = (box[0], box[1], right, box[3])
            if grid and box[0] < grid[2] and grid[0] < box[2] and box[1] < grid[3] and grid[1] < box[3]:
                masks = [*masks, tuple(int(v) for v in (grid[0] - 8, grid[1] - 8, grid[2] + 8, grid[3] + 8))]
            out.append((box, masks))
        return out
    return wrapped


#: MASK_FIX 1: the Times prints the Concise's lists (headed "T2 clues", "times2 clues", "Concise clues", or set in a
#: graphic the OCR loses) beside or under the Jumbo's, on the same grid. The readers lay every list of the page's
#: columns on the grid's lights, and the vote keeps whichever reads, so a column of the Concise's short definitions
#: ("Rotating coupling (6)") lands on the cryptic's lights while the whole puzzle's average stays over CONCISE_WORDS.
#: A reading with a run of CONCISE_RUN same-direction clues averaging under CONCISE_RUN_WORDS words (the measure
#: tools/clue_cutoff.py found on the 29 filed Jumbos with the Concise's column: every other file runs 4.5 or more) is read
#: again with the Concise's lists blanked white off the page (concise_masks), kept only where that reading is whole and
#: has no such run; where no list can be told apart (no mask) or the masked reading is still short or incomplete, the
#: page is refused (CONCISE_REFUSAL) instead of filed.
MASK_FIX = 1
CONCISE_RUN, CONCISE_RUN_WORDS = 10, 4.0
CONCISE_TITLE = re.compile(r"^\W*(?:[tl1]2|times\s?[2?]|concise|quick)\W*$", re.IGNORECASE)
#: A list is told apart by this many clue numbers at least.
MASK_LINES = 10
#: A column whose clues average under this share of the page's median column is the Concise's too (the 1997 Concise, 4.7 words, beside cryptic columns of 7.8 and up).
CONCISE_RATIO = 0.65


def concise_run(puzzle):
    """[(number, direction)] of the lights of `puzzle` in a run of CONCISE_RUN clues of one direction (number order,
    "See N" pointers and blanks left out) averaging under CONCISE_RUN_WORDS words, or in a direction holding
    clue_cutoff.CONCISE_SHORT_CLUES plain clues of 3 words or fewer: a column of the Concise's clues."""
    out = set()
    for way in ("across", "down"):
        sized = []
        for e in sorted((e for e in puzzle.get("entries", ()) if e.get("direction") == way), key=lambda e: e["number"]):
            text = ((e.get("clue") or {}).get("text") or "").strip()
            if text and not re.search(r"\bsee\s+\d", text, re.IGNORECASE):
                sized.append(((e["number"], way), len(text.split())))
        for i in range(len(sized) - CONCISE_RUN + 1):
            run = sized[i:i + CONCISE_RUN]
            if sum(n for _, n in run) < CONCISE_RUN_WORDS * CONCISE_RUN:
                out.update(k for k, _ in run)
    import clue_cutoff  # the one rule: a direction holding CONCISE_SHORT_CLUES plain short clues among cryptic ones
    out.update(clue_cutoff.short_plain_lights(puzzle.get("entries", ())))
    return sorted(out)


#: A clue's count is the light's own and is taken off the text; one left on the end of it ("Chairman who works padding upsetting
#: auntie (6)" on the 11-letter 1-across of 675) is the count of a neighbour's line read into it, the sign of columns merged.
COUNT_LEFT = re.compile(r"\(\s*\d+(?:\s*[,\-]\s*\d+)*\s*\)\W*$")
CLASH_LIGHTS = 5


def count_left(puzzle):
    """How many clues of `puzzle` end in a count the filing should have taken off (COUNT_LEFT)."""
    return sum(1 for e in puzzle.get("entries", ()) if COUNT_LEFT.search(((e.get("clue") or {}).get("text") or "").strip()))


#: What is left of a count at the end of a clue whose own is known: "()", "(1u)", "(3,234.6)", never a word ("(anag)").
COUNT_ENDS = re.compile(r"\s*\((?!\s*\d{4}\s*\))(?:\s*|(?=[^()]*\d)[\dSIlOu,.\-\u2013\u2014 ]+)\)\W*$")


def counts_cut(puzzle):
    """Take off, in place, what is left of a count at the end of each clue of `puzzle` whose own count is known (count_left has
    met it by then, the sign of columns merged). A clue of nothing else stays."""
    for e in puzzle.get("entries", ()):
        clue = e.get("clue") or {}
        text = clue.get("text") or ""
        if clue.get("enumeration") and (cut := COUNT_ENDS.sub("", text)):
            clue["text"] = cut


def concise_titles(words):
    """The boxes of each "T2 clues" / "times2 clues" / "Concise clues" line on a page's words (cryptic_titles' shape)."""
    out = []
    for w in words:
        if not CONCISE_TITLE.match(w[4]):
            continue
        h = w[3] - w[1]
        mid = (w[1] + w[3]) / 2
        nxt = [o for o in words if CLUES_WORD.match(o[4]) and abs((o[1] + o[3]) / 2 - mid) < h / 2
               and 0 <= o[0] - w[2] < 2 * h]
        if nxt:
            out.append((w[0], w[1], max(o[2] for o in nxt), w[3]))
    return out or [box for t, box in titled(words) if t and concise_alike(t)]


#: A list restarts where its clue numbers fall to RESTART_TO or under from RESTART_FALL above (down's 1 under across's last).
RESTART_TO, RESTART_FALL = 3, 8
#: A run of clue-number lines has no gap over this many line heights between two of them.
BAND_GAP = 8


def clue_band(starts, lh):
    """(top, bottom) of the longest run of the clue-number lines `starts` (gale_tls_read.line_numbers) with no gap over
    BAND_GAP line heights: the lists' own lines, not a stray numbered line of another puzzle over them."""
    runs = [[starts[0]]]
    for s in starts[1:]:
        if s[0] - runs[-1][-1][1] > BAND_GAP * lh:
            runs.append([])
        runs[-1].append(s)
    run = max(runs, key=len)
    return min(s[0] for s in run), max(s[1] for s in run), len(run)


def list_density(words, box, lh):
    """(words per clue, y of the first clue number) of the clue lines in `box`, or None under MASK_LINES clue numbers.
    Only words between the first and the last numbered line count; clue numbers and counts do not."""
    import gale_tls_read as tr
    ws = [w for w in words if box[0] <= (w[0] + w[2]) / 2 <= box[2] and box[1] <= (w[1] + w[3]) / 2 <= box[3]]
    starts = tr.line_numbers(ws, lh)
    if not starts:
        return None
    top, bottom, n = clue_band(starts, lh)
    if n < MASK_LINES:
        return None
    got = [w for w in ws if w[1] >= top - 2 and w[3] <= bottom + 2 and re.search(r"[A-Za-z]", w[4])
           and not tr.COUNT_WORD.search(w[4]) and not tr.HEAD_WORD.match(w[4])]
    return len(got) / n, top


#: GRID_EDGE_COLUMNS: text_columns finds the columns on each side of the grid alone (see there).
GRID_EDGE_COLUMNS = True


def text_columns(words, grid, box, gl):
    """[box] the text columns inside `box` (a layout column, which may hold several side by side where no gutter showed
    in the band the layout was found in): the gutters no word of the box crosses over its clue numbers' lines, the
    grid's words left out. A list never stands across the grid: where the grid's left or right edge falls inside `box`
    (GRID_EDGE_COLUMNS) the columns are found on each side of the grid alone, so a list set against the grid's edge, with
    no gutter of a line height between them (924's times2 list), is a column of its own."""
    import gale_tls_read as tr
    lh = gl.line_height(words)
    inside = [w for w in words if box[0] <= (w[0] + w[2]) / 2 <= box[2] and box[1] <= (w[1] + w[3]) / 2 <= box[3]
              and not (grid[0] <= (w[0] + w[2]) / 2 <= grid[2] and grid[1] <= (w[1] + w[3]) / 2 <= grid[3])]
    starts = tr.line_numbers(inside, lh)
    if not starts:
        return []
    top, bottom, _ = clue_band(starts, lh)
    edges = sorted(x for x in (grid[0], grid[2]) if box[0] < x < box[2]) if GRID_EDGE_COLUMNS else []
    zones = list(zip([box[0], *edges], [*edges, box[2]]))
    gs = []
    for z0, z1 in zones:
        found = gl.gutters([w for w in inside if z0 <= (w[0] + w[2]) / 2 < z1], top, bottom, gl.TIMES_GUTTER * lh)
        if found:
            # the zone's walls: its own left edge (the margin the gutters' open first run stands for), the gutters between its
            # words, and its open last run
            gs += [(z0, z0), *[(a, b) for a, b in found if a > 0 and b != float("inf")], found[-1]]
    out = []
    for a, b in zip(gs, gs[1:]):
        if b[0] - a[1] <= 4 * lh:
            continue
        mine = [t for t in starts if a[1] - lh <= t[3] <= b[0] + lh]
        # a column holding two lists one under the other (a list's numbers fall back to 1-3 from well above): cut where they restart
        cuts = [mine[i][0] for i in range(1, len(mine)) if mine[i][2] <= RESTART_TO and mine[i - 1][2] >= mine[i][2] + RESTART_FALL]
        ys = [box[1], *[int(c - lh) for c in cuts], box[3]] if cuts else [box[1], box[3]]
        out += [(int(a[1]), ys[i], int(b[0]), ys[i + 1]) for i in range(len(ys) - 1)]
    return out


def under_title(title, words, grid, gl, bottom):
    """The box of the lists standing under a "T2 clues" title: the text column the title opens, and the columns
    right of it that hold clue numbers (gale_listener.TIMES_NUMBERED of their lines) and start no higher than
    the title; from the title down. None where fewer than MASK_LINES clue numbers stand in it."""
    import gale_tls_read as tr
    lh = gl.line_height(words)
    rest = [w for w in words if not (grid[0] <= (w[0] + w[2]) / 2 <= grid[2] and grid[1] <= (w[1] + w[3]) / 2 <= grid[3])]
    gs = gl.gutters(rest, title[3], bottom, gl.TIMES_GUTTER * lh)
    cols = [(a[1], b[0]) for a, b in zip(gs, gs[1:])]
    first = next((i for i, (left, right) in enumerate(cols) if left - lh <= title[0] <= right), None)
    if first is None:
        return None
    last, seen = first, 0
    for i in range(first, len(cols)):
        left, right = cols[i]
        ws = [w for w in rest if left <= (w[0] + w[2]) / 2 <= right and w[1] >= title[3] - 2]
        starts = tr.line_numbers(ws, lh)
        if i > first and (not starts or starts[0][0] < title[1] - 3 * lh
                          or gl.numbered_share(rest, left, right, title[3], bottom) < gl.TIMES_NUMBERED):
            break
        last, seen = i, seen + len(starts)
    if seen < MASK_LINES:
        return None
    return (int(cols[first][0]), int(title[1] - lh / 4), int(cols[last][1] + lh / 4), int(bottom))


def concise_masks(words, grid, gl, bottom):
    """[box] of the page the Concise's lists stand in: under a printed Concise title (concise_titles), and the
    layout columns (gale_tls_read.layout_columns) whose clues average under CONCISE_WORDS words where another column
    of the page averages CONCISE_WORDS or more. None of them touches the grid."""
    import gale_tls_read as tr
    lh = gl.line_height(words)
    masks = [m for t in concise_titles(words) if (m := under_title(t, words, grid, gl, bottom))]
    dens = [(c, list_density(words, c, lh)) for box in tr.layout_columns(words, grid)
            for c in text_columns(words, grid, box, gl)]
    known = [d[0] for _, d in dens if d]
    if len(known) >= 2 and max(known) >= CONCISE_WORDS:
        med = sorted(known)[len(known) // 2]
        masks += [(int(c[0]), int(d[1] - 3 * lh), int(c[2]), int(c[3])) for c, d in dens if d and (d[0] < CONCISE_WORDS or d[0] < CONCISE_RATIO * med)]
    # a mask never covers the grid: one that reaches into it from the right (or left) is cut back to its edge
    out = []
    for m in masks:
        if m[0] < grid[2] and grid[0] < m[2] and m[1] < grid[3] and grid[1] < m[3]:
            if (m[0] + m[2]) / 2 > (grid[0] + grid[2]) / 2 and m[2] - grid[2] > 4 * lh:
                m = (int(grid[2]) + 1, m[1], m[2], m[3])
            elif (m[0] + m[2]) / 2 < (grid[0] + grid[2]) / 2 and grid[0] - m[0] > 4 * lh:
                m = (m[0], m[1], int(grid[0]) - 1, m[3])
            else:
                continue
        out.append(m)
    return out


def concise_cuts(cuts, gl, grid):
    """gale_listener.times_cuts as a wrapper (PICK_FIX): each cut's box with the lists standing under a printed Concise title
    ("T2 / times2 / Concise clues", under_title) blanked, so the page's block holds the cryptic's lists alone however its
    headings fared. Only a title inside the box has its lists blanked."""
    def wrapped(words):
        out = []
        titles = concise_titles(words)
        for box, masks in cuts(words):
            extra = []
            for t in titles:
                if not (box[1] <= t[1] <= box[3] and box[0] - 2 * (t[3] - t[1]) <= t[0] <= box[2]):
                    continue
                m = under_title(t, words, grid, gl, box[3])
                # a "Cryptic clues" title lower down in the Concise's columns heads lists the blanking would take too
                if m and not any(c[1] > t[3] and m[0] <= c[0] <= m[2] for c in cryptic_titles(words)):
                    extra.append(tuple(int(v) for v in m))
            out.append((box, [*masks, *extra]))
        return out
    return wrapped


def masked_page(img, words, masks, gl):
    """(image with `masks` blanked white, its key, the words outside them): the words are seeded into the page-words
    cache under the new image's key, so the readers find the page's words without a second whole-page OCR."""
    import ocr_clues
    from PIL import ImageDraw
    out = img.copy()
    draw = ImageDraw.Draw(out)
    for m in masks:
        draw.rectangle(m, fill="white")
    kept = [w for w in words if not any(m[0] <= (w[0] + w[2]) / 2 <= m[2] and m[1] <= (w[1] + w[3]) / 2 <= m[3] for m in masks)]
    key = gl.image_key(out)
    path = gl.OCR_CACHE / f"{key}.page.{ocr_clues.reader_key('times')}.json"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        gl.write_whole(path, json.dumps(kept))
    return out, key, kept


#: LIST_FIX 1: a Jumbo's clue block (the lists' box, widened over the columns that hold clue numbers) may hold more than the
#: cryptic's two lists: the Times2 Concise's lists, set on the same grid with the same answers and counts, stand in the
#: columns after them, their ACROSS / DOWN headings lost or taken for none, so a direction's lines run on from the cryptic's
#: list into the Concise's (timesjumbo-378's down: the cryptic's 1-64, then the Concise's across 1-70 and down 1-70, laid by
#: number over the cryptic's, "Dusk drink" for 3 down). Counts and answers fit either list, so only the layout tells them
#: apart: each direction's lines are cut into runs where the clue numbers restart (a fall to RESTART_TO or under from RESTART_FALL
#: above, each run holding MASK_LINES clue numbers at least, so one misread number cuts nothing), and a run whose clues average
#: under CONCISE_RATIO of the longest run's words (the measure concise_masks uses between columns) is the Concise's and is
#: left out, at whichever end of the block it stands. A direction of one run, or of runs alike in length, is left as read.
LIST_FIX = 1
CLUE_LINE = re.compile(r"^\W{0,2}(\d{1,2})\W{0,2}\s+(\S.*)$")
COUNT_TOKEN = re.compile(r"\(\s*\d[\d,.\- ]*\)?")


def list_runs(lines):
    """[[line]] of `lines` ((y0, y1, x0, x1, text), one direction's, in reading order) cut where the clue numbers restart
    (see LIST_FIX); a cut leaving a run under MASK_LINES clue numbers is not made."""
    numbers = [int(m.group(1)) for line in lines if (m := CLUE_LINE.match(line[4]))]
    runs, last, seen = [[]], None, 0
    for line in lines:
        m = CLUE_LINE.match(line[4])
        n = int(m.group(1)) if m else None
        if n is not None:
            after = numbers[seen + 1] if seen + 1 < len(numbers) else None
            seen += 1
            # the next clue number is nearer the low one than the list's last (a "1" read for 11 is followed by 12)
            if last is not None and n <= RESTART_TO and last >= n + RESTART_FALL and runs[-1] \
                    and (after is None or n < after < (last + n) / 2):
                runs.append([])
            last = n
        runs[-1].append(line)
    sizes = lambda run: sum(1 for line in run if CLUE_LINE.match(line[4]))
    out = [runs[0]]
    for run in runs[1:]:
        if sizes(run) >= MASK_LINES and sizes(out[-1]) >= MASK_LINES:
            out.append(run)
        else:
            out[-1] = out[-1] + run
    return out


def run_totals(run):
    """(words, clues) of the run `run` of list lines: every word of its lines but the clue numbers and the counts."""
    clues = sum(1 for line in run if CLUE_LINE.match(line[4]))
    words = 0
    for line in run:
        m = CLUE_LINE.match(line[4])
        text = COUNT_TOKEN.sub(" ", m.group(2) if m else line[4])
        words += len(text.split())
    return words, clues


def run_words(run):
    """Words per clue of the run `run` of list lines (run_totals)."""
    words, clues = run_totals(run)
    return words / clues if clues else 0.0


def cryptic_pair(across, down):
    """[across lines, down lines] of the cryptic's set where a block holds several sets of lists (PICK_FIX), or None. A page
    holding the Concise's lists beside the cryptic's reads A1 D1 A2 D2 (or the Concise's first) in one block: page_columns
    ends ACROSS at the first fall of the clue numbers, so `across` is the first run and `down` the rest. The runs are
    paired as they stand (1st with 2nd, 3rd with 4th) and the pair whose clues run longer is the cryptic's: one set against
    the other, whatever headings the OCR kept or lost. None where ACROSS is not one run or the runs do not pair."""
    first = list_runs(across)
    rest = list_runs(down)
    if len(first) != 1 or len(rest) < 3 or len(rest) % 2 == 0:
        return None
    runs = first + rest
    pairs = [(runs[i], runs[i + 1]) for i in range(0, len(runs), 2)]

    def length(pair):
        got = [run_totals(r) for r in pair]
        return sum(w for w, _ in got) / max(1, sum(c for _, c in got))
    best = max(pairs, key=length)
    return [list(best[0]), list(best[1])]


def cryptic_lines(lines):
    """`lines` (one direction's list lines) without the runs of the Concise's clues (see LIST_FIX)."""
    runs = list_runs(lines)
    if len(runs) < 2:
        return lines
    means = [run_words(r) for r in runs]
    return [line for r, mean in zip(runs, means) if mean >= CONCISE_RATIO * max(means) for line in r]


def cryptic_columns(columns):
    """gale_listener.page_columns as a wrapper: its [across lines, down lines] with the Concise's runs left out of each
    direction (cryptic_lines); the lists as found where there is no second run."""
    if getattr(columns, "cryptic", False):
        return columns

    def wrapped(words):
        found = columns(words)
        if not found:
            return found
        if len(found) == 2 and (pair := cryptic_pair(found[0], found[1])):
            return pair
        return [cryptic_lines(lst) for lst in found]
    wrapped.cryptic = True
    wrapped.original = columns
    return wrapped


#: ORIGIN_FIX 1: a clue is laid on a light only if its printed line stands in a list of the cryptic's own set under the light's
#: direction. A column's consecutive ascending clue numbers are one run, a run has one set and one direction (list_runs), and a
#: lone line among another run's goes with that run whatever its count: the Concise's across 26 "(4,4)" laid on the cryptic's
#: 26 down by number and length alone (timesjumbo-798 26d 33d 35d 46d, 822, 875) is the case. The lists the cryptic's set keeps
#: (cryptic_columns) are the members; the lines it left out are the other lists'. Every stage that lays a line by number (the
#: vote, a band read, the VLM, the held merge) is asked: a clue alike a foreign line under its number and no member line under
#: its number and direction is blank (foreign_lights), and a clue with no member line is `unproven`, which the held merge never
#: lets replace a held clue (held_replaced, held_mended). The ledger row's "origin" says where each clue came from: {light:
#: "stage direction run/runs xcolumn"}. A row with a "corrected" write read before it is read again (origin_due).
ORIGIN_FIX = 1
LINE_ALIKE = 0.75
LINE_LEAST = 6
OTHER_LINE_CUT = 28


def line_norm(text):
    """The letters and digits of a list line's words after its clue number, counts left out, lower-cased."""
    m = CLUE_LINE.match(text or "")
    body = COUNT_TOKEN.sub(" ", m.group(2) if m else text or "")
    return re.sub(r"[^a-z0-9]", "", body.lower())


def text_alike_line(text, norm):
    """Whether the clue `text` opens with the list line whose line_norm is `norm` (spelling alike)."""
    import difflib
    if len(norm) < LINE_LEAST:
        return False
    head = re.sub(r"[^a-z0-9]", "", COUNT_TOKEN.sub(" ", text or "").lower())[:len(norm) + 2]
    return difflib.SequenceMatcher(None, head, norm).ratio() >= LINE_ALIKE


def list_membership(blocks, gl):
    """(kept, foreign) of a page's blocks: kept {direction: [(number, line_norm, run, runs, column x)]} for the lines of the
    lists the cryptic's set keeps (gl.page_columns, cryptic_columns' wrapper), foreign {number: [line_norm]} for the lines of
    the lists it left out (the wrapper's `original`) that no kept list holds."""
    kept, foreign = {"across": [], "down": []}, {}
    original = getattr(gl.page_columns, "original", None)
    for bimg, bkey in blocks:
        words = gl.page_words(bimg, bkey)
        chosen = gl.page_columns(words)
        if not chosen or len(chosen) != 2:
            continue
        for way, lines in zip(("across", "down"), chosen):
            runs = list_runs(lines)
            for k, run in enumerate(runs):
                for line in run:
                    m = CLUE_LINE.match(line[4])
                    if m and line_norm(line[4]):
                        kept[way].append((int(m.group(1)), line_norm(line[4]), k + 1, len(runs), int(line[2] // 50 * 50)))
        every = original(words) if original else None
        if not every:
            continue
        have = {line for lines in chosen for line in lines}
        for lines in every:
            for line in lines:
                m = CLUE_LINE.match(line[4])
                if m and line not in have and line_norm(line[4]):
                    foreign.setdefault(int(m.group(1)), []).append(line_norm(line[4]))
    return kept, foreign


def clue_origin(lid, text, kept):
    """"direction run/runs xcolumn" of the member line `text` of light `lid` opens with, else None."""
    number, way = lid.split("-")
    for n, norm, run, runs, x in kept.get(way, ()):
        if n == int(number) and text_alike_line(text, norm):
            return f"{way} {run}/{runs} x{x}"
    return None


def foreign_lights(laid, kept, foreign):
    """({light: why}, {light: origin}, [unproven lights]) of `laid` ({light: (text, count, group)}): a clue alike a line of
    another list under its number and alike no member line under its number and direction is not the light's (ORIGIN_FIX); a
    clue with a member line has its origin; one with neither is unproven."""
    out, origin, unproven = {}, {}, []
    for lid, (text, enum, group) in laid.items():
        if not (text or "").strip():
            continue
        found = clue_origin(lid, text, kept)
        if found:
            origin[lid] = found
        elif any(text_alike_line(text, norm) for norm in foreign.get(int(lid.split("-")[0]), ())):
            out[lid] = "its line stands in another list than the cryptic's " + lid.split("-")[1]
        else:
            unproven.append(lid)
    return out, origin, unproven


def origin_due(row):
    """Whether a ledger row is a "corrected" write (a held file's clues replaced) read before ORIGIN_FIX."""
    return bool(row and row.get("corrected") and row.get("originFix", 0) < ORIGIN_FIX and not row.get("failed"))


#: PAGE_LISTS 1: ORIGIN_FIX asks the lists of the page's block as the word reader's columns find them (list_membership). On a page
#: whose clue numbers print no stop, or whose block was cut by its layout (layout_retry stitches every list of the page, the
#: Concise's too), those columns are often not found: every light comes out "unproven" and was filed all the same (17 of the first
#: 46 whole pages read at ORIGIN_FIX had no proven light at all). So a light whose cryptic clue read badly took the Concise's clue
#: under its number, or its count: 964's 28 32 34 down, 989's 30 down and 23 down's count, 991's 34 down (the Concise's 34 ACROSS), 999's
#: 27 down's count. page_lists reads both puzzles' lists off the whole page's own words by geometry alone (clue numbers standing in a
#: column, each column cut where its numbers restart), with no heading, stop or block; a list averaging under CONCISE_CLUE words a clue
#: beside one of over 1 / CONCISE_RATIO times that is the Concise's. Every laid clue and count is held against it (page_foreign,
#: page_counted): a light is left blank, so the page is not filed, before it takes the Concise's.
PAGE_LISTS = 1
CONCISE_CLUE = 4.7


def page_lists_due(row):
    """Whether a ledger row asked its lights' lists and found none for some (`unproven`), read before PAGE_LISTS."""
    return bool(row and row.get("unproven") and row.get("pageLists", 0) < PAGE_LISTS
                and not row.get("refused") and not row.get("failed"))


#: A clue and a printed line are one at this likeness of their letters (measured on 964 971 989 991 999 1011).
PAGE_ALIKE = 0.75
#: A column or a list holds this many clue numbers at least; a shorter one is never taken for the Concise's.
COLUMN_LEAST = 5
FOREIGN_WHY = "the page prints its clue in the Concise's list, not the cryptic's"
_NUMBER = re.compile(r"^[^\w£$€(]{0,2}(\d{1,2})[.,]?$")
_GLUED = re.compile(r"^[^\w£$€(]{0,2}(\d{1,2})[.,]?([A-Z\"'(\u2018\u201c][A-Za-z\"'\u2019\u2018\u201c].*)$")
_WORDS = re.compile(r"[A-Za-z]{2}|^[AIO]$|^[\"'(\u2018\u201c]|\u2014|^\d")
#: The entry form's labels, which stand nearer a column than other matter beside it (1034's 43 down "snakes did, being   Address").
_FORM = re.compile(r"^(?:Name|Address|Postcode|Phone)\W*$")
_HEADING = re.compile(r"^\W*(?:across|down|acr|dow)", re.IGNORECASE)
#: A line that is an across heading and nothing else (capitalised: a clue's wrapped "across" is not): it opens another
#: puzzle's lists. 1013's 1 and 2 down stand over the times2's "Across", too few for its 1 to read as numbers restarting,
#: and ran on into that list, the Concise's.
_ACROSS_HEAD = re.compile(r"\W*(?:Across|ACROSS)\W*")
_COUNT_END = re.compile(r"\(\s*(\d{1,2}(?:\s*[,.\-\u2013\u2014]\s*\d{1,2})*)\s*\)?\W{0,2}$")


def _mid(w):
    return (w[1] + w[3]) / 2


def _number_words(words, lh):
    """(words with a number glued to its clue's first word parted, [(x0, x1, y0, y1, number)] of the numbers that open a line's text)."""
    split = []
    for w in words:
        m = None if _NUMBER.match(w[4]) else _GLUED.match(w[4])
        if m:
            cut = int(w[0] + (w[2] - w[0]) * len(m.group(1)) / len(w[4]))
            split += [(w[0], w[1], cut, w[3], m.group(1)), (cut + 1, w[1], w[2], w[3], m.group(2))]
        else:
            split.append(tuple(w[:5]))
    split.sort(key=_mid)
    mids = [_mid(w) for w in split]
    out = []
    for w in split:
        m = _NUMBER.match(w[4])
        if not m:
            continue
        near = split[bisect.bisect_left(mids, _mid(w) - lh / 2):bisect.bisect_right(mids, _mid(w) + lh / 2)]
        right = [o for o in near if o is not w and -lh * 0.2 <= o[0] - w[2] < 2 * lh]
        if right and _WORDS.search(min(right)[4]) and not any(o is not w and -lh * 0.2 <= w[0] - o[2] < lh for o in near):
            out.append((w[0], w[2], w[1], w[3], int(m.group(1))))
    return split, out


def _clue_of(number, text):
    """(number, words, printed count or None) of a list's clue."""
    m = _COUNT_END.search(text)
    if not m:
        return number, text.strip(), None
    return number, text[:m.start()].strip(), re.sub(r"[\u2013\u2014]", "-", fa.ocr_clues.shape(m.group(1)))


def page_lists(words, lh):
    """(cryptic, concise) of a page's words: each a list of lists of (number, words, count or None), one per text column and run of
    rising clue numbers (PAGE_LISTS). `concise` is empty where no list reads as the Concise's."""
    words, starts = _number_words(words, lh)
    columns = []
    for s in sorted(starts, key=lambda s: s[1]):  # the numbers are set to one right edge
        if columns and s[1] - columns[-1][-1][1] < 0.6 * lh:
            columns[-1].append(s)
        else:
            columns.append([s])
    columns = [c for c in columns if len(c) >= COLUMN_LEAST]
    spans = [(min(s[0] for s in c), min(s[2] for s in c), max(s[3] for s in c) + 4 * lh) for c in columns]
    found = []
    for c, (x0, top, bottom) in zip(columns, spans):
        x1 = min((o[0] for o in spans if o[0] > x0 + 4 * lh and o[1] < bottom and o[2] > top), default=x0 + 24 * lh)
        lines = []
        for w in words:  # in the order of their heights
            if x0 - 0.6 * lh <= w[0] and (w[0] + w[2]) / 2 < x1 and top - lh / 2 <= _mid(w) <= bottom:
                if lines and _mid(w) - lines[-1][0] < lh / 2:
                    lines[-1][1].append(w)
                else:
                    lines.append((_mid(w), [w]))
        run, clue, at = [], None, 0
        for mid, line in lines:
            line.sort()
            if line[0][0] - x0 > 6 * lh:
                continue  # matter beside the column, standing between two of its lines
            kept = [line[0]]
            for w in line[1:]:
                if w[0] - kept[-1][2] > (lh if _FORM.match(w[4]) else 2.5 * lh):
                    break  # matter printed beside the column
                kept.append(w)
            start = next((s for s in c if abs((s[2] + s[3]) / 2 - mid) < lh / 2 and abs(s[0] - kept[0][0]) < 0.6 * lh), None)
            heading = _HEADING.match(kept[0][4]) and len(kept) <= 2
            if clue and (start or heading or mid - at >= 1.9 * lh or _COUNT_END.search(clue[1])):
                run.append(_clue_of(*clue))
                clue = None
            if run and _ACROSS_HEAD.fullmatch(" ".join(w[4] for w in kept)):
                found.append(run)
                run = []
            if start and not heading:
                # a fall from two numbers is a new list wherever it opens: 974's across 53-56 stand over the Concise's, its 1 unread
                if run and ((start[4] <= RESTART_TO + 2 and run[-1][0] >= start[4] + RESTART_FALL)
                            or min(n for n, _, _ in run[-2:]) >= start[4] + 2 * RESTART_FALL):
                    found.append(run)
                    run = []
                clue, at = [start[4], " ".join(w[4] for w in kept[1:])], mid
            elif clue:
                clue[1] += " " + " ".join(w[4] for w in kept)
                at = mid
        if clue:
            run.append(_clue_of(*clue))
        if run:
            found.append(run)

    def length(run):
        return sum(len(text.split()) for _, text, _ in run) / len(run)
    longest = max((length(r) for r in found if len(r) >= COLUMN_LEAST), default=0)
    short = [r for r in found if len(r) >= COLUMN_LEAST and length(r) < min(CONCISE_CLUE, CONCISE_RATIO * longest)]
    return [r for r in found if not any(r is s for s in short)], short


def _letters(text):
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def page_match(number, text, lists):
    """(likeness, words, count) of the clue under `number` in `lists` (page_lists' cryptic or concise) most like `text`."""
    import difflib
    mine = _letters(text)
    out = (0.0, None, None)
    for run in lists:
        for n, words, count in run:
            theirs = _letters(words)
            if n == number and mine and theirs:
                near = difflib.SequenceMatcher(None, mine, theirs, autojunk=False).ratio()
                if near > out[0]:
                    out = (near, words, count)
    return out


def concise_line(number, text, lists):
    """Whether the clue `text` under `number` is the Concise's: alike a clue of the page's Concise lists (either direction: 991's 34 down
    held its 34 across) and less alike any of the cryptic's under that number."""
    cryptic, concise = lists
    theirs = page_match(number, text, concise)[0]
    return theirs >= PAGE_ALIKE and theirs > page_match(number, text, cryptic)[0]


def page_foreign(laid, lists):
    """{light: why} of the lights of `laid` ({light: (text, count, group)}) laid with a clue of the page's Concise lists."""
    return {lid: FOREIGN_WHY for lid, (text, _, _) in laid.items()
            if (text or "").strip() and concise_line(int(lid.split("-")[0]), text, lists)}


def page_worded(laid, lengths, lists):
    """(laid, {light: text was}): a clue whose dash is given twice has it once; one the page's cryptic list prints whole under the
    light's number (its letters the clue's, its count filling the light) takes the dash it lacks ("Dress part of it is in church"), or
    the words lost off its end ("Present's turned" for "Present's turned down (3,2)"), none of them suspect."""
    import clue_text
    laid, changed = dict(laid), {}
    for lid, (text, enum, group) in laid.items():
        if not (text or "").strip():
            continue
        now = dashes.once(text).strip()
        near, printed, count = page_match(int(lid.split("-")[0]), now, lists[0])
        mine, theirs = _letters(now), _letters(printed)
        if near >= 0.5 and mine != theirs and theirs.startswith(mine) and len(group or ()) < 2 and not re.search(r"[?!]\W*$", now) \
                and count and clue_text.count_total(count) == lengths.get(lid):
            words = printed.split()
            head = next((k for k in range(len(words)) if _letters(" ".join(words[:k])) == mine), None)
            tail = " ".join(words[head:]) if head else ""
            whole = f"{now} {tail}"
            if re.search(r"[A-Za-z]{2}", tail) and not re.search(r"[\d(]", tail) and not fa.ocr_clues.suspect(whole):
                now = whole
        elif mine == theirs and dashes.bare(now) == dashes.bare(printed) and printed.count("—") > now.count("—"):
            now = dashes.spaced(printed).strip()
        if now != text:
            laid[lid] = (now, enum, group)
            changed[lid] = text
    return laid, changed


def page_counted(laid, lengths, lists):
    """(laid, {light: (count was, count now)}, [light]): a clue the page's cryptic list prints under the light's number takes that line's count
    where its own is lost or only the grid's, is the Concise's clue's of the same number, or parts the light otherwise. The
    lights listed hold a parted count the Concise's clue prints too, their own line's unread: left as laid (both lists print "5,6" for
    one light now and then: 1111's 12 down, 1067's 56 across) and named in the ledger row. A linked light is left."""
    import clue_text
    cryptic, concise = lists
    laid, changed, shared = dict(laid), {}, []
    for lid, (text, enum, group) in laid.items():
        number, cells = int(lid.split("-")[0]), lengths.get(lid)
        if not cells or not (text or "").strip() or len(group or ()) > 1:
            continue
        near, _, printed = page_match(number, text, cryptic)
        if near < PAGE_ALIKE or not printed or clue_text.count_total(printed) != cells:
            printed = None
        theirs = bool(enum) and not str(enum).isdigit() and str(enum) in {c for run in concise for n, _, c in run if n == number}
        lost = not enum or isinstance(enum, fa.ocr_clues.GridCount)
        # two parted counts of other pieces ("9,6" laid, "7-8" printed), or a bare one of a parted: the line's own is the clue's; a
        # line that lost its breaks, or reads another mark between the same pieces, says nothing against the laid one
        pieces = re.findall(r"\d+", printed or "")
        other = len(pieces) > 1 and pieces != re.findall(r"\d+", str(enum or ""))
        if printed and (lost or theirs or other) and str(enum or "") != printed:
            laid[lid] = (text, printed, group)
            changed[lid] = (str(enum) if enum else None, printed)
        elif theirs and not printed:
            shared.append(lid)
    return laid, changed, shared


#: A Jumbo's clue set averaging fewer words than this is the Concise's beside it ("Water-living (7)"): the
#: filed cryptic Jumbos average 6.3 to 9+, the four Concise sets read 3.0 to 3.5.
CONCISE_WORDS = 4.5
CONCISE_REFUSAL = "the clues read are a concise crossword's (short one-phrase definitions), not the Jumbo's"


def concise_set(puzzle, least=fa.QUICK_CLUES):
    """Whether `puzzle`'s clues are a Quick/Concise set: file_archive_org_puzzles.quick_set's test (clues short
    plain definitions) with CONCISE_WORDS, the Jumbo's own bar."""
    texts = [t for e in puzzle.get("entries", ()) if (t := (e.get("clue") or {}).get("text") or "").strip()]
    return len(texts) >= least and sum(len(t.split()) for t in texts) < CONCISE_WORDS * len(texts)


def area(box):
    return max(0, box[2] - box[0]) * max(0, box[3] - box[1])


#: The VLM is asked for a page's columns when this many lights or fewer are blank (more is a page whose lists are lost).
VLM_BLANKS = 16
#: A number opening a line within this of a blank light's puts its column among those asked.
NEAR_NUMBER = 3
#: The blank-light reason fa.vlm_laid lays a VLM clue on.
UNLAID = "no reading laid a clue on it"


#: A Jumbo clue line opens on its number with no stop ("20 Temporary quarters"): its words follow.
NUMBER_LINE = re.compile(r"^\W{0,2}(\d{1,2})\W{0,2}$")


def numbers_of(located):
    """[word] of the clue numbers in `located` (page words): a figure of one or two digits with a word of letters
    on its line just to its right."""
    out = []
    for w in located:
        if not NUMBER_LINE.match(w[4] or ""):
            continue
        mid = (w[1] + w[3]) / 2
        if any(o is not w and 0 <= o[0] - w[2] <= 60 and o[1] <= mid <= o[3] and re.search(r"[A-Za-z]{2}", o[4])
               for o in located):
            out.append(w)
    return out


def number_lefts(located, step=40, least=3):
    """The left edges of the clue columns: where lines opening on a number line up (gale_listener.column_lefts
    wants a stop after the number, which a Jumbo's lists do not print)."""
    return [min(r) - 15 for r in gale_read.lined_up((w[0] for w in numbers_of(located)), step, least)]


def vlm_strips(blocks, numbers, gl, lefts_of=None):
    """[(image, box)] of the clue columns of `blocks` ((image, key)) holding a line that opens on a number
    within NEAR_NUMBER of one of `numbers` (the blank lights'): the columns cut at gale_listener.column_lefts."""
    out, seen = [], set()
    for bimg, bkey in blocks:
        located = gl.figures(gl.page_words(bimg, bkey))
        lefts = (lefts_of or (lambda loc, width: number_lefts(loc)))(located, bimg.width)
        if not lefts:
            continue
        edges = lefts + [bimg.width]
        for i, x0 in enumerate(lefts):
            x1 = edges[i + 1]
            for w in numbers_of(located):
                m = NUMBER_LINE.match(w[4])
                if x0 <= w[0] < x1 and any(abs(int(m.group(1)) - n) <= NEAR_NUMBER for n in numbers):
                    box = (max(0, int(x0)), 0, min(bimg.width, int(x1)), bimg.height)
                    if (bkey, box) not in seen:  # VLM_PICK_FIX: two blocks cutting the page alike hold one column once
                        seen.add((bkey, box))
                        out.append((bimg, box))
                    break
    return out


def vlm_mended(blocks, laid, blank, lengths, gl, reader=None, voted=None, printed=None, lefts_of=None, cap=None, strip_ocr=False,
               lists=None):
    """(laid, blank) with each blank light the VLM's reading of the clue columns holding it lays
    (fa.vlm_laid: the one clue under its number whose count fills the light, its words spelt in
    the page's own readings). The VLM is asked the columns holding a blank light only, and only
    when VLM_BLANKS lights or fewer are blank. `reader` (img, box) -> text stands in for the VLM. `strip_ocr`: the
    OCR reads each strip the VLM was shown, enlarged as it saw it, and its words join the page's own readings the
    VLM's clue must be spelt in (a second OCR reader of the column: the page-sized reading drops whole runs of lines
    that the enlarged column gives back; the VLM is still never laid without an OCR reading of its words). `lists`: vlm_laid's."""
    # A laid clue ocr_clues refuses (a stray letter, a digit in a word) is asked after too: the VLM may spell it.
    weak = {lid for lid, (text, enum, group) in laid.items() if text and lid in lengths and (
        fa.ocr_clues.suspect(text) or fa.ocr_clues.fault(text, enum, sum(lengths.get(i, 0) for i in group or [lid])))}
    if not (blank or weak) or len(blank) > (VLM_BLANKS if cap is None else cap):
        return laid, blank, 0
    if reader is None:
        if not (fa.vlm.wanted()):
            return laid, blank, 0
        def reader(im, box):
            return fa.vlm.read(fa.vlm.crop(im, box))
    strips = vlm_strips(blocks, sorted({int(k.split("-")[0]) for k in [*blank, *weak]}), gl, lefts_of)
    if not strips:
        return laid, blank, 0
    parts = []
    try:
        for im, box in strips:
            parts.append(reader(im, box))
    except RuntimeError:
        return laid, blank, len(parts)  # the VLM gone or spooled: the page is read as without it
    texts = {"vlm": "\n".join(p for p in parts if p)}
    for bimg, bkey in blocks:
        located = gl.figures(gl.page_words(bimg, bkey))
        texts[f"page{len(texts)}"] = " ".join(w[4] for w in located)
    if strip_ocr:
        for k, (im, box) in enumerate(strips):
            seen = fa.vlm.crop(im, box)
            texts[f"strip{k}"] = " ".join(w[4] for w in gl.figures(gl.page_words(seen, gl.image_key(seen))))
    got, left = vlm_laid(texts, laid, blank, lengths, voted or {}, lists)
    got = vlm_spelt(texts, got, weak - set(blank), lengths)
    got = vlm_seconded(parts, got, lengths, gl.page_lays(blocks, lengths))
    if printed is not None:
        printed.update(vlm_printed(texts, got, lengths))
    return got, left, len(strips)


def vlm_said(parts, lid, lengths):
    """[(words, count)] the VLM's replies `parts` print under light `lid`'s number, in its list (fa.numbered_blocks,
    reply by reply: each column's reply has its own headings)."""
    number, way = lid.split("-")
    other = f"{number}-{'down' if way == 'across' else 'across'}"
    out = []
    for part in parts:
        out += fa.numbered_blocks(part, int(number), way, lengths.get(other) == lengths.get(lid))
    return [(fa.ocr_clues.trimmed(fa.ocr_clues.clean(words), lid), count) for words, count in out]


def vlm_seconded(parts, laid, lengths, lays):
    """`laid` with each clue's words, marks and count settled between the VLM's reading of its column (`parts`, one reply
    each) and the readers' own clues (`lays`, gale_listener.page_lays): ocr_clues.seconded, seconded_count. The vote is
    of the OCR readers alone, who share the column's scan and their slips on it (a dash or a "!" none keeps); the VLM's
    reading was asked for and only filled blank lights. A clue is settled only where the VLM prints one reading alike
    it under its number on the light's count. A head linked to a tail the VLM and a reader each print as its own clue on
    its own count is no link (a number misread as "9. 10."): each light takes its clue."""
    import archive_org_listener as al
    laid = dict(laid)

    def readers(lid):
        out = []
        for _, lay in lays:
            text, enum, _ = lay.get(lid) or ("", None, None)
            cut, own = fa.enumeration.split(text or "")
            if cut:
                out.append((fa.ocr_clues.clean(cut), enum or own))
        return out

    for lid, (text, enum, group) in list(laid.items()):
        if len(group or ()) < 2 or lid != group[0]:
            continue
        apart = {}
        for light in group:
            seen = {al.clue_letters(t) for t, _ in readers(light)}
            found = {al.clue_letters(words): (words, fa.ocr_clues.shape(count))
                     for words, count in vlm_said(parts, light, lengths) if fa.ftp.count(count) == lengths.get(light)}
            agreed = [clue for letters, clue in found.items() if letters in seen]
            if len(agreed) == 1:
                apart[light] = (*agreed[0], None)
        if len(apart) == len(group) and len({al.clue_letters(t) for t, _, _ in apart.values()}) == len(group):
            laid.update(apart)
    for lid, (text, enum, group) in list(laid.items()):
        if not text or lid not in lengths or re.match(r"(?i)see\b", text):
            continue
        cells = sum(lengths.get(i, 0) for i in group or [lid])
        # A count still in the text goes first, as the count where the laid one does not fill the light (fa.text_counted):
        # the readers' clues have theirs split off, so the vote would take it out as words they lack and leave the lost one.
        text, enum = fa.text_counted(text, enum, cells)
        # two replies that print it alike but for how a dash or quote is set are one reading (a strip asked twice)
        found = {dashes.normal(quotes.straight(words)): (words, count) for words, count in vlm_said(parts, lid, lengths)
                 if fa.ftp.count(count) == cells and fa.ocr_clues.similar(words.lower(), text.lower()) >= ALIKE}
        if len(found) != 1:
            continue
        (words, count), = found.values()
        seen = readers(lid)
        laid[lid] = (fa.ocr_clues.seconded(text, words, [t for t, _ in seen]),
                     fa.ocr_clues.seconded_count(enum, count, [e for _, e in seen]), group)
    return laid


#: LABEL_TORN: the print's count of words ("(7, two words)", clue_text.WORDS_COUNT) with a bracket or its figure lost,
#: left closing the clue ("... money two words)", "... creature 7, two words)", "... marshy land (7, two words").
_COUNT = r"\d{1,2}(?:\s*[,\-]\s*\d{1,2})*"
_COUNT_WORDS = r"(?:two|three|four|five)\s+words"
LABEL_TORN = re.compile(rf"(?:\(\s*(?:(?P<open>{_COUNT})\s*[,.]\s*)?{_COUNT_WORDS}"
                        rf"|(?<![(\w,\-])(?:(?P<shut>{_COUNT})\s*[,.]\s*)?{_COUNT_WORDS}\s*\))\s*$", re.IGNORECASE)


def runs_cut(laid):
    """`laid` with each light the write gate would refuse for another light's clue (interleaved.interleaved_clues)
    cut before that clue, where the gate's fault is that the two run together: ocr_clues.run_on finds the other
    laid clue printed after a stop (its number and this one's count lost in the scan: timesjumbo-321's 34 across
    ran on into 37 across, "... to interest astronomers, Not following the pop charts?"). A light the gate passes
    is never touched, and a cut that leaves it still refused is not made."""
    import interleaved
    import ocr_clues
    texts = {lid: t or "" for lid, (t, _, _) in laid.items()}
    out = dict(laid)
    for lid in interleaved.interleaved_clues(texts):
        _, enum, group = laid[lid]
        cut = ocr_clues.run_on(texts[lid], lid, laid)
        if cut == texts[lid]:
            continue
        # the print opens a clue on a capital (or a quote, a figure), and a cut ending on figures is a garbled count
        if texts[lid][len(cut):].lstrip()[:1].islower() or cut.rstrip(",; ")[-1:].isdigit():
            continue
        cut = cut.rstrip(",; ")
        if lid not in interleaved.interleaved_clues({**texts, lid: cut}):
            out[lid], texts[lid] = (cut, enum, group), cut
    return out


#: PROVED_FIX 1: due again, the pages in tools/data/gale_proved_whole.json, each proved on its cached readings to
#: read whole and pass the gate's clue checks now. Among them pages read whole whose write the gate refused
#: (refusedWrite): such a row was done for good, so no later fix of the readers ever reached it.
PROVED_FIX = 1
PROVED_FILE = Path(__file__).resolve().parent / "data" / "gale_proved_whole.json"
_PROVED_NAMES = None


def proved_due(row):
    """Whether a ledger row is of a page of the PROVED_FIX list read before it."""
    global _PROVED_NAMES
    if _PROVED_NAMES is None:
        _PROVED_NAMES = gi.committed_names(PROVED_FILE)
    return bool(row) and not row.get("failed") and row.get("provedFix", 0) < PROVED_FIX and row.get("file") in _PROVED_NAMES


def labels_cut(laid):
    """`laid` ({light: (text, count, group)}) with a torn count of words (LABEL_TORN) cut off each clue that pairs no
    bracket, its figures the count where the clue was laid none."""
    out = dict(laid)
    for lid, (text, enum, group) in laid.items():
        m = LABEL_TORN.search(text or "")
        if m and fa.ocr_clues.unpaired(text) is not None and (head := text[:m.start()].rstrip()):
            out[lid] = (head, enum or m.group("open") or m.group("shut"), group)
    return out


#: A ledger row read before the VLM's agreement kept a word the lexicon lacks (a rare word both the page and the
#: VLM spell alike: "Lias", "uprose") is read again once when the VLM had been asked its columns.
PRINTED_FIX = 1


def vlm_printed(texts, laid, lengths):
    """{light: [token]} (the clue's `asPrinted`) of each laid clue ocr_clues.suspect refuses whose word the VLM's
    reply spells letter for letter too (ocr_clues.printed_alike: two readings hold it): the clue the VLM reads
    under the light's number whose count fills the light and which is the page's own but for spelling (ALIKE)."""
    clues = fa.vlm_clues(texts.get("vlm") or "")
    out = {}
    for lid, (text, enum, group) in laid.items():
        if not text or lid not in lengths or not fa.ocr_clues.suspect(text):
            continue
        number, way = lid.split("-")
        cells = sum(lengths.get(i, 0) for i in group or [lid])
        rival = any(o != lid and o.split("-")[0] == number and lengths.get(o) == lengths.get(lid) for o in lengths)
        found = []
        for k, (m, words, count) in enumerate(clues):
            if str(m) != number or (rival and vlm_direction(clues, k, number, lengths) != way):
                continue
            words = fa.ocr_clues.trimmed(fa.ocr_clues.clean(words), lid)
            if fa.ocr_clues.similar(words.lower(), text.lower()) >= ALIKE and fa.ftp.count(count) == cells:
                found.append(words)
        if len(found) != 1:
            continue
        # A word the lexicon lacks (a rare word it reads as a name: "Lias", one letter off "bias") that the
        # VLM, the reader independent of the OCR, spells letter for letter as the vote does is the print's:
        # printed_alike's one-letter test guards against OCR readers sharing a slip, which the VLM does not.
        mine = " ".join(found[0].lower().split())
        tokens = []
        for raw, why in fa.ocr_clues.suspect(text):
            word = raw.strip(fa.ocr_clues.EDGE).lower()
            if len(word) >= fa.ocr_clues.EVERY_SHORTEST and why in ("not a word", *fa.ocr_clues.NAME_WHYS) \
                    and re.search(r"(?<![a-z])" + re.escape(word) + r"(?![a-z-])", mine) \
                    and not re.search(r"[a-z]-\s*" + re.escape(word), mine):
                tokens.append(raw)
        if tokens:
            out[lid] = sorted(set(tokens))
    return out


def vlm_spelt(texts, laid, weak, lengths):
    """`laid` with each clue of `weak` (laid, but with a word ocr_clues refuses) put as the VLM's reply spells it
    when that clue is the page's own but for its spelling (ALIKE) and the only one under the light's number
    (told apart from its rival by vlm_direction) that is itself unrefused, its count the light's."""
    clues = fa.vlm_clues(texts.get("vlm") or "")
    laid = dict(laid)
    for lid in sorted(weak):
        text, enum, group = laid[lid]
        number, way = lid.split("-")
        cells = sum(lengths.get(i, 0) for i in group or [lid])
        rival = any(o != lid and o.split("-")[0] == number and lengths.get(o) == lengths.get(lid) for o in lengths)
        found = []
        for k, (m, words, count) in enumerate(clues):
            if str(m) != number or (rival and vlm_direction(clues, k, number, lengths) != way):
                continue
            words = fa.ocr_clues.trimmed(fa.ocr_clues.clean(words), lid)
            if fa.ocr_clues.similar(words.lower(), text.lower()) >= ALIKE and fa.ftp.count(count) == cells \
                    and not fa.ocr_clues.unfit(words, fa.ocr_clues.shape(count), cells):
                found.append((words, fa.ocr_clues.shape(count)))
        if len(found) == 1:
            laid[lid] = (found[0][0], found[0][1], group)
    return laid


#: A VLM clue's words and the page's own for the same light are the one clue at this similarity or more.
ALIKE = 0.85


def vlm_direction(clues, k, number, lengths):
    """"across" or "down": the list the VLM clue `k` ((number, words, count) in `clues`' order) stands in, from its
    neighbours in the reply (the clue before it numbered the same-direction light just under it, or the one after the
    light just over it); None when both lists fit or neither."""
    n, fits = int(number), []
    for way in ("across", "down"):
        if f"{number}-{way}" not in lengths:
            continue
        same = sorted(int(o.split("-")[0]) for o in lengths if o.endswith("-" + way))
        below, above = [x for x in same if x < n], [x for x in same if x > n]
        if (k > 0 and below and clues[k - 1][0] == below[-1]) or (
                k + 1 < len(clues) and above and clues[k + 1][0] == above[0]):
            fits.append(way)
    return fits[0] if len(fits) == 1 else None


#: VLM_PICK_FIX 1 (12-15: 18 Jumbo pages 1999-2013 left 1-3 lights of ~60 blank with the VLM asked; in 17 cached replays the
#: VLM's reply held the clue of 19 of the 28 blank lights, and vlm_laid refused it because it takes a clue only when it is
#: the one under the light's number whose count fills the light, and the reply held two. (1) The page prints the Times2
#: Concise's lists on the same grid, so its clue for the light has the same number and count (13 lights, 7 pages: 814's 44
#: across "Kill second figure in plane - I escaped" and "Electronic version of a document (4,4)"; 949's 4 down "Deer the
#: Spanish king shot for a start" and "Hurry; marsh plant"). The Concise's is told by the measure concise_run files Jumbos by
#: (CONCISE_RUN clues in a row averaging under CONCISE_RUN_WORDS words), here over the reply's own order. (2) vlm_strips asked
#: the same column of two blocks that cut the page alike, so the reply held each clue twice (6 lights, 4 pages: 994's 2 and 6
#: down): copies alike (ALIKE) are one clue. Replayed from cached words and replies, 8 pages complete (814 936 949 964 971
#: 989 994 1019) and none reads worse. Rows read before are due again (vlm_pick_due): the VLM asked its columns, the lists
#: found, and a light still blank for a reason a VLM clue lays on.
VLM_PICK_FIX = 1


def vlm_concise(clues, run=CONCISE_RUN, words=CONCISE_RUN_WORDS):
    """{index} of the clues of the VLM's reply (`clues`: (number, words, count) in its order) that stand in the Concise's
    lists: every clue of a window of `run` clues in a row averaging under `words` words (concise_run's measure), less
    the clues at either end of a stretch of such windows longer than `words` words, which a window took in beside the
    Concise's own (the cryptic's last clue, sitting next to the Concise's first)."""
    sizes = [len(w.split()) for _, w, _ in clues]
    marked = set()
    for i in range(len(clues) - run + 1):
        if sum(sizes[i:i + run]) < words * run:
            marked.update(range(i, i + run))
    out = set()
    for k in sorted(marked):
        if k - 1 not in marked:
            stretch = [k]
            while stretch[-1] + 1 in marked:
                stretch.append(stretch[-1] + 1)
            while stretch and sizes[stretch[0]] > words:
                stretch.pop(0)
            while stretch and sizes[stretch[-1]] > words:
                stretch.pop()
            out.update(stretch)
    return out


def vlm_distinct(found):
    """`found` ([(index, words, count)] of the VLM's clues under one number) with each clue alike an earlier one
    (ALIKE: the reply reads a column twice) dropped."""
    out = []
    for x in found:
        if not any(fa.ocr_clues.similar(x[1].lower(), y[1].lower()) >= ALIKE for y in out):
            out.append(x)
    return out


def vlm_pick_due(row):
    """Whether a ledger row is a read VLM_PICK_FIX is due on (see VLM_PICK_FIX): not whole, refused or failed, the VLM
    asked its columns, the lists found (lost_found), and a blank light of LOST_WHYS or DISPUTE_WHYS."""
    if not row or row.get("vlmPickFix", 0) >= VLM_PICK_FIX or row.get("whole") or row.get("refused") or row.get("failed"):
        return False
    blank, why = row.get("blank"), row.get("why")
    if row.get("version") is None or not row.get("vlmColumns") or not isinstance(blank, list) or not isinstance(why, dict) \
            or not lost_found(row.get("agreed"), row.get("lights")):
        return False
    return any(str(why.get(lid, "")).startswith(LOST_WHYS + DISPUTE_WHYS) for lid in blank)


#: STRIP_FIX 1: the VLM's reply for a blank light's column is laid only where the page-sized OCR spelt its words, and that
#: reading drops whole runs of lines the VLM read whole (gale_mephisto_read.STRIP_FIX: 1972-10-22 13-18 across read, nothing
#: laid). vlm_mended(strip_ocr=True) adds the OCR of each strip as the VLM saw it as a second reader; the VLM's clue is still
#: never laid without an OCR reading of its words, so no clue is laid unread. Pages that left a light blank for a reason the
#: VLM's clue lays on after the VLM was asked its columns (1011 7-down "no clue read for it", 879 47-across "no reading laid a
#: clue on it") are read again once (strip_due).
STRIP_FIX = 1


def strip_due(row):
    """Whether a ledger row is a read STRIP_FIX is due on: vlm_pick_due's rows (not whole, refused or failed; the VLM asked its
    columns; the lists found; a light blank for a reason of LOST_WHYS or DISPUTE_WHYS) that carry no stripFix."""
    if not row or row.get("stripFix", 0) >= STRIP_FIX:
        return False
    return vlm_pick_due({**row, "vlmPickFix": 0})


def vlm_laid(texts, laid, blank, lengths, voted, lists=None):
    """(laid, blank) with each blank light the VLM's reply lays a clue on: fa.vlm_laid's rule (the one clue under
    the light's number whose count fills it, two words or more, fit to file, its words of four letters or more
    mostly spelt in the page's own readings) with two more ways in. A number the grid gives two lights of one
    length is told apart by the reply's lists (vlm_direction). A light whose own reading (`voted`) printed a count
    short of the light (a count's tail lost to the line end: "(9" for "(9,4)", or one digit off) takes the VLM's
    words when they are those of its own reading (ALIKE) and the only such clue under the number: two readings
    agree on the clue, the light's length gives the count (a grid count, marked so). A clue of the Concise's is never laid, though it
    be the only one under the number: neither one of the reply's own Concise run (vlm_concise) nor one of the page's Concise lists
    (`lists`, page_lists; concise_line). 964's 28 32 34 down took the Concise's clue where the reply lost the cryptic's."""
    text = texts.get("vlm") or ""
    clues = fa.vlm_clues(text)
    bag = {w for k, t in texts.items() if k != "vlm" for w in re.findall(r"[a-z]{4,}", t.lower())}
    concise = vlm_concise(clues)
    laid, left = dict(laid), dict(blank)

    def fit(words, enum, cells, lid, agreed=False):
        words = fa.ocr_clues.trimmed(fa.ocr_clues.clean(words), lid)
        spelt = re.findall(r"[a-z]{4,}", words.lower())
        # `agreed`: the page's own reading prints the same clue, which is the second reading the bag stands for.
        if len(fa.ocr_clues.tokens(words)) < 2 or not spelt or fa.ocr_clues.merged(words) \
                or (not agreed and (sum(1 for w in spelt if w not in bag) > fa.VLM_LAID_MISS * len(spelt)
                                    or not any(w in bag for w in spelt))) or fa.ocr_clues.unfit(words, enum, cells):
            return None
        return words

    for lid, why in blank.items():
        cells = lengths.get(lid)
        number, way = lid.split("-")
        if not cells:
            continue
        here = [(k, w, c) for k, (m, w, c) in enumerate(clues) if str(m) == number]
        rival = any(o != lid and o.split("-")[0] == number and lengths.get(o) == cells for o in lengths)
        whole = [x for x in here if fa.ftp.count(x[2]) == cells]
        if rival:
            whole = [x for x in whole if vlm_direction(clues, x[0], number, lengths) == way]
        whole = vlm_distinct(whole)
        # VLM_PICK_FIX, PAGE_LISTS: the Concise's clue of the light is not the cryptic's, even where it is the only one read
        whole = [x for x in whole if x[0] not in concise and not (lists and concise_line(int(number), x[1], lists))]
        if len(whole) == 1:
            enum = fa.ocr_clues.shape(whole[0][2])
            if words := fit(whole[0][1], enum, cells, lid):
                laid[lid], _ = (words, enum, None), left.pop(lid)
                continue
        own = (voted.get(lid) or ("",))[0]
        if not own or not why.startswith("its count"):
            continue
        agree = []
        printed = fa.ocr_clues.shape((voted.get(lid) or ("", None))[1])
        for k, w, c in here:
            if printed and fa.ocr_clues.shape(c) == printed:
                # Two readers print the same count short of the light: the print stands and the light is what is
                # wrong (a grid count never overrules a count both readers read; 1968-12-29 17-across "(4)", light 7).
                continue
            cut = re.split(r"\s\(\s*\d", w)[0].strip()
            if cut and fa.ocr_clues.similar(cut.lower(), own.lower()[:len(cut) + 6]) >= ALIKE:
                agree.append(cut)
        if len(agree) == 1:
            enum = fa.ocr_clues.GridCount(cells)
            if words := fit(agree[0], enum, cells, lid, agreed=True):
                laid[lid], _ = (words, enum, None), left.pop(lid)
    return laid, left


def number_by_date(day):
    """(number, "date") of the Jumbo printed on `day` by the weekly count (gale_jumbo.number_on) where the
    count between the anchors either side of it is sure (no holiday out), else (None, None)."""
    import gale_jumbo as gj
    n = gj.number_on(day)
    return (n, "date") if n and gj.date_of(n)[1] else (None, None)


#: A heading cut that agrees on fewer than this share of the lights is tried again with the lists found by shape.
LAYOUT_SHARE = 0.85


def blank_score(aj, grid, lengths, read, laid):
    """(blank lights, - agreed clues) of a reading once laid on the grid: the lower is the better reading. More
    clues agreed is no better reading when the lights it leaves blank are more (1997-09-20: the layout cut
    agreed on 72 of 72 lights but left 9 blank, the plain cut 6 with 69 agreed)."""
    if laid is None:
        return (10 ** 6, 0)
    done, blank = aj.lay_on(dict(laid), grid)
    tails = {t for _, _, group in done.values() for t in (group or [])[1:]}
    out = {*blank, *(read.get("blank") or {}), *(lid for lid, (text, _, _) in done.items()
                                                  if lid not in tails and not (text or "").strip())}
    return (len(out) + len(set(lengths) - set(done)), -read.get("agreed", 0))


def layout_retry(img, key, gl, grid, lengths, blocks, read, laid, score=None):
    """(read, laid, [block] or None: the block kept): the heading cut's reading, or the one of the lists found by their own
    shape (gale_tls_read.layout_block: the 1997-2002 pages' headings are lost to the OCR, the title-less cut
    takes the pair under the grid, last week's solutions, and the clue columns beside it go unread) where it
    leaves fewer lights blank (`score` (read, laid) -> the lower the better; by clues agreed without it). A
    light only the other reading laid is taken from it. The reading it keeps stays the cut's when the
    layout's is no better."""
    if laid is not None and not set(lengths) - set(laid) and read.get("agreed", 0) >= LAYOUT_SHARE * len(lengths) \
            and (score is None or score(read, laid)[0] <= 0):
        return read, laid, None
    score = score or (lambda r, lid: (-r.get("agreed", 0),))
    import gale_tls_read as tr
    block = tr.layout_pick(img, gl.page_words(img, key), grid, lengths, gl)
    if not block:
        return read, laid, None
    again, laid2 = tr.lending(gl.times_read, [block], lengths)
    if laid2 is None:
        return read, laid, None
    if laid is None or score(again, {**{k: v for k, v in (laid or {}).items() if k in lengths}, **laid2}) < score(read, laid):
        merged = {**{k: v for k, v in (laid or {}).items() if k in lengths}, **laid2}
        return again, merged, [block]
    return read, {**{k: v for k, v in laid2.items() if k in lengths}, **laid}, None


#: A line the Listener's column finder (gale_listener.OPENS) takes for a clue's opening has a stop after its number
#: ("12." or "12,"); the Jumbo prints none ("12 River runs into shelter (5)"), so a line-level reading (RapidOCR's
#: lines, ch and en5) of a page with no stopped number finds no clue column and the readers' lists are left to the
#: one word-level reading. The widenings tried, in turn: a number then a word, and that or a number alone in its box.
OPENS_FORMS = (
    re.compile(r"^[^\w(]{0,2}\d{1,2}(?:[.,:](?![\d.])|\s+[A-Za-z\"'(\u2018\u201c])"),
    re.compile(r"^[^\w(]{0,2}\d{1,2}(?:[.,:](?![\d.])|\s+[A-Za-z\"'(\u2018\u201c]|$)"),
)


def opens_retry(gl, lengths, blocks, read, laid, score):
    """(read, laid, form index or None): the reading of `blocks` as it stands, or the one made with the column finder
    set to an OPENS_FORMS form where that leaves fewer lights blank (`score`: lower is better). A page the
    default reading left no blank light is not read again: a filed page never reads worse."""
    if laid is not None and score(read, laid)[0] <= 0:
        return read, laid, None
    best = None
    was = gl.OPENS
    try:
        for i, form in enumerate(OPENS_FORMS):
            gl.OPENS = form
            again, laid2 = gl.times_read(blocks, lengths)
            if laid2 is None:
                continue
            got = score(again, laid2)
            if (laid is None or got < score(read, laid)) and (best is None or got < best[0]):
                best = (got, again, laid2, i)
    finally:
        gl.OPENS = was
    return (best[1], best[2], best[3]) if best else (read, laid, None)


def resume_retry(gl, lengths, blocks, read, laid, score, reader=None):
    """(read, laid, whether the retry's reading was kept): the reading of `blocks` as it stands, or the one made with
    gale_listener.RESUME_LISTS set (a column goes on under the gap or notice text that interrupts it where its clue
    numbers do) where that leaves fewer lights blank (`score`: lower is better). `reader` (blocks, lengths) ->
    (read, laid) stands in for gl.times_read. A page the default reading left no blank light is not read again."""
    if laid is not None and score(read, laid)[0] <= 0:
        return read, laid, False
    was = gl.RESUME_LISTS
    gl.RESUME_LISTS = True
    try:
        again, laid2 = (reader or gl.times_read)(blocks, lengths)
    finally:
        gl.RESUME_LISTS = was
    if laid2 is not None and (laid is None or score(again, laid2) < score(read, laid)):
        return again, laid2, True
    return read, laid, False


def read_page(path, store=STORE, asker=None, supplied=False, masked=False):
    """(verdict, puzzle or None) of one saved page, its lists read without the Concise's runs (cryptic_columns, LIST_FIX);
    read_one_page has the arguments."""
    import gale_listener as gl
    was = gl.page_columns
    gl.page_columns = cryptic_columns(was)
    try:
        return read_one_page(path, store, asker, supplied, masked)
    finally:
        gl.page_columns = was
        gl.GRID_LENGTHS = None  # NUMBER_GRID: every other reader of gale_listener reads without a grid's numbering


def merge_second_attempt(first, second):
    """(verdict, puzzle) of NUMBER_GRID's two readings of a page, each a (verdict, puzzle or None): the second reading (every garbled clue number
    mended) where it leaves fewer lights blank, each light the first reading laid with a clue kept as the first laid it; else the first."""
    (v1, p1), (v2, p2) = first, second
    if p1 is None or p2 is None or v2.get("refused") or len(v2.get("blank") or []) >= len(v1.get("blank") or []):
        return v1, p1
    placed = {f"{e['number']}-{e['direction']}": e for e in p1.get("entries", []) if (e.get("clue") or {}).get("text")}
    for e in p2.get("entries", []):
        was = placed.get(f"{e['number']}-{e['direction']}")
        if was is not None:
            e["clue"] = was["clue"]
    return {**v2, "numberAttempt": sorted(set(v1.get("blank") or []) - set(v2.get("blank") or []))}, p2


def read_page_numbered(path, store=STORE, asker=None):
    """(verdict, puzzle or None) of one saved page read twice where the first reading leaves a light blank (NUMBER_GRID): first as the OCR
    gave the clue numbers, then with every garbled number put back where the grid says which (gale_listener.mend_grid_numbers on every
    reading of a column), and the second kept for the lights the first left blank only (merge_second_attempt). The VLM's replies are cached
    by image, so the second reading asks nothing the first asked."""
    import gale_listener as gl
    extra = [] if asker is None else [asker]
    gl.FIGURES_MEND = False
    try:
        first = read_page(path, store, *extra)
    finally:
        gl.FIGURES_MEND = True
    if first[1] is None or not first[0].get("blank"):
        return first
    return merge_second_attempt(first, read_page(path, store, *extra))


def page_grid(img, gpath):
    """(box, grid, None) of the page's own lattice, its crop saved at `gpath`, else (None, None, why)."""
    boxes = grid_boxes(img)
    if not boxes:
        return None, None, "no grid on the page"
    gpath.parent.mkdir(parents=True, exist_ok=True)

    def reader(box, pad):
        img.crop((max(0, box[0] - pad), max(0, box[1] - pad), min(img.width, box[2] + pad),
                  min(img.height, box[3] + pad))).save(gpath)
        return fa.scaled_grid_read(gpath)  # GRID_FIX: plain read first, then the shrunk and pale reads

    box, g, why = pick_grid(boxes, reader)
    if not g:
        # page_grids answers with the shaped boxes alone when the widest is a lattice (a Quick's 13x13): the
        # Jumbo's own grid, set beside it, is among the page's square patches of ink.
        more = extra_boxes(img, boxes)
        box, g, again = pick_grid(more, reader)
        why = again or why
    return (box, g, None) if g else (None, None, f"{GRID_UNREAD}: {why}")


def built(path, n, day, grid, laid, printed=None):
    """The puzzle No `n` of the saved page `path`: the clues `laid` on the lights of `grid`."""
    doc = DOC_ID.search(path.name.upper())  # a 2010s document id has six letters, gale_inbox's only two
    url = f"https://link.gale.com/apps/doc/{doc.group(0)}/TTDA?sid=bookmark-TTDA" if doc else None
    return fa.build(n, day, grid, "image", laid, None, 0, series=SERIES, name=f"Times jumbo cryptic crossword No {n:,}",
                    url=url, printed=printed)


def read_one_page(path, store=STORE, asker=None, supplied=False, masked=False):
    """(verdict, puzzle or None) of one saved page. `asker` stands in for the VLM (vlm_mended). `supplied`: the
    page is read with its "Cryptic clues" title's lost headings supplied (cryptic_heads), as read_page asks of
    itself for a page it first refuses as the Concise's. `masked`: the Concise's lists on the page are blanked first
    (concise_masks), as read_page asks of itself for a reading with a run of the Concise's clues in it."""
    import gale_listener as gl
    import archive_org_jumbo as aj
    import trove_grid
    img, cite = gi.images(path)[0]
    gl.GRID_LENGTHS = None  # set again once this page's grid is read
    verdict = {"file": path.name}
    cited = cite_of(cite)
    if not cited:
        verdict["refused"] = "no Times citation on the page"
        return verdict, None
    day = cited[1]
    key = gl.image_key(img)
    words = gl.page_words(img, key)
    n, how = number_of(img, key, cited, words, name=path.name)
    if n is None:
        n, how = number_by_date(day)
    if n is None:
        verdict.update(refused=NO_NUMBER, numbered=NUMBER_FIX)
        return verdict, None
    verdict.update(number=n, numberFrom=how, date=day.isoformat())
    box, g, why = page_grid(img, Path(store) / "grids" / f"{path.stem}.png")
    if not g:
        verdict["refused"] = why
        if why.startswith(GRID_UNREAD):
            verdict["gridded"] = GRID_FIX
        return verdict, None
    verdict["maskFix"] = MASK_FIX
    verdict["listFix"] = LIST_FIX
    verdict["hangFix"] = HANG_FIX
    verdict["pickFix"] = PICK_FIX
    verdict["numberGrid"] = NUMBER_GRID
    verdict["positionFix"] = POSITION_FIX
    verdict["headsFix"] = CRYPTIC_HEADS_FIX  # the headings are supplied on every read now (cut_blocks)
    verdict["titleFix"] = TITLE_FIX
    verdict["columnFix"] = COLUMN_FIX
    page_ws = gl.figures(words)  # the whole page's words, the Concise's lists with them (page_lists)
    if masked:
        masks = concise_masks(words, box, gl, img.height)
        if masks:
            img, key, words = masked_page(img, words, masks, gl)
            verdict["masked"] = len(masks)

    def cut_blocks(reach):
        old, old_titles, old_cuts, old_heads = gl.TITLE_WORD, gl.times_titles, gl.times_cuts, gl.times_heads
        gl.TITLE_WORD = TITLE_WORD
        gl.times_heads = cryptic_heads(old_heads, gl)  # PICK_FIX: every read, not only a Concise-refused page's second
        gl.times_titles = with_fallback_title(old_titles, img.width)
        gl.times_cuts = widest_cuts(old_cuts, gl)
        if reach:
            gl.times_cuts = reaching_cuts(gl.times_cuts, gl, box)
        gl.times_cuts = concise_cuts(gl.times_cuts, gl, box)
        try:
            return gl.times_blocks(img, key)
        finally:
            gl.TITLE_WORD, gl.times_titles, gl.times_cuts, gl.times_heads = old, old_titles, old_cuts, old_heads

    blocks = cut_blocks(True)
    # The grid's light lengths give the vote a count for a clue whose own the OCR lost.
    lengths = {f"{n}-{d}": len(cells) for (n, d), cells in aj.rg.light_cells(g).items()}
    gl.GRID_LENGTHS = lengths  # NUMBER_GRID: figures() puts back a clue number the OCR garbled where the grid says which
    page_ws = gl.mend_grid_numbers(page_ws, lengths)
    headed = bool(blocks)
    if headed:
        read, laid = gl.times_read(blocks, lengths)
    else:
        # TITLE_FIX: no title and heading pair read (the OCR lost both): the lists are looked for by their own shape
        # (layout_retry) and over the whole page (window_retry) before the page is refused
        read, laid = {"refused": NO_LIST_REFUSAL}, None
    def score(r, lid):
        return blank_score(aj, g, lengths, r, lid)

    if laid is None or read.get("agreed", 0) < LAYOUT_SHARE * len(lengths) or score(read, laid)[0] > 0:
        # reaching_cuts' widened box can read worse than the plain cut (1997-09-06: 61 -> 55 agreed, 8 -> 23
        # blanks, a wider block's columns read by the OCR in other bands): the plain cut is read too, the
        # reading that leaves fewer lights blank kept (JUMBO_FEWER_BLANKS).
        narrow = cut_blocks(False)
        if narrow and [b[0].size for b in narrow] != [b[0].size for b in blocks]:
            again, laid2 = gl.times_read(narrow, lengths)
            if laid2 is not None and (laid is None or score(again, laid2) < score(read, laid)):
                read, laid, blocks = again, laid2, narrow
    read, laid, kept = layout_retry(img, key, gl, box, lengths, blocks, read, laid, score)
    if kept:
        blocks = kept
        verdict["cut"] = "layout"
    read, laid, wide = window_retry(gl, img, key, box, lengths, read, laid)
    verdict["windowRead"] = WINDOW_READ
    if wide:
        blocks = wide
        verdict["cut"] = "window"
    elif not blocks and (block := gl.times_block(img, key, whole_page_cut(img, box), gl.page_words(img, key))):
        # No title, heading or layout cut a block and the whole page parsed under the stopped numbers alone: the retries
        # below, made for a page whose numbers have no stop, read the whole page too (981 raised here on no block at all).
        blocks = [block]
    read, laid, form = opens_retry(gl, lengths, blocks, read, laid, score)
    if form is not None:
        verdict["opens"] = form
    verdict["opensFix"] = OPENS_FIX
    read, laid, resumed = resume_retry(gl, lengths, blocks, read, laid, score)
    verdict["resumeFix"] = RESUME_FIX
    if resumed:
        verdict["resumed"] = True
    verdict.update({k: v for k, v in read.items() if k in ("agreed", "clues", "refused")})
    if laid is None:
        if not headed:
            verdict["refused"] = NO_LISTS
        return verdict, None
    voted = dict(laid)
    laid, blank = aj.lay_on(dict(laid), g)
    verdict["lights"] = len(laid)
    # The vote's own blanks (a clue it laid empty: unfit, a suspect word) are blank lights too.
    blank = {**(read.get("blank") or {}), **blank}
    # A light laid with no words that no linked clue covers is blank as well (the vote's grid-counted empty).
    tails = {t for _, _, group in laid.values() for t in (group or [])[1:]}
    for lid, (text, _, _) in laid.items():
        if lid not in tails and not (text or "").strip():
            blank.setdefault(lid, UNLAID)
    kept_words = {}
    verdict["answerFix"] = ANSWER_FIX
    answers = known_answers(n, lengths)
    if answers:
        laid, blank, answered = answer_laid(voted, read.get("alternatives"), laid, blank, lengths, answers)
        verdict["answers"] = len(answers)
        if answered:
            verdict["answered"] = sorted(answered)
    laid, blank, printed_by_eye = print_laid(n, laid, blank, lengths)
    verdict["printFix"] = PRINT_FIX
    if printed_by_eye:
        verdict["printClues"] = sorted(printed_by_eye)
    # PAGE_LISTS: a clue of the page's Concise lists comes off its light before the stages that read a blank light again
    verdict["pageLists"] = PAGE_LISTS
    lists = page_lists(page_ws, gl.line_height(page_ws))
    concise_laid = {lid for lid in page_foreign(laid, lists) if lid not in printed_by_eye}
    for lid in concise_laid:
        laid[lid] = ("", None, laid[lid][2])
        blank[lid] = UNLAID
    def build(laid):
        return built(path, n, day, g, laid, {**(read.get("asPrinted") or {}), **kept_words} or None)

    def gate(laid, blank):
        return gale_read.gate_checked(runs_cut(labels_cut(laid)), blank, lengths, build, TOOL,
                                      lambda: gl.page_lays(blocks, lengths), printed_by_eye)
    laid, blank, gated = gate(laid, blank)
    laid, blank, lost = lost_reread(verdict, blocks, laid, blank, lengths, gl)
    before_vlm = dict(laid)
    laid, blank, asked = vlm_mended(blocks, laid, blank, lengths, gl, asker, voted, kept_words,
                                    cap=vlm_cap(verdict.get("agreed", 0), len(lengths)), strip_ocr=True, lists=lists)
    # A clue read off the print by eye is no reading to settle against another.
    laid.update({lid: before_vlm[lid] for lid in printed_by_eye if lid in before_vlm})
    verdict["vlmAllFix"] = VLM_ALL_FIX
    verdict["vlmPickFix"] = VLM_PICK_FIX
    verdict["stripFix"] = STRIP_FIX
    verdict["printedFix"] = PRINTED_FIX
    if asked:
        verdict["vlmColumns"] = asked
    # ORIGIN_FIX: whatever stage laid a clue, its line must stand in a list of the cryptic's set under the light's direction
    kept_lists, other_lists = list_membership(blocks, gl)
    foreign, origin, unproven = foreign_lights(laid, kept_lists, other_lists)
    foreign = {**foreign, **page_foreign(laid, lists)}
    # A clue read off the print by eye is no list line the OCR kept, so no list can vouch for it or call it foreign.
    foreign = {lid: why for lid, why in foreign.items() if lid not in printed_by_eye}
    unproven = [lid for lid in unproven if lid not in printed_by_eye]
    for lid, why in foreign.items():
        laid[lid] = ("", None, laid[lid][2])
        blank[lid] = why
    blank.update({lid: FOREIGN_WHY for lid in concise_laid if blank.get(lid) == UNLAID})
    concise_laid.update(lid for lid, why in foreign.items() if why == FOREIGN_WHY)
    if concise_laid:
        verdict["conciseLaid"] = sorted(concise_laid)
    stage = lambda lid: "lost" if lid in lost else "vlm" if before_vlm.get(lid) != laid.get(lid) else "vote"
    verdict["originFix"] = ORIGIN_FIX
    # The lines of the lists the cryptic's set left out, cut to OTHER_LINE_CUT letters (text_alike_line compares a clue's head to
    # the norm's length): held_replaced replaces a held clue that is one of them whatever the file's other clues are.
    for run in lists[1]:
        for number, words_of, _ in run:
            other_lists.setdefault(number, []).append(_letters(words_of))
    if other_lists:
        verdict["otherLines"] = {str(n): sorted({norm[:OTHER_LINE_CUT] for norm in norms if len(norm) >= LINE_LEAST})
                                 for n, norms in sorted(other_lists.items())}
    verdict["origin"] = {lid: f"{stage(lid)} {o}" for lid, o in sorted(origin.items())}
    if unproven:
        verdict["unproven"] = {lid: stage(lid) for lid in sorted(unproven)}
    worded, reworded = page_worded({lid: v for lid, v in laid.items() if lid not in printed_by_eye}, lengths, lists)
    if reworded:
        verdict["pageWords"] = reworded
    counted, changed, shared = page_counted(worded, lengths, lists)
    laid.update(counted)
    if changed:
        verdict["pageCounts"] = changed
    if shared:
        verdict["conciseCounts"] = shared  # a parted count the Concise's clue of the number prints too, the cryptic's own unread
    laid, blank, late = gate(laid, blank)
    gale_read.gate_noted(verdict, blank, gated, late)
    verdict["lights"] = len(laid)
    verdict["blank"] = sorted(blank)
    verdict["why"] = {k: str(v)[:80] for k, v in sorted(blank.items())}
    puzzle = build(laid)
    left = count_left(puzzle)
    if left >= CLASH_LIGHTS and not masked and concise_masks(words, box, gl, img.height):
        # clues ending in a count that is not theirs: two sets of lists laid together (675's across and down merged); the
        # page is read again with the Concise's blanked, that reading kept where it leaves fewer such clues
        again, got = read_page(path, store, asker, supplied, masked=True)
        if got is not None and not again.get("refused") and again.get("whole") and count_left(got) < left:
            return again, got
    if concise_laid and blank and not masked and concise_masks(words, box, gl, img.height):
        # PAGE_LISTS: the Concise's clue was read for a light and the cryptic's was not: the page is read again with the Concise's
        # lists blanked, that reading kept where it is whole
        again, got = read_page(path, store, asker, supplied, masked=True)
        if got is not None and not again.get("refused") and again.get("whole"):
            return again, got
    if concise_set(puzzle) or concise_run(puzzle):
        if not masked and concise_masks(words, box, gl, img.height):
            # MASK_FIX: a column of the Concise's clues was laid on the Jumbo's lights: read again with its lists blanked
            again, got = read_page(path, store, asker, supplied, masked=True)
            if got is not None and not again.get("refused"):
                # COLUMN_FIX: the masked reading holds no run of the Concise's clues (read_one_page refuses one that does), so
                # it is the cryptic's however many lights it leaves blank: its blanks are the page's, not a Concise's
                return again, got
            verdict["masked"] = 0
        verdict["refused"] = CONCISE_REFUSAL
        return verdict, None
    counts_cut(puzzle)
    verdict["whole"] = bool(fa.complete(puzzle))
    if not verdict["whole"]:
        verdict["unwhole"] = unwhole_why(puzzle, voted, lengths)
    return verdict, puzzle


def unwhole_why(puzzle, voted, lengths, cap=8):
    """What fa.complete met on a page not whole, for its ledger row (a few of each, texts cut): "faults" ({light: why}
    of fa.faults), "suspects" ({light: text} ocr_clues.suspect refuses), "noClue" (lights with no clue text) and
    "orphans" ([number, direction, text] of the voted clues that belong to no light of the grid)."""
    def lid(e):
        return f"{e.get('number')}-{e.get('direction')}"
    def text(e):
        return ((e.get("clue") or {}).get("text") or "").strip()
    out = {
        "faults": {k: str(v)[:80] for k, v in fa.faults(puzzle).items()},
        "suspects": {lid(e): text(e)[:60] for e in puzzle["entries"] if text(e) and fa.suspect(
            text(e), printed=(e.get("clue") or {}).get("asPrinted") or ())},
        "noClue": [lid(e) for e in puzzle["entries"] if not text(e)],
        "orphans": [[*k.split("-", 1), (v[0] or "")[:60]] for k, v in voted.items() if k not in lengths],
    }
    return {k: (dict(list(v.items())[:cap]) if isinstance(v, dict) else v[:cap]) for k, v in out.items() if v}


def held_fixed(old, puzzle, verdict):
    """{light: new clue} a reread sets right in the held puzzle `old`: a Concise's list replaced, else a "()" mended."""
    unproven = verdict.get("unproven") or ()
    return held_replaced(old, puzzle, unproven, verdict.get("otherLines")) or held_mended(old, puzzle, unproven=unproven)


def read_unit(rel, saved=SAVED, store=STORE):
    """Read one saved page (a unit's rel, "jumbo:NAME" or NAME) or solve one puzzle (SOLUTION_PREFIX); see gale_read.read_unit.
    Returns "read", "current" or "failed"."""
    if rel.startswith(SOLUTION_PREFIX):
        return solve_unit(rel, store)
    name = gale_read.unit_name(rel, PREFIX)
    path = Path(saved) / name
    before = load_ledger(store).get(name)
    if not path.exists() or read_done(before):
        return "current"
    return gale_read.read_unit(name, before, lambda: read_page_numbered(path, store), lambda row: append_row(row, store),
                               VERSION, TOOL, SERIES, mend=held_fixed,
                               row=lambda verdict: {**verdict, "version": VERSION, "unreadableFix": gale_read.UNREADABLE_FIX,
                                                    "provedFix": PROVED_FIX, "gateFix": gale_read.GATE_FIX})


def cut_alike(extra, words):
    """Whether the held clue's extra words `extra` (a list) are the words cut `words` (a string), spelling alike."""
    import difflib
    norm = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
    return bool(norm(words)) and difflib.SequenceMatcher(None, norm(" ".join(extra)), norm(words)).ratio() >= 0.6


SAME_MARKS = re.compile(r"[\u2014\u2013\-,;:?!'\".\u2026]")


def same_clue_held(was, new):
    """Whether the held clue `was` stays over the reread's `new` (SAME_CLUE): the same words ignoring punctuation and dashes with no
    more marks in `new` than `was` has ("Weapon making graze \u2014 not good" over "Weapon making graze not good"), or `new` only loses
    words or marks of `was` ("married, am I so awful?" over "married, am so awful (?)"). A held "()" a lost count left, a reread
    with more marks (a dash the held clue lacks), words `new` adds and another clue's words (nothing in common) are no such case."""
    if re.search(r"\(\s*\)", was or "") and not re.search(r"\(\s*\)", new or ""):
        return False
    word = lambda t: re.findall(r"[a-z0-9]+", re.sub(r"\(\s*\)", " ", (t or "").lower()))
    held, now = word(was), word(new)
    if not held or not now:
        return False
    i = 0
    for w in held:  # `now` is a run of `held`'s words in order, none added
        if i < len(now) and now[i] == w:
            i += 1
    if i < len(now):
        return False
    if now == held:
        return len(SAME_MARKS.findall(new)) <= len(SAME_MARKS.findall(was))
    return len(now) >= 0.5 * len(held)


def held_mended(old, puzzle, cut=None, unproven=()):
    """{light: new clue text} after setting, in place, each clue of the held puzzle `old` to the reread `puzzle`'s
    where the two lie on one grid (the same lights, each the same length) and the held clue shows a fault the
    reread lacks: it holds the reread's clue as its first words with more after them (a footer or boxed note
    glued on: the print's clue ends at its count), or the same words with a "()" a lost count left. The reread's
    clue must pass fa.ocr_clues.suspect and fault. As the main filer does for a clue whose words held another
    text (fa.corrected_clues, run-on), a clue replaced because words were cut loses its annotation, written
    against the longer words; one mended only of "()" keeps it. A longer held clue is cut only where this read has
    evidence the print ends there: `cut` ({light: the words cut}, the TLS read's tailCut: a printed count that fills
    the light, or the page's footer) and the held clue's extra words are those words (alike, 0.6); without it
    only the "()" mend applies (Jumbo)."""
    def shape(p):
        return {(e.get("number"), e.get("direction")): e.get("length") for e in p.get("entries") or ()}
    if not shape(old) or shape(old) != shape(puzzle):
        return {}
    now = {(e.get("number"), e.get("direction")): e.get("clue") or {} for e in puzzle["entries"]}
    moved = spliced_lights(old, now)
    out = {}
    for e in old["entries"]:
        key = (e.get("number"), e.get("direction"))
        was, new = (e.get("clue") or {}).get("text") or "", (now.get(key) or {}).get("text") or ""
        if not was or not new or was == new or f"{key[0]}-{key[1]}" in unproven:
            continue  # ORIGIN_FIX: a reread clue with no line in the cryptic's lists never replaces a held one
        b = new.split()
        bare = re.sub(r"\s*\(\s*\)", "", was).split()
        empty = "()" in was and bare == b
        if key in moved:
            # SPLICED: the held clue holds words the reread gives another clue, or lacks words the reread has and another
            # held clue holds; the reread's own text for it stands (still tested below for a fault of its own)
            empty = True
        dashed = bool(re.search(r"[\u2014\u2013]", new)) and not re.search(r"[\u2014\u2013]", was) \
            and re.sub(r"\s*[\u2014\u2013]\s*", " ", new).split() == was.split()
        longer = len(bare) > len(b) and bare[:len(b)] == b
        if key not in moved and same_clue_held(was, new) and not (longer and cut and cut.get(f"{key[0]}-{key[1]}")):
            continue  # SAME_CLUE: the held words and marks stay over a reading that only loses some
        if not empty and not dashed and not (longer and cut and cut.get(f"{key[0]}-{key[1]}") and cut_alike(bare[len(b):], cut[f"{key[0]}-{key[1]}"])):
            continue
        clue = now[key]
        if fa.ocr_clues.suspect(new, printed=clue.get("asPrinted") or ()) or fa.ocr_clues.fault(
                new, clue.get("enumeration"), e.get("length"), clue.get("asPrinted") or ()):
            continue
        e["clue"] = {**e["clue"], "text": new}
        if (not empty and not dashed) or key in moved:
            e.pop("annotation", None)
        out[f"{key[0]}-{key[1]}"] = new
    return out


def other_clue(was, new, clue, length):
    """Whether the held clue `was` is another clue than the reread's `new` for the same light (LIST_FIX: a partial mix,
    where no run of ten short clues marks the held file): the two are not alike (cut_alike: under 0.6 of their letters
    shared), the reread has more words (a cryptic clue is longer than the Concise's for the same answer), is no
    extension of the held words (held_mended's), and passes the suspect and fault checks. Not a verdict on wording:
    a clue read differently by the OCR is alike, so stays."""
    norm = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
    if not was or cut_alike(was.split(), new) or len(new.split()) <= len(was.split()) or norm(new).startswith(norm(was)):
        return False
    return not (fa.ocr_clues.suspect(new, printed=clue.get("asPrinted") or ())
                or fa.ocr_clues.fault(new, clue.get("enumeration"), length, clue.get("asPrinted") or ()))


def spliced_lights(old, now):
    """{(number, direction)} of the held puzzle `old`'s lights whose clue words moved between clues: a held clue and the
    reread's (`now`, {light: clue}) differ by words, and a run of words one holds at its start or end (a printed line or
    tail, its count left out) is a run the reread has at the start or end of another light's clue, which the other held
    clue lacks as that run (the held 1 across's "upsetting auntie" is the reread's 1 down's tail, which the held 1 down
    lacks), the rest of both clues agreeing: the held clue's other words open or close the reread's, and the other held
    clue's words outside the run are the reread's outside it. A word two clues merely share (a "the" misread in two
    unrelated clues) is no such run. Also a held clue that is the reread's cut short (its words only the reread's first
    ones) in a puzzle where such a move was found: its column's second line went with the others. Words are compared
    lower-cased as tokens."""
    held = {}
    for e in old.get("entries") or ():
        key = (e.get("number"), e.get("direction"))
        was = ((e.get("clue") or {}).get("text") or "").lower().split()
        new = (((now.get(key) or {}).get("text")) or "").lower().split()
        if not was or not new or was == new:
            continue
        held[key] = (was, new)
    count = re.compile(r"^\([\d,\-; ]*\)?$|^[\d,\-; ]+\)$")
    def bare(tokens):
        return [t for t in tokens if not count.match(t)]
    def edge_run(was, new):
        """The held clue's words that the reread's lack at the held clue's start or end, else []: the reread's words
        are the held ones before (or after) them, and the words left are the reread's own beginning or end."""
        out = []
        for i in range(len(was), 0, -1):
            tail, rest = bare(was[i - 1:]), was[:i - 1]
            if tail and rest and new[:len(rest)] == rest and not _inside(tail, new):
                out.append(tail)
                break
        for i in range(1, len(was)):
            head, rest = bare(was[:i]), was[i:]
            if head and rest and new[len(new) - len(rest):] == rest and not _inside(head, new):
                out.append(head)
                break
        return out
    def arrives(run, was, new):
        """Whether the run `run` is the reread's start or end and not a run of the held clue, the held clue's words outside
        the run being the reread's."""
        n = len(run)
        if not n or _inside(run, was) or len(new) <= n:
            return False
        for rest in (new[:-n] if new[-n:] == run else None, new[n:] if new[:n] == run else None):
            if rest and [t for t in was if t not in run] == rest:
                return True
        return False
    linked = set()
    for j, (was_j, new_j) in held.items():
        for run in edge_run(was_j, new_j):
            for k, (was_k, new_k) in held.items():
                if k != j and arrives(run, was_k, new_k):
                    linked |= {j, k}
    if not linked:
        return set()
    return linked | {k for k, (was, new) in held.items() if len(was) < len(new) and new[:len(was)] == was}


def _inside(run, tokens):
    """Whether the token list `run` stands in `tokens` as one unbroken run."""
    n = len(run)
    return any(tokens[i:i + n] == run for i in range(len(tokens) - n + 1))


def held_replaced(old, puzzle, unproven=(), other_lines=None):
    """{light: new clue text} after setting, in place, every clue of the held puzzle `old` to the reread `puzzle`'s,
    where the held file has a run of the Concise's clues (concise_run) or clues ending in a count left on them
    (count_left) and the reread, laid on the same lights (the same numbers, directions and lengths), has none: MASK_FIX's reading is the cryptic's, the held clues a column
    of the other puzzle's. Where the held file shows no such run (a partial mix, 1068's eleven downs, or a file no
    run of ten marks), a light whose held clue is another clue than the reread's (other_clue) is replaced alone (CLASH_LIGHTS short clues or more), so a
    reread under LIST_FIX is not skipped "already held". A replaced clue loses its annotation, written against the other text.
    `other_lines` ({number: [line_norm cut to OTHER_LINE_CUT]}, the verdict's "otherLines"): the page's own lists the cryptic's set
    left out. A held clue that opens with one of them under its number is the other puzzle's clue, on the page's own evidence, so
    it is replaced alone by the reread's proven clue however few such clues the file holds (timesjumbo-822's three, 812's one)."""
    def shape(p):
        return {(e.get("number"), e.get("direction")): e.get("length") for e in p.get("entries") or ()}
    faulty = (concise_run(old) and not concise_run(puzzle)) or (count_left(old) >= CLASH_LIGHTS and not count_left(puzzle))
    if not shape(old) or shape(old) != shape(puzzle):
        return {}
    now = {(e.get("number"), e.get("direction")): e.get("clue") or {} for e in puzzle["entries"]}
    def texts(e):
        return (e.get("clue") or {}).get("text") or "", (now.get((e.get("number"), e.get("direction"))) or {}).get("text") or ""
    mixed = () if faulty else {
        (e.get("number"), e.get("direction")) for e in old["entries"] if len(texts(e)[0].split()) < CONCISE_WORDS
        and texts(e)[1] and other_clue(*texts(e), now[(e.get("number"), e.get("direction"))], e.get("length"))}
    if not faulty and len(mixed) < CLASH_LIGHTS:
        mixed = set()  # a clue or two apart is a misread or a correction by hand, not the Concise's list
    if not faulty:
        mixed = set(mixed) | {
            (e.get("number"), e.get("direction")) for e in old["entries"]
            if texts(e)[0] and texts(e)[1] and any(
                text_alike_line(texts(e)[0], norm) for norm in (other_lines or {}).get(str(e.get("number")), ()))}
        if not mixed:
            return {}
    out = {}
    for e in old["entries"]:
        key = (e.get("number"), e.get("direction"))
        was, new = texts(e)
        if not new or new == was or not faulty and key not in mixed or f"{key[0]}-{key[1]}" in unproven or same_clue_held(was, new):
            continue  # ORIGIN_FIX: no replacing by a line with no membership evidence
        e["clue"] = dict(now[key])
        e.pop("annotation", None)
        e.pop("annotationWithheld", None)  # written against the other clue
        out[f"{key[0]}-{key[1]}"] = new
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["plan"]:
        print(len(plan()))
        return 0
    if argv[:1] == ["link"]:
        files = solution_files(store=STORE)
        dated = {r["number"]: datetime.date.fromisoformat(r["date"]) for r in load_ledger().values()
                 if r.get("number") and r.get("date")}
        linked = links(files, dated)
        print(f"{sum(1 for v in linked.values() if v)} of {len(files)} solution pages link to a puzzle")
        return 0
    if argv[:1] == ["read"] and len(argv) > 1:
        print(read_unit(argv[1]))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main())
