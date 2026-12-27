#!/usr/bin/env python3
"""The Nation's weekly cryptic, from the magazine's own article pages.

    python3 tools/fetch_nation.py urls         # list every puzzle page from the sitemaps
    python3 tools/fetch_nation.py download     # fetch the pages not yet held
    python3 tools/fetch_nation.py file [N...]  # file every held page (or these numbers)
    python3 tools/fetch_nation.py redate [N...] # move held records onto their page's issue date

thenation.com prints each puzzle as an HTML clue list, numbered and with
enumerations: Kosman and Picciotto's since 2011, and the Frank W. Lewis
puzzles (1947-2009) the site reprinted in 2009-11 under their original number,
each page saying which issue it "originally appeared in". The pages carry no
grid a script can read (the printable PDF is barred by robots.txt) and no
answers, so the grid is rebuilt from the clue numbers and enumerations
(tools/reconstruct_grid.py) and the puzzle is filed unsolved for the backfill.
A page whose grid will not rebuild to exactly one grid is counted by reason
and left held in downloads.NATION for a later builder.

The puzzle number is the one the page's title prints, and its date is the
issue it first appeared in.
"""
import clue_text
import collections
import datetime
import functools
import html
import itertools
import json
import math
import re
import sys
from pathlib import Path

import boilerplate  # the paper's publishing notes in the preamble; tools/boilerplate.py
import downloads
import http_fetch
import enumeration  # a clue's printed counts; tools/enumeration.py
import light_spec
import reconstruct_grid as rg
from clues_only import entries_from_grid, worded_entries
from fetch_puzzle import puzzle_path
from puzzle_write import write_puzzle_file
from source_rows import PRINTED_COUNT_WRONG, SOURCE_DATE_WRONG, correct_source_date, printed_count_wrong
from file_penguin_puzzle import separators
from groups import entry_id, is_pointer
from normalise_linked_enumerations import normalise_record, resolve_groups
from series import puzzle_id

SERIES = "nation"
#: A "Crossword Classic #N" page's printed number less its title's N (meta()): the 25 classics are Nos 233-257.
CLASSIC_OFFSET = 232
TOOL = "tools/fetch_nation.py"
SITE = "https://www.thenation.com"
DIR = downloads.NATION
PAGES = DIR / "html"
URLS = DIR / "urls.json"
# The Nation prints 15x15 and 13x13 blocked grids; the rebuild tries those.
SIZES = (15, 13)
# 400k ran 40 of 150 pages out of budget (2026-10-14 run); 1478 and 259 need
# 1.15M even with the cap below. reconstruct_grid's own default.
MAX_NODES = 2_000_000
# No line of blocks longer than five: 383 of the 392 Nation grids filed by
# 2026-10-14, and the nine that break it (771, 1590, 1599, 1610, 1612, 1629,
# 3152, 3154, 3185) all came from the page's own grid picture, which is tried
# before the search. Without it the search spends its budget on grids opening
# with a row of blocks.
MAX_BLACK_RUN = 5
PUZZLE_URL = re.compile(r"/article/[a-z0-9-]+/(?:[a-z-]*puzzle-(?:no-)?\d+(?:-\d)?|crossword-classic-\d+)/?$")


# Pages whose printed counts belong to the themed answers, not to the grid's
# lights (3406: nine lights print a count three more than their cells, "5,7"
# over nine cells at 11-across, the solution's [ant]ELOPE and [n]ATION being
# the answers less letters the grid never holds). Such a page is held to its
# picture's numbering alone: each light takes the picture's length, the counts
# stay as printed, and a count that does not add up to its light cuts no word
# breaks. The solve enters the cells' letters and records the alteration.
COUNTS_ARE_ANSWERS = {
    "nation-3406": "the page's solution notes spell answers (CONSTELLATION, "
                   "[ant]ELOPE, [n]ATION) longer than the 15x15 grid's lights",
    "nation-3373": "the next page's solution notes enter every across answer "
                   "(FO(RCE)PS, [e]MAN + TRAP, P[a]INTER) with a letter the barred "
                   "grid's light does not hold: each across light is one cell "
                   "shorter than its printed count",
}


# Barred grids, which neither the pixel reader (blocks) nor the search builds:
# the bars of the page's grid picture, read once off the picture's ruled lines
# (a thick bar is 7+ dark pixels across the line, a thin rule 2-5) and held to
# the clue list by barred_lights(): every clue number must start a light of
# the printed length. Same format as the puzzle's `bars` (puzzle.schema.json).
BARRED_GRIDS = {
    # grid3450.jpg, 11 x 10, with circled and shaded cells the schema has no
    # field for (the preamble, filed verbatim, names them).
    "nation-3450": ["....+..b...", "rrrrb..brr.", "....+r.b...", "..brb.bb..b",
                    "+rr.b.rbb..", ".b.b+b..b+.", ".b.rrr...b.", ".b..r....+.",
                    "rb...r+..b.", ".....r....."],
}


# Pages that serve another puzzle's clues under their own number and title:
# 1615's page prints 1616's list (the Wayback copies of 2014 and 2018 and the
# live page all do), 3365's prints 3364's. Filing one would give the puzzle
# the wrong clues, so read_page refuses it, unless CLUES_ELSEWHERE holds the
# right list.
SERVES_ANOTHERS_CLUES = {"nation-1615": "nation-1616", "nation-3365": "nation-3364"}

# The right clue list for such a page, found elsewhere and kept as text lines
# (tools/data): 3365's is the PDF the page links
# (wp-content/uploads/2015/05/crossword20150615-puzzle3365.pdf, "Puzzle No.
# 3365", June 15, 2015). 1615's has no other source.
CLUES_ELSEWHERE = {"nation-3365": Path(__file__).parent / "data" / "nation-3365-clues.txt"}

# The setters' introduction for a page whose clues say "See introduction" and
# whose text does not carry it: it is printed only on the page's printable PDF
# (3373's: wp-content/uploads/2015/09/crossword20150928-puzzle3373.pdf), kept
# verbatim as text (tools/data). Without it the themed lights are undefined and
# the alteration it names (each across drops a P) is printed nowhere.
PREAMBLE_ELSEWHERE = {"nation-3373": Path(__file__).parent / "data" / "nation-3373-preamble.txt"}


def preamble_for(pid, head):
    """The setters' note for page `pid`: PREAMBLE_ELSEWHERE's text where the
    page does not carry it, else what the page prints above its clues."""
    if pid in PREAMBLE_ELSEWHERE:
        return PREAMBLE_ELSEWHERE[pid].read_text(encoding="utf-8").strip()
    return preamble_of(head)


def page_lines(page, pid):
    """lines_of(page), or the clue list held in CLUES_ELSEWHERE for a page
    that serves another puzzle's."""
    if pid in CLUES_ELSEWHERE:
        return [ln for ln in CLUES_ELSEWHERE[pid].read_text().splitlines() if ln.strip()]
    return lines_of(page)


def barred_lights(bars):
    """({number: (x, y, length)} across, {...} down) of a barred grid: every
    cell holds a letter, a light is a run of two or more cells no bar cuts,
    numbered row-major at the cells where one starts."""
    rows, cols = len(bars), len(bars[0])
    right = lambda x, y: x + 1 < cols and bars[y][x] in "r+"
    below = lambda x, y: y + 1 < rows and bars[y][x] in "b+"
    across, down, number = {}, {}, 0
    for y in range(rows):
        for x in range(cols):
            a = (x == 0 or right(x - 1, y)) and x + 1 < cols and not right(x, y)
            d = (y == 0 or below(x, y - 1)) and y + 1 < rows and not below(x, y)
            if not (a or d):
                continue
            number += 1
            if a:
                n = 1
                while x + n < cols and not right(x + n - 1, y):
                    n += 1
                across[number] = (x, y, n)
            if d:
                n = 1
                while y + n < rows and not below(x, y + n - 1):
                    n += 1
                down[number] = (x, y, n)
    return across, down


def build_barred(pid, m, head, across, down, bars, url):
    """(puzzle, None) or (None, why not): the barred grid `bars` married to the
    clue list. A printed count must be its light's length; one the page
    withholds (3450's across) is filed with none."""
    ac, dn = barred_lights(bars)
    entries = []
    for direction, lights, found in (("across", across, ac), ("down", down, dn)):
        if [lg[0] for lg in lights] != sorted(found):
            return None, (f"the barred grid's {direction} lights {sorted(found)} are not "
                          f"the clue list's {[lg[0] for lg in lights]}")
        for lg in lights:
            x, y, length = found[lg[0]]
            printed = (lg[3] or {}).get("enumeration")
            if (printed and sum(enumeration.counts(printed)) != length
                    and pid not in COUNTS_ARE_ANSWERS):
                return None, f"{lg[0]}-{direction} prints ({printed}) over {length} cells"
            line = f"{lg[3]['clue']} ({printed})" if printed else lg[3]["clue"]
            entries.append({"number": lg[0], "direction": direction,
                            "position": {"x": x, "y": y}, "length": length,
                            "clue": enumeration.clue(line), "solution": None})
    entries.sort(key=lambda e: (e["number"], e["direction"] != "across"))
    n = m["number"]
    puzzle = {"id": pid, "number": n, "series": SERIES,
              "name": f"The Nation cryptic crossword No {n}", "setter": m["setter"],
              "date": m["date"], "preamble": preamble_for(pid, head),
              "dimensions": {"cols": len(bars[0]), "rows": len(bars)}, "bars": list(bars),
              "source": {"publisher": "The Nation", "url": url, "retrievedFrom": "publisher",
                         "acquiredBy": TOOL, "acquiredOn": datetime.date.today().isoformat(),
                         "gridOrigin": "published"},
              "entries": entries}
    if not puzzle["preamble"]:
        del puzzle["preamble"]
    return puzzle, None


def get(url):
    """The page as text; tools/http_fetch.py owns the UA, the gap between
    requests and the retries."""
    return http_fetch.polite_get(url, parse=lambda body: body.decode("utf-8", "replace"))


def list_urls():
    """Every puzzle page the sitemaps name, written to URLS."""
    maps = re.findall(r"<loc>([^<]+)</loc>", get(f"{SITE}/sitemap_index.xml"))
    found = set()
    for m in maps:
        if "/article-sitemap" not in m:
            continue
        try:
            found.update(u for u in re.findall(r"<loc>([^<]+)</loc>", get(m))
                         if PUZZLE_URL.search(u))
        except OSError as e:
            print(f"{m}: {e}", file=sys.stderr)
    DIR.mkdir(parents=True, exist_ok=True)
    URLS.write_text(json.dumps(sorted(found), indent=0) + "\n")
    print(f"{len(found)} puzzle pages in {len(maps)} sitemaps")


def page_path(url):
    return PAGES / (url.rstrip("/").rsplit("/", 1)[1] + ".html")


def download():
    PAGES.mkdir(parents=True, exist_ok=True)
    urls = json.loads(URLS.read_text())
    todo = [u for u in urls if not page_path(u).exists()]
    print(f"{len(todo)} of {len(urls)} pages to fetch", flush=True)
    for i, url in enumerate(todo, 1):
        try:
            text = get(url)
        except OSError as e:
            print(f"{url}: {e}", flush=True)
            continue
        page_path(url).write_text(text)
        if i % 50 == 0:
            print(f"{i}/{len(todo)}", flush=True)


# ------------------------------------------------------------------ parsing

BLOCK = re.compile(r"(?i)<br\s*/?>|</(?:div|p|li|h\d|tr)>")
# "14Argued page was in front (4)": 3280 sets some numbers flush to the clue.
NUMBERED = re.compile(r"^(\d{1,2})(?:\b|(?=[A-Z]))\s*(.*)$")
# "8 and 1 down", "12, 20 across", "3/14", "1 and 14D": the extra numbers of a linked clue.
# Also "15, 18, 5D, and 21D" with its serial comma (3507, 3498), and "1 &amp; ;
# 30", a page's "&" with a stray ";" (3325): each refused as one light holding
# the whole group's count.
LINKED = re.compile(r"^((?:\s*(?:,\s*(?:and|&)?|and|&|/)\s*;?\s*\d{1,2}"
                    r"(?:\s*(?:across|down)|(?-i:[AD])\b)?)+)\s+(.*)$", re.I)
ENUM = re.compile(r"^(.*?)\s*\(\s*([\d][\d\s,.'’\-–]*)\s*\)\s*$")
# "See 7A" (3482) as well as "See 7 across"; group 2 the direction, if named.
SEE = re.compile(r"^see\s+(\d{1,2})(?:\s*-?\s*(across|down|a|d))?\s*\.?$", re.I)
# "F Attach securely (6)" between 9 and 11 across (3258): a clue, closed by
# its count, whose number the page set as a letter. It is read as the one
# number that fits between its neighbours, or the list ends there as before.
GARBLED = re.compile(r"^(?!\d+\s)(\S{1,2})\s+(\S.*\(\s*\d[\d\s,.'’\-–]*\)\s*)$")


def lines_of(page):
    """The article body as text lines, the clue list among them."""
    start = page.find("<article")
    end = page.find("Submit a correction", start)
    body = page[start:end if end > 0 else None]
    body = re.sub(r"(?is)<(script|style)\b.*?</\1>", "", body)
    # The site drops its sidebars into the clue list as <aside>s ("Current
    # Issue / View our current issue" after 3505's 12-across, "Related
    # Article / Puzzle No. 308", the "Puzzled?" note after 3529's 1-across).
    # Read as lines they ended the across list there, so puzzles were held
    # with half a list and refused as asymmetric (clues_only.implausible).
    body = re.sub(r"(?is)<aside\b.*?</aside>", "", body)
    # ...and its "Popular" carousel, a <section> (3450's down list, 3418's).
    body = re.sub(r"(?is)<section\b[^>]*popular-articles.*?</section>", "", body)
    # ...and its hidden paragraph counter, set flush after each line's text
    # ('(1-9)<span class="paranum hidden">3</span>'): read as text, 3520's
    # headings became "ACROSS2" and "DOWN19" and no clue list was found.
    body = re.sub(r"(?is)<span\b[^>]*\bparanum\b[^>]*>.*?</span>", "", body)
    body = BLOCK.sub("\n", body)
    text = html.unescape(re.sub(r"<[^>]+>", "", body))
    text = text.replace(" ", " ").replace(" ", " ").replace(" ", " ")
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.split("\n")]
    # A tag the page escaped by mistake ("strong&gt;27 Cheerful lad", 3494),
    # and a lone dash set beside a clue for layout (3493's 1-across).
    lines = [re.sub(r"^/?(?:strong|b|em|span)>\s*", "", ln) for ln in lines]
    # ...and a stray "a " set before a clue's number (3205's "a 19 Bit of
    # argyle"), which ended the down list at 16 and lost 19, 20, 23, 24.
    lines = [re.sub(r"^a (?=\d{1,2} )", "", ln) for ln in lines]
    return [ln for ln in lines if ln and not re.fullmatch(r"[–—-]+", ln)]


def meta(page):
    title = re.search(r'<meta property="og:title" content="([^"]+)"', page)
    title = html.unescape(title.group(1)) if title else ""
    # "Crossword Classic #1".."#25" (2008) are Lewis's first puzzles, counted
    # from 1 by the site: #1 is "From the October 18, 1947, issue", #10
    # December 20 and #25 April 3, 1948, a week a number. The magazine's
    # printed count was at 233 that week (nation_anchors: No 235 on 1947-11-01,
    # 253 on 1948-03-06, and No 258 is the next page's, 1948-04-10), so a
    # classic is filed at its printed number, #N + CLASSIC_OFFSET.
    number = re.search(r"\b(?:Puzzle\s*(?:No\.?\s*)?|(Crossword Classic)\s*#\s*)(\d+)\b", title, re.I)
    flat = html.unescape(re.sub(r"<[^>]+>", "", page))
    original = re.search(r"(?:(?:originally )?appeared in|From) the (\w+ \d{1,2}, \d{4}),? issue", flat)
    issue = (original or re.search(r"This article appears in the\s+(\w+ \d{1,2}, \d{4})\s+issue", flat))
    author = re.search(r'aria-label="author name ([^"]+)"', page)
    posted = re.search(r'<meta property="article:published_time" content="(\d{4}-\d\d-\d\d)', page)
    posted = posted.group(1) if posted else None
    date = None
    if number:
        number = int(number.group(2)) + (CLASSIC_OFFSET if number.group(1) else 0)
    if issue:
        date = datetime.datetime.strptime(issue.group(1), "%B %d, %Y").date()
        if number:
            date = correct_source_date(puzzle_id(SERIES, number), date)
        date = date.isoformat()
    else:
        # A page naming no issue: the day it went online, until read_page
        # moves it onto the issue clock (issue_date()).
        date = posted
    return {"title": title, "number": number or None,
            "date": date, "original": bool(original), "issued": bool(issue), "posted": posted,
            "setter": html.unescape(author.group(1)) if author else None}


def clue_lists(lines):
    """({"across": [...], "down": [...]}, preamble lines): light_spec's entries
    ({"number", "clue", "enumeration"}) in printed order."""
    # The page's excerpt above the body can repeat the first clue under its
    # own ACROSS, so the list is the last ACROSS before the last DOWN.
    downs = [i for i, ln in enumerate(lines) if ln.upper() == "DOWN"]
    acrosses = [i for i, ln in enumerate(lines) if ln.upper() == "ACROSS"
                and downs and i < downs[-1]]
    if not acrosses:
        return None, []
    a, d = acrosses[-1], downs[-1]
    out = {}
    for direction, part in (("across", lines[a + 1:d]), ("down", lines[d + 1:])):
        entries, pending = [], None
        for ln in part:
            m = NUMBERED.match(ln)
            if m and (pending is None or not pending.get("open")):
                if pending:
                    entries.append(pending)
                pending = {"number": m.group(1), "text": m.group(2), "open": True}
            elif pending is not None and m is None and pending.get("open"):
                pending["text"] = (pending["text"] + " " + ln).strip()
            elif m and pending is not None:
                entries.append(pending)
                pending = {"number": m.group(1), "text": m.group(2), "open": True}
            elif m is None and pending is not None and GARBLED.match(ln):
                entries.append(pending)
                pending = {"number": None, "text": GARBLED.match(ln).group(2), "open": False}
                continue
            else:
                break
            # A clue is closed by its enumeration or its "See N" — the pointer
            # and nothing else (groups.POINTER). "See 2 if confused about" is
            # the first line of a clue of its own (3257's 1-across) and runs on.
            t = pending["text"]
            t = re.sub(r"\s*\(hyphenated\)\s*$", "", t, flags=re.I)
            # ...after the linked numbers: "26 and 27 See 6 across" (1614)
            # is closed by its pointer, or it runs on into the page's note
            # below the list.
            link = LINKED.match(t)
            t = link.group(2) if link else t
            if ENUM.match(t) or SEE.match(t) or is_pointer(t, counted=True):
                pending["open"] = False
        if pending and pending["text"]:
            entries.append(pending)
        for i, e in enumerate(entries):
            if e["number"] is None:
                before = entries[i - 1]["number"] if i else None
                after = entries[i + 1]["number"] if i + 1 < len(entries) else None
                if before and after and int(after) - int(before) == 2:
                    e["number"] = str(int(before) + 1)
                else:
                    del entries[i:]
                    break
        rows = []
        for e in entries:
            number, text = e["number"], e["text"]
            link = LINKED.match(text)
            if link:
                extra = re.findall(r"\d{1,2}", link.group(1))
                number = ",".join([number] + extra)
                text = link.group(2)
            see = SEE.match(text)
            if see:
                # The direction stays: "See 1D" on an across light names
                # 1-down, not the 1-across a bare "See 1" would.
                where = {"a": " across", "d": " down"}.get((see.group(2) or "")[:1].lower(), "")
                # "26 and 27 See 6 across" (1614) is two continuations, each
                # its own light: one row per number, or light_spec reads the
                # field "26,27" as one redirect with no number.
                rows.extend({"number": n, "clue": f"See {see.group(1)}{where}",
                             "enumeration": None} for n in number.split(","))
                continue
            # Lewis's 1948 pages note a hyphen after the count ("(8)
            # (hyphenated)", Crossword Classic 14): the count is still printed,
            # and the note stays with the clue.
            note = re.search(r"\s*\((hyphenated)\)\s*$", text, re.I)
            if note and ENUM.match(text[:note.start()]):
                c, n = ENUM.match(text[:note.start()]).groups()
                text = f"{c} ({note.group(1)}) ({n})"
            m = ENUM.match(text)
            rows.append({"number": number, "clue": (m.group(1) if m else text).strip(),
                         "enumeration": clue_text.enum_figures(m.group(2))
                         if m else None})
        out[direction] = rows
    return out, lines[:a]


def preamble_of(head):
    """The setters' note to solvers above the clue list, if any."""
    keep, on = [], False
    for ln in head:
        if "Word Salad" in ln or "printable PDF" in ln:
            on = True
            continue
        if on and not re.search(r"freestar|placementName|slotId|targeting|^Click$|^HERE$", ln):
            keep.append(ln)
    # The page's chrome sits in the same stretch on many pages: the share bar
    # with its byline and dates ("Joshua Kosman and Henri Picciotto Share Copy
    # Link Facebook ... This article appears in the November 5, 2012 issue."),
    # newsletter and subscription blurbs, the "Puzzled? ..." promo. None of it
    # is a note to solvers; tools/boilerplate.py names it, and the corpus audit
    # (puzzle_integrity.check_preamble) refuses a preamble still holding it.
    text = " ".join(keep).strip()
    return boilerplate.strip(text) or None


# Pages below this number are Lewis reprints of 2009-11; from it on (Lewis's
# last run, 2008-09, then Kosman and Picciotto) each is dated by its own issue.
REPRINTS_BELOW = 3100
# How far a reprint naming no original issue may be dated from the nearest
# number that names one, a week a number.
NEIGHBOUR_REACH = 6


def page_facts():
    """[stamp, number, names an original, date, issued, posted] for every held
    page, read from the on-disk cache and refreshed only for pages whose stat
    moved: the dating checks read every page's facts, and parsing each of
    thousands of pages on the shared disk stalled it."""
    seen, moved = _original_seen(), False
    for path in PAGES.glob("*.html"):
        st = path.stat()
        stamp = [st.st_mtime_ns, st.st_size]
        hit = seen.get(str(path))
        if hit is None or hit[0] != stamp or len(hit) < 6:
            m = meta(path.read_text())
            hit = seen[str(path)] = [stamp, m["number"], bool(m.get("original")), m["date"],
                                     bool(m.get("issued")), m.get("posted")]
            moved = True
    if moved:
        _save_original_seen(seen)
    return seen.values()


def original_dates():
    """{number: original issue date} for every held Lewis reprint naming one."""
    return {number: day for _, number, original, day, _, _ in page_facts()
            if number and number < REPRINTS_BELOW and original}


#: Where original_dates keeps each page's (stat, number, names an original,
#: date) between processes: a solve's check reads every held page otherwise.
ORIGINAL_CACHE = Path.home() / ".cache" / "fetch_nation" / "original_dates.json"


#: What a cached fact depends on: meta()'s and page_facts()'s source and the
#: nation dates SOURCE_DATE_WRONG moves. Editing anything else in this file
#: (a solve's fix to the grid builder) must not read every held page again.
ORIGINAL_CODE = __import__("hashlib").sha256(repr((
    __import__("inspect").getsource(meta), __import__("inspect").getsource(page_facts),
    sorted((k, v[:2]) for k, v in SOURCE_DATE_WRONG.items() if k.startswith("nation-")),
)).encode()).hexdigest()[:16]


def _original_seen():
    try:
        got = json.loads(ORIGINAL_CACHE.read_text())
        pages = got["pages"] if got.get("_code") == ORIGINAL_CODE else {}
        return pages if isinstance(pages, dict) else {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def _save_original_seen(seen):
    import os
    try:
        ORIGINAL_CACHE.parent.mkdir(parents=True, exist_ok=True)
        tmp = ORIGINAL_CACHE.with_name(f"{ORIGINAL_CACHE.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"_code": ORIGINAL_CODE, "pages": seen}))
        os.replace(tmp, ORIGINAL_CACHE)
    except OSError:
        pass


def reprint_date(number, known):
    """A reprint's original issue from the nearest number naming one, or None."""
    near = sorted(known, key=lambda n: abs(n - number))
    if not near or abs(near[0] - number) > NEIGHBOUR_REACH:
        return None
    day = datetime.date.fromisoformat(known[near[0]])
    return (day + datetime.timedelta(weeks=number - near[0])).isoformat()


# A page printing its issue went online about three weeks before that issue's
# cover date (3243: posted 2012-06-05, issue June 25). Its neighbour printing
# none was dated the day it went online, so it sorted before the number below
# it: nation-3244 posted 2012-06-13 under 3243's June 25 issue. Seen
# 2026-10-13: fifteen backfill solves refused on DATE. issue_date() puts such
# a page on the issue clock instead, by the lag of the nearest number printing
# both, within ISSUE_REACH numbers (the lag holds at 18-25 days for years, and
# runs of a dozen pages print no issue: 3395-3407).
ISSUE_REACH = 30


@functools.lru_cache(maxsize=None)
def issue_lags():
    """{number: (posted, issue)} for every held page from REPRINTS_BELOW on
    printing both the day it went online and its issue."""
    return {number: (datetime.date.fromisoformat(posted), datetime.date.fromisoformat(day))
            for _, number, _, day, issued, posted in page_facts()
            if number and number >= REPRINTS_BELOW and issued and posted}


def issue_date(number, posted, lags):
    """The issue a page printing none went in, from the day it went online:
    the nearest number printing both lends its lag, and the day moves to the
    nearest of that issue's weekday (the Nation's cover date). None when no
    number within ISSUE_REACH prints both."""
    near = sorted((n for n in lags if n != number), key=lambda n: (abs(n - number), n > number))
    if not near or abs(near[0] - number) > ISSUE_REACH or not posted:
        return None
    was, issue = lags[near[0]]
    day = datetime.date.fromisoformat(posted) + (issue - was)
    shift = (issue.weekday() - day.weekday()) % 7
    day += datetime.timedelta(days=shift if shift <= 3 else shift - 7)
    return day.isoformat()


def linked_groups(lists, across, down):
    """reconstruct_grid's `groups` for the linked answers: ([(direction,
    index)], total) per leader. The leader's printed number field names its
    lights ("8,1" for "8 and 1 down"), its enumeration the total (the sum of
    its words: 28 for "5,6,3,5,1,3,5"). Each continuation is the linked light
    of that number printing no enumeration of its own ("See 8"), in either
    direction; a group whose lights cannot all be told apart is left out, so
    its lengths stay free as before."""
    lights = {"across": across, "down": down}
    groups, used = [], set()
    for direction in ("across", "down"):
        for row in lists[direction]:
            nums = [int(x) for x in re.findall(r"\d+", str(row.get("number") or ""))]
            total = clue_text.count_total(row.get("enumeration") or "")
            if len(nums) < 2 or not total:
                continue
            lead = [(direction, i) for i, lg in enumerate(lights[direction])
                    if lg[0] == nums[0] and lg[2].startswith("linked")
                    and (lg[3] or {}).get("enumeration")]
            members = lead if len(lead) == 1 else None
            for n in nums[1:]:
                if members is None:
                    break
                hit = [(d, i) for d in ("across", "down")
                       for i, lg in enumerate(lights[d])
                       if lg[0] == n and lg[2].startswith("linked")
                       and not (lg[3] or {}).get("enumeration")
                       and (d, i) not in used]
                members = members + hit if len(hit) == 1 else None
            if members and not used & set(members):
                used.update(members)
                groups.append((members, total))
    return groups


def mirror_lengths(across, down, groups):
    """Fill in the linked lights' lengths a symmetric grid fixes, in place,
    and return `groups` cut down to the lights still open. The search builds
    only symmetric grids, and in one the i-th across light (in reading order)
    is the mirror of the i-th from the end, so the two are the same length.
    A linked across light's mirror then gives its length; a group with one
    light left open gets the rest of its total, and two open across lights
    that are each other's mirror get half each when they are all that is
    left. Without this the search tried every split of each total: 3499's
    "1 and 4 across (5,8)", 3325's "1 & 30 (4,4)" and 3418's four groups ran
    out of budget at 15x15 and were refused as "no grid"."""
    lights = {"across": across, "down": down}
    n = len(across)
    length = lambda m: lights[m[0]][m[1]][1]
    changed = True
    while changed:
        changed = False
        for i, lg in enumerate(across):
            if lg[1] is None and across[n - 1 - i][1] is not None:
                lg[1], changed = across[n - 1 - i][1], True
        for members, total in groups:
            open_ = [m for m in members if length(m) is None]
            left = total - sum(length(m) for m in members if length(m) is not None)
            if len(open_) == 1 and left > 0:
                lights[open_[0][0]][open_[0][1]][1], changed = left, True
            elif (len(open_) == 2 and all(d == "across" for d, _ in open_)
                  and open_[0][1] + open_[1][1] == n - 1 and left > 0 and left % 2 == 0):
                for d, i in open_:
                    across[i][1] = left // 2
                changed = True
    out = []
    for members, total in groups:
        open_ = [m for m in members if length(m) is None]
        if len(open_) >= 2:
            out.append((open_, total - sum(length(m) for m in members if length(m) is not None)))
    return out


# The Crossword Classic pages (2008) print their puzzle's own solution in a
# hidden paragraph: "ACROSS--1 BRICABRAC; 6 TIBER; 9 ANDIRON: ... DOWN--1
# BOAST; ... 15 and 20 EAST INDIA COMPANY; ...", typed from the 1947-48 issue
# with a typo or two ("ANDIRON:", "lNWARDS", "6 DRAB" twice).
SOLUTION_BLOCK = re.compile(r"ACROSS--(.*?)DOWN--(.*?)</p>", re.S)
SOLUTION_ENTRY = re.compile(r"^(\d{1,2})((?:\s*(?:,|and|&)\s*\d{1,2})*)\s*,?\s*(?:(?:across|down)\s+)?"
                            r"([A-Za-z][A-Za-z' \-]*)$", re.I)


def solution_block(page):
    """{"across": {number: letters}, "down": {...}} from the page's solution
    paragraph, or None when it prints none. A linked answer is filed under its
    leader's number with every letter of the group, and a number the block
    prints twice is left out: a typo, so neither reading is the answer."""
    m = SOLUTION_BLOCK.search(page)
    if m is None:
        return None
    out = {}
    for direction, part in (("across", m.group(1)), ("down", m.group(2))):
        text = html.unescape(re.sub(r"<[^>]+>", " ", part))
        seen, words = {}, {}
        for item in re.split(r"\s*[;:]\s*|[.,]\s+(?=\d)|\.\s*$", re.sub(r"\s+", " ", text).strip()):
            e = SOLUTION_ENTRY.match(item.strip())
            if e is None:
                continue
            n = int(e.group(1))
            seen[n] = seen.get(n, 0) + 1
            words[n] = re.sub(r"[^A-Za-z]", "", e.group(3))
        out[direction] = {n: w for n, w in words.items() if seen[n] == 1}
    return out


def solution_disagreements(page, across, down):
    """[(light, direction, letters)]: each plain light whose printed count is
    not the length of the answer the page's solution block gives it."""
    block = solution_block(page)
    out = []
    for direction, lights in (("across", across), ("down", down)):
        for lg in lights:
            printed = (lg[3] or {}).get("enumeration") if len(lg) > 3 else None
            letters = (block or {}).get(direction, {}).get(lg[0])
            if lg[2] == "plain" and printed and letters and lg[1] != len(letters):
                out.append((lg, direction, letters))
    return out


def apply_solution_counts(pid, page, across, down):
    """Give each plain light the length its page's solution block spells,
    where a source_rows.PRINTED_COUNT_WRONG row records that the page misprints
    the count (the paper's, or its 2008 retyping). Returns the disagreements
    no row covers: a misprint still to record, or the block's own typo (it has
    them), which a person tells apart (`fetch_nation.py solutions`). Nothing
    is rewritten without a row, and the clue text is never touched."""
    unrecorded = []
    for lg, direction, letters in solution_disagreements(page, across, down):
        printed = lg[3]["enumeration"]
        row = PRINTED_COUNT_WRONG.get((pid, f"{lg[0]}-{direction}"))
        if row and row[0] == printed and sum(enumeration.counts(row[1])) == len(letters):
            lg[1] = len(letters)
        else:
            unrecorded.append((lg[0], direction, printed, letters))
    return unrecorded


def apply_recorded_counts(pid, across, down):
    """Give each plain light with a source_rows.PRINTED_COUNT_WRONG row on the
    count the page prints the length the row reads it by: a grid derived from
    the answers, or given to build(), is held to the real length, with no
    picture or solution block to measure it."""
    for direction, lights in (("across", across), ("down", down)):
        for lg in lights:
            if lg[2] == "plain" and len(lg) > 3 and lg[3]:
                fixed = printed_count_wrong(pid, f"{lg[0]}-{direction}", lg[3].get("enumeration"))
                if fixed:
                    lg[1] = sum(enumeration.counts(fixed))


def read_page(page, known=None):
    """((meta, head, across, down, groups), None) or (None, why not): the
    page's clue list as light_spec lights, before any grid search."""
    m = meta(page)
    if m["number"] and m["number"] < REPRINTS_BELOW and not m["original"]:
        m["date"] = reprint_date(m["number"], known or {})
        if m["date"] is None:
            return None, "a reprint naming no original issue, no dated neighbour"
    if m["number"] is None:
        return None, f"title {m['title']!r} prints no puzzle number"
    if m["number"] >= REPRINTS_BELOW and not m["issued"]:
        m["date"] = issue_date(m["number"], m["posted"], issue_lags()) or m["date"]
    if m["date"] is None:
        return None, "no issue date"
    pid = puzzle_id(SERIES, m["number"])
    if pid in SERVES_ANOTHERS_CLUES and pid not in CLUES_ELSEWHERE:
        return None, (f"the page serves {SERVES_ANOTHERS_CLUES[pid]}'s clues, not its own, "
                      "and no other source of this puzzle's clues is held")
    lists, head = clue_lists(page_lines(page, pid))
    if not lists or not lists["across"] or not lists["down"]:
        return None, "no ACROSS/DOWN clue list"
    across, down, notes, damage = light_spec.build_spec(lists)
    if damage:
        return None, "clue list damaged: " + "; ".join(damage)
    apply_solution_counts(puzzle_id(SERIES, m["number"]), page, across, down)
    apply_recorded_counts(pid, across, down)
    # A linked answer's count is by words, not by lights ("1 and 5 (4,3,3,4)"
    # may be 7+7 or 4+10), so its lights' lengths are left to the grid.
    for lg in across + down:
        if lg[2].startswith("linked"):
            lg[1] = None
    # ...but the group's total is printed, and which lights make it up.
    groups = mirror_lengths(across, down, linked_groups(lists, across, down))
    if any(lg[0] is None for lg in across + down):
        return None, "a light with no number"
    return (m, head, across, down, groups), None


def pairable(lengths):
    """Could these be one direction's light lengths in a 180-degree symmetric
    grid? Every light pairs with its mirror, the same length, except at most
    one that is its own mirror: the light through the centre cell, of odd
    length on these odd-sized grids. So at most one length is counted an odd
    number of times, and that length is odd."""
    odd = [n for n, k in collections.Counter(lengths).items() if k % 2]
    return not odd or (len(odd) == 1 and odd[0] % 2 == 1)


# Most assignments paired_lengths() hands search_grid one search each for.
MAX_PAIRED = 6


def paired_lengths(across, down, groups, size):
    """Every way to give the open lights (length None) lengths that keep
    both directions pairable(), as [{(direction, index): length}], or None
    when there are too many ways to list. A linked group's open lights share
    its remaining total; any other open light is 2..size. Lewis's 18 ("2
    Same definition as 14.", no count), 25 (8d + 21d = 16) and 3126 (1d +
    20d + 23d = 20) ran a 15x15 out of budget on lengths symmetry rules out:
    18's known downs hold three 5s, so 2d is a fourth; 3126's hold one 8 (an
    even centre light is impossible), so the group is 8, 6, 6 in some order."""
    lights = {"across": across, "down": down}
    open_ = [(d, i) for d in ("across", "down") for i, lg in enumerate(lights[d])
             if lg[1] is None]
    if not open_:
        return [{}]
    grouped, choices = set(), []
    for members, total in groups or ():
        members = [m for m in members if lights[m[0]][m[1]][1] is None]
        grouped.update(members)
        parts = [p for p in itertools.product(range(2, size + 1), repeat=len(members))
                 if sum(p) == total] if len(members) <= 4 else None
        if parts is None:
            return None
        choices.append([dict(zip(members, p)) for p in parts])
    for m in open_:
        if m not in grouped:
            choices.append([{m: n} for n in range(2, size + 1)])
    if math.prod(len(c) for c in choices) > 20000:
        return None
    out = []
    for combo in itertools.product(*choices):
        pick = {k: v for part in combo for k, v in part.items()}
        if all(pairable([pick.get((d, i), lg[1]) for i, lg in enumerate(lights[d])])
               for d in ("across", "down")):
            out.append(pick)
    return out


def _search_size(across, down, groups, size, words, max_nodes, uncapped=True):
    """search_grid's (grid, why) at one size, capped and then (unless
    `uncapped` is False) uncapped."""
    spec = [(lg[0], d, lg[1]) for d, lights in (("across", across), ("down", down))
            for lg in lights]
    grid, why = rg.unique_grid(spec, cols=size, rows=size, max_nodes=max_nodes or MAX_NODES,
                               groups=groups, words=words, max_black_run=MAX_BLACK_RUN)
    if uncapped and grid is None and why == "the search found no grid":
        # The cap proved only that no capped grid fits: Lewis's 1947-48
        # pages (12: a 13-block middle row, 17: nine) break it, so search
        # again without it.
        grid, why = rg.unique_grid(spec, cols=size, rows=size,
                                   max_nodes=max_nodes or MAX_NODES,
                                   groups=groups, words=words)
    return grid, why


def _search_paired(across, down, groups, size, words, max_nodes):
    """_search_size, but over each length assignment paired_lengths() allows
    when there are few: each search has every length pinned (no group left)
    and its own budget. One grid over all of them is the grid.

    Every assignment is searched capped first. When one of them fits under
    the cap, an assignment the capped search finished empty is done with: it
    is not searched again uncapped, where it can only run out of budget
    (Classic 25: 8d+21d=16 fits as 8/8 in 17s; 7/9 and 9/7 finish capped
    empty, then ran 2M nodes uncapped each and their "out of budget" held
    the 8/8 grid back). A capped search that itself runs out of budget
    still holds the grid back. Only when no assignment fits capped are the
    empty ones searched again without the cap, as _search_size does."""
    ways = paired_lengths(across, down, groups, size)
    if ways is None or len(ways) > MAX_PAIRED or ways == [{}]:
        return _search_size(across, down, groups, size, words, max_nodes)
    pins = []
    for pick in ways:
        pinned = {d: [list(lg) for lg in lights] for d, lights in (("across", across), ("down", down))}
        for (d, i), n in pick.items():
            pinned[d][i][1] = n
        pins.append(pinned)
    for uncapped in (False, True):
        grids, budget, empty = [], None, []
        for pinned in pins:
            grid, why = _search_size(pinned["across"], pinned["down"], [], size, words,
                                     max_nodes, uncapped=uncapped)
            if grid is None and "grids fit" in (why or ""):
                return None, why
            if grid is not None and grid not in grids:
                grids.append(grid)
            if grid is None and "budget" in why:
                budget = why
            if grid is None and why == "the search found no grid":
                empty.append(pinned)
            if len(grids) >= 2:
                return None, "at least 2 grids fit the clue list"
        if grids or budget is not None or not empty:
            break
        pins = empty
    if grids and budget is None:
        return grids[0], None
    return None, budget or "the search found no grid"


def search_grid(across, down, groups, words=None, max_nodes=None):
    """(grid, None) or (None, why not), `words` (one per light, None where
    unknown) written in if given. A size whose search ran out of budget is
    the reason given, even if a smaller size then finished empty."""
    longest = max((lg[1] or 0 for lights in (across, down) for lg in lights), default=0)
    grid, why, first = None, "no size tried", None
    for size in SIZES:
        if size < longest:
            continue
        grid, why = _search_paired(across, down, groups, size, words, max_nodes)
        if grid is not None or "grids fit" in (why or ""):
            return grid, why
        if first is None or "budget" in why and "budget" not in first:
            first = why
    return None, first or why


def clues_record(page, url, known=None):
    """The clues_only/ record (tools/clues_only.py) for a page whose clue list
    reads but whose grid did not rebuild, or None: only the clues are
    mandatory, so the backfill's answers derive the grid (promote())."""
    read, _ = read_page(page, known)
    if read is None:
        return None
    m, _, across, down, _ = read
    import clues_only
    clues, problems = clues_only.lights_from_spec(across, down)
    if problems:
        return None
    n = m["number"]
    return {"id": puzzle_id(SERIES, n), "number": n, "series": SERIES,
            "name": f"The Nation cryptic crossword No {n}", "setter": m["setter"],
            "date": m["date"], "dimensions": {"cols": SIZES[0], "rows": SIZES[0]},
            "source": {"url": url, "acquiredBy": TOOL,
                       "acquiredOn": datetime.date.today().isoformat()},
            "clues": clues}


def promote(record, answers):
    """clues_only.BUILDERS' entry for this filer: (puzzle, problems) from the
    grid the backfill's answers cross in, built from the held page exactly as
    a page whose grid rebuilt at filing time."""
    import clues_only
    grid, first = None, None
    for size in SIZES:
        grid, why = clues_only.derive_grid(
            {**record, "dimensions": {"cols": size, "rows": size}}, answers,
            max_black_run=MAX_BLACK_RUN)
        if grid is not None:
            break
        # As search_grid: a size that ran out of budget is the reason, even
        # when a smaller size then finished empty.
        if first is None or "budget" in why and "budget" not in first:
            first = why
    if grid is None:
        return None, [f"no single grid holds these answers: {first}"]
    url = record["source"]["url"]
    path = page_path(url)
    if not path.is_file():
        return None, [f"the page {path} is no longer held"]
    puzzle, why = build(path.read_text(), url, original_dates(), grid=grid)
    return (puzzle, []) if puzzle else (None, [why])


def build(page, url, known=None, grid=None, origin="reconstructed"):
    """(puzzle, None) or (None, why not). `grid`, when given, is used instead
    of searching for one (promote()); without it the page's own grid picture
    (tools/nation_images.py) is tried before the search."""
    read, why = read_page(page, known)
    if read is None:
        return None, why
    m, head, across, down, groups = read
    pid = puzzle_id(SERIES, m["number"])
    if pid in BARRED_GRIDS:
        return build_barred(pid, m, head, across, down, BARRED_GRIDS[pid], url)
    if grid is None:
        import nation_images
        # The picture outranks the printed counts (nation_images.misprints):
        # each count it overrules must be a source_rows.PRINTED_COUNT_WRONG
        # row, so the misprint is recorded and puzzle_integrity holds the
        # file to it; the light then takes the picture's length.
        misprinted = []
        grid, _ = nation_images.printed_grid(page, across, down, groups, misprinted,
                                             counts_are_answers=pid in COUNTS_ARE_ANSWERS)
        if grid is not None and pid in COUNTS_ARE_ANSWERS:
            import reconstruct_grid
            cells = {(n, d): length for n, d, length in reconstruct_grid.lights_from_grid(grid)}
            for d, ls in (("across", across), ("down", down)):
                for lg in ls:
                    lg[1] = cells[(lg[0], d)]
        origin = "published" if grid is not None else origin
        lights = {(lg[0], d): lg for d, ls in (("across", across), ("down", down)) for lg in ls}
        for n, d, _printed, cells in misprinted:
            lg = lights[(n, d)]
            fmt = (lg[3] or {}).get("enumeration") if len(lg) > 3 else None
            row = PRINTED_COUNT_WRONG.get((pid, f"{n}-{d}"))
            if not row or row[0] != fmt or sum(enumeration.counts(row[1])) != cells:
                return None, (f"the grid picture gives {n}-{d} {cells} cells where the page "
                              f"prints ({fmt}): add source_rows.PRINTED_COUNT_WRONG"
                              f"[({pid!r}, '{n}-{d}')] = ({fmt!r}, <count of {cells}>, why)")
            lg[1] = cells
        # A linked light prints no length of its own: read_page filled it from
        # the mirror light a symmetric grid would give, which an asymmetric
        # picture overrules (3529's 10-across); the picture's length stands,
        # and the group's count is held when the answer's words are laid out.
        if grid is not None:
            import reconstruct_grid
            got = {(n, d): length for n, d, length in reconstruct_grid.lights_from_grid(grid)}
            for d, ls in (("across", across), ("down", down)):
                for lg in ls:
                    if lg[2].startswith("linked") and got.get((lg[0], d)) not in (None, lg[1]):
                        lg[1] = None
    if grid is None and not misprinted:
        # A barred picture reads no blocks (the pixel reader sees all white):
        # its ruled bars are read, and held to the clue list's numbering.
        import nation_images
        got, _ = nation_images.printed_bars(page, across, down, pid in COUNTS_ARE_ANSWERS)
        if got is not None:
            return build_barred(pid, m, head, across, down, got, url)
    if grid is None:
        grid, why = search_grid(across, down, groups)
    if grid is None:
        return None, f"grid did not rebuild: {why}"
    entries, problems = entries_from_grid(grid, across, down)
    if problems:
        return None, "; ".join(problems)
    for e in entries:
        e["clue"] = (e["clue"] or "").strip()
    # A leader's clue can be "See 12" (3466's "8, 14A and 26 See 12 (2,8,...)":
    # its clue is the one printed at 12): it prints the group's count, so it
    # leads, and resolve_groups (normalise_record's too) must not follow it to
    # 12 as a continuation.
    # Only a printed linked field leads: 1614's "6 See 15 (6)" is a
    # continuation with a stray count, and masked as a leader it left the
    # 15-down group two lights short.
    lists, _ = clue_lists(page_lines(page, pid))
    fields = {(int(r["number"].split(",")[0]), d) for d in ("across", "down")
              for r in lists[d] if "," in str(r["number"]) and r["enumeration"]}
    leaders = {f"{lg[0]}-{d}" for d, lights in (("across", across), ("down", down))
               for lg in lights if lg[2].startswith("linked") and (lg[3] or {}).get("enumeration")
               and (lg[0], d) in fields}
    masked = {entry_id(e): e["clue"] for e in entries
              if entry_id(e) in leaders and is_pointer(e.get("clue"))}
    for e in entries:
        if entry_id(e) in masked:
            e["clue"] = "(leads a linked answer)"
    # A leader count the paper printed wrong (PRINTED_COUNT_WRONG) is read by
    # its intended count while the groups are put in leader form, then put
    # back as printed: 3189's "Make a mistake..." prints (7) over ERR + AND.
    misprints = {}
    for e in entries:
        fixed = e.get("enumeration") and printed_count_wrong(pid, entry_id(e), e["enumeration"])
        if fixed:
            misprints[entry_id(e)] = e["enumeration"]
            e["enumeration"] = fixed
    normalise_record({"puzzle": {"entries": entries}, "fill": {}})
    for e in entries:
        if entry_id(e) in misprints:
            e["enumeration"] = misprints[entry_id(e)]
    groups = resolve_groups(entries)
    for e in entries:
        if entry_id(e) in masked:
            e["clue"] = masked[entry_id(e)]
    by_id = {entry_id(e): e for e in entries}
    seps = {}
    for e in entries:
        if not e.get("enumeration"):
            continue
        ids = groups.get(entry_id(e), [entry_id(e)])
        if ids[0] != entry_id(e):
            return None, f"{entry_id(e)} carries an enumeration but is a continuation"
        if pid in COUNTS_ARE_ANSWERS and sum(enumeration.counts(e["enumeration"])) != sum(
                by_id[g]["length"] for g in ids):
            continue
        try:
            fmt = printed_count_wrong(pid, entry_id(e), e["enumeration"]) or e["enumeration"]
            seps.update(separators(ids, by_id, fmt))
        except SystemExit as err:
            return None, str(err)
    out = worded_entries(entries, seps, groups)
    n = m["number"]
    puzzle = {
        "id": puzzle_id(SERIES, n),
        "number": n,
        "series": SERIES,
        "name": f"The Nation cryptic crossword No {n}",
        "setter": m["setter"],
        "date": m["date"],
        "preamble": preamble_for(pid, head),
        "dimensions": {"cols": len(grid[0]), "rows": len(grid)},
        "source": {"publisher": "The Nation", "url": url, "retrievedFrom": "publisher",
                   "acquiredBy": TOOL, "acquiredOn": datetime.date.today().isoformat(),
                   "gridOrigin": origin},
        "entries": out,
    }
    if not puzzle["preamble"]:
        del puzzle["preamble"]
    return puzzle, None


def _build_one(path):
    """(number, puzzle, why not, clues-only record) for one held page; run in
    a worker. Nothing a page raises leaves here: a SystemExit (a tool's
    refusal) would end the pool worker and lose its task, so imap_unordered
    waits for it forever and the whole run hangs."""
    number = None
    try:
        urls = _build_one.urls
        page = path.read_text()
        url = urls.get(path.name) or f"{SITE}/article/archive/{path.stem}/"
        number = meta(page)["number"]
        puzzle, reason = build(page, url, _build_one.known)
        held = None
        if puzzle is None and str(reason).startswith("grid did not rebuild"):
            held = clues_record(page, url, _build_one.known)
    except (Exception, SystemExit) as e:  # one bad page never stops the rest
        puzzle, reason, held = None, f"{type(e).__name__}: {e}", None
    return number or path.stem, puzzle, reason, held


def file_all(numbers=None, workers=None):
    """File every held page not yet in puzzles/ (or just `numbers`). A page
    whose grid does not rebuild is held in clues_only/ for the backfill."""
    import multiprocessing
    import os
    import clues_only
    import puzzle_paths
    workers = workers or int(os.environ.get("NATION_WORKERS", "4"))
    _build_one.urls = {page_path(u).name: u for u in json.loads(URLS.read_text())}
    _build_one.known = original_dates()
    paths = sorted(PAGES.glob("*.html"))
    # "puzzle-no-1588-0", "puzzle-no-3161-2": a later copy of a page held plain.
    # But 1588's plain copy prints no grid picture and its "-0" copy does:
    # keep the copy with the picture, which settles a grid the search cannot.
    import nation_images
    names = {p.name for p in paths}
    pictured = lambda name: nation_images.image_url((PAGES / name).read_text(), "grid") is not None
    drop = set()
    for p in paths:
        if re.search(r"-\d+-\d\.html$", p.name):
            plain = re.sub(r"-\d\.html$", ".html", p.name)
            if plain in names:
                drop.add(plain if pictured(p.name) and not pictured(plain) else p.name)
    paths = [p for p in paths if p.name not in drop]
    if numbers:
        paths = [p for p in paths if meta(p.read_text())["number"] in numbers]
    else:
        paths = [p for p in paths if not (meta(p.read_text())["number"] and puzzle_paths.find(
            puzzle_id(SERIES, meta(p.read_text())["number"])))]
    filed, held, why, seen = 0, 0, {}, set()
    with multiprocessing.Pool(workers) as pool:
        for number, puzzle, reason, record in pool.imap_unordered(_build_one, paths):
            if puzzle is None:
                why.setdefault(re.sub(r"\d+", "N", reason)[:90], []).append(number)
                if record is not None and record["id"] not in seen:
                    seen.add(record["id"])
                    try:
                        clues_only.write(record)
                        held += 1
                    except Exception as e:
                        key = f"clues-only refused: {type(e).__name__}: {str(e)[:70]}"
                        why.setdefault(re.sub(r"\d+", "N", key), []).append(number)
                continue
            if puzzle["id"] in seen:  # a page printed twice ("puzzle-no-1588-0")
                continue
            seen.add(puzzle["id"])
            try:
                write_puzzle_file(puzzle_path(SERIES, number), puzzle, generator=TOOL)
                filed += 1
            except Exception as e:
                key = f"write refused: {type(e).__name__}: {str(e)[:70]}"
                why.setdefault(re.sub(r"\d+", "N", key), []).append(number)
    print(f"filed {filed} of {len(paths)} pages; {held} held clues-only")
    for key, ids in sorted(why.items(), key=lambda kv: -len(kv[1])):
        print(f"  {len(ids):4d}  {key}  e.g. {sorted(map(str, ids))[:6]}")


def page_dates():
    """{number: issue date} for every held page, as read_page dates it."""
    out = {}
    for path in sorted(PAGES.glob("*.html")):
        if re.search(r"-\d+-\d\.html$", path.name):
            continue
        read, _ = read_page(path.read_text(), page_dates.known)
        if read is not None:
            out.setdefault(read[0]["number"], read[0]["date"])
    return out


def redate(only=None):
    """Move every held Nation puzzle and clues-only record onto the date its
    page gives now (issue_date()), highest number first so each move lands
    under a neighbour already moved. Idempotent: a record already on its
    page's date is not written. Prints one id per line written."""
    import clues_only
    import puzzle_paths
    from puzzle_io import read_puzzle_file
    page_dates.known = original_dates()
    dates = page_dates()
    for n in sorted(only or dates, reverse=True):
        day, pid = dates.get(n), puzzle_id(SERIES, n)
        if day is None:
            continue
        held = puzzle_paths.find(pid)
        if held:
            puzzle = read_puzzle_file(held)
            if puzzle.get("date") != day:
                write_puzzle_file(puzzle_path(SERIES, n), {**puzzle, "date": day})
                print(pid, flush=True)
            continue
        record = clues_only.read(pid)
        if record and record.get("date") != day:
            clues_only.write({**record, "date": day})
            print(pid, flush=True)


def main(argv):
    if argv[:1] == ["urls"]:
        list_urls()
    elif argv[:1] == ["download"]:
        download()
    elif argv[:1] == ["redate"]:
        redate({int(a) for a in argv[1:]} or None)
    elif argv[:1] == ["file"]:
        file_all({int(a) for a in argv[1:]} or None)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
