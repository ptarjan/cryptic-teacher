#!/usr/bin/env python3
"""Gale's PDF download link for the crossword of each row tools/gale_fetch.py
wants (the Times', the other papers', the Listener's).

A row is a puzzle's issue, or (lookup_report) the Listener's "Report on
Crossword No. N" with its answers, searched in the issues one to
REPORT_WEEKS weeks after the puzzle's. A row's lookup is the Alberta
Research Portal's session (geo-IP, no login), Gale's month of issues
(issuesForMonth, once per month), then that date's issue
(navigateToIssue), whose table of contents names the crossword's document
id, page and page-image record ids. CACHE keeps each answer, a miss too,
so no date is asked twice; one from an older MATCHER is asked once more
when stale.

The link is Gale's own Download target, BulkPDF as a GET (download_url),
fetched in a portal session; it returns the crossword's page with a
citation page naming its document.

    python3 tools/gale_docs.py TTDA 1988-01-12   # look up one date, print its link
"""
import datetime
import json
import os
import contextlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import gale_log
from gale_citation import bare_puzzle
from gale_http import Chrome, click_headers, verifies

CACHE = Path.home() / ".cache/gale_inbox/docs.json"
PACE = 2.0
#: Per product, bumped when crossword() or report() would pick differently,
#: or the fetcher would judge a page's grid differently (gale_inbox.has_lattice):
#: entries cached by an older one are looked up again (stale), and an
#: edition an older one fetched with no grid found is fetched again
#: (gale_fetch.have_docs). A bump in FOUND_MATCHER's products is for misses only.
MATCHER = {"TTDA": 8, "LSNR": 2, "TGRH": 10, "FTHA": 5, "INDA": 3, "STHA": 5, "TLSH": 3}
#: Where a bump only adds finds (TGRH 10: bare-number titles), the oldest
#: matcher whose finds stand: they are neither looked up nor fetched again.
#: TLSH 3: the pages the contents index under the paper's own name, read by their text.
FOUND_MATCHER = {"TGRH": 9, "TLSH": 2}
REPORT_WEEKS = 5
PORTAL = "https://abresearchportal.ca"
GALE = "https://go.gale.com/ps"
#: The viewer's page images. At this scale gale_inbox.has_lattice was right on all of 24 FT and Independent pages
#: (8 crossword pages, 16 others); at 0.15 it missed every grid (2026-12-26).
IMAGES = "https://luna.gale.com/imgsrv/FastFetch/UBER2"
PREVIEW_SCALE = 0.3
PREVIEW_PACE = 4.0
#: product: (the portal's db code, the citation's paper, the archive's name)
PRODUCTS = {"TTDA": ("ttda", "Times", "The Times Digital Archive"),
            "LSNR": ("lsnr", "The Listener", "The Listener Historical Archive"),
            "TGRH": ("tgrh", "Daily Telegraph", "The Telegraph Historical Archive"),
            "FTHA": ("ftha", "Financial Times", "Financial Times Historical Archive"),
            "INDA": ("inda", "Independent", "The Independent Digital Archive"),
            "STHA": ("stha", "Sunday Times", "The Sunday Times Historical Archive"),
            "TLSH": ("tlsh", "Times Literary Supplement", "The Times Literary Supplement Historical Archive")}
#: The citation's paper on a Sunday, for the archives holding a Sunday paper
#: (gale_inbox.SUNDAYS) beside the daily.
SUNDAY_PAPER = {"TGRH": "Sunday Telegraph", "INDA": "Independent on Sunday"}
MONTHS = ["Jan.", "Feb.", "Mar.", "Apr.", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec."]
DVI = re.compile(r"var dviResponse = (\{.*?\});\s*\n")


class Gale:
    """One portal session per product, asked one thing at a time. `wire`: held for each request, not for the wait
    before it, by a caller with other requests to the archive (gale_fetch.run)."""

    def __init__(self, pace=PACE, wire=None):
        self.wire = wire or contextlib.nullcontext()
        self.pace, self.last, self.openers, self.pages, self.months = pace, 0.0, {}, {}, {}
        self.fixed, self.dvis, self.misdated, self.opened = {}, {}, [], 0
        self.glanced = {}  # (product, page record): whether its preview shows a grid (glance)

    def get(self, prod, url, xhr=False):
        """`url`'s body, browsed as Chrome does (tools/gale_http.py): the
        portal's collections page, its link to the product (landing on
        Gale's search page), then each request with that page as Referer."""
        if prod not in self.openers:
            self.openers[prod] = Chrome()
            self.pages[prod] = None
            self.pages[prod] = self.fetch(prod, f"{PORTAL}/collections")[1]
            self.pages[prod] = self.fetch(prod, f"{PORTAL}/actions/auth.php?db={PRODUCTS[prod][0]}")[1]
        return self.fetch(prod, url, None, xhr)[0]

    def fetch(self, prod, url, wait=None, xhr=False):
        """(decoded body, final url) of `url`, paced."""
        time.sleep(max(0.0, self.last + self.pace - time.time()))
        wait = wait or 90
        try:
            with self.wire:
                status, body, final = self.openers[prod](url, click_headers(self.pages[prod], url, xhr),
                                                         verifies(url, PORTAL), wait)
            if status >= 400:
                raise urllib.error.HTTPError(final, status, f"HTTP {status}", None, None)
            return body.decode("utf-8", "replace"), final
        finally:
            self.last = time.time()

    def preview(self, prod, record):
        """The viewer's small image (JPEG bytes, PREVIEW_SCALE) of page record `record`, paced like any request."""
        url = f"{IMAGES}/{record}?scale={PREVIEW_SCALE}&format=jpeg"
        if prod not in self.openers:
            raise ValueError(f"no {prod} session to preview a page in")
        time.sleep(max(0.0, self.last + PREVIEW_PACE - time.time()))
        try:
            with self.wire:
                status, body, final = self.openers[prod](url, click_headers(self.pages[prod], url),
                                                         verifies(url, PORTAL), 90)
            if status >= 400:
                raise urllib.error.HTTPError(final, status, f"HTTP {status}", None, None)
            return body
        finally:
            self.last = time.time()

    def issues(self, prod, day):
        """Gale's issues of `day`: [{mcode, date, issueNumber, volume}], by the
        date their page images name, not the calendar's: Gale's calendar
        sometimes lists an issue under another issue's date (TTDA 1935-05).
        An issue whose number breaks the run of its month's neighbours
        (misdated_suspects) is opened to read its images' date, and so is any
        issue returned for `day`; one found under another date is moved to its
        true date (kept in `misdated`), with "listed" the date to ask Gale for
        it by. One whose true date is in another month is dropped here."""
        fixed = self.month(prod, day)
        for i in list(fixed.get(f"1{day:%Y%m%d}", [])):
            self.verify(prod, fixed, f"1{day:%Y%m%d}", i)
        return fixed.get(f"1{day:%Y%m%d}", [])

    def month(self, prod, day):
        """{"1YYYYMMDD": [issues]} of `day`'s month with the suspects opened
        and moved (see issues): one request, and one more per suspect."""
        key = (prod, day.year, day.month)
        if key not in self.months:
            # A month the archive holds no issue of comes back empty or as
            # blank lines, not {}; any other non-JSON body (a login page) raises.
            self.months[key] = json.loads(self.get(
                prod, f"{GALE}/browseByDate/issuesForMonth?monthYear=1{day:%Y%m}&prodId={prod}&u=alberta_portal",
                xhr=True).strip() or "{}")
            fixed = {d: list(v) for d, v in self.months[key].items()}
            for d, i in misdated_suspects(fixed):
                self.verify(prod, fixed, d, i)
            self.fixed[key] = fixed
        return self.fixed[key]

    def verify(self, prod, fixed, d, i):
        """Open issue `i` listed under `d` and move it in `fixed` to the date
        its page images name, when that is another."""
        if i.get("checked"):
            return
        true = true_day(self.issue(prod, i))
        self.opened += 1
        i["checked"] = True
        if true is None or f"1{true:%Y%m%d}" == d:
            return
        fixed[d].remove(i)
        t = f"1{true:%Y%m%d}"
        moved = {**i, "date": t, "listed": i.get("listed", d)}
        dvi = self.issue(prod, i)
        docs = {str(a["docId"]) for a in articles(dvi["originalDocument"].get("articleTableOfContents"))}
        docs |= {str(p["docId"]) for p in dvi.get("pageDocuments") or () if p.get("docId")}
        self.misdated.append({"prod": prod, "listed": d[1:], "true": t[1:], "issueNumber": i["issueNumber"],
                              "mcode": i["mcode"], "docs": sorted(docs)})
        if t[:7] == d[:7] and not any(o["issueNumber"] == i["issueNumber"] for o in fixed.get(t, [])):
            fixed.setdefault(t, []).append(moved)

    def issue(self, prod, i):
        """The issue's viewer data: its contents and page records."""
        key = (prod, i["mcode"], i.get("listed", i["date"]), i["issueNumber"])
        if key not in self.dvis:
            q = urllib.parse.urlencode({"u": "alberta_portal", "p": prod, "mCode": i["mcode"],
                                        "issueDate": i.get("listed", i["date"]), "issueNumber": i["issueNumber"],
                                        "volume": i["volume"], "loadFormat": "page"})
            m = DVI.search(self.get(prod, f"{GALE}/navigateToIssue?{q}"))
            if not m:
                raise ValueError(f"Gale's issue page for {i['date']} has no viewer data (session refused?)")
            if len(self.dvis) >= DVI_KEPT:  # a viewer page is 250 KB: keep the recent few
                self.dvis.pop(next(iter(self.dvis)))
            self.dvis[key] = json.loads(m.group(1))
        return self.dvis[key]


#: A page image's name: "0FFO-1935-MAY25-005" (the Times), "TGRH-1985-0312-0001"
#: (the others; the FT's are "FTDA-..."): the issue's date in it.
IMAGE_DAY = re.compile(r"-(\d{4})-(?:([A-Z]{3})(\d\d)|(\d\d)(\d\d))-\d+$")


def image_day(name):
    """The date a page image name `name` carries, or None."""
    m = IMAGE_DAY.search(name or "")
    if not m:
        return None
    try:
        if m.group(2):
            return datetime.date(int(m.group(1)), MONTHS_SHORT.index(m.group(2)) + 1, int(m.group(3)))
        return datetime.date(int(m.group(1)), int(m.group(4)), int(m.group(5)))
    except ValueError:
        return None


MONTHS_SHORT = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
#: Issues' viewer data kept (issue): a row asks for its own day's and a few weeks' either side.
DVI_KEPT = 12


def true_day(dvi):
    """The date most of issue `dvi`'s page images name, or None when none
    names one."""
    days = [image_day(p.get("sourceRecordId")) for p in dvi.get("pageDocuments") or ()]
    days = [d for d in days if d]
    return max(set(days), key=days.count) if days else None


def misdated_suspects(month):
    """The (listed date, issue) pairs of `month` ({"1YYYYMMDD": [issues]}) whose
    issueNumber is not between its neighbours' in date order: Gale's calendar
    lists an issue under another's date, and its number then breaks the run.
    A neighbour of a misdated one is flagged too; opening it clears it."""
    runs = {}  # a paper's Sunday edition has its own run of numbers (its own mcode)
    for d in sorted(month):
        for i in month[d]:
            try:
                runs.setdefault(i["mcode"], []).append((d, i, int(re.sub(r"\D", "", str(i["issueNumber"])))))
            except ValueError:
                pass
    out = []
    for items in runs.values():
        for k, (d, i, n) in enumerate(items):
            before = items[k - 1][2] if k else None
            after = items[k + 1][2] if k + 1 < len(items) else None
            if (before is not None and before >= n) or (after is not None and n >= after):
                out.append((d, i))
    return out


def articles(toc):
    for a in toc or ():
        if a.get("docId"):
            yield a
        yield from articles(a.get("subArticleDocuments"))


def crossword(prod, titles, number=None, sunday=False, day=None):
    """The index into `titles` of the day's crossword, or None: the first
    of crosswords()."""
    cands = crosswords(prod, titles, number, sunday, day)
    return cands[0] if cands else None


def crosswords(prod, titles, number=None, sunday=False, day=None):
    """The indexes into `titles` that may be the day's crossword, likeliest
    first: titles naming a crossword, not the Concise or a solution or
    winners' list; the one naming `number` first. `sunday`: the Sunday
    Telegraph's or Independent on Sunday's issue, where only a numbered
    puzzle counts (SUNDAY_NUMBERED), not the book ads, features and winners
    notices. The fetcher tries the rest in turn when the first's page holds
    no grid. `day`: the issue's date, without which a bare "No. N" title is
    no candidate (bare_puzzle)."""
    # The 2000s also print the Saturday Jumbo and Times Two's quick crossword;
    # the Sunday papers their Mephisto, French, general knowledge and
    # two-into-one puzzles.
    # The Times' index on page 2 lists "Crossword 95 Today's Weather" (the
    # page it is on), and its news reports the championship.
    bad = re.compile(r"concis[a-z]|solution|winners|report on|quick|jumbo|jigsaw|times ?(two|2)\b|\bt2\b|mephisto|french"
                     r"|general knowledge|champion\b|\bcontest|today's weather|miscellany"
                     + ("" if prod in ("TGRH", "TTDA") else r"|two-into-one")
                     + ("" if prod == "LSNR" else r"|listener")
                     + (r"|\btimes?\W+today\b" if prod == "TTDA" else "")
                     + (r"|^\W*[cg]ross-? ?w[oa]rd \d{1,3}\W*$" if prod == "TTDA" else ""), re.IGNORECASE)
    # Gale's OCR'd titles: "Grossword", "Crossward", "Cross-number" too; the
    # Telegraph's to 1990 or so are its clue heading, "No. 12,212 across".
    kind = re.compile(f"{KIND.pattern}|{ACROSS.pattern}|{SUNDAY_PUZZLE.pattern}|{TELEGRAPH_CW}|{PRIZE_COMPETITION.pattern}",
                      re.IGNORECASE) if prod == "TGRH" else \
        TIMES_KIND if prod == "TTDA" else TLS_KIND if prod == "TLSH" else KIND
    bare = {i for i, t in enumerate(titles) if prod == "TGRH" and bare_puzzle(t, day)}
    cands = [i for i, t in enumerate(titles) if (i in bare or kind.search(t) or prod == "STHA" and STHA_WORD.search(t)
                                                  or prod == "FTHA" and ft_ocr_title(t)) and not bad.search(t)]
    # The Telegraph's solution pages come after any puzzle title, the day's only candidates otherwise.
    solutions = [i for i, t in enumerate(titles) if prod in SOLUTION_PRODUCTS and not (sunday and prod in SUNDAY_PAPER) and TELEGRAPH_SOLUTION.search(t)]
    if sunday and prod in SUNDAY_PAPER:
        cands = [i for i in cands if sunday_numbered(prod, titles[i])]
    # A children's puzzle never outranks the paper's main one (the 1930 Telegraph
    # lists "Children's Crossword Puzzle" before "Today's Crossword Puzzle. No. 1,619"):
    # this is the first sort, so every later sort ranks within it.
    cands.sort(key=lambda i: bool(CHILDREN.search(titles[i])))
    if prod == "TLSH":
        # The TLS's last solution is indexed under its puzzle's own title
        # ("TLS Crossword 603" beside "TLS Crossword 604"): the newest first.
        cands.sort(key=lambda i: -max(map(int, re.findall(r"\d+", titles[i].replace(",", ""))), default=0))
    if prod == "TTDA":
        cands.sort(key=lambda i: not TIMES_CRYPTIC.search(titles[i]))
    if prod == "STHA":
        # The cryptic is titled with its number ("The Sunday Times Crossword No. 1,882"), else
        # the paper's name ("The Sunday Times Cross Word", OCR's "The Sunday Times Word"),
        # else plain "Crossword" (a news digest's line can be titled so too); "Crosswords",
        # "Picture Crossword", "Crossword Range" ads and features come last.
        cands.sort(key=lambda i: next((k for k, p in enumerate(STHA_RANKS) if p.search(titles[i])), len(STHA_RANKS)))
    if prod == "INDA":
        # The daily puzzle's own title ("The Independent Crossword", "The Saturday Crossword") before the
        # features, offers and magazine puzzles the contents may list first ("Crossword Puzzlers out for
        # a Duck: Don Manley Explains Himself" on the Saturday games page, "Crossword 152" in the magazine).
        cands = [i for i in cands if not INDA_MAGAZINE.search(titles[i])]
        cands.sort(key=lambda i: 2 if INDA_WEEKEND.search(titles[i]) else 0 if INDA_DAILY.search(titles[i])
                   else 1 if INDA_PLAIN.search(titles[i]) else 3)
    if prod == "INDA":  # the Sunday's puzzle is "Beelzebub Crossword No 954", beside "The Prize Crossword"
        cands.sort(key=lambda i: not re.search(r"beelzebub", titles[i], re.IGNORECASE))
    if prod == "TGRH":
        # A numbered title before the bare one: 1930-02-24 lists "Crossword Puzzle" before "Today's Crossword
        # Puzzle No. 1,375".
        cands.sort(key=lambda i: 0 if TELEGRAPH_DAILY.search(titles[i]) else 1 if TELEGRAPH_PLAIN.search(titles[i]) else 2)
        # "Crossword No 12,345" (any digits) is the puzzle itself: before the rest
        cands.sort(key=lambda i: not re.search(r"^\W*[cg]ross-? ?w[oa]rd\W*no\.?\W*\d", titles[i], re.IGNORECASE))
        # The 1970s-80s puzzle is indexed under its clue heading ("No. 18,147 across") or, on a
        # Saturday, "Prize Competition-No. 17,831": the puzzle itself, before any feature that
        # names crosswords ("Big Book of Crosswords", "Crossword nostalgia") or a plain "Crossword".
        cands.sort(key=lambda i: not (i in bare or ACROSS.search(titles[i]) or PRIZE_COMPETITION.search(titles[i])))
    if prod == "TGRH":  # the Sunday Telegraph: "Prize Puzzle No. 1976" (1990s), "Two-in-One Crossword" before
        cands.sort(key=lambda i: not SUNDAY_PUZZLE.search(titles[i]))
        cands.sort(key=lambda i: bool(TELEGRAPH_ABOUT.search(titles[i])))  # an anniversary feature after any puzzle
    if prod == "FTHA":
        # The puzzle itself is titled "Crossword" or "Crossword / N"; promos
        # ("Tomorrow: Out 10,000th Crossword") and "Ft Money Crossword" come after.
        cands = [i for i in cands if not re.search(r"money|tomorrow", titles[i], re.IGNORECASE)] or cands
        cands.sort(key=lambda i: not ft_ocr_title(titles[i]))
        cands.sort(key=lambda i: not FT_DAILY.search(titles[i]))
    if number is not None:
        cands.sort(key=lambda i: not named(number).search(titles[i]))
    return cands + [i for i in solutions if i not in cands]


#: A children's puzzle ("Children's Crossword Puzzle"), never the main crossword.
CHILDREN = re.compile(r"\bchild", re.IGNORECASE)


#: "Crossword" as Gale's OCR spells it in a Telegraph title (1987's "Prize Crosswod").
TELEGRAPH_CW = r"[cg]ross?-? ?w[oa]r?d"
#: A feature about crosswords whose number is not a puzzle's: "5,000 Crosswords" (1941-11, nine days running),
#: "3,001st Crossword", "19,000th Crossword Competition", and 1961's "1942 Crossword".
TELEGRAPH_ABOUT = re.compile(rf"\d(?:st|nd|rd|th)\W+{TELEGRAPH_CW}|\d[\d,]*\W+{TELEGRAPH_CW}s\b"
                             rf"|^\W*19\d\d\W+{TELEGRAPH_CW}\W*$", re.IGNORECASE)
#: The Saturday puzzle of the 1970s-80s, indexed "Prize Competition-No. 17,831" or
#: "Summer Special Prize Competition-No. 16,938", without the word crossword.
PRIZE_COMPETITION = re.compile(r"prize\s+competition\W*no\.?\W*\d", re.IGNORECASE)


#: The Telegraph's daily puzzle as Gale titles it: "Crossword / 21,053",
#: "Crossword 19,222" or "Prize Crossword", ranked above articles about the paper's competition
#: ("How to Crack the Cryptic Crossword and Win £5,000", "Crossword
#: Competition / 14", "... Answers").
TELEGRAPH_DAILY = re.compile(rf"^\W*(?:[cg]ross-? ?w[oa]rd\W*(?:/|no\.?)?\W*\d[\d,]{{2,}}|prize\s+{TELEGRAPH_CW}"
                             rf"|today's\s+{TELEGRAPH_CW}(?:\s+puzzle)?\W*no\.?\W*\d)",
                             re.IGNORECASE)


#: The Sunday Telegraph's cryptic as Gale titles it: "Prize Puzzle No. 1976"
#: (1990s; its "General Knowledge Prize Crossword" is not it), "Sunday
#: Telegraph Two-in-One Crossword" / "Two-into-One" (to 1990), "Crossword
#: Competition No 1512".
SUNDAY_PUZZLE = re.compile(r"prize\s+puzzle\W*no\b\W*\d|two-in(?:to)?-one\s+cross", re.IGNORECASE)


#: A Sunday paper's puzzle as Gale titles it, always with its number or the
#: Two-in-One name: "Crossword No 954", "Beelzebub Crossword No 954",
#: "Prize Puzzle No. 2022", "Prize Crossword Competition No 1512". Not the
#: "Millennium Crossword Book" ads, features ("Crossword fun for all the
#: family"), holiday specials with no number or winners notices.
SUNDAY_NUMBERED = re.compile(r"[cg]ross-? ?w[oa]rd\W*(?:competition\W*)?no\b\.?\W*\d|prize\s+puzzle\W*no\b\W*\d"
                             r"|beelzebub\b.*\bno\b\.?\W*\d|competition\W*no\b\.?\W*\d", re.IGNORECASE)
#: The Independent on Sunday's cryptic goes unnumbered in some years (1999
#: "Beelzebub prize crossword", 2014-16 "Beelzebub Crossword" and, alone in
#: 2011, "The Prize Crossword"); the Beelzebub name or that exact title is no ad.
INDA_CRYPTIC = re.compile(r"^\W*(?:beelzebub\b.*cross|the prize cross-? ?w[oa]rd\W*$)", re.IGNORECASE)
#: The Independent's daily cryptic as Gale titles it: "The Independent Crossword" (1986-98), "The Monday
#: Crossword" to "The Saturday (Prize) Crossword" (OCR's "Wedenesday", "Tuseday", "Thur'sday" too), "Weekend
#: Crossword", "(Prize) Cryptic crossword #N" (OCR's "Crytic"); not a feature or offer naming it ("How to Solve
#: the Independent Crossword", "Crossword Guide Offer", "The Independent Crossword Guide", "Cryptic confessions
#: of a crossword addict").
INDA_DAILY = re.compile(r"^\W*(?:the\W+)?(?:independent|(?:mon|tu\w*|we\w*|th[\w']*|fri|sat\w*)day(?:\W+prize)?|weekend"
                        r"|(?:prize\W+)?cr[a-z]*tic)\W+cross-? ?w[oa]rd\b(?!\W+(?:guid|offer|book|competition))", re.IGNORECASE)


#: The Saturday magazine's barred puzzle of 2003-05, "Weekend Crossword No 421" or "#434": numbered under 1000, so
#: never the daily cryptic (in the thousands) nor the Beelzebub. A bare "Weekend Crossword" may be either: a
#: candidate below a plain "Crossword", taken only when nothing else is found (own_title).
INDA_MAGAZINE = re.compile(r"^\W*(?:the\W+)?weekend\W+cross-? ?w[oa]rd\W*(?:no\b\.?\W*|#\W*)?\d{1,3}(?![,.]?\d)",
                           re.IGNORECASE)
INDA_WEEKEND = re.compile(r"^\W*(?:the\W+)?weekend\W+cross-? ?w[oa]rd\b(?!\W*(?:no\b\.?\W*|#\W*)?\d[,.]?\d{3})",
                          re.IGNORECASE)
INDA_PLAIN = re.compile(r"^\W*(?:the\W+)?cross-? ?w[oa]rd\W*$", re.IGNORECASE)


def inda_puzzle(title):
    """Whether `title` is an Independent puzzle's own: the daily's (INDA_DAILY) or the Sunday's
    (sunday_numbered)."""
    return not INDA_WEEKEND.search(title) and bool(INDA_DAILY.search(title) or sunday_numbered("INDA", title))


#: Gale's OCR spells the dashes as hyphens, en or em dashes, spaced or not,
#: and once a "Christmas" or a hyphen before "Crossword" (1988-91).
SUNDAY_TWO_IN_ONE = re.compile(r"two\s*[-\u2013\u2014]\s*in(?:to)?\s*[-\u2013\u2014]\s*one[\s\-\u2013\u2014]*(?:christmas\s+)?cross",
                               re.IGNORECASE)


def sunday_numbered(prod, title):
    """Whether `title` is a real Sunday puzzle of `prod` (see SUNDAY_NUMBERED);
    the Two-in-One is the Sunday Telegraph's only."""
    if prod == "INDA" and INDA_CRYPTIC.search(title):
        return True
    return bool(SUNDAY_NUMBERED.search(title) or (prod == "TGRH" and SUNDAY_TWO_IN_ONE.search(title)))


#: The FT's daily puzzle title: "Crossword" or "Crossword / 9,876".
FT_DAILY = re.compile(r"^\W*[cg]ross-? ?w[oa]rd(\W*/\W*\d[\d,]*)?\W*$", re.IGNORECASE)


#: The Telegraph's early (and some later) daily puzzle, titled with no number.
TELEGRAPH_PLAIN = re.compile(r"^\W*(today's )?crossword( puzzle)?\W*$", re.IGNORECASE)


def numbered(title):
    """Whether a Telegraph `title` carries its puzzle's number ("Crossword /
    21,053", "No. 12,212 across") or is the "Prize Crossword": not a
    competition article ("... Win £5,000", "Crossword Competition / 14"), or
    its plain "Crossword", "Today's Crossword Puzzle" (TELEGRAPH_PLAIN); nor another puzzle's ("Children's Crossword
    Puzzle No. 43"), nor a number that is not a puzzle's (TELEGRAPH_ABOUT)."""
    if ANOTHER_PUZZLE.search(title) or TELEGRAPH_ABOUT.search(title):
        return False
    return bool(TELEGRAPH_PLAIN.search(title) or ACROSS.search(title) or TELEGRAPH_SOLUTION.search(title)
                or re.search(r"(?<![£\d,.])\d{1,2},?\d{3}(?![\d,])", title)
                or re.search(rf"prize\s+{TELEGRAPH_CW}", title, re.IGNORECASE) or PRIZE_COMPETITION.search(title)
                or re.search(r"[cg]ross-? ?w[oa]rd(?:\W+puzzle)?\W*no\.?\W*\d", title, re.IGNORECASE) or SUNDAY_PUZZLE.search(title))  # the Sunday's "Crossword No. 214"


#: Another puzzle than the day's cryptic (a children's, a Latin one, a cross-number, the Times' week-end puzzle of
#: 1939), or a crossword book.
ANOTHER_PUZZLE = re.compile(r"\bchild|\bjunior\b|\b(?:latin|greek|german|italian|spanish|roman|musical|numerical)\b"
                            r"|\bcross-? ?number|\bweek-?end crossword puzzle|\bbooks?\b", re.IGNORECASE)
#: A news story, feature or advert about crosswords, in the Times and the FT, whose puzzles' titles OCR misspells in
#: too many ways to list ("F. T. Crossword Puzzie No. 3,123" is the puzzle).
ABOUT_CROSSWORDS = re.compile(r"\bcross-? ?words\b(?!\W+(?:puzzle\W+)?no\b)|\bpuzzles\W*$|\bacross wor|champion|competition|copmpetition"
                              r"|\bstrike\b|\bdispute\b|\btax law\b|\btell him\b|\baddicts?\b|\bconventions\b|\bfame\b|\bfinal\b"
                              r"|\d(?:st|nd|rd|th) crossword", re.IGNORECASE)
#: "Crossword / 21. 053": the Telegraph's number with OCR's separators.
SPACED_NUMBER = re.compile(r"[cg]ross-? ?w[oa]rd\W*\d{1,2}\W{1,2}\d{3}\W*$", re.IGNORECASE)
#: The papers whose own titles own_title tells from the rest.
TITLED_PRODUCTS = ("TTDA", "TGRH", "FTHA", "INDA", "STHA")


def own_title(prod, title):
    """Whether `title` may be the day's main crossword's own, not another puzzle's (ANOTHER_PUZZLE) nor an article
    about crosswords. A paper not in TITLED_PRODUCTS: always."""
    title = title or ""
    if prod not in TITLED_PRODUCTS:
        return True
    if ANOTHER_PUZZLE.search(title):
        return False
    if prod == "TGRH":
        return numbered(title) or sunday_numbered(prod, title) or bool(SPACED_NUMBER.search(title))
    if prod == "INDA":
        return inda_puzzle(title)
    if prod == "STHA":
        return any(k.search(title) for k in STHA_RANKS) or bool(STHA_OWN.search(title))
    return not ABOUT_CROSSWORDS.search(title)


def own_entry(prod, e):
    """Whether cache entry `e` names the day's crossword: its title (own_title), or a page found another way ("how")."""
    return bool(e.get("how")) or "title" not in e or own_title(prod, e["title"])


#: "Crossword" as Gale's OCR misreads it in the Times' own title: "Crossworld",
#: "Crossmord", "Crosswork", "Crosssword", "Crossoword", "Crossw0rd", "Crossworo",
#: "Crosswor" (found 2026-10-21 on dates whose contents then read as no crossword).
#: ("Corssword" too: the letters of "Cross" swapped, 2004-04-02; "Cossword",
#: its "r" lost, 1936-02-06; "Crcssword", its "o" read "c", 1968-08-10;
#: "Crassword", 1978-06-27; "Crosword", an "s" lost, 2003-12-27.)
CROSSWORD_OCR = r"(?:[cg]r?[o0ca]s{1,3}o?-?[wm][o0a]r[a-z0-9]{0,2}\b|[cg]ross-? ?w[oa]rd|[cg]orss-?w[oa]rd)"
#: Page 2's (or 1's) "The Times Today ... Crossword: 22" contents line, which
#: names the crossword's page: never the crossword itself, but its page when
#: the crossword's own article is untitled or misspelt beyond reading
#: (2004-03-10, 04-02, 04-08: the matcher kept this line as the crossword and
#: so saved page 1).
TIMES_TODAY = re.compile(r"\btimes?\W+today\b", re.IGNORECASE)
#: The Times' solution to its previous cryptic, which it prints on the
#: cryptic's own page: "Solution of Puzzle No 16,022" (1983), "Solution to
#: yesterday's crossword 22,544" (2003). Some issues index their crossword
#: page only by this line, the puzzle itself untitled (1983's Saturdays,
#: 2003-12-27), and a room asking for the issue that holds an earlier
#: puzzle's answers wants this page. A five-digit number only: the Concise,
#: Times Two, Jumbo and Listener solutions name fewer digits or no
#: "crossword"/"puzzle" ("Solution to No 3549 Why?").
TIMES_SOLUTION = re.compile(r"^\W*solution\W+(?:of|to)\W+(?:yesterday'?s\W+)?(?:the\W+)?(?:times\W+)?(?:puzzle|"
                            + CROSSWORD_OCR + r")\W*(?:puzzle\W*)?(?:no\b\.?\W*)?\d{2}[,.]?\d{3}\W*$", re.IGNORECASE)
#: The Sunday Times cryptic's title as OCR left it with "Cross" lost: "The
#: Sunday Times Word" (1998-02-08, its No 3742 and the solution to 3741).
STHA_PUZZLE = re.compile(r"^\W*(?:the\W+)?sunday\W+times\W+[cg]ross-? ?w[oa]rd\W*(?:no\b\.?\W*)?\d", re.IGNORECASE)
STHA_WORD = re.compile(r"^\W*the\W+sunday\W+times\W+word\W*$", re.IGNORECASE)
#: The Sunday Times' crossword titles, likeliest the cryptic first: its
#: numbered title; the paper's name over an unnumbered "Crossword" or "Cross
#: Word"; OCR's "The Sunday Times Word"; a plain "Crossword" (the puzzle in
#: some years, a news digest's line in others). crosswords() ranks the rest
#: after these.
STHA_RANKS = (STHA_PUZZLE,
              re.compile(r"^\W*(?:the\W+)?sunday\W+times\W+[cg]ross-? ?w[oa]rd\W*$", re.IGNORECASE),
              STHA_WORD,
              re.compile(r"^\W*[cg]ross-? ?w[oa]rd\W*$", re.IGNORECASE))
#: The Sunday Times' cryptic under a title STHA_RANKS does not know: "Cross-Word Puzzle No. 396" (1932), "Special
#: Christmas Cross-Word Puzzle", "Prize Crossword", "The Sunday Times Cross World".
STHA_OWN = re.compile(r"^\W*(?:(?:the|special|christmas|prize|sunday ?times)\W+)*[cg]ross-? ?wor(?:l?d|k)(?:\W+puzzle)?"
                      r"\W*(?:no\b\W*)?(?:\d[\d,. ]*)?$", re.IGNORECASE)
#: A title that may name the Times' crossword (TTDA's KIND).
TIMES_KIND = re.compile(f"{CROSSWORD_OCR}|[cg]ross-? ?number", re.IGNORECASE)

#: The Times' cryptic as Gale titles it: "The Times Crossword 23,303",
#: "Times Crossword", "The Times Crossword Puzzle No 17,563".
TIMES_CRYPTIC = re.compile(r"\btimes\W+" + CROSSWORD_OCR + r"\W*(puzzle\W*)?(no\b\W*)?(\d[\d,. ]*)?$", re.IGNORECASE)


#: The Saturday Times' own "Listener crossword" article (from No 3,090,
#: 1991-03-23): a row of kind LISTENER_KIND in TTDA, apart from the daily
#: crossword page (crossword() still rejects "listener" titles).
LISTENER_KIND = "listener"
#: Matcher version of that kind (own entry: the daily MATCHER is not moved).
MATCHER[LISTENER_KIND] = 2
LISTENER_ARTICLE = re.compile(r"\blistener\b.*\b(cross-? ?w[oa]rl?d|grossword|puzzle)|"
                              r"(cross-? ?w[oa]rd|puzzle).*\blistener\b", re.IGNORECASE)
#: A title that opens as the puzzle's own heading ("No. 3307: Across the Divide by Phi", "The Listener
#: Crossword No 4289 ..."): its words are the puzzle's title, so LISTENER_NOT does not read them.
LISTENER_HEADING = re.compile(r"\W*(no\.? ?[34]\d{3} ?:.*\bby\s+\S|"
                              r"(the )?listener (cross-? ?w[oa]rl?d|grossword) (no\.? ?)?[34]\d{3}\b)", re.IGNORECASE)
LISTENER_NOT = re.compile(r"report on|solution|winners|competition|champion\b|\bcontest|miscellany|"
                          r"today's weather|concise|quick", re.IGNORECASE)


#: The Saturday Times' other puzzles by name: their pages hold a grid too, so a preview of one is no sign of
#: the Listener's (Jumbos, Times Two and the daily crossword were each taken for it, 2000-04).
LISTENER_OTHER = re.compile(r"\bjumbo\b|\btimes ?(two|2)\b|\bt2 cross|\btimes cross", re.IGNORECASE)
#: The notes on an earlier Listener ("The Listener 3858"), printed on the current puzzle's page.
LISTENER_NOTES = re.compile(r"\W*(the )?listener (no\.? ?)?[1-4]\d{3}\b", re.IGNORECASE)


def listener_pages(arts, pages):
    """The preview `pages` for the Listener: the page of an earlier Listener's notes first, and none of another
    puzzle's."""
    at = lambda pattern: [int(a["startingPage"]) for a in arts if pattern(a["docTitle"])]
    notes, other = at(LISTENER_NOTES.match), set(at(LISTENER_OTHER.search))
    return [p for p in dict.fromkeys(notes + pages) if p in notes or p not in other]


def listener_article(titles, number=None):
    """The index into `titles` of the Saturday Times' Listener crossword
    article, or None: the one naming `number` first."""
    cands = [i for i, t in enumerate(titles)
             if LISTENER_HEADING.match(t) or LISTENER_ARTICLE.search(t) and not LISTENER_NOT.search(t)]
    if number is not None:
        cands.sort(key=lambda i: not named(number).search(titles[i]))
    return cands[0] if cands else None


#: The Times Jumbo cryptic (Saturdays, and Bank Holiday weekdays) as Gale
#: titles it: "Jumbo Crossword 129" (1997), "Jumbo crossword no 838" (2009),
#: "Christmas Jumbo Crossword 141", OCR-misread ("Jumbo Crosswrd 140"). A row
#: of kind JUMBO_KIND in TTDA, apart from the daily cryptic that crossword()
#: still picks (it rejects "jumbo") and from the Listener article. Not its
#: solution or winners, a competition or prize article ("Win GBP 100 in the
#: May Day jumbo crossword"), the Concise or sports Jumbo, or Times Two's.
JUMBO_KIND = "jumbo"
#: 2: a holiday's prize puzzle is titled as a competition (JUMBO_HOLIDAY).
MATCHER[JUMBO_KIND] = 2
JUMBO_ARTICLE = re.compile(r"\bjumbo\b\W*(?:\w+\W+){0,2}?[cg]ro?s", re.IGNORECASE)
JUMBO_NOT = re.compile(r"solution|winners|answers|report on|competition|\bwin\b|concise|sports|knowledge|quick|mini\b"
                       r"|times ?(two|2)\b|\bt2\b|today's weather", re.IGNORECASE)


#: "Boxing Day Jumbo Crossword Competition" (1997-98) is the holiday's puzzle
#: itself, the only Jumbo in that issue.
JUMBO_HOLIDAY = re.compile(r"^((?:boxing day|new year|easter monday|may day(?: monday)?) jumbo crossword) competition$",
                           re.IGNORECASE)


def jumbo_article(titles, number=None):
    """The index into `titles` of the Times Jumbo cryptic, or None: the one
    naming `number` first, then a numbered title ("Jumbo Crossword 129")
    before an unnumbered one."""
    cands = [i for i, t in enumerate(titles)
             if JUMBO_ARTICLE.search(t) and not JUMBO_NOT.search(JUMBO_HOLIDAY.sub(r"\1", t))]
    cands.sort(key=lambda i: not re.search(r"\d", titles[i]))
    if number is not None:
        cands.sort(key=lambda i: not named(number).search(titles[i]))
    return cands[0] if cands else None


#: The Sunday Times' Mephisto (barred-grid cryptic) in STHA, 1959-2006, as Gale
#: titles it: "Mephisto Crossword No. 107" (1961), "Mephisto Crossword" (1965-75),
#: "Mephisto" (1985-2003), "Mephisto 2324" (2005). A row of kind MEPHISTO_KIND in
#: STHA, apart from the daily Sunday Times cryptic: crossword() still rejects
#: "mephisto" there (its "Mephisto Crossword" titles would otherwise be picked
#: as the Sunday Times' cryptic), and no other product's finder looks for it.
#: Its answers come as "Solution to Mephisto Crossword No N" (kind
#: MEPHISTO_SOLUTION_KIND), saved apart from the puzzles (gale_fetch).
MEPHISTO_KIND = "mephisto"
MEPHISTO_SOLUTION_KIND = "mephisto-solution"
#: 2: pages found beside the columns printed with it, by a barred grid (mephisto_pages).
MATCHER[MEPHISTO_KIND] = 2
MATCHER[MEPHISTO_SOLUTION_KIND] = 1
MEPHISTO_ARTICLE = re.compile(r"\bmephisto(?!ph)", re.IGNORECASE)  # "Mephistor Crossword", "Mephistocrossword" too
MEPHISTO_NOT = re.compile(r"solutions?\b|winners|report on|competition|\bwin\b|results?\b|answers|\bclues?\b|champion|how to"
                          r"|concise|today's weather", re.IGNORECASE)


def mephisto_article(titles, number=None):
    """The index into `titles` of the Sunday Times' Mephisto puzzle, or None:
    the one naming `number` first, then a numbered or "crossword" title
    before a bare "Mephisto" (a feature or advertisement)."""
    cands = [i for i, t in enumerate(titles) if MEPHISTO_ARTICLE.search(t) and not MEPHISTO_NOT.search(t)]
    cands.sort(key=lambda i: not re.search(r"\d|cross", titles[i], re.IGNORECASE))
    if number is not None:
        cands.sort(key=lambda i: not named(number).search(titles[i]))
    return cands[0] if cands else None


MEPHISTO_SOLUTION_ARTICLE = re.compile(r"\bsolutions?\b.*\bmephisto\b|\bmephisto\b.*\bsolutions?\b", re.IGNORECASE)
MEPHISTO_SOLUTION_NOT = re.compile(r"winners|report on|competition|\bwin\b|concise|today's weather", re.IGNORECASE)


def mephisto_solution_article(titles, number=None):
    """The index into `titles` of "Solution to Mephisto Crossword No N" (the
    previous puzzle's answers, printed in the issue), or None: the one naming
    `number` first."""
    cands = [i for i, t in enumerate(titles)
             if MEPHISTO_SOLUTION_ARTICLE.search(t) and not MEPHISTO_SOLUTION_NOT.search(t)]
    if number is not None:
        cands.sort(key=lambda i: not named(number).search(titles[i]))
    return cands[0] if cands else None


#: The Independent on Sunday's Prize Crossword, its plain cryptic, printed on another page than the barred
#: Beelzebub crosswords() picks for a Sunday of INDA: "Independent on Sunday Crosswords" (1990), "Sunday
#: Crosswords" (to 1995), "Crosswords", "Crossword" or "Cryptic Crossword" (1996-98), "Cryptic" (1999), "The Prize
#: Crossword" (2005-15). A row of its own kind. From April 1999 to October 2005 it was printed on the last pages of a
#: section (Culture, Sportsactive, Sportsweek, Time Off) that Gale's issue lacks nearly every week: the contents of
#: missed Sundays of 2000-04 go from the news pages to the magazine without it, and a search of the archive's text for
#: its setter, Quixote, finds it on some 20 of those Sundays, all named in their contents. Those misses are real.
INDA_PRIZE_KIND = "inda-prize"
MATCHER[INDA_PRIZE_KIND] = 2
INDA_PRIZE_ARTICLES = (re.compile(r"^\W*(?:the\W+)?prize\W+" + CROSSWORD_OCR + r"s?\b", re.IGNORECASE),
                       re.compile(r"^\W*(?:the\W+)?cryptic\W+" + CROSSWORD_OCR + r"s?\b", re.IGNORECASE),
                       re.compile(r"\bsunday(?:'s)?\W+" + CROSSWORD_OCR + r"s?\W*$", re.IGNORECASE),
                       re.compile(r"^\W*(?:cryptic|" + CROSSWORD_OCR + r"s?)\W*$", re.IGNORECASE))
INDA_PRIZE_NOT = re.compile(r"\bb\w{3,8}bub|solutions?\b|winners|concise|quick|answers", re.IGNORECASE)


def inda_prize_article(titles, number=None):
    """The index into `titles` of the Independent on Sunday's Prize Crossword, or None: the likeliest title first
    (INDA_PRIZE_ARTICLES)."""
    cands = [(k, i) for i, t in enumerate(titles) if not INDA_PRIZE_NOT.search(t)
             for k, p in enumerate(INDA_PRIZE_ARTICLES) if p.search(t)]
    return min(cands)[1] if cands else None


#: The Independent on Sunday's Beelzebub asked for by name (INDA/beelzebub/2015-09-06): the date's plain row saved
#: the issue's other crossword page, so its document is held and the plain row is never fetched again. A row of its
#: own kind, filed as the date's edition beside that page. An issue that ends before its neighbours' Beelzebub page
#: has nothing to preview: Gale's copy lacks the magazine (2009-05-10 ends at page 110, 2012-03-25 at 105, both on the
#: sport). Version 2 asks the misses again now that the plain rows of 2006-15 say which page it was on.
BEELZEBUB_KIND = "beelzebub"
MATCHER[BEELZEBUB_KIND] = 3  # 3: previews read at its own cell sizes (preview_beelzebub), over more pages
#: Its title, OCR's "Beezebub" too.
BEELZEBUB_TITLE = re.compile(r"\bb\w{3,8}bub", re.IGNORECASE)


def beelzebub_article(titles, number=None):
    """The index into `titles` of the Beelzebub, or None."""
    return next((i for i, t in enumerate(titles)
                 if BEELZEBUB_TITLE.search(t) and not re.search(r"solutions?\b|winners|answers", t, re.IGNORECASE)), None)


#: The Jumbo's solution, printed one or two Saturdays after the puzzle (same
#: Saturday/Bank Holiday issues, on the puzzles page): "Solution to Jumbo 477",
#: "Solution to Bank Holiday Jumbo 168", "Solution to Jumbo Corssword 169"
#: (OCR). The title's number is the puzzle's, not the issue's own Jumbo. A row
#: of kind JUMBO_SOLUTION_KIND, saved apart from the puzzles (gale_fetch
#: JUMBO_SOLUTIONS_DIR); crossword() keeps rejecting "solution" titles.
JUMBO_SOLUTION_KIND = "jumbo-solution"
#: Matcher 2: 1997-2003 days also search the SOLUTION_WEEKS issues after the
#: puzzle for the one naming its number (the matcher 1 misses are looked up again).
MATCHER[JUMBO_SOLUTION_KIND] = 2
SOLUTION_WEEKS = 5
SOLUTION_WINDOW_END = datetime.date(2004, 1, 1)
JUMBO_SOLUTION_ARTICLE = re.compile(r"\bsolutions?\b.*\bj?umbo\b|\bj?umbo\b.*\bsolutions?\b", re.IGNORECASE)
JUMBO_SOLUTION_NOT = re.compile(r"winners|report on|competition|\bwin\b|concise|sports|knowledge|quick|mini\b"
                                r"|times ?(two|2)\b|\bt2\b|today's weather|listener", re.IGNORECASE)


def jumbo_solution_article(titles, number=None):
    """The index into `titles` of the solution to a Times Jumbo, or None: the
    one naming `number` first, then a numbered title before an unnumbered one."""
    cands = [i for i, t in enumerate(titles)
             if JUMBO_SOLUTION_ARTICLE.search(t) and not JUMBO_SOLUTION_NOT.search(t)]
    cands.sort(key=lambda i: not re.search(r"\d", titles[i]))
    if number is not None:
        cands.sort(key=lambda i: not named(number).search(titles[i]))
    return cands[0] if cands else None


#: From about 2004 the Jumbo's solution is no article of its own: it is one of the
#: answers on the page titled "Answers" ("Solution to Cryptic Jumbo 569", 2005-03-19
#: p.151), so that article is read for a line of the Jumbo solution.
ANSWERS_ARTICLE = re.compile(r"^\W*(?:crossword\W+)?(?:answers|solutions?)\W*$", re.IGNORECASE)
JUMBO_SOLUTION_TEXT = JUMBO_SOLUTION_ARTICLE


def jumbo_answers_entry(prod, dvis, gale):
    """The entry of an "Answers" article of the issues `dvis` whose scanned text has
    a Jumbo solution line, marked how "answers page", or None. One viewer-page
    request per candidate (not a download)."""
    for dvi in dvis:
        arts = [a for a in articles(dvi["originalDocument"].get("articleTableOfContents"))
                if str(a["docId"]).upper() not in REJECTED_DOCS and ANSWERS_ARTICLE.search(a["docTitle"] or "")]
        by_page = {int(p["pageNumber"]): p["mediaRecordId"] for p in dvi.get("pageDocuments") or ()}
        for a in arts[:TEXT_LOOKUPS]:
            if any(JUMBO_SOLUTION_TEXT.search(t[:60]) and not JUMBO_SOLUTION_NOT.search(t[:60]) for t in viewer_text(gale.get(prod, page_url(prod, a["docId"])))):
                e = entry_of(a, by_page)
                if e:
                    return {**e, "how": "answers page"}
    return None


#: A row of this kind (REQUESTS' STHA/contents/<date>) downloads nothing: the date's contents lists and page records
#: are kept in CONTENTS, to measure where an unlisted puzzle's page sits among the listed ones.
CONTENTS_KIND = "contents"
CONTENTS = CACHE.with_name("contents")
MATCHER[CONTENTS_KIND] = 1


def keep_contents(prod, day, dvis, folder=None):
    """Write the contents and page records of `day`'s issues `dvis` to <folder>/<prod>-<date>.json.gz."""
    import gzip

    import json_merge
    folder = folder or CONTENTS
    folder.mkdir(parents=True, exist_ok=True)
    kept = [{"contents": dvi["originalDocument"].get("articleTableOfContents"), "pages": dvi.get("pageDocuments")}
            for dvi in dvis]
    json_merge.write_atomic(folder / f"{prod}-{day}.json.gz", gzip.compress(json.dumps(kept).encode()), sync=False)


def contents(prod, day, folder=None):
    """The issues keep_contents kept of `day`, as gale.issue gives them, or None."""
    import gzip
    try:
        kept = json.loads(gzip.decompress(((folder or CONTENTS) / f"{prod}-{day}.json.gz").read_bytes()))
    except OSError:
        return None
    return [{"originalDocument": {"articleTableOfContents": k["contents"]}, "pageDocuments": k["pages"]} for k in kept]


#: The finder of each kind of row in TTDA beside the daily cryptic.
KINDS = {LISTENER_KIND: listener_article, JUMBO_KIND: jumbo_article, JUMBO_SOLUTION_KIND: jumbo_solution_article,
         MEPHISTO_KIND: mephisto_article, MEPHISTO_SOLUTION_KIND: mephisto_solution_article,
         INDA_PRIZE_KIND: inda_prize_article, BEELZEBUB_KIND: beelzebub_article, CONTENTS_KIND: lambda titles, number=None: None}


#: Documents known not to be the day's cryptic (one line each, last word the
#: docId): never picked, and an entry naming one is looked up again.
REJECTED = Path(__file__).with_name("gale_rejected.txt")


def rejected(path=None):
    """The upper-cased docIds in the rejected list (none if no file)."""
    try:
        lines = (path or REJECTED).read_text().splitlines()
    except OSError:
        return set()
    return {ln.split()[-1].upper() for ln in lines if ln.strip() and not ln.lstrip().startswith("#")}


REJECTED_DOCS = rejected()


def stale(prod, e):
    """Whether cache entry `e` is to be looked up again: its document is
    rejected, or it was cached by an older matcher, and a miss or (the
    Times) a title this one rejects or ranks below the cryptic's, or (the
    Telegraph) a title with no puzzle number, or (the Independent) a title
    not its puzzle's own (inda_puzzle). Whatever the matcher, a title that is another puzzle's or an article's about
    crosswords (own_title), once: a lookup that finds nothing better marks it "alone" (lookup). And a guessed page
    whose download held no grid ("gridless", gale_fetch.run)."""
    if str(e.get("doc", "")).upper() in REJECTED_DOCS:
        return True
    if "doc" in e and e.get("gridless"):
        return True
    if "doc" in e and e.get("kind") not in KINDS and not e.get("alone") and not own_entry(prod, e):
        return True
    if e.get("kind") == JUMBO_KIND:
        # A miss of matcher 1 only where the picker now takes a title it listed: a lookup costs page fetches.
        old = e.get("matcher", 0)
        return "doc" not in e and (old < 1 or old < MATCHER[JUMBO_KIND]
                                   and jumbo_article(e.get("crosswordish", [])) is not None)
    if e.get("kind") in KINDS:
        return e.get("matcher", 0) < MATCHER[e["kind"]] and "doc" not in e
    if e.get("matcher", 0) >= (FOUND_MATCHER.get(prod, MATCHER[prod]) if "doc" in e else MATCHER[prod]):
        return False
    if "doc" not in e:
        return True
    if prod == "TGRH":  # a competition article the older matcher picked
        return not numbered(e.get("title") or "")
    if prod == "STHA":  # picked before the numbered title outranked the rest
        return not STHA_PUZZLE.search(e.get("title") or "")
    if prod == "INDA":  # a feature listed before the puzzle, picked before the puzzle's title outranked it
        return not inda_puzzle(e.get("title") or "")
    return prod == "TTDA" and not (crossword(prod, [e["title"]]) == 0 and TIMES_CRYPTIC.search(e["title"]))


KIND = re.compile(r"[cg]ross-? ?(word|ward|world|number)", re.IGNORECASE)
#: The Telegraph's 1950s-80s clue heading, "No. 12,212 across", as Gale's OCR reads it: the comma a full
#: stop or space ("No. 10.146", "No. 15. 256"), "No" as "No," / "No-" / "Mo.", a 2-digit tail ("No. 99,99"),
#: a letter after the number ("No. 12,345B"), "across" run on to the number.
ACROSS = re.compile(r"^\W*[nm]o\W{0,2}\s?\d{1,2}[,.]?\s?\d{2,3}[a-z]?\s*across\W*$", re.IGNORECASE)
#: The Telegraph's 1971-78 solution page, indexed "Solution to Last Week's Crossword" or "Crossword Solution":
#: a crossword() candidate only when the day has no puzzle title (it is kept last).
TELEGRAPH_SOLUTION = re.compile(
    r"^\W*(?:the\W+)?(?:prize\W+)?(?:(?:f\.?\s?t\.?\W+)?cross\w*\W+(?:puzzle\W+)?(?:solutions?|answers)"
    r"|solutions?\W+(?:to|of)\W+(?:last\W+week's\W+|yesterday's\W+)?(?:prize\W+)?(?:cross\w*|puzzle))"
    r"(?:\W+no\b\.?\W*\d[\d,]*)?\W*$", re.IGNORECASE)
#: The papers whose solution-page titles are candidates (the Independent's titles are checked strictly by
#: inda_puzzle, which a solution title would fail for ever; the Times has its own solution handling).
SOLUTION_PRODUCTS = ("TGRH", "FTHA", "STHA")


def ocr_crossword(word):
    """Whether one `word` is "crossword" as Gale's OCR misreads it (FT 1966-2002: "Crossworld", "Crosswrod",
    "Crossoword", "Frossword", "Crosswork"): a close spelling, not "Across" or "Crossing"."""
    import difflib
    w = word.lower()
    return len(w) >= 7 and difflib.SequenceMatcher(None, w, "crossword").ratio() >= 0.8


#: The FT's puzzle title, "F. T. Crossworld Puzzle No. 9,999" with any OCR misspelling of the middle
#: word, or the bare misspelt "Crossworld", "Monday Prize Crossowrd" ("Crossword" itself is KIND's).
FT_OCR_PUZZLE = re.compile(r"^\W*f\.?\s?t\.?\W+(\w+)\W+puzzle\W*no\.?\W*\d", re.IGNORECASE)


#: The line under the heading, listed in place of it: "No. 9,983 Set by Bats".
FT_SET_BY = re.compile(r"^\W*no\W*\d{1,2}[,.]?\s?\d{3}\W+set\s+by\b", re.IGNORECASE)


def ft_ocr_title(title):
    """Whether FT `title` is its puzzle's title with the word "crossword" OCR-misspelt, or left out (FT_SET_BY)."""
    if FT_SET_BY.search(title):
        return True
    m = FT_OCR_PUZZLE.search(title)
    if m:
        return ocr_crossword(m.group(1)) or m.group(1).lower() in ("cross", "crossw")
    bare = re.fullmatch(r"\W*(?:(?:monday|saturday|weekend)\W+)?(?:prize\W+)?(\w+)\W*", title, re.IGNORECASE)
    return bool(bare) and ocr_crossword(bare.group(1))


def named(number):
    """A title naming puzzle `number`, as 1309 or 1,309."""
    return re.compile(rf"(?<![\d,.]){number // 1000},?{number % 1000:03}(?![\d,])" if number >= 1000
                      else rf"(?<![\d,.]){number}(?![\d,])")


def report(titles, number):
    """The index into `titles` of the report on puzzle `number`, or None."""
    return next((i for i, t in enumerate(titles) if re.search(r"report on", t, re.IGNORECASE)
                 and named(number).search(t)), None)


def entry(prod, dvi, number=None, find=None, sunday=False, day=None):
    """The cache entry for the crossword in issue `dvi` (or the article
    `find(titles)` picks)."""
    arts = [a for a in articles(dvi["originalDocument"].get("articleTableOfContents"))
            if str(a["docId"]).upper() not in REJECTED_DOCS]
    titles = [a["docTitle"] for a in arts]
    pages = {int(p["pageNumber"]): p["mediaRecordId"] for p in dvi.get("pageDocuments") or ()}
    if not find:
        # The likeliest crossword, the other candidates after it ("others"),
        # for the fetcher to try when its page holds no grid.
        found = [e for e in (entry_of(arts[i], pages) for i in crosswords(prod, titles, number, sunday, day)) if e]
        if found:
            return {**found[0], **({"others": found[1:]} if found[1:] else {})}
    k = find(titles) if find else None
    if k is None and prod == "TTDA" and not find:
        # No article reads as the crossword: its page, from the contents line.
        for a in arts:
            m = TIMES_TODAY.search(a["docTitle"]) and re.search(r"crossw?\w*\W{1,3}(\d{1,3})\b", a["docTitle"], re.IGNORECASE)
            if m and int(m.group(1)) in pages:
                return {"doc": a["docId"], "title": "Crossword", "page": int(m.group(1)),
                        "records": [pages[int(m.group(1))]], "how": "contents-line page"}
    if k is None and prod == "TTDA" and not find:
        # Nor a contents line: the page of the solution to the last cryptic.
        k = next((i for i, t in enumerate(titles) if TIMES_SOLUTION.search(t)), None)
        e = entry_of(arts[k], pages) if k is not None else None
        return {**e, "how": "solution's page"} if e else None
    if k is None:
        return None
    return entry_of(arts[k], pages)


def entry_of(a, pages):
    """The cache entry for article `a`, its pages' records among `pages`
    ({page number: record}), or None when Gale holds none of them."""
    first = int(a["startingPage"])
    records = [pages[p] for p in range(first, first + int(a.get("pageCount") or 1)) if p in pages]
    if not records:
        return None
    return {"doc": a["docId"], "title": a["docTitle"], "page": first, "records": records}


#: A Times article whose title does not name the crossword: none, or the
#: paper's own masthead ("The Saturday Times", "The Times"): a whole-page
#: article of scanned text, which may hold the crossword (2000-02-05 p.32).
#: The other papers' own names count the same (TEXT_PRODUCTS).
MASTHEAD = re.compile(r"^\W*(?:no\s+title|untitled|(?:the\W+)?(?:saturday\W+|weekend\W+)?times"
                      r"|(?:the\W+)?(?:daily\W+|sunday\W+)?telegraph|(?:the\W+)?financial\W+times|f\.?\s?t\.?"
                      r"|(?:the\W+)?(?:sunday\W+)?independent)?\W*$", re.IGNORECASE)
#: The products whose untitled pages are searched by scanned text (text_entry); the Independent's titles
#: are checked strictly (inda_puzzle), which a page found by text cannot satisfy.
TEXT_PRODUCTS = ("TTDA", "TGRH", "FTHA", "STHA")
#: A line of another paper's scanned page that is its cryptic's title with a number ("CROSSWORD 19,222",
#: "F.T. CROSSWORD PUZZLE No. 4,321", "No. 12,212 across", "Prize Competition-No. 17,831"), or the notice of
#: an earlier puzzle's solution ("Solution to Last Week's Crossword", "Solution to No. 12,211").
TEXT_OTHER = re.compile(CROSSWORD_OCR + r"\W*(?:puzzle\W*)?(?:no\b\.?\W*|/\W*)?\d[\d,. ]{2,6}|" + ACROSS.pattern.strip("^$")
                        + "|" + PRIZE_COMPETITION.pattern + r"|\bsolutions?\W+to\W+(?:last\W+week's\W+|yesterday's\W+)?"
                        + r"(?:cross\w*|puzzle|no\b)", re.IGNORECASE)
TEXT_OTHER_NOT = re.compile(r"concise|quick|jumbo|child|general knowledge|winners|champion", re.IGNORECASE)
#: Lookups of viewer pages per issue, and the weeks either side of a day whose
#: found crossword names the page to try first.
TEXT_LOOKUPS = 3
NEAR_WEEKS = 6
#: A line of an article's scanned text that is the Times' cryptic's title with
#: its five-digit number ("THE TIMES CROSSWORD NO 21,331"), or its solution
#: notice (TIMES_SOLUTION: "Solution to Puzzle No 21,330").
TEXT_PUZZLE = re.compile(r"^\W*(?:the\W+)?(?:times\W+)?" + CROSSWORD_OCR + r"\W*(?:puzzle\W*)?(?:no\b\.?\W*)?\d{2}[,.]?\d{3}\b",
                         re.IGNORECASE)
TEXT_SOLUTION = TIMES_SOLUTION


def viewer_text(body):
    """The lines of scanned text on a Gale viewer page ("fullTexts" in its
    data), [] when it carries none."""
    i = body.find('"fullTexts":')
    if i < 0:
        return []
    try:
        v, _ = json.JSONDecoder().raw_decode(body, i + len('"fullTexts":'))
    except ValueError:
        return []
    return [t for t in v if isinstance(t, str)]


def text_is_crossword(lines, prod="TTDA"):
    """Whether scanned `lines` hold a numbered cryptic title or the notice of an earlier puzzle's
    solution: the Times' (TEXT_PUZZLE, TEXT_SOLUTION), or another paper's (TEXT_OTHER)."""
    if prod != "TTDA":
        return any(len(t) < 80 and TEXT_OTHER.search(t) and not TEXT_OTHER_NOT.search(t) for t in lines)
    return any(len(t) < 80 and (TEXT_PUZZLE.search(t) or TEXT_SOLUTION.search(t)) for t in lines)


def near_pages(prod, day, docs, weeks=NEAR_WEEKS):
    """The pages the nearest found issues on `day`'s weekday had their
    crossword on, nearest first (`weeks` weeks either side)."""
    out = []
    for w in range(1, weeks + 1):
        for sign in (-1, 1):
            e = docs.get(f"{prod}/{day + datetime.timedelta(weeks=sign * w)}")
            if e and "doc" in e and own_entry(prod, e) and e.get("page") not in out:
                out.append(e["page"])
    return out


def week_pages(prod, day, docs):
    """The pages the found issues of the days round `day` had their crossword on, Sundays not, nearest first."""
    out = []
    for k in range(1, 7):
        for d in (day - datetime.timedelta(days=k), day + datetime.timedelta(days=k)):
            e = docs.get(f"{prod}/{d}") if d.weekday() != 6 else None
            if e and "doc" in e and own_entry(prod, e) and e.get("page") not in out:
                out.append(e["page"])
    return out


def text_candidates(arts, pages):
    """Up to TEXT_LOOKUPS of articles `arts` to read, best first: one whose
    title names a crossword the title matcher rejects ("Jumbo crossword
    winners", the winners article that prints the puzzle, 1971-04-15 p.30),
    then those on `pages` (nearest page first; untitled or masthead-titled
    ones, then the longer), then any other untitled or masthead-titled one."""
    def bare(a):
        return bool(MASTHEAD.search(a["docTitle"] or ""))
    def rank(a):
        p = int(a["startingPage"])
        return (not TIMES_KIND.search(a["docTitle"] or ""), pages.index(p) if p in pages else len(pages),
                not bare(a), -int(a.get("pageCount") or 1))
    pool = [a for a in arts if int(a["startingPage"]) in pages or bare(a) or TIMES_KIND.search(a["docTitle"] or "")]
    return sorted(pool, key=rank)[:TEXT_LOOKUPS]


#: The TLS's titles: its crossword's also as Gale misspells it ("T.L.S. Croosword 222", "TLS Crosseord 654").
TLS_KIND = re.compile(KIND.pattern + r"|^\W*T\W?L\W?S\W+cro\w+rd\b", re.IGNORECASE)
#: Titles of the articles whose text may be a TLS crossword the contents did not name: the page is
#: indexed under the paper's own name, its classified heading or "TLS".
TLS_UNNAMED = re.compile(r"times\W+lit|\bclassified\b|^\W*TLS\W*$", re.IGNORECASE)
#: The puzzle's own heading in that text (a solution or winners' notice says "Crossword N" without "TLS").
TLS_HEADING = re.compile(r"\bTLS\W+cross ?word\W*(?:no\b\W*)?(\d{1,4})\b", re.IGNORECASE)
#: The first page the crossword may be on (page 2 is the masthead, which may mention it) and the
#: viewer pages read per issue.
TLS_FIRST_PAGE, TLS_LOOKUPS = 20, 6


def tls_entry(dvis, gale):
    """text_entry for the TLS: the entry of a back-page article of the issues `dvis` whose scanned
    text carries the puzzle's heading, titled by it (the citation then gives the number), or None."""
    for dvi in dvis:
        arts = [a for a in articles(dvi["originalDocument"].get("articleTableOfContents"))
                if str(a["docId"]).upper() not in REJECTED_DOCS and TLS_UNNAMED.search(a["docTitle"] or "")
                and int(a["startingPage"]) >= TLS_FIRST_PAGE]
        by_page = {int(p["pageNumber"]): p["mediaRecordId"] for p in dvi.get("pageDocuments") or ()}
        for a in sorted(arts, key=lambda a: -int(a["startingPage"]))[:TLS_LOOKUPS]:
            found = TLS_HEADING.search(" ".join(viewer_text(gale.get("TLSH", page_url("TLSH", a["docId"])))))
            e = found and entry_of(a, by_page)
            if e:
                return {**e, "title": f"TLS Crossword {found.group(1)}", "how": "text search"}
    return None


def text_entry(prod, day, dvis, gale, docs=None):
    """The entry of the article whose scanned text reads as the crossword,
    among a few candidates of the issues `dvis` that the contents index did
    not name (see text_candidates), or None. Each is one viewer-page request in
    `gale`'s session: not downloads, so outside the download cap."""
    if prod == "TLSH":
        return tls_entry(dvis, gale)
    if prod not in TEXT_PRODUCTS:
        return None
    if docs is None:
        docs = load()
    pages = near_pages(prod, day, docs)
    seen, n = set(), 0
    for dvi in dvis:
        arts = [a for a in articles(dvi["originalDocument"].get("articleTableOfContents"))
                if str(a["docId"]).upper() not in REJECTED_DOCS and a["docId"] not in seen]
        by_page = {int(p["pageNumber"]): p["mediaRecordId"] for p in dvi.get("pageDocuments") or ()}
        for a in text_candidates(arts, pages)[:TEXT_LOOKUPS - n]:
            n += 1
            seen.add(a["docId"])
            if text_is_crossword(viewer_text(gale.get(prod, page_url(prod, a["docId"]))), prod):
                e = entry_of(a, by_page)
                if e:
                    return {**e, "title": "Crossword", "how": "text search"}
    return None


#: A Telegraph puzzle article titled by a scrap of its clue heading: "Across" alone (1964-02-26 p.28), the number
#: alone ("No. 15,694", 1976-06-10 p.36).
CLUE_SCRAP = re.compile(r"^\W*(?:across|[nm]o\W{0,2}\s?\d{1,2}[,.]?\s?\d{3})\W*$", re.IGNORECASE)
#: The last year the Telegraph's weekday crossword ran on the back page.
BACK_PAGE_TO = 1986
#: Before 1950 it ran inside, on the page of the neighbouring weeks' (of 2,180 known 1940s dates 94% are on the
#: nearest one's page, 99% on one of the nearest two; 1933-35 55% and 84%), so those are tried before the back page.
BACK_PAGE_FROM = 1950
#: Where no neighbouring week is known: that many pages before the last (1933-36's usual places), likeliest first.
INSIDE = (6, 4, 8, 2)
GUESSES = 2


def page_guess(prod, day, dvis, docs=None):
    """The entry of the page the day's crossword should be on, when no title or text names it: for the
    Telegraph an article titled by a scrap of the clue heading (CLUE_SCRAP), then (to BACK_PAGE_TO) the back page; for it and
    the FT the pages of the nearest issues on that weekday (near_pages). The rest of the first GUESSES + 1 are its
    "others"; the fetcher keeps the one whose page holds a grid. None for another paper, or a Sunday."""
    if prod not in ("TGRH", "FTHA") or day.weekday() == 6:
        return None
    near = near_pages(prod, day, load() if docs is None else docs)
    found = []
    for dvi in dvis:
        arts = [a for a in articles(dvi["originalDocument"].get("articleTableOfContents"))
                if str(a["docId"]).upper() not in REJECTED_DOCS]
        by_page = {int(p["pageNumber"]): p["mediaRecordId"] for p in dvi.get("pageDocuments") or ()}
        pages = [int(a["startingPage"]) for a in arts if prod == "TGRH" and CLUE_SCRAP.search(a["docTitle"] or "")]
        if prod == "TGRH":
            pages += telegraph_pages(day, near, max(by_page, default=0))
        for page in dict.fromkeys(pages + near):
            a = next((a for a in arts if int(a["startingPage"]) == page), None)
            if a and page in by_page:
                found.append({"doc": a["docId"], "title": "Crossword", "page": page, "records": [by_page[page]],
                              "how": "page guess"})
    found = found[:GUESSES + 1]
    return {**found[0], **({"others": found[1:]} if found[1:] else {})} if found else None


#: The papers whose unlisted crossword is looked for on previews of its likely pages, and how many an issue. The
#: Telegraph's weekdays go by page_guess, whose pages are downloaded and checked, unless the contents name another
#: puzzle (lookup's "alone") or a guess's page held no grid.
PREVIEW_PRODUCTS = ("FTHA", "INDA", "STHA", "TGRH", "LSNR", "TTDA")
#: The kinds of row previewed too: a barred grid passes the same check (6 of 6 Listener pages of 1937-80, 2026-12-26).
#: The Sunday Times' Mephisto is looked for beside the columns it is printed with (mephisto_pages), its grid a barred one.
#: The Times Jumbo and the Independent on Sunday's Prize are told from the other grids of their pages by their size
#: (gale_grids): of known pages, 12 of 12 Jumbos of 1998-2014 and 10 of 10 Prizes of 1990-2013, and no other of the
#: some 320 pages previewed beside them (2026-12-27).
PREVIEW_KINDS = (("TTDA", LISTENER_KIND), ("STHA", MEPHISTO_KIND), ("TTDA", JUMBO_KIND), ("INDA", INDA_PRIZE_KIND),
                 ("INDA", BEELZEBUB_KIND))
#: The rows of another puzzle the same issue prints, whose known page is not previewed for this one.
OTHER_PUZZLES = (("STHA", MEPHISTO_KIND), ("TTDA", LISTENER_KIND))
PREVIEWS = 12
#: The Beelzebub's magazine page moves by dozens from week to week: 12 pages round its neighbours' missed it.
BEELZEBUB_PREVIEWS = 30


def unseen(prod, day, e, kind=None):
    """Whether the miss `e` was kept with pages of its issue still to preview: all of them, or for a main puzzle those
    past the likely ones (preview_pages), which an entry marked "whole" has had."""
    return previewed(prod, day, kind) and ("previewed" not in e or not kind and not e.get("whole"))


def previewed(prod, day, kind=None):
    """Whether a miss of this row is one preview_entry looks at."""
    if kind:
        return (prod, kind) in PREVIEW_KINDS
    return prod in PREVIEW_PRODUCTS and not (prod == "TGRH" and day.weekday() != 6)


def preview_pages(prod, day, last, docs, kind=None):
    """The pages of an issue of `last` pages to preview for its crossword, likeliest first: the neighbouring weeks'
    (near_pages), then those round them, nearest first, PREVIEWS in all; then, for the day's main puzzle (no `kind`), the
    rest of the issue: the back page, then the nearest to the first. Its page can move by a dozen from its neighbours'
    (FT, 10 May 1999: the back page, 46, not 32). A `kind`'s grid is one of several in its issue, so a page far from
    its own would show another's. Not the page known for the paper's other puzzle that day (a
    OTHER_PUZZLES row's main cryptic, and the other way about)."""
    row = f"{prod}/{kind}" if kind else prod
    if prod == "TGRH" and day.weekday() != 6:
        # Its page moved from day to day: these name it, first 12, on all but 1% of 4,120 known dates of 1930-49.
        near = list(dict.fromkeys(near_pages(row, day, docs)[:3] + week_pages(prod, day, docs)))
    else:
        near = near_pages(row, day, docs) or near_pages(row, day, docs, 52)
    if kind == BEELZEBUB_KIND:  # its own rows are few: the plain rows that did save a Beelzebub say where it is
        named = {k: e for k, e in docs.items() if BEELZEBUB_TITLE.search((e or {}).get("title") or "")}
        near = near_pages(prod, day, named) or near_pages(prod, day, named, 52)
    if kind == INDA_PRIZE_KIND:
        others = []  # its grid is told by its size, and on a spread the Beelzebub's indexed page is the Prize's too
    else:
        others = [f"{prod}/{day}"] if kind else [f"{p}/{k}/{day}" for p, k in OTHER_PUZZLES if p == prod]
    taken = {(docs.get(k) or {}).get("page") for k in others}
    pages = near + [p + sign * k for k in range(1, NEIGHBOURS + 1) for p in near for sign in (-1, 1)]
    likely = [p for p in dict.fromkeys(pages) if 0 < p <= last and p not in taken]
    likely = likely[:BEELZEBUB_PREVIEWS if kind == BEELZEBUB_KIND else PREVIEWS]
    if kind:
        return likely
    first = likely[0] if likely else last
    rest = set(range(1, last + 1)) - set(likely) - taken
    return likely + sorted(rest, key=lambda p: (p != last, abs(p - first), p))


#: The columns printed on the Mephisto's page (the Sunday Times' magazine): its page moves by a hundred and more from week
#: to week, so the neighbouring weeks' pages say little, but these titles are listed when its own is not.
MEPHISTO_COLUMNS = tuple(re.compile(p, re.IGNORECASE) for p in (
    r"^\W*chess\b", r"^\W*bridge\b", r"^\W*book ?wise\b", r"\b(?:brain\W?)?teaser\b", r"^\W*(?:brain ?power|games)\b",
    r"^\W*spot the move\b"))


#: To this year the Mephisto was often printed on the ordinary crossword's own page (every one of 1977-79 and 1982).
MEPHISTO_SHARES_TO = 1985


def mephisto_pages(arts, last, day=None, docs=None):
    """The pages of an issue of `last` pages, its contents `arts`, to preview for an unlisted Mephisto: to
    MEPHISTO_SHARES_TO the page `docs` has the ordinary crossword of `day` on, then those with the most
    of MEPHISTO_COLUMNS first, the later first of two alike, then the pages either side of one with two or more."""
    on = {}
    for a in arts:
        for k, column in enumerate(MEPHISTO_COLUMNS):
            if column.search(a["docTitle"] or ""):
                on.setdefault(int(a["startingPage"]), set()).add(k)
    pages = sorted(on, key=lambda p: (-len(on[p]), -p))
    if day and day.year <= MEPHISTO_SHARES_TO:
        pages.insert(0, ((docs or {}).get(f"STHA/{day}") or {}).get("page", 0))
    pages += [p + side for p in pages if len(on.get(p, ())) > 1 for side in (1, -1)]
    return [p for p in dict.fromkeys(pages) if 0 < p <= last][:PREVIEWS]


#: The columns of the Times' puzzle pages, listed when the Jumbo itself is not: from 2004 it shares the page titled
#: "Games", to 2003 it is on the page of these or one or two on.
JUMBO_GAMES = re.compile(r"^\W*games\W*$", re.IGNORECASE)
JUMBO_COLUMNS = re.compile(r"^\W*(?:chess|bridge|word ?watch|two brains|(?:the )?listener cross|times ?(?:two|2) cross|"
                           r"computer games)", re.IGNORECASE)
#: A page with another Jumbo of the same size.
OTHER_JUMBO = re.compile(r"(?:concise|knowledge|sports|quick)\b.*\bjumbo\b|\bjumbo\b.*\b(?:concise|knowledge|sports|quick)\b",
                         re.IGNORECASE)
JUMBO_PREVIEWS = 24


def jumbo_pages(arts, last, day, docs):
    """The pages of an issue of `last` pages, its contents `arts`, to preview for an unlisted Jumbo: the "Games"
    page, the pages of JUMBO_COLUMNS and the next, the neighbouring Saturdays' (a holiday's week's too), then those
    round all of these."""
    def on(pattern):
        return [int(a["startingPage"]) for a in arts if pattern.search(a["docTitle"] or "")]

    games, columns, other = on(JUMBO_GAMES), list(dict.fromkeys(on(JUMBO_COLUMNS))), set(on(OTHER_JUMBO))
    saturday = day + datetime.timedelta(days=5 - day.weekday())
    row = f"TTDA/{JUMBO_KIND}"
    near = near_pages(row, saturday, docs) or near_pages(row, saturday, docs, 52)
    pages = games + columns + [p + 1 for p in columns] + near[:4]
    pages += [p + k for k in (-1, 2, -2) for p in columns] + [p + k for k in (-1, 1, -2, 2) for p in games]
    pages += near[4:] + [p + k for k in (-1, 1, -2, 2, -3, 3, -4, 4) for p in games + columns + near]
    return [p for p in dict.fromkeys(pages) if 0 < p <= last and p not in other][:JUMBO_PREVIEWS]


def preview_entry(prod, day, dvis, gale, docs=None, kind=None, grid=None, skip=()):
    """(the entry of the first likely page whose preview shows a grid or None, the pages looked at) of the issues
    `dvis`, whose contents and text name no crossword. `grid`: whether JPEG bytes show one. The pages `skip`
    are not looked at: another puzzle's grid is on them (lookup's "alone"), or a download found none."""
    docs, seen = load() if docs is None else docs, []
    grid = grid or (lambda jpeg: shows_grid(jpeg, kind))
    for dvi in dvis:
        by_page = {int(p["pageNumber"]): p["mediaRecordId"] for p in dvi.get("pageDocuments") or ()}
        arts = [a for a in articles(dvi["originalDocument"].get("articleTableOfContents"))
                if str(a["docId"]).upper() not in REJECTED_DOCS]
        last = max(by_page, default=0)
        for page in (mephisto_pages(arts, last, day, docs) if kind == MEPHISTO_KIND else
                     jumbo_pages(arts, last, day, docs) if kind == JUMBO_KIND else
                     listener_pages(arts, preview_pages(prod, day, last, docs, kind)) if kind == LISTENER_KIND and arts else
                     preview_pages(prod, day, last, docs, kind) if arts else ()):
            if page not in by_page or page in skip:
                continue
            seen.append(page)
            if grid(gale.preview(prod, by_page[page])):
                # Not the document the ordinary crossword's row has: a page is downloaded once a document.
                if kind in (JUMBO_KIND, INDA_PRIZE_KIND, BEELZEBUB_KIND):
                    # These rows share a page with many articles, any of which another row may have downloaded.
                    used = {str(e.get("doc")).upper() for e in docs.values()}
                    a = min(arts, key=lambda a: (str(a["docId"]).upper() in used, abs(int(a["startingPage"]) - page)))
                else:
                    main = str((docs.get(f"{prod}/{day}") or {}).get("doc")).upper() if kind else None
                    a = min(arts, key=lambda a: (abs(int(a["startingPage"]) - page), str(a["docId"]).upper() == main))
                return {"doc": a["docId"], "title": {MEPHISTO_KIND: "Mephisto", JUMBO_KIND: "Jumbo Crossword"}.get(
                            kind, "Crossword"),
                        "page": page, "records": [by_page[page]], "how": "page preview", **({"kind": kind} if kind else {})}, seen
    return None, seen


#: The check a kind's previews are put to, preview_grid for any other row.
PREVIEW_CHECKS = {MEPHISTO_KIND: "preview_barred", JUMBO_KIND: "preview_jumbo", INDA_PRIZE_KIND: "preview_prize",
                  BEELZEBUB_KIND: "preview_beelzebub"}
_EYES = []  # the thread that asks the gaming PC, with its own session there, and the future of that session's opening


def shows_grid(jpeg, kind=None):
    """Whether the page preview `jpeg` shows the grid a row of `kind` looks for, seen on the gaming PC when it answers:
    here a check took 20 to 30 s on the busy host, three quarters of the downloader's time (2026-12-27)."""
    name = PREVIEW_CHECKS.get(kind, "preview_grid")
    got = seen_there(jpeg, name)
    return globals()[name](jpeg) if got is None else got[0]


def glance(prod, day, e, gale):
    """Whether the preview of entry `e`'s page shows a crossword's grid: a small image, not a whole page of the
    archive's download allowance and the pause that goes with it. 36 kept pages of 1930-2008 answered as at full size
    but one, a Sunday Times grid with dashed rules (2026-12-27)."""
    for record in e["records"]:
        if (prod, record) not in gale.glanced:
            if prod not in gale.openers:
                gale.get(prod, f"{GALE}/browseByDate/issuesForMonth?monthYear=1{day:%Y%m}&prodId={prod}&u=alberta_portal",
                         xhr=True)  # a preview is asked in a session on its archive
            gale.glanced[prod, record] = shows_grid(gale.preview(prod, record))
        if gale.glanced[prod, record]:
            return True
    return False


def best_guess(prod, day, e, gale):
    """page_guess's entry `e` with the first of its pages whose preview shows a grid put first; `e` when none does."""
    if not e or not e.get("others"):
        return e
    pages = [{k: v for k, v in e.items() if k != "others"}, *e["others"]]
    k = next((k for k, p in enumerate(pages) if glance(prod, day, p, gale)), 0)
    return {**pages[k], "others": pages[:k] + pages[k + 1:]}


def seen_there(jpeg, name):
    """preview_there(jpeg, name) as the gaming PC answers it, or None: no PC, or its session is still being opened (a
    new version of the code is copied there first, many minutes), which no preview waits for."""
    import ocr_remote
    if not ocr_remote.hosts():
        return None
    if not _EYES:
        import concurrent.futures
        pool = concurrent.futures.ThreadPoolExecutor(1, thread_name_prefix="previews")
        _EYES[:] = [pool, pool.submit(ocr_remote.session)]
    pool, opening = _EYES
    return pool.submit(ocr_remote.call, "gale_preview", name, data=jpeg).result() if opening.done() else None


def preview_there(jpeg, name):
    """The check `name` (PREVIEW_CHECKS) of `jpeg`, as tools/ocr_remote.py's CALLS answers it."""
    return bool(globals()[name](jpeg)), b""


def preview_grid(jpeg):
    """Whether the page preview `jpeg` shows a crossword's grid."""
    import io

    import gale_inbox
    from PIL import Image
    return gale_inbox.has_lattice(Image.open(io.BytesIO(jpeg)).convert("L"))


def preview_jumbo(jpeg):
    """Whether the page preview `jpeg` shows an unsolved Jumbo grid."""
    import gale_grids
    return gale_grids.jumbo(jpeg)


def preview_prize(jpeg):
    """Whether the page preview `jpeg` shows the Prize Crossword's unsolved grid."""
    import gale_grids
    return gale_grids.prize(jpeg)


def preview_barred(jpeg):
    """Whether the page preview `jpeg` shows a barred grid."""
    import io

    import barred_page
    from PIL import Image
    return barred_page.has_barred(Image.open(io.BytesIO(jpeg)))


def preview_beelzebub(jpeg):
    """Whether the page preview `jpeg` shows the Beelzebub's barred grid."""
    import io

    import barred_page
    from PIL import Image
    return barred_page.has_beelzebub(Image.open(io.BytesIO(jpeg)))


def telegraph_pages(day, near, last):
    """The pages to guess for the Telegraph of `day`, likeliest first: `near` the neighbouring weeks' (near_pages),
    `last` the issue's back page (0: no scans)."""
    if not last or day.year > BACK_PAGE_TO:
        return []
    if day.year >= BACK_PAGE_FROM:
        return [last]
    return [p for p in near or [last - k for k in INSIDE] if 0 < p <= last][:GUESSES] + [last]


def even_guess(prod, day, e):
    """Whether `e` is a guessed Telegraph page, whose neighbours are worth a download only on even pages: the
    crossword is on one on 97% or more of the known dates of nearly every year from 1932."""
    return prod == "TGRH" and day.year >= 1932 and e.get("how") == "page guess"


def jumbo_solution_window(prod, day, gale):
    """The entry of the "Solution to Jumbo N" article, N the Jumbo printed on
    `day`, in the SOLUTION_WEEKS issues after it (1997-2003: the solution
    runs a few weeks after the puzzle), marked kind, or None."""
    import gale_jumbo
    number = gale_jumbo.number_on(day)
    if number is None:
        return None
    for w in range(1, SOLUTION_WEEKS + 1):
        for i in gale.issues(prod, day + datetime.timedelta(weeks=w)):
            dvi = gale.issue(prod, i)
            e = entry(prod, dvi, find=lambda ts: jumbo_solution_article(ts, number))
            if e and named(number).search(e.get("title") or ""):
                return {**e, "kind": JUMBO_SOLUTION_KIND, "how": f"solution window +{w}w"}
    return None


NO_CROSSWORD = "no crossword in the issue's contents"


#: A request for one page of an issue ("page-14"), as a kind: the page of an issue whose saved page was the wrong one.
PAGE_KIND = re.compile(r"(page|scan)-(\d{1,3})")


def known_kind(kind):
    return kind in KINDS or bool(PAGE_KIND.fullmatch(kind))


def matcher(prod, kind=None):
    """The matcher number a lookup of `kind` in `prod` is kept with."""
    return MATCHER[prod if kind is None or PAGE_KIND.fullmatch(kind) else kind]


def asked_page(prod, day, dvis, page, docs, exact=False):
    """The entry for `page` of the issue, then as "others" the articles its contents name as the crossword. A page
    saved already was the wrong one ("held", never tried again), so when `page` is it, a named one comes first. Marked
    "alone", as no title need name it, and "asked".
    `exact` (a "scan-N" request: the clue page facing a grid, say): that scan and no other, kept with or without a grid on it, its file named after an article no page request
    round it has taken."""
    if exact:
        return asked_scan(prod, day, dvis, page, docs)
    was = docs.get(f"{prod}/{day.isoformat()}") or {}
    found = []
    for dvi in dvis:
        e = entry(prod, dvi, sunday=day.weekday() == 6, day=day)
        found += [{k: v for k, v in o.items() if k != "others"} for o in (e, *((e or {}).get("others") or ()))
                  if o and own_entry(prod, o)]
    for dvi in dvis:
        by_page = {int(p["pageNumber"]): p["mediaRecordId"] for p in dvi.get("pageDocuments") or ()}
        arts = [a for a in articles(dvi["originalDocument"].get("articleTableOfContents"))
                if str(a["docId"]).upper() not in REJECTED_DOCS and int(a["startingPage"]) <= page]
        # An article of that page, else the nearest before it: its id only names the file.
        a = max(arts, key=lambda a: int(a["startingPage"]), default=None)
        if a and page in by_page:
            found.append({"doc": a["docId"], "title": "Crossword", "page": page, "records": [by_page[page]]})
    seen, held = {str(was.get("doc", "")).upper()}, [was["records"]] if was.get("records") else []
    out = []
    for e in found:
        if e["doc"].upper() not in seen and e["records"] not in held:
            seen.add(e["doc"].upper())
            out.append(e)
    if not out:
        return {"why": f"no page {page} to ask for but the one held"}
    out.sort(key=lambda e: e["page"] != page)  # a page asked for by number comes before a crossword named elsewhere
    return {**out[0], "how": "asked page", "alone": True, "asked": page, "held": held,
            **({"others": out[1:]} if out[1:] else {})}


def asked_scan(prod, day, dvis, page, docs):
    """The entry for scan `page` itself. Its article is the nearest at or before it that names no saved file of the
    pages round it, as a second file of one name would overwrite the first."""
    rows = [f"{prod}/{day.isoformat()}"] + [f"{prod}/{k}/{day.isoformat()}" for k in KINDS] + [
        f"{prod}/{k}-{n}/{day.isoformat()}" for k in ("page", "scan")
        for n in range(page - 3, page + 4) if (k, n) != ("scan", page)]
    used = {str((docs.get(r) or {}).get("doc", "")).upper() for r in rows} | set(REJECTED_DOCS)
    for dvi in dvis:
        by_page = {int(p["pageNumber"]): p["mediaRecordId"] for p in dvi.get("pageDocuments") or ()}
        arts = [a for a in articles(dvi["originalDocument"].get("articleTableOfContents"))
                if str(a["docId"]).upper() not in used and int(a["startingPage"]) <= page]
        if arts and page in by_page:
            a = max(arts, key=lambda a: int(a["startingPage"]))
            return {"doc": a["docId"], "title": "Crossword", "page": page, "records": [by_page[page]],
                    "how": "asked scan", "alone": True, "asked": page, "exact": True}
    return {"why": f"no scan {page} in the issue"}


def lookup(prod, day, gale, number=None, kind=None, docs=None):
    """The entry for `day`, or {"why": ...} when Gale has no such crossword.
    `kind` LISTENER_KIND: the Saturday Times' Listener article, JUMBO_KIND:
    its Jumbo cryptic, the entry marked with that kind. A contents title that is not the puzzle's own (own_title) is
    taken only when no other title, text or page is found, marked "alone"."""
    issues = gale.issues(prod, day)
    if not issues:
        return {"why": "Gale has no issue that day"}
    if kind == CONTENTS_KIND:
        keep_contents(prod, day, [gale.issue(prod, i) for i in issues])
        return {"why": "contents kept"}
    if kind and PAGE_KIND.fullmatch(kind):
        how, page = PAGE_KIND.fullmatch(kind).groups()
        return asked_page(prod, day, [gale.issue(prod, i) for i in issues], int(page),
                          load() if docs is None else docs, exact=how == "scan")
    titles, dvis, alone = [], [], None
    for i in issues:
        dvi = gale.issue(prod, i)
        dvis.append(dvi)
        if kind in KINDS:
            e = entry(prod, dvi, find=lambda ts: KINDS[kind](ts, number))
            e = e and {**e, "kind": kind}
        else:
            e = entry(prod, dvi, number, sunday=day.weekday() == 6, day=day)
            if e and number is None and not own_entry(prod, e):
                own = next((o for o in e.get("others") or () if own_entry(prod, o)), None)
                alone = alone or {**e, "alone": True}
                e = own
        if e:
            return e
        titles += [a["docTitle"] for a in articles(dvi["originalDocument"].get("articleTableOfContents"))]
    seen, docs = {}, placed() if docs is None else docs
    last = docs.get(f"{prod}/{day}") or {}
    guessed = last if last.get("gridless") and kind not in KINDS else {}
    skip = {x["page"] for x in (alone, guessed, *(guessed.get("others") or ())) if x}
    if prod == "INDA" and kind in (None, BEELZEBUB_KIND):  # its barred grid passes the previews' checks
        skip |= {int(a["startingPage"]) for dvi in dvis
                 for a in articles(dvi["originalDocument"].get("articleTableOfContents"))
                 if INDA_MAGAZINE.search(a["docTitle"])}
    look = previewed(prod, day, kind) or bool(skip) and prod in PREVIEW_PRODUCTS
    if kind not in KINDS:
        e = text_entry(prod, day, dvis, gale, docs) or (
            None if look else best_guess(prod, day, page_guess(prod, day, dvis, docs), gale))
        if e:
            return e
    if look:
        e, pages = preview_entry(prod, day, dvis, gale, docs, kind, skip=skip)
        if e:
            return e
        if alone:
            return {**alone, "previewed": pages}
        seen = {"previewed": pages, **({} if kind else {"whole": True})}
    if alone:
        return alone
    if kind == JUMBO_SOLUTION_KIND and day < SOLUTION_WINDOW_END:
        e = jumbo_solution_window(prod, day, gale)
        if e:
            return e
    if kind == JUMBO_SOLUTION_KIND:
        e = jumbo_answers_entry(prod, dvis, gale)
        if e:
            return {**e, "kind": kind}
    return {"why": NO_CROSSWORD, "guessed": True, **seen, "crosswordish": [t for t in titles if "ross" in t.lower()]}


def lookup_report(prod, day, gale, number):
    """The entry for the report on puzzle `number` of `day`, with the "day"
    of its issue, or {"why": ...}."""
    for w in range(1, REPORT_WEEKS + 1):
        for i in gale.issues(prod, day + datetime.timedelta(weeks=w)):
            e = entry(prod, gale.issue(prod, i), find=lambda titles: report(titles, number))
            if e:
                d = i["date"]  # 1YYYYMMDD
                return {**e, "day": f"{d[1:5]}-{d[5:7]}-{d[7:9]}"}
    return {"why": f"no report on No {number} in the {REPORT_WEEKS} weeks after"}


#: Gale's contents index and viewer number an issue's pages a page or two
#: off its scans (the crossword indexed on p.48 is scan 46): the scans this
#: far either side of the indexed page are tried for the grid.
NEIGHBOURS = 3


def neighbour_entries(prod, day, e, gale):
    """Entries for the single scans round entry `e`'s page, nearest first
    (the one before the indexed page first: scans run behind the index)."""
    iss = gale.issues(prod, day)
    if not iss:
        return []
    pages = {int(p["pageNumber"]): p["mediaRecordId"] for p in gale.issue(prod, iss[0]).get("pageDocuments") or ()}
    out = []
    for k in range(1, NEIGHBOURS + 1):
        for page in (e["page"] - k, e["page"] + k):
            if page % 2 and even_guess(prod, day, e):
                continue
            if page in pages and pages[page] not in e["records"]:
                out.append({**e, "page": page, "records": [pages[page]], "how": f"scan {page}: indexed p.{e['page']}"})
    return out


def download_url(prod, day, e):
    """Gale's Download (PDF) for entry `e` of `day`, as a GET."""
    _, paper, archive = PRODUCTS[prod]
    if day.weekday() == 6 and prod in SUNDAY_PAPER:
        paper = SUNDAY_PAPER[prod]
    cite = (f'"{e["title"].strip().rstrip(". ")}." {paper}, {day.day} {MONTHS[day.month - 1]} {day.year}, p. {e["page"]}. '
            f"{archive}, link.gale.com/apps/doc/{e['doc']}/{prod}?u=alberta_portal&sid=bookmark-{prod}.")
    q = urllib.parse.urlencode({"dl": e["doc"], "u": "alberta_portal", "p": prod, "recordIds": ",".join(e["records"]),
                                "citationTextJson": urllib.parse.quote(cite, safe="")})
    return f"{GALE}/callisto/BulkPDF/UBER2?{q}"


def page_url(prod, doc):
    """Gale's page for document `doc` (its citation's link.gale.com address
    lands here): the viewer a person reads it in and clicks Download from."""
    q = urllib.parse.urlencode({"p": prod, "u": "alberta_portal", "id": f"GALE|{doc}", "v": "2.1", "it": "r",
                                "sid": f"bookmark-{prod}"})
    return f"{GALE}/i.do?{q}"


def absent(prod, kind=None, docs=None):
    """{ISO date} of `prod` (its `kind`'s rows, a KINDS key) looked up by the finder in use now with no crossword
    found: no issue, or none its contents name. For the Prize Crossword (INDA_PRIZE_KIND) that is a Sunday Gale lacks:
    a text search of 1999-2005 found only dates its contents name too."""
    head = f"{prod}/{kind}/" if kind else f"{prod}/"
    return {k[len(head):] for k, e in (load() if docs is None else docs).items()
            if k.startswith(head) and len(k) == len(head) + 10 and "why" in e and not stale(prod, e)}


def load(cache=CACHE):
    """{key: entry} of `cache` as it is now, to be asked and not changed: see gale_log.rows."""
    return gale_log.rows(cache)


#: Gale's permalink for a document, the one its citation prints: opens the
#: article in the viewer in a portal session.
PERMALINK = "https://link.gale.com/apps/doc/{doc}/{prod}?u=alberta_portal&sid=bookmark-{prod}"


#: The cache files are append-only logs (SSD wear: docs.json, 19 MB, and
#: fetched.json, 3.6 MB, were rewritten whole after EVERY download, 75 GB in 23
#: h while the data grew by 4 GB). A file is the old single JSON object (the
#: snapshot, still read as before) followed by one line per later change,
#: {"_key": k, "_val": entry}; the last line for a key wins. `keep` appends one
#: line; `compact` folds the lines back into one snapshot, rarely. Read by key
#: through tools/gale_log.py, which parses only what was added.


_PLACED = {}  # cache file: (its inode, bytes read, {key: gale_log.brief of the entry})


def placed(cache=CACHE):
    """Of each found entry of load(cache) its gale_log.brief, for a lookup, which asks what page and article other dates have. Kept,
    and only the lines added since are read: the whole file took 7 s before each lookup (49 MB, 2026-12-27)."""
    try:
        st = os.stat(cache)
    except OSError:
        return {}
    ino, read, kept = _PLACED.get(str(cache), (None, 0, None))
    tail = None
    if ino == st.st_ino and read <= st.st_size:
        with open(cache, "rb") as f:
            f.seek(read)
            tail = f.read()
        if tail[:3] not in (b"", b'\n{"'):
            tail = None  # not what `keep` appends: another file's middle
    if tail is None:
        read, kept = st.st_size, gale_log.briefs(cache)
    else:
        whole = tail[:tail.rfind(b"\n") + 1]
        read += len(whole)
        for line in filter(None, map(bytes.strip, whole.splitlines())):
            try:
                row = json.loads(line)
                kept[row["_key"]] = gale_log.brief(row["_val"])
            except (ValueError, KeyError, TypeError, AttributeError):
                continue
    _PLACED[str(cache)] = (st.st_ino, read, kept)
    return kept


def keep(key, e, cache=CACHE):
    """Set `key` to `e` in `cache` by appending one line, under its own lock:
    two runs of tools/gale_fetch.py never lose each other's entries."""
    import fcntl
    cache.parent.mkdir(parents=True, exist_ok=True)
    line = "\n" + json.dumps({"_key": key, "_val": e}, sort_keys=True) + "\n"
    with open(cache.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with open(cache, "a") as f:
            f.write(line)
    if cache == CACHE and e.get("kind") in (MEPHISTO_KIND, MEPHISTO_SOLUTION_KIND):
        export_mephisto({key: e})


#: The Mephisto index entries, for a reader on another machine to check its
#: numbering against: {"entries": [{"key", "date", "kind", "doc", "title",
#: "page", "why"}]}, kind "mephisto" (the puzzle) or "mephisto-solution" (its
#: answers). Kept here on the SSD, current with every `keep`; gale_inbox's sync
#: copies it to the Mac's Media disk (publish_mephisto) when it changed.
MEPHISTO_EXPORT = CACHE.with_name("mephisto_docs.json")


def mephisto_row(key, e):
    """One export row for the index entry `e` stored under `key`."""
    return {"key": key, "date": key.rsplit("/", 1)[-1], "kind": e.get("kind"), "doc": e.get("doc"),
            "title": e.get("title"), "page": e.get("page"), "why": e.get("why")}


def export_mephisto(changed=None, cache=CACHE, out=None):
    """Write every Mephisto entry of the index to MEPHISTO_EXPORT (tmp +
    replace) when it differs from what is there; True when it did. `changed`
    ({key: entry}) merges just those entries into the existing export, so one
    `keep` costs a small file read, not a 19 MB index load; None rebuilds it
    from the index's Mephisto keys."""
    out = Path(out or MEPHISTO_EXPORT)
    try:
        rows = {r["key"]: r for r in json.loads(out.read_text())["entries"]}
    except (OSError, ValueError, KeyError, TypeError):
        rows = {}
    if changed is None:
        held = load(cache)   # its keys name the kind (gale_fetch.key)
        rows, changed = {}, dict(row for prod in PRODUCTS for kind in (MEPHISTO_KIND, MEPHISTO_SOLUTION_KIND)
                                 for row in gale_log.under(held, f"{prod}/{kind}/"))
    for k, e in changed.items():
        if e.get("kind") in (MEPHISTO_KIND, MEPHISTO_SOLUTION_KIND):
            rows[k] = mephisto_row(k, e)
    text = json.dumps({"entries": [rows[k] for k in sorted(rows)]}, indent=1, sort_keys=True) + "\n"
    try:
        if out.read_text() == text:
            os.utime(out)  # current as of now: left old, publish_mephisto rebuilt it from the 48 MB index every tick
            return False
    except OSError:
        pass
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + f".{os.getpid()}.tmp")
    tmp.write_text(text)
    os.replace(tmp, out)
    return True


def compact(cache=CACHE, min_lines=1000):
    """Fold the record lines into one snapshot (tmp + replace), once there are
    `min_lines` of them: run at startup, so a file is rewritten once a run, not
    once a download."""
    import fcntl
    cache.parent.mkdir(parents=True, exist_ok=True)
    with open(cache.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if gale_log.lines(cache) < min_lines:  # a start read 58 MB of JSON to find nothing to fold
            return False
        docs, n = gale_log.read_log(cache)  # the log itself, never its copy: this is the one place a row could be lost
        if n < min_lines:
            return False
        tmp = cache.with_suffix(".tmp")
        tmp.write_text(json.dumps(docs, indent=0, sort_keys=True))
        with open(cache, "rb") as old:
            tmp.replace(cache)
            gale_log.moved(cache, old)
    return True


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    prod, day = sys.argv[1], datetime.date.fromisoformat(sys.argv[2])
    e = lookup(prod, day, Gale())
    print(json.dumps(e, indent=1))
    if "doc" in e:
        print(download_url(prod, day, e))
