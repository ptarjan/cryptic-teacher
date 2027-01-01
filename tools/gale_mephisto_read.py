#!/usr/bin/env python3
"""The Sunday Times Mephisto (2003-) read from the Sunday Times pages tools/gale_fetch.py downloads from
Gale's Sunday Times Historical Archive, one GALE_<docId>.pdf each in <Gale crosswords>/Mephisto/Fetched
(the solution pages in Mephisto/Solutions; both folders keep growing while the fetch walks back, so the
plan lists them afresh each time).

A page is a whole newspaper page: the Mephisto's 12x12 barred grid (bars drawn thick, the cell rules thin and
often broken, so tools/listener_grid's lattice finder, which wants unbroken rules, does not find it) stands
over the two clue columns (Across, Down) under a "Mephisto" title. The grid is found here by its long horizontal
rules (find_lattice), its bars read as tools/ios_barred reads a Beelzebub's (mirror pairs, 180-degree symmetric),
the clue columns cut under the grid and read as the Times' lists are (gale_listener.times_read). The page's
citation ('"Mephisto 2250." Sunday Times, 5 Oct. 2003, p. 382') gives the date and mostly the number; a bare
"Mephisto." has it from the page's text, or from the "Solution to Mephisto 2248" the page prints (two
puzzles back), always checked against the weekly count from No 2250 (2003-10-05). Only a puzzle with every
clue filed is written (fa.complete), unsolved; puzzles/mephisto's held numbers are never written over.

    python3 tools/gale_mephisto_read.py read NAME     # read one saved page
    python3 tools/gale_mephisto_read.py plan          # the pages not yet read

The standing pass plans each unread page as a unit (tools/edition_queue.py, paper "listener", rel
"mephisto:NAME"), ahead of the Listener's own pages.
"""
import collections
import datetime
import json
import os
import re
import sys
from pathlib import Path
import downloads
import gale_inbox as gi
import gale_read
import gale_jumbo_read as jr
import file_archive_org_puzzles as fa

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
SERIES = "mephisto"
TOOL = "tools/gale_mephisto_read.py"
SAVED = downloads.page_folder(downloads.GALE_CROSSWORDS / "Mephisto" / "Fetched")
SOLUTIONS = downloads.page_folder(downloads.GALE_CROSSWORDS / "Mephisto" / "Solutions")
STORE = Path(os.path.expanduser("~/.cache/gale_mephisto"))
LEDGER = "ledger.jsonl"
#: Bumped when the reading changes, so every page is read again.
VERSION = 5
#: Bumped when only the grid finding changes: the pages refused "grid unread" are read again (not every page).
GRID_FIX = 5
#: Bumped when only the numbering changes: the pages refused for want of a number are read again (not every page).
NUMBER_FIX = 3
#: The Gale list of titles, beside the saved pages (downloads.GALE_CROSSWORDS, which the live units set through
#: CT_DOWNLOADS): gale_inbox.MEPHISTO_DOCS follows local.json's media_root, unset on the queue's machine, so the live
#: units read an empty list (0 titles, no anchors) and refused every page before 1995 whatever the offset runs said.
DOCS_PATH = downloads.GALE_STATE / "Mephisto" / "docs.json"
#: Bumped when only the lists' foot changes: the pages read with their first Down clues blank are read again.
TAIL_FIX = 1
#: Bumped when only the lists' bare numbers and missing headings change (bare_mended): the pages refused "no clue
#: list on the page" are read again (not every page).
BARE_FIX = 1
#: Bumped when the early-1960s lists (the Across clues under the grid and beside it, the Down beside it, no heading
#: read over them: wrapped_cut/wrapped_block) change: pages before 1965 refused "no clue list" are read again.
WRAP_FIX = 1
WRAP_TO = "1964-12-31"
#: Bumped when the 1960-64 lists printed left of the grid in the page's corner (left_cut/left_block) are read: the
#: pages before 1965 refused "no clue list", "no reading parses" or "grid unread" are read again once.
LEFT_FIX = 1
#: Bumped when only the left-of-grid lists' cut changes (HEAD_ROW_FIX 1: the cut starts at each heading's top with the
#: heading whited out, so the first Across and Down clue lines are not sliced, and the notes box under the Down clues
#: is whited out of the column strip): the 1960-64 pages read with four or more blank lights, or refused
#: "no reading parses" or "no clue list", are read again once.
HEAD_ROW_FIX = 1
PREFIX ="mephisto:"
CITED = re.compile(r'^\W*"([^"]*)"\s*(?:Sunday\s+)?Times\b\W*([0-3]?\d)\s+' + gi.MON + r"\s*(\d{4})", re.IGNORECASE)
TITLE_NUMBER = re.compile(r"mephisto\W{0,3}(\d{4})\b", re.IGNORECASE)
SOLUTION_TO = re.compile(r"solution\s+to\s+mephisto\W{0,3}(\d{4})\b", re.IGNORECASE)
TITLE_WORD = re.compile(r"^\W*mephisto\W*$", re.IGNORECASE)
STOP_WORD = re.compile(r"^\W*(?:solutions?|winners|prizes?|answers)\W*$", re.IGNORECASE)
#: The line heading last week's answers, as the OCR misreads it ("Soklstion to Mephisto 2283:").
STOP_LINE = re.compile(r"^\W*(?:so\w{3,8}[nae]|answers)\s*(?:t[oa]\s+m[a-z]{4,9}\b|\w{1,2}\s+\w{2,10}\s+[12]\d{3}\b)",
                       re.IGNORECASE)
#: The "Bookwise" quiz heading (1995-99) stands under the lists where no solution column's heading reaches the cut.
#: The first word of a heading wrapped over two lines ("Solution" / "to Mephisto 1819", HEAD_FIX).
STOP_WRAPPED = re.compile(r"^\W*so\w{3,8}[nae]\W*$", re.IGNORECASE)
#: Bumped when only the lists' cut changes again (HEAD_FIX 1: a wrapped "Solution to Mephisto N" heading stops it):
#: the pages from 1989 on refused "no reading parses" are read again once.
HEAD_FIX = 1
#: The line heading last week's answers on the 1957-74 pages with no "Solution to" ("Mephisto Crossword No 544 Across"):
#: not the puzzle's own title under the grid, which carries ", THE SUNDAY TIMES" or leads the entry rules.
STOP_PRIOR = re.compile(r"^\W*mephisto\W+cross\w*\W+(?:no|n[o0]|mo)\W*\d{2,4}\b(?!.*(?:times|tmes|solutions?\b))", re.IGNORECASE)
#: Bumped when the cut under the grid stops at the answers' "Mephisto Crossword No N Across" heading and starts at the
#: Across/Down headings' left edge (PRIOR_FIX 1: the cut ran on into last week's solution, its answers garbling the clue
#: lines, and clipped the clue numbers the headings stand over): the 1955-74 pages read with 4+ lights
#: blank, none of them "no reading laid a clue on it" only, are read again once.
PRIOR_FIX = 1
#: The gap (lines) that ends the lists while their Down heading is still below them (HEAD_FIX).
GAP_BEFORE_DOWN = 4.5
STOP_BOOKWISE = re.compile(r"^\W*b[o0]{2}kw\w*\W*$", re.IGNORECASE)
#: Bumped when only the lists' cut changes (LISTS_FIX 1: the cut ran on past last week's solution or the lists' foot
#: into the page's articles): pages refused "no reading parses" are read again once.
LISTS_FIX = 1
#: A word box taller than this many lines is a misread, not a clue line; a gap of GAP_LINES lines under the lists
#: (3 before LISTS_FIX 1) ends them.
TALL_BOX, GAP_LINES = 1.8, 2.15
DOC_ID = re.compile(r"[A-Z]{2,6}\d{9,10}")
#: The first Mephisto the Sunday Times numbered No 2250 (2003-10-05); one a week, a number a page's text gives is
#: taken when within this many of the count (a Christmas week with no puzzle moves it by one).
FIRST = (2250, datetime.date(2003, 10, 5))
NEAR = 1
#: Dates whose weekly count is confirmed by the numbers pages gave (offsets 0, with a stray two-off misread).
COUNTED = (datetime.date(1995, 1, 8), datetime.date(2004, 12, 31))
#: Bumped when COUNTED grew: pages 1995-2000 refused for want of a number (every one of the 190 that gave a number,
#: citation or text, sits on the weekly count, offset -189 from 1995-01-08) are read again once.
COUNT_FIX = 1
#: The Mephisto is a 12x12 barred grid.
CELLS = 12
#: The grid's rules run this share of the page's width at least.
RULE_SHARE = 0.12
#: The grid's width over 12 cells' pitch agrees within this.
SQUARE = 0.08
#: A cell's width across may differ from its height by this much (a scan stretched one way), in this many steps.
SQUARE_SKEW = 0.12
SKEW_STEPS = 24


def estimate(day):
    """The number the weekly count gives a Mephisto of `day`."""
    return FIRST[0] + round((day - FIRST[1]).days / 7)


def cite_of(cite):
    """(number or None, date) the page's citation gives, or None."""
    return gale_read.cite_of(cite, CITED, TITLE_NUMBER)


#: Pages Gale dates a week out, by document id, with the date their own print gives. FP1802551130 is cited 20 May
#: 1984 and prints No 1242 with the answers to No 1240 (a fortnight before, as every page then has them), FP1802232404
#: is cited 27 May and prints No 1241 with the answers to No 1239: the two dates are each other's.
MISDATED = {"FP1802551130": datetime.date(1984, 5, 27), "FP1802232404": datetime.date(1984, 5, 20)}


def printed_cite(name, cited):
    """`cited` (cite_of's) for the saved page `name`, its date the printed one where Gale's is wrong (MISDATED)."""
    doc = DOC_ID.search(name.upper())
    return (cited[0], MISDATED[doc.group(0)]) if cited and doc and doc.group(0) in MISDATED else cited


def checked(n, day):
    """`n` when it is a Mephisto number near the weekly count for `day`, else None."""
    return n if n and abs(n - estimate(day)) <= NEAR else None


#: Gale's own title of each Mephisto page ("Mephisto 1435", "Mephisto Crossword No. 152"), by document id, with the
#: date: Mephisto/docs.json. The numbers drift from the weekly count by a skipped week now and then (+79 in 1961-65,
#: +2 in 1985-88, +1 in 1989-94, 0 in 1995-2005, -1 in 2006), so a page's number is read off its titled neighbours.
DOCS_NUMBER = re.compile(r"(?:\bNo\.?\s*|\bMephisto\s+)(\d{1,4})\b", re.IGNORECASE)
#: Before this the Mephisto came out every other Sunday (numbers by issue, not by week).
BIWEEKLY_END = datetime.date(1961, 6, 1)
WEEK_ZERO = datetime.date(1957, 1, 6)
#: Gale's titles run weekly (one offset from the weekly count) from here.
WEEKLY_FROM = datetime.date(1961, 2, 26)
#: A page before 1995 with one printed number is confirmed by a page this many days off with the same offset.
NEAR_DAYS = 56
#: From here the page's own number, checked against the weekly count, is all there is without a titled neighbour.
COUNT_FROM = datetime.date(1995, 1, 1)
_DOCS = {}


def docs_index(path=None):
    """({doc id: date}, [(date, number)] of the titled pages, by date) of Mephisto/docs.json."""
    path = str(path or DOCS_PATH)
    if path not in _DOCS:
        dates, titled = {}, []
        try:
            entries = json.loads(Path(path).read_text()).get("entries", [])
        except (OSError, ValueError):
            entries = []
        for e in entries:
            if e.get("kind") != "mephisto" or not e.get("doc") or not e.get("date"):
                continue
            day = datetime.date.fromisoformat(e["date"])
            dates[e["doc"]] = day
            m = DOCS_NUMBER.search(e.get("title") or "")
            if m:
                titled.append((day, int(m.group(1))))
        _DOCS[path] = (dates, sane_titles(sorted(titled)))
    return _DOCS[path]


def week(day):
    """Whole weeks since the first Mephisto Sunday of 1957."""
    return (day - WEEK_ZERO).days // 7


def sane_titles(titled):
    """`titled` [(date, number)] without the titles Gale's OCR misread (874 for 87, 1601 for 1501, 2330 for 2230 ...):
    the offset (number less the week count) only ever falls, a skipped week at a time, so a title whose offset
    rises by more than one from the last kept title's, or falls under the next title's by more than one, is dropped."""
    out = []
    for day, n in titled:
        if not out or n - week(day) <= out[-1][1] - week(out[-1][0]) + NEAR:
            out.append((day, n))
    return [t for i, t in enumerate(out) if i + 1 == len(out)
            or t[1] - week(t[0]) >= out[i + 1][1] - week(out[i + 1][0]) - NEAR]


def docs_number(day, own=None, titled=None):
    """The number of the Mephisto of `day` from its titled neighbours: its own title when it runs on from them (above
    the one before and below the one after, and in the weekly years at the offset of one of them), else the
    weekly count at the offset the neighbours before and after share (a gap of skipped weeks between them gives
    none). None when they say nothing sure."""
    if titled is None:
        titled = docs_index()[1]
    before = [t for t in titled if t[0] < day]
    after = [t for t in titled if t[0] > day]
    prev, nxt = (before[-1] if before else None), (after[0] if after else None)
    offs = [t[1] - week(t[0]) for t in (prev, nxt) if t]
    if own is not None:
        if prev and own <= prev[1] or nxt and own >= nxt[1]:
            return None
        if day < BIWEEKLY_END or own - week(day) in offs or not offs:
            return own
        return None
    if prev and nxt and prev[0] >= WEEKLY_FROM and offs[0] == offs[1]:
        return week(day) + offs[0]
    if prev and nxt and nxt[0] < WEEKLY_FROM and (day - prev[0]).days % 14 == 0 \
            and nxt[1] - prev[1] == (nxt[0] - prev[0]).days // 14 and (nxt[0] - prev[0]).days % 14 == 0:
        # An issue Gale titled wrongly or not at all between two titled ones a fortnight apart each way.
        return prev[1] + (day - prev[0]).days // 14
    return None


def offset_bounds(day, titled=None):
    """(low, high) the offset (number less the weekly count) of a Mephisto of `day` can have: the titled neighbours'
    (it only falls, a skipped week at a time, a one-off glitch aside), or None short of one on either side."""
    if titled is None:
        titled = docs_index()[1]
    prev = [t for t in titled if t[0] < day][-1:]
    nxt = [t for t in titled if t[0] > day][:1]
    if not prev or not nxt:
        return None
    hi, lo = prev[0][1] - week(prev[0][0]), nxt[0][1] - week(nxt[0][0])
    return lo - NEAR, hi + NEAR


#: PRINCIPLE for the three tables below (OFFSET_RUNS, RUN_BRIDGES, ANCHOR_BRIDGES): none is a guess. The offset (number
#: less the week count) only ever falls, a skipped week at a time, so two pages whose own printed numbers (or Gale's
#: titles) give one offset bound every Sunday between them at it; each table row is such a pair, measured from the pages'
#: printed text, and run_number checks every page's own printed numbers against its run before numbering it. The dates
#: are the only record of WHERE between two anchors an offset fell (no page says), so they stay as the fallback for a
#: page with no sure printed number of its own; a sure printed number agreeing with the run is taken as "page printed",
#: one a run contradicts is the title over last week's answers (RUN_FIRST_FIX). Weeks with no anchor are left refused,
#: not guessed: 1976-02-01..1978-01-08 (which of eight missing Sundays is only a gap in the list is unknown), 1978-02-26
#: ..1980-03-23 (-128 to -180 over the strike) and 1979-12-23..1980-03-22 (-180 or -181) cannot be proved from any page.
#: HEADING_FIX 1: the 1977-79 rows were one low (measured from the solutions' headings): 57 pages' own Across headings
#: (heading_numbers) give -125 (1977), -127 (early 1978), -129 (rest of 1978) and -179 (late 1979). The rows are those
#: now, and a page's own heading beats its run (number_of). tools/data/mephisto_heading_fix.json names the pages whose
#: number that changes, read again once.
HEADING_FIX = 1
HEADING_FIX_FILE = ROOT / "tools" / "data" / "mephisto_heading_fix.json"
_HEADING_FIX_NAMES = None


def heading_fix_names():
    """The bare GALE_*.pdf names whose number HEADING_FIX changes (a committed list nothing writes)."""
    global _HEADING_FIX_NAMES
    if _HEADING_FIX_NAMES is None:
        _HEADING_FIX_NAMES = gi.committed_names(HEADING_FIX_FILE)
    return _HEADING_FIX_NAMES


#: Bumped when only the offset runs change: pages refused for want of a number inside a run are read again.
RUN_FIX = 1
#: (first date, last date, offset) of the stretches of Sundays 1965-94 whose Mephisto number less the week count is
#: one value throughout. Each run is the first and last of the pages whose own text prints two numbers a week or two
#: apart (own and last week's, or the answers' two back; the higher one is the page's own) and agree on the offset,
#: with the offset falling only (a skipped week at a time): 1965-07, 1985-12 and 1989-01 are also titles of Gale's own
#: list, which agree. A single-date run is one page's own pair. Between runs (the weeks the offset fell in) no page
#: has a number but its own pair. Built from the printed text of the 1,429 refused pages 1965-94 (census r96).
OFFSET_RUNS = (
    ("1965-07-04", "1965-09-26", -110), ("1966-10-09", "1966-12-18", -111), ("1967-01-29", "1969-03-30", -112),
    ("1969-06-08", "1970-12-13", -115), ("1971-01-10", "1971-11-14", -116), ("1972-01-09", "1973-11-25", -117),
    ("1974-02-17", "1974-02-17", -120), ("1974-03-31", "1976-01-25", -121),
    ("1980-03-23", "1980-03-23", -180), ("1981-05-17", "1981-06-28", -181), ("1981-08-16", "1982-10-17", -182),
    ("1983-02-06", "1983-10-02", -183), ("1983-12-18", "1983-12-18", -185), ("1984-01-15", "1988-12-18", -187),
    ("1989-01-01", "1994-12-11", -188),
)
#: The offsets a page's printed numbers may differ from its own by: last week's, and the answers' two back.
RUN_NEAR = (0, -1, -2)
RUN_RANGE = (-200, -100)
#: A printed number this near the run's offset (but outside RUN_NEAR) is no mere misread: the page is refused.
RUN_AMBIGUOUS = 3


#: Bumped when only the bridged gaps change: pages refused for want of a number inside RUN_BRIDGES are read again.
BRIDGE_FIX = 1
#: (first date, last date, offset) of the gaps between two anchors (a titled page or an OFFSET_RUNS end) at the SAME
#: offset: the offset only ever falls, a skipped week at a time, so none fell between them and every Sunday in the gap
#: is the weekly count at that offset. 1961-02-26 is Gale's title Mephisto 106 (offset -110, the first of the weekly
#: titles); 1965-07-04 starts the -110 run. A gap between anchors at different offsets is NOT bridged (the fall's week
#: is unknown): 1965-09-26..1966-10-09 (-110/-111), 1969-03-30..06-08 (-112/-115), 1976-01-25..1978-02-26
#: (-121/-128), 1978-02-26..1980-03-23 (-128/-180), 1980-03-23..1981-05-17 (-180/-181), 1981-06-28..08-16,
#: 1982-10-17..1983-02-06, 1983-10-02..12-18 (-183/-185/-187) stay refused, as do the weeks before 1961-02-26 (Mephisto
#: ran fortnightly, the numbers count issues) and 1974-02-17..03-31 (-120/-121 around one page). Each bridged page still
#: needs its printed numbers (any) to sit at the offset or one or two below (run_number).
RUN_BRIDGES = (("1961-02-27", "1965-07-03", -110),)


#: Bumped when only ANCHOR_BRIDGES change: pages refused for want of a number inside them are read again.
ANCHOR_FIX = 2
#: (first date, last date, offset) of the weeks within reach of an anchor (a titled page, an OFFSET_RUNS end or a
#: page whose two printed numbers agree, with the page before or after it at the same offset) with no Sunday MISSING
#: from Gale's list between. The offset only falls, and only where a Sunday had no Mephisto (it is then missing from the
#: list: Christmas and New Year's Day, the 1974 power cuts, Easter 1978, the 1978-79 Times strike); a Sunday the list
#: lacks that the offset did not fall over is a gap in the list (1965-10-17, 1966-12-25 ...). So a page's offset is its
#: anchor's across the Sundays the list has, and the falls match the missing Sundays one for one where a gap holds both:
#: 1965-12-26 (-110/-111), 1966-12-25 and 1967-01-08 (-111/-112 at 1967-01-01), 1970-12-27, 1971-12-26, the three
#: 1974 Sundays (01-13, 01-27, 02-10: -117 to -120), 1978-03-26 and 04-02 (-128/-130), the strike's 50 (1978-12-03 to
#: 1979-11-11: -130 to -180, so 1979-11-18 is 1012 + 1 = 1013). NOT bridged, for want of one count: 1976-02-01 to
#: 1978-01-08 (eight Sundays missing, seven falls: which one is only a gap in the list is unknown, 89 pages print no
#: number; FALL_FIX 1 (fall_number): 1977-06-26..12-11 (-126: no Sunday missing, the two missing after it carry the two falls to -128) and 1979-12-30..1980-03-16 (-180 at both ends) are numbered from the anchors either side; ANCHOR_FIX 2: 1977-02-13..06-19 at -126, the stretch whose first, middle and last own titles ("MEPHISTO No. 923 Across", 930, 941) three readers each
#: (the page-sized OCR and the title line cut out at 3x by the fine-tuned and the stock model) spell at -126, no page in it (or before the next fall) printing
#: a number above that offset, and no Sunday missing from the list inside it), 1979-12-23 to 1980-03-23 (-180 or -181: the page of 1980-03-23 and the pages after it disagree by one). ANSWERS_FIX: 1980-03-23's -180 holds to 1981-04-19 (34 pages' entry forms "Solutions addressed to Mephisto Crossword N" give -180, one -181; the -181 was each page's title over LAST week's answers), the offset falling over the Sunday 1981-04-26 the list lacks.
ANCHOR_BRIDGES = (
    ("1965-09-27", "1965-12-19", -110), ("1966-01-02", "1966-10-08", -111), ("1967-01-01", "1967-01-28", -112),
    ("1969-04-06", "1969-04-19", -112), ("1969-05-25", "1969-06-01", -115), ("1970-12-14", "1970-12-26", -115),
    ("1971-01-03", "1971-01-09", -116), ("1971-11-15", "1971-12-25", -116), ("1971-12-27", "1972-01-08", -117),
    ("1973-11-26", "1974-01-12", -117), ("1978-01-01", "1978-03-25", -127), ("1978-04-09", "1978-11-26", -129),
    ("1979-11-18", "1979-12-22", -179), ("1980-03-30", "1981-04-19", -180), ("1981-05-03", "1981-05-16", -181),
    ("1977-01-09", "1977-12-11", -125),
)


#: Bumped when the filed series' brackets number pages (BRACKET_FIX 1): tools/data/mephisto_bracket.json names the
#: refused pages that now read, read again once.
BRACKET_FIX = 1
BRACKET_FILE = ROOT / "tools" / "data" / "mephisto_bracket.json"
#: [date, offset] of the pages the Gale list titled or whose own text/citation printed a number (the filed series), one
#: per date, with the offset (number less week(date)) only ever falling, a skipped week at a time: the longest run of
#: them that never rises (a misread such as 1968-03-03's 409 for 470 is out), the OFFSET_RUNS ends added, a page a run
#: contradicts or a renumbering (ANSWERS_FIX, RUN_FIRST_FIX) still due left out. Built from the ledger once, committed.
ANCHORS_FILE = ROOT / "tools" / "data" / "mephisto_anchors.json"
_BRACKET = {}


def bracket_names():
    """The bare GALE_*.pdf names whose number BRACKET_FIX gives (a committed list nothing writes)."""
    if "names" not in _BRACKET:
        try:
            _BRACKET["names"] = frozenset(json.loads(BRACKET_FILE.read_text()))
        except (OSError, ValueError):
            _BRACKET["names"] = frozenset()
    return _BRACKET["names"]


def bracket_number(day, anchors=None):
    """The number of the Sunday `day` when the filed series brackets it: the nearest anchor before it and the nearest
    after it hold ONE offset, and the offset only ever falls (a skipped week at a time), so none fell between them and
    the page is week(day) + that offset, whatever it prints. Not given when an offset run holds `day` at another
    offset (the run's pages, not the bracket, say where it fell) or when the two anchors differ."""
    if anchors is None:
        if "anchors" not in _BRACKET:
            try:
                _BRACKET["anchors"] = [(a, o) for a, o in json.loads(ANCHORS_FILE.read_text())]
            except (OSError, ValueError):
                _BRACKET["anchors"] = []
        anchors = _BRACKET["anchors"]
    iso = day.isoformat()
    before = [a for a in anchors if a[0] < iso][-1:]
    after = [a for a in anchors if a[0] > iso][:1]
    if not before or not after or before[0][1] != after[0][1]:
        return None
    if run_offset(day) not in (None, before[0][1]):
        return None
    return week(day) + before[0][1]


#: Bumped when fall_number numbers pages: tools/data/mephisto_falls.json names the refused pages it now numbers,
#: read again once (a committed list nothing writes: the pages fall_number gives a number with the fix on).
FALL_FIX = 1
#: Bumped when fall_checked numbers a page whose lone printed number is a misread far off its anchored offset (see
#: fall_checked), and refused UNCONFIRMED/UNNUMBERED rows are read again when a run, bridge or anchors now number them:
#: tools/data/mephisto_misread.json names those pages (a committed list nothing writes). The runFix/anchorFix/bridgeFix
#: re-dues of read_done only ever looked at UNNUMBERED rows, so an UNCONFIRMED page inside a run grown later (1979-11-25,
#: -180 printed at -180) was never read again.
MISREAD_FIX = 1
MISREAD_FILE = ROOT / "tools" / "data" / "mephisto_misread.json"
_MISREAD = {}


def misread_names():
    """The bare GALE_*.pdf names whose number MISREAD_FIX gives (a committed list nothing writes)."""
    if "names" not in _MISREAD:
        try:
            _MISREAD["names"] = frozenset(json.loads(MISREAD_FILE.read_text()))
        except (OSError, ValueError):
            _MISREAD["names"] = frozenset()
    return _MISREAD["names"]


FALL_FILE = ROOT / "tools" / "data" / "mephisto_falls.json"
_FALL = {}


def fall_names():
    """The bare GALE_*.pdf names whose number FALL_FIX gives (a committed list nothing writes)."""
    if "names" not in _FALL:
        try:
            _FALL["names"] = frozenset(json.loads(FALL_FILE.read_text()))
        except (OSError, ValueError):
            _FALL["names"] = frozenset()
    return _FALL["names"]


def sunday_anchors():
    """[(Sunday, offset)] sorted: the OFFSET_RUNS, RUN_BRIDGES and ANCHOR_BRIDGES ends (a first date moved on to the
    next Sunday, a last date back to the one before: the Sundays the offset is measured at) and the filed series'
    anchors (ANCHORS_FILE)."""
    if "sundays" not in _FALL:
        out = {}
        for a, b, o in (*OFFSET_RUNS, *RUN_BRIDGES, *ANCHOR_BRIDGES):
            first = datetime.date.fromisoformat(a)
            last = datetime.date.fromisoformat(b)
            first += datetime.timedelta(days=(6 - first.weekday()) % 7)
            last -= datetime.timedelta(days=(last.weekday() + 1) % 7)
            for d in (first, last):
                if d.weekday() == 6 and out.setdefault(d, o) != o:
                    out[d] = None
        try:
            for a, o in json.loads(ANCHORS_FILE.read_text()):
                d = datetime.date.fromisoformat(a)
                if out.setdefault(d, o) != o:
                    out[d] = None
        except (OSError, ValueError):
            pass
        _FALL["sundays"] = sorted((d, o) for d, o in out.items() if o is not None)
    return _FALL["sundays"]


def fall_number(day, anchors=None, listed=None):
    """The number of the Sunday `day` from the anchors either side of it when the Gale list's missing Sundays between
    them account for every fall of the offset. The offset (number less the week count) only falls, and only over a
    Sunday with no Mephisto, which the list then lacks (a list that lacks one more is a gap in it). So when the
    nearest anchor before `day` and the nearest after it hold one offset none fell between them, and when they differ
    by exactly as many as the list lacks Sundays between them every missing Sunday is a fall: `day` is the weekly count
    at the anchor's offset less the Sundays missing between the anchor and it. A stretch with more missing Sundays than
    falls (1976-02..1977-02: six missing, five falls) says nothing of where the extra one is a gap, so only the pages
    after its last missing Sunday (all falls behind them: the anchor after's offset) or before its first (none fallen:
    the anchor before's) are numbered, the pages between are None. Not given
    for a Sunday an offset run holds at another offset, or one the list itself lacks."""
    if anchors is None:
        anchors = sunday_anchors()
    if listed is None:
        listed = frozenset(docs_index()[0].values())
    if day in anchors_days(anchors) or not anchors or day.weekday() != 6:
        return None
    before = [a for a in anchors if a[0] < day][-1:]
    after = [a for a in anchors if a[0] > day][:1]
    if not before or not after:
        return None
    (d0, o0), (d1, o1) = before[0], after[0]
    if o0 < o1:
        return None
    missing = [d0 + datetime.timedelta(weeks=k) for k in range(1, (d1 - d0).days // 7)]
    missing = [m for m in missing if m not in listed]
    # FALL_FIX 1, general form: of the `o0 - o1` falls, those before `day` number at most the Sundays missing before it
    # and at least the falls the Sundays missing after it cannot carry; when a list lacks more Sundays than the offset
    # fell over (the extras are gaps in the list, which one is unknown) every page after the last missing Sunday still
    # sits at o1 and every page before the first at o0: the bounds meet only there (and where they all agree).
    falls = o0 - o1
    before_n = sum(1 for m in missing if m < day)
    after_n = len(missing) - before_n
    low, high = max(0, falls - after_n), min(falls, before_n)
    if falls > len(missing) or low != high:
        return None
    o = o0 - low
    if day not in listed or run_offset(day) not in (None, o):
        return None
    return week(day) + o


def fall_checked(day, text):
    """fall_number of `day` when the page's printed numbers (any inside RUN_RANGE) all sit at its offset or one or two
    below it (as run_number asks of a run's page), else None."""
    n = fall_number(day)
    if n is None:
        return None
    o = n - week(day)
    seen = {m - week(day) for m in printed_numbers(text)}
    seen = {x for x in seen if RUN_RANGE[0] <= x <= RUN_RANGE[1]}
    if len(seen) == 1 and all(abs(x - o) > RUN_AMBIGUOUS for x in seen):
        # MISREAD_FIX: one lone printed number further than RUN_AMBIGUOUS from an offset the anchors either side hold
        # (a rise, or a fall of weeks the list's missing Sundays do not allow) is no reading of this page's title: a
        # misread digit ("1283" for 1233). The anchors number the page; a number near the offset (a title over last
        # week's answers, a second printed number) or two printed numbers that differ still refuse it.
        return n
    if seen and (not any(x - o in RUN_NEAR for x in seen) or any(abs(x - o) <= RUN_AMBIGUOUS and x - o not in RUN_NEAR for x in seen)):
        return None
    return n


def anchors_days(anchors):
    return {a[0] for a in anchors}


def run_offset(day):
    """The offset (number less the week count) of OFFSET_RUNS, RUN_BRIDGES or ANCHOR_BRIDGES holding `day`, else None."""
    iso = day.isoformat()
    return next((o for a, b, o in (*OFFSET_RUNS, *RUN_BRIDGES, *ANCHOR_BRIDGES) if a <= iso <= b), None)


def anchored(day):
    """Whether `day` lies in an ANCHOR_BRIDGES stretch."""
    iso = day.isoformat()
    return any(a <= iso <= b for a, b, _ in ANCHOR_BRIDGES)


def bridged(day):
    """Whether `day` lies in a RUN_BRIDGES gap (not in an OFFSET_RUNS run of its own)."""
    iso = day.isoformat()
    return any(a <= iso <= b for a, b, _ in RUN_BRIDGES)


def run_number(day, text):
    """The number a Mephisto of `day` has inside an offset run, when the page's printed numbers (any inside
    RUN_RANGE) all sit at the run's offset or the one or two below it, and a single-date run's page prints its own."""
    o = run_offset(day)
    if o is None:
        return None
    seen = {n - week(day) for n in printed_numbers(text)}
    seen = {s for s in seen if RUN_RANGE[0] <= s <= RUN_RANGE[1]}
    # A misread number (-136, -109 against -115 ...) far off the run is ignored while another printed number sits at the
    # offset or one or two below it: the anchors either side hold the offset, which only falls. A number a few
    # weeks above or just under that window still refuses the page.
    if seen and (not any(s - o in RUN_NEAR for s in seen) or any(abs(s - o) <= RUN_AMBIGUOUS and s - o not in RUN_NEAR for s in seen)):
        return None
    if any(a == b == day.isoformat() for a, b, _ in OFFSET_RUNS) and o not in seen:
        return None
    return week(day) + o


_MEPH = r"m\w{2,5}s[tfl][oe]"
#: What a page before 1995 prints of its own number, as the OCR misreads the title ("Mophisto Crosaword No 826",
#: "SOLUTION TO MEPHISTO 1121" over last week's answers, "solutions to Mophiste 1122" over this week's entry form).
PRINTED_TITLE = re.compile(rf"\b{_MEPH}\W{{1,4}}cr\w{{3,8}}\W{{1,4}}n[o0]\W{{0,3}}(\d{{3,4}})\b", re.IGNORECASE)
PRINTED_SOLUTION = re.compile(rf"\b(so\w{{3,8}})\s+to\s+{_MEPH}\W{{0,3}}(\d{{3,4}})\b", re.IGNORECASE)
PRINTED_PLAIN = re.compile(rf"\b{_MEPH}\W{{0,3}}(\d{{3,4}})\b", re.IGNORECASE)


#: The clue list's own heading: the MEPHISTO banner is printed white on black, which the OCR does not read, and the
#: number stands on the Across heading's line under it ("ACROSS   No. 1007"). A solution's column heads the other way
#: round ("Solution to Mephisto No. 1006 Across:"), so the number after "Across" is this page's own puzzle's.
PRINTED_ACROSS = re.compile(r"\bacross\W{0,4}n[o0]\W{1,3}(\d{3,4})\b", re.IGNORECASE)


def heading_numbers(day, text, bounds=None):
    """The numbers a clue list of `day`'s page heads itself with (PRINTED_ACROSS) that can be a Mephisto's: their
    offset inside the titled neighbours' (offset_bounds) or RUN_RANGE short of them. The ordinary crossword's own
    "ACROSS No. 2794" beside it is far outside both."""
    lo, hi = bounds or offset_bounds(day) or RUN_RANGE
    text = re.sub(r"\s+", " ", text or "")
    return sorted({n for n in (int(m.group(1)) for m in PRINTED_ACROSS.finditer(text)) if lo <= n - week(day) <= hi})


def printed_numbers(text):
    """[Mephisto numbers the page's text gives for its own puzzle]: the title's, the plain "Mephisto N", one more than
    last week's "Solution to Mephisto N" and the same as the entry form's "Solutions to Mephisto N"."""
    text = re.sub(r"\s+", " ", text or "")
    out, taken = [], []
    for m in PRINTED_SOLUTION.finditer(text):
        taken.append(m.span())
        n = int(m.group(2))
        out.append(n if m.group(1).lower().endswith("s") else n + 1)
    for rx in (PRINTED_TITLE, PRINTED_PLAIN):
        for m in rx.finditer(text):
            if not any(a <= m.start() < b for a, b in taken):
                taken.append(m.span())
                # ANSWERS_FIX: a title heading the answers (wordplay notation follows) is last week's puzzle: own is one more.
                out.append(int(m.group(1)) + (rx is PRINTED_TITLE and answers_follow(text[m.end():])))
    return out


#: Wordplay notation a solutions column prints and a clue list does not: "NO-anag.-SCRIPT", "AIR-PORT", "Two mngs.",
#: "LEVER rev.", "hidden".
ANSWER_NOTATION = re.compile(r"\banag\b|\brev\b|\bmngs?\b|\bhidden\b|\b[A-Z]{2,}[-.][A-Z.]{2,}|\b[A-Z]{2,}-[a-z]{1,4}\b")
#: "Across" straight after the number: a heading over a column (the entry form's "Mephisto Crossword No 721, THE SUNDAY"
#: has none), however the OCR garbles the word.
ACROSS_HEAD = re.compile(r"\W{0,3}a\w{3,6}s\b", re.IGNORECASE)
#: How far after a title heading the notation is looked for (the heading stands over the first lines of the answers).
ANSWERS_WINDOW = 120
#: Bumped when printed_numbers takes a title over answers for last week's: tools/data/mephisto_answers_title.json names
#: the pages whose number that changes, read again once.
ANSWERS_FIX = 1
ANSWERS_FILE = ROOT / "tools" / "data" / "mephisto_answers_title.json"
_ANSWERS_NAMES = None
#: Bumped when number_of takes a measured run's offset over a page's own sure printed offset that differs from it
#: (see number_of): tools/data/mephisto_run_first.json names the "page printed" ledger rows whose number that changes.
RUN_FIRST_FIX = 1
RUN_FIRST_FILE = ROOT / "tools" / "data" / "mephisto_run_first.json"
_RUN_FIRST_NAMES = None


def run_first_names():
    """The bare GALE_*.pdf names whose number RUN_FIRST_FIX changes (a committed list nothing writes)."""
    global _RUN_FIRST_NAMES
    if _RUN_FIRST_NAMES is None:
        _RUN_FIRST_NAMES = gi.committed_names(RUN_FIRST_FILE)
    return _RUN_FIRST_NAMES


def answers_follow(rest):
    """Whether the text just after a "Mephisto Crossword No N Across" heading is a solutions column (wordplay
    notation within ANSWERS_WINDOW characters of its Across), so that N is the puzzle the answers solve, last week's."""
    head = ACROSS_HEAD.match(rest)
    return bool(head and ANSWER_NOTATION.search(rest[head.end():head.end() + ANSWERS_WINDOW]))


def answers_names():
    """The bare GALE_*.pdf names whose number ANSWERS_FIX changes (a committed list nothing writes)."""
    global _ANSWERS_NAMES
    if _ANSWERS_NAMES is None:
        _ANSWERS_NAMES = gi.committed_names(ANSWERS_FILE)
    return _ANSWERS_NAMES


def printed_offset(day, text, titled=None, near=()):
    """(offset, sure) the page's printed numbers give for a Mephisto of `day` before 1995, or None. Only an offset
    inside the titled neighbours' bounds counts; it is sure when two printed numbers agree on it or a page
    within weeks of this one (`near`: their offsets) has it too."""
    bounds = offset_bounds(day, titled)
    if not bounds:
        return None
    seen = {}
    for n in printed_numbers(text):
        o = n - week(day)
        if bounds[0] <= o <= bounds[1]:
            seen[o] = seen.get(o, 0) + 1
    twice = [o for o, k in seen.items() if k >= 2]
    if len(twice) == 1:
        return twice[0], True
    if len(seen) == 1:
        (o,) = seen
        return o, o in near
    return None


def near_offsets(day, rows, own=None):
    """The offsets the ledger rows `rows` (a page's own excluded) of the Mephisto dates within NEAR_DAYS of `day` hold:
    a numbered page's (not from the weekly count), or an unconfirmed page's `seen`."""
    out = set()
    for r in rows:
        if r.get("file") == own or not r.get("date"):
            continue
        d = datetime.date.fromisoformat(r["date"])
        if d == day or abs((d - day).days) > NEAR_DAYS:
            continue
        if r.get("number") and r.get("numberFrom") in ("docs title", "docs neighbours", "page heading", "page printed", "citation"):
            out.add(r["number"] - week(d))
        elif r.get("seen") is not None:
            out.add(r["seen"])
    return out


def number_of(cited, text, doc=None, near=()):
    """(number, where from) of a page: its titled neighbours' (docs_number, `doc` = (date, title number or None)
    the Gale page list gives), else the citation's, else the page's text ("Mephisto 2250"), else two more
    than the "Solution to Mephisto N" it prints; each checked against the weekly count (from 1995 on: before, the
    count runs two or three off and no number is taken but a titled one)."""
    day = cited[1]
    if doc:
        n = docs_number(doc[0], doc[1])
        if n:
            return n, "docs title" if n == doc[1] else "docs neighbours"
    if day < COUNT_FROM:
        # The clue list's own heading beats any offset. One far off the run its date is in is a misread digit
        # ("952" for 962): left to the readings below, which refuse or number the page by its run.
        head = heading_numbers(day, text)
        run = run_offset(day)
        if len(head) == 1 and (abs(head[0] - week(day) - run) <= RUN_AMBIGUOUS if run is not None
                               else head[0] - week(day) in near):
            return head[0], "page heading"
        # No titled neighbours agree: the page's own printed number, inside the neighbours' offsets and sure.
        got = printed_offset(day, text, None, near)
        n = run_number(day, text)
        if got and got[1] and n and week(day) + got[0] != n:
            # RUN_FIRST_FIX: the offset only falls, so inside a measured run (OFFSET_RUNS, bridged by RUN_BRIDGES or
            # ANCHOR_BRIDGES: an anchor at the same offset either side) a page's lone printed offset one above or below
            # it is its title over last week's answers (1980: -181 between -180 pages), not a rise or an early fall.
            # run_number only answers when every printed number sits at the run's offset or one or two under it.
            return n, "offset run"
        if got and got[1]:
            return week(day) + got[0], "page printed"
        if n:
            return n, "offset run"
        n = bracket_number(day)
        if not n:
            n = fall_checked(day, text)
            return (n, "missing Sundays") if n else (None, None)
        return n, "filed bracket"
    if checked(cited[0], day):
        return cited[0], "citation"
    for m in TITLE_NUMBER.finditer(text or ""):
        if not SOLUTION_TO.match(text[max(0, m.start() - 12):m.end()].strip()[-40:]) and checked(int(m.group(1)), day) \
                and "solution to" not in text[max(0, m.start() - 14):m.start()].lower():
            return int(m.group(1)), "page text"
    for m in SOLUTION_TO.finditer(text or ""):
        for step in (2, 1):
            if checked(int(m.group(1)) + step, day) and abs(int(m.group(1)) + step - estimate(day)) <= 1:
                return int(m.group(1)) + step, "solution printed"
    # No number printed: the weekly count itself, over the years the ledger's own numbers agree with it to the
    # week (every read page of 2001-2004 that gave a number, but a few misreads two off, has the count's).
    if COUNTED[0] <= day <= COUNTED[1]:
        return estimate(day), "weekly count"
    n = bracket_number(day)
    if n:
        return n, "filed bracket"
    # The anchors either side and the Sundays the list lacks between them (fall_checked) number a Sunday the weekly count
    # does not reach (COUNTED starts 1995-01-08: the offset fell to -189 over the two Sundays before 1995-01-01).
    n = fall_checked(day, text)
    return (n, "missing Sundays") if n else (None, None)


def page_files(saved=SAVED):
    return gale_read.page_files(saved)


def load_ledger(store=STORE):
    return gale_read.load_rows(Path(store) / LEDGER)


def append_row(row, store=STORE):
    gale_read.append_row(Path(store) / LEDGER, row)


#: What a page with no number the Gale list, its neighbours or its text give is refused with (from the docs-number
#: reading on) and what the 1,364 pages refused before it were (read again once, with the docs list).
UNNUMBERED = "no Mephisto number: no titled neighbours of the Gale list agree on it, none printed on the page"
#: A page whose one printed number sits inside its neighbours' offsets but no second reading agrees (yet).
UNCONFIRMED = "Mephisto number unconfirmed: the one number printed on the page agrees with no second reading"
STALE_UNNUMBERED = "no Mephisto number in the citation or the page text"


def now_titled(row):
    """Whether the Gale list's titles (docs_number) give the page of ledger row `row` a number now."""
    m = DOC_ID.search(str(row.get("file") or "").upper())
    dates, titled = docs_index()
    when = dates.get(m.group(0)) if m else None
    if not when or when >= COUNT_FROM:
        return False
    return docs_number(when, next((n for d, n in titled if d == when), None), titled) is not None


def gj_cap():
    import gale_jumbo_read as gj
    return gj.VLM_BLANKS


#: CUT_FIX 1: a page is filed only with a clue on every light and neither list cut at one edge (filing_faults): a page was
#: filed with up to two clues missing, and Nos 323 and 341 with their Down lines' ends cropped off. A page so held back,
#: or named in tools/data/mephisto_cut.json (filed short or cut before this; a committed list nothing writes), is read
#: once by each CUT_FIX.
CUT_FIX = 1
CUT_FILE = ROOT / "tools" / "data" / "mephisto_cut.json"
_CUT_NAMES = None


def cut_names():
    """The bare GALE_*.pdf names filed with a blank clue or a cut list."""
    global _CUT_NAMES
    if _CUT_NAMES is None:
        _CUT_NAMES = gi.committed_names(CUT_FILE)
    return _CUT_NAMES


#: The words that end no clue: a column cut at its edge stops on them ("come to the", "it's just an").
NEVER_ENDS = frozenset(["a", "an", "the", "and", "or", "my", "your", "their", "our"])
#: cut_columns: how many clues of one list, their printed counts lost, must end broken off for the list to be cut. Over
#: the 820 filed Mephistos (12-26) no whole list held two; the cut ones (Nos 323 and 341) held two and four.
CUT_BROKEN = 2


def broken_off(text):
    """Whether a clue's last word is one it cannot end on: a word of NEVER_ENDS, a lone letter, a word cut at a hyphen, or
    small letters that are no word. Punctuation after the word ends the clue."""
    words = re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)*", text or "")
    if not words or not text.rstrip().endswith((words[-1], words[-1] + "-")):
        return False
    word = words[-1]
    if text.rstrip().endswith("-") or word.lower() in NEVER_ENDS or len(word) == 1 and word.lower() not in ("a", "i"):
        return True
    if not word.islower() or "'" in word or "’" in word:
        return False
    import ocr_clues  # known(): the lexicon and the words clues use ("screenwriter", which the lexicon alone lacks)
    return not ocr_clues.known(word) and not ocr_clues.closed_compound(word)


def cut_columns(puzzle):
    """{entry id: why} of the lights of a scanned list (across or down) cut at one edge: at least half its clues lost
    the count printed at their end ("countFrom": "grid", or no text at all) and CUT_BROKEN or more of those end broken off.
    Every clue of the list with no printed count is named: a cut that fell between two words shows in none of them. A list
    whose counts alone were not read ends its clues on whole words, and is not named."""
    from groups import entry_id
    out = {}
    for way in ("across", "down"):
        entries = [e for e in puzzle.get("entries", ()) if e.get("direction") == way]
        lost = [e for e in entries if (e.get("clue") or {}).get("countFrom") == "grid"
                or not ((e.get("clue") or {}).get("text") or "").strip()]
        broken = [e for e in lost if broken_off((e.get("clue") or {}).get("text"))]
        if 2 * len(lost) < len(entries) or len(broken) < CUT_BROKEN:
            continue
        ends = ", ".join(repr(e["clue"]["text"][-14:]) for e in broken[:3])
        out.update({entry_id(e): f"its {way} list is cut at one edge: {len(lost)} of {len(entries)} clues lost their "
                                  f"counts, and clues end {ends}" for e in lost})
    return out


def filing_faults(puzzle):
    """{light: why} of the lights that keep the reading `puzzle` from being filed: no clue text, or a list cut at one edge
    (cut_columns)."""
    from groups import entry_id
    out = {entry_id(e): "no clue text" for e in puzzle["entries"] if not ((e.get("clue") or {}).get("text") or "").strip()}
    return {**out, **cut_columns(puzzle)}


def read_done(row, done=None):
    """Whether a ledger row is a verdict of this VERSION: a crashed attempt is not, so the page stays due. A page
    refused for want of a number before the Gale list's titles set it (STALE_UNNUMBERED) is read again once, and
    again at NUMBER_FIX (the titles grew, a misread title no longer breaks its neighbours, the page's printed
    number counts); a page whose one printed number (UNCONFIRMED) a page near it in `done` (the ledger) now
    holds too is read again."""
    if row and row.get("cutFix", 0) < CUT_FIX and row.get("version") == VERSION and not row.get("failed") \
            and (row.get("heldBack") or row.get("file") in cut_names()):
        return False
    if row and row.get("refused") == STALE_UNNUMBERED:
        return False
    if row and row.get("headingFix", 0) < HEADING_FIX and row.get("file") in heading_fix_names():
        return False  # numbered one low (or refused) before HEADING_FIX
    if gale_read.down_row(row):
        return False  # a VLM outage's row, not a verdict
    if gale_read.gate_due(row):
        return False  # its clues were refused at the write gate before the reader asked it (GATE_FIX)
    if row and row.get("refused") == UNNUMBERED and row.get("numberFix", 0) < NUMBER_FIX:
        # NUMBER_FIX 3 (run_number ignores a misread far off its run): only a page inside a run can read differently.
        if row.get("numberFix", 0) < 2 or (row.get("date") and run_offset(datetime.date.fromisoformat(row["date"])) is not None):
            return False
    if row and str(row.get("refused") or "").startswith("no Mephisto number"):
        if now_titled(row):
            # Refused before the Gale list (docs.json, which grows) titled the page or its neighbours: it does now.
            return False
        if row.get("runFix", 0) < RUN_FIX and row.get("date") and run_offset(datetime.date.fromisoformat(row["date"])) is not None:
            # Refused before the offset runs (OFFSET_RUNS) numbered the pages inside them: read again once.
            return False
        if row.get("countFix", 0) < COUNT_FIX and COUNTED[0].isoformat() <= (row.get("date") or "") <= COUNTED[1].isoformat():
            # Refused before the weekly count was taken for 1995-2000 as it is for 2001-04 (COUNTED).
            return False
        if row.get("bridgeFix", 0) < BRIDGE_FIX and row.get("date") and bridged(datetime.date.fromisoformat(row["date"])):
            # Refused before the gap between two anchors at one offset (RUN_BRIDGES) was numbered: read again once.
            return False
        if row.get("anchorFix", 0) < ANCHOR_FIX and row.get("date") and anchored(datetime.date.fromisoformat(row["date"])):
            # Refused before the weeks within reach of an anchor (ANCHOR_BRIDGES) were numbered: read again once.
            return False
    if row and row.get("refused") == UNCONFIRMED and done is not None and row.get("seen") is not None \
            and row.get("date") and row["seen"] in near_offsets(datetime.date.fromisoformat(row["date"]),
                                                                 done.values(), row.get("file")):
        return False
    if row and row.get("numberFrom") in ("solution printed", "page text") and (row.get("date") or "9") < COUNT_FROM.isoformat():
        # A number read off the page before 1995 ran one or two off Gale's own titles (1988-02-07 is 1435, read 1434).
        return False
    if row and str(row.get("refused") or "").startswith("grid unread") and row.get("gridFix", 0) < GRID_FIX:
        # Refused before the comb search (comb_lattices) found grids printed with dotted thin rules: read again once.
        return False
    if row and str(row.get("refused") or "").startswith("no clue list") and row.get("bareFix", 0) < BARE_FIX:
        # Refused before the lists' bare clue numbers (1995-99 print "5 Cry echoed", no stop) and unread headings
        # were put in the form the Listener's readers open on (bare_mended).
        return False
    if row and str(row.get("refused") or "").startswith("no clue list") and row.get("wrapFix", 0) < WRAP_FIX \
            and (row.get("date") or "9") <= WRAP_TO:
        # Refused before the grid-wrapping lists of 1960-64 were cut and stacked (wrapped_block).
        return False
    if row and row.get("refused") == "no reading parses" and row.get("listsFix", 0) < LISTS_FIX:
        # Refused before the lists' cut stopped at the Solution heading, the Bookwise heading or the gap under the
        # lists (lists_cut): the cut ran on into the page's articles.
        return False
    if row and row.get("refused") == "no reading parses" and row.get("headFix", 0) < HEAD_FIX \
            and (row.get("date") or "0") >= "1989":
        # Refused before a heading wrapped over two lines ("Solution" / "to Mephisto N") stopped the lists' cut.
        return False
    if row and row.get("leftFix", 0) < LEFT_FIX and (row.get("date") or "9") <= WRAP_TO and (
            str(row.get("refused") or "").startswith(("no clue list", "grid unread")) or row.get("refused") == "no reading parses"):
        # Refused before the lists printed left of the grid (left_cut) were cut.
        return False
    if row and str(row.get("refused") or "").startswith("no clue list") and row.get("downFix", 0) < DOWN_FIX \
            and "1950" <= (row.get("date") or "9") < "1990":
        # Refused before the Down heading the OCR never read beside the grid was placed (missing_down).
        return False
    if row and not row.get("whole") and "1-down" in (row.get("blank") or ()) and row.get("tailFix", 0) < TAIL_FIX:
        # Read before the Down clues at the left column's foot, under no heading the OCR read, were found (headless_tail).
        return False
    if row and not row.get("whole") and row.get("blank") and row.get("columnFix", 0) < COLUMN_FIX \
            and row.get("version") == VERSION and not row.get("refused"):
        # Read with the clue columns cut at numbers inside a clue's lines (column_lefts): the VLM saw a fragment.
        return False
    if row and row.get("midFix", 0) < MID_FIX and row.get("version") == VERSION and not row.get("whole") \
            and "1950" <= (row.get("date") or "9") < "1990" and (
            row.get("refused") == "no reading parses" or (not row.get("refused") and len(row.get("blank") or ()) >= 4)):
        # Read with the wrapped lists' second column cut through its clue numbers (column_split).
        return False
    if row and row.get("solutionFix", 0) < SOLUTION_FIX and row.get("version") == VERSION and not row.get("whole") \
            and "1955" <= (row.get("date") or "9") < "1980" and (
            row.get("refused") == "no reading parses" or (not row.get("refused") and len(row.get("blank") or ()) >= 4)):
        # Read with the wrapped lists' Down column running on into last week's solution notes (solution_stop).
        return False
    if row and row.get("headRowFix", 0) < HEAD_ROW_FIX and row.get("version") == VERSION and not row.get("whole") \
            and "1960" <= (row.get("date") or "9") <= WRAP_TO and (
            row.get("refused") in ("no reading parses", "no clue list on the page")
            or (not row.get("refused") and len(row.get("blank") or ()) >= 4)):
        # Read with the first clue line under a heading sliced and the notes box in the Down strip (left_block).
        return False
    if row and row.get("latticeFix", 0) < LATTICE_FIX and row.get("version") == VERSION and not row.get("whole") \
            and "1955" <= (row.get("date") or "9") < "1970" and (
            row.get("refused") in ("no reading parses", "no clue list on the page")
            or (not row.get("refused") and len(row.get("blank") or ()) >= 4)):
        # Read with the grid's lattice a pitch off (its last rule a text line's) or laid on text lines (LATTICE_FIX 1).
        return False
    if row and row.get("vlmAllFix", 0) < VLM_ALL_FIX and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("vlmColumns") and "1955" <= (row.get("date") or "9") < "1990" \
            and len(row.get("blank") or ()) > gj_cap():
        # Read with more blank lights than the VLM's cap, so its columns were never asked (VLM_ALL_FIX 1).
        return False
    if row and (row.get("enumFix", 0) < ENUM_FIX or row.get("downGap", 0) < DOWN_GAP) \
            and row.get("version") == VERSION and not row.get("whole") \
            and "1960" <= (row.get("date") or "9") < "1980" and row.get("refused") in (
                "no reading parses", "no clue list on the page"):
        # Refused before missing_down placed the Down heading the OCR garbled when no enumeration marks the Across foot
        # (ENUM_FIX), or read as a lone garbled word or dropped on an empty line above the first Down number (DOWN_GAP).
        return False
    if row and row.get("vlmMissFix", 0) < VLM_MISS_FIX and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and not row.get("vlmColumns") \
            and 4 <= len(row.get("blank") or ()) <= VLM_ALL:
        # Read with blank lights and no VLM column asked: the VLM was spooled or down mid-read (VLM_MISS_FIX 1).
        return False
    if row and row.get("stripFix", 0) < STRIP_FIX and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("vlmColumns") and len(row.get("blank") or ()) >= 4:
        # Read with the VLM's columns laid only where the page-sized OCR spelt them, 4+ lights blank (STRIP_FIX 1).
        return False
    if row and row.get("priorFix", 0) < PRIOR_FIX and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and "1955" <= (row.get("date") or "9") < "1975" \
            and len(row.get("blank") or ()) >= 4 and "no clue read for it" in (row.get("why") or {}).values():
        # Read with the lists' cut run on past last week's "Mephisto Crossword No N Across" answers (PRIOR_FIX 1).
        return False
    if row and row.get("hangFix", 0) < HANG_FIX and row.get("version") == VERSION and not row.get("whole") \
            and "1960" <= (row.get("date") or "9") < "1990" and row.get("refused") in (
                "no reading parses", "no clue list on the page"):
        # Refused with the Across/Down headings hanging in the margin on their first clue's line (HANG_FIX 1).
        return False
    if row and row.get("downLeft", 0) < DOWN_LEFT and row.get("version") == VERSION and not row.get("refused") \
            and not row.get("failed") and row.get("file") in down_left_names():
        return False  # read before a DOWN list's hanging lines were cut at the column's edge (DOWN_LEFT)
    if row and row.get("leftGap", 0) < LEFT_GAP and row.get("version") == VERSION and not row.get("whole") \
            and "1960" <= (row.get("date") or "9") < "1970" and row.get("refused") in (
                "no reading parses", "no clue list on the page"):
        # Refused with the lists left of the grid not cut: the Across heading out or lower than left_cut looked, or the
        # Down heading garbled (LEFT_GAP 1).
        return False
    if row and row.get("strayFix", 0) < STRAY_FIX and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and "1955" <= (row.get("date") or "9") < "1980" \
            and len(row.get("blank") or ()) >= 2:
        # Read with a stray number in the Across list taken for the Down list's head (STRAY_FIX 1).
        return False
    if row and row.get("gapFix", 0) < GAP_FIX and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and "1955" <= (row.get("date") or "9") < "1980" \
            and len(row.get("blank") or ()) >= 4 and "no clue read for it" in (row.get("why") or {}).values():
        # Read with the lists' cut run on over the gap before the entry rules that open the Across list (GAP_FIX 1).
        return False
    if row and row.get("aboveFix", 0) < ABOVE_FIX and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and "1955" <= (row.get("date") or "9") < "1980" \
            and len(row.get("blank") or ()) >= 4 and "no clue read for it" in (row.get("why") or {}).values():
        # Read with the lists printed above the grid not cut (ABOVE_FIX 1).
        return False
    if row and row.get("sideFix", 0) < SIDE_FIX and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and "1989" <= (row.get("date") or "0") < "2005" \
            and len(row.get("blank") or ()) >= 4 and "no clue read for it" in (row.get("why") or {}).values():
        # Read with the Down list beside the grid (right of it, the Across list under it) left out of the lists' cut
        # (SIDE_FIX 1).
        return False
    if row and row.get("sideTail", 0) < SIDE_TAIL and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("file") in side_tail_names():
        # Read with the Across list's last clues above the Down heading right of the grid left out of the Down strip
        # (SIDE_TAIL 1): only the pages whose strip the fix changes (tools/data/mephisto_side_tail.json).
        return False
    if row and row.get("splitFix", 0) < SPLIT_FIX and row.get("version") == VERSION and not row.get("refused") \
            and not row.get("failed") and row.get("file") in split_fix_names():
        # Read with the Down column's numbered lines run into the Across column's (SPLIT_FIX 1), the clues cut short of
        # their last line, whole or not: only the pages in tools/data/mephisto_split_fix.json (3+ filed clues with no count read).
        return False
    if row and row.get("vlmGrid", 0) < VLM_GRID and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("file") in vlm_grid_names():
        # Read before a page's grid was set again by the VLM reply's counts (VLM_GRID 1): only the pages whose
        # grid the fix changes (tools/data/mephisto_vlm_grid.json).
        return False
    if row and row.get("headingGap", 0) < HEADING_GAP and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("file") in heading_gap_names():
        # Read with the wrapped lists' cut stopped at the gap before the Across heading under the grid (HEADING_GAP 1):
        # only the pages whose cut the fix changes (tools/data/mephisto_heading_gap.json).
        return False
    if row and row.get("leftTitle", 0) < LEFT_TITLE and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("failed") and row.get("file") in left_title_names():
        # Read with the Across heading the OCR never read set under the title, the lists left of the grid (LEFT_TITLE 1):
        # only the pages whose cut the fix changes (tools/data/mephisto_left_title.json).
        return False
    if row and row.get("aboveWide", 0) < ABOVE_WIDE and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("failed") and row.get("file") in above_wide_names():
        # Read with the lists set in several page columns above and beside the grid cut (ABOVE_WIDE 1): only the pages whose
        # cut the fix changes (tools/data/mephisto_above_wide.json).
        return False
    if row and row.get("wideBelow", 0) < WIDE_BELOW and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("failed") and row.get("file") in wide_below_names():
        # Read with the lists standing wider than the grid under it cut out to their clue numbers (WIDE_BELOW 1): only the
        # pages whose cut the fix changes (tools/data/mephisto_wide_below.json).
        return False
    if row and row.get("tallHead", 0) < TALL_HEAD and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("failed") and row.get("file") in tall_head_names():
        # Read with the lists' cut ended at a tall Across/Down heading box (TALL_HEAD 1): only the pages whose cut the fix
        # changes (tools/data/mephisto_tall_head.json).
        return False
    if row and row.get("leadFix", 0) < LEAD_FIX and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("file") in lead_fix_names():
        # Read with the Across list's last clues under the solution's heading left out of the block, a headless Down strip
        # at the left column's foot (LEAD_FIX 1): only the pages whose block the fix changes (tools/data/mephisto_lead_fix.json).
        return False
    if row and row.get("columnStop", 0) < COLUMN_STOP and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("file") in column_stop_names():
        # Read with the lists' cut stopped at a solution heading in the right column, the left column's last clues under
        # it lost (COLUMN_STOP 1): only the pages whose cut the fix changes (tools/data/mephisto_column_stop.json).
        return False
    if row and row.get("noList", 0) < NO_LIST and row.get("version") == VERSION and not row.get("whole") \
            and str(row.get("refused") or "").startswith("no clue list") and row.get("file") in no_list_names():
        # Refused "no clue list" by an older cut: the present cut's block holds an Across/Down heading or a numbered column
        # (the refusal's own test, gale_listener.read_page), so the page reads again once (NO_LIST 1, tools/data/mephisto_no_list.json).
        return False
    if row and row.get("noParse", 0) < NO_PARSE and row.get("refused") == "no reading parses" and row.get("file") in no_parse_names():
        # Refused "no reading parses" by an older cut that the present cut's block reads past (NO_PARSE 1, tools/data/mephisto_no_parse.json).
        return False
    if row and row.get("formFix", 0) < FORM_FIX and row.get("file") in form_fix_names():
        # Cut at the entry form's word "solution" with no clue under it (FORM_FIX 1): only the pages the fix changes.
        return False
    if row and row.get("headlessFix", 0) < HEADLESS_FIX and row.get("file") in headless_fix_names():
        # Read with the Across heading put over the whole ragged left column's first number (HEADLESS_FIX 1): only the
        # pages the fix changes.
        return False
    if row and row.get("listenerFix", 0) < LISTENER_FIX and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("file") in listener_fix_names():
        # Read before the Listener's readers laid a blank light the clue its own OCR line spells out in an uncounted list
        # (LISTENER_FIX 1): only the pages the present readers leave fewer blank (tools/data/mephisto_listener_fix.json).
        return False
    if row and row.get("numberedCut", 0) < NUMBERED_CUT and row.get("file") in numbered_cut_names():
        # Cut at the page's numbered columns, the old cut holding no clue-numbered line (NUMBERED_CUT 1): only the pages
        # the fix changes (tools/data/mephisto_numbered_cut.json).
        return False
    if row and row.get("barWindow", 0) < BAR_WINDOW and row.get("file") in bar_window_names():
        # Refused "grid unread" with the lattice on the block beside the grid (BAR_WINDOW 1): only the pages the fix reads.
        return False
    if row and row.get("barPitch", 0) < BAR_PITCH and row.get("file") in bar_pitch_names():
        # Read with the pitch across the grid fitted to the long bars alone, so one-cell bars at the edges were lost, and
        # a count both readers printed short of the light was overruled by the grid's (BAR_PITCH 1): only the pages
        # whose filed clue took a grid count over a printed short one (tools/data/mephisto_bar_pitch.json).
        return False
    if row and row.get("bracketFix", 0) < BRACKET_FIX and row.get("file") in bracket_names():
        # Refused for want of a number the filed series' bracket gives (BRACKET_FIX 1): only the pages it numbers.
        return False
    if row and row.get("fallFix", 0) < FALL_FIX and row.get("file") in fall_names():
        # Refused for want of a number the missing Sundays between two anchors give (FALL_FIX 1): only the pages it numbers.
        return False
    if row and row.get("fallFix", 0) < FALL_FIX and str(row.get("refused") or "").startswith("no Mephisto number:") \
            and row.get("date") and fall_number(datetime.date.fromisoformat(row["date"])) is not None:
        # Refused for want of a number the anchors either side and the Sundays the list lacks between them now give, read
        # before FALL_FIX or before the anchors grew (a computed list, so it follows them: no committed names to rebuild).
        # Pages whose missing Sundays outnumber the falls (1976-02-22..12-12) stay None in fall_number, so stay refused.
        return False
    if row and row.get("misreadFix", 0) < MISREAD_FIX and row.get("file") in misread_names():
        # Refused UNCONFIRMED with a lone printed number the anchors, a run or a bridge now settle (MISREAD_FIX 1): only
        # the pages it numbers.
        return False
    if row and row.get("wideRefit", 0) < WIDE_REFIT and row.get("file") in wide_refit_names():
        # Refused "grid unread" with the lattice a cell or two off along the page (WIDE_REFIT 1): only the pages the fix reads.
        return False
    if row and row.get("answersFix", 0) < ANSWERS_FIX and row.get("file") in answers_names():
        # Numbered from a title over last week's answers, one low (ANSWERS_FIX 1): only the pages the fix renumbers.
        return False
    if row and row.get("runFirstFix", 0) < RUN_FIRST_FIX and row.get("file") in run_first_names():
        # Numbered from a lone printed offset a measured run contradicts (RUN_FIRST_FIX 1): only the pages it renumbers.
        return False
    if row and row.get("swapDir", 0) < SWAP_DIR and row.get("file") in swap_dir_names():
        # Read with a clue under the wrong list's heading left off the light of its number in the other direction
        # (SWAP_DIR 1): only the pages the fix changes (tools/data/mephisto_swap_dir.json).
        return False
    if row and row.get("lowTrial", 0) < LOW_TRIAL and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("file") in low_trial_names():
        # Read before the trial reads were tried on a page left 1-3 blank (LOW_TRIAL 1): only the pages the trial
        # changes (tools/data/mephisto_low_trial.json).
        return False
    if row and row.get("regroupFix", 0) < REGROUP and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("file") in regroup_names():
        # Read before a clue line under the wrong list's heading was moved to the list of its number's light (REGROUP 1):
        # only the pages the fix changes (tools/data/mephisto_regroup.json).
        return False
    if row and row.get("readTrial", 0) < READ_TRIAL and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("file") in read_trial_names():
        # Read with a cut feature (side_tail, numbered_cut) that left more lights blank than the page's earlier read
        # (READ_TRIAL 1): only the pages the trial changes (tools/data/mephisto_read_trial.json).
        return False
    if row and row.get("alignedEdge", 0) < ALIGNED_EDGE and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("file") in aligned_edge_names():
        # Read with the Down strip stitched at the median of the numbers right of the Across column, stray digits pulling it
        # off the column (ALIGNED_EDGE 1): only the pages the trial changes (tools/data/mephisto_aligned_edge.json).
        return False
    if row and row.get("numberless", 0) < NUMBERLESS and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("file") in numberless_names():
        # Read before a clue with no number was laid on the light its numbered neighbours leave it (NUMBERLESS 1): only the
        # pages the trial changes (tools/data/mephisto_numberless.json).
        return False
    if row and row.get("keepBest", 0) < KEEP_BEST and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("file") in keep_best_names():
        # Last read left more lights blank than an earlier read of the same grid (KEEP_BEST 1): only the pages named in
        # tools/data/mephisto_keep_best.json; the read now keeps the earlier row when it still beats the new one.
        return False
    if row and row.get("renumber", 0) < RENUMBER and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("file") in renumber_names():
        # Read before a clue laid under an id the grid has no light for was laid on the free light its neighbours bound
        # (RENUMBER 1): only the pages the trial changes (tools/data/mephisto_renumber.json).
        return False
    if row and row.get("renumberGap", 0) < RENUMBER_GAP and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("file") in renumber_gap_names():
        # Read before a run of misnumbered clues was laid on the free lights between its neighbours when the run and the lights
        # differ in length (RENUMBER_GAP 1): only the pages named in tools/data/mephisto_renumber_gap.json.
        return False
    import gale_jumbo_read as gj
    if row and row.get("version") == VERSION and (gj.dispute_due(row) or gj.lost_short_due(row)):
        # Read before a disputed word's clue was read again in its own band (gale_jumbo_read.DISPUTE_FIX 1), as TLS and Jumbo are.
        return False
    if row and row.get("lostMany", 0) < LOST_MANY and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("file") in lost_many_names():
        # Read before a blank light of a page with its lists found was read again in its own band (LOST_MANY 1): only the
        # pages the fix changes (tools/data/mephisto_lost_many.json).
        return False
    if row and row.get("gapClue", 0) < GAP_CLUE and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("file") in gap_clue_names():
        # Read before a blank light whose number no line opens on was asked of the strip between its bounding numbers
        # (GAP_CLUE 1): only the pages named in tools/data/mephisto_gap_clue.json.
        return False
    if row and row.get("gapEdge", 0) < GAP_EDGE and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("file") in gap_edge_names():
        # Read before a blank light past a column's first or last numbered line was asked of the strip beyond it (GAP_EDGE 1):
        # only the pages named in tools/data/mephisto_gap_edge.json.
        return False
    if row and row.get("riseFix", 0) < RISE_FIX and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and "1960" <= (row.get("date") or "9") < "1980" \
            and len(row.get("blank") or ()) >= 2 and "no clue read for it" in (row.get("why") or {}).values():
        # Read with the wrapped lists' right column cut at the grid's top, its first Across clues above it lost (RISE_FIX 1).
        return False
    if row and row.get("windowFix", 0) < WINDOW and row.get("version") == VERSION and not row.get("whole") \
            and not row.get("refused") and not row.get("failed") and row.get("file") in window_names():
        # Read before a page whose lists parsed to under half its lights' clues was tried with the lists looked for over
        # the whole page outside the grid (WINDOW 1): only the pages named in tools/data/mephisto_window.json.
        return False
    if row and row.get("windowRead", 0) < WINDOW_READ and __import__("gale_jumbo_read").window_refused(row.get("refused")) and not row.get("failed"):
        # Refused "no reading parses" before the lists were looked for over the whole page outside the grid (WINDOW_READ 1;
        # gale_jumbo_read.window_retry, shared with the Jumbo and TLS readers).
        return False
    if gale_read.unreadable_due(row):
        return False  # left unfiled for a doubtful clue (gale_jumbo_read.UNREADABLE_FIX)
    if column_foot_due(row):
        return False  # its lists' left column was sliced at last week's answers' heading (COLUMN_FOOT 1)
    if lists_due(row):
        return False  # read before the lists' columns were followed past an article and over their breaks (LISTS_READ 1)
    if printed_due(row):
        return False  # read before the VLM's agreeing spelling of a word the lexicon lacks was kept (PRINTED_FIX 1)
    return gale_read.standing(row, VERSION)


#: PRINTED_FIX 1 (gale_jumbo_read.PRINTED_FIX, which the Jumbo already has: the Mephisto and TLS readers never passed
#: vlm_mended its `printed` dict, so the VLM's agreeing spelling of a word the lexicon lacks was dropped): a clue
#: whose word ocr_clues.suspect refuses but the VLM's reply spells letter for letter as the vote does (the clue the VLM reads
#: under the light's number, the page's own but for spelling, its count the light's) is kept as printed (`asPrinted`).
#: A Mephisto prints rare words and names by design, so the lexicon lacks them most. Due again: a page the VLM was asked,
#: left not whole with no blank light and a clue fa.suspect refuses (the row's `unfit` names "N-dir: suspect"), read before.
PRINTED_FIX = 1


#: LISTS_READ 1: the lists of a page set over three columns were half lost: a second column's first clue above the heading's
#: line, the clue broken over two columns, the Down heading beside another column's prose, an article read on as clues
#: (gale_listener.column_top, broken_tail, column_head, articles), a RapidOCR column of bare numbers (bare_stops), and the
#: broken clue's end over the strip right of the grid (tail_end). Due again: every page read before it that a blank light
#: keeps from whole; the page's own row says so, no list or year.
LISTS_READ = 1


def lists_due(row):
    """Whether a ledger row is an incomplete page read before LISTS_READ: its lists found, a light left blank."""
    return bool(row) and row.get("version") == VERSION and row.get("listsRead", 0) < LISTS_READ \
        and not row.get("whole") and not row.get("refused") and not row.get("failed") and bool(row.get("lights")) and bool(row.get("blank"))


def printed_due(row):
    """Whether a ledger row is a page read before PRINTED_FIX whose one fault is a suspect word: not whole, no blank
    light, the VLM asked its columns, an `unfit` entry naming a suspect clue."""
    return bool(row) and row.get("version") == VERSION and row.get("printedFix", 0) < PRINTED_FIX \
        and not row.get("whole") and not row.get("refused") and not row.get("failed") and not row.get("blank") \
        and bool(row.get("vlmColumns")) \
        and any(isinstance(e, str) and e.endswith(": suspect") for e in row.get("unfit") or ())


def plan(saved=SAVED, store=STORE):
    """One unit per saved page not read at VERSION (or whose last attempt crashed), newest first. The folder is
    listed each call: the fetch is still adding pages."""
    rows = load_ledger(store)
    return gale_read.plan_pages(PREFIX, page_files(saved), lambda n: read_done(rows.get(n), rows), lambda n: due_reason(rows.get(n)),
        filed=gale_read.filed_whole(SERIES, Path(store) / LEDGER))


def due_reason(row):
    """Why plan reads a page (gale_read.due_reason)."""
    return gale_read.due_reason(row, VERSION)


# ------------------------------------------------------------ the grid

def long_rules(ink, share=RULE_SHARE):
    """[(y, x0, x1)] of the long horizontal rules of `ink` (a boolean page): each run of rows (a rule's, a
    bar's thickness) holding a horizontal run of `share` of the width at least, its centre row and the run's ends."""
    import numpy as np
    import listener_grid as lg
    h, w = ink.shape
    long = lg.runs_at_least(ink, max(45, int(share * w)), 1)
    rows = np.flatnonzero(long.any(1))
    out, group = [], []
    for y in list(rows) + [None]:
        if group and (y is None or y - group[-1] > 3):
            ends = []
            for r in group:
                at = np.flatnonzero(long[r])
                # the longest unbroken stretch of the row
                cut = np.flatnonzero(np.diff(at) > 1)
                starts = np.r_[at[0], at[cut + 1]]
                stops = np.r_[at[cut], at[-1]]
                k = int(np.argmax(stops - starts))
                ends.append((int(starts[k]), int(stops[k])))
            out.append(((group[0] + group[-1]) / 2, int(np.median([e[0] for e in ends])),
                        int(np.median([e[1] for e in ends]))))
            group = []
        if y is not None:
            group.append(int(y))
    return out


#: A cell side is a bar when its ink is this share of the pitch wide.
BAR_WIDTH = 0.1
#: The lights a Mephisto's grid has (the clue counts read run 32-36).
LIGHTS = (24, 46)
#: Lines of a lattice that must be found of its 13 (the thin rules are printed broken).
MATCHED = 11
#: Lines wanted when too few rules are unbroken for MATCHED, and the share of the width then taken for a rule.
FEW_MATCHED = 8
SHORT_RULE_SHARE = 0.07
#: A cell's pitch is within these many pixels (a page scans at ~97 px a cell; the later pages are smaller).
PITCH = (24, 400)
#: 1 ranks lattices of equal matches by how near their lines lie to the rules (0 = the old order).
LATTICE_FIX = 1
#: VLM_ALL_FIX 1: the VLM is asked a page's clue columns whatever the count of blank lights (the jumbo cap of 16 left
#: 1955-89 wrapped pages with 17-40 blank lights unasked: 328 rows). It reads whole columns, so the ask count is the
#: columns', not the lights'; vlm_laid still lays only a clue whose count fills the light.
VLM_ALL_FIX = 1
#: VLM_MISS_FIX 1: a page read while the VLM spooled or lost its asks (vlm_mended swallows that RuntimeError and reads on
#: without) was recorded done with no VLM column asked: 304 of the 1955-79 pages with 4+ blank lights "no clue read for it"
#: (their strips exist now). read_unit now guards the row (scan_queue.vlm_guard); those rows are read again once.
VLM_MISS_FIX = 1
#: STRIP_FIX 1: the VLM's column replies laid too few clues on the pages still 4+ blank after them (319 rows): its words
#: must be spelt in the page-sized OCR reading, which dropped runs of lines the VLM read whole (1972-10-22: 13-18
#: across read, nothing laid). vlm_mended(strip_ocr) adds the OCR of each strip as the VLM saw it as a second reader.
STRIP_FIX = 1
#: ENUM_FIX 1: missing_down places the Down heading above the first Down clue when the OCR read no enumeration on the
#: last Across clue's lines (1970-73 wrapped pages, refused no reading parses / no clue list); those rows are read again.
ENUM_FIX = 1
#: DOWN_GAP 1: missing_down also finds the Down heading as a lone garbled word ("own") in the column or as the empty line
#: above a first Down number the OCR misread (1970s pages' Across carried on right of the grid); refused rows read again.
DOWN_GAP = 1
VLM_ALL = 48
#: Fewest lights either way of a Mephisto's grid (they run 14-24 each way); a lattice reading fewer is held back.
LOPSIDED = 8
LOPSIDED_READS = []


def lattice_1d(pos, lo=PITCH[0], hi=PITCH[1], need=MATCHED):
    """(positions, count) of 13 evenly spaced lines among `pos` (centres of rules found along one axis): the
    pair of them 12 pitches apart (a pitch in lo..hi) that the most others lie within 15% of a pitch of the
    lattice between; the lattice refitted to the ones matched. None when fewer than `need` are matched."""
    got = lattices_1d(pos, lo, hi, need, limit=1)
    return (got[0], len(pos)) if got else None


def lattices_1d(pos, lo=PITCH[0], hi=PITCH[1], need=MATCHED, limit=6):
    """[positions] of up to `limit` different lattices of 13 evenly spaced lines among `pos`, best first (see
    lattice_1d for one): the same lattice (its first line within a pitch and its pitch within 10%) is kept once."""
    import numpy as np
    pos = sorted(pos)
    found = []
    for i, a in enumerate(pos):
        for b in pos[i + 1:]:
            p = (b - a) / CELLS
            if p < lo:
                continue
            if p > hi:
                break
            hits = []
            for k in range(CELLS + 1):
                at = a + k * p
                near = min(pos, key=lambda v: abs(v - at))
                if abs(near - at) <= 0.15 * p:
                    hits.append((k, near))
            # The widest pitch wins a near tie: a page's text lines are evenly spaced too, but closer than a cell.
            score = len(hits) + min(p, 150) / 40
            if LATTICE_FIX and hits:
                # LATTICE_FIX: lattices matching as many lines tie, and the text-line rules under the grid make a
                # lattice a pitch off the grid as good a match (1969-09-14: rules 1880..2776 are the grid, 1950..2852
                # takes the text rule at 2858 for its last line, the grid's own lattice then dropped as its twin):
                # the one whose lines lie nearest the rules found ranks first.
                score -= 2 * sum(abs(v - (a + k * p)) for k, v in hits) / len(hits) / p
            if len(hits) >= need:
                found.append((score, hits))
    out = []
    for score, hits in sorted(found, key=lambda f: -f[0]):
        slope, icept = np.polyfit([k for k, _ in hits], [v for _, v in hits], 1)
        if any(abs(icept - o[0]) < abs(o[1]) and abs(slope / o[1] - 1) < 0.1 for o in out):
            continue
        out.append((icept, slope))
        if len(out) >= limit:
            break
    return [[icept + slope * k for k in range(CELLS + 1)] for icept, slope in out]


#: BAR_PITCH 1: the pitch across a Mephisto's cells is scored by the ink on the lines it lays (line_ink), not only by the
#: long bars' centres; a one-cell bar far from the middle was read off the wrong rule. Pages due: mephisto_bar_pitch.json.
BAR_PITCH = 1
BAR_PITCH_FILE = ROOT / "tools" / "data" / "mephisto_bar_pitch.json"
_BAR_PITCH_NAMES = None
#: The reach of a line's ink either side, in pitches (a thin rule is a few px, a bar a tenth of a pitch).
LINE_REACH = 0.04


def bar_pitch_names():
    """The bare GALE_*.pdf names BAR_PITCH is due on (a committed list; none when it is missing)."""
    global _BAR_PITCH_NAMES
    if _BAR_PITCH_NAMES is None:
        _BAR_PITCH_NAMES = gi.committed_names(BAR_PITCH_FILE)
    return _BAR_PITCH_NAMES


def line_ink(prof, centres, p, pitch):
    """The mean ink share (of the band's height) on the 13 vertical lines a pitch `p` lays, their phase the circular
    mean of the bars' `centres` at `p`, the first line the first one at or after the profile's first inked column."""
    import math
    import numpy as np
    ang = [2 * math.pi * c / p for c in centres]
    phase = math.atan2(sum(math.sin(a) for a in ang), sum(math.cos(a) for a in ang)) * p / (2 * math.pi)
    inked = np.flatnonzero(prof > 0)
    first = inked[0] if len(inked) else 0
    x0 = phase + math.ceil((first - p / 4 - phase) / p) * p
    reach = max(2, int(LINE_REACH * pitch))
    top = max(float(prof.max()), 1.0)
    got = []
    for i in range(CELLS + 1):
        x = int(round(x0 + p * i))
        got.append(float(prof[max(0, x - reach):max(0, x + reach + 1)].max(initial=0)) / top)
    return sum(got) / len(got)


def bar_fit(band, pitch, rules):
    """The 13 x lines of the grid in `band` (the ink between its first and last rule), or None: the thick vertical
    bars (columns with ink over a fifth of the band's height, 8-40 px wide: not the frame's 5 px or a thin rule)
    give the lattice's phase at `pitch` (circular mean of their centres), and the horizontal rules' right end
    which of its pitch-steps is the grid's own (the thick frame stands a little outside the lattice)."""
    import math
    import numpy as np
    prof = band.sum(0)
    on = np.flatnonzero(prof >= 0.2 * band.shape[0])
    centres, start, prev = [], None, 0
    for x in list(on) + [None]:
        if start is not None and (x is None or x - prev > 2):
            if 8 <= prev - start + 1 <= 40:
                centres.append((start + prev) / 2)
            start = None
        if x is not None:
            if start is None:
                start = x
            prev = x
    if len(centres) < 4 or not rules:
        return None
    # A page scanned a little wider than tall has a cell wider than it is tall (78 px by 75): the pitch across is
    # the one (within SQUARE_SKEW of the pitch down) the bars' centres lie most evenly on.
    best = None
    for k in range(-SKEW_STEPS, SKEW_STEPS + 1):
        p = pitch * (1 + SQUARE_SKEW * k / SKEW_STEPS)
        ang = [2 * math.pi * c / p for c in centres]
        r = math.hypot(sum(math.sin(a) for a in ang), sum(math.cos(a) for a in ang)) - 0.02 * abs(k)
        if BAR_PITCH:
            # BAR_PITCH: the long bars that give `centres` stand near the middle (a Mephisto's runs of bars), so their
            # circular mean cannot tell a pitch a few per cent off: the lattice drifted half a cell by the edges and
            # read the one-cell bars there off the wrong rule (1968-12-29: 6 bars lost at columns 0-2 and 8-11). The
            # pitch is also scored by the ink on the 13 lines it lays (the thin rules and every bar, long or not), as
            # a share of the centres counted, so the bars' own agreement is kept in the same units.
            r = r / len(centres) + line_ink(prof, centres, p, pitch)
        if best is None or r > best[0]:
            best = (r, p)
    pitch = best[1]
    ang = [2 * math.pi * c / pitch for c in centres]
    phase = math.atan2(sum(math.sin(a) for a in ang), sum(math.cos(a) for a in ang)) * pitch / (2 * math.pi)
    # The grid's left edge: the left end three or more rules share (a rule's right end is often lost to a break).
    starts = sorted(r[1] for r in rules)
    left = next((s for s in starts if sum(1 for t in starts if abs(t - s) <= 8) >= 3), starts[0])
    m = round((left - phase) / pitch)
    x0 = phase + m * pitch
    return [x0 + pitch * i for i in range(CELLS + 1)]


def find_lattice(ink, share=RULE_SHARE):
    """(ys, xs) of the 13 rules each way of the 12x12 grid on `ink`, or None: the horizontal rules lie on 13
    evenly spaced lines (lattice_1d); the vertical ones, long runs of ink between the first and the last, on
    13 more at the same pitch, else (the thin verticals too broken to find) the horizontal rules' own ends."""
    return next(iter(find_lattices(ink, share, limit=1)), None)


def find_lattices(ink, share=RULE_SHARE, limit=6):
    """[(ys, xs)] of the candidate 12x12 lattices on `ink`, the best set of evenly spaced rules first (a page's text
    lines and a diagram's rules make some too: the grid read tells them apart)."""
    out = []
    # A page whose thin rules are mostly broken shows too few of the 13 (11 wanted): fewer are taken (the bars'
    # symmetry and a Mephisto's lights still decide), and shorter rules counted, before the page is given up.
    for use, need in ((share, MATCHED), (share, FEW_MATCHED), (SHORT_RULE_SHARE, FEW_MATCHED)):
        rules = long_rules(ink, use)
        for ys in lattices_1d([r[0] for r in rules], limit=limit, need=need):
            xs = x_lines(ink, ys, rules)
            if xs:
                out.append((ys, xs))
        if out:
            break
    return out


def x_lines(ink, ys, rules):
    """The 13 x lines of the grid whose y lines are `ys`, or None (bar_fit, else the verticals' own, else the ink's)."""
    import numpy as np
    import listener_grid as lg
    pitch = (ys[-1] - ys[0]) / CELLS
    band = ink[max(0, int(ys[0] - pitch / 4)):int(ys[-1] + pitch / 4)]
    fitted = bar_fit(band, pitch, [r for r in rules if ys[0] - pitch / 2 <= r[0] <= ys[-1] + pitch / 2])
    if fitted:
        return fitted
    # The thin verticals are broken, so the lattice is fitted to the columns' ink: the x0 and pitch (2% either way)
    # whose 13 lines lie on the most ink (each column's ink spread 3 px either way, the grid's height over it).
    down = lg.runs_at_least(band, max(45, int(0.6 * pitch)), 0)
    cols = np.flatnonzero(down.sum(0) >= 0.4 * band.shape[0])
    centres, start, prev = [], None, 0
    for x in list(cols) + [None]:
        if start is not None and (x is None or x - prev > 3):
            centres.append((start + prev) / 2)
            start = None
        if x is not None:
            if start is None:
                start = x
            prev = x
    across = lattice_1d(centres, 0.92 * pitch, 1.08 * pitch, need=9)
    if across:
        return across[0]
    prof = np.minimum(band.sum(0).astype(float), 0.4 * band.shape[0])
    spread = np.maximum.reduce([np.roll(prof, s) for s in range(-12, 13)])
    best = None
    for scale in (0.98, 0.99, 1.0, 1.01, 1.02):
        p = pitch * scale
        offs = np.round(np.arange(CELLS + 1) * p).astype(int)
        width = len(prof) - int(offs[-1])
        if width <= 0:
            continue
        starts = np.arange(width)
        score = spread[starts[:, None] + offs[None, :]].sum(1)
        i = int(np.argmax(score))
        if best is None or score[i] > best[0]:
            best = (float(score[i]), i, p)
    if best is None or best[0] < 0.12 * (CELLS + 1) * band.shape[0]:
        return None
    return [best[1] + best[2] * i for i in range(CELLS + 1)]


#: Clues with a count the lists must give for the clue-fitted bars to stand, the lights the lists may leave
#: unlisted (a clue the OCR lost), and the pairs thick enough on one side to be tried as a bar.
FIT_CLUES = 20
FIT_UNLISTED = 3
FIT_TRY = 0.8
FIT_ROUNDS = 60


#: [clues missed, lights unlisted, clues counted] of the last mirror_fit's best bars (for a reader's report).
LAST_FIT = []


def wanted_of(laid):
    """[(numbers, direction, length)] of the clues `laid` ({"12-across": (text, enum, group)}) reads whose count
    gives the light's length: the clue list's own account of the grid, which fit_rows scores a bar set against."""
    out = []
    for lid, (_, enum, group) in laid.items():
        number, _, direction = lid.partition("-")
        counts = [int(x) for x in re.findall(r"\d+", enum or "")]
        if group or not number.isdigit() or not counts:
            continue
        out.append((frozenset({int(number)}), direction, sum(counts)))
    return out


def fits(rows, wanted):
    """(clues whose light is not on the grid at their count, lights no clue is listed for) of `rows`."""
    import reconstruct_grid as rg
    lights = rg.light_cells(rows)
    missed = sum(1 for numbers, d, length in wanted
                 if not any(dd == d and n in numbers and len(c) == length for (n, dd), c in lights.items()))
    unlisted = sum(1 for (n, d) in lights if not any(dd == d and n in nn for nn, dd, _ in wanted))
    return missed, unlisted


def mirror_fit(found, wanted):
    """The rows of listener_grid grid `found` whose bars are mirror pairs (180-degree symmetric, as a Mephisto's
    are, ios_barred's way) set so every light lies on a listed clue's number, direction and count, or None: the
    pairs read thick on one side at least are flipped one at a time from the pairs thick on both (and from those
    thick on average) while the lights agree better with the lists; the lists are the reader of the bars, so the
    bars' own symmetry threshold is not asked. Not taken for under FIT_CLUES counted clues, a clue off the grid, or
    more than FIT_UNLISTED lights no clue is listed for."""
    import ios_barred as ib
    import listener_grid as lg
    import reconstruct_grid as rg
    if len(wanted) < FIT_CLUES:
        return None
    pairs = ib.pair_ratios(found)
    n = len(found["rows"])
    free = [p for p, (_, high) in pairs.items() if high >= FIT_TRY]

    def lay(chosen):
        return ib.rows_of({s for p in chosen for s in (p, ib.mirror_of(p, n))}, n)

    best = None
    for start in ({p for p, (low, _) in pairs.items() if low >= lg.BAR_RATIO},
                  {p for p, (low, high) in pairs.items() if (low + high) / 2 >= lg.BAR_RATIO}):
        bars = set(start)
        score = ib.agreement(lay(bars), wanted)
        for _ in range(FIT_ROUNDS):
            tries = [(ib.agreement(lay(bars ^ {p}), wanted), -abs(sum(pairs[p]) / 2 - lg.BAR_RATIO), p) for p in free]
            top = max(tries, default=None)
            if top is None or top[0] <= score + 1e-9:
                break
            score = top[0]
            bars ^= {top[2]}
        if best is None or score > best[0]:
            best = (score, bars)
    rows = lay(best[1])
    missed, unlisted = fits(rows, wanted)
    LAST_FIT[:] = [missed, unlisted, len(wanted)]
    lights = len(rg.light_cells(rows))
    if missed or unlisted > FIT_UNLISTED or not LIGHTS[0] <= lights <= LIGHTS[1]:
        return None
    return rows



def window_shifts(ink, ys, xs, reach=14, top=6):
    """[dx] (cells, nearest zero first among equals) of the shifts of the lattice (ys, xs) along the page whose 13
    rule rows hold the most ink: a lattice found from a rule broken in the middle takes its left end from the
    break, half a grid off; the grid itself is the window the rules fill."""
    import numpy as np
    px = (xs[-1] - xs[0]) / CELLS
    rule = np.zeros(ink.shape[1], dtype=float)
    for y in ys:
        y = int(y)
        rule += ink[max(0, y - 2):y + 3].any(0)
    cum = np.r_[0.0, np.cumsum(rule)]
    scored = []
    for dx in range(-reach, reach + 1):
        a, b = int(xs[0] + dx * px), int(xs[-1] + dx * px)
        if dx and 0 <= a and b < ink.shape[1]:
            scored.append(((cum[b] - cum[a]) / (13 * (b - a)), dx))
    return [dx for _, dx in sorted(scored, key=lambda s: (-s[0], abs(s[1])))[:top]]


#: The comb search (comb_lattices) pools the page so a cell is about this many pooled pixels, tries pitches (in page
#: pixels) in COMB_PITCH, and keeps this many different peaks.
COMB_POOL = 1300
COMB_PITCH = (60, 150)
COMB_KEEP = 4
_COMB = {}


def _comb_windows(ink):
    """(pooling factor, [(score, pitch, left, top)] best first) of comb_lattices' search, the last page's kept: a page is
    asked for its few best and then for more of them."""
    import numpy as np
    tag = (ink.shape, hash(ink[::53, ::53].tobytes()))
    if tag in _COMB:
        return _COMB[tag]
    h, w = ink.shape
    f = max(1, w // COMB_POOL)
    ph, pw = h // f, w // f
    pooled = ink[:ph * f, :pw * f].reshape(ph, f, pw, f).mean((1, 3)).astype(np.float32)
    cx = np.zeros((ph, pw + 1), np.float32)
    np.cumsum(pooled, 1, out=cx[:, 1:])
    cy = np.zeros((ph + 1, pw), np.float32)
    np.cumsum(pooled, 0, out=cy[1:])
    found = []
    for p in np.arange(COMB_PITCH[0] / f, COMB_PITCH[1] / f + 0.01, 1.0):
        side = int(round(12 * p))
        if side + 4 >= min(ph, pw):
            continue
        # Every left edge at once (the 13 + 12 rows and columns each a table of top x left): one left at a time took half
        # the filing time of a page (2026-12-28).
        tops = np.arange(0, ph - side - 2)
        lefts = np.arange(0, pw - side - 2, 2)
        if not len(tops) or not len(lefts):
            continue

        def held(steps):
            rows = np.zeros((len(tops), len(lefts)), np.float32)
            cols = np.zeros_like(rows)
            for k in steps:
                line = cx[np.clip(np.round(tops + k * p).astype(int), 0, ph - 1)]
                rows += line[:, side:side + 2 * len(lefts):2] - line[:, :2 * len(lefts):2]
                c = np.minimum(pw - 1, np.round(lefts + k * p).astype(int))
                cols += span[:, c]
            return rows, cols

        span = cy[tops + side] - cy[tops]
        on, von = held(range(13))
        off, voff = held([k + 0.5 for k in range(12)])
        score = (on / 13 - off / 12 + von / 13 - voff / 12) / side
        best = np.argmax(score, axis=0)
        found += [(float(score[i, j]), float(p), int(lefts[j]), int(tops[i])) for j, i in enumerate(best)]
    found.sort(reverse=True)
    _COMB.clear()
    _COMB[tag] = f, found
    return f, found


def comb_lattices(ink, keep=COMB_KEEP):
    """[(ys, xs)] of up to `keep` lattices of a 12x12 grid whose rules are too broken for long_rules (the later
    pages print the thin rules dotted): the window (pitch, left, top) whose 13 rule rows and 13 rule columns hold
    more ink than the rows and columns half a cell between them, on the page pooled to ~COMB_POOL px wide. The
    lines are then set to the ink peaks beside them at the page's full size. The search is memoised on the
    page (_comb_windows)."""
    f, found = _comb_windows(ink)
    out, kept = [], []
    for score, p, x0, y0 in found:
        if any(abs(x0 - a) < 6 * p and abs(y0 - b) < 6 * p for _, _, a, b in kept):
            continue
        kept.append((score, p, x0, y0))
        lat = _comb_refine(ink, p * f, x0 * f, y0 * f)
        if lat:
            out.append(lat)
        if len(kept) >= keep:
            break
    return out


def _comb_refine(ink, p, x0, y0):
    """(ys, xs) of the comb window set to the ink peaks within a quarter cell of each of its lines, or None."""
    import numpy as np
    h, w = ink.shape
    side = int(round(12 * p))
    if y0 + side >= h or x0 + side >= w:
        return None
    # The window is searched again at the page's full size: pitch within 6%, corner within 0.4 cell.
    m = int(0.4 * p) + 2
    ya, xa = max(0, y0 - m), max(0, x0 - m)
    crop = ink[ya:min(h, y0 + side + 2 * m), xa:min(w, x0 + side + 2 * m)]
    cx = np.zeros((crop.shape[0], crop.shape[1] + 1), np.int32)
    np.cumsum(crop, 1, out=cx[:, 1:])
    cy = np.zeros((crop.shape[0] + 1, crop.shape[1]), np.int32)
    np.cumsum(crop, 0, out=cy[1:])
    ch, cw = crop.shape
    best = None
    step = max(2, int(p / 30))
    for q in np.arange(0.94 * p, 1.0601 * p, max(1.0, p / 50)):
        span = int(round(12 * q))
        tops = np.arange(0, ch - span - 3, step)
        if not len(tops):
            continue
        for l0 in range(0, cw - span - 3, step):
            l1 = l0 + span
            on = np.zeros(len(tops), np.float32)
            off = np.zeros(len(tops), np.float32)
            for k in range(13):
                for d in (-1, 0, 1):
                    r = np.clip(np.round(tops + k * q).astype(int) + d, 0, ch - 1)
                    on += cx[r, l1] - cx[r, l0]
                if k < 12:
                    for d in (-1, 0, 1):
                        r = np.clip(np.round(tops + (k + 0.5) * q).astype(int) + d, 0, ch - 1)
                        off += cx[r, l1] - cx[r, l0]
            von = np.zeros(len(tops), np.float32)
            voff = np.zeros(len(tops), np.float32)
            bot = np.clip(tops + span, 0, ch)
            for k in range(13):
                for d in (-1, 0, 1):
                    c = int(np.clip(round(l0 + k * q) + d, 0, cw - 1))
                    von += cy[bot, c] - cy[tops, c]
                if k < 12:
                    for d in (-1, 0, 1):
                        c = int(np.clip(round(l0 + (k + 0.5) * q) + d, 0, cw - 1))
                        voff += cy[bot, c] - cy[tops, c]
            score = (on / 13 - off / 12 + von / 13 - voff / 12)
            i = int(np.argmax(score))
            if best is None or score[i] > best[0]:
                best = (float(score[i]), q, l0, int(tops[i]))
    if best is None:
        return None
    _, q, l0, t0 = best
    return ([float(ya + t0 + k * q) for k in range(13)], [float(xa + l0 + k * q) for k in range(13)])


#: Lattices (of find_lattices, best first) whose shifted phases are tried (GRID_FIX 4).
SHIFT_LATTICES = 6

#: Bumped when read_barred also reads the windows a grid's width (11-13 cells) either side of a lattice found, a row up or
#: down: only the pages the fix reads (tools/data/mephisto_bar_window.json) are read again.
BAR_WINDOW = 1
BAR_WINDOW_FILE = ROOT / "tools" / "data" / "mephisto_bar_window.json"
_BAR_WINDOW_NAMES = None
BAR_WINDOW_LATTICES = 3
BAR_WINDOW_LIMIT = 30
#: Cells of the 144 with a bar on a side that a Mephisto's grid shows (1800870391 reads 62; the text lattices read 118-124).
BAR_CELLS = (20, 80)
#: Bumped when read_barred also fits each lattice found to the ink's line profiles over the page's width: only the pages the
#: fix reads (tools/data/mephisto_wide_refit.json) are read again. WIDE_KEEP: the combs kept per lattice.
WIDE_REFIT = 1
WIDE_REFIT_FILE = ROOT / "tools" / "data" / "mephisto_wide_refit.json"
_WIDE_REFIT_NAMES = None
WIDE_KEEP = 3
BAR_WINDOW_SHIFTS = tuple((dx, dy) for dx in (12, -12, 11, -11, 13, -13) for dy in (0, -1, 1))


def bar_window_names():
    """The bare GALE_*.pdf names whose grid BAR_WINDOW reads (a committed list nothing writes: found by reading the pages
    refused "grid unread" with the fix off and on)."""
    global _BAR_WINDOW_NAMES
    if _BAR_WINDOW_NAMES is None:
        _BAR_WINDOW_NAMES = gi.committed_names(BAR_WINDOW_FILE)
    return _BAR_WINDOW_NAMES


def wide_refit_names():
    """The bare GALE_*.pdf names whose grid WIDE_REFIT reads (a committed list nothing writes: found by reading the pages
    refused "grid unread" with the fix off and on)."""
    global _WIDE_REFIT_NAMES
    if _WIDE_REFIT_NAMES is None:
        _WIDE_REFIT_NAMES = gi.committed_names(WIDE_REFIT_FILE)
    return _WIDE_REFIT_NAMES


BLOB_WINDOW = 31
BLOB_SHARE = 0.01


def unblobbed(ink):
    """`ink` with its solid black areas (windows BLOB_WINDOW px square 90% ink, grown by the window) taken out, or None
    when they are under BLOB_SHARE of the page."""
    import ocr_clues
    cv2 = ocr_clues.capped_cv2()
    import numpy as np
    k = BLOB_WINDOW
    blob = cv2.blur(ink.astype(np.uint8) * 255, (k, k)) > 230
    if blob.mean() < BLOB_SHARE:
        return None
    blob = cv2.dilate(blob.astype(np.uint8), np.ones((k, k), np.uint8)) > 0
    return ink & ~blob


#: The comb lattices read_fitting tries (read_barred tries the best COMB_KEEP).
FITTING_COMBS = 12


def every_lattice(ink):
    """(ink, ys, xs) of every candidate lattice of the page: each rule setting of find_lattices (which stops at the first
    that finds any), on the ink and on it with its solid areas out, then the combs and the boxes of ruling."""
    for use in (ink, unblobbed(ink)):
        if use is None:
            continue
        for share, need in ((RULE_SHARE, MATCHED), (RULE_SHARE, FEW_MATCHED), (SHORT_RULE_SHARE, FEW_MATCHED)):
            rules = long_rules(use, share)
            for ys in lattices_1d([r[0] for r in rules], need=need):
                if xs := x_lines(use, ys, rules):
                    yield use, ys, xs
    for ys, xs in comb_lattices(ink, keep=FITTING_COMBS):
        yield ink, ys, xs
    for ys, xs in box_lattices(ink):
        yield ink, ys, xs


def read_fitting(gray, accept, wanted=None):
    """The rows of the first of every_lattice's readings that `accept` passes and that bars a Mephisto's number of cells,
    or None. For a caller holding the lights' counts: read_barred stands at the first lattice with symmetric bars, which
    can be one on the text or a cell off while the grid's own comes later."""
    import numpy as np
    import listener_grid as lg
    binary = len(np.unique(gray[::7, ::7])) <= 2
    ink = gray < (128 if binary else max(lg.trove_grid.otsu(gray), 1))
    for use, ys, xs in every_lattice(ink):
        rows = read_lattice(gray, use, ys, xs, wanted)[0]
        if rows is not None and BAR_CELLS[0] <= sum(c != "." for r in rows for c in r) <= BAR_CELLS[1] and accept(rows):
            return rows
    return None


def read_barred(gray, lattice=None, wanted=None):
    """(rows, found, None) or (None, None, why) of the barred grid on `gray` (a page, uint8): the lattice found, its
    cell sides measured by listener_grid.read_box, the bars set as ios_barred.read_found sets them."""
    import numpy as np
    import listener_grid as lg
    LOPSIDED_READS.clear()
    binary = len(np.unique(gray[::7, ::7])) <= 2
    ink = gray < (128 if binary else max(lg.trove_grid.otsu(gray), 1))
    cands = [lattice] if lattice else find_lattices(ink)
    first = None
    for ys, xs in cands:
        rows, found, why = read_lattice(gray, ink, ys, xs, wanted)
        if rows is not None:
            return rows, found, None
        first = first or (found, why)
    solid = None if lattice else unblobbed(ink)
    if solid is not None:
        # GRID_FIX 3: a page with solid black areas (a scan's shadow, a photographed edge) sets the lattice by their
        # edges, cells all ink (1962-06-24: 9% of the page, six lattices inside it, the grid beside it read 0.00
        # symmetric): the grid is looked for on the ink with those areas taken out.
        ink = solid
        cands = find_lattices(ink)
        first = None
        for ys, xs in cands:
            rows, found, why = read_lattice(gray, ink, ys, xs, wanted)
            if rows is not None:
                return rows, found, None
            first = first or (found, why)
    if not lattice:
        # No long rule found sets the grid (a page printing its thin rules dotted, a blocked grid of another puzzle
        # beside it): the window whose rule rows and columns hold the most ink is tried (comb_lattices).
        for ys, xs in comb_lattices(ink):
            rows, found, why = read_lattice(gray, ink, ys, xs, wanted)
            if rows is not None:
                return rows, found, None
            first = first or (found, why)
    if not lattice:
        # The lattice's phase is a guess (the rules' broken left ends, a text line's rules): the same lattice a
        # cell or two along either way is tried, the symmetric bars and a Mephisto's lights saying which is the grid.
        shifts = sorted(((dx, dy) for dx in range(-5, 6) for dy in range(-2, 3) if dx or dy),
                        key=lambda s: (abs(s[0]) + abs(s[1]), abs(s[1])))
        for ys, xs in cands[:2]:
            px, py = (xs[-1] - xs[0]) / CELLS, (ys[-1] - ys[0]) / CELLS
            # first the shifts that put the grid where the rules' ink is (a lattice taken from a broken rule's far end)
            near = [(dx, 0) for dx in window_shifts(ink, ys, xs)]
            for dx, dy in near + [s for s in shifts if s not in near]:
                y2, x2 = [y + dy * py for y in ys], [x + dx * px for x in xs]
                if y2[0] < 0 or x2[0] < 0 or y2[-1] >= ink.shape[0] or x2[-1] >= ink.shape[1]:
                    continue
                rows, found, why = read_lattice(gray, ink, y2, x2, wanted)
                if rows is not None:
                    return rows, found, None
    if not lattice:
        # The rules found sit on a lattice a few per cent off across (a scan stretched one way, the long rules broken
        # short): the lattice is fitted again to the ink's own line profiles, and its half-cell shifts tried.
        for ys, xs in cands[:3]:
            for y2, x2 in refit_lattices(ink, ys, xs):
                rows, found, why = read_lattice(gray, ink, y2, x2, wanted)
                if rows is not None:
                    return rows, found, None
    if not lattice:
        # GRID_FIX 4: the grid's own lattice is often not among the first two (1980-84: two lattices of 150 px cells on
        # the text, the grid's 74 px one fourth to sixth, its phase a cell or two off, the bars read 0.1-0.3
        # symmetric): the shifts are tried on the lattices after them too, each at its own pitch.
        shifts = sorted(((dx, dy) for dx in range(-5, 6) for dy in range(-2, 3) if dx or dy),
                        key=lambda s: (abs(s[0]) + abs(s[1]), abs(s[1])))
        for ys, xs in cands[2:SHIFT_LATTICES]:
            px, py = (xs[-1] - xs[0]) / CELLS, (ys[-1] - ys[0]) / CELLS
            for dx, dy in shifts:
                y2, x2 = [y + dy * py for y in ys], [x + dx * px for x in xs]
                if y2[0] < 0 or x2[0] < 0 or y2[-1] >= ink.shape[0] or x2[-1] >= ink.shape[1]:
                    continue
                rows, found, why = read_lattice(gray, ink, y2, x2, wanted)
                if rows is not None:
                    return rows, found, None
    if LOPSIDED_READS:
        rows, found = LOPSIDED_READS[0]
        return rows, found, None
    if BAR_WINDOW and not lattice:
        # BAR_WINDOW: the lattice found sits on the block of rules beside the grid (the last week's solution grid, a diagram),
        # a grid's width (11-13 cells) along from the barred grid at the same pitch: those windows are read too, the
        # symmetric bars and a Mephisto's lights saying which is the grid.
        for ys, xs in cands[:BAR_WINDOW_LATTICES]:
            px, py = (xs[-1] - xs[0]) / CELLS, (ys[-1] - ys[0]) / CELLS
            for dx, dy in BAR_WINDOW_SHIFTS:
                y2, x2 = [y + dy * py for y in ys], [x + dx * px for x in xs]
                if y2[0] < 0 or x2[0] < 0 or y2[-1] >= ink.shape[0] or x2[-1] >= ink.shape[1]:
                    continue
                rows, found, why = read_lattice(gray, ink, y2, x2, wanted)
                if rows is not None:
                    return rows, found, None
    if BAR_WINDOW and not lattice and len(cands) >= SHIFT_LATTICES:
        # BAR_WINDOW: the first lattices all refused, the grid may be a later one (find_lattices stopped at 6 of the rule sets a
        # text page makes): the next ones are read, a read standing only when its bars number a Mephisto's (a lattice on
        # text reads bars on 80% of the cells, with symmetric bars and 24-46 lights too).
        for ys, xs in find_lattices(ink, limit=BAR_WINDOW_LIMIT)[len(cands):]:
            rows, found, why = read_lattice(gray, ink, ys, xs, wanted)
            if rows is not None and BAR_CELLS[0] <= sum(c != "." for r in rows for c in r) <= BAR_CELLS[1]:
                return rows, found, None
    if WIDE_REFIT and not lattice:
        # WIDE_REFIT: the grid's lattice is among those found but a cell or two off along the page and a per cent off in
        # pitch (1980-84: 74 px found, the grid's own 72.5 px two cells along), which the whole-cell shifts at the pitch
        # found never meet and the refit's 1.5 pitches never reach: each lattice is fitted to the ink's line profiles
        # over the page's width. As after BAR_WINDOW, a read stands only with a Mephisto's number of barred cells.
        for ys, xs in cands[:SHIFT_LATTICES]:
            for y2, x2 in refit_lattices(ink, ys, xs, keep=WIDE_KEEP, span=ink.shape[1] / ((xs[-1] - xs[0]) / CELLS)):
                rows, found, why = read_lattice(gray, ink, y2, x2, wanted)
                if rows is not None and BAR_CELLS[0] <= sum(c != "." for r in rows for c in r) <= BAR_CELLS[1]:
                    return rows, found, None
    if not lattice:
        # GRID_FIX 5: no lattice of rules found reads as a grid (text-line lattices 150-430 px picked, the grid's own
        # pitch a per cent off every lattice found): the grid is located as the page's near-square block of ruling and
        # the 12x12 grid laid inside that box at the box's own pitch (box_lattices). As after WIDE_REFIT, a read stands
        # only with a Mephisto's number of barred cells (and read_lattice's symmetric bars and lights).
        for ys, xs in box_lattices(ink):
            rows, found, why = read_lattice(gray, ink, ys, xs, wanted)
            if rows is not None and BAR_CELLS[0] <= sum(c != "." for r in rows for c in r) <= BAR_CELLS[1]:
                return rows, found, None
    if first is None:
        return None, None, "no 12x12 lattice of rules on the page"
    return None, first[0], first[1]


BOX_RUN = 24
BOX_JOIN = 21
BOX_MIN_SIDE = 12 * 20
BOX_ASPECT = (0.8, 1.25)
BOX_KEEP = 3


def box_lattices(ink, keep=BOX_KEEP):
    """[(ys, xs)] of the 12x12 lattice laid inside each near-square block of ruling on `ink` (a boolean page): the
    ruling is the ink in horizontal or vertical runs of BOX_RUN px (text has none that long, a grid's rules and bars
    do), joined within BOX_JOIN px into blocks; a block at least BOX_MIN_SIDE px each way and BOX_ASPECT square is a
    grid's box, the `keep` with the most ruling first. Each box gives its lattice at its own pitch, and that lattice
    fitted again to the ink's line profiles (refit_lattices, within half a cell)."""
    import numpy as np
    import listener_grid as lg
    import ocr_clues
    cv2 = ocr_clues.capped_cv2()
    rule = lg.runs_at_least(ink, BOX_RUN, 0) | lg.runs_at_least(ink, BOX_RUN, 1)
    joined = cv2.dilate(rule.astype(np.uint8), np.ones((BOX_JOIN, BOX_JOIN), np.uint8))
    n, labels, stats, _ = cv2.connectedComponentsWithStats(joined, connectivity=8)
    boxes = []
    for i in range(1, n):
        x, y, w, h = (int(v) for v in stats[i, :4])
        if min(w, h) < BOX_MIN_SIDE or not BOX_ASPECT[0] <= w / h <= BOX_ASPECT[1]:
            continue
        inside = rule[y:y + h, x:x + w] & (labels[y:y + h, x:x + w] == i)
        ys_, xs_ = np.flatnonzero(inside.any(1)), np.flatnonzero(inside.any(0))
        if not len(ys_) or not len(xs_):
            continue
        y0, y1, x0, x1 = y + int(ys_[0]), y + int(ys_[-1]), x + int(xs_[0]), x + int(xs_[-1])
        if y1 - y0 < BOX_MIN_SIDE or x1 - x0 < BOX_MIN_SIDE or not BOX_ASPECT[0] <= (x1 - x0) / (y1 - y0) <= BOX_ASPECT[1]:
            continue
        boxes.append((int(inside.sum()), x0, y0, x1, y1))
    out = []
    for _, x0, y0, x1, y1 in sorted(boxes, reverse=True)[:keep]:
        ys = [y0 + (y1 - y0) * k / CELLS for k in range(CELLS + 1)]
        xs = [x0 + (x1 - x0) * k / CELLS for k in range(CELLS + 1)]
        out.append((ys, xs))
        out.extend(refit_lattices(ink, ys, xs, keep=1, span=0.5))
    return out


def _comb_axis(prof, a0, pitch, span=1.5, pitches=(0.9, 1.1), keep=2):
    """[(score, start, pitch)] of the best combs of 13 lines on `prof` (the ink's share along one axis, smoothed 3 px
    either way): the line start within `span` pitches of `a0` and the pitch within `pitches` of `pitch` whose 13
    lines hold more ink than the 12 halfway between, `keep` of them that differ."""
    import numpy as np
    n = len(prof)
    k = 3
    sm = np.convolve(prof, np.ones(2 * k + 1) / (2 * k + 1), mode="same")
    out = []
    for p in np.arange(pitch * pitches[0], pitch * pitches[1] + 1e-9, pitch * 0.004):
        starts = np.arange(int(a0 - span * pitch), int(a0 + span * pitch) + 1)
        starts = starts[(starts >= 0) & (starts + 12 * p < n - 1)]
        if not len(starts):
            continue
        on = np.zeros(len(starts))
        off = np.zeros(len(starts))
        for i in range(13):
            on += sm[np.round(starts + i * p).astype(int)]
            if i < 12:
                off += sm[np.round(starts + (i + 0.5) * p).astype(int)]
        score = on / 13 - off / 12
        j = int(np.argmax(score))
        out.append((float(score[j]), float(starts[j]), float(p)))
    out.sort(reverse=True)
    kept = []
    for s, a, p in out:
        if all(abs(a - b) > 0.3 * pitch or abs(p - q) > 0.03 * pitch for _, b, q in kept):
            kept.append((s, a, p))
        if len(kept) >= keep:
            break
    return kept


#: Half-cell shifts (across, down) of a refitted lattice tried after it: its left end and top may sit on a rule
#: beside the grid's own (the frame, a caption's rule).
REFIT_SHIFTS = ((-0.5, 0), (0.5, 0), (-0.5, -0.5), (-0.5, 0.5), (0.5, -0.5), (0.5, 0.5), (0, 0.5), (0, -0.5))


def refit_lattices(ink, ys, xs, keep=2, span=1.5):
    """[(ys, xs)] of the lattice (ys, xs) fitted again to the ink's line profiles (the columns' ink in the grid's band
    sets x0 and the pitch across, then the rows' ink in that width the same down), then the half-cell shifts. The
    start is looked for within `span` pitches of the lattice's."""
    h, w = ink.shape
    px, py = (xs[-1] - xs[0]) / CELLS, (ys[-1] - ys[0]) / CELLS
    out = []
    band = ink[int(max(0, ys[0])):int(min(h, ys[-1]))]
    for _, x0, p in _comb_axis(band.mean(0), xs[0], px, span=span, keep=keep):
        xx = [x0 + i * p for i in range(CELLS + 1)]
        rp = ink[:, int(max(0, xx[0])):int(min(w, xx[-1]))].mean(1)
        for _, y0, q in _comb_axis(rp, ys[0], py, span=span, keep=1):
            out.append(([y0 + i * q for i in range(CELLS + 1)], xx))
    for yy, xx in list(out):
        qx, qy = (xx[-1] - xx[0]) / CELLS, (yy[-1] - yy[0]) / CELLS
        for dx, dy in REFIT_SHIFTS:
            y2, x2 = [y + dy * qy for y in yy], [x + dx * qx for x in xx]
            if y2[0] >= 0 and x2[0] >= 0 and y2[-1] < h and x2[-1] < w:
                out.append((y2, x2))
    return out


def thicker_bars(found, rows):
    """`rows`, set by the clue counts, with each unsure bar pair moved to a thicker pair that gives the same lights
    (number, direction, length). The counts cannot tell those two grids apart (a light one square along, its number
    going with it), so only the print's thickness can; the fit takes the pair nearest the bar line, the thinner one
    (mephisto-203's 13, 18, 28 and 33 across)."""
    import ios_barred as ib
    import listener_grid as lg
    import reconstruct_grid as rg
    pairs = ib.pair_ratios(found)
    n = len(found["rows"])

    def lay(chosen):
        return ib.rows_of({s for p in chosen for s in (p, ib.mirror_of(p, n))}, n)

    def signature(grid):
        return sorted((light, len(cells)) for light, cells in rg.light_cells(grid).items())

    def width(p):
        return sum(pairs[p])

    bars = {p for p in pairs if p in ib.sides_of(rows)}
    want = signature(lay(bars))
    while True:
        # Thickest gain first; a pair thick on both sides is a bar and never moves.
        moves = sorted(((width(a) - width(b), a, b) for b in bars if pairs[b][0] < lg.BAR_RATIO
                        for a in pairs if a not in bars and pairs[a][1] >= ib.UNSURE_LOW and width(a) > width(b)),
                       reverse=True)
        swap = next(((a, b) for _, a, b in moves if signature(lay(bars - {b} | {a})) == want), None)
        if swap is None:
            return lay(bars)
        bars = bars - {swap[1]} | {swap[0]}


def read_lattice(gray, ink, ys, xs, wanted=None):
    """(rows, found, None) or (None, found, why) of the grid on the lattice (ys, xs): bars by their widths, the
    reading standing when ios_barred's checks hold (symmetric bars) and its lights number a Mephisto's (24-46)."""
    import listener_grid as lg
    import ios_barred as ib
    import reconstruct_grid as rg
    pad = 6
    y0, x0 = max(0, int(ys[0]) - pad), max(0, int(xs[0]) - pad)
    sub = ink[y0:int(ys[-1]) + pad, x0:int(xs[-1]) + pad]
    dark = lg.darkness(gray[y0:int(ys[-1]) + pad, x0:int(xs[-1]) + pad])
    sys_, sxs = [y - y0 for y in ys], [x - x0 for x in xs]
    rows, sides, thin = lg.read_box(sub, dark, sys_, sxs, ruled=False)
    # The thin rules here are broken (their width reads ~nothing, so any ink beside one passes for a bar): a side
    # is a bar when it is BAR_WIDTH of a pitch wide (the bars are ~20 px at ~97), and the thin width stands at
    # the bar line's own ratio.
    pitch = (xs[-1] - xs[0]) / CELLS
    rows = ib.rows_of({k for k, v in sides.items() if v >= BAR_WIDTH * pitch})
    thin = BAR_WIDTH * pitch / lg.BAR_RATIO
    found = {"rows": rows, "sides": sides, "thin": thin, "lattice": (list(ys), list(xs)),
             "box": (int(xs[0]), int(ys[0]), int(xs[-1]), int(ys[-1]))}
    fitted, why = ib.read_found(found, wanted)
    if fitted is None and wanted:
        fitted = mirror_fit(found, wanted)
        why = why if fitted is None else None
    if fitted is None:
        return None, found, why
    if wanted:
        fitted = thicker_bars(found, fitted)
    lights = len(rg.light_cells(fitted))
    if not LIGHTS[0] <= lights <= LIGHTS[1]:
        return None, found, f"the grid has {lights} lights, not a Mephisto's"
    if LATTICE_FIX and not wanted:
        lit = rg.light_cells(fitted)
        across = sum(1 for _, d in lit if d == "across")
        if min(across, len(lit) - across) < LOPSIDED:
            # LATTICE_FIX: a lattice laid on text lines reads bars on every cell, symmetric and 24-46 lights, but
            # nearly all of them down (1969: 2 across, 24 down): kept only if no other lattice reads.
            LOPSIDED_READS.append((fitted, found))
            return None, found, f"the grid has {across} across lights of {len(lit)}: a lattice on text"
    return fitted, found, None


# ------------------------------------------------------------ the clue lists

#: Bumped when the cut starts under the entry form ("Send your solution, postmarked ...") standing between the grid and
#: the lists (entry_form_foot): a word "solution" in it ended the cut with no clue inside, and the page was refused "no
#: clue list on the page". Only the pages the fix changes are read again (tools/data/mephisto_form_fix.json).
FORM_FIX = 1
#: Bumped when bare_stops puts the Across heading over the first number of the whole ragged left column; only the pages
#: the fix changes are read again (tools/data/mephisto_headless_fix.json).
HEADLESS_FIX = 1
HEADLESS_FIX_FILE = ROOT / "tools" / "data" / "mephisto_headless_fix.json"
#: LISTENER_FIX 1: a page left 1-3 blank "no clue read for it" by the Listener's readers before they laid a blank light
#: the clue its own OCR line spells out in a list printing no counts (OWN_FIX, BLOCK_FIX, ENUM_FIX, FILL_FIX, RULE_FIX of
#: 11-26/27, shared code the Mephisto stamps never tracked): the ledger row is that older reading. Only the pages the
#: present readers leave fewer lights blank are read again (tools/data/mephisto_listener_fix.json, a committed list
#: nothing writes: found by reading each such page with the stamp ignored and comparing blank lights).
LISTENER_FIX = 1
LISTENER_FIX_FILE = ROOT / "tools" / "data" / "mephisto_listener_fix.json"
_LISTENER_FIX_NAMES = None
_HEADLESS_FIX_NAMES = None
FORM_FIX_FILE = ROOT / "tools" / "data" / "mephisto_form_fix.json"
_FORM_FIX_NAMES = None
FORM_ANCHOR = re.compile(r"^\W*(?:send|sene|p[eo]stm?a?r\w*|p[eo]strar\w*)\W*$", re.IGNORECASE)
FORM_ADDRESS = re.compile(r"(?i)street|london|e98|penn?ington|£\s?\d")


def form_fix_names():
    """The bare GALE_*.pdf names whose cut FORM_FIX changes (a committed list nothing writes: found by cutting the pages
    refused "no clue list on the page" with the fix off and on)."""
    global _FORM_FIX_NAMES
    if _FORM_FIX_NAMES is None:
        _FORM_FIX_NAMES = gi.committed_names(FORM_FIX_FILE)
    return _FORM_FIX_NAMES


def listener_fix_names():
    """The bare GALE_*.pdf names the present Listener readers leave fewer lights blank (LISTENER_FIX)."""
    global _LISTENER_FIX_NAMES
    if _LISTENER_FIX_NAMES is None:
        _LISTENER_FIX_NAMES = gi.committed_names(LISTENER_FIX_FILE)
    return _LISTENER_FIX_NAMES


def headless_fix_names():
    """The bare GALE_*.pdf names whose block HEADLESS_FIX changes (a committed list nothing writes)."""
    global _HEADLESS_FIX_NAMES
    if _HEADLESS_FIX_NAMES is None:
        _HEADLESS_FIX_NAMES = gi.committed_names(HEADLESS_FIX_FILE)
    return _HEADLESS_FIX_NAMES


def entry_form_foot(inside, grid_foot, lh):
    """The y of the entry form's foot under the grid (its "Send your solution, postmarked ..." line and the address lines
    under it), or None. `inside` is the words in the lists' columns under the grid."""
    anchors = [w for w in inside if FORM_ANCHOR.match(w[4]) and grid_foot < w[1] < grid_foot + 40 * lh]
    # The first line of the form: "Send" with "your" after it on its line, or a "postmarked" read on its line.
    for a in sorted(anchors, key=lambda w: w[1]):
        mid = (a[1] + a[3]) / 2
        line = [w for w in inside if abs((w[1] + w[3]) / 2 - mid) < lh / 2]
        text = " ".join(w[4] for w in sorted(line, key=lambda w: w[0]))
        if not re.search(r"(?i)\bsend\s+your\b|p[eo]stm?a?r|p[eo]strar", text):
            continue
        foot = a[3]
        for w in inside:
            m = (w[1] + w[3]) / 2
            if 0 <= m - mid <= 3.2 * lh and FORM_ADDRESS.search(w[4]):
                foot = max(foot, w[3])
        return foot + lh / 4
    return None


def lists_cut(words, box):
    """(box, masks) of the clue lists under the grid at `box` (x0, y0, x1, y1) on a page's `words`: from the
    Mephisto title under the grid (else a little under the grid) down to the first stop word ("Solution to
    Mephisto N", "Winners", "Prizes") or gap of three lines in the grid's columns."""
    import gale_listener as gl
    lh = gl.line_height(words)
    left, right = box[0] - lh, box[2] + lh
    # HANG_FIX: the Across heading hangs in the margin left of the lists' numbers (and a Down heading stands on the
    # first Down clue's line): the cut's left edge is taken out to the heading, whose lists stood cut off from it.
    hung = [w for w in words if gl.heading(w[4]) == "ACROSS" and left - 10 * lh <= w[0] < left - lh / 2
            and box[3] < w[1] < box[3] + 40 * lh
            and any(o[4][:1].isdigit() and abs(o[1] - w[1]) < lh and left - lh <= o[0] <= left + 2 * lh for o in words)]
    if hung:
        left = min(w[0] for w in hung) - lh / 2
    # PRIOR_FIX: a heading a few pixels left of the grid's edge less a line (the 1957-70 pages) has its clue numbers
    # clipped by the cut (the OCR then reads clue lines with no number): the cut's left edge is taken out to it.
    flush = [w[0] for w in words if PRIOR_FIX and gl.heading(w[4]) in ("ACROSS", "DOWN") and left - lh / 2 <= w[0] < left + 2
             and box[3] < w[1] < box[3] + 40 * lh]
    if flush:
        left = min(flush) - lh / 2
    inside = [w for w in words if left <= (w[0] + w[2]) / 2 <= right and w[1] > box[3]]
    titles = [w for w in inside if TITLE_WORD.match(w[4]) and w[1] - box[3] < 40 * lh]
    top = (min(titles, key=lambda w: w[1])[1] - lh) if titles else box[3] + lh
    # FORM_FIX: the entry form ("Send your solution, postmarked no later than ... The first five correct solutions ... win
    # £20") stands between the grid and the lists on 1995-2004 pages: it holds the word "solution", which ended the cut
    # 8 lines under the grid with no clue in it. The lists begin under the form's foot.
    foot = FORM_FIX and entry_form_foot(inside, box[3], lh)
    if foot and foot > top:
        top = int(foot)
    bottom = top
    downs = [w[1] for w in inside if gl.heading(w[4]) == "DOWN" and top < w[1] < top + 80 * lh]
    down_y = min(downs) if downs else None
    # LISTS_FIX: a box taller than TALL_BOX lines is a misread (the OCR merged a column's lines or the solution's grid
    # of letters into one box): its foot no longer pushes the cut's bottom past the solution's heading below it.
    for w in sorted((w for w in inside if w[3] > top), key=lambda w: w[1]):
        # The stop is the heading of last week's answers ("Solution to Mephisto 2283:"), not the word "solutions"
        # in a note beside the lists ("the reference for all solutions except proper nouns").
        rest = " ".join(o[4] for o in sorted(inside, key=lambda o: o[0])
                        if o[0] >= w[0] - 1 and abs((o[1] + o[3]) / 2 - (w[1] + w[3]) / 2) < (w[3] - w[1]) / 2)
        # HEAD_FIX: the heading wraps in a narrow column ("Solution" over "to Mephisto 1819"): the line under it
        # is read on with the word before STOP_LINE is asked.
        under = " ".join(o[4] for o in sorted(inside, key=lambda o: o[0])
                         if o[0] >= w[0] - 1 and 0.5 * lh < (o[1] + o[3]) / 2 - (w[1] + w[3]) / 2 < 1.7 * lh) \
            if STOP_WRAPPED.match(w[4]) else ""
        if w[1] > top + 6 * lh and (STOP_LINE.match(rest) or (under and STOP_LINE.match(w[4] + " " + under))
                                    or (w[1] > top + 12 * lh and PRIOR_FIX and STOP_PRIOR.match(rest))
                                    or STOP_BOOKWISE.match(w[4]) or (
                STOP_WORD.match(w[4]) and not w[4].rstrip().endswith("?") and not re.search(r"\(\s*\d", rest)
                and not re.match(
                    r"(?i)(solutions?|answers)\s+(except|for|of|to the)\b", rest) and not rest.lower().startswith(
                        ("solutions", "solution ", "answers")))):
            # The cut stops above the heading, whatever a taller box before it reached.
            bottom = min(bottom, w[1])
            if COLUMN_STOP and w[0] > left + COLUMN_STOP_SHARE * (right - left):
                return column_stop_cut(inside, w, (left, top, right, bottom), lh, gl)
            break
        if w[3] - w[1] > TALL_BOX * lh:
            if TALL_HEAD and gl.heading(w[4]) in ("ACROSS", "DOWN") and w[3] - w[1] <= 4 * lh \
                    and w[1] - bottom <= GAP_BEFORE_DOWN * lh:
                # TALL_HEAD: a heading's box (up to 4 lines) the OCR ran into the clue line under it is a heading, not a
                # misread to skip: skipped, the next clue line stood a gap past the cut's foot and ended the lists there.
                bottom = max(bottom, w[3])
            continue
        # HEAD_FIX: the lists reach their Down heading before a gap ends them (OCR that lost a line or two of a noisy
        # page leaves a gap of 2-3 lines in the middle of the Across clues); a wider one still ends them.
        reached = down_y is None or bottom >= down_y
        if w[1] - bottom > (GAP_LINES if reached else GAP_BEFORE_DOWN) * lh and bottom > top + 6 * lh:
            break
        bottom = max(bottom, w[3])
    return (int(left), int(top), int(right), int(bottom + lh / 2)), []


#: Bumped when the cut that settled on a block with no clue-numbered lines (the entry form or a notes box: the Mephisto
#: title's neighbours) falls back to the page's own numbered columns (numbered_cut): the pages refused "no reading
#: parses" whose cut the fix changes (tools/data/mephisto_numbered_cut.json) are read again once.
NUMBERED_CUT = 1
NUMBERED_CUT_FILE = ROOT / "tools" / "data" / "mephisto_numbered_cut.json"
_NUMBERED_CUT_NAMES = None
#: A column of numbers counts as a clue list at this many numbers running up (the old cut stands at NUMBERED_RUN).
NUMBERED_RUN = 5


def numbered_cut_names():
    """The bare GALE_*.pdf names whose cut NUMBERED_CUT changes (a committed list nothing writes: found by cutting the
    pages refused "no reading parses" with the fix off and on)."""
    global _NUMBERED_CUT_NAMES
    if _NUMBERED_CUT_NAMES is None:
        _NUMBERED_CUT_NAMES = gi.committed_names(NUMBERED_CUT_FILE)
    return _NUMBERED_CUT_NAMES


def number_runs(words, lh, area=None):
    """[[word, ...]] the columns of clue numbers on a page's `words` (inside `area` (x0, y0, x1, y1) when given): the
    numbers one line height of x apart make a column, and in it the numbers running up (each one to four above the last,
    a line or five under it) make a run; a stray number between is left out."""
    nums = []
    for w in words:
        if NUMBER_WORD.match(w[4]) and (area is None or area[0] <= w[0] < area[2] and area[1] <= w[1] < area[3]):
            nums.append(w)
    cols = []
    for w in sorted(nums, key=lambda w: w[0]):
        if cols and w[0] - cols[-1][-1][0] <= lh:
            cols[-1].append(w)
        else:
            cols.append([w])
    runs = []
    for col in cols:
        col = sorted(col, key=lambda w: w[1])
        while len(col) >= 2:
            val = [int(re.sub(r"\D", "", w[4]) or 0) for w in col]
            # The longest chain of numbers running up, a stray number in the column (a misread, a figure in a clue) left out.
            size, back = [], []
            for i in range(len(col)):
                prev = [j for j in range(i) if 0 < val[i] - val[j] <= 4 and col[i][1] - col[j][3] <= 5 * lh]
                j = max(prev, key=lambda j: size[j], default=None)
                size.append(1 + (size[j] if j is not None else 0))
                back.append(j)
            i = max(range(len(col)), key=lambda i: size[i])
            chain = []
            while i is not None:
                chain.append(i)
                i = back[i]
            if len(chain) < 2:
                break
            runs.append([col[i] for i in reversed(chain)])
            col = [w for k, w in enumerate(col) if k not in chain]
    return runs


def numbered_cut(words, box, cut):
    """(box, masks) of the page's numbered columns near the grid at `box`, when the lists' `cut` holds no run of
    NUMBERED_RUN clue numbers (it settled on the entry form or a notes box); else None. The columns that run up nearest
    the grid (within 60 lines of it) are boxed together with the headings on their lines, the grid masked."""
    import gale_listener as gl
    lh = gl.line_height(words)
    inside = number_runs(words, lh, cut[0])
    if any(len(r) >= NUMBERED_RUN for r in inside):
        return None
    runs = [r for r in number_runs(words, lh) if len(r) >= NUMBERED_RUN
            and r[0][1] < box[3] + 60 * lh and r[-1][3] > box[1] - 60 * lh
            and r[0][0] > box[0] - 4 * (box[2] - box[0]) and r[0][0] < box[2] + 4 * (box[2] - box[0])]
    if not runs:
        return None
    left = min(r[0][0] for r in runs) - lh / 2
    top = min(r[0][1] for r in runs) - 2 * lh
    bottom = max(r[-1][3] for r in runs) + 2 * lh
    right = max(max(w[2] for w in r) for r in runs) + 6 * lh
    # The lists' headings standing within the page's numbered columns' span (or a column's width right of it) widen it to
    # the grid's far edge and take in the lines under the lowest of them, to a gap of three lines or a stop word (a list
    # set as running text under its heading has its numbers mid-line, no column of them to run up).
    heads = [w for w in words if gl.heading(w[4]) in ("ACROSS", "DOWN") and left - lh <= w[0] <= max(right, box[2] + lh)
             and top - 10 * lh <= w[1] <= bottom + 10 * lh]
    if heads:
        right = max(right, box[2] + lh)
        top = min([top] + [w[1] - lh for w in heads])
        last = max(w[3] for w in heads)
        for w in sorted((w for w in words if left <= (w[0] + w[2]) / 2 <= right and w[1] >= max(w[1] for w in heads) - lh / 2),
                        key=lambda w: w[1]):
            if STOP_WORD.match(w[4]) or TITLE_WORD.match(w[4]) or w[1] - last > 3 * lh:
                break
            last = max(last, w[3])
        bottom = max(bottom, last + lh / 2)
    box_ = (int(left), int(max(0, top)), int(right), int(bottom))
    mask = [tuple(int(v) for v in box)] if box[0] < box_[2] and box[2] > box_[0] and box[1] < box_[3] and box[3] > box_[1] else []
    return box_, mask


#: Bumped when a tall Across/Down heading box no longer leaves a gap that ends the lists' cut at it (lists_cut): pages read
#: with 4+ blank lights, or refused "no reading parses", whose cut the fix changes (tools/data/mephisto_tall_head.json)
#: are read again once.
TALL_HEAD = 1
TALL_HEAD_FILE = ROOT / "tools" / "data" / "mephisto_tall_head.json"
_TALL_HEAD_NAMES = None


def tall_head_names():
    """The bare GALE_*.pdf names whose cut TALL_HEAD changes (a committed list nothing writes)."""
    global _TALL_HEAD_NAMES
    if _TALL_HEAD_NAMES is None:
        _TALL_HEAD_NAMES = gi.committed_names(TALL_HEAD_FILE)
    return _TALL_HEAD_NAMES


#: Bumped when the lists' cut goes on down the left column past a solution heading standing in the right one (the
#: 1989-2004 pages print the Down column's foot beside "Solution to Mephisto N" while the Across list runs on under it in
#: the left column: its last clues were never in the block). Pages read with 4+ blank lights, a clue never read, whose
#: cut the fix changes (tools/data/mephisto_column_stop.json) are read again once.
COLUMN_STOP = 1
#: The stop heading stands right of this share of the cut's width (a heading in the left column ends the lists).
COLUMN_STOP_SHARE = 0.25
COLUMN_STOP_FILE = ROOT / "tools" / "data" / "mephisto_lead_fix.json"
_COLUMN_STOP_NAMES = None


def column_stop_names():
    """The bare GALE_*.pdf names whose lists' cut COLUMN_STOP changes (a committed list nothing writes: found by cutting
    every page left 4+ blank, a clue never read, with the fix off and on)."""
    global _COLUMN_STOP_NAMES
    if _COLUMN_STOP_NAMES is None:
        _COLUMN_STOP_NAMES = gi.committed_names(COLUMN_STOP_FILE)
    return _COLUMN_STOP_NAMES


def column_stop_cut(inside, stop, cut, lh, gl):
    """(box, masks) of lists_cut's cut when its stop heading `stop` stands in a right-hand column: the left column's lines
    that run on past the heading's height (to the next heading or stop, or a gap) join the cut, the right column from the
    heading down masked (it holds last week's answers). Without them the box's foot sliced through the left column's
    line level with the heading and lost the clues under it ("32-across: no clue read for it"). A "Down" heading at the
    left column's foot ends the lines above it (tail_strip stitches the Down list's head). The cut as it was when those
    lines open on no clue number and close on no count."""
    left, top, right, bottom = cut
    x_cut = stop[0] - lh / 2
    col = sorted((w for w in inside if w[3] > stop[1] and (w[0] + w[2]) / 2 < x_cut), key=lambda w: w[1])
    last, end, clues = stop[3], None, False
    for w in col:
        if w[1] - last > 2.5 * lh or STOP_WORD.match(w[4]):
            break
        edge = w[0] <= left + 0.1 * (right - left) + 2 * lh
        # A heading opens its line: "across" inside a clue ("see 16 across") is its word.
        if edge and gl.heading(w[4]) and not any(o[0] < w[0] and abs(o[1] + o[3] - w[1] - w[3]) < lh for o in col):
            if gl.heading(w[4]) == "DOWN":
                end = min(last + lh / 2, w[1] - 2)
            break
        last = max(last, w[3])
        clues = clues or bool(gl.COUNT_CLOSES.search(w[4])) or bool(edge and NUMBER_WORD.match(w[4]))
    if not clues:
        return (int(left), int(top), int(right), int(bottom + lh / 2)), []
    end = int(last + lh / 2 if end is None else end)
    return (int(left), int(top), int(right), end), [(int(x_cut), int(stop[1] - lh / 2), int(right), end)]


#: COLUMN_FOOT 1: column_stop_cut keeps the left column's lines beside and under the right column's stop heading, and a
#: word count split over two lines is one count. Due again: the pages in tools/data/mephisto_column_foot.json, whose
#: cached words left a light blank before and vote whole with the two fixes (a committed list nothing writes).
COLUMN_FOOT = 1
COLUMN_FOOT_FILE = ROOT / "tools" / "data" / "mephisto_column_foot.json"
_COLUMN_FOOT_NAMES = None


def column_foot_due(row):
    """Whether a ledger row is an incomplete page of the COLUMN_FOOT list read before it."""
    global _COLUMN_FOOT_NAMES
    if _COLUMN_FOOT_NAMES is None:
        _COLUMN_FOOT_NAMES = gi.committed_names(COLUMN_FOOT_FILE)
    return bool(row) and row.get("version") == VERSION and row.get("columnFoot", 0) < COLUMN_FOOT \
        and not row.get("whole") and not row.get("refused") and not row.get("failed") and row.get("file") in _COLUMN_FOOT_NAMES


#: Bumped when the lists printed ABOVE the grid (the Mephisto title, then the Across and Down headings and the clues, the
#: grid at the foot of its column: above_cut) are cut: the 1955-79 pages left with four or more blank lights, a clue
#: never read, are read again once. (Taking the wrapped cut out to a hanging Across heading, the 1971-01 page, read
#: 6 clues where 15 were: not done.)
ABOVE_FIX = 1


def above_cut(words, box):
    """above_narrow_cut's cut, else (ABOVE_WIDE) above_wide_cut's: the lists above the grid in its own column or running
    on across several page columns."""
    return above_narrow_cut(words, box) or (ABOVE_WIDE and above_wide_cut(words, box)) or None


def above_narrow_cut(words, box):
    """(box, masks) of the clue lists printed above the grid at `box` in its column, or None (ABOVE_FIX): the Across
    heading in the grid's column above it, the Down heading under that and a dozen clue numbers at the heading's edge
    above the grid; the cut runs from the Mephisto title above the Across heading down to the grid's top."""
    import gale_listener as gl
    lh = gl.line_height(words)
    near = [w for w in words if abs(w[0] - box[0]) < 3 * lh]
    across = [w for w in near if gl.heading(w[4]) == "ACROSS" and w[4][:1].isupper() and box[1] - 60 * lh < w[1] < box[1] - 8 * lh]
    if not across:
        return None
    a = max(across, key=lambda w: w[1])
    if not any(gl.heading(w[4]) == "DOWN" and a[1] + 5 * lh < w[1] < box[1] - 2 * lh for w in near):
        return None
    nums = [w for w in words if NUMBER_WORD.match(w[4]) and abs(w[0] - a[0]) < 2 * lh and a[1] < w[1] < box[1]]
    if len(nums) < 12:
        return None
    left, right = min([a[0]] + [w[0] for w in nums]) - lh / 2, box[2] + lh
    titles = [w for w in words if TITLE_WORD.match(w[4]) and left <= w[0] <= right and a[1] - 12 * lh < w[1] < a[1]]
    top = (min(titles, key=lambda w: w[1])[1] - lh / 2) if titles else a[1] - lh
    lines = [w[3] for w in words if left <= (w[0] + w[2]) / 2 <= right and a[1] <= w[1] < box[1]]
    bottom = min(max(lines), box[1] + lh)
    return (int(left), int(top), int(right), int(bottom)), [tuple(int(v) for v in box)]


#: Bumped when above_wide_cut cuts the lists set in several page columns over and beside the grid at the page's foot (the
#: Across heading above the grid, the Down heading in a later column, numbered columns on across the page): the 1970-89 pages
#: refused "no clue list on the page" it cuts are read again once (tools/data/mephisto_above_wide.json).
ABOVE_WIDE = 1
ABOVE_WIDE_FILE = ROOT / "tools" / "data" / "mephisto_above_wide.json"
_ABOVE_WIDE_NAMES = None


def above_wide_names():
    """The bare GALE_*.pdf names whose cut ABOVE_WIDE changes (a committed list nothing writes: found by cutting each
    refused page's lists with the fix off and on)."""
    global _ABOVE_WIDE_NAMES
    if _ABOVE_WIDE_NAMES is None:
        _ABOVE_WIDE_NAMES = gi.committed_names(ABOVE_WIDE_FILE)
    return _ABOVE_WIDE_NAMES


def number_columns(words, lh, top, box):
    """[(left x, [number words])] of the clue-number columns from y `top` down, left to right: three or more numbers
    standing first on their line (no word closing within a line's height before it) within two lines of one left edge,
    most of them rising down the column (a figure in a sentence or a grid's numbers do not)."""
    def first(w):
        return not any(o is not w and abs(o[1] - w[1]) < lh / 2 and 0 < w[0] - o[2] < lh for o in words)
    cols = []
    for w in sorted((w for w in words if NUMBER_WORD.match(w[4]) and top <= w[1] <= box[3] and first(w)
                                and not (box[0] <= w[0] <= box[2] and box[1] <= w[1] <= box[3])), key=lambda w: w[0]):
        if cols and w[0] - cols[-1][-1][0] < lh and w[0] - cols[-1][0][0] < 2.5 * lh:
            cols[-1].append(w)
        else:
            cols.append([w])
    out = []
    for c in cols:
        c.sort(key=lambda w: w[1])
        vals = [int(re.sub(r"\D", "", w[4])) for w in c]
        best = [[i] for i in range(len(c))]
        for i in range(len(c)):
            for j in range(i):
                if vals[j] < vals[i] and len(best[j]) + 1 > len(best[i]):
                    best[i] = best[j] + [i]
        run = max(best, key=len)
        if len(run) >= 3 and len(run) >= 0.45 * len(c):
            kept = [c[i] for i in run]
            out.append((sorted(w[0] for w in kept)[len(kept) // 2], kept))
    return out


def above_wide_cut(words, box):
    """(box, masks) of the clue lists set in several page columns above and beside the grid at `box` (ABOVE_WIDE), or
    None: the Across heading above the grid at its left edge (or left of it by up to a third of the grid's width), the
    Down heading in a later column above the grid's top, and the numbered columns running on right of the Across
    column at its pitch, up to the first gap in them. The cut runs from the title or the heading down to the solutions'
    heading, a gap of three lines or the page's foot, the grid masked."""
    import gale_listener as gl
    lh = gl.line_height(words)
    gw = box[2] - box[0]
    across = [w for w in words if gl.heading(w[4]) == "ACROSS" and w[4][:1].isupper() and box[0] - gw / 3 < w[0] < box[0] + 3 * lh
              and box[1] - 60 * lh < w[1] < box[1] - 8 * lh]
    if not across:
        return None
    a = max(across, key=lambda w: w[1])
    downs = [w for w in words if gl.heading(w[4]) == "DOWN" and w[0] > a[0] + 3 * lh and a[1] + 5 * lh < w[1] < box[1] - 2 * lh]
    if not downs:
        return None
    d = min(downs, key=lambda w: w[0])
    cols = number_columns(words, lh, a[1] - 3 * lh, box)
    first = next((i for i, c in enumerate(cols) if abs(c[0] - a[0]) < 2 * lh), None)
    if first is None:
        return None
    upto = [c[0] for c in cols[first:] if c[0] <= d[0] + lh]
    gaps = [b - x for x, b in zip(upto, upto[1:])]
    if not gaps or len(upto) < 2:
        return None
    pitch = min(gaps)
    chain = [upto[0]]
    last = None
    for x, nums in cols[first + 1:]:
        if x <= d[0] + lh:
            if 0.75 * pitch <= x - chain[-1] <= 1.3 * pitch:
                chain.append(x)
            continue
        # Right of the Down heading's column the numbers run on from the Down list's last clue there (the Down numbers
        # of the heading's own column, those under the heading), not from the top: a list of its own starts again at 1.
        if last is None:
            last = max([int(re.sub(r"\D", "", w[4])) for w in dict(cols)[chain[-1]] if w[1] > d[1]] or [0])
        first_num = int(re.sub(r"\D", "", nums[0][4]))
        if 0.75 * pitch <= x - chain[-1] <= 1.3 * pitch and first_num > last:
            chain.append(x)
            last = max(int(re.sub(r"\D", "", w[4])) for w in nums)
        else:
            break
    if chain[-1] < d[0] - lh:
        return None
    left, right = a[0] - lh / 2, chain[-1] + pitch - lh
    titles = [w for w in words if TITLE_WORD.match(w[4]) and left <= w[0] <= right and a[1] - 12 * lh < w[1] < a[1]]
    top = (min(titles, key=lambda w: w[1])[1] - lh / 2) if titles else a[1] - lh
    inside = sorted((w for w in words if left <= (w[0] + w[2]) / 2 <= right and w[3] > top and not (
        box[0] <= (w[0] + w[2]) / 2 <= box[2] and box[1] <= (w[1] + w[3]) / 2 <= box[3])), key=lambda w: w[1])
    bottom = top
    for w in inside:
        rest = " ".join(o[4] for o in sorted(inside, key=lambda o: o[0])
                        if o[0] >= w[0] - 1 and abs((o[1] + o[3]) / 2 - (w[1] + w[3]) / 2) < (w[3] - w[1]) / 2)
        if w[1] > d[1] and (STOP_LINE.match(rest) or STOP_WORD.match(w[4])):
            break
        if w[1] - bottom > 3 * lh and bottom > d[1]:
            break
        bottom = max(bottom, w[3])
    return (int(left), int(top), int(right), int(bottom + lh / 2)), [tuple(int(v) for v in box)]


def beside_cut(words, box):
    """(box, masks) of the clue lists printed to the right of the grid at `box` (the later pages set the grid at the
    page's left, the Across and Down columns beside it from the grid's top), or None: the Across heading right of the
    grid near its top and the Down heading beside it give the two columns' width; the lists run down to the first
    stop word or gap of three lines."""
    import gale_listener as gl
    lh = gl.line_height(words)
    heads = [w for w in words if gl.heading(w[4]) and box[1] - 6 * lh <= w[1] <= box[3] - 6 * lh and w[0] >= box[2] - lh
             and w[0] - box[2] < 4 * (box[2] - box[0])]
    across = [w for w in heads if gl.heading(w[4]) == "ACROSS"]
    if not across:
        return None
    a = min(across, key=lambda w: (abs(w[1] - box[1]), w[0]))
    downs = [w for w in heads if gl.heading(w[4]) == "DOWN" and w[0] > a[0] + 3 * lh and abs(w[1] - a[1]) < 3 * lh]
    if not downs:
        return None
    d = min(downs, key=lambda w: w[0])
    left, right = a[0] - lh / 2, d[0] + (d[0] - a[0]) - lh / 2
    top = a[1] - lh / 2
    return beside_foot(words, lh, left, top, right, d[1])


def beside_foot(words, lh, left, top, right, down_y):
    """(box, masks) of the lists between `left` and `right` from `top` down to the first stop word or gap of three lines
    (beside_cut's foot): the gap before the Down heading at `down_y` is GAP_BEFORE_DOWN lines."""
    inside = [w for w in words if left <= (w[0] + w[2]) / 2 <= right and w[3] > top]
    bottom = top
    for w in sorted(inside, key=lambda w: w[1]):
        rest = " ".join(o[4] for o in sorted(inside, key=lambda o: o[0])
                        if o[0] >= w[0] - 1 and abs((o[1] + o[3]) / 2 - (w[1] + w[3]) / 2) < (w[3] - w[1]) / 2)
        under = " ".join(o[4] for o in sorted(inside, key=lambda o: o[0])
                         if o[0] >= w[0] - 1 and 0.5 * lh < (o[1] + o[3]) / 2 - (w[1] + w[3]) / 2 < 1.7 * lh) \
            if STOP_WRAPPED.match(w[4]) else ""
        if w[1] > top + 6 * lh and (STOP_LINE.match(rest) or (under and STOP_LINE.match(w[4] + " " + under))):
            break
        if w[1] - bottom > (3 if bottom >= down_y else GAP_BEFORE_DOWN) * lh and bottom > top + 6 * lh:
            break
        bottom = max(bottom, w[3])
    return (int(left), int(top), int(right), int(bottom + lh / 2)), []


def left_pair_cut(words, box):
    """(box, masks) of the Across and Down lists set side by side in two columns LEFT of the grid at `box` (WIDE_BELOW; the
    1983 pages: the grid at the page's right, the two headings on one line a column's width apart, the lists' foot the grid's
    or under it), or None: beside_cut's cut mirrored. The Down heading stands right of the Across one and level with it,
    the Across heading within two grid widths of the grid; the lists end at the grid's left edge."""
    import gale_listener as gl
    lh = gl.line_height(words)
    wide = box[2] - box[0]
    heads = [w for w in words if gl.heading(w[4]) and box[1] - 6 * lh <= w[1] <= box[3] - 6 * lh and w[2] <= box[0] + lh
             and box[0] - w[0] < 2 * wide]
    for a in sorted((w for w in heads if gl.heading(w[4]) == "ACROSS"), key=lambda w: (abs(w[1] - box[1]), w[0])):
        downs = [w for w in heads if gl.heading(w[4]) == "DOWN" and w[0] > a[0] + 3 * lh and abs(w[1] - a[1]) < 8 * lh]
        if not downs:
            continue
        d = min(downs, key=lambda w: w[0])
        left, right = a[0] - lh / 2, min(d[0] + (d[0] - a[0]) - lh / 2, box[0] - lh / 2)
        if right - left < 2 * (d[0] - a[0]) * 0.6:
            continue
        top = a[1] - lh / 2
        cut = beside_foot(words, lh, left, top, right, d[1])
        if cut[0][3] - cut[0][1] >= 15 * lh:
            return cut
    return None


#: The line opening the entry rules under the early-1960s lists ("Solutions, addressed to Mephisto Crossword No 76").
STOP_RULES = re.compile(r"^\W*(?:solutions?|entries)\b", re.IGNORECASE)


def down_words(words, box, lh, gl):
    """The Down heading words right of the grid at `box` within its first page column (wrapped_cut)."""
    width = box[2] + lh - (box[0] - lh)
    right = box[0] - lh + 2 * width
    found = [w for w in words if gl.heading(w[4]) == "DOWN" and box[2] <= w[0] < right - 4 * lh
             and box[1] <= w[1] <= box[3] + 10 * lh]
    return found or missing_down(words, box, lh, right)


#: Bumped when only the Down heading the OCR never read in the wrapped lists' second column is placed (missing_down):
#: the pages refused "no clue list on the page" before 1990 are read again once.
DOWN_FIX = 1
ENUM_WORD = re.compile(r"^\W*\(\s*\d")


def missing_down(words, box, lh, right):
    """[a Down heading word] set where the Down clues start in the page column beside the grid at `box`, when the OCR
    read no heading there (DOWN_FIX: the Across clues carry on in that column and the Down heading is the one line it
    drops, "no clue list on the page"): the clue numbers at the column's left edge run up to the Across list's last
    and fall to a low number that the next two follow (a misread number, "1" for 27, is not followed by more low
    ones); the heading goes under the line of that last Across clue holding its enumeration. [] when no such
    drop stands in the column."""
    zone = [w for w in words if box[2] - lh / 2 <= w[0] < right - 4 * lh and box[1] <= w[1] <= box[3] + 10 * lh]
    nums = sorted((w for w in zone if NUMBER_WORD.match(w[4])), key=lambda w: w[1])
    if len(nums) < 8:
        return []
    edge = collections.Counter(int(w[0] // 24) for w in nums).most_common(1)[0][0]
    nums = [w for w in nums if abs(int(w[0] // 24) - edge) <= 1]
    vals = [int(re.sub(r"\D", "", w[4])) for w in nums]
    spare = None
    for i in range(len(nums) - 3):
        if vals[i] >= 12 and vals[i + 1] <= vals[i] - 8 and vals[i + 2] <= vals[i] - 8 and vals[i + 3] <= vals[i] - 8 \
                and vals[i + 1] < vals[i + 2] <= vals[i + 3] + 1 and vals[i + 3] - vals[i + 1] <= 6:
            a, b = nums[i], nums[i + 1]
            lines = sorted((w for w in zone if a[1] - lh / 2 <= w[1] < b[1] - lh / 2 and ENUM_WORD.match(w[4])),
                           key=lambda w: w[1])
            if not lines:
                # ENUM_FIX: the OCR read no enumeration on the last Across clue's lines (the 1970s pages' last Across
                # clue wraps to a line whose "(12)" it drops): the heading stands the line above the first Down clue.
                bottom = int(b[1] - 3)
                if spare is None and bottom - lh >= a[3]:
                    spare = [(int(a[0]), int(bottom - lh), int(a[0] + 4 * lh), bottom, "Down")]
                continue
            top = int(lines[0][3] + 2)
            return [(int(a[0]), top, int(a[0] + 4 * lh), int(top + lh), "Down")]
    if spare:
        return spare
    # ENUM_FIX: the last Across number misread as one digit and a first Down number as another ("34" read "3", "2" read
    # "1"): the first number of 1-2 after a gap of 2.8 lines or more that follows Across numbers of 12 or more is the
    # first Down clue's, the heading standing the line above it.
    for i in range(1, len(nums)):
        if vals[i] <= 2 and max(vals[max(0, i - 3):i]) >= 12 and nums[i][1] - nums[i - 1][1] >= 2.8 * lh \
                and i + 2 < len(nums) and vals[i + 1] <= vals[i + 2] + 1 \
                and nums[i][1] - nums[i - 1][3] >= 1.8 * lh:
            bottom = int(nums[i][1] - 4)
            return [(int(nums[i][0]), bottom - int(lh), int(nums[i][0] + 4 * lh), bottom, "Down")]
    return lone_heading(zone, nums, vals, lh) or empty_slot(zone, nums, vals, lh)


def lone_heading(zone, nums, vals, lh):
    """[a Down heading word] at the line of the column holding one short word of letters indented a little from the
    clue numbers' edge, the garbled "Down" ("own", DOWN_GAP): Across numbers of 12 or more stand within six lines
    above it and a low number (4 or less) within eight lines under it; the lines either side are close
    (under 1.8 lines). [] otherwise."""
    if not nums:
        return []
    edge = min(w[0] for w in nums)
    lines = collections.defaultdict(list)
    for w in zone:
        lines[int(w[1] // 12)].append(w)
    rows = sorted(sorted(g, key=lambda w: w[0]) for g in lines.values())
    ys = sorted(set(round(w[1]) for w in zone))
    for g in rows:
        if len(g) != 1:
            continue
        w = g[0]
        if not re.fullmatch(r"[A-Za-z]{2,7}[.,:]?", w[4]) or not edge + 0.4 * lh <= w[0] <= edge + 3 * lh:
            continue
        above = [v for n, v in zip(nums, vals) if w[1] - 6 * lh <= n[1] < w[1]]
        below = [v for n, v in zip(nums, vals) if w[1] < n[1] <= w[1] + 8 * lh]
        before = [y for y in ys if y < w[1] - 6]
        after = [y for y in ys if y > w[1] + 6]
        if above and max(above) >= 12 and below and min(below) <= 4 and before and after \
                and w[1] - max(before) < 1.8 * lh and min(after) - w[1] < 1.8 * lh:
            return [(int(edge), int(w[1]), int(edge + 4 * lh), int(w[3]), "Down")]
    return []


def empty_slot(zone, nums, vals, lh):
    """[a Down heading word] set in the empty line above the first Down number (DOWN_GAP): a number of 1-2 that
    follows numbers of 12 or more by two lines or more, three of the four numbers after it at 8 or less and rising,
    and no word standing in the line above it (the OCR dropped the heading there). [] otherwise."""
    for i in range(1, len(nums) - 3):
        top, bottom = int(nums[i][1] - lh - 4), int(nums[i][1] - 3)
        if vals[i] <= 2 and max(vals[max(0, i - 3):i]) >= 12 and nums[i][1] - nums[i - 1][1] >= 2 * lh \
                and sum(v <= 8 for v in vals[i + 1:i + 5]) >= 3 and vals[i + 1] <= vals[i + 3] \
                and not any(top + 5 <= (w[1] + w[3]) / 2 <= bottom - 5 for w in zone):
            return [(int(nums[i][0]), top, int(nums[i][0] + 4 * lh), bottom, "Down")]
    return []


#: Bumped when only the wrapped lists' column split changes (column_split): the pages read with four or more blank
#: lights, or refused "no reading parses", are read again once.
MID_FIX = 1


def column_split(words, box, mid, y0, y1, lh):
    """The x where wrapped_block splits the two page columns: half the cut's width (`mid`), moved left to the right
    column's own left edge when its clue numbers stand left of it (the grid is as wide as a page column and the next
    column starts a few pixels past it, so the half way line cut the numbers' first digit off: "no clue read for
    it"). The edge is the lowest x of a run of four or more clue numbers within 30 pixels, right of the grid."""
    xs = sorted(int(w[0]) for w in words if NUMBER_WORD.match(w[4]) and y0 <= w[1] <= y1 and box[2] - lh / 2 <= w[0] < mid + 4 * lh)
    for i, x in enumerate(xs):
        if x < mid and sum(1 for o in xs[i:] if o - x <= 30) >= 4:
            return int(min(mid, x - 8))
    return int(mid)


def wrapped_block(img, words, box, cut, gl):
    """The block (image, key) of the lists wrapped_cut found: the left column under the grid, then the right
    column down to the Down heading, stacked as one Across column, the Down clues under the heading in a column
    beside it, each under a heading word written into the block's cached words (as down_headed does)."""
    from PIL import Image
    lh = gl.line_height(words)
    down = min(down_words(words, box, lh, gl), key=lambda w: w[1])
    x0, y0, x1, y1 = cut[0]
    mid = column_split(words, box, x0 + (x1 - x0) / 2, y0, y1, lh)
    # SOLUTION_FIX: the entry rules and a notice box stand between the grid and the Across heading: the list opens at it.
    heads = [w for w in words if gl.heading(w[4]) == "ACROSS" and w[4][:1].isupper() and x0 <= w[0] < x0 + 8 * lh
             and box[3] <= w[1] < y1 - 4 * lh]
    top = int(min(heads, key=lambda w: w[1])[3]) + 2 if heads else int(box[3])
    parts = [(x0, top, mid, y1), (mid, y0, x1, int(down[1]) - 2)]
    pad, head = 12, 56
    across = [img.crop(p) for p in parts if p[3] > p[1]]
    wide = mid - x0
    foot = y1
    for again in (False, True):
        downs = (mid, int(down[3]) + 2, x1, foot)
        dimg = img.crop(downs)
        height = max(sum(c.height + pad for c in across), dimg.height) + head + pad
        canvas = Image.new(img.mode, (2 * wide + 60, height), "white")
        y = head
        for c in across:
            canvas.paste(c, (0, y))
            y += c.height + pad
        canvas.paste(dimg, (wide + 60, head))
        key = gl.image_key(canvas)
        path = gl.OCR_CACHE / f"{key}.page.{gl.ocr_clues.reader_key('times')}.json"
        got = gl.page_words(canvas, key)
        # SOLUTION_FIX: the cut ran on past the Down clues into last week's solution ("Mephisto Crossword No 675
        # Across", then its wordplay notes numbered like clues): the Down column stops above that heading.
        stop = solution_stop(got, wide + 60, head, lh)
        if stop is None or again:
            break
        foot = min(foot, downs[1] + int(stop) - head - 6)
    if not any(w[4] == "Across" and w[0] == 4 for w in got):
        gl.write_whole(path, json.dumps([list(w) for w in got] + [[4, 4, 200, head - 8, "Across"],
                                                                     [wide + 64, 4, wide + 200, head - 8, "Down"]]))
    return canvas, key


#: Bumped when headless_tail no longer takes a stray small number (a diagram's figure) between two Across clues for the
#: foot of the Across list's Down clues (it stitched the lists' tail over the right column and lost the Down list):
#: the 1955-79 pages left with two or more blank lights are read again once.
STRAY_FIX = 1

#: Bumped when wrapped_cut no longer ends the lists at the gap between the grid (and last week's answers beside it) and
#: the entry rules that open the Across list (the 1970s pages: a chess position or the notice box stands between, the
#: cut stopped at the grid's foot and the Across clues were never cut): the 1955-79 pages left with four or more blank
#: lights, a clue never read, are read again once.
GAP_FIX = 1


#: Bumped when only the wrapped lists' Down column stops above last week's solution heading (solution_stop): the pages
#: read with four or more blank lights, or refused "no reading parses", are read again once.
SOLUTION_FIX = 1
#: The word "Crossword" as the OCR reads it (the heading "Mephisto Crossword No 675 Across" of last week's solution).
CROSSWORD_WORD = re.compile(r"^\W*cr[o0]\w{0,2}s\w{0,2}w\w{0,3}d\W*$", re.IGNORECASE)


def solution_stop(got, left, head, lh):
    """The y (in the block's words `got`) of the line holding "Crossword" in the Down column (x from `left`) at least
    six lines under the block's heading row `head`, or None: last week's solution heading under the Down clues."""
    hits = [w[1] for w in got if w[0] >= left - 12 and w[1] > head + 6 * lh and CROSSWORD_WORD.match(w[4])]
    return min(hits) if hits else None


#: A word opening the page's foot notice under the lists ("Published by Times Newspapers", "Advertising Departments").
STOP_FOOT = re.compile(r"^\W*(?:published|advertising)\W*$", re.IGNORECASE)


def rules_head(inside, rule, lh, gl):
    """Whether the entry rules at the word `rule` open the lists rather than close them (SOLUTION_FIX: the 1965-79
    pages print "Solutions, addressed to Mephisto Crossword No N ..." under the grid, the Across heading and its
    clues under that in the same column): an Across heading or a clue number stands in the column within ten lines
    under the rules."""
    for v in inside:
        if 0 < v[1] - rule[1] < 12 * lh and abs(v[0] - rule[0]) < 4 * lh and (
                gl.heading(v[4]) == "ACROSS" or (v[1] - rule[1] > 2.5 * lh and NUMBER_WORD.match(v[4]))):
            return True
    return False


#: Bumped when wrapped_cut takes the right column's first Across clues standing ABOVE the grid's top (rise_top): the 1960-88
#: wrapped pages (the Across list under the grid carried on in the column beside it, which starts higher than the grid)
#: lost those clues to the cut ("no clue read for it": the OCR and the VLM both read a strip that never held them).
RISE_FIX = 1
#: Most clue numbers rise_top takes above the grid's top, and the lines of gap it allows between two of them.
RISE_NUMBERS = 12
RISE_GAP = 4


def rise_top(words, box, lh, top, down):
    """`top` (the wrapped cut's top, the grid's) lifted to the first Across clue of the right column when it stands
    above the grid: the clue numbers in the column's number x (the Down heading's) above `top` that run up in
    steps, each number less than the one under it by six or fewer and a gap of RISE_GAP lines or less, from the
    nearest number at or under `top` (the column's own, so a neighbour's text above is not taken)."""
    x = down[0]
    col = sorted((w for w in words if NUMBER_WORD.match(w[4]) and abs(w[0] - x) <= 14 and w[1] < down[1]),
                 key=lambda w: w[1])
    under = [w for w in col if w[1] >= top]
    above = [w for w in col if w[1] < top]
    if not under or not above:
        return top
    def value(w):
        return int(w[4].rstrip(".,"))
    nxt, got = under[0], []
    for w in reversed(above):
        if len(got) >= RISE_NUMBERS or nxt[1] - w[1] > RISE_GAP * lh or not 0 < value(nxt) - value(w) <= 6:
            break
        got.append(w)
        nxt = w
    return min(top, got[-1][1] - lh / 2) if got else top


def wrapped_cut(words, box):
    """(box, masks) of the 1960-64 lists, printed in two page columns the grid's width each: the Across clues
    under the grid in the left one and carried on beside the grid in the right one, the Down heading standing in
    that column; the grid itself masked. None when no Down heading stands right of the grid, in its first
    column's width. The lists run down to the entry rules ("Solutions, addressed to ...") or a gap of three
    lines under the grid."""
    import gale_listener as gl
    lh = gl.line_height(words)
    width = box[2] + lh - (box[0] - lh)
    left = box[0] - lh
    right = left + 2 * width
    downs = down_words(words, box, lh, gl)
    if not downs:
        return None
    top = box[1] - lh / 2
    if RISE_FIX:
        top = rise_top(words, box, lh, top, min(downs, key=lambda w: w[1]))
    inside = sorted((w for w in words if left <= (w[0] + w[2]) / 2 <= right and w[3] > top
                     and not (box[0] <= (w[0] + w[2]) / 2 <= box[2] and box[1] <= (w[1] + w[3]) / 2 <= box[3])),
                    key=lambda w: w[1])
    bottom = box[3]
    for w in inside:
        if w[1] <= box[3]:
            continue
        if w[1] > box[3] + 3 * lh and STOP_RULES.match(w[4]) and min(abs(w[0] - left), abs(w[0] - left - width)) < 4 * lh \
                and not rules_head(inside, w, lh, gl):
            break
        if STOP_FOOT.match(w[4]) and w[1] > box[3] + 3 * lh:
            break
        # GAP_FIX: entry rules that open the Across list stand under a gap of more than three lines (last week's answers
        # beside the grid end first): the lists go on from them.
        opens = GAP_FIX and any(-lh < r[1] - w[1] < 12 * lh for r in inside if STOP_RULES.match(r[4]) and r[1] > box[3] + 3 * lh
                                and abs(r[0] - left) < 4 * lh and rules_head(inside, r, lh, gl))
        # HEADING_GAP: the Across heading under the grid stands below a gap of 4-11 lines (an advertisement or a bridge
        # column's tail between it and the Down column's foot beside the grid): the lists go on to it, not stop at the gap.
        reaches = HEADING_GAP and any(0 < r[1] - bottom < HEADING_GAP_LINES * lh and abs(r[0] - left) < 4 * lh
                                      and gl.heading(r[4]) == "ACROSS" and r[1] > box[3] for r in inside)
        if w[1] - bottom > 3 * lh and not opens and not (reaches and w[1] - bottom < HEADING_GAP_LINES * lh):
            break
        bottom = max(bottom, w[3])
    return (int(left), int(top), int(right), int(bottom + lh / 2)), [tuple(int(v) for v in box)]


#: Bumped when wrapped_cut goes on over the gap before an Across heading under the grid (HEADING_GAP_LINES lines at
#: most; the 1988 pages' Down column ends beside the grid, an advertisement stands between it and the Across list under
#: the grid): the pages before 1989 read with four or more blank lights, a clue never read, are read again once.
HEADING_GAP = 1
HEADING_GAP_LINES = 12
HEADING_GAP_FILE = ROOT / "tools" / "data" / "mephisto_heading_gap.json"
_HEADING_GAP_NAMES = None


def heading_gap_names():
    """The bare GALE_*.pdf names whose wrapped cut HEADING_GAP changes (a committed list nothing writes: found by
    cutting every 1960-88 page left 4+ blank, a clue never read, with the fix off and on)."""
    global _HEADING_GAP_NAMES
    if _HEADING_GAP_NAMES is None:
        _HEADING_GAP_NAMES = gi.committed_names(HEADING_GAP_FILE)
    return _HEADING_GAP_NAMES


#: A line opening the notes or last week's answers under the early-1960s Down clues.
STOP_NOTES = re.compile(r"^\W*(?:notes|solutions?)\b", re.IGNORECASE)


#: Bumped when left_cut reads the lists left of the grid with the Across heading further out or lower than the
#: grid's top (the title between), and sets a Down heading the OCR garbled where the column's numbers fall (missing_down):
#: the 1960s pages refused "no reading parses" or "no clue list on the page" are read again once.
LEFT_GAP = 1


#: Bumped when the lists under the grid are cut out to the clue numbers left of it (wide_below_cut): the pages whose lists
#: stand wider than the grid, the Across heading and the clue numbers left of the grid's edge, cut off at it and refused
#: "no clue list on the page", are read again once (tools/data/mephisto_wide_below.json lists the pages whose cut it changes).
WIDE_BELOW = 1
WIDE_BELOW_FILE = ROOT / "tools" / "data" / "mephisto_wide_below.json"
_WIDE_BELOW_NAMES = None


def wide_below_names():
    """The bare GALE_*.pdf names whose cut WIDE_BELOW changes (a committed list nothing writes: found by cutting each
    refused page's lists with the fix off and on)."""
    global _WIDE_BELOW_NAMES
    if _WIDE_BELOW_NAMES is None:
        _WIDE_BELOW_NAMES = gi.committed_names(WIDE_BELOW_FILE)
    return _WIDE_BELOW_NAMES


def wide_below_cut(words, box, cut):
    """(box, masks) of the clue lists under the grid at `box` when they stand wider than the grid (WIDE_BELOW), else None.
    `cut` is the lists_cut taken: it holds no Across heading, while one stands under the grid left of its edge with the
    clue numbers rising in a column at or left of it (the lists' own margin lies outside the grid's, the cut clipped the
    heading and the numbers). The lists are cut again from that heading's left edge to the right end of the lines
    standing beside it (words no more than two and a half lines apart), their foot where lists_cut puts it."""
    import gale_listener as gl
    lh = gl.line_height(words)
    (x0, y0, x1, y1), _ = cut
    heads = [w for w in words if gl.heading(w[4]) == "ACROSS" and box[3] < w[1] < box[3] + 40 * lh
             and box[0] - 8 * lh <= w[0] < x0 + lh / 2 and w[2] <= x1]
    for a in sorted(heads, key=lambda w: w[1]):
        nums = [w for w in words if NUMBER_WORD.match(w[4]) and a[3] <= w[1] <= a[3] + 14 * lh and a[0] - 6 * lh <= w[0] <= a[0] + lh
                and not any(o is not w and abs(o[1] - w[1]) < lh / 2 and 0 < w[0] - o[2] < lh for o in words)]
        vals = [int(re.sub(r"\D", "", w[4])) for w in sorted(nums, key=lambda w: w[1])]
        if len(vals) < 4 or sum(1 for p, q in zip(vals, vals[1:]) if p <= q) < 0.7 * (len(vals) - 1):
            continue
        left = min(a[0], min(w[0] for w in nums)) - lh / 2
        line = sorted((w for w in words if a[1] <= w[1] <= y1 and w[0] >= left), key=lambda w: w[0])
        right = x1
        reach = {}
        for w in line:
            row = round((w[1] + w[3]) / 2 / lh)
            if row not in reach:
                if w[0] > left + 6 * lh:
                    reach[row] = None      # the line opens past the lists' margin: another column's, or an advertisement
                    continue
                reach[row] = w[2]
            elif reach[row] is not None and w[0] - reach[row] <= 2.5 * lh:
                reach[row] = max(reach[row], w[2])
        if any(reach.values()):
            right = max(right, max(v for v in reach.values() if v))
        again = lists_cut(words, (int(left + lh), box[1], int(right - lh), box[3]))
        if again[0][1] > a[1]:
            again = ((again[0][0], int(a[1] - lh), again[0][2], again[0][3]), again[1])
        # The Down heading must stand in it too, under the Across one, or the lists are not these.
        if any(gl.heading(w[4]) == "DOWN" and again[0][0] <= (w[0] + w[2]) / 2 <= again[0][2] and a[1] + 6 * lh < w[1] <= again[0][3]
               for w in words):
            return again
    return None


def under_cut(words, box):
    """lists_cut, else (WIDE_BELOW) wide_below_cut's where the lists stand wider than the grid."""
    cut = lists_cut(words, box)
    if not WIDE_BELOW:
        return cut
    import gale_listener as gl
    (x0, y0, x1, y1), _ = cut
    if any(gl.heading(w[4]) == "ACROSS" and x0 <= (w[0] + w[2]) / 2 <= x1 and y0 - gl.line_height(words) <= w[1] <= y1
           for w in words):
        return cut
    return wide_below_cut(words, box, cut) or left_pair_cut(words, box) or cut


def left_cut(words, box):
    """(Across heading, Down heading) of the early-1960s lists printed LEFT of the grid at `box` (LEFT_FIX: the grid
    stands in the page's right-hand corner, the Across clues in the column beside it from the grid's top, the Down
    heading in that column under them, the Down clues on under it and in the column under the grid), or None.
    LEFT_GAP: the Across heading may stand up to a grid's width and a third further left, and 12 lines under the
    grid's top; a Down heading the OCR dropped is set where the column's clue numbers fall (missing_down)."""
    import gale_listener as gl
    lh = gl.line_height(words)
    wide = box[2] - box[0]
    heads = [w for w in words if gl.heading(w[4]) and w[2] <= box[0] + lh and box[0] - 1.35 * wide < w[0]
             and box[1] - 6 * lh <= w[1] <= box[3] + 4 * lh]
    across = [w for w in heads if gl.heading(w[4]) == "ACROSS" and abs(w[1] - box[1]) < 12 * lh]
    if not across and LEFT_TITLE:
        a = title_head(words, box, lh, wide)
        if a is None:
            return None
    elif not across:
        return None
    else:
        a = min(across, key=lambda w: abs(w[1] - box[1]))
    downs = [w for w in heads if gl.heading(w[4]) == "DOWN" and abs(w[0] - a[0]) < 4 * lh and w[1] > a[1] + 6 * lh]
    if downs:
        return a, min(downs, key=lambda w: w[1])
    lists = [w for w in words if a[0] - 3 * lh <= w[0] < box[0] - lh / 2 and w[1] >= a[1]]
    fake = (0, a[1], int(a[0] - 3 * lh) + lh / 2, box[3] + 15 * lh)
    got = missing_down(lists, fake, lh, box[0] - lh / 2 + 4 * lh)
    if got and got[0][1] > a[1] + 6 * lh:
        return a, got[0]
    return None


#: Bumped when left_cut sets the Across heading the OCR never read (title_head): the early-1960s pages with the lists
#: left of the grid, the Across clues opening straight under the "MEPHISTO CROSSWORD" title (tools/data/mephisto_left_title.json
#: lists the pages whose cut it changes), refused "no clue list on the page", are read again once.
LEFT_TITLE = 1
LEFT_TITLE_FILE = ROOT / "tools" / "data" / "mephisto_left_title.json"
_LEFT_TITLE_NAMES = None


def left_title_names():
    """The bare GALE_*.pdf names whose cut LEFT_TITLE changes (a committed list nothing writes: found by cutting each
    refused page's lists with the fix off and on)."""
    global _LEFT_TITLE_NAMES
    if _LEFT_TITLE_NAMES is None:
        _LEFT_TITLE_NAMES = gi.committed_names(LEFT_TITLE_FILE)
    return _LEFT_TITLE_NAMES


#: Bumped when the pages refused "no clue list on the page" by an older cut are read again once: a refusal is the lists'
#: block holding no Across/Down heading and no numbered column (gale_listener.read_page), and the cuts since (left_cut,
#: numbered_cut, side_strip, wide_below_cut ...) now lay a block that holds them. Rule: a refused page is due when the
#: block the present code cuts passes that test (tools/data/mephisto_no_list.json: found by cutting each refused page's
#: block with the present code and applying the test; nothing writes it).
NO_LIST = 1
NO_LIST_FILE = ROOT / "tools" / "data" / "mephisto_no_list.json"
_NO_LIST_NAMES = None


def no_list_names():
    """The bare GALE_*.pdf names whose present block passes the no-clue-list test (a committed list nothing writes)."""
    global _NO_LIST_NAMES
    if _NO_LIST_NAMES is None:
        _NO_LIST_NAMES = gi.committed_names(NO_LIST_FILE)
    return _NO_LIST_NAMES


#: Bumped when the pages refused "no reading parses" by an older cut are read again once: the cuts since (wrapped_cut, left_cut,
#: numbered_cut, side_strip, wide_below_cut ...) lay a block whose readers parse, so the page no longer refuses. Rule: a page
#: refused "no reading parses" is due when the present code's read of it does not refuse so (tools/data/mephisto_no_parse.json:
#: found by reading each refused page with the present code; nothing writes it, filed pages are never in it).
NO_PARSE = 1
NO_PARSE_FILE = ROOT / "tools" / "data" / "mephisto_no_parse.json"
_NO_PARSE_NAMES = None


def no_parse_names():
    """The bare GALE_*.pdf names refused "no reading parses" that the present code reads past (a committed list)."""
    global _NO_PARSE_NAMES
    if _NO_PARSE_NAMES is None:
        _NO_PARSE_NAMES = gi.committed_names(NO_PARSE_FILE)
    return _NO_PARSE_NAMES


def title_head(words, box, lh, wide):
    """[an Across heading word] set at the first clue of the lists left of the grid at `box` when the OCR read no
    Across heading (LEFT_TITLE): the "MEPHISTO" title stands in the column left of the grid, within the rows the
    heading words are looked for in (a grid's width and a third out, six lines above the grid's top to four under its
    foot), and the column's clue numbers (its most common left edge) run on under it; the heading stands at the title's
    foot, the first number of the column under it. None when no title or no such column."""
    titles = [w for w in words if TITLE_WORD.match(w[4]) and w[2] <= box[0] + lh and box[0] - 1.35 * wide < w[0]
              and box[1] - 6 * lh <= w[1] <= box[3] + 4 * lh]
    if not titles:
        return None
    t = min(titles, key=lambda w: abs(w[1] - box[1]))
    nums = [w for w in words if NUMBER_WORD.match(w[4]) and t[3] <= w[1] <= t[3] + 8 * lh
            and box[0] - 1.35 * wide < w[0] < box[0] - lh]
    if len(nums) < 2:
        return None
    return (int(min(w[0] for w in nums)), int(t[3]), int(t[2]), int(t[3]), "Across")


def notes_box(words, under, box, lh):
    """(x0, y0, x1, y1) of the notes and last week's answers' box ("NOTES", "SOLUTION TO No. N") standing in the left
    end of the `under` strip of left_block, to be whited out (HEAD_ROW_FIX: its lines ran into the Down clues of the
    column right of it): from the line of its heading down to the strip's foot, out to the first gap of a line and a
    half in the words under that heading. None when no heading stands in the strip, or no gap."""
    x0, y0, x1, y1 = under
    heads = sorted((w for w in words if STOP_NOTES.match(w[4]) and x0 <= (w[0] + w[2]) / 2 <= x1
                    and box[3] + 3 * lh < w[1] < y1), key=lambda w: w[1])
    if not heads:
        return None
    top = heads[0][1]
    xs = sorted(int(w[0]) for w in words if NUMBER_WORD.match(w[4]) and top < w[1] < y1 and x0 + 6 * lh < w[0] < x1)
    best = None
    for i, x in enumerate(xs):
        run = sum(1 for o in xs[i:] if o - x <= 30)
        if run >= 5 and (best is None or run > best[0]):
            best = (run, x)
    if best is None:
        return None
    return (int(x0), int(top - 2), int(best[1] - 8), int(y1))


def left_block(img, words, box, heads, gl):
    """The block (image, key) of the lists left_cut found: the Across column, then the Down column (the clues under
    the Down heading in the left column, then those under the grid), stacked as wrapped_block does, each under a
    heading word written into the block's cached words. None when no clue stands under the Down heading."""
    from PIL import Image
    a, d = heads
    lh = gl.line_height(words)
    # The headings stand centred over the column, which is the grid's width and ends a line before the grid.
    # The clue numbers stand left of that (about a line and a half further), so the cut goes out to them.
    left = int(min(box[0] - 3 * lh - (box[2] - box[0]), a[0] - 3 * lh))
    gx0, gx1 = int(box[0] - lh), int(box[2] + lh)

    def foot(x0, x1, top, notes):
        bottom = top
        for w in sorted((w for w in words if x0 <= (w[0] + w[2]) / 2 <= x1 and w[1] >= top), key=lambda w: w[1]):
            if w[1] - bottom > 3 * lh and bottom > top:
                break
            if bottom > top + 3 * lh and ((notes and STOP_NOTES.match(w[4])) or STOP_RULES.match(w[4])):
                break
            bottom = max(bottom, w[3])
        return int(bottom + lh / 2)

    mid = int(box[0] - lh / 2)
    # HEAD_ROW_FIX: the heading's box runs a line's height or more (the OCR merged the first clue line into it), so a cut
    # at its foot sliced the first clue's line ("1 alsy cou De" for "1 Daisy could be"): the cut starts at the
    # heading's top, a line high, and the heading's own ink is whited out.
    a_top, d_top = int(a[1]) - 2, int(d[1]) - 2
    parts = [(left, a_top, mid, d_top)]
    down_left = (left, d_top, mid, foot(left, mid, int(d[3]) + 2, True))
    under = (gx0, int(box[3]), gx1, foot(gx0, gx1, int(box[3]), False))
    pieces = [p for p in (down_left, under) if p[3] - p[1] > 2 * lh]
    if not pieces or parts[0][3] <= parts[0][1]:
        return None
    pad, head = 12, 56
    def whited(p, h):
        from PIL import ImageDraw
        c = img.crop(p)
        ImageDraw.Draw(c).rectangle([int(h[0]) - 4 - p[0], int(h[1]) - 2 - p[1], int(h[2]) + 4 - p[0],
                                     int(min(h[3], h[1] + 0.9 * lh)) + 1 - p[1]], fill="white")
        return c

    across = whited(parts[0], a)
    crops = [whited(p, d) if p is down_left else img.crop(p) for p in pieces]
    rect = notes_box(words, under, box, lh)
    if rect and under in pieces:
        from PIL import ImageDraw
        ImageDraw.Draw(crops[pieces.index(under)]).rectangle(
            [rect[0] - under[0], rect[1] - under[1], rect[2] - under[0], rect[3] - under[1]], fill="white")
    wide = max([across.width] + [c.width for c in crops])
    height = max(across.height, sum(c.height + pad for c in crops)) + head + pad
    canvas = Image.new(img.mode, (2 * wide + 60, height), "white")
    canvas.paste(across, (0, head))
    y = head
    for c in crops:
        canvas.paste(c, (wide + 60, y))
        y += c.height + pad
    key = gl.image_key(canvas)
    path = gl.OCR_CACHE / f"{key}.page.{gl.ocr_clues.reader_key('times')}.json"
    got = gl.page_words(canvas, key)
    if not any(w[4] == "Across" and w[0] == 4 for w in got):
        gl.write_whole(path, json.dumps([list(w) for w in got] + [[4, 4, 200, head - 8, "Across"],
                                                                     [wide + 64, 4, wide + 200, head - 8, "Down"]]))
    return canvas, key


#: A clue number as the OCR reads it opening a line.
NUMBER_WORD = re.compile(r"^\d{1,2}[.,]?$")


#: A clue number printed bare (1995-99 print "5 Cry echoed", no stop after it).
BARE_NUMBER = re.compile(r"^\d{1,2}$")
#: A clue line a RapidOCR reader boxes whole, its number bare ("18 Doctor fluids and they may not remain").
BARE_LINE = re.compile(r"^(\d{1,2})(?=\s+[\"'\u2018\u201c(]?[A-Za-z])")
#: Bare numbers standing within this of each other's left edge, at least BARE_RUN of them, are a clue column's.
BARE_STEP, BARE_RUN = 12, 4


#: Bumped when a heading hanging in the margin left of its list's first number ("ACROSS 1. Like something...", the
#: heading less than gale_listener.ALONE from the number, so no heading alone on its line) is narrowed to stand
#: alone (hung_heads), and the cut under the grid takes in a hanging Across heading (lists_cut): the pages refused
#: "no reading parses" or "no clue list on the page" are read again once.
HANG_FIX = 1
#: Bumped when a DOWN list whose lines hang left of its clue numbers is cut at its column's own edge
#: (gale_listener.down_left / hanging_left): only the pages in tools/data/mephisto_down_left.json (a committed list nothing
#: writes: the pages whose cached readings' clue text that cut changes) are read again.
DOWN_LEFT = 1
DOWN_LEFT_FILE = ROOT / "tools" / "data" / "mephisto_down_left.json"


def down_left_names():
    """The bare GALE_*.pdf names DOWN_LEFT is due on (none when the list is missing)."""
    return gi.committed_names(DOWN_LEFT_FILE)


def hung_heads(words, gl):
    """`words` with each ACROSS/DOWN heading word that stands on a clue's line, left of the clue's number and nearer
    it than gale_listener.ALONE, narrowed (its right edge pulled in) to stand ALONE from that number: the heading
    stays where it is, and is found as the heading of the list. `words` itself when none is."""
    out, changed = list(words), False
    for i, w in enumerate(words):
        if gl.heading(w[4]) not in ("ACROSS", "DOWN"):
            continue
        h = w[3] - w[1]
        line = [o for o in words if o is not w and abs((o[1] + o[3]) / 2 - (w[1] + w[3]) / 2) < h / 2]
        if not line or any(o[2] <= w[0] + h for o in line):
            continue
        first = min(line, key=lambda o: o[0])
        if first[0] < w[2] or first[0] - w[2] >= gl.ALONE or not re.match(r"^\d{1,2}[.,]?$", first[4]):
            continue
        edge = int(first[0] - gl.ALONE - 1)
        if edge <= w[0] + (w[2] - w[0]) / 3:
            continue
        # Raised a line (just above its clue's line): the heading stands alone on its row, as list_lines wants it.
        out[i], changed = (w[0], w[1] - h, edge, w[3] - h, w[4]), True
    return out if changed else words


#: Bumped when a reader's lines opening on a bare number in the Down column ("1 How to get a rug") are split into the
#: number and the words when the Across and Down headings stand side by side (split_down_numbers): the Listener's
#: down_left finds the Down column's left edge from bare numbers, and a RapidOCR reading has none (a line is one box),
#: so a gutter narrower than gale_listener.GUTTER or bridged by a long clue line ran the two columns together as one
#: run of lines (clues cut short of their last line and count; clues of another puzzle on the page laid on the lights).
#: The pages whose clues show it (tools/data/mephisto_split_fix.json) are read again once.
SPLIT_FIX = 1
SPLIT_FIX_FILE = ROOT / "tools" / "data" / "mephisto_split_fix.json"
LINE_NUMBER = re.compile(r"^(\d{1,2})\s+(?=\S)")


_SPLIT_FIX_NAMES = None


def split_fix_names():
    """The bare GALE_*.pdf names SPLIT_FIX is read again for (a committed list nothing writes: the held Mephisto files with three or
    more clues whose count was not read off the print, the three corrected by hand left out)."""
    global _SPLIT_FIX_NAMES
    if _SPLIT_FIX_NAMES is None:
        _SPLIT_FIX_NAMES = gi.committed_names(SPLIT_FIX_FILE)
    return _SPLIT_FIX_NAMES


def split_down_numbers(words, gl):
    """`words` with each line box under the DOWN heading, standing at the heading's left edge (within gale_listener.COLUMN_STEP)
    and opening on a bare clue number and a space, cut into the number's box and the rest's, as a Tesseract page reading
    has them. Only when the ACROSS and DOWN headings stand side by side (DOWN right of ACROSS, level with it); `words`
    itself otherwise. The cut falls by character share of the box's width."""
    pair = gl.list_heads(words)
    if not pair or pair[1][0] <= pair[0][2] or abs(pair[1][1] - pair[0][1]) > pair[0][3] - pair[0][1]:
        return words
    down, out, changed = pair[1], [], False
    for w in words:
        m = LINE_NUMBER.match(w[4])
        if m and w[1] > down[1] and abs(w[0] - down[0]) <= gl.COLUMN_STEP and not any(
                o[0] == w[0] and o[1] == w[1] and o[4] == m.group(1) for o in words):
            at = w[0] + (w[2] - w[0]) * len(m.group(0)) / len(w[4])
            out += [(w[0], w[1], int(at - (w[2] - w[0]) / len(w[4])), w[3], m.group(1)), (int(at), w[1], w[2], w[3], w[4][m.end():])]
            changed = True
        else:
            out.append(w)
    return out if changed else words


def bare_stops(words):
    """`words` put in the form the Listener's readers open on when no clue column is found in them
    (gale_listener.column_lefts needs a stop after a number): the bare numbers lined up at a column's left edge
    (BARE_RUN or more) are given their stop, and an Across heading is put over the leftmost column's first number
    when none is read (the 1995-99 lists print no heading over the left column, or the OCR reads it as a word):
    "no clue list on the page". `words` itself (the same list) when its columns are found already or no bare column
    stands in it. This is gale_listener.WORD_FIX while a Mephisto is read; nothing is written to the OCR cache
    (down_headed's rewrite apart)."""
    import statistics
    import gale_listener as gl
    words = hung_heads(words, gl)
    if SPLIT_FIX:
        words = split_down_numbers(words, gl)
    if gl.column_lefts(words):
        return words
    nums = [w for w in words if BARE_NUMBER.match(w[4]) or BARE_LINE.match(w[4])]
    aligned = [w for w in nums if sum(abs(o[0] - w[0]) <= BARE_STEP for o in nums) >= BARE_RUN]
    if len(aligned) < 2 * BARE_RUN:
        return words
    mark = {id(w) for w in aligned}
    out = [(*w[:4], BARE_LINE.sub(r"\1.", w[4]) if BARE_LINE.match(w[4]) else w[4] + ".") if id(w) in mark else w for w in words]
    if not any(gl.heading(w[4]) == "ACROSS" for w in gl.headings(words)):
        left = min(w[0] for w in aligned)
        col = [w for w in aligned if w[0] - left <= BARE_STEP]
        if HEADLESS_FIX:
            # HEADLESS_FIX: a column's numbers are ragged by more than BARE_STEP end to end (x 9 to 27 on the 2002 pages): the
            # column is the chain of left edges each within BARE_STEP of the one before, so its first number is not
            # taken for a lower one and the clues above the heading dropped as the page before's.
            col = []
            for w in sorted(aligned, key=lambda w: w[0]):
                if col and w[0] - col[-1][0] > BARE_STEP:
                    break
                col.append(w)
        first = min(col, key=lambda w: w[1])
        h = max(10, int(statistics.median(w[3] - w[1] for w in aligned)))
        head = (int(left), max(0, int(first[1]) - h - 4), int(left) + 4 * h, max(1, int(first[1]) - 4), "Across")
        # The heading's own letters read as a word ("cross") lie under it: they go, as lend_heads drops them.
        out = [w for w in out if not (head[0] - 10 <= (w[0] + w[2]) / 2 <= head[2] + 10
                                      and head[1] - 4 <= (w[1] + w[3]) / 2 <= head[3] + 4)]
        out.append(head)
    return out


def down_headed(block, gl):
    """`block` (image, key) of the clue lists with its page words given a "Down" heading word when the Across
    heading is read and no Down one is (the right-hand column is printed under no heading: the lists then read as
    one, "no reading parses"): the heading is put over the right column's first line, at its left edge. The cached
    words of the block are rewritten (the other readers take the heading from them, gale_listener.lend_heads)."""
    import statistics
    img, key = block
    words = bare_stops(gl.page_words(img, key))
    heads = gl.headings(words)
    across = next((w for w in sorted(heads, key=lambda w: w[1]) if gl.heading(w[4]) == "ACROSS"), None)
    if across is None or any(gl.heading(w[4]) == "DOWN" for w in heads):
        return block
    nums = [w for w in words if NUMBER_WORD.match(w[4]) and w[0] > across[0] + 0.3 * img.width]
    if len(nums) < 5:
        return block
    edge = statistics.median(w[0] for w in nums)
    col = [w for w in words if edge - 15 <= w[0] and w[1] >= 0 and re.search(r"\w", w[4])
           and abs(w[0] - edge) < 0.3 * img.width]
    top = min(w[1] for w in col)
    h = max(10, int(statistics.median(w[3] - w[1] for w in nums)))
    head = (int(edge), max(0, int(top) - h - 4), int(edge) + 4 * h, max(1, int(top) - 4), "Down")
    path = gl.OCR_CACHE / f"{key}.page.{gl.ocr_clues.reader_key('times')}.json"
    gl.write_whole(path, json.dumps([list(w) for w in words] + [list(head)]))
    return block


def right_edge(words, width, across_x):
    """The left edge of the clue lists' right-hand column on `words` (the median left end of the clue numbers
    right of the Across column), or None. ALIGNED_EDGE: a block that holds number-like words in the clue text or the
    solution's answers beside the column pulls the median off the column; the trial read (page_read) then takes the
    left end most numbers share (aligned_edge)."""
    import statistics
    nums = [w for w in words if NUMBER_WORD.match(w[4]) and w[0] > across_x + 0.3 * width]
    if len(nums) < 5:
        return None
    median = statistics.median(w[0] for w in nums)
    aligned = aligned_edge(nums)
    if aligned is not None and abs(aligned - median) > 2 * statistics.median(w[3] - w[1] for w in nums):
        _TRIED.add("aligned_edge")
        if "aligned_edge" in _ON:
            return aligned
    return median


def aligned_edge(nums):
    """The left end the most clue numbers `nums` share (within a number's own height), the group's median, or None when
    no five of them align: a column's numbers stand at one x, a clue's stray digits do not."""
    import statistics
    tol = statistics.median(w[3] - w[1] for w in nums)
    xs = sorted(w[0] for w in nums)
    best = max((x for x in xs), key=lambda x0: sum(1 for x in xs if x0 <= x <= x0 + tol))
    group = [x for x in xs if best <= x <= best + tol]
    return statistics.median(group) if len(group) >= 5 else None


def tail_strip(words, cut, edge, gl):
    """(x0, y0, x1, y1) in page coordinates of the Down list's head, or None: the Mephisto prints the "Down" heading
    and the first Down clues (1, 2) at the foot of the left column, under the Across list (the list goes on at the
    top of the right column), beside last week's solution; the lists' cut stops at that solution's heading. The
    strip runs from the "Down" heading at the left edge down its clue lines to the gap before the note."""
    left, _, right, bottom = cut[0]
    x_cut = left + edge - 10
    heads = [w for w in words if gl.heading(w[4]) == "DOWN" and left <= w[0] <= left + 0.2 * (right - left)
             and bottom - 100 <= w[1] <= bottom + 400]
    if not heads:
        return headless_tail(words, cut, edge, gl)
    head = min(heads, key=lambda w: w[1])
    return tail_lines(words, left, x_cut, head[1], gl)


#: A line opening a note under the lists, not a clue.
NOTE_LINE = re.compile(r"^\W*(?:the\s+editor|winners|prizes?|solutions?\b|answers\b)", re.IGNORECASE)


def headless_tail(words, cut, edge, gl):
    """tail_strip's strip when the OCR read no "Down" heading at the left column's foot (the first Down clues stand
    under the Across list's last clue, No 2055's 1-down to 3-down): the Down list opens at the first clue-number line
    of the left column whose number falls back to 3 or less after the Across numbers had reached 10. The strip is
    marked headless (a 5th element) so lists_block gives the stitched block its Down heading. None when no line
    does."""
    left, top, right, _ = cut[0]
    x_cut = left + edge - 10
    lines = {}
    for w in words:
        if left <= w[0] < x_cut and w[1] >= top and re.search(r"\w", w[4]):
            lines.setdefault(round((w[1] + w[3]) / 2 / 8), []).append(w)
    seen = 0
    # DOWN_GAP: the entry rules' notice stands over the Across heading in the lists' cut of the 1970 pages ("12 Coley
    # Street" counted as an Across number of 12, so the Across list's first clue opened the Down list): only the lines
    # under that heading count.
    opens = [w[1] for w in words if gl.heading(w[4]) == "ACROSS" and left <= w[0] < x_cut and w[1] >= top]
    start = min(opens) if opens else None
    ordered = sorted(lines.items())
    numbered = []
    for _, ws in ordered:
        first = min(ws, key=lambda w: w[0])
        if NUMBER_WORD.match(first[4]) and first[0] <= left + 0.1 * (right - left) and (start is None or first[1] >= start):
            numbered.append((first[1], int(first[4].strip(".,"))))
    for _, ws in ordered:
        first = min(ws, key=lambda w: w[0])
        if not (NUMBER_WORD.match(first[4]) and first[0] <= left + 0.1 * (right - left)):
            continue
        if start is not None and first[1] < start:
            continue
        n = int(first[4].strip(".,"))
        # STRAY_FIX: a stray "2" (a diagram's figure) between two Across clues is no Down list: the number line under
        # it runs on past the Across numbers so far (31 after 29), where the Down clues at the foot run 1, 2, 3 on.
        after = next((m for y, m in numbered if y > first[1] + 4), None)
        if seen >= 10 and n <= 3 and after is not None and after > max(seen, n + 3):
            continue
        if seen >= 10 and n <= 3:
            strip = tail_lines(words, left, x_cut, first[1], gl, note=True)
            return strip + (True,) if strip else None
        seen = max(seen, n)
    return None


def tail_lines(words, left, x_cut, head_y, gl, note=False):
    """The strip (x0, y0, x1, y1) of the left column's lines from y `head_y` down to the gap before the note."""
    head = (0, head_y)
    lines = {}
    for w in words:
        if left <= w[0] < x_cut and w[1] >= head[1] - 4 and re.search(r"\w", w[4]):
            lines.setdefault(round((w[1] + w[3]) / 2 / 8), []).append(w)
    if note:
        for k, ws in sorted(lines.items()):
            if NOTE_LINE.match(" ".join(w[4] for w in sorted(ws))):
                lines = {j: v for j, v in lines.items() if j < k}
                break
        if not lines:
            return None
    mids = sorted(sum((w[1] + w[3]) / 2 for w in ws) / len(ws) for ws in lines.values())
    steps = sorted(b - a for a, b in zip(mids, mids[1:]) if b - a > 12)
    step = steps[len(steps) // 2] if steps else 40
    last = mids[0]
    for m in mids[1:]:
        if m - last > 1.7 * step:
            break
        last = m
    if last <= mids[0]:
        return None
    ws = [w for ws in lines.values() for w in ws if (w[1] + w[3]) / 2 <= last + 4]
    return (int(min(w[0] for w in ws)) - 6, int(head[1]) - 6, int(x_cut), int(max(w[3] for w in ws)) + 6)


#: Bumped when the Down list printed right of the grid, the Across list under it (the 1989-2004 pages), is stitched to
#: the lists' cut (side_strip, side_block): the 1989-2004 pages left with four or more blank lights, "no clue read
#: for it" (the Down clues were never in the block: 191 of the 1990-94 pages), are read again once.
SIDE_FIX = 1


def side_strip(words, box, cut, gl):
    """(x0, y0, x1, y1) in page coordinates of the Down list printed right of the grid at `box` (its "Down" heading
    just right of the grid's edge, within the grid's height, outside the lists' cut under the grid), or None. The
    column is one Across column pitch wide (the cut's number columns give the pitch) and runs from the heading down
    to the gap before last week's solution (tail_lines)."""
    left, _, right, _ = cut[0]
    lh = gl.line_height(words)
    heads = [w for w in words if gl.heading(w[4]) == "DOWN" and 0 <= w[0] - box[2] <= 0.2 * (box[2] - box[0])
             and box[1] - 4 * lh <= w[1] <= box[3] and not left <= w[0] < right - 2 * lh]
    if not heads:
        return None
    head = min(heads, key=lambda w: w[1])
    # The number columns' left edges: the x buckets (24 px) that four or more numbers stand in, adjacent ones joined.
    buckets = collections.Counter(int(w[0] // 24) for w in words
                                  if NUMBER_WORD.match(w[4]) and left <= w[0] < right and w[1] > cut[0][1])
    cols = []
    for k in sorted(k for k, n in buckets.items() if n >= 4):
        if cols and k - cols[-1][-1] <= 1:
            cols[-1].append(k)
        else:
            cols.append([k])
    pitch = (cols[1][0] - cols[0][0]) * 24 if len(cols) > 1 else (right - left) / 2
    if not 0.2 * (box[2] - box[0]) <= pitch <= 0.8 * (box[2] - box[0]):
        return None
    x1 = head[0] + pitch - 24
    stops = [w[1] for w in words if gl.heading(w[4]) and head[0] - 30 <= w[0] < x1 and w[1] > head[1] + 6 * lh]
    nums = sorted((w for w in words if NUMBER_WORD.match(w[4]) and abs(w[0] - head[0]) <= 30 and w[1] > head[1]), key=lambda w: w[1])
    nums = [w for w in nums if not stops or w[1] < min(stops)]
    last = None
    for w in nums:
        if last is not None and w[1] - last[1] > 6 * lh:
            break
        last = w
    if last is None or last[1] - head[1] < 8 * lh:
        return None
    bottom = last[1] + 4 * lh
    if stops:
        bottom = min(bottom, min(stops) - 4)
    top = int(head[1]) - 6
    tail = side_tail(words, head, x1, lh) if SIDE_TAIL and "side_tail" not in _OFF else None
    if tail is not None:
        top = tail
        _USED.add("side_tail")
    return (int(head[0]) - 12, top, int(x1), int(bottom))


def side_tail(words, head, x1, lh):
    """The top y of the Across list's last clues standing above the Down heading `head` in the column right of the grid
    (SIDE_TAIL), or None: the lines above the heading, each a clue line's top within TAIL_GAP line heights of the next,
    from the topmost one opening on a clue number in the heading's column (the list's right column runs on up there:
    30-33 across of No 1538 stand above its Down heading)."""
    lines = {}
    for w in words:
        if head[0] - 30 <= w[0] < x1 and head[1] - TAIL_REACH * lh <= w[1] < head[1] - lh / 2 and re.search(r"\w", w[4]):
            lines.setdefault(round((w[1] + w[3]) / 2 / (lh / 2)), []).append(w)
    firsts = [min(ws, key=lambda w: w[0]) for _, ws in sorted(lines.items())]
    top, below, num = None, head[1], None
    for first in reversed(firsts):
        if below - first[1] > TAIL_GAP * lh:
            break
        below = first[1]
        if NUMBER_WORD.match(first[4]) and abs(first[0] - head[0]) <= 30:
            # The list's numbers climb down the column: a line whose number does not (a misread one) is passed over.
            n = int(re.sub(r"\D", "", first[4]))
            if (num is None and n <= TAIL_MOST) or (num is not None and 0 < num - n <= TAIL_STEP):
                top, num = first[1], n
    # The Across list's last clues carry high numbers: low ones above a Down heading are another article's.
    if num is not None and num < TAIL_LEAST:
        return None
    ended = tail_end(lines, head[1] if top is None else top, lh) if TAIL_END else None
    if ended is not None:
        top = ended
    return None if top is None else int(top) - 6


#: Bumped when the strip right of the grid takes in the end of the clue the column under the grid broke off (tail_end):
#: "29 Place for student wanting nng and source" at that column's foot, "of pearl (4)" the first line of the strip's,
#: standing over its first clue number and cut off with whatever is above it.
TAIL_END = 1


def tail_end(lines, below, lh):
    """The top y of the `lines` ({bucket: words}) that end a clue broken over the columns, standing right over the strip's
    first line at y `below`, or None: the nearest closes on a count, none of them opens on a clue number, and each is
    the next line's own spacing above it (a clue's lines at most, gale_listener.CLUE_ROWS)."""
    import gale_listener as gl
    top = None
    rows = fa.merge_rows([(w[1], w[3], w[0], w[2], w[4]) for ws in lines.values() for w in ws if (w[1] + w[3]) / 2 < below])
    for k, (y, _, _, _, text) in enumerate(rows[:-gl.CLUE_ROWS:-1]):
        if below - y > gl.NOTICE_GAP * lh or gl.al.LINE_CLUE.match(text) or gl.heading(text) or \
                bool(gl.COUNT_CLOSES.search(text)) != (k == 0):
            break
        top = below = y
    return top


#: Bumped when the Across list's last clues standing above the Down heading right of the grid are in the Down strip too
#: (side_tail): the pages whose strip the fix changes (tools/data/mephisto_side_tail.json) are read again once.
SIDE_TAIL = 1
#: How far above the Down heading, in line heights, the tail's lines are looked for, and the gap that ends them.
TAIL_REACH = 24
TAIL_GAP = 4
#: The lowest clue number the tail may open on.
TAIL_LEAST = 8
#: The most a clue number may fall from one tail line's to the next above it (a misread number is passed over).
TAIL_STEP = 4
#: The highest clue number the tail may close on (the list's last).
TAIL_MOST = 45
SIDE_TAIL_FILE = ROOT / "tools" / "data" / "mephisto_side_tail.json"
_SIDE_TAIL_NAMES = None


def side_tail_names():
    """The bare GALE_*.pdf names whose strip SIDE_TAIL changes (a committed list nothing writes: found by laying the strip
    with the fix off and on over the pages left 4+ blank, a clue never read)."""
    global _SIDE_TAIL_NAMES
    if _SIDE_TAIL_NAMES is None:
        _SIDE_TAIL_NAMES = gi.committed_names(SIDE_TAIL_FILE)
    return _SIDE_TAIL_NAMES


def side_block(img, key, words, cut, strip, gl):
    """The lists' block (image, key) for `cut` with the Down strip (side_strip) stitched on the right of it, at the
    block's top: the strip's own words (the page's, shifted) join the block's, so no second read runs. None when
    the cut gives no block."""
    from PIL import Image
    block = gl.times_block(img, key, cut, words)
    if not block:
        return None
    bimg, bkey = block
    bwords = bare_stops(gl.page_words(bimg, bkey))
    piece = img.crop(strip)
    gap = 24
    # The strip's heading stands level with the block's Across heading (the readers cut the page in bands by headings).
    across = next((w for w in sorted(gl.headings(bwords), key=lambda w: w[1]) if gl.heading(w[4]) == "ACROSS"), None)
    drop = max(0, int(across[1]) - 6) if across else 0
    canvas = Image.new(bimg.mode, (bimg.width + gap + piece.width, max(bimg.height, drop + piece.height)), "white")
    canvas.paste(bimg, (0, 0))
    canvas.paste(piece, (bimg.width + gap, drop))
    dx, dy = bimg.width + gap - strip[0], drop - strip[1]
    inside = [(a + dx, b + dy, c + dx, d + dy, t) for a, b, c, d, t in words if strip[0] <= a and c <= strip[2] + 4
              and strip[1] <= b and d <= strip[3]]
    ckey = gl.image_key(canvas)
    path = gl.OCR_CACHE / f"{ckey}.page.{gl.ocr_clues.reader_key('times')}.json"
    gl.write_whole(path, json.dumps([list(w) for w in list(bwords) + inside]))
    return canvas, ckey


def lists_block(img, key, words, cut, gl):
    """The clue lists' block (image, key) for `cut`, the lists' foot read as the Mephisto prints it: when the Down
    heading and the first Down clues stand at the left column's foot (tail_strip), they are stitched over the right
    column (the block shifted down for them), so the list reads in order; else a block with no Down heading is
    given one (down_headed). None when no block is found."""
    from PIL import Image
    block = gl.times_block(img, key, cut, words)
    if not block:
        return None
    bimg, bkey = block
    bwords = bare_stops(gl.page_words(bimg, bkey))
    across = next((w for w in gl.headings(bwords) if gl.heading(w[4]) == "ACROSS"), None)
    if across is None:
        return block
    edge = right_edge(bwords, bimg.width, across[0])
    strip = edge and tail_strip(words, cut, edge, gl)
    if not strip:
        return down_headed(block, gl)
    headless = len(strip) > 4
    strip = strip[:4]
    if headless and strip[1] < cut[0][3] - 4:
        # The cut ran on over the Down clues (the solution's heading was garbled): it stops above them.
        again = gl.times_block(img, key, ((cut[0][0], cut[0][1], cut[0][2], strip[1] - 4), []), words)
        if again:
            bimg, bkey = block = again
    piece = img.crop(strip)
    pad = 4 + (36 if headless else 0)
    shift = piece.height + 12 + (36 if headless else 0)
    # The Across list's last clues may stand under the solution's heading too, above the Down heading: they go
    # on under the left column's foot, where the list runs on.
    # LEAD_FIX: a headless strip standing below the cut's foot (the cut stopped at the solution's heading, the Across list's
    # last clues under it, the Down heading's own line garbled) has them lead in front of it too.
    lead = lead_strip(words, cut, strip, gl, headless and LEAD_FIX) if not headless or (LEAD_FIX and strip[1] > cut[0][3]) else None
    lead_img = img.crop(lead) if lead else None
    foot = lead_img.height + 8 if lead_img else 0
    canvas = Image.new(bimg.mode, (max(bimg.width, int(edge) + piece.width + 4), bimg.height + shift + foot), "white")
    canvas.paste(bimg, (0, shift))
    canvas.paste(piece, (int(edge), pad))
    if lead_img:
        canvas.paste(lead_img, (max(0, lead[0] - cut[0][0]), shift + bimg.height + 4))
    stitched = canvas, gl.image_key(canvas)
    # No Down heading was read over the strip: the stitched block is given one, over the strip's first line.
    return down_headed(stitched, gl)


def lead_strip(words, cut, strip, gl, gapped=False):
    """(x0, y0, x1, y1) of the clue lines between the lists' cut (stopped at the solution's heading) and the Down
    heading's strip, in the left column, opening on a clue number (the Across list's last clue, 34-across of No
    2113), or None."""
    left, _, _, bottom = cut[0]
    lines = {}
    for w in words:
        if left <= w[0] < strip[2] and bottom <= w[1] and w[3] <= strip[1] + 2 and re.search(r"\w", w[4]):
            lines.setdefault(round((w[1] + w[3]) / 2 / 8), []).append(w)
    firsts = [min(ws, key=lambda w: w[0]) for _, ws in sorted(lines.items())]
    opening = next((w for w in firsts if NUMBER_WORD.match(w[4]) and w[0] <= left + 0.1 * (strip[2] - left)), None)
    if opening is None:
        return None
    ws = [w for ws in lines.values() for w in ws if w[1] >= opening[1] - 3]
    bottom = strip[1] - 2
    if gapped:
        # LEAD_FIX: above a headless strip the lead stops at the first gap of LEAD_GAP line heights or more, and under its last
        # line (the Down heading's own line, which the OCR garbled, stands under it: cut through it, its top reads as a Down
        # heading and heads the Across list's tail).
        mids = sorted(sum((w[1] + w[3]) / 2 for w in ws_) / len(ws_) for k, ws_ in lines.items() if k >= round(opening[1] / 8) - 1)
        step = gl.line_height(words)
        for a, b in zip(mids, mids[1:]):
            if b - a >= LEAD_GAP * step:
                bottom = min(bottom, int(a + step / 2))
                break
        ws = [w for w in ws if w[1] < bottom]
        # ... and ends under its last line, not at the strip: the Down heading's top stands in the gap.
        bottom = min(bottom, int(max(w[3] for w in ws)) + 4)
    return (int(min(w[0] for w in ws)) - 6, int(opening[1]) - 3, strip[2], bottom)


#: Bumped when the Across list's last clues under the solution's heading are stitched on in front of a headless Down strip
#: too (lists_block): pages read with 4+ blank lights, a clue never read, whose block the fix changes
#: (tools/data/mephisto_lead_fix.json) are read again once.
LEAD_FIX = 1
#: The gap, in line heights, that ends a lead above a headless strip.
LEAD_GAP = 2.5
LEAD_FIX_FILE = ROOT / "tools" / "data" / "mephisto_lead_fix.json"
_LEAD_FIX_NAMES = None


def lead_fix_names():
    """The bare GALE_*.pdf names whose block LEAD_FIX changes (a committed list nothing writes: found by laying the
    lead strip with the fix off and on over every page left 4+ blank, a clue never read)."""
    global _LEAD_FIX_NAMES
    if _LEAD_FIX_NAMES is None:
        _LEAD_FIX_NAMES = gi.committed_names(LEAD_FIX_FILE)
    return _LEAD_FIX_NAMES


#: Pixels above a clue's number and below its last line kept in the tight crop.
TIGHT_PAD = 6
#: A clue's number stands within this of its column's left edge.
TIGHT_LEFT = 30
WORDS_COUNT = re.compile(r"\(\s*(\d{1,2})\s*,\s*(?:two|three|four|five|six)\s+words?\s*\)", re.IGNORECASE)


#: Bumped when only the clue columns' cut changes: the pages read with a blank light are read again (not every page).
COLUMN_FIX = 1
#: A Mephisto clue column is wider than this share of the block (two or three columns hold the lists).
MIN_COLUMN = 0.2


def column_lefts(located, width, step=40, least=3):
    """The left edges of the clue columns (gale_jumbo_read.number_lefts), a run of numbers standing within MIN_COLUMN
    of the block's width of a longer run dropped: numbers inside a clue's own lines (a count, a year, a figure
    opening a wrapped line) lined up as a column and cut the real column to the strip of its number and first word,
    so the VLM and the tight crops were asked a fragment."""
    import gale_jumbo_read as gj
    runs = gale_read.lined_up((w[0] for w in gj.numbers_of(located)), step, least)
    kept = [r for r in runs if not any(o is not r and len(o) > len(r) and abs(min(o) - min(r)) < MIN_COLUMN * width
                                       for o in runs)]
    return [min(r) - 15 for r in kept]


def tight_crops(block, number, gl, gj):
    """[image] of each clue standing under `number` in the clue block ((image, key)): the column's strip from the
    number's line to the next clue's number (one clue, so the reader has nothing else to mistake it for)."""
    bimg, bkey = block
    located = gl.figures(gl.page_words(bimg, bkey))
    lefts = column_lefts(located, bimg.width)
    if not lefts:
        return []
    edges = lefts + [bimg.width]
    nums = gj.numbers_of(located)
    out = []
    for i, x0 in enumerate(lefts):
        # Only a figure opening its line (a count "(11," standing inside the clue is no number).
        col = sorted((w for w in nums if x0 - 8 <= w[0] < x0 + TIGHT_LEFT), key=lambda w: w[1])
        for k, w in enumerate(col):
            m = gj.NUMBER_LINE.match(w[4])
            if not m or int(m.group(1)) != number:
                continue
            top = max(0, int(w[1]) - TIGHT_PAD)
            bottom = int(col[k + 1][1]) - 2 if k + 1 < len(col) else bimg.height
            if bottom - top < 10:
                continue
            out.append(bimg.crop((max(0, int(x0) - 4), top, min(bimg.width, int(edges[i + 1])), min(bimg.height, bottom + 2))))
    return out


#: GAP_CLUE 1: a blank light whose number no line of the clue block opens on (the OCR lost the figure, so the parse never
#: held its clue and tight_crops found nothing to crop) is asked of the strip between the two numbered lines of its column
#: that bound it (the line of the clue before, the line of the clue after): the strip holds the clue before and the lost
#: one, the reader labelling each with the number it sees, and the clue is laid only as every tight read is (the VLM's
#: words mostly in the OCR's bag, its count the light's). Ledger evidence (r345, 231 open 1-3 blank pages): 180 of them read
#: fewer clues than the grid has lights, the missing clue ones no reading had a number for. Any page, any year: the rule
#: reads only the column's own numbers. Only the pages the fix changes are read again (tools/data/mephisto_gap_clue.json,
#: a committed list nothing writes: the open 1-3 blank pages whose last row read fewer clues than lights).
GAP_CLUE = 1
GAP_CLUE_FILE = ROOT / "tools" / "data" / "mephisto_gap_clue.json"
_GAP_CLUE_NAMES = None
#: The strip bounded by two numbered lines is a clue's lines and the lost clue's: at least this many line heights tall.
GAP_LINES = 2
#: GAP_EDGE 1: the strips GAP_CLUE reads were bounded by two numbered lines; a lost clue before the column's first numbered
#: line or after its last (r362: of 116 "no clue read for it" lights on 11 sampled 1955-64 pages, 51 had no line opening on the
#: number and no strip between two lines, most of them past a column's end or between two lines a hair under two lines
#: apart) is asked of the strip from the block's top to the first line, or from the last line to the block's bottom, and
#: the bounding lines count as two lines apart at GAP_SLACK of the line height. The clue is laid only as every tight read is
#: (tight_mended: the VLM's words mostly in the OCR's bag, its count the light's), so a strip without it lays nothing; any
#: page, year or paper whose block measures a column that way. Only the pages the fix changes are read again
#: (tools/data/mephisto_gap_edge.json, a committed list nothing writes).
GAP_EDGE = 1
GAP_SLACK = 0.9
GAP_EDGE_FILE = ROOT / "tools" / "data" / "mephisto_gap_edge.json"
_GAP_EDGE_NAMES = None


def gap_edge_names():
    """The bare GALE_*.pdf names whose read GAP_EDGE changes (a committed list nothing writes)."""
    global _GAP_EDGE_NAMES
    if _GAP_EDGE_NAMES is None:
        _GAP_EDGE_NAMES = gi.committed_names(GAP_EDGE_FILE)
    return _GAP_EDGE_NAMES


def gap_clue_names():
    """The bare GALE_*.pdf names whose read GAP_CLUE changes (a committed list nothing writes)."""
    global _GAP_CLUE_NAMES
    if _GAP_CLUE_NAMES is None:
        _GAP_CLUE_NAMES = gi.committed_names(GAP_CLUE_FILE)
    return _GAP_CLUE_NAMES


def gap_crops(block, number, gl, gj, edges_too=None):
    """[image] of the strip of each clue column from the line of the numbered clue just below `number` to the line of the
    one just above it, where no line of the block opens on `number` (GAP_CLUE): the column's two bounding numbers stand
    on consecutive numbered lines, so the lost clue lies between them. GAP_EDGE: a number below the column's first
    numbered line lies in the strip above it (from the block's top), one above its last in the strip below it (to the
    block's bottom); and two bounding lines GAP_SLACK of the two-line height apart still bound a lost clue (the
    line height is the median word height scaled, the printed line pitch varies by a few pixels). `edges_too` (default
    GAP_EDGE) False gives the GAP_CLUE strips alone."""
    edged = GAP_EDGE if edges_too is None else edges_too
    bimg, bkey = block
    located = gl.figures(gl.page_words(bimg, bkey))
    if not located:
        return []
    heights = sorted(w[3] - w[1] for w in located)
    line = 1.3 * heights[len(heights) // 2]
    lefts = column_lefts(located, bimg.width)
    if not lefts:
        return []
    nums = gj.numbers_of(located)
    if any(gj.NUMBER_LINE.match(w[4]) and int(gj.NUMBER_LINE.match(w[4]).group(1)) == number
           and any(x0 - 8 <= w[0] < x0 + TIGHT_LEFT for x0 in lefts) for w in nums):
        return []
    edges = lefts + [bimg.width]
    need = GAP_LINES * line * (GAP_SLACK if edged else 1)
    out = []
    for i, x0 in enumerate(lefts):
        col = sorted((w for w in nums if x0 - 8 <= w[0] < x0 + TIGHT_LEFT), key=lambda w: w[1])
        left, right = max(0, int(x0) - 4), min(bimg.width, int(edges[i + 1]))
        for a, b in zip(col, col[1:]):
            va, vb = int(gj.NUMBER_LINE.match(a[4]).group(1)), int(gj.NUMBER_LINE.match(b[4]).group(1))
            if va < number < vb and b[1] - a[1] >= need:
                top = max(0, int(a[1]) - TIGHT_PAD)
                out.append(bimg.crop((left, top, right, min(bimg.height, int(b[1]) - 2))))
        if edged and col:
            first, last = col[0], col[-1]
            if number < int(gj.NUMBER_LINE.match(first[4]).group(1)) and first[1] >= line:
                out.append(bimg.crop((left, 0, right, min(bimg.height, int(first[1]) - 2))))
            if number > int(gj.NUMBER_LINE.match(last[4]).group(1)) and bimg.height - last[1] >= need:
                out.append(bimg.crop((left, max(0, int(last[1]) - TIGHT_PAD), right, bimg.height)))
    return out


def tight_mended(block, laid, blank, lengths, gl, asker=None):
    """(laid, blank, asked) with each blank light a tight per-clue crop lays: the crop read by the page OCR and by
    the VLM, the clue laid only when both spell it (gale_jumbo_read.vlm_laid: the VLM's words mostly in the OCR's
    bag, its count the light's). A number two lights share by length is left blank (the crop has no neighbours to
    tell the lists apart)."""
    import gale_jumbo_read as gj
    todo = {}
    for lid, why in blank.items():
        number = int(lid.split("-")[0])
        if lid not in lengths:
            continue
        if any(o != lid and o.split("-")[0] == lid.split("-")[0] and lengths.get(o) == lengths.get(lid) for o in lengths):
            continue
        todo[lid] = (number, why)
    if not todo:
        return laid, blank, 0
    reader = asker
    if reader is None:
        if not fa.vlm.wanted():
            return laid, blank, 0
        def reader(im, box):
            return fa.vlm.read(fa.vlm.crop(im, box))
    asked = 0
    laid, left = dict(laid), dict(blank)
    for lid, (number, why) in sorted(todo.items()):
        for crop in tight_crops(block, number, gl, gj) or (gap_crops(block, number, gl, gj) if GAP_CLUE else ()):
            try:
                reply = reader(crop, (0, 0, crop.width, crop.height))
            except RuntimeError:
                return laid, left, asked
            asked += 1
            # "(11, three words)": the count's own words, which fa's count reads as a stray number; the light's cells
            # give the count, so it is put as "(11)".
            reply = WORDS_COUNT.sub(r"(\1)", reply or "")
            ocr = " ".join(w[4] for w in gl.figures(gl.page_words(crop, gl.image_key(crop))))
            page = " ".join(w[4] for w in gl.figures(gl.page_words(*block)))
            got, still = gj.vlm_laid({"vlm": reply or "", "tight": ocr, "page": page}, laid, {lid: why}, lengths, {})
            if lid not in still:
                laid, left = got, {k: v for k, v in left.items() if k != lid}
                break
    return laid, left, asked


#: Bumped when a clue read under one list whose number is no light of that direction is laid on the other direction's
#: light of that number (swapped_lights): the wrapped and side-by-side lists carry clues of both directions in a column
#: the OCR read under the other heading. Only the pages the fix changes (tools/data/mephisto_swap_dir.json) are read again.
SWAP_DIR = 1
SWAP_DIR_FILE = ROOT / "tools" / "data" / "mephisto_swap_dir.json"
_SWAP_DIR_NAMES = None


def swap_dir_names():
    """The bare GALE_*.pdf names whose laid clues SWAP_DIR changes (a committed list nothing writes: found by laying
    every open page's clues with the fix off and on)."""
    global _SWAP_DIR_NAMES
    if _SWAP_DIR_NAMES is None:
        _SWAP_DIR_NAMES = gi.committed_names(SWAP_DIR_FILE)
    return _SWAP_DIR_NAMES


def swapped_lights(laid, lengths):
    """`laid` with each clue whose light (number, direction) is not the grid's, while the grid has the other direction's
    light of that number with no clue laid, moved to that light when its printed count is that light's length (a linked
    clue stays). The rule holds for any page: a number read under the wrong list heading cannot be a light of it."""
    import file_trove_puzzles as ftp
    out = dict(laid)
    for lid, (text, enum, group) in laid.items():
        if lid in lengths or not text or not enum or group:
            continue
        n, d = lid.split("-")
        other = f"{n}-{'down' if d == 'across' else 'across'}"
        if other in lengths and other not in laid and ftp.count(enum) == lengths[other]:
            out[other] = (text, enum, group)
            del out[lid]
    return out


#: REGROUP 1: a clue line numbered with no light of the list it was read under (the Across list's second column read
#: under the Down heading the block's tail strip stands over) while the grid has the other direction's light of that
#: number goes to that list, with the continuation lines under it, before the readings are voted (regrouped_columns): a
#: page left 4+ blank is read again so and kept only where fewer lights stay blank. Only the pages in
#: tools/data/mephisto_regroup.json (found by reading every open 4+ blank page's block with the fix off and on, cut
#: only) are read again for it.
REGROUP = 1
REGROUP_FILE = ROOT / "tools" / "data" / "mephisto_regroup.json"
_REGROUP_NAMES = None
#: Set by a hand run to try the fix on every page (building the list).
REGROUP_ALL = False
CLUE_NUMBER = re.compile(r"\s*(\d{1,2})\b")


def regroup_names():
    """The bare GALE_*.pdf names whose lists REGROUP changes."""
    global _REGROUP_NAMES
    if _REGROUP_NAMES is None:
        _REGROUP_NAMES = gi.committed_names(REGROUP_FILE)
    return _REGROUP_NAMES


def regrouped_columns(columns, lengths):
    """page_columns' [across lines, down lines] with each numbered line, and the unnumbered lines after it, moved to the
    other list when its number is no light of the list it stands in and is one of the other (`lengths`' keys)."""
    def regroup(words):
        cols = columns(words)
        if not cols or len(cols) != 2:
            return cols
        out, moved = ([], []), False
        for side, lst in enumerate(cols):
            here = side
            for line in lst:
                m = CLUE_NUMBER.match(line[4])
                if m:
                    mine, other = (f"{int(m.group(1))}-{d}" for d in (("across", "down") if here == 0 else ("down", "across")))
                    if mine not in lengths and other in lengths:
                        here, moved = 1 - here, True
                out[here].append(line)
        return [out[0], out[1]] if moved and out[0] and out[1] else cols
    return regroup


def regrouped_read(blocks, lengths, g, gl, gj, aj):
    """(laid, blank, read, voted) of the blocks read with regrouped_columns, or None."""
    was, gl.page_columns = gl.page_columns, regrouped_columns(gl.page_columns, lengths)
    try:
        read, laid = gl.times_read(blocks, lengths)
    finally:
        gl.page_columns = was
    if laid is None:
        return None
    voted = dict(laid)
    laid, blank = aj.lay_on(dict(laid), g)
    blank = {**(read.get("blank") or {}), **blank}
    tails = {t for _, _, group in laid.values() for t in (group or [])[1:]}
    for lid, (text, _, _) in laid.items():
        if lid not in tails and not (text or "").strip():
            blank.setdefault(lid, gj.UNLAID)
    return laid, blank, read, voted


def listed(img, key, words, found, gl):
    """wanted_of the clue lists under the grid at `found`, read without the grid's lengths ([] when none read)."""
    block = lists_block(img, key, words, beside_cut(words, found["box"]) or (ABOVE_FIX and above_cut(words, found["box"])) or under_cut(words, found["box"]), gl)
    if not block:
        return []
    _, laid = gl.times_read([block], None)
    return wanted_of(laid or {})


#: NUMBERLESS 1: a clue whose number no reading read (the number lost to the print: the parse leaves it "#" after the
#: clue before's count) is laid on the light the page's grid leaves it: the lights between the nearest numbered clues
#: either side of it, in the list's order, that no clue took. The clues of such a run take those lights in order when as
#: many lights are left as clues and each count fills its light, else when exactly one order-keeping choice has every
#: count fit (fa.gapped_align). A page left 4+ blank is read again with the clues laid so (page_read's trial) and the read
#: stands only when fewer lights stay blank. Only the pages the trial changes are read again
#: (tools/data/mephisto_numberless.json, a committed list nothing writes: a fix-off/on scan of the 4+ blank pages).
NUMBERLESS = 1
NUMBERLESS_FILE = ROOT / "tools" / "data" / "mephisto_numberless.json"
_NUMBERLESS_NAMES = None
#: Set by a hand run to read with it on from the start (building the list).
NUMBERLESS_ALL = False
_LAY = {}  # the page's lights ({light: cells}) the read in hand lays numberless clues by


def numberless_names():
    """The bare GALE_*.pdf names whose read NUMBERLESS changes (a committed list nothing writes)."""
    global _NUMBERLESS_NAMES
    if _NUMBERLESS_NAMES is None:
        _NUMBERLESS_NAMES = gi.committed_names(NUMBERLESS_FILE)
    return _NUMBERLESS_NAMES


def numberless_clues(text, orig):
    """archive_org_listener.clues(text) with the clues that stand without a number kept (each with one count): the
    original drops them, having no grid to place them by. A list that does not parse whole is read the original's way."""
    import file_trove_puzzles as ftp
    got, _ = ftp.clues(text) if text.strip() else ([], None)
    if got is None:
        return orig(text)
    return [c for c in got if c["tokens"][0] or len(c["enums"]) == 1]


def numberless_lay(parsed, guessed, orig, lengths):
    """orig(parsed, guessed) with each run of numberless clues in `parsed` laid on the lights its numbered neighbours
    leave it (NUMBERLESS)."""
    import file_trove_puzzles as ftp
    plain = {d: [c for c in cs if c["tokens"][0]] for d, cs in parsed.items()}
    out = orig(plain, guessed)
    for direction, clues_ in parsed.items():
        if all(c["tokens"][0] for c in clues_):
            continue
        numbers = sorted(int(k.split("-")[0]) for k in lengths if k.endswith("-" + direction))

        def number_of(c):
            return next((int(k.split("-")[0]) for k, v in out.items() if k.endswith("-" + direction) and v[0] == c["text"]), None)
        i = 0
        while i < len(clues_):
            if clues_[i]["tokens"][0]:
                i += 1
                continue
            j = i
            while j < len(clues_) and not clues_[j]["tokens"][0]:
                j += 1
            run = clues_[i:j]
            before = next((n for c in reversed(clues_[:i]) if (n := number_of(c)) is not None), 0)
            after = next((n for c in clues_[j:] if (n := number_of(c)) is not None), 10 ** 6)
            free = [n for n in numbers if before < n < after and f"{n}-{direction}" not in out]
            sizes = [lengths[f"{n}-{direction}"] for n in free]
            enums = [sorted(c["enums"]) for c in run]
            if len(free) == len(run):
                fits = all(any(ftp.count(e) == sizes[k] for e in enums[k]) for k in range(len(run)))
                pick = list(range(len(run))) if fits else None
            else:
                pick = fa.gapped_align(enums, sizes)
            for k, at in enumerate(pick or ()):
                out[f"{free[at]}-{direction}"] = (run[k]["text"], enums[k][0] if len(enums[k]) == 1 else None, None)
            i = j
    return out


#: RENUMBER 1: a clue whose number the readings misread (a figure lost or read as another: "17" for 11) is laid under an id
#: no light of the page's grid carries, so the light of its true number stays blank "no clue read for it" (705 of the 976 open
#: 4+ blank pages of census r341 lay clues under more ids than the grid has lights left). The clues of a run, in the list's
#: order, that took no light of the grid are laid on the lights between the nearest clues either side that did take one
#: (their numbers bound the run), when as many lights are free there as clues and each clue's count fills its light.
#: Read as NUMBERLESS is: tried when a page is left 4+ blank, the read standing only when fewer lights stay blank. Only the
#: pages the trial rereads are read again (tools/data/mephisto_renumber.json, a committed list nothing writes: the open
#: 4+ blank pages whose ledger row laid at least two ids the grid has no light for).
RENUMBER = 1
RENUMBER_FILE = ROOT / "tools" / "data" / "mephisto_renumber.json"
_RENUMBER_NAMES = None
#: Set by a hand run to read with it on from the start (building the list).
RENUMBER_ALL = False
#: RENUMBER_GAP 1: the run of misnumbered clues need not be as long as the free lights between its neighbours (RENUMBER wanted
#: exactly as many). Lights left over by a clue line the readings lost take the clues by the one order-keeping choice the counts
#: fill (gapped_align); clues left over by a split or stray line are the one order-keeping choice the lights' lengths fill
#: (one_fit). r344: the 121 open 1955-64 pages with 4+ lights blank "no clue read for it" all carry RENUMBER's stamp, the ledger
#: rows reading 2 to 50 clues for 24-46 lights (scattered blanks in both lists; 25 read almost no clue at all). Pages whose row
#: was read before it are read again (tools/data/mephisto_renumber_gap.json, a committed list nothing writes: every page whose
#: last row left 4+ lights blank, one of them "no clue read for it", with a clue count unlike its light count and at least half as many clues as lights), the trial keeping the read only when fewer lights stay blank.
RENUMBER_GAP = 1
RENUMBER_GAP_FILE = ROOT / "tools" / "data" / "mephisto_renumber_gap.json"
_RENUMBER_GAP_NAMES = None


def renumber_gap_names():
    """The bare GALE_*.pdf names whose read RENUMBER_GAP changes (a committed list nothing writes)."""
    global _RENUMBER_GAP_NAMES
    if _RENUMBER_GAP_NAMES is None:
        _RENUMBER_GAP_NAMES = gi.committed_names(RENUMBER_GAP_FILE)
    return _RENUMBER_GAP_NAMES


def renumber_names():
    """The bare GALE_*.pdf names whose read RENUMBER changes (a committed list nothing writes)."""
    global _RENUMBER_NAMES
    if _RENUMBER_NAMES is None:
        _RENUMBER_NAMES = gi.committed_names(RENUMBER_FILE)
    return _RENUMBER_NAMES


def renumbered_lay(parsed, out, lengths):
    """`out` (a lay of `parsed`, {light: (text, count, group)}) with each run of clues laid under an id the grid has no
    light for put on the free lights between its neighbours' (RENUMBER)."""
    import file_trove_puzzles as ftp
    out = dict(out)
    for direction, clues_ in parsed.items():
        suffix = "-" + direction
        numbers = sorted(int(k.split("-")[0]) for k in lengths if k.endswith(suffix))
        ids = [next((k for k, v in out.items() if k.endswith(suffix) and v[0] == c["text"]), None) for c in clues_]
        i = 0
        while i < len(clues_):
            if ids[i] in lengths:
                i += 1
                continue
            j = i
            while j < len(clues_) and ids[j] not in lengths:
                j += 1
            run = clues_[i:j]
            before = next((int(ids[p].split("-")[0]) for p in range(i - 1, -1, -1) if ids[p] in lengths), 0)
            after = next((int(ids[p].split("-")[0]) for p in range(j, len(clues_)) if ids[p] in lengths), 10 ** 6)
            free = [n for n in numbers if before < n < after and f"{n}{suffix}" not in out]
            enums = [sorted(c["enums"]) for c in run]
            sizes = [lengths[f"{n}{suffix}"] for n in free]
            if len(free) == len(run):
                pairs = list(enumerate(range(len(free)))) if all(
                    any(ftp.count(e) == size for e in es) for size, es in zip(sizes, enums)) else None
            elif RENUMBER_GAP and len(free) > len(run):
                # Lights outnumber the clues (a clue line the readings lost): the one order-keeping choice of lights the
                # counts fill, as NUMBERLESS lays its runs.
                pairs = list(enumerate(fa.gapped_align(enums, sizes) or ())) or None
            elif RENUMBER_GAP and free:
                # Clues outnumber the lights (a clue line split in two, a stray line): the one order-keeping choice of
                # clues the lights' lengths fill.
                chosen = one_fit([[any(ftp.count(e) == size for e in es) for es in enums] for size in sizes])
                pairs = [(c, k) for k, c in enumerate(chosen)] if chosen else None
            else:
                pairs = None
            for k, at in pairs or ():
                if ids[i + k] in out:
                    del out[ids[i + k]]
                out[f"{free[at]}{suffix}"] = (run[k]["text"], enums[k][0] if len(enums[k]) == 1 else None, None)
            i = j
    return out


def one_fit(ok):
    """The indices (one per row of `ok`, a rows x columns matrix of bools, in order) of the one order-keeping choice of columns
    each row's cell fills, or None when there is none or several (the fits alone do not say which column a row is)."""
    k, m = len(ok), len(ok[0]) if ok else 0
    if not k or m < k:
        return None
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


#: LOST_MANY 1 (gale_jumbo_read.LOST_MANY, the rule shared with the Jumbo and the TLS: r344 census, 153 open pages blank in
#: 2+ lights "no reading laid a clue on it", the Mephisto's lists found): a blank light of those reasons on a page whose
#: lists were found is read again in its own band, the clue kept when two Tesseract variants print it alike, open on
#: the light's number and close on a count that fills it. Only the pages tools/data/mephisto_lost_many.json names (a
#: committed list nothing writes: the ledger's last rows gale_jumbo_read.lost_many_due holds) are read again.
LOST_MANY = 1
LOST_MANY_FILE = ROOT / "tools" / "data" / "mephisto_lost_many.json"
_LOST_MANY_NAMES = None


def lost_many_names():
    """The bare GALE_*.pdf names whose read LOST_MANY changes (a committed list nothing writes)."""
    global _LOST_MANY_NAMES
    if _LOST_MANY_NAMES is None:
        _LOST_MANY_NAMES = gi.committed_names(LOST_MANY_FILE)
    return _LOST_MANY_NAMES


def read_page(path, store=STORE, asker=None):
    """(verdict, puzzle or None) of one saved page (page_read), the Listener's readers given bare_stops for the
    pages' bare clue numbers while it is read, and the parse and lay of a reading given its numberless clues
    (NUMBERLESS)."""
    import gale_listener as gl
    import archive_org_listener as al
    was, gl.WORD_FIX = gl.WORD_FIX, bare_stops
    votes, gl.PAGE_VOTES = gl.PAGE_VOTES, False
    clues_was, lay_was = al.clues, al.lay

    def clues(text):
        plain = clues_was(text)
        if not NUMBERLESS:
            return plain
        got = numberless_clues(text, clues_was)
        if len(got) == len(plain):
            return plain
        _TRIED.add("numberless")
        return got if "numberless" in _ON or NUMBERLESS_ALL else plain

    def lay(parsed, guessed=None):
        if not NUMBERLESS or not _LAY.get("lengths") or all(c["tokens"][0] for cs in parsed.values() for c in cs):
            out = lay_was(parsed, guessed)
        else:
            out = numberless_lay(parsed, guessed, lay_was, _LAY["lengths"])
        if RENUMBER and _LAY.get("lengths") and (fixed := renumbered_lay(parsed, out, _LAY["lengths"])) != out:
            _TRIED.add("renumber")
            if "renumber" in _ON or RENUMBER_ALL:
                return fixed
        return out
    al.clues, al.lay = clues, lay
    try:
        return page_read(path, store, asker)
    finally:
        gl.WORD_FIX, gl.PAGE_VOTES = was, votes
        al.clues, al.lay = clues_was, lay_was
        _LAY.clear()


#: VLM_GRID 1: a page left 4+ blank whose VLM reply's counts disagree with the grid's light lengths on most of the
#: blank lights has its bars set again by the reply's counts (mirror_fit, as listed() does from the OCR lists); the new
#: grid is taken only when it leaves fewer lights blank. Only the pages in tools/data/mephisto_vlm_grid.json are read
#: again for it (a committed list nothing writes: found by reading every 4+ blank page with the fix off and on).
VLM_GRID = 1
VLM_GRID_FILE = ROOT / "tools" / "data" / "mephisto_vlm_grid.json"
_VLM_GRID_NAMES = None
#: Set by a hand run to try the fix on every page (building the list).
VLM_GRID_ALL = False
VLM_GRID_SHARE = 0.5


def vlm_grid_names():
    """The bare GALE_*.pdf names whose grid VLM_GRID changes."""
    global _VLM_GRID_NAMES
    if _VLM_GRID_NAMES is None:
        _VLM_GRID_NAMES = gi.committed_names(VLM_GRID_FILE)
    return _VLM_GRID_NAMES


def vlm_wanted(reply, laid, blank, lengths):
    """(wanted, mismatched, total) of a VLM reply: wanted_of's [(numbers, direction, length)] of the reply's clues (the
    list's order sets the direction: it turns Down where the numbers fall back) and of the page's own laid clues,
    and how many of the `blank` lights have a clue under their number in the reply, none of whose count is the light's."""
    import file_archive_org_puzzles as fa_
    clues = fa_.vlm_clues(reply or "")
    out, last, way = [], 0, "across"
    seen = {}
    for m, _, count in clues:
        if int(m) < last - 3:
            way = "down"
        last = int(m)
        n = fa_.ftp.count(count)
        if n:
            out.append((frozenset({int(m)}), way, n))
            seen.setdefault(str(m), []).append(n)
    bad = sum(1 for lid in blank if lengths.get(lid) and seen.get(lid.split("-")[0])
              and lengths[lid] not in seen[lid.split("-")[0]])
    have = {(next(iter(a)), b) for a, b, _ in out}
    own = [w for w in wanted_of(laid) if (next(iter(w[0])), w[1]) not in have]
    return out + own, bad, len(blank)


#: ALIGNED_EDGE 1: the Down strip stitched over the right column went on the median left end of the numbers right of the
#: Across column, which clue text's and answers' stray digits pull off the column (No 2199: strip at 595, column at 513, its
#: clues 2-7 read as a second column, blank). The trial read (page_read) puts it at the left end most numbers share
#: (aligned_edge) when the two differ and keeps it when fewer lights stay blank. Only the pages the trial changes are read
#: again (tools/data/mephisto_aligned_edge.json, a committed list nothing writes: a fix-off/on scan of the 4+ blank pages).
ALIGNED_EDGE = 1
ALIGNED_EDGE_FILE = ROOT / "tools" / "data" / "mephisto_aligned_edge.json"
_ALIGNED_EDGE_NAMES = None


def aligned_edge_names():
    """The bare GALE_*.pdf names whose read ALIGNED_EDGE changes (a committed list nothing writes)."""
    global _ALIGNED_EDGE_NAMES
    if _ALIGNED_EDGE_NAMES is None:
        _ALIGNED_EDGE_NAMES = gi.committed_names(ALIGNED_EDGE_FILE)
    return _ALIGNED_EDGE_NAMES


#: READ_TRIAL 1: the cut features that move a page's lists (side_tail, numbered_cut) were each applied to every page a
#: later fix re-read, and a page they cut worse read worse (GALE_FP1802435651's Down strip took the Across list's tail and 12 more
#: lights went blank). A page left 4+ blank with such a feature applied is read again with each applied feature off in
#: turn, and the read leaving the fewest lights blank stands (the default on a tie): a page cannot read worse for it.
READ_TRIAL = 1
READ_TRIAL_FILE = ROOT / "tools" / "data" / "mephisto_read_trial.json"
_READ_TRIAL_NAMES = None
_OFF = set()   # features the trial read has off
_USED = set()  # features the read in hand applied
_ON = set()    # features the trial read has on that the first read leaves off (ALIGNED_EDGE)
_TRIED = set()  # features the read in hand could have had on


def read_trial_names():
    """The bare GALE_*.pdf names whose read READ_TRIAL changes (a committed list nothing writes)."""
    global _READ_TRIAL_NAMES
    if _READ_TRIAL_NAMES is None:
        _READ_TRIAL_NAMES = gi.committed_names(READ_TRIAL_FILE)
    return _READ_TRIAL_NAMES


#: LOW_TRIAL 1: the trial reads (READ_TRIAL's cut features off, NUMBERLESS and ALIGNED_EDGE on, REGROUP) were tried only on
#: a page left 4+ blank. A page left 1-3 blank is as much a page whose lists were cut or laid wrongly (a clue line with no
#: number read, the Across list's second column under the Down heading), and its read cannot get worse for the trial: a trial
#: read stands only when it leaves fewer lights blank. So the page is tried from the first blank light (TRIAL_FLOOR 1)
#: where the trial finds a better read; only the pages it changes are read again (tools/data/mephisto_low_trial.json, a
#: committed list nothing writes: a baseline-vs-fix scan of the open 1-3 blank pages).
LOW_TRIAL = 1
LOW_TRIAL_FILE = ROOT / "tools" / "data" / "mephisto_low_trial.json"
_LOW_TRIAL_NAMES = None
#: Set by a hand run to try the fix on every page (building the list).
LOW_TRIAL_ALL = False
TRIAL_FLOOR = 4


def low_trial_names():
    """The bare GALE_*.pdf names whose read LOW_TRIAL changes (a committed list nothing writes)."""
    global _LOW_TRIAL_NAMES
    if _LOW_TRIAL_NAMES is None:
        _LOW_TRIAL_NAMES = gi.committed_names(LOW_TRIAL_FILE)
    return _LOW_TRIAL_NAMES


def trial_floor(name):
    """How many blank lights a page needs for the trial reads: 1 for a page LOW_TRIAL changes (or every page in a
    hand run), else TRIAL_FLOOR."""
    if LOW_TRIAL and (LOW_TRIAL_ALL or name in low_trial_names()):
        return 1
    # A page re-due for RENUMBER (tools/data/mephisto_renumber.json) is tried from its first blank light too: its row laid
    # more clues than the lights it filled, so a run of clues sits under ids the grid lacks whatever the blank count.
    return 1 if RENUMBER and (name in renumber_names() or RENUMBER_GAP and name in renumber_gap_names()) else TRIAL_FLOOR


def page_read(path, store=STORE, asker=None, _grid=None):
    """(verdict, puzzle or None) of one saved page, read again with each cut feature it applied off when 4+ lights stay
    blank and the read is better without (READ_TRIAL)."""
    if _grid is not None or not READ_TRIAL:
        return _page_read(path, store, asker, _grid)
    _USED.clear()
    _TRIED.clear()
    best = _page_read(path, store, asker, _grid)
    used = sorted(_USED)
    tried = sorted(_TRIED)
    won = set()
    if len(best[0].get("blank") or ()) < trial_floor(path.name):
        return best
    for feature in tried if ALIGNED_EDGE else ():
        _ON.add(feature)
        try:
            again = _page_read(path, store, asker, _grid)
        finally:
            _ON.discard(feature)
        if len(again[0].get("blank") or ()) < len(best[0].get("blank") or ()):
            again[0]["trial"] = f"{feature} on"
            best = again
            won.add(feature)
    for feature in used:
        _OFF.add(feature)
        _ON.update(won)
        try:
            again = _page_read(path, store, asker, _grid)
        finally:
            _OFF.discard(feature)
            _ON.difference_update(won)
        if len(again[0].get("blank") or ()) < len(best[0].get("blank") or ()):
            again[0]["trial"] = f"{feature} off"
            best = again
    return best


def built(name, n, day, rows, laid, printed=None):
    """The puzzle of No `n` on the saved page `name`: the clues `laid` ({light: (text, count, group)}) on the grid `rows`."""
    doc = DOC_ID.search(name.upper())
    url = f"https://link.gale.com/apps/doc/{doc.group(0)}/STHA?sid=bookmark-STHA" if doc else None
    return fa.build(n, day, rows, "image", laid, None, 0, series=SERIES, name=f"Sunday Times Mephisto No {n}", url=url,
                    printed=printed or None)


def _page_read(path, store=STORE, asker=None, _grid=None):
    """(verdict, puzzle or None) of one saved page. `asker` stands in for the VLM (gale_jumbo_read.vlm_mended)."""
    import numpy as np
    import gale_listener as gl
    import gale_jumbo_read as gj
    import archive_org_jumbo as aj
    import ocr_clues
    img, cite = gi.images(path)[0]
    verdict = {"file": path.name}
    cited = printed_cite(path.name, cite_of(cite))
    if not cited:
        verdict["refused"] = "no Sunday Times citation on the page"
        return verdict, None
    day = cited[1]
    docid = DOC_ID.search(path.name.upper())
    dates, titled = docs_index()
    when = dates.get(docid.group(0)) if docid else None
    own = next((n for d, n in titled if d == when), None) if when else None
    doc = (when, own) if when else None
    if day < COUNT_FROM and not (doc and docs_number(*doc, titled)) and not offset_bounds(day, titled) \
            and not fall_number(day):
        # Before 1995 a titled neighbour sets the number, or the page's own printed one inside the neighbours'
        # offsets: with no titled page on one side there is nothing to check a printed number against.
        verdict.update(refused=UNNUMBERED, date=day.isoformat())
        return verdict, None
    key = gl.image_key(img)
    words = gl.page_words(img, key)
    text = ocr_clues.lines_of(words)
    near = near_offsets(day, load_ledger(store).values(), path.name) if day < COUNT_FROM else ()
    n, how = number_of(cited, text, doc, near)
    if n is None:
        verdict["refused"] = UNNUMBERED
        verdict["date"] = day.isoformat()
        got = printed_offset(day, text, titled) if day < COUNT_FROM else None
        if got:
            verdict.update(refused=UNCONFIRMED, seen=got[0])
        return verdict, None
    verdict.update(number=n, numberFrom=how, date=day.isoformat())
    gray = np.asarray(img.convert("L"), dtype=np.uint8)
    rows, found, why = _grid + (None,) if _grid else read_barred(gray)
    fitted = False
    if rows is None and found:
        # The bars alone do not read: the clue lists' counts, read without the grid, set them (mirror_fit).
        rows, found2, why2 = read_barred(gray, wanted=listed(img, key, words, found, gl))
        if rows is not None:
            found, fitted = found2, True
        else:
            why = why2 or why
    if rows is None:
        verdict["refused"] = f"grid unread: {why}"
        return verdict, None
    g = rows
    gpath = Path(store) / "grids" / f"{path.stem}.png"
    gpath.parent.mkdir(parents=True, exist_ok=True)
    img.crop(found["box"]).save(gpath)
    cut = beside_cut(words, found["box"]) or (ABOVE_FIX and above_cut(words, found["box"])) or None
    # HEAD_FIX: the grid-wrapping lists are the 1960s'; the 1989-2004 pages' Down heading beside the grid is theirs
    # (the lists under it), not a second page column.
    wrapped = None if cut or day.isoformat() >= "1989" else wrapped_cut(words, found["box"])
    lefted = None if cut or wrapped else left_cut(words, found["box"])
    plain = not (cut or wrapped or lefted)
    cut = cut or wrapped or under_cut(words, found["box"])
    if NUMBERED_CUT and plain and "numbered_cut" not in _OFF:
        numbered = numbered_cut(words, found["box"], cut)
        if numbered:
            _USED.add("numbered_cut")
        cut = numbered or cut
    sided = SIDE_FIX and plain and side_strip(words, found["box"], cut, gl)
    if sided:
        block = side_block(img, key, words, cut, sided, gl) or lists_block(img, key, words, cut, gl)
    elif lefted:
        block = left_block(img, words, found["box"], lefted, gl) or lists_block(img, key, words, cut, gl)
    else:
        block = wrapped_block(img, words, found["box"], cut, gl) if wrapped else lists_block(img, key, words, cut, gl)
    if not block:
        verdict["refused"] = "no Mephisto clue lists found on the page"
        return verdict, None
    blocks = [block]
    lengths = {f"{k}-{d}": len(cells) for (k, d), cells in aj.rg.light_cells(g).items()}
    _LAY["lengths"] = lengths
    read, laid = gl.times_read(blocks, lengths)
    if laid is None and not fitted:
        # The bars read symmetric but the lights do not fit the lists: the lists' counts set the bars again.
        again, found2, _ = read_barred(gray, wanted=listed(img, key, words, found, gl))
        if again is not None and again != g:
            g, found, fitted = again, found2, True
            lengths = {f"{k}-{d}": len(cells) for (k, d), cells in aj.rg.light_cells(g).items()}
            _LAY["lengths"] = lengths
            read, laid = gl.times_read(blocks, lengths)
    if WINDOW_READ:
        # WINDOW_READ: every reading refused "no reading parses" (the cut's block holds no list the readers parse): the lists
        # are looked for over the whole page outside the grid, kept only where that parses (gale_jumbo_read.window_retry).
        read, laid, wide = gj.window_retry(gl, img, key, found["box"], lengths, read, laid)
        verdict["windowRead"] = WINDOW_READ
        if wide:
            blocks, block = wide, wide[0]
    if WINDOW and laid is not None and "window" not in _OFF and read.get("clues", 0) * WINDOW_SHARE < len(lengths):
        # WINDOW: the lists parsed to fewer clues than half the grid's lights (a cut that took one column or a stretch of the
        # lists): the page is tried with the lists read from the whole page outside the grid (see window_cut).
        _TRIED.add("window")
        if "window" in _ON or WINDOW_ALL:
            wide = gl.times_block(img, key, window_cut(img, found["box"]), words)
            if wide:
                read2, laid2 = gl.times_read([wide], lengths)
                if laid2 is not None and read2.get("clues", 0) > read.get("clues", 0):
                    blocks, block, read, laid = [wide], wide, read2, laid2
    if fitted:
        verdict["barsFitted"] = True
    verdict.update({k: v for k, v in read.items() if k in ("agreed", "clues", "refused")})
    if laid is None:
        return verdict, None
    voted = dict(laid)
    if SWAP_DIR:
        laid = swapped_lights(dict(laid), lengths)
    laid, blank = aj.lay_on(dict(laid), g)
    blank = {**(read.get("blank") or {}), **blank}
    tails = {t for _, _, group in laid.values() for t in (group or [])[1:]}
    for lid, (text, _, _) in laid.items():
        if lid not in tails and not (text or "").strip():
            blank.setdefault(lid, gj.UNLAID)
    if REGROUP and len(blank) >= trial_floor(path.name) and (REGROUP_ALL or path.name in regroup_names() or (
            len(blank) < 4 and trial_floor(path.name) == 1)):
        again = regrouped_read(blocks, lengths, g, gl, gj, aj)
        if again and len(again[1]) < len(blank):
            laid, blank, read, voted = again
            verdict.update({k: v for k, v in read.items() if k in ("agreed", "clues", "refused")})
            verdict["regroup"] = True
    kept_words = {}

    def build(laid):
        return built(path.name, n, day, g, laid, {**(read.get("asPrinted") or {}), **kept_words})

    def gate(laid, blank):
        return gale_read.gate_checked(gj.labels_cut(laid), blank, lengths, build, TOOL, lambda: gl.page_lays(blocks, lengths))
    laid, blank, gated = gate(laid, blank)
    # LOST_MANY: a blank light of a page whose lists were found, or a suspect clue, read again in its own band
    laid, blank, _ = gj.lost_reread(verdict, blocks, laid, blank, lengths, gl)
    heard = []
    if VLM_GRID and not _grid and (VLM_GRID_ALL or path.name in vlm_grid_names()) and asker is None and len(blank) >= 4:
        import file_archive_org_puzzles as fa_

        def asker(im, box):
            heard.append(fa_.vlm.read(fa_.vlm.crop(im, box)))
            return heard[-1]
        if not fa_.vlm.wanted():
            asker = None
    laid, blank, asked = gj.vlm_mended(blocks, laid, blank, lengths, gl, asker, voted, kept_words, lefts_of=column_lefts,
                                       cap=VLM_ALL, strip_ocr=True)
    if heard and len(blank) >= 4:
        want, bad, total = vlm_wanted("\n".join(heard), laid, blank, lengths)
        if bad >= VLM_GRID_SHARE * total:
            again, found2, _ = read_barred(gray, wanted=want)
            if again is not None and again != g:
                v2, p2 = page_read(path, store, None, _grid=(again, found2))
                if p2 is not None and len(v2.get("blank") or ()) < len(blank):
                    v2["vlmGrid"] = len(blank)
                    return v2, p2
    if asked:
        verdict["vlmColumns"] = asked
    if blank:
        laid, blank, tight = tight_mended(block, laid, blank, lengths, gl, asker)
        if tight:
            verdict["tightClues"] = tight
    laid, blank, late = gate(laid, blank)
    gale_read.gate_noted(verdict, blank, gated, late)
    verdict["lights"] = len(laid)
    verdict["blank"] = sorted(blank)
    verdict["why"] = {k: str(v)[:80] for k, v in sorted(blank.items())}
    puzzle = build(laid)
    verdict["whole"] = bool(fa.complete(puzzle))
    if not verdict["whole"] and not blank:
        # Every clue has text, so what keeps the page from whole is a clue complete() refuses (a bracket it never
        # pairs, a word the OCR made up): named, so a "not whole, no blanks" row says which clues.
        verdict["unfit"] = sorted({f"{k}": str(v)[:60] for k, v in (fa.faults(puzzle) or {}).items()}.items()) + [
            f"{e['number']}-{e['direction']}: suspect" for e in puzzle["entries"]
            if fa.suspect((e.get("clue") or {}).get("text", ""), printed=(e.get("clue") or {}).get("asPrinted") or ())]
    return verdict, puzzle


#: WINDOW 1: a page whose lists parsed to fewer clues than half its grid's lights (r348: 113 of the 115 pages left 4+ blank
#: "no clue read for it" had under half their lights' clues parsed: the cut took one column or a stretch of the lists) is
#: read again with the lists looked for over the whole page outside the grid (window_cut), the Listener's own
#: heading/number-column finder (gale_listener.read_page) choosing the lists; page_read's trial keeps the read only when it
#: leaves fewer lights blank. The rule is the page's measured clue count against its lights, not a paper or a year; any
#: reader that shares this code path gets it. tools/data/mephisto_window.json names the pages whose ledger rows meet it
#: (version 5, not whole, 4+ blank, clues x 2 < lights, "no clue read for it") to be read once.
WINDOW = 1
WINDOW_SHARE = 2
#: WINDOW_READ 1: see gale_jumbo_read.WINDOW_READ (a page refused "no reading parses" is read with the whole-page window).
WINDOW_READ = 1
WINDOW_FILE = ROOT / "tools" / "data" / "mephisto_window.json"
_WINDOW_NAMES = None
#: Set in a hand run to try the window on every page the rule measures.
WINDOW_ALL = False


def window_names():
    """The bare GALE_*.pdf names whose read WINDOW changes (a committed list nothing writes)."""
    global _WINDOW_NAMES
    if _WINDOW_NAMES is None:
        _WINDOW_NAMES = gi.committed_names(WINDOW_FILE)
    return _WINDOW_NAMES


def window_cut(img, box):
    """(box, masks) of the whole page with the grid at `box` masked white: the lists wherever they stand (under, beside or
    above the grid, in any number of columns). Needs no edition dir."""
    return jr.whole_page_cut(img, box)


#: KEEP_BEST 1: a page's row is replaced by a read only when that read leaves no more lights blank than the best earlier
#: row of the same grid (same number and light count). A feature added later (RENUMBER, LOW_TRIAL, NUMBERLESS, ...) can
#: change a page's default read for the worse (r343: 65 pages whose last row left more blank than an earlier one, 6 of
#: the 82 newly counted "no clue read for it" pages); the earlier row's read stands, the new stamps are put on it so the
#: page is not due again. Pages whose last row is worse than an earlier one are read again once
#: (tools/data/mephisto_keep_best.json, a committed list nothing writes: built from the ledger).
KEEP_BEST = 1
KEEP_BEST_FILE = ROOT / "tools" / "data" / "mephisto_keep_best.json"
_KEEP_BEST_NAMES = None


def keep_best_names():
    """The bare GALE_*.pdf names whose last row is worse than an earlier read of the same grid."""
    global _KEEP_BEST_NAMES
    if _KEEP_BEST_NAMES is None:
        _KEEP_BEST_NAMES = gi.committed_names(KEEP_BEST_FILE)
    return _KEEP_BEST_NAMES


def best_row(name, verdict, store=STORE):
    """The earlier ledger row of page `name` read from the same grid (number, light count) as `verdict` that leaves the
    fewest lights blank (the latest on a tie), or None."""
    path = Path(store) / LEDGER
    best = None
    try:
        lines = path.read_text().splitlines()
    except OSError:
        return None
    for line in lines:
        if f'"{name}"' not in line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("file") != name or row.get("refused") or row.get("failed") or not isinstance(row.get("blank"), list):
            continue
        if row.get("number") != verdict.get("number") or row.get("lights") != verdict.get("lights"):
            continue
        if row.get("refusedWrite") and not row.get("wrote"):
            continue  # its blanks are fewer only by a clue the write gate refused
        if best is None or len(row["blank"]) <= len(best["blank"]):
            best = row
    return best


def keep_best(verdict, stamps, store=STORE):
    """The ledger row for `verdict` (a read's result) with the fix `stamps`: the best earlier row of the same grid, stamped,
    when the new read leaves more lights blank than it."""
    if verdict.get("refused") or verdict.get("failed") or verdict.get("whole") or verdict.get("wrote") \
            or not isinstance(verdict.get("blank"), list):
        return {**verdict, **stamps}
    best = best_row(verdict.get("file"), verdict, store)
    if best is not None and len(best["blank"]) < len(verdict["blank"]):
        # (the rereads this read made are stamped on the row kept, or it is due for them again: gale_jumbo_read.lost_reread)
        made = {k: verdict[k] for k in ("lostFix", "lostMany", "disputeFix", "lostShort", "gapsRead") if k in verdict}
        return {**best, **stamps, **made, "kept": f"{len(verdict['blank'])} blank read, {len(best['blank'])} kept"}
    return {**verdict, **stamps}


def stamped(verdict, store=STORE):
    """The ledger row of a read: `verdict` stamped with every fix this code reads by, or the better earlier row kept (keep_best)."""
    return keep_best(verdict, {"cutFix": CUT_FIX, "version": VERSION, "unreadableFix": gale_read.UNREADABLE_FIX, "gateFix": gale_read.GATE_FIX, "gridFix": GRID_FIX, "numberFix": NUMBER_FIX,
                "tailFix": TAIL_FIX, "runFix": RUN_FIX, "countFix": COUNT_FIX, "bridgeFix": BRIDGE_FIX, "anchorFix": ANCHOR_FIX, "columnFix": COLUMN_FIX,
                "bareFix": BARE_FIX, "listsFix": LISTS_FIX, "wrapFix": WRAP_FIX,
                "leftFix": LEFT_FIX, "midFix": MID_FIX, "headFix": HEAD_FIX,
                "solutionFix": SOLUTION_FIX, "downFix": DOWN_FIX, "headRowFix": HEAD_ROW_FIX,
                "latticeFix": LATTICE_FIX, "vlmAllFix": VLM_ALL_FIX, "enumFix": ENUM_FIX, "downGap": DOWN_GAP,
                "vlmMissFix": VLM_MISS_FIX, "stripFix": STRIP_FIX, "hangFix": HANG_FIX, "downLeft": DOWN_LEFT, "leftGap": LEFT_GAP, "priorFix": PRIOR_FIX,
                "strayFix": STRAY_FIX, "gapFix": GAP_FIX, "aboveFix": ABOVE_FIX, "sideFix": SIDE_FIX, "sideTail": SIDE_TAIL,
                "tallHead": TALL_HEAD, "leadFix": LEAD_FIX, "columnStop": COLUMN_STOP, "headingGap": HEADING_GAP, "leftTitle": LEFT_TITLE, "aboveWide": ABOVE_WIDE, "wideBelow": WIDE_BELOW, "riseFix": RISE_FIX, "formFix": FORM_FIX, "barWindow": BAR_WINDOW, "barPitch": BAR_PITCH, "wideRefit": WIDE_REFIT, "answersFix": ANSWERS_FIX, "runFirstFix": RUN_FIRST_FIX, "bracketFix": BRACKET_FIX, "fallFix": FALL_FIX, "misreadFix": MISREAD_FIX, "headlessFix": HEADLESS_FIX, "numberedCut": NUMBERED_CUT, "noList": NO_LIST, "swapDir": SWAP_DIR, "noParse": NO_PARSE, "vlmGrid": VLM_GRID, "regroupFix": REGROUP, "listenerFix": LISTENER_FIX, "readTrial": READ_TRIAL, "alignedEdge": ALIGNED_EDGE, "numberless": NUMBERLESS, "lowTrial": LOW_TRIAL, "renumber": RENUMBER, "renumberGap": RENUMBER_GAP, "keepBest": KEEP_BEST, "lostMany": LOST_MANY, "gapClue": GAP_CLUE, "gapEdge": GAP_EDGE, "printedFix": PRINTED_FIX, "windowFix": WINDOW, "windowRead": WINDOW_READ, "splitFix": SPLIT_FIX, "listsRead": LISTS_READ, "columnFoot": COLUMN_FOOT, "headingFix": HEADING_FIX}, store)


def read_unit(rel, saved=SAVED, store=STORE):
    """Read one saved page (a unit's rel, "mephisto:NAME" or NAME); see gale_read.read_unit. A held puzzle is only given the clues it lacks.
    Returns "read", "current" or "failed"."""
    name = gale_read.unit_name(rel, PREFIX)
    path = Path(saved) / name
    ledger = load_ledger(store)
    before = ledger.get(name)
    if not path.exists() or read_done(before, ledger):
        return "current"
    return gale_read.read_unit(name, before, lambda: read_page(path, store), lambda row: append_row(row, store),
                               VERSION, TOOL, SERIES, row=lambda verdict: stamped(verdict, store), refuse=filing_faults)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["plan"]:
        print(len(plan()))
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
