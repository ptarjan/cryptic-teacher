#!/usr/bin/env python3
"""Generate the static, crawlable half of the site.

The app is one URL of JavaScript. That is fine for solving and useless for
being found: a crawler arriving at the homepage sees a headline, a tagline and
three buttons, and leaves, because the puzzle list, the clues and every word of
the annotations are built by app.js from data it never executes deeply enough
to index. Every word of original explanation — the only thing here nobody
else has written — would be invisible.

So this writes real HTML files alongside the app:

  puzzles/<id>/index.html  one page per puzzle: every clue, its answer, its
                           definition, its wordplay breakdown and its
                           walkthrough, as text in the document.
  puzzles/index.html       the archive hub: each series, its count, its years.
  puzzles/series/<series>/index.html
                           one landing page per series: its newest puzzle,
                           the twenty before it, and every year. The page a
                           search for "guardian cryptic crossword" wants.
  puzzles/series/<series>/<year>/index.html
                           one listing per series per year, linking every
                           puzzle; the hub reaches any puzzle in two clicks.
  learn/index.html         the lesson, from tools/tutorial.html — the only place
                           it is published.
  abbreviations/index.html the glossary, on its own URL. "cryptic crossword
                           abbreviations" is a question people type, and a
                           lookup table buried a third of the way down a
                           beginner's guide cannot answer it.
  indicators/index.html    every indicator in tools/data/lexicons/indicators.json,
                           by type and by how many clues use it. "cryptic
                           crossword indicators" is the other lookup people type.
  difficulty/index.html    how the difficulty badge is worked out and checked,
                           from tools/difficulty_page.html with every number
                           filled in from tools/difficulty.py and
                           tools/data/difficulty_check.json.
  enjoyment/index.html     where the heart badge, the Nice clue mark and the Solvers'
                           pick mark come from, with charts, from
                           tools/enjoyment_page.html filled in from tools/enjoyment.py,
                           tools/nice_clue.py, tools/solver_pick.py and this build's
                           puzzles (tools/enjoyment_stats.py).
  difficulty/<band>/, enjoyment/<word>/
                           one page per rating label: its puzzles by paper.
  setters/index.html, setters/<slug>/index.html
                           every setter with setters.MIN_PUZZLES or more puzzles:
                           typical difficulty and enjoyment, then their puzzles
                           by paper (tools/setters.py decides who has a page).
  progress/index.html     what is left to do and when it will be done, for the
                           site, every known puzzle and each paper, from
                           tools/data/progress.json (tools/progress.py) with
                           this build's index as today, so filed/solved/hinted
                           are current at every deploy; known and downloaded
                           are the newest recorded night's.
  showcase/index.html      puzzles with something unusual about them: a message
                           hidden in the grid, a jigsaw, a record. Picked by
                           tools/showcase.py from facts every puzzle page's
                           render reads off its file, so it costs no extra pass.
  showcase/<slug>/index.html  one showcase section's whole list, or the top 100
                           of a ranking, linked from its section.
  sitemap.xml              a sitemap index: sitemap-recent.xml (the pages that
                           change daily and the last 60 days of puzzles) and
                           sitemap-archive-<n>.xml (every older puzzle), all
                           with real lastmod dates.

These pages are not doorways: each carries the annotation work for one specific
puzzle and exists to be read. They also cross-link back into the app with
?p=<id>, so someone who lands on an explanation can go and solve it with hints
instead — which is the point of the site.

What is deliberately NOT generated: a page per clue. Thirty clues a puzzle of
near-identical shell around two sentences of content is the exact
thin-content pattern that gets a site's whole crawl budget written off, and it
would bury the puzzle pages that are actually worth ranking.

Usage:
  python3 tools/build_seo_pages.py            # write everything
  python3 tools/build_seo_pages.py --check    # exit 1 if anything is stale
"""

import atexit
import collections
import functools
import gc
import hashlib
import html
import itertools
import json
import os
import re
import resource
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse

import app_tables  # the app's own sentence about each series
import build_abbreviations  # one glossary, rendered into every page that shows it
import clue_types  # the one list of clue types, their labels and blurbs
import difficulty  # the weights, bands and constants /difficulty/ quotes
import difficulty_check  # the held-out scorecard /difficulty/ quotes
import enjoyment  # the words /enjoyment/ explains
import enjoyment_stats  # the counts and sentences under /enjoyment/'s charts
from enjoyment_stats import listed
import nice_clue  # the rule /enjoyment/ describes
import solver_pick  # the other mark's rule and counts
import progress  # the phase history /progress/ draws
import provenance  # solution_detail(), source_url()
import renamed_ids  # the ids commits renamed, for their redirect pages
import quotes  # curl(): clue text is stored straight, shown curled
import series as series_meta  # what each series IS; see tools/series.py
import setters  # which setters have a page, and under what name
import showcase  # which puzzles /showcase/ picks, and why
from fetch_puzzle import (  # one glob, one reader for every tool
    blog_annotation, has_blog_hints, puzzle_files, puzzle_is_solved, read_puzzle_file, read_puzzle_view,
    with_blog_facts)
import puzzle_paths  # one puzzles/ for every tool
import blog_store  # sidecar_of(): the blog-facts file beside a puzzle file
import page_archive  # last build's pages, read without unpacking them all
import page_cache  # last build's puzzle pages, reused when nothing moved
import card_heads
import annotation  # ABBR_ASKED: the abbreviation lookups a page re-checks
import parallel  # the corpus across the cores
import row_cache  # solved_stub's rows, read once per file version
from stamp_assets import asset_url  # content-hashed asset URLs
# Which clue a puzzle's card shows, and how to describe it. Imported rather than
# reimplemented: the alt text has to describe the picture that was actually
# drawn, and only the generator knows which clue that was.
from make_og_card import alt_text as card_alt
from make_og_card import DEFAULT_ENTRY, DEFAULT_PUZZLE  # the site card's clue
import page_card  # the card of every page that is not a puzzle
import groups  # item_entry(): a shared head's further clues
from groups import entry_id
# Which (type, key) pairs a clue's indicators give: shared with the burn's
# indicator cover (tools/indicator_cover.py).
from indicator_keys import clue_pairs

# Every page card head() linked this run, for make_og.sh --pages to draw.
PAGE_CARDS = {}

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://cryptic.paultarjan.com"
# The numbers /puzzles/<number>/ was ever a real page at; see legacy_redirects().
BARE_NUMBER_URLS = frozenset(json.loads(
    (ROOT / "tools/data/bare_number_urls.json").read_text(encoding="utf-8"))["numbers"])

# Marker pair in index.html. The homepage is hand-written and stays that way;
# only what is between these two comments is generated, so the crawl path out
# of the homepage can be regenerated nightly without touching anything else.
NAV_START = "<!-- SEO-NAV-START (generated by tools/build_seo_pages.py) -->"
NAV_END = "<!-- SEO-NAV-END -->"


def pct(n, d):
    """n of d as a whole percent, floored: 100% only when n == d, and "<1%"
    rather than 0% when n > 0 (escaped, it lands in markup), so 245 of 246 never reads as done."""
    if not d or n <= 0:
        return "0%"
    if n >= d:
        return "100%"
    return "&lt;1%" if 100 * n < d else f"{100 * n // d}%"


@functools.lru_cache(maxsize=1 << 16)
def _esc_str(s):
    # Every attribute here is double-quoted, so an apostrophe stays itself: as
    # &#x27; they were 35 MB of the published pages.
    return html.escape(s, quote=False).replace('"', "&quot;")


def esc(s):
    # The same strings come round again and again (an answer in its heading,
    # its blocks and its walkthrough; a clue's words in its blocks and its
    # indicators), so each is escaped once.
    return _esc_str(s if type(s) is str else str(s or ""))


#: The assets a puzzle page's render asked asset() for, while one renders:
#: tools/page_cache.py checks their stamps again before it reuses the page.
_ASKED = None


def asset(rel):
    """An absolute, content-stamped URL for one of our own static files.

    Never write these out by hand. A bare URL stays identical when the image
    is redrawn, so every service that already unfurled the site keeps showing
    the old picture. The hash in the URL is what makes a corrected image reach
    someone who saw the wrong one.
    """
    if _ASKED is not None:
        _ASKED.add(rel)
    return _asset(rel)


@functools.cache       # the assets do not change while the pages are built
def _asset(rel):
    return esc(asset_url(rel, BASE + "/"))


# Setters italicise titles and foreign words. The clue text is plain and its
# italics are code-point ranges beside it (clue.italics [{at, length}]), so the
# page escapes the text and wraps exactly those ranges in <i>, the way app.js's
# markUp does.
@functools.lru_cache(maxsize=1 << 16)
def _cesc_str(s):
    return esc(quotes.curl(s))


def cesc(s):
    """esc() for words taken from a clue: stored straight, shown curled."""
    return _cesc_str(s) if type(s) is str else esc(quotes.curl(s or ""))


def clue_html_text(clue):
    text = quotes.curl(clue.get("text", ""))   # one for one, so italics offsets hold
    cuts = sorted({0, len(text)} | {p for r in clue.get("italics", ())
                                   for p in (r["at"], r["at"] + r["length"])
                                   if 0 <= p <= len(text)})
    out = []
    for a, b in itertools.pairwise(cuts):
        piece = esc(text[a:b])
        italic = any(r["at"] <= a < r["at"] + r["length"] for r in clue.get("italics", ()))
        out.append(f"<i>{piece}</i>" if italic else piece)
    if clue.get("enumeration"):
        out.append(f"{' ' if text else ''}({esc(clue['enumeration'])})")
    return "".join(out)


# The fields a puzzle is named, dated and addressed by: all a neighbour's pager
# link or a redirect page reads of it.
STUB_KEYS = ("id", "series", "number", "date", "year")


def solved_stub(path):
    """(path, stub) for a listed puzzle with every solution, else None: the
    rule fetch_puzzle.reindex() uses for hasSolutions, which decides whether
    the listing page a puzzle page links to exists.

    The raw file, not read_puzzle_view(): a stub needs only the series that
    view derives (from the id, as annotation.view_puzzle does) and the
    solutions, and viewing every annotation of ~50k files was most of the
    puzzle list's time whenever the annotation code changed."""
    p = read_puzzle_file(path)
    p = {**p, "series": series_meta.of(p)}
    if series_meta.unlisted(p["series"]) or not puzzle_is_solved(p):
        return None
    return path, {k: p[k] for k in STUB_KEYS if k in p}


def solved_stub_row(path):
    """solved_stub()'s stub alone, the row tools/row_cache.py keeps for a file:
    not its path, which is another path in another tree."""
    t = solved_stub(path)
    return t and t[1]


def puzzles():
    """[(path, stub)] for every listed puzzle with a solution, newest first.

    Stubs, not puzzles: the corpus does not fit in memory at once. Each puzzle
    is read in full again when its own page is rendered, one at a time.
    """
    files = list(puzzle_files())
    rows = row_cache.cached_map("build_seo_pages", solved_stub_row, files, roots={"solved_stub"})
    out = [(path, stub) for path, stub in zip(files, rows) if stub]
    # Chronological, matching fetch_puzzle.reindex(). Sorting on the number
    # would not be: quiptics (~1,400) sit alongside cryptics (~30,000), and
    # every quiptic would file at the end of time.
    out.sort(key=lambda t: (series_meta.puzzle_day(t[1]) or date.min,
                            t[1].get("series", "cryptic") == "cryptic",
                            t[1]["number"]), reverse=True)
    return out


# Titles and headings are built from tools/series.py rather than from a
# hardcoded "Guardian Cryptic", so a Quiptic page doesn't claim to be a cryptic
# and an Everyman page doesn't credit the wrong paper — Everyman is the
# Observer's Sunday puzzle, only syndicated onto the Guardian's site.
def kind(p):
    return series_meta.kind(p.get("series"), p["number"])


def position(p):
    """The number printed BESIDE the kind, which already names the volume.

    A book puzzle's stored number carries its volume (tools/series.py,
    volume * 1000 + position), so "Penguin Book 5 Cryptic No 5,018" would both
    name a number no book prints and say the volume twice. A feed puzzle's
    number is its position, so this is the publisher's own number there.
    """
    return series_meta.position_of(p.get("series") or "cryptic", p["number"])


def number_day(p):
    """The day a date-keyed number names (series.number_date), else None."""
    return series_meta.number_date(p.get("series") or "cryptic", p["number"])


def named(p):
    """"Guardian Penguin Book 5 Cryptic No 18" — the puzzle in full prose.
    "Canberra Times Cryptic, Monday 6 January 1992" where the number is a date."""
    pk = series_meta.paper_kind(p.get('series'), p['number'])
    if (day := number_day(p)):
        return f"{pk}, {day:%A %-d %B %Y}"
    return f"{pk} No {position(p):,}"


def display_number(p):
    """The number as a reader is shown it — "No 30,089", "Penguin book 5 No 18".

    Used where the row's series badge already names the paper: the archive
    rows. See display_number() in tools/series.py; a
    book's stored number carries its volume, and "No 5,018" names a puzzle no
    book prints.
    """
    return series_meta.display_number(p.get("series") or "cryptic", p["number"])


def publisher(p):
    # The number as well as the series: a book's paper is the BOOK's, and one
    # shelf reprints a dozen of them.
    return series_meta.publisher(p.get("series"), p["number"])


def papers(idx):
    """The papers this collection actually holds, commonest first.

    Derived rather than written out: a sentence naming the collection cannot
    be true for long if a human has to remember to update it whenever a series
    is added.
    """
    counts = {}
    for p in idx["puzzles"]:
        if p.get("hasSolutions"):
            counts[publisher(p)] = counts.get(publisher(p), 0) + 1
    names = sorted(counts, key=lambda n: (-counts[n], n))
    if len(names) < 2:
        return names[0] if names else "broadsheet"
    return ", ".join(names[:-1]) + " and " + names[-1]


def assert_names_all_papers(where, text, idx):
    """No paper may be named in site-wide copy unless all of them are.

    The mechanical form of the rule above, for the pages a human still writes
    by hand. Naming one paper is fine on a puzzle page — that page IS one
    paper's puzzle — but in copy that describes the whole collection it is a
    claim about all of it, and a wrong one the moment a second paper lands.
    """
    present = {publisher(p) for p in idx["puzzles"] if p.get("hasSolutions")}
    named = {n for n in present if n in text}
    if named and named != present:
        raise SystemExit(
            f"{where}: names {sorted(named)} but the collection also holds "
            f"{sorted(present - named)}. Copy about the whole site names every "
            f"paper in it or none of them — see papers() in build_seo_pages.py.")


def index_json():
    return json.loads((puzzle_paths.PUZZLE_DIR / "index.json").read_text(encoding="utf-8"))


def row_date(puzzle):
    """The date on an archive row, "Sat 3 Oct 2026": the app list's form, and the
    only one a row is written in (series.ROW_DATE_FMT; "1995" for a book)."""
    return datestr(puzzle, series_meta.ROW_DATE_FMT)


def datestr(puzzle, fmt="%A %-d %B %Y"):
    # The weekday is in the DEFAULT because a Guardian week has a shape — Monday
    # gentle, Friday and the Saturday prize hard — so it is a difficulty cue, not
    # trim. Callers that want a machine date (datePublished,
    # sitemap lastmod) pass an explicit fmt and are unaffected.
    #
    # A book puzzle holds a `year`, and the year is all any format prints:
    # "1995" is valid ISO 8601 for datePublished and W3C for sitemap lastmod.
    if "year" in puzzle:
        return str(puzzle["year"])
    day = series_meta.puzzle_day(puzzle)
    return day.strftime(fmt) if day else ""


def app_name():
    """What an installed icon is called, from the one place that says so.

    iOS labels a Home Screen icon with apple-mobile-web-app-title if the page has
    one, then the manifest's short_name, then <title>, and a title here is a
    sentence — "Cryptic crossword answers and explanations — Independent,
    Observer and Guardian" under an icon. So every page states it, and states it from site.webmanifest so the two
    cannot answer the question differently.
    """
    return json.loads((ROOT / "site.webmanifest").read_text(encoding="utf-8"))["short_name"]


@functools.cache
def site_card_alt():
    return card_alt(DEFAULT_PUZZLE, DEFAULT_ENTRY)


# The viewport, the same as index.html's. viewport-fit=cover is what makes iOS
# report the home indicator's height (env(safe-area-inset-bottom)); without it
# the value is 0. The home-screen app's tab bar (appnav.js, style.css) pads
# itself by that inset, so a page without it drew the bar lower than the app
# did, and tapping Learn, the one tab that opens one of these pages, made the
# tabs jump.
VIEWPORT = '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'


def head(title, description, canonical, extra="", image=None, image_alt=None):
    """The shared <head>. Kept identical to index.html's, minus the app-only bits.

    `image` is the social card. Puzzle pages pass their own — a clue out of that
    very puzzle — or the site card; every other page gets a card of its own
    title and description (tools/page_card.py), so a page nobody made a card for
    still unfurls as itself, not as a picture of somebody else's crossword clue.
    """
    if image:
        card = asset(image)
    else:
        s = page_card.spec(canonical, title, description)
        PAGE_CARDS[page_card.slug(canonical)] = s
        card = esc(f"{BASE}/{page_card.rel(canonical)}?v={s['v']}")
        image_alt = page_card.alt(title, description)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
{VIEWPORT}
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{esc(canonical)}">
<meta name="theme-color" content="#faf8f4" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#14171a" media="(prefers-color-scheme: dark)">
<link rel="icon" href="{asset("favicon.ico")}" sizes="32x32">
<link rel="icon" href="{asset("favicon.svg")}" type="image/svg+xml">
<link rel="apple-touch-icon" href="{asset("apple-touch-icon.png")}">
<meta name="apple-mobile-web-app-title" content="{esc(app_name())}">
<link rel="manifest" href="{BASE}/site.webmanifest">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Cryptic Teacher">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{card}">
<meta property="og:image:width" content="{page_card.WIDTH}">
<meta property="og:image:height" content="{page_card.HEIGHT}">
<meta property="og:image:alt" content="{esc(image_alt)}">
<meta name="twitter:card" content="summary_large_image">
{extra}<link rel="stylesheet" href="{asset("style.css")}">
<script src="{asset("reader.js")}"></script>
<script src="{asset("analytics.js")}"></script>
<script src="{asset("appnav.js")}"></script>
</head>
<body class="static-page">
"""


FOOTER_BLOCK = f"""<footer>
  <p class="muted">Clues and grids &copy; their publishers, quoted for study and
  review. The explanations and hints are this site's own.
  <a href="{BASE}/">Solve a puzzle with hints</a> &middot;
  <a href="{BASE}/puzzles/">All puzzles</a> &middot;
  <a href="{BASE}/learn/">How cryptic clues work</a> &middot;
  <a href="{BASE}/abbreviations/">Crossword abbreviations</a> &middot;
  <a href="{BASE}/indicators/">Crossword indicators</a> &middot;
  <a href="{BASE}/difficulty/">How difficulty is rated</a> &middot;
  <a href="{BASE}/enjoyment/">How enjoyment is rated</a> &middot;
  <a href="{BASE}/showcase/">Unusual puzzles</a> &middot;
  <a href="{BASE}/progress/">Progress</a> &middot;
  <a href="https://github.com/ptarjan/cryptic-teacher">Source code</a>.</p>
</footer>"""

FOOTER = FOOTER_BLOCK + """
</body>
</html>
"""


def site_url(path):
    """A crumb path made absolute. Both renderings of a crumb go through here.

    Every crumb href is absolute or page-relative, never root-relative. The
    structured data (breadcrumb_ld) and the link a crawler follows (masthead)
    both join here: one joiner, both callers, no room to disagree.
    """
    return BASE + path


def masthead(crumbs):
    """Site header plus a breadcrumb trail — the crawl path back up, and the
    thing that stops a visitor landing from search from feeling stranded."""
    parts = []
    for i, (label, href) in enumerate(crumbs):
        last = i == len(crumbs) - 1
        parts.append(f"<span aria-current=\"page\">{esc(label)}</span>" if last
                     else f"<a href=\"{esc(site_url(href))}\">{esc(label)}</a>")
    return f"""<header>
  <div class="brand">
    <a class="home-link" href="{BASE}/"><strong>Cryptic Teacher</strong></a>
    <p class="tagline">Real puzzles, real setters. Hints that teach, not spoil.</p>
  </div>
</header>
<nav class="crumbs" aria-label="Breadcrumb">{' &rsaquo; '.join(parts)}</nav>
"""


def breadcrumb_ld(crumbs):
    items = [{"@type": "ListItem", "position": i + 1, "name": label,
              **({"item": site_url(href)} if href else {})}
             for i, (label, href) in enumerate(crumbs)]
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": items}


def ld(obj):
    return ('<script type="application/ld+json">'
            + json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
            + "</script>\n")


# ---------------------------------------------------------------- puzzle page

def clue_html(e, blog_note=True, pid=None, puz=None, anchor=None):
    """One clue: text, answer, and whatever explanation exists for it.

    blog_note=False when the page says once, above the clues, that every
    explanation on it is marked up from the blog, so each clue need not.

    Un-annotated puzzles fall through to clue-and-answer only. That is thinner
    than an annotated page but it is not filler — it is the specific thing
    somebody searching "guardian cryptic 30073 answers" wants, and it is
    honestly labelled rather than padded out.

    `anchor` is the article's id when it is not the light's own: a shared
    head's further clue (alsoLeads) is item_entry()'s entry under "28-across~2",
    the id the app gives its virtual lead.
    """
    ann = e.get("annotation") or blog_annotation(e, puz) or {}
    answer = (None if ann.get("fromBlog") else ann.get("answer")) or annotation.whole_answer(e, puz) or ""  # a linked lead shows its whole answer
    num = f"{e['number']} {e['direction']}"
    # Bare elements, one line per clue: style.css styles them by position
    # under .s-list, because this runs once per clue on the site and a class on
    # each piece was the bulk of what the pages weighed.
    # The clue's own words are its heading. Most of these pages' search
    # impressions are somebody typing one clue, and a heading is what a search
    # engine matches a result's title and its jump-to link against; the
    # article's id is that link's anchor, which landing.js marks on arrival.
    # Under it, the number, the answer and the way into the solver on this
    # clue, its hint ladder ready: most search visitors cannot be told which
    # clue they came for, so every row carries it.
    bits = [f'<article id="{esc(anchor or entry_id(e))}">',
            # A clue the paper printed blank still heads its row with something.
            f'<h3>{clue_html_text(e["clue"]) or "No clue printed"}</h3>',
            f'<p><span>{esc(num)}</span>'
            + (f' <a rel="nofollow" href="{solve_url(pid, entry_id(e))}">Try with hints</a>' if pid else "")
            + '</p>']

    # A definition, type or indicators tools/letter_facts.py read off the letters are not the blogger's.
    inferred = (e.get("blog") or {}).get("inferred", ()) if ann.get("fromBlog") else ()
    # Everything that spells the answer goes in `spoiler`, closed inside one
    # <details> at the end of the clue: the text stays in the HTML for search
    # engines, a tap (no script) shows it, and a solver is not spoiled by
    # scrolling. tests/test_static_answers_hidden.py fails on any answer outside.
    spoiler = [f'<p><b>{esc(answer)}</b></p>'] if answer else []
    if ann.get("definitions"):
        kind = clue_types.labels(ann.get("type"))
        # The type is a word from the lesson ("charade", "container"), so its
        # label is the way to the lesson that defines it.
        dfns = " and ".join(f'<dfn>{cesc(d["text"])}</dfn>' for d in ann["definitions"])
        bits.append(f'<p>Definition: {dfns}'
                    + (' <i>worked out from the letters</i>' if "definitions" in inferred else "")
                    + (f' · <small><a href="{BASE}/learn/">Clue type</a>: '
                       f'{esc(kind)}</small>' if kind else "")
                    + "</p>")
    if ann.get("seeClueText"):
        # A bare "See N" light (tools/see_clue.py): the clue at N, which names it, is its only clue.
        bits.append(f'<p>This light prints only a pointer. The clue at '
                    f'{esc(ann["seeClue"].replace("-", " "))} names it: {cesc(ann["seeClueText"])}</p>')
    # One sentence on why the ANSWER means the DEFINITION — app.js's "Why
    # that's the answer" rung, minus the answer/definition repeated back at
    # the reader (both are already on the page a line up).
    prose = ann.get("explanation") or {}
    if prose.get("definitionFit"):
        spoiler.append(f'<p><em>Why it fits:</em> {esc(prose["definitionFit"])}</p>')
    blocks = ann.get("blocks") or []
    if blocks:
        rows = "".join(
            f"<li><mark>{cesc(b.get('clueFragment'))}</mark> "
            + (f"→ {esc(b['soundsLike'])} said aloud " if b.get("soundsLike") else "")
            + f"→ <b>{esc(b.get('gives'))}</b>"
            + (f" <i>{esc(b.get('note'))}</i>" if b.get("note") else "")
            # a piece tools/letter_facts.py split the answer into is not the blogger's
            + (' <i>worked out from the letters</i>' if b.get("inferred") else "")
            + "</li>" for b in blocks)
        spoiler.append(f'<p><em>Wordplay, piece by piece:</em></p><ul>{rows}</ul>')
    # The pieces in answer order, so a container's split shows too (LE + ICE + ST
    # + ER): tests/test_formula_math.js checks every such line spells the answer.
    pieces = (ann.get("assembly") or {}).get("pieces")
    if pieces and not ann.get("fromBlog"):
        spoiler.append("<p><em>Put together:</em> " + " + ".join(esc(p) for p in pieces)
                    + f" = <b>{esc(''.join(pieces))}</b></p>")
    # Skip any indicator without a written note rather than print an empty one.
    noted = [i for i in ann.get("indicators") or () if i.get("note")]
    if noted:
        rows = "".join(f'<li><mark>{cesc(i["text"])}</mark> — {esc(i["note"])}</li>' for i in noted)
        bits.append(f'<p><em>Indicators:</em></p><ul>{rows}</ul>')
    # A blog's marked indicators carry no note of their own; the app lists them
    # bare too.
    if ann.get("fromBlog") and ann.get("indicators"):
        bits.append('<p><em>Indicators:</em> '
                    + build_abbreviations.LIST_SEP.join(f'<mark>{cesc(i["text"])}</mark>' for i in ann["indicators"])
                    + (' <i>worked out from the letters</i>' if "indicators" in inferred else "")
                    + "</p>")
    if ann.get("fromBlog"):
        read = listed([name for key, name in (("definitions", "definition"), ("type", "clue type"),
                                              ("indicators", "indicators")) if key in inferred]).capitalize()
        if blog_note:
            bits.append('<p class="muted">'
                        + (f"{read} worked out from the letters, the rest marked up from the blogger\'s write-up; "
                           if read else "Marked up from the blogger\'s write-up; ")
                        + 'our own explanation is not written yet.</p>')
        elif read:
            bits.append(f'<p class="muted">{read} worked out from the letters, '
                        'not the blogger\'s.</p>')
    # The surface first, the same order and for the same reason as the app's
    # walkthrough rung: what the clue pretends to be about, then what it is doing.
    if prose.get("surface"):
        bits.append(f'<p class="s-walk"><em>What it seems to say:</em> {esc(prose["surface"])}</p>')
    if prose.get("walkthrough"):
        spoiler.append(f'<p><em>How it works:</em> {esc(prose["walkthrough"])}</p>')
    if not ann:
        # Two different silences, and telling them apart is the whole point —
        # the same split app.js makes off clue.missing. "No explanation yet"
        # promises a ladder that is coming; a clue the paper printed blank has
        # no ladder ever, because there is no clue. Say which, or the reader
        # hunts the grid for wordplay that was never printed.
        # A blank clue printed on purpose still yields its answer. Without the
        # reason the page shows an answer and no way to get to it, so the
        # hand-written clue.missingNote carries it; the annotation queue never
        # writes one, having no words to read.
        bits.append(
            '<p class="muted">This clue is redacted by the puzzle\'s own device, so there is no wordplay to explain.</p>'
            if e["clue"].get("redacted") else
            '<p class="muted">The paper printed no clue here. '
            + (esc(e["clue"]["missingNote"]) if "missingNote" in e["clue"]
               else "With no clue, there is no wordplay to explain.")
            + '</p>'
            if e["clue"].get("missing") else
            '<p class="muted">No explanation yet.</p>')
    if spoiler:
        bits.append('<details><summary>Reveal answer</summary>' + "".join(spoiler) + "</details>")
    bits.append("</article>")
    return "".join(bits)


def solve_url(pid, eid=None):
    """The app with this puzzle open, on clue eid ("21-across") when given: where
    every puzzle link a reader follows goes. /puzzles/<id>/ shows every answer;
    it is for search engines, and a reader is sent there only from the archive
    listings, which are its crawl path (homepage_nav)."""
    url = f"{BASE}/?p={pid}"
    if eid:
        number, direction = eid.split("-")
        url += f"&amp;c={number}{direction[0].upper()}"
    return url


def app_return(pid):
    """Send a reload back into the app when this tab was solving the puzzle there.

    The app keeps /puzzles/<id>/ in the address bar, because that is what gets
    copied and what previews with this page's card, so a reload lands here. The
    app sets sessionStorage "ct:app:<id>" when it opens the puzzle; crawlers and
    fresh visitors carry no flag and get this page. Only a reload or back/forward
    returns: following a link (an "answers" link from a listing) is a request
    for the write-up, flag or not. `../../` is the site root from every
    /puzzles/<id>/ page, on any host.
    """
    key = json.dumps(f"ct:app:{pid}")
    app = json.dumps(f"../../?p={pid}")
    return ("<script>try{var n=performance.getEntriesByType(\"navigation\")[0];"
            "if(n&&(n.type==\"reload\"||n.type==\"back_forward\"))"
            "if(sessionStorage.getItem(" + key + ")){"
            "var c=new URLSearchParams(location.search).get(\"c\");"
            "location.replace(" + app + "+(c?\"&c=\"+encodeURIComponent(c):\"\"))}"
            "}catch(e){}</script>\n")


def landing_script(pid):
    """landing.js, which marks the clue a search visitor came for and offers the
    rest of the crossword with hints under it. Most visitors from Google typed a
    single clue; this is the one place on the page that knows which."""
    return f'<script src="{asset("landing.js")}" data-p="{esc(pid)}" defer></script>\n'


def page_row(meta):
    """The part of a puzzle's index row that its page prints, or None without
    a row. puzzle_page() sees nothing else of the row, and page_key() hashes
    exactly this, so a stored page is reused until something it shows moves.
    The rest of the row (the difficulty index and basis, tags, the file stamp)
    moves as puzzles arrive without changing a byte of the page."""
    if not meta:
        return None
    diff = meta.get("difficulty") or {}
    band = diff.get("band")
    row = {"listing": listing_key(meta), "annotated": bool(meta.get("annotated")),
           "band": band, "percentile": diff.get("percentile") if band else None}
    if meta.get("joy"):
        row["joy"] = meta["joy"]
    if meta.get("setterFans"):
        row["setterFans"] = meta["setterFans"]
    return row


def unverified_note(paper, ours):
    """The sentence under a page whose answers a model solved (provenance.unverified):
    the prize wording only for a recent puzzle awaiting the paper's key, else that we
    have not found the printed solution, with how many of the answers the paper's own
    settle and how many a write-up gave, each counted apart."""
    p, w, k = ours["paper"], ours["writeup"], ours["ours"]
    n = p + w
    if ours["kind"] == "prize":
        return (f"This is a recent {esc(paper)} prize crossword: readers send in their solutions to win a prize, "
                "so the paper publishes the answers about a week later. Until it does, these answers are our "
                "own solve. Every one fits the letters it shares with the answers crossing it, but the paper "
                "has not confirmed them. When the official answers come out, this page switches to them.")
    if n:
        many = len(ours["blogs"]) > 1
        gave = f"{esc(' and '.join(ours['blogs']))}{' write-ups give' if many else chr(39) + 's write-up gives'}"
        if many:
            gave = f"the {gave}"
        if not w:
            who = f"The paper's own answers confirm {p} of {n + k} answers"
        elif not p:
            who = f"{gave[0].upper()}{gave[1:]} {w} of {n + k} answers"
        else:
            who = f"The paper's own answers confirm {p} of {n + k} answers and {gave} {w} more"
        return (f"{who}. The other {'one is' if k == 1 else f'{k} are'} our own solve: "
                f"{'it fits' if k == 1 else 'they fit'} the letters shared with the answers crossing "
                f"{'it' if k == 1 else 'them'}, but nothing has confirmed {'it' if k == 1 else 'them'}.")
    return (f"We haven't found the printed solution for this {esc(paper)} crossword, so these answers are our own "
            "solve. Every one fits the letters it shares with the answers crossing it, but none has been "
            "confirmed by the paper. Treat them as very likely right, not certain.")


def puzzle_page(puz, meta, prev_p, next_p):
    row = page_row(meta)
    del meta  # every read of the index row goes through page_row()
    setter = puz.get("setter") or ""
    what = kind(puz)                  # "Cryptic", "Quiptic", "Everyman"
    paper = publisher(puz)            # "Guardian", "Observer"
    pretty = f"{position(puz):,}"
    pk = series_meta.paper_kind(puz.get("series"), puz["number"])
    when = datestr(puz)
    # A date-keyed number (the Canberra Times) is named by its day:
    # "No 920,106" is a date with thousands separators.
    day = number_day(puz)
    dw = f"{day:%A %-d %B %Y}" if day else ""
    annotated = row and row["annotated"]
    # The page lives at its ID, not its number: two papers can reach the same
    # number and would then want the same directory. The bare-number URL still
    # works — legacy_redirects() keeps one at every number that was ever a page.
    canonical = f"{BASE}/puzzles/{puz['id']}/"

    # "Everyman Crossword No 4,096 by Everyman" is the setter's pseudonym said
    # twice. Where the series name IS the byline — the Observer has kept Everyman
    # anonymous since 1945 — the attribution is already in the title, so drop it.
    # Also empty when the source shipped no byline at all — a null setter.
    by = "" if not setter or setter == what else f" by {setter}"

    # Paper and number first, then "answers": searches are "guardian 30111",
    # "times crossword 29653", "everyman 4170 answers", so the identifier is the
    # paper and its number as typed (no thousands comma), and the intent word
    # follows it rather than trailing behind "Crossword No". The setter stays
    # wherever there is one, because setter names get searched; that costs the
    # characters "clue by clue" spends where there is no setter.
    # "explained" is a claim about the page. An un-annotated page prints the
    # answers and no wordplay, so its title stops at "answers": a title that
    # promises a walkthrough the page has not got earns the click once and the
    # bounce every time after.
    lead = "answers explained" if annotated else "answers"
    num = str(position(puz))
    # Most of a puzzle page's search impressions are one clue's own words, not
    # its number (Search Console, Oct 2026), and the title cannot match those;
    # "every clue" is what tells that searcher their clue is on the page.
    title = (f"{pk}, {dw} – {lead}" + (f" – crossword{by}" if by else "") if day
             else f"{pk} {num} {lead} – crossword{by}" if by
             else f"{pk} {num} {lead} – every clue, with hints" if annotated
             else f"{pk} {num} {lead} – full crossword solution")
    # The snippet leads with the same promise for the same reason, and still says
    # which of the three pages this is: explained clue by clue, marked up from a
    # blog's write-up, or answers only.
    # The kind keeps its capitals ("Penguin Book 5 Cryptic"): it is a name.
    # The short day ("Mon 19 Oct 2026") keeps the hint sentence inside the
    # ~155 characters a result shows.
    short = datestr(puz, series_meta.ROW_DATE_FMT)
    full = (f"{pk}, {dw}{by}" if day else
            f"{pk} {num}{by}" + (f" ({short})" if short else ""))
    blog = puz.get("blog") if has_blog_hints(puz) else None
    # The hint sentence is what an answers-only site cannot offer, said to the
    # searcher who typed one clue: every clue row links to the app's ladder,
    # which stops short of the answer until asked.
    desc = (f"Every answer to {full}, with each clue's definition and wordplay explained, "
            "or a hint that stops short of the answer."
            if annotated else
            f"Every answer to {full}, with the definitions and wordplay marked up "
            f"from the {blog['name']} write-up." if blog else
            f"Every answer to {full}. Answers only for now: the clue-by-clue "
            "explanations are not written yet.")

    if row:
        ls, ly = row["listing"]        # the listing page this puzzle is on
    crumbs = [("Cryptic Teacher", "/"), ("Puzzles", "/puzzles/"),
              *([(series_name(ls), series_path(ls)), (ly, listing_path(ls, ly))]
                if row else []),
              (dw or f"No {pretty}", "")]

    across = [e for e in puz["entries"] if e["direction"] == "across"]
    down = [e for e in puz["entries"] if e["direction"] == "down"]
    across.sort(key=lambda e: e["number"])
    down.sort(key=lambda e: e["number"])
    first_eid = entry_id((across + down)[0]) if across + down else None

    facts = [f"Set by: <strong>{setter_link(setter)}</strong>"] if setter else []
    if when:
        facts.append(f"Published: <strong>{esc(when)}</strong>")
    if row and row["band"]:
        pct = row["percentile"]
        extra = f" ({harder_than(pct)})" if pct is not None else ""
        # A band is a word this site made up the meaning of, and a puzzle page is
        # where most people meet it first — arrived at from a search, having
        # never seen the archive index that explains it. So the label is the
        # link to that explanation rather than leaving "Brutal" to read as a
        # fact about the crossword.
        facts.append(f'<a href="{BASE}/difficulty/">Difficulty</a>: '
                     f'{diff_badge(row["band"])}{esc(extra)}')
    if row and row.get("joy"):
        facts.append(f'<a href="{BASE}/enjoyment/">Enjoyment</a>: {joy_badge(row["joy"])}')
    elif row and row.get("setterFans"):
        facts.append(f'<a href="{BASE}/enjoyment/#setter-fans">Enjoyment</a>: {setter_fans_badge(row["setterFans"])}'
                     f' {esc(setter_fans_said(row["setterFans"]))}')
    facts.append(f'Grid: <strong>{puz["dimensions"]["cols"]}&times;'
                 f'{puz["dimensions"]["rows"]}</strong> squares')

    # The neighbours are this puzzle's own series (see series_neighbours); the
    # link names the paper all the same, since a book shelf spans volumes.
    nav = []
    if prev_p:
        nav.append(f'<a rel="prev" href="{BASE}/puzzles/{prev_p["id"]}/">'
                   f'&larr; Newer: {esc(named(prev_p))}</a>')
    if next_p:
        nav.append(f'<a rel="next" href="{BASE}/puzzles/{next_p["id"]}/">'
                   f'Older: {esc(named(next_p))} &rarr;</a>')
    if row and nav:
        nav.append(f'<a href="{site_url(series_path(ls))}">All {esc(series_name(ls))} puzzles</a>')

    article_ld = {
        "@context": "https://schema.org", "@type": "Article",
        # No "description": it would be the meta description a second time.
        "headline": title, "url": canonical,
        "author": {"@type": "Person", "name": "Paul Tarjan", "url": "https://paultarjan.com/"},
        "isAccessibleForFree": True,
        "about": {"@type": "Game", "name": f"{pk} Crossword" + (f", {dw}" if day else f" No {pretty}")},
    }
    if datestr(puz):
        article_ld["datePublished"] = datestr(puz, "%Y-%m-%d")

    body = [
        masthead(crumbs),
        "<main class=\"static-main\">",
        f"<h1>{pk} Crossword" + (f", {dw}" if day else f" No {pretty}") + "</h1>",
        f'<p class="s-facts">{build_abbreviations.LIST_SEP.join(facts)}</p>',
        *(f'<p class="s-reprint">Reprinted in the {esc(series_meta.publisher(r["series"], r["number"]))}'
          f' as No {r["number"]:,}' + (f', {date.fromisoformat(r["date"]):%A %-d %B %Y}' if r.get("date") else "")
          + '.</p>' for r in puz.get("source", {}).get("reprintedIn", ())),
        # The same words as every clue row's link, so the page has one way in,
        # and like them it names a clue (the first), which is what brings the
        # app's hint panel up ready on a phone.
        f'<p class="s-cta"><a class="cta" rel="nofollow" href="{solve_url(puz["id"], first_eid)}">Try with hints '
        f'&rarr;</a> <span class="muted">a nudge at a time, the answer only if you ask</span></p>',
    ]
    # A page that prints answers has to say where the answers came from. For a
    # prize puzzle solved here before the paper published its key, the answers
    # below are a machine's — right or wrong, and searchable either way, so the
    # claim gets qualified in the page itself rather than only in the data.
    ours = provenance.unverified(puz)
    if ours and ours["kind"] == "never" and not ours["paper"] + ours["writeup"]:
        # A reprint no job can fetch a key for. Promising official answers "as
        # soon as those appear" would be a promise nothing keeps: the book prints
        # its solutions only as answer-grid images, and it names no puzzle
        # number or date to look a key up by. Say that instead.
        body.append(
            '<p class="unofficial-note">These answers are our own solve. Every one fits the '
            "letters it shares with the answers crossing it, but none has been checked against "
            f"an official list of answers. The book that reprinted this {paper} crossword prints "
            "its solutions only as pictures of filled-in grids, with no puzzle number or date to "
            "match them by. Treat these answers as very likely right, not certain.</p>")
    elif ours:
        # Worded as the app's unverifiedNote() is (app-picker.js).
        body.append(f'<p class="unofficial-note">{unverified_note(paper, ours)}</p>')
    if annotated:
        body.append(
            "<p>Every clue is below with its answer and how it works, each behind a <em>Reveal answer</em> tap. A cryptic clue has two "
            "parts: a <strong>definition</strong>, an ordinary meaning of the answer at the "
            "start or end of the clue, and <strong>wordplay</strong>, a second route to the "
            "same letters. <em>Indicators</em> are the words that say what to do with the "
            "letters, such as rearrange them or turn them backwards. Each clue also says "
            "<em>what it seems to say</em>, the innocent sentence it pretends to be.</p>")
        types = type_key(puz)
        if types:
            body.append("<p>The clue types in this puzzle:</p><ul class=\"s-types\">"
                        + "".join(f"<li>{esc(t)}</li>" for t in types) + "</ul>")
        body.append(
            f'<p>Want to solve it first? <a rel="nofollow" href="{solve_url(puz["id"])}">Open it in the '
            "solver</a>: it gives the same explanation one hint at a time, so you see only "
            "as much as you need.</p>")
    else:
        body.append(
            "<p>Here is the answer to every clue, each behind a <em>Reveal answer</em> tap. The explanations for this puzzle are not "
            f'written yet; we add them a few puzzles at a time. <a href="{BASE}/puzzles/">All '
            "puzzles</a> are listed by paper and year, and the ones marked <strong>full "
            "hints</strong> are explained clue by clue.</p>")
    source_url = provenance.source_url(puz)
    if source_url:
        # Link text is the host we actually fetched from, not a hardcoded
        # "theguardian.com" — the Independent's puzzles come from somewhere else
        # entirely, and crediting the wrong site is worse than not crediting one.
        host = re.sub(r"^www\.", "", urlparse(source_url).netloc)
        body.append(f'<p class="muted small-note">Original puzzle: '
                    f'<a href="{esc(source_url)}" rel="nofollow">{esc(host)}</a></p>')

    # A page with none of our own explanations says once that what it shows
    # is the blog's, rather than on each of its thirty clues.
    blog_only = (not any(e.get("annotation") for e in across + down)
                 and any(e.get("blog") for e in across + down))
    if blog_only:
        facts = [e.get("blog") or {} for e in across + down]
        read = listed([name for name, hit in (
            ("definitions", any("definitions" in f.get("inferred", ()) for f in facts)),
            ("pieces", any(b.get("inferred") for f in facts for b in f.get("blocks", ()))),
            ("indicators", any("indicators" in f.get("inferred", ()) for f in facts))) if hit])
        body.append('<p class="muted small-note">The definitions, pieces and indicators '
                    "below are marked up from the "
                    + (f"{esc(blog['name'])} write-up" if blog and blog.get("name")
                       else "blogger\'s write-up")
                    + (f", but for the {read} worked out from the letters" if read else "")
                    + "; our own explanations are not written yet.</p>")
    for label, entries in (("Across", across), ("Down", down)):
        body.append(f'<section class="s-list"><h2>{label}</h2>')
        for e in entries:
            body.append(clue_html(e, blog_note=not blog_only, pid=puz["id"], puz=puz))
            # a light that heads more than one printed clue lists the others straight after it
            body.extend(clue_html(groups.item_entry(e, k), blog_note=not blog_only, pid=puz["id"], puz=puz,
                                  anchor=f"{entry_id(e)}~{k + 2}")
                        for k in range(len(e.get("alsoLeads") or [])))
        body.append("</section>")

    if nav:
        body.append(f'<nav class="s-pager">{" ".join(nav)}</nav>')
    body.append("</main>")

    # This puzzle's own social card, if one has been rendered. Existence on disk
    # is the condition rather than "is it annotated", because the page must not
    # advertise an image that isn't there — and asset() would fail on it anyway,
    # having nothing to hash.
    # And a card needs its alt: a PNG left on disk by an earlier build, for a
    # puzzle none of whose clues can carry a card now (card_alt is None), is
    # stale, so the page takes the site card rather than an image without alt.
    alt = card_alt(puz["id"], puz=puz) if (ROOT / f"og/{puz['id']}.png").exists() else None
    if alt:
        card = f"og/{puz['id']}.png"
    else:
        card, alt = "og.png", site_card_alt()

    return (head(title, desc, canonical,
                 app_return(puz["id"]) + landing_script(puz["id"]) + ld(article_ld) + ld(breadcrumb_ld(crumbs)),
                 card, alt)
            + "\n".join(body) + "\n" + FOOTER)


# ------------------------------------------------------------------ hub page

LABEL_KINDS = {"diff": "difficulty", "joy": "enjoyment"}


def label_url(kind, word):
    """The page for one label: /difficulty/gentle/, /enjoyment/loved/."""
    return f"{BASE}/{LABEL_KINDS[kind]}/{esc(word.lower())}/"


def rating_badge(kind, word, link=True):
    """A difficulty band (kind "diff") or an enjoyment word ("joy"), the ONE way
    any page draws one: the outlined pill the app's ratingBadge() draws, its
    colour fixed per label by style.css, linking to the page for that label.
    `link=False` where the badge already sits inside a link or a button. Nothing
    for no label. Every use goes through here (tests/test_rating_badges.py)."""
    if not word:
        return ""
    w = esc(word.lower())
    cls = f"badge {kind} {kind}-{w}"
    if link:
        return f'<a class="{cls}" href="{label_url(kind, word)}">{w}</a>'
    return f'<span class="{cls}">{w}</span>'


def diff_badge(band, link=True):
    """A difficulty band as a rating_badge()."""
    return rating_badge("diff", band, link)


def joy_badge(word, link=True):
    """How much solvers enjoyed a puzzle (tools/enjoyment.py) as a rating_badge()."""
    return rating_badge("joy", word, link)


def setter_fans_said(fans):
    """What the dashed "setter usually liked" pill means, the one way every page says it
    (the app's setterFansBadge() tooltip says it the same way)."""
    liked, rated = fans
    return (f"Nobody has rated this puzzle. Solvers loved or liked {liked} of the {rated} puzzles by this "
            "setter that they rated. That is a forecast from who set it, not a rating.")


def setter_fans_badge(fans):
    """The dashed pill for an unrated puzzle whose setter's puzzles solvers mostly loved or liked
    (tools/enjoyment.py setter_fans); its colour and dashes are style.css's."""
    return f'<span class="badge setter-fans" title="{esc(setter_fans_said(fans))}">setter usually liked</span>'


def harder_than(pct):
    """A difficulty percentile in words, the one way every page says it. The
    app's difficultyBadge() tooltip says it the same way."""
    return f"harder than {pct}% of rated puzzles here"


def series_badge(series, setter=""):
    """A series' pill, as the app's seriesChip() draws it: the paper, and the
    setter as a second segment when there is one (and it is not the paper's
    own name said twice)."""
    name = series_meta.badge(series)
    if not setter or setter.lower() == name.lower():
        return f'<span class="badge series">{esc(name)}</span>'
    return (f'<span class="badge series has-setter"><span class="series-name">{esc(name)}</span>'
            f'<span class="series-setter"><span class="sr-only">, set by </span>{esc(setter)}</span></span>')


def hub_row(p, note=None):
    """One archive row. Every listing page is made of these and nothing else.
    With `note` it is a showcase row: what is unusual about the puzzle takes
    the place of the hints badges, which say nothing about why it was picked.
    The row opens the puzzle in the app; an archive row adds a small link to
    its answer page, which is how a crawler reaches every one (homepage_nav)."""
    d = p.get("difficulty") or {}
    when = row_date(p)
    # The date column carries the date on every row. A date-keyed paper prints
    # no number, so its title slot names the publisher instead ("Canberra
    # Times", series.date_numbered()), as pickerRow in app.js does.
    title = (series_meta.date_numbered()[p.get("series")] if number_day(p)
             else display_number(p))
    badge = (diff_badge(d["band"], False) if d.get("band") else "") + joy_badge(p.get("joy"), False)
    # The app's hintsBadge() in the same words: ours, a blog's (the index's
    # `blog`, see has_blog_hints), or none.
    hints = ('<span class="badge full">full hints</span>' if p.get("annotated")
             else f'<span class="badge auto blog">hints via {esc(p["blog"])}</span>' if p.get("blog")
             else '<span class="badge auto">answers only</span>')
    # Same coverage axis as the hints badge, same neutral colour — see
    # sourceBadge() in app.js.
    ours = (f'<span class="badge auto">{"a few unverified answers" if p["solutionsUnofficial"] == "few" else "unverified answers"}</span>'
            if p.get("solutionsUnofficial") else "")
    if note is not None:
        hints, ours = (f'<span class="badge feature">{esc(note)}</span>' if note else ""), ""
    # Every row is badged, because the numbers alone ("No 1,393" among the
    # 30,000s) don't explain themselves and an unbadged row reads as one we
    # forgot rather than as the default. Mirrors seriesBadge() in app.js.
    series = series_badge(p.get("series") or "cryptic", p.get("setter") or "")
    # An archive row's own link is the canonical answer page, which is what a
    # crawler should follow and index; a small nofollow link opens the app. A
    # showcase row (note) is a reader page and opens the app directly.
    answers = ("" if note is not None else
               f'<a class="p-answers" rel="nofollow" href="{solve_url(p["id"])}">solve</a>')
    main = solve_url(p["id"]) if note is not None else f'{BASE}/puzzles/{p["id"]}/'
    return (f'<li><a href="{main}">'
            f'<span class="p-num">{esc(title)}</span>'
            f'<span class="p-meta">{esc(when)}</span>'
            f'<span class="p-tags">{series}{badge}{hints}{ours}</span></a>{answers}</li>')


# The archive is one page per series per year, under /puzzles/series/, and the
# hub only links to those: a single list of every puzzle would run to megabytes.
# A year of the busiest series is ~315 rows, about 100 KB.
# "series" is not a puzzle id, bare number or legacy id, so it cannot collide.
UNDATED = "undated"


def type_key(puz):
    """The clue types this puzzle uses, each with its clue_types blurb, in the
    order the types first appear. A clue's "Clue type: charade" is a word
    from the lesson, and a reader from a search has not had it."""
    seen = {}
    for e in puz["entries"]:
        for t in (e.get("annotation") or {}).get("type") or ():
            seen.setdefault(t, clue_types.TYPES[t]["blurb"])
    return list(seen.values())


@functools.cache
def series_blurbs():
    """{series: the app's sentence about it}, read from app.js once per run."""
    return app_tables.series_blurbs()


def series_blurb(series, ps, books_listed=True):
    """The app's sentence about a series, as HTML, for a page listing the puzzles ps.

    A books page lists which books its puzzles came out of, read off ps itself:
    the registry also holds books not acquired yet. The all-puzzles page,
    with books_listed False, gives only how many.
    """
    text = series_blurbs().get(series)
    para = f"<p>{esc(text)}</p>" if text else ""
    if not series_meta.is_book(series):
        return para
    rows = {}
    for p in ps:
        row = series_meta.book_row(series, p["number"])
        rows[row["book_index"]] = row["title"]
    titles = [rows[i] for i in sorted(rows)]
    if not books_listed:
        return para + f"<p>From {len(titles)} book{'s' if len(titles) != 1 else ''}.</p>"
    return para + '<ul class="s-books">' + "".join(f"<li>{esc(t)}</li>" for t in titles) + "</ul>"


def series_name(series):
    if series_meta.is_book(series):
        return "Crossword books"      # kind and publisher are each book's own
    return series_meta.paper_kind(series)


def listing_key(p):
    """(series, year) of the listing page a puzzle is on; year may be UNDATED."""
    return (p.get("series") or "cryptic",
            datestr(p, "%Y") or UNDATED)


def listing_path(series, year):
    return f"/puzzles/series/{series}/{year}/"


def series_path(series):
    return f"/puzzles/series/{series}/"


def reprint_rows(idx):
    """A row per reprint (the index's `reprints`) whose original has answers:
    the original's row under the reprinting paper's series, number, date (or
    a book's year) and name, so it lists under that paper and links to the
    original's pages."""
    by_id = {p["id"]: p for p in idx["puzzles"]}
    return [{**{k: v for k, v in by_id[r["reprintOf"]].items() if k not in ("date", "year")},
             **{k: r[k] for k in ("series", "number", "date", "year", "name") if k in r}}
            for r in idx.get("reprints", ())
            if by_id.get(r["reprintOf"], {}).get("hasSolutions")]


def listings(idx):
    """{series: {year: [rows' puzzles, newest first]}}, busiest series first,
    newest year first, undated last. A reprinting paper is listed by its
    reprint rows, each in its place by the index's order (newest day, then the
    cryptic, then highest number), so a book's reprint sits at its number."""
    out = {}
    rows = idx["puzzles"] + reprint_rows(idx)
    rows.sort(key=lambda p: (series_meta.puzzle_day(p) or date.min,
                             (p.get("series") or "cryptic") == "cryptic", p["number"]),
              reverse=True)
    for p in rows:
        if p.get("hasSolutions"):
            s, y = listing_key(p)
            out.setdefault(s, {}).setdefault(y, []).append(p)
    order = sorted(out, key=lambda s: (-sum(map(len, out[s].values())), s))
    return {s: dict(sorted(out[s].items(),
                           key=lambda kv: (kv[0] != UNDATED, kv[0]), reverse=True))
            for s in order}


# The badges and the difficulty scale, said once in words. Every listing page
# carries it: a reader arriving from a search lands there, not on the hub.
BADGE_KEY = ("<strong>full hints</strong>: every clue explained. "
             "<strong>hints via</strong> a blog: definitions and wordplay marked up from that "
             "blog's write-up, our own explanations not written yet. "
             "<strong>answers only</strong>: answers now, no explanations yet. "
             "<strong>unverified answers</strong>: our own solve, not confirmed by the "
             "paper (a recent prize puzzle's are confirmed when the paper prints its key); "
             "<strong>a few unverified answers</strong>: all but one or two confirmed. Difficulty runs <strong>gentle</strong>, <strong>moderate</strong>, "
             f'<strong>tough</strong>, <strong>brutal</strong> (<a href="{BASE}/difficulty/">'
             'how difficulty is rated</a>). What solvers said makes some puzzles '
             "<strong>loved</strong>, <strong>liked</strong>, <strong>average</strong> or <strong>mixed</strong> "
             f'(<a href="{BASE}/enjoyment/">how enjoyment is rated</a>).')


STRIP_BINS, STRIP_MIN = 20, 10


def difficulty_strip(name, ps):
    """Where a series' rated puzzles fall on the site-wide difficulty
    percentile: one bar per twentieth, coloured by the band most of its puzzles
    in that bar carry, scaled to the series' own tallest bar so it shows shape
    and never size, with the median puzzle marked. Every series is drawn on the
    same 0-100 axis, so they compare down the page. Empty for a series with
    fewer than STRIP_MIN rated puzzles, too few for a shape."""
    rated = sorted((d["percentile"], d["band"]) for p in ps
                   if (d := p.get("difficulty") or {}).get("percentile") is not None
                   and d.get("band"))
    if len(rated) < STRIP_MIN:
        return ""
    bins = [{} for _ in range(STRIP_BINS)]
    for pct, band in rated:
        b = bins[min(int(pct * STRIP_BINS / 100), STRIP_BINS - 1)]
        b[band] = b.get(band, 0) + 1
    top = max(sum(b.values()) for b in bins)
    W, H, step = 300, 24, 300 / STRIP_BINS
    body = [f'<line class="axis" x1="0" y1="{H + .5}" x2="{W}" y2="{H + .5}"/>']
    for i, b in enumerate(bins):
        if b:
            h = H * sum(b.values()) / top
            band = max(b, key=b.get)
            body.append(f'<rect class="band diff-{esc(band.lower())}" x="{i * step + .5:.1f}" '
                        f'y="{H - h:.1f}" width="{step - 1:.1f}" height="{h:.1f}"/>')
    med_pct, med_band = rated[len(rated) // 2]
    x = W * med_pct / 100
    body.append(f'<line class="median" x1="{x:.1f}" y1="0" x2="{x:.1f}" y2="{H + 4}"/>'
                f'<text x="0" y="{H + 15}">easier</text>'
                f'<text x="{W}" y="{H + 15}" text-anchor="end">harder</text>')
    band = med_band.lower()
    label = f"{name}: its typical puzzle is {band}, {harder_than(med_pct)}."
    return (f'<figure class="chart strip"><svg viewBox="0 -2 {W} {H + 19}" role="img" '
            f'aria-label="{esc(label)}">{"".join(body)}</svg>'
            f'<figcaption>Typical puzzle {diff_badge(band)}, {harder_than(med_pct)}.'
            '</figcaption></figure>')


def hub_page(idx):
    who = papers(idx)                 # "Guardian, Independent and Observer"
    n_all = sum(1 for p in idx["puzzles"] if p.get("hasSolutions"))
    title = "Cryptic crossword answers and explanations, by paper and year"
    desc = (f"Answers to cryptic crosswords from the {who}, sorted by paper "
            "and year. Many are explained clue by clue: the definition, the wordplay and "
            "how they fit together.")
    canonical = f"{BASE}/puzzles/"
    crumbs = [("Cryptic Teacher", "/"), ("Puzzles", "")]

    sections = []
    for s, years in listings(idx).items():
        every = [p for ps in years.values() for p in ps]
        links = year_links(s, years)
        sections.append(
            f'<section class="s-series" id="{esc(s)}">'
            f'<h2><a href="{site_url(series_path(s))}">{esc(series_name(s))}</a> '
            f'{series_badge(s)}</h2>'
            + series_blurb(s, every, books_listed=False)
            + difficulty_strip(series_name(s), every)
            + '<p class="muted">Pick a year:</p>'
            f'<p class="s-years">{links}</p></section>')

    list_ld = {"@context": "https://schema.org", "@type": "CollectionPage",
               "name": title, "url": canonical, "description": desc}

    body = [
        masthead(crumbs),
        '<main class="static-main">',
        "<h1>Cryptic crossword answers and explanations</h1>",
        f"<p>All {n_all:,} puzzles on this site, sorted by paper and year. Pick a year to see "
        "its puzzles.</p>",
        f'<p class="muted small-note" id="difficulty">{BADGE_KEY} Difficulty compares each '
        "puzzle with the others on this site, from its grid, clues and answers. Under each "
        "paper, the bars show where its rated puzzles fall from easiest to hardest, coloured "
        "by band, and the line marks its middle puzzle. "
        f'New to cryptic crosswords? <a href="{BASE}/learn/">Start with how the clues work</a>.</p>',
        *sections,
        "</main>",
    ]
    return head(title, desc, canonical, ld(list_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join(body) + "\n" + FOOTER


def hub_link():
    """The way back to /puzzles/ from a series' pages, in the footer's words."""
    return f'<a href="{BASE}/puzzles/">All puzzles</a>'


def year_links(series, years):
    """A series' years as links, each with its puzzle count: the one way the
    hub and the series page list them."""
    return build_abbreviations.LIST_SEP.join(
        f'<a href="{site_url(listing_path(series, y))}">{esc(y)}</a> ({len(ps):,})'
        for y, ps in years.items())


def listing_page(series, year, ps, prev_year, next_year):
    """One series' puzzles for one year, newest first."""
    name = series_name(series)
    label = f"{name}, {year}" if year != UNDATED else f"{name}, undated"
    explained = sum(1 for p in ps if p.get("annotated"))
    blogged = sum(1 for p in ps if p.get("blog"))
    # The searches that find a year page are mostly one puzzle's number
    # ("times quick cryptic 3443"), so the title and snippet say which numbers
    # the year holds, as typed: no thousands comma. A book's or a date-keyed
    # paper's number is not one anybody types, so those keep the year alone.
    nums = ([] if series_meta.is_book(series) or any(number_day(p) for p in ps)
            else sorted(position(p) for p in ps))
    span = ("" if not nums else f"No {nums[0]}" if nums[0] == nums[-1]
            else f"Nos {nums[0]}–{nums[-1]}")
    lead = ("answers explained" if explained == len(ps)
            else "answers and explanations" if explained or blogged else "answers")
    title = (f"{name} {year if year != UNDATED else 'undated'}: {span}, {lead}" if span
             else f"{name} {year} — crossword {lead}" if year != UNDATED
             else f"{name}, undated — crossword {lead}")
    # How many are explained is counted, not claimed: a year of answers-only
    # puzzles must not promise wordplay in its search snippet.
    # No counts either way: a search snippet never quotes the archive's size.
    ours = ("Every one is explained clue by clue, with hints that stop short of the answer."
            if explained == len(ps) else
            "Some are explained clue by clue." if explained else "")
    theirs = ("" if not blogged else
              "Every one has hints marked up from a solving blog's write-up."
              if blogged == len(ps) else
              "Some have hints marked up from a solving blog's write-up.")
    # The range first, then the newest day, because a current year's page is
    # found by people solving this week's; last the hint ladder, which a page
    # of bare answers elsewhere cannot offer, where every puzzle has one (ours).
    # A past year's last day says nothing a reader wants: this year's only.
    when = row_date(ps[0]) if year == str(london_today().year) else ""   # ps is newest first
    which = ("" if not nums else
             f", No {nums[0]}" if nums[0] == nums[-1] else f", No {nums[0]} to No {nums[-1]}")
    desc = (f"{name} crosswords"
            + (f" from {year}" if year != UNDATED else " with no publication date")
            + (f"{which}, latest {when}" if which and when else which or " on this site")
            + ", with the answer to every clue. "
            + (" ".join(filter(None, (ours, theirs))) or "Explanations are not written yet."))
    path = listing_path(series, year)
    canonical = site_url(path)
    crumbs = [("Cryptic Teacher", "/"), ("Puzzles", "/puzzles/"),
              (name, series_path(series)), (year, "")]
    nav = []
    if prev_year:
        nav.append(f'<a rel="prev" href="{site_url(listing_path(series, prev_year))}">'
                   f'&larr; {esc(prev_year)}</a>')
    if next_year:
        nav.append(f'<a rel="next" href="{site_url(listing_path(series, next_year))}">'
                   f'{esc(next_year if next_year != UNDATED else "Undated")} &rarr;</a>')
    list_ld = {"@context": "https://schema.org", "@type": "CollectionPage",
               "name": title, "url": canonical, "description": desc}
    body = [
        masthead(crumbs),
        '<main class="static-main">',
        f"<h1>{esc(label)}</h1>",
        series_blurb(series, ps),
        difficulty_strip(label, ps),
        f'<p>{len(ps):,} puzzle{"s" if len(ps) != 1 else ""}, newest first. {hub_link()}.</p>',
        f'<p class="muted small-note">{BADGE_KEY}</p>',
        f'<ul class="s-index">{"".join(hub_row(p) for p in ps)}</ul>',
        *([f'<nav class="s-pager">{" ".join(nav)}</nav>'] if nav else []),
        "</main>",
    ]
    return head(title, desc, canonical, ld(list_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join(body) + "\n" + FOOTER


RECENT = 20


def london_today():
    """Today where the papers print. "Today's" on a series page means the
    puzzle is dated the day the page was built, in the papers' own timezone."""
    from zoneinfo import ZoneInfo
    return datetime.now(ZoneInfo("Europe/London")).date()


def series_page(series, years, today):
    """One series' landing page, /puzzles/series/<series>/: its newest puzzle
    first, then the ones before it, then every year.

    The searches it answers are "guardian cryptic crossword" and its kin, which
    want today's puzzle, so the title names it: "Guardian Cryptic crossword
    answers – today's No 30126 by Brummie". "Today's" only when the newest
    puzzle is dated today, else "latest"; "explained" only when it is. A book
    shelf has no newest puzzle, so its page is the blurb and the years.
    """
    name = series_name(series)
    every = [p for ps in years.values() for p in ps]
    canonical = site_url(series_path(series))
    crumbs = [("Cryptic Teacher", "/"), ("Puzzles", "/puzzles/"), (name, "")]
    latest = every[0] if not series_meta.is_book(series) and every[0].get("date") else None
    links = year_links(series, years)
    blurb = series_blurb(series, every)
    heading = name if series_meta.is_book(series) else f"{name} crossword answers"
    body = [masthead(crumbs), '<main class="static-main">', f"<h1>{esc(heading)}</h1>"]
    if latest:
        day = series_meta.puzzle_day(latest)
        ended = series_meta.is_ended(series)
        which = "last" if ended else "today's" if day == today else "latest"
        lead = "answers explained" if latest.get("annotated") else "answers"
        setter = latest.get("setter") or ""
        by = f" by {setter}" if setter and setter != kind(latest) else ""
        nd = number_day(latest)
        ident = f", {nd:%A %-d %B %Y}" if nd else f" No {position(latest)}"
        title = f"{name} crossword {lead} – {which}{ident}{by}"
        desc = (f"{which.capitalize()} {name} crossword{ident}{by}"
                + ("" if nd else f", {datestr(latest)}")
                + (", with every answer and each clue's definition and wordplay explained."
                   if latest.get("annotated") else ", with every answer.")
                + " Earlier puzzles are listed below, newest first, and by year.")
        body += [
            *([f'<p class="muted">This series has ended: No {series_meta.meta(series)["lastIssue"]:,} was its last.</p>']
              if ended else []),
            f"<h2>{'Last puzzle' if ended else 'Today' if day == today else 'Latest'}: {esc(named(latest))}</h2>",
            f'<ul class="s-index">{hub_row(latest)}</ul>',
            f'<p class="s-cta"><a class="cta" rel="nofollow" href="{solve_url(latest["id"])}">Solve it yourself, '
            "with hints one step at a time &rarr;</a></p>",
            blurb,
            difficulty_strip(name, every),
            "<h2>Recent puzzles</h2>",
            f'<ul class="s-index">{"".join(hub_row(p) for p in every[1:RECENT + 1])}</ul>',
            f'<p class="muted small-note">{BADGE_KEY}</p>',
        ]
    else:
        title = f"{name}: cryptic crossword answers and explanations, by year"
        desc = ("Cryptic crosswords reprinted in books" if series_meta.is_book(series)
                else f"{name} crosswords") + ", by year, with the answer to every clue."
        body += [blurb, difficulty_strip(name, every)]
    body += ["<h2>Every year</h2>", f'<p class="s-years">{links}</p>',
             f'<p>{hub_link()}.</p>', "</main>"]
    list_ld = {"@context": "https://schema.org", "@type": "CollectionPage",
               "name": title, "url": canonical, "description": desc}
    return head(title, desc, canonical, ld(list_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join(body) + "\n" + FOOTER


def series_pages(idx, today=None):
    today = today or london_today()
    for s, years in listings(idx).items():
        yield ROOT / series_path(s).strip("/") / "index.html", series_page(s, years, today)
    # /puzzles/series/ itself names nothing; it points at the hub, which lists them.
    target = f"{BASE}/puzzles/"
    yield ROOT / "puzzles" / "series" / "index.html", (
        bare_head("Crossword answers by paper", target,
                  f'<meta http-equiv="refresh" content="0; url={esc(target)}">\n')
        + f'<body>\n<p>Every paper is listed at <a href="{target}">all puzzles</a>.</p>\n'
        "</body>\n</html>\n")


def listing_pages(idx):
    for s, years in listings(idx).items():
        ys = list(years)          # newest first
        for i, y in enumerate(ys):
            # prev = the newer year, matching the puzzle pager's newest-first order
            yield ROOT / listing_path(s, y).strip("/") / "index.html", listing_page(
                s, y, years[y], ys[i - 1] if i > 0 else None,
                ys[i + 1] if i + 1 < len(ys) else None)


# ----------------------------------------------------------------- learn page

def learn_page():
    """Render tools/tutorial.html as the lesson, at /learn/.

    That fragment is the whole lesson and this is its only home.
    """
    inner = (ROOT / "tools" / "tutorial.html").read_text(encoding="utf-8")
    # The page leads with its own h1, so every heading in the fragment moves up
    # one: sections become h2, subsections h3. One pass, because two would run
    # the headings it had just rewritten through the next rule.
    inner = re.sub(r"<(/?)h([234])\b", lambda m: f"<{m.group(1)}h{int(m.group(2)) - 1}", inner)
    # The glossary has its own URL. Repeating it here would put
    # the same table on two indexable pages competing for the same query, so the
    # lesson points at it instead.
    inner = re.sub(
        re.escape(build_abbreviations.MARK_START) + ".*?" + re.escape(build_abbreviations.MARK_END),
        '<h2 id="abbreviations">Common abbreviations</h2>\n'
        "<p>Setters often swap a word for its standard abbreviation. <em>Street</em> gives "
        "<code>ST</code>, <em>company</em> gives <code>CO</code> and <em>sailor</em> gives "
        "<code>AB</code>, short for able seaman. These are not secret codes made up for crosswords. "
        "They are the abbreviations a dictionary lists (Chambers, the one most setters use, has "
        "nearly all of them), plus a few fixed sets such as Roman numerals, chemical symbols and "
        "compass points. So when a short piece puzzles you, look the word up: the abbreviation will "
        "be there. The same few hundred come up again and again, mostly in charades, so they soon "
        "become familiar: "
        f'<a href="{BASE}/abbreviations/">see all '
        f'{len(build_abbreviations.by_word())} abbreviations used in these puzzles &rarr;</a></p>',
        inner, flags=re.S)

    # The indicator lists are the corpus's, ranked, not a hand-picked few.
    inner = re.sub(r"<!-- indicators: (\w+) -->", learn_indicators, inner)
    # "How to solve cryptic crosswords" is the phrase people search; the page
    # sat on page two (position ~18) under a title that never said "solve".
    title = "How to solve cryptic crosswords: a beginner's guide with examples"
    desc = ("Every cryptic clue is a definition plus wordplay. Learn to spot which is "
            "which, then the main clue types (anagram, charade, container, hidden word, "
            "homophone and more), each with a worked example.")
    canonical = f"{BASE}/learn/"
    crumbs = [("Cryptic Teacher", "/"), ("How cryptic clues work", "/learn/")]
    page_ld = {"@context": "https://schema.org", "@type": "Article",
               "headline": title, "url": canonical, "description": desc,
               "author": {"@type": "Person", "name": "Paul Tarjan",
                          "url": "https://paultarjan.com/"},
               "isAccessibleForFree": True}
    body = [
        masthead(crumbs),
        '<main class="static-main tutorial-static">',
        "<h1>How to solve cryptic crosswords</h1>",
        inner,
        f'<p class="s-cta"><a class="cta" href="{BASE}/">Now try a real puzzle, '
        f'with hints &rarr;</a></p>',
        "</main>",
    ]
    return head(title, desc, canonical, ld(page_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join(body) + "\n" + FOOTER


# ------------------------------------------------------------ difficulty page

DIFFICULTY_TEMPLATE = ROOT / "tools" / "difficulty_page.html"
COMPONENT = re.compile(r"<!-- component: (\w+) \| ([^>]*?) -->\n(.*?)(?=<!-- component:|\Z)", re.DOTALL)


def signed(x):
    """+0.50, &minus;0.25, and 0.00 for anything that rounds to zero."""
    x = round(x, 2)
    return "0.00" if x == 0 else f"{x:+.2f}".replace("-", "&minus;")


def difficulty_bands(idx):
    """The band table: where each band is cut, how many puzzles are in it now,
    and the NITCH range its Times badges quote. All of it read off
    difficulty.BANDS and the index."""
    counts = {}
    for p in idx["puzzles"]:
        b = (p.get("difficulty") or {}).get("band")
        if b:
            counts[b] = counts.get(b, 0) + 1
    total = sum(counts.values()) or 1
    ranges = idx.get("snitchRanges") or {}
    quoted = [s for s in difficulty.SNITCH_SERIES if ranges.get(s)]
    head = ("<tr><th>Band</th><th>Score</th><th>Puzzles here now</th>"
            + "".join(f"<th>{esc(series_name(s))} NITCH</th>" for s in quoted) + "</tr>")
    rows, lo = [], None
    for hi, band in difficulty.BANDS:
        cut = (f"below {signed(hi)}" if lo is None else
               f"above {signed(lo)}" if hi == float("inf") else f"{signed(lo)} to {signed(hi)}")
        n = counts.get(band, 0)
        nitch = "".join(
            f"<td>{r["q1"]}&ndash;{r["q3"]}</td>" if (r := ranges[s].get(band)) else "<td>&ndash;</td>"
            for s in quoted)
        rows.append(f'<tr><td>{diff_badge(band)}</td><td>{cut}</td>'
                    f"<td>{n:,} ({round(100 * n / total)}%)</td>{nitch}</tr>")
        lo = hi
    return f"<table>{head}{''.join(rows)}</table>"


def svg(w, h, body, label):
    """An inline chart. Colours come from style.css (.chart), so it follows
    the site's light and dark themes."""
    return (f'<figure class="chart"><svg viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{esc(label)}">{body}</svg><figcaption>{esc(label)}</figcaption></figure>')


def weights_chart(order, labels):
    """Horizontal bars, one per component, from difficulty.WEIGHTS."""
    total = sum(difficulty.WEIGHTS.values())
    top = max(difficulty.WEIGHTS.values())
    row, left, width = 22, 170, 300
    body = []
    for i, k in enumerate(order):
        w = difficulty.WEIGHTS[k]
        y = i * row
        body.append(f'<text x="{left - 8}" y="{y + 15}" text-anchor="end">{esc(labels[k])}</text>'
                    f'<rect class="bar" x="{left}" y="{y + 4}" width="{width * w / top:.1f}" height="14"/>'
                    f'<text x="{left + width * w / top + 6:.1f}" y="{y + 15}">'
                    f'{round(100 * w / total)}%</text>')
    return svg(left + width + 50, len(order) * row + 4, "".join(body),
               "Share of the rating each measure carries")


def bands_chart(idx):
    """One stacked bar: how the badged puzzles split across the bands now, with
    each band's badge and share beneath."""
    counts = {}
    for p in idx["puzzles"]:
        b = (p.get("difficulty") or {}).get("band")
        if b:
            counts[b] = counts.get(b, 0) + 1
    total = sum(counts.values())
    if not total:
        return ""
    bands = [band for _, band in difficulty.BANDS if counts.get(band)]
    bar = "".join(f'<span class="seg diff-{esc(b.lower())}" style="width:{100 * counts[b] / total:.2f}%"></span>'
                  for b in bands)
    key = "".join(f"<span>{diff_badge(b)} {round(100 * counts[b] / total)}%</span>" for b in bands)
    return (f'<figure class="chart hbars" role="group" aria-label="How the {total:,} badged puzzles split '
            f'across the bands"><div class="hbar">{bar}</div><div class="hkey">{key}</div></figure>')


def scatter(idx):
    """The badge rating of every rated Times daily against its NITCH minus
    the weekday mean of all rated Times dailies, with the rank correlation of
    exactly the points drawn."""
    sn = difficulty.load_snitch()
    by = {}
    for pid, v in sn.items():
        if pid.rpartition("-")[0] == "times":
            by.setdefault(datetime.fromisoformat(v["date"]).weekday(), []).append(v["nitch"])
    means = {d: sum(x) / len(x) for d, x in by.items()}
    pts = []
    for p in idx["puzzles"]:
        d, v = p.get("difficulty") or {}, sn.get(p.get("id"))
        if v and d.get("index") is not None and p.get("series") == "times":
            pts.append((d["index"], v["nitch"] - means[datetime.fromisoformat(v["date"]).weekday()]))
    if len(pts) < 30:
        return ""
    rho = difficulty._spearman([a for a, _ in pts], [b for _, b in pts])
    xs, ys = sorted(a for a, _ in pts), sorted(b for _, b in pts)
    # The middle 98% sets the axes, so a few outliers do not squash the rest.
    lo_x, hi_x = xs[len(xs) // 100], xs[-1 - len(xs) // 100]
    lo_y, hi_y = ys[len(ys) // 100], ys[-1 - len(ys) // 100]
    W, H, L, B = 520, 300, 40, 30
    def px(a):
        return L + (min(max(a, lo_x), hi_x) - lo_x) / (hi_x - lo_x) * (W - L - 10)
    def py(b):
        return (H - B) - (min(max(b, lo_y), hi_y) - lo_y) / (hi_y - lo_y) * (H - B - 10)
    body = [f'<line class="axis" x1="{L}" y1="{py(0):.1f}" x2="{W - 10}" y2="{py(0):.1f}"/>',
            f'<line class="axis" x1="{px(0):.1f}" y1="10" x2="{px(0):.1f}" y2="{H - B}"/>']
    body += [f'<circle class="dot" cx="{px(a):.1f}" cy="{py(b):.1f}" r="2.2"/>' for a, b in pts]
    body.append(f'<text x="{W - 10}" y="{H - 8}" text-anchor="end">our rating, easier &#8594; harder</text>'
                f'<text x="12" y="{H / 2}" transform="rotate(-90 12 {H / 2})" text-anchor="middle">'
                f"NITCH minus weekday mean</text>"
                f'<text class="big" x="{L + 8}" y="26">rho {signed(rho)}, {len(pts):,} Times puzzles</text>')
    return svg(W, H, "".join(body),
               "Each dot is a Times daily with full hints: the rating its badge shows, posted times "
               "included where there are enough, against how much "
               "slower than usual for its weekday the SNITCH solvers were. The rho is over every dot, "
               "not held out.")


def difficulty_page(idx):
    """Render tools/difficulty_page.html as /difficulty/.

    The prose is hand-written; every number and list is filled in here from
    the code that computes it, so the page cannot describe a rating other than
    the one the badges show. The held-out numbers come from
    tools/data/difficulty_check.json, which the nightly job rewrites, and are
    quoted only if that file was measured under today's weights and baseline.
    """
    text = DIFFICULTY_TEMPLATE.read_text(encoding="utf-8")
    text = re.sub(r"\A<!--.*?-->\n", "", text, flags=re.DOTALL)
    blocks = {m.group(1): (m.group(2).strip(), m.group(3).strip()) for m in COMPONENT.finditer(text)}
    text = text[:m.start()].rstrip() + "\n" if (m := COMPONENT.search(text)) else text
    if set(blocks) != set(difficulty.WEIGHTS):
        raise SystemExit(f"{DIFFICULTY_TEMPLATE.name} describes components "
                         f"{sorted(blocks)}, but difficulty.WEIGHTS has "
                         f"{sorted(difficulty.WEIGHTS)}: add or remove a block to match")

    check = json.loads(difficulty_check.OUT.read_text(encoding="utf-8")) \
        if difficulty_check.OUT.exists() else {}
    live = bool(check) and difficulty_check.current(check)
    order = sorted(difficulty.WEIGHTS, key=lambda k: -difficulty.WEIGHTS[k])
    total = sum(difficulty.WEIGHTS.values())
    comps = []
    for k in order:
        label, prose = blocks[k]
        w = difficulty.WEIGHTS[k]
        alone = (f" &middot; on its own {signed(check['components'][k]['mean'])}"
                 if live and k in check.get("components", {}) else "")
        comps.append(f'<h3 id="{esc(k)}">{esc(label)}</h3>\n'
                     f'<p class="muted">Weight {w:g}, {round(100 * w / total)}% of the rating{alone}</p>\n'
                     f"{prose}")

    base = difficulty.load_baseline()
    blend = base.get("comment_blend") or {}
    blended = listed([f"the {esc(series_name(s))} ({blend[s]['index']['n']:,} puzzles)"
                      for s in sorted(blend, key=lambda s: -blend[s]["index"]["n"])]) or "no series yet"
    labels = {k: blocks[k][0].lower() for k in difficulty.WEIGHTS}
    portable = listed([labels[k] for k in order if k in difficulty.PORTABLE])

    if live:
        h, b = check["heldout"], check["blended"]
        def row(name, key):
            c, cb = h[key], b[key]
            return (f"<tr><td>{name}</td><td>{c['n']:,}</td><td>{signed(c['mean'])}</td>"
                    f"<td>{signed(cb['mean'])}</td></tr>")
        checks = ("<table><tr><th>Puzzles tested</th><th>Number</th><th>Clue rating</th>"
                  "<th>With posted times</th></tr>"
                  + row("Times, with our hints", "annotated")
                  + row("Times, using only the measures that need no hints", "portable")
                  + row("Sunday Times, with our hints (plain NITCH)", "sunday")
                  + "</table>"
                  f'<p class="muted">Each figure is the average over the three periods. Measured '
                  f"on SNITCH ratings up to {esc(check['snitch_newest'])}.</p>")
        g = check["gentle_margin"]
        margin = (f"The rating puts them {g['margin']:.2f} standard deviations below the other "
                  f"series ({g['gentle_n']:,} gentle puzzles against {g['other_n']:,} others). "
                  f"A change that pushed this below {g['floor']:g} would be rejected.")
    else:
        checks = ("<p>These figures are being re-measured for the current version of the "
                  "rating and will be back after the next nightly run.</p>")
        margin = ("The rating has to put them clearly below the other series, by at least "
                  f"{difficulty.MARGIN_FLOOR:g} standard deviations.")

    fill = {"bands": difficulty_bands(idx), "bands_chart": bands_chart(idx),
            "weights_chart": weights_chart(order, {k: blocks[k][0] for k in order}),
            "scatter": scatter(idx), "component_count": str(len(order)),
            "components": "\n".join(comps), "comment_min_times": str(difficulty.COMMENT_MIN_TIMES),
            "comment_series_min": str(difficulty.COMMENT_SERIES_MIN), "blended_series": blended,
            "checks": checks, "margin": margin, "portable_measures": portable,
            "base": BASE}
    unused = set(fill) - set(re.findall(r"\{\{(\w+)\}\}", text))   # {{base}} is used twice
    text = re.sub(r"\{\{(\w+)\}\}", lambda m: fill[m.group(1)], text)
    if unused:
        raise SystemExit(f"{DIFFICULTY_TEMPLATE.name} never uses "
                         + ", ".join("{{" + k + "}}" for k in sorted(unused)))

    title = "How the difficulty rating works"
    desc = ("How Cryptic Teacher rates a cryptic crossword gentle, moderate, tough or brutal: "
            "what it measures, how each part is weighted, and how it is checked against real "
            "solve times.")
    canonical = f"{BASE}/difficulty/"
    crumbs = [("Cryptic Teacher", "/"), ("How difficulty is rated", "")]
    page_ld = {"@context": "https://schema.org", "@type": "Article",
               "headline": title, "url": canonical, "description": desc,
               "isAccessibleForFree": True}
    body = [masthead(crumbs), '<main class="static-main tutorial-static">',
            f"<h1>{title}</h1>", text,
            f'<p class="s-cta"><a class="cta" href="{BASE}/">Pick a puzzle &rarr;</a></p>',
            "</main>"]
    return head(title, desc, canonical, ld(page_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join(body) + "\n" + FOOTER


# ------------------------------------------------------------ enjoyment page

ENJOYMENT_TEMPLATE = ROOT / "tools" / "enjoyment_page.html"
CTC_CHANNEL = "https://www.youtube.com/@CrackingTheCryptic"


def hbars(rows, label):  # a row's label is HTML: pass esc()'d text or a badge
    """Horizontal bars as HTML (style.css .hbars): text stays its size, a label
    shows in full, and on a phone it sits above its bar. Each row is (label,
    [(css class, fraction of the bar)], note): a stacked bar for the parts of a
    whole, a single part for a share. Nothing for no rows."""
    if not rows:
        return ""
    out = []
    for text, segs, note in rows:
        bar = "".join(f'<span class="seg {esc(cls)}" style="width:{100 * frac:.2f}%"></span>'
                      for cls, frac in segs if frac > 0)
        out.append(f'<div class="hrow"><span class="hl">{text}</span>'
                   f'<span class="hbar">{bar}</span><span class="hn">{esc(note)}</span></div>')
    return (f'<figure class="chart hbars" role="group" aria-label="{esc(label)}">'
            f'<div class="hgrid">{"".join(out)}</div></figure>')


def joy_rows(items, name=lambda k: esc(str(k))):
    """hbars rows for [(key, Counter(joy))]: the four words stacked, whole bar = every rated puzzle."""
    rows = []
    for k, c in items:
        total = sum(c.values())
        rows.append((name(k), [(f"joy-{w}", c[w] / total) for w in enjoyment.BANDS], f"{total:,}"))
    return rows


def joy_key():
    """The one colour key for every chart that stacks the four enjoyment words."""
    return '<div class="hbars"><div class="hkey">' + "".join(joy_badge(w) for w in enjoyment.BANDS) + "</div></div>"


def paper_link(series):
    """A paper's name, linking to its page in the archive."""
    return f'<a href="{BASE}{series_path(series)}">{esc(series_name(series))}</a>'


#: The clue /enjoyment/ shows as a worked example: a filed puzzle's clue that
#: earns both marks. The build reads it from the file and refuses to show it if
#: it no longer earns them, so the example cannot go stale.
EXAMPLE_CLUE = ("times-29716", "27-across")


def spaced(answer, enumeration):
    """An answer printed as the enumeration says: TAXIRANK (4,4) as TAXI RANK. A hyphen
    or a one-word enumeration is left as it is."""
    sizes = [int(n) for n in re.findall(r"\d+", str(enumeration or ""))]
    if len(sizes) < 2 or sum(sizes) != len(answer) or "," not in str(enumeration) or "-" in str(enumeration):
        return answer
    out, at = [], 0
    for n in sizes:
        out.append(answer[at:at + n])
        at += n
    return " ".join(out)


def nice_example():
    """The example clue with its explanation, or "" where its puzzle is not held."""
    path = puzzle_paths.find(EXAMPLE_CLUE[0])
    if path is None:
        return ""
    puz = read_puzzle_view(path)
    for e in puz["entries"]:
        ann = e.get("annotation")
        if entry_id(e) == EXAMPLE_CLUE[1] and isinstance(ann, dict):
            break
    else:
        raise SystemExit(f"{EXAMPLE_CLUE} is not in {path.name}")
    if not nice_clue.is_nice(ann, nice_clue.mostly_definitions(puz)) or EXAMPLE_CLUE[1] not in solver_pick.picks(puz["id"]):
        raise SystemExit(f"{EXAMPLE_CLUE} no longer earns both marks: pick another example for /enjoyment/")
    parts = (ann.get("wordplay") or {}).get("parts") or []
    note = parts[0].get("note") if (ann.get("wordplay") or {}).get("op") == "cryptic" and parts else None
    if not note:
        raise SystemExit(f"{EXAMPLE_CLUE} has no cryptic-definition note to explain it with")
    return (f"<p>A real clue that earns both marks, from a Times puzzle:</p>"
            f'<div class="mini"><p class="clue">{esc(e["clue"]["text"])} '
            f'({esc(str(e["clue"].get("enumeration") or ""))})</p>'
            f"<p>Answer: <strong>{esc(spaced(e['solution'], e['clue'].get('enumeration')))}</strong>, "
            f"from {esc(puz['name'])}.</p>"
            f"<p>It is a cryptic definition: the whole clue is the definition, with no separate wordplay. "
            f"Here, {esc(note)}.</p></div>")


def enjoyment_page(idx, facts=()):
    """Render tools/enjoyment_page.html as /enjoyment/.

    Like difficulty_page(), the prose is hand-written and every number, chart
    and the sentence under it is filled in from the code that decides the
    rating or the mark, or from the puzzles this build has just read, so the
    page cannot describe a rule other than the one in force. A chart with too
    little data under it is left out, with its sentence.
    """
    text = ENJOYMENT_TEMPLATE.read_text(encoding="utf-8")
    text = re.sub(r"\A<!--.*?-->\n", "", text, flags=re.DOTALL)
    stats = enjoyment_stats
    puzzles, facts = idx["puzzles"], list(facts)

    thirds = stats.by_difficulty(puzzles)
    top_setters = stats.by_setter(puzzles)
    split = stats.named_split(facts)
    picks = solver_pick.flatten(solver_pick.load())
    m = solver_pick.MEASURED
    marks = ('<div class="clue-marks">'
             f'<details class="nice-clue"><summary>Nice clue</summary>{esc(stats.NICE_SENTENCE)}</details>'
             f'<details class="nice-clue pick-clue"><summary>Solvers\' pick</summary>'
             f'{esc(stats.PICK_SENTENCE)}</details></div>')

    fill = {
        "base": BASE,
        "joy_key": joy_key(),
        "joy_badges": " ".join(joy_badge(w) for w in enjoyment.BANDS),
        "setter_fans_badge": '<span class="badge setter-fans">setter usually liked</span>',
        "fans_rated": str(enjoyment.SETTER_FANS[0]),
        "fans_share": f"{round(100 * enjoyment.SETTER_FANS[1])}%",
        "fans_years": str(enjoyment.SETTER_YEARS),
        "rated": f"{sum(1 for p in puzzles if p.get('joy')):,}",
        "loved_top": f"{round(100 * (1 - enjoyment.CUTS[0]))}%",
        "liked_top": f"{round(100 * (1 - enjoyment.CUTS[1]))}%",
        "average_top": f"{round(100 * (1 - enjoyment.CUTS[2]))}%",
        "same_people": esc(stats.same_people_takeaway(enjoyment.SAME_PEOPLE, "cryptic", series_name)),
        "difficulty_chart": hbars(joy_rows([((s, word), c) for s, cs in thirds for word, c in zip(stats.THIRDS, cs)],
                                           lambda k: f"{paper_link(k[0])}: {k[1]}"),
                                  "How the easiest, middle and hardest third of each paper's rated puzzles split into "
                                  "loved, liked, average and mixed"),
        "difficulty_takeaway": esc(stats.difficulty_takeaway(thirds, series_name)),
        "ctc": f'<a href="{CTC_CHANNEL}">Cracking the Cryptic</a>',
        "min_trust": f"{round(100 * enjoyment.MIN_TRUST)}%",
        "setter_chart": hbars(joy_rows(top_setters, setter_link),
                              "How each setter's rated puzzles split into loved, liked, average and mixed"),
        "setter_takeaway": esc(stats.setter_takeaway(top_setters)),
        "marks_demo": marks,
        "nice_tight": f"{nice_clue.TIGHT:g}",
        "nice_example": nice_example(),
        "nice_named_takeaway": esc(stats.named_takeaway(split)),
        "nice_takeaway": esc(stats.nice_takeaway(stats.nice_counts(facts))),
        "pick_blogs": listed(list(solver_pick.BLOGS.values())),
        "pick_min": str(solver_pick.MIN_NAMES),
        "pick_counts": (f"solvers have picked {sum(map(len, picks.values())):,} clues in {len(picks):,} puzzles"
                        if picks else "no clue has been picked yet"),
        "pick_date": esc(m["date"]),
        "pick_checked": str(m["checked"]),
        "pick_right": str(m["right"]),
        "pick_right_pct": f"{round(100 * m['right'] / m['checked'])}%",
        "pick_same": f"{m['same_half']}%",
        "pick_chance": f"{m['chance']}%",
    }
    text = re.sub(r"\{\{(\w+)\}\}", lambda mo: fill.pop(mo.group(1)), text)
    if fill:
        raise SystemExit(f"{ENJOYMENT_TEMPLATE.name} never uses " + ", ".join("{{" + k + "}}" for k in fill))
    text = re.sub(r'<p class="takeaway"></p>\n?', "", text)

    title = "How enjoyment is rated"
    desc = ("Where the heart on a cryptic crossword, the Nice clue mark and the Solvers' pick mark come "
            "from: what solvers wrote, how each was checked, and what they cannot tell you.")
    canonical = f"{BASE}/enjoyment/"
    crumbs = [("Cryptic Teacher", "/"), (title, "")]
    page_ld = {"@context": "https://schema.org", "@type": "Article",
               "headline": title, "url": canonical, "description": desc,
               "isAccessibleForFree": True}
    body = [masthead(crumbs), '<main class="static-main tutorial-static">',
            f"<h1>{title}</h1>", text,
            f'<p class="s-cta"><a class="cta" href="{BASE}/">Pick a puzzle &rarr;</a></p>',
            "</main>"]
    return head(title, desc, canonical, ld(page_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join(body) + "\n" + FOOTER


# ------------------------------------------------------------- label pages

LABEL_CAP = 20   # puzzles a label or setter page lists per paper, newest first


def newest_first(ps):
    """Puzzles newest day first, then highest number: a puzzle's day is its date
    (or a book's year), whatever form the index holds it in."""
    return sorted(ps, key=lambda p: (series_meta.puzzle_day(p) or date.min, p.get("number") or 0), reverse=True)


def rated_row(p, kinds):
    """One row of a label or setter page: the puzzle's number, its date and the
    rating badges of `kinds` ("diff", "joy") it has, as plain spans because the
    whole row is the link (as hub_row's are)."""
    title = (series_meta.date_numbered()[p.get("series")] if number_day(p) else display_number(p))
    band = (p.get("difficulty") or {}).get("band")
    tags = (diff_badge(band, False) if "diff" in kinds and band else "") \
        + (joy_badge(p.get("joy"), False) if "joy" in kinds else "")
    return (f'<li><a href="{solve_url(p["id"])}"><span class="p-num">{esc(title)}</span>'
            f'<span class="p-meta">{esc(row_date(p))}</span><span class="p-tags">{tags}</span></a></li>')


def paper_sections(puzzles, kinds):
    """The puzzles under one heading per paper (busiest first, each heading
    linking the paper's page), newest first, LABEL_CAP to a paper, each row
    with the badges of `kinds`."""
    by = collections.defaultdict(list)
    for p in puzzles:
        by[p["series"]].append(p)
    body = []
    for series in sorted(by, key=lambda s: (-len(by[s]), s)):
        ps = newest_first(by[series])
        items = "".join(rated_row(p, kinds) for p in ps[:LABEL_CAP])
        more = f" (newest {LABEL_CAP} of {len(ps):,})" if len(ps) > LABEL_CAP else f" ({len(ps):,})"
        body.append(f'<h2><a href="{BASE}{series_path(series)}">{esc(series_name(series))}</a>{more}</h2>'
                    f'<ul class="s-index">{items}</ul>')
    return body


def label_page(kind, word, idx):
    """/difficulty/<band>/ or /enjoyment/<word>/: what the label means, in one
    line linking to the page that explains the rating, then its puzzles
    grouped by paper, newest first, LABEL_CAP to a paper, each with its date
    and its other badge."""
    word = word.lower()
    mine = [p for p in idx["puzzles"]
            if ((p.get("difficulty") or {}).get("band") or "").lower() == word] if kind == "diff" \
        else [p for p in idx["puzzles"] if p.get("joy") == word]
    if kind == "diff":
        means = f"puzzles our rating puts at {word}, compared with the other puzzles on this site"
        why = f'<a href="{BASE}/difficulty/">How difficulty is rated</a>'
    else:
        means = f"puzzles solvers enjoyed {enjoyment_stats.JOY_MEANING[word]} rated puzzles"
        why = f'<a href="{BASE}/enjoyment/">How enjoyment is rated</a>'
    body = paper_sections(mine, ("joy",) if kind == "diff" else ("diff",))
    title = f"{word.capitalize()} cryptic crosswords"
    desc = f"{len(mine):,} {means}."
    canonical = f"{BASE}/{LABEL_KINDS[kind]}/{word}/"
    crumbs = [("Cryptic Teacher", "/"), (LABEL_KINDS[kind].capitalize(), f"/{LABEL_KINDS[kind]}/"), (word, "")]
    page_ld = {"@context": "https://schema.org", "@type": "CollectionPage", "headline": title,
               "url": canonical, "description": desc, "isAccessibleForFree": True}
    return head(title, desc, canonical, ld(page_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join([masthead(crumbs), '<main class="static-main tutorial-static">',
                     f"<h1>{rating_badge(kind, word, False)} puzzles</h1>",
                     f"<p>{len(mine):,} {means}. {why}.</p>", *body,
                     f'<p class="s-cta"><a class="cta" href="{BASE}/">Pick a puzzle &rarr;</a></p>', "</main>"]) \
        + "\n" + FOOTER


def label_pages(idx):
    """Every label page, as (path, text)."""
    for kind, words in (("diff", [b.lower() for _, b in difficulty.BANDS]), ("joy", list(enjoyment.BANDS))):
        for word in words:
            yield ROOT / LABEL_KINDS[kind] / word / "index.html", label_page(kind, word, idx)


# ------------------------------------------------------------ setter pages

#: Rated puzzles a setter needs before "typical" difficulty or enjoyment is said.
SETTER_MIN_RATED = 3

#: {slug: (name, [puzzles])} of every setter with a page, set by the build before
#: any page is drawn; empty where nothing has set it, so a page drawn on its own
#: links no setter.
_SETTERS = {}


def setter_href(name):
    """The page for a setter's name as a puzzle holds it, or None where that setter has none."""
    s = setters.slug(name)
    return f"{BASE}/setters/{s}/" if s in _SETTERS and setters.is_name(name) else None


def setter_link(name):
    """A setter's name, linking to their page where they have one."""
    href = setter_href(name)
    return f'<a href="{href}">{esc(name)}</a>' if href else esc(name)


def typical(labels, order):
    """The middle label of `labels` on the scale `order` (best or easiest first), or
    None with fewer than SETTER_MIN_RATED of them."""
    ranked = sorted(order.index(w) for w in labels if w in order)
    return order[ranked[(len(ranked) - 1) // 2]] if len(ranked) >= SETTER_MIN_RATED else None


def setter_bars(ps):
    """The typical difficulty and enjoyment of a setter's puzzles as rating badges,
    each with the share bar of its labels: only for the ratings they have."""
    bands = [b.lower() for _, b in difficulty.BANDS]
    out = []
    for kind, word_of, order, name in (
            ("diff", lambda p: ((p.get("difficulty") or {}).get("band") or "").lower(), bands, "Difficulty"),
            ("joy", lambda p: p.get("joy"), list(enjoyment.BANDS), "Enjoyment")):
        got = collections.Counter(w for w in map(word_of, ps) if w in order)
        mid = typical(list(got.elements()), order)
        if mid is None:
            continue
        total = sum(got.values())
        bar = hbars([(esc(name), [(f"{kind}-{w}", got[w] / total) for w in order], f"{total:,} rated")],
                    f"How the {total:,} rated puzzles split by {name.lower()}")
        out.append(f"<p>Typical {name.lower()}: {rating_badge(kind, mid)}</p>{bar}")
    return out


def setter_page(slug, name, ps):
    """/setters/<slug>/: the setter's name, one line of what we hold, their typical
    difficulty and enjoyment, then their puzzles by paper, newest first."""
    papers = sorted({p["series"] for p in ps}, key=lambda s: (-sum(p["series"] == s for p in ps), s))
    years = sorted({y for y in map(series_meta.puzzle_year, ps) if y})
    span = "" if not years else f", {years[0]}" if years[0] == years[-1] else f", {years[0]}&ndash;{years[-1]}"
    line = f"{len(ps):,} puzzles in {listed([paper_link(s) for s in papers])}{span}."
    title = f"{name}: cryptic crossword setter"
    desc = f"{len(ps):,} cryptic crosswords set by {name}, in {', '.join(series_name(s) for s in papers)}."
    canonical = f"{BASE}/setters/{slug}/"
    crumbs = [("Cryptic Teacher", "/"), ("Setters", "/setters/"), (name, "")]
    page_ld = {"@context": "https://schema.org", "@type": "CollectionPage", "headline": title,
               "url": canonical, "description": desc, "isAccessibleForFree": True}
    return head(title, desc, canonical, ld(page_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join([masthead(crumbs), '<main class="static-main tutorial-static">',
                     f"<h1>{esc(name)}</h1>", f"<p>{line}</p>", *setter_bars(ps),
                     *paper_sections(ps, ("diff", "joy")),
                     f'<p class="s-cta"><a class="cta" href="{BASE}/">Pick a puzzle &rarr;</a></p>', "</main>"]) \
        + "\n" + FOOTER


def setters_index(found):
    """/setters/: every setter with a page, the most puzzles first."""
    rows = sorted(found.items(), key=lambda kv: (-len(kv[1][1]), kv[1][0].lower()))
    items = "".join(f'<li><a href="{BASE}/setters/{s}/">{esc(n)}</a> ({len(ps):,})</li>' for s, (n, ps) in rows)
    title = "Cryptic crossword setters"
    desc = (f"{len(rows):,} cryptic crossword setters with {setters.MIN_PUZZLES} or more puzzles on this "
            "site, each with how hard and how enjoyed their puzzles typically are.")
    canonical = f"{BASE}/setters/"
    crumbs = [("Cryptic Teacher", "/"), ("Setters", "")]
    page_ld = {"@context": "https://schema.org", "@type": "CollectionPage", "headline": title,
               "url": canonical, "description": desc, "isAccessibleForFree": True}
    return head(title, desc, canonical, ld(page_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join([masthead(crumbs), '<main class="static-main tutorial-static">',
                     f"<h1>{title}</h1>", f"<p>{desc}</p>", f'<ul class="s-setters">{items}</ul>',
                     f'<p class="s-cta"><a class="cta" href="{BASE}/">Pick a puzzle &rarr;</a></p>', "</main>"]) \
        + "\n" + FOOTER


def set_setters(idx):
    """Decide which setters have a page, before any page is drawn."""
    _SETTERS.clear()
    _SETTERS.update(setters.groups(idx["puzzles"]))


def setter_pages():
    """/setters/ and every setter's page, as (path, text)."""
    yield ROOT / "setters" / "index.html", setters_index(_SETTERS)
    for s, (name, ps) in sorted(_SETTERS.items()):
        yield ROOT / "setters" / s / "index.html", setter_page(s, name, ps)


# -------------------------------------------------------------- progress page

# Every known puzzle is at one stage: hinted, or at the next thing it needs.
# The whole page is these six, with these colours, in this order. "Found, to
# retry" is what the coverage ledger flags actionable that is not an unread
# scan: a source is known and a reread, a fix or a fetch would file it (blank
# clues, no grid, a book not split, ...). The last is the rest: puzzles with no
# source found (most), and ones parked as not recoverable (answers only, by hand
# only): a (better) copy has to be found.
STAGES = (("hinted", "Hinted"), ("solved", "Need hints"), ("filed", "Need answers, then hints"),
          ("queued", "Scans to read"), ("reread", "Found, to retry"), ("known", "Still to find"))
CHART_DAYS = 45   # days of history /progress/ charts
PACE_DAYS = 7     # the days a pace, and so every date, is measured over
# Scans to read is dated only while scans were read in the last READING_DAYS:
# reading runs in bursts (the reader is shared with other work), and a past
# burst dates nothing. Read is downloaded less unread, so a batch of new scans
# that outgrew the reading for a day does not look like a stopped reader.
READING_DAYS = 3
# The three stages whose net count is masked by what joins them are paced by
# their outflow, the gain a day of a chain link in progress.nested() (the index
# into nested_totals()): "Need answers" empties as puzzles get answers (the
# solved link's gain; answers come from found printed solutions, and cold
# solves where none is found: tools/solutions_wanted.py); "Found, to retry" as puzzles
# are filed or become scans to read (the downloaded link's gain: the retry
# fetches, tools/ocr_retry.py and the rereads); "Still to find" as sources are
# found (the reachable link's gain: tools/gale_fetch.py,
# tools/fetch_archive_org_editions.py). The gain is an upper bound on the
# stage's own outflow where a puzzle can skip a stage. Under 1 a day the row
# reads WAITING, not a date.
OUTFLOW = {"filed": 3, "reread": 1, "known": 5}
WAITING = "waiting: no pace this week"
# What drains each stage, in plain words: the page's "Work on it" column.
WORK = {"hinted": "",
        "solved": "The hint burn writes the hints",
        "filed": "Finding printed solutions; where none is found, solving from the clues",
        "queued": "The scan reader reads the downloaded pages",
        "reread": "Re-fetching and re-reading from the source already found",
        "known": "Searching for free sources to download"}


def short_day(iso):
    return datetime.fromisoformat(iso).strftime("%-d %b")


def nice_step(top, ticks=4):
    """A 1, 2 or 5 times a power of ten that cuts 0..top into about `ticks`."""
    raw = max(top, 1) / ticks
    mag = 10 ** (len(str(int(raw))) - 1)
    return next(m * mag for m in (1, 2, 5, 10) if m * mag >= raw)


def at_stages(chain):
    """A progress.nested() chain as the puzzles at each of STAGES; they add up
    to the known."""
    known, downloaded, filed, solved, hinted, reachable = chain
    return [hinted, solved - hinted, filed - solved, downloaded - filed, reachable - downloaded,
            known - reachable]


def waits(days, today):
    """Days until each of STAGES empties, by how fast it usually shrank a day over the last
    PACE_DAYS net of what joined it (progress.steady_rate: one burst day is not
    the pace): 0 for an empty one (and for hinted, where
    puzzles stay), None for one not shrinking. Nights that did not count the
    scans are left out, as progress.funnel_series() leaves them out, and so are
    nights that repeat the night before (progress.measured): a count carried
    over is no zero pace.

    Scans to read has two series, not one net: reads (downloaded less queued) are
    steady, so their median is the pace out; new downloads come in bursts that
    are real arrivals, so their mean over the window counts in full. It is dated
    by queued / (reads - arrivals) a day, None under 1 a day."""
    counted = {d: row for d, row in days.items()
               if any(c[progress.QUEUED] is not None for c in row.values())}
    nest = {d: progress.nested_totals(row) for d, row in progress.measured(counted).items()}
    hist = [(d, at_stages(t)) for d, t in nest.items()]
    queue = progress.measured(counted, (progress.DOWNLOADED, progress.QUEUED))
    read, grabbed = [], []
    for d, row in queue.items():
        have = [c for c in row.values() if c[progress.QUEUED] is not None and c[progress.DOWNLOADED] is not None]
        read.append((d, sum(c[progress.DOWNLOADED] - c[progress.QUEUED] for c in have)))
        grabbed.append((d, sum(c[progress.DOWNLOADED] for c in have)))
    out = [0]
    for i, n in enumerate(at_stages(progress.nested_totals(days[today]))[1:], 1):
        points = [(d, c[i]) for d, c in hist]
        fell = -(progress.steady_rate(points, PACE_DAYS) or 0)
        if STAGES[i][0] == "queued":
            fell = (progress.steady_rate(read, PACE_DAYS) or 0) - max(progress.rate(grabbed, PACE_DAYS) or 0, 0)
            if (progress.rate(read, READING_DAYS) or 0) < 1:
                fell = 0   # not being read now: last week's pace says nothing
        if STAGES[i][0] in OUTFLOW:
            fell = progress.steady_rate([(d, t[OUTFLOW[STAGES[i][0]]]) for d, t in nest.items()], PACE_DAYS) or 0
        out.append(0 if n <= 0 else n / fell if fell >= 1 else None)
    # Need hints is refilled as puzzles get answers, so it may stay level while hints
    # are written: its date is the hints' own pace over the puzzles that have answers.
    solved = at_stages(progress.nested_totals(days[today]))[1]
    pace = progress.steady_rate([(d, c[0]) for d, c in hist], PACE_DAYS) or 0
    if solved > 0 and pace >= 1:
        out[1] = solved / pace
    return out


def done_by(wait, today):
    """The day `wait` days after today: a date within 60 days, a month within
    ten years. wait is None for work that is not shrinking."""
    if wait is None or wait > 3650:
        return "no date yet"
    if wait <= 0:
        return "done"
    when = datetime.fromisoformat(today) + timedelta(days=max(1, round(wait)))
    return when.strftime("%-d %b" if wait < 60 else "%b %Y")


def stage_bar(counts):
    """One bar, a piece a stage, as wide as its share of the known puzzles."""
    total = sum(counts) or 1
    return '<span class="hbar">' + "".join(
        f'<span class="seg ph-{cls}" style="width:{100 * n / total:.2f}%" title="{label}: {n:,}"></span>'
        for (cls, label), n in zip(STAGES, counts) if n > 0) + "</span>"


def stage_table(counts, wait, today):
    """The bar's key: each stage, its puzzles and the day it is done. The
    OUTFLOW stages with no pace this week read WAITING; WORK says what drains each."""
    def when(i, cls, n):
        if i == 0:
            return ""
        if cls in OUTFLOW and wait[i] is None:
            return WAITING
        return done_by(wait[i], today)
    rows = [f'<tr><td><span class="key-dot ph-{cls}"></span>{label}</td><td>{n:,}</td>'
            f'<td>{when(i, cls, n)}</td><td>{WORK[cls]}</td></tr>'
            for i, ((cls, label), n) in enumerate(zip(STAGES, counts))]
    return ('<table class="progress-table"><tr><th></th><th>Puzzles</th><th>Done by</th><th>Work on it</th></tr>'
            + "".join(rows) + "</table>")


def hint_chart(days, today, wait):
    """Puzzles on the site and those with hints, by day, and with `wait` (days)
    a dashed line from today's hinted to the day it meets the site's."""
    lines = {cls: progress.funnel_series(days, st)[-CHART_DAYS:] for cls, st in (("filed", 2), ("hinted", 4))}
    if len(lines["hinted"]) < 2:
        return ""
    first, last = (datetime.fromisoformat(lines["hinted"][i][0]) for i in (0, -1))
    ahead = max(1, round(wait)) if wait and wait <= 60 else 0
    span = (last - first).days + ahead
    top = max(n for pts in lines.values() for _, n in pts)
    step = nice_step(top)
    ymax = step * -(-top // step)
    W, H, L, R, T, B = 640, 260, 60, 30, 12, 26

    def px(day):
        return L + (day - first).days / span * (W - L - R)

    def py(n):
        return T + (1 - n / ymax) * (H - T - B)
    body = [f'<line class="grid" x1="{L}" y1="{py(v):.1f}" x2="{W - R}" y2="{py(v):.1f}"/>'
            f'<text x="{L - 6}" y="{py(v) + 4:.1f}" text-anchor="end">{v:,}</text>'
            for v in range(0, ymax + 1, step)]
    for cls, pts in lines.items():
        xy = " ".join(f"{px(datetime.fromisoformat(d)):.1f},{py(n):.1f}" for d, n in pts)
        body.append(f'<polyline class="line ph-{cls}" points="{xy}"/>')
    mid = len(lines["hinted"]) // 2
    for cls, text, dy in (("filed", "on the site", -8), ("hinted", "with hints", 20)):
        d, n = lines[cls][mid]
        body.append(f'<text class="key ph-{cls}" x="{px(datetime.fromisoformat(d)):.1f}" '
                    f'y="{py(n) + dy:.1f}" text-anchor="middle">{text}</text>')
    body.append(f'<text x="{px(first):.1f}" y="{H - 6}" text-anchor="start">{short_day(first.date().isoformat())}</text>')
    label = "Puzzles on the site, and those with hints"
    if ahead:
        end = last + timedelta(days=ahead)
        body.append(f'<line class="pace" x1="{px(last):.1f}" y1="{py(lines["hinted"][-1][1]):.1f}" '
                    f'x2="{px(end):.1f}" y2="{py(lines["filed"][-1][1]):.1f}"/>'
                    f'<text x="{px(end):.1f}" y="{H - 6}" text-anchor="middle">{short_day(end.date().isoformat())}</text>')
        label += "; dashed, where the usual day of the last week leads"
    else:
        body.append(f'<text x="{px(last):.1f}" y="{H - 6}" text-anchor="end">{short_day(last.date().isoformat())}</text>')
    return svg(W, H, "".join(body), label)


def paper_bars(row, pages=()):
    """Each paper's own bar of STAGES, the most unhinted first, with how many
    it has left; the finished ones are named in a line after. A paper in
    `pages` links to its page (Paul 10-12: "clicking By series should take you
    to that series")."""
    papers = {s: at_stages(progress.nested(c)) for s, c in row.items()}
    papers = {s: c for s, c in papers.items() if sum(c)}

    def name(s):
        label = esc(series_name(s))
        return f'<a href="{site_url(series_path(s))}">{label}</a>' if s in pages else label
    left = sorted((s for s, c in papers.items() if sum(c[1:])), key=lambda s: -sum(papers[s][1:]))
    done = sorted((s for s in papers if s not in left), key=lambda s: -papers[s][0])
    bars = "".join(f'<div class="hrow"><span class="hl">{name(s)}</span>{stage_bar(papers[s])}'
                   f'<span class="hn">{sum(papers[s][1:]):,} left</span></div>' for s in left)
    return (f'<div class="hbars"><div class="hgrid">{bars}</div></div>'
            + (f'<p>Finished: {", ".join(map(name, done))}.</p>' if done else ""))


def progress_page(idx, today=None, now=None):
    """/progress/: what is left and when it will be done, for the puzzles on
    the site, for every puzzle known, and paper by paper. Filed, solved and
    hinted are this build's (every deploy); the rest are the newest recorded
    night's (tools/progress.py). now is the build's London time the page says
    it is as of."""
    if now is None and today is None:
        from zoneinfo import ZoneInfo
        now = datetime.now(ZoneInfo("Europe/London"))
    today = (today or now.date()).isoformat()
    as_of = f"{now:%H:%M} on {short_day(today)}" if now else short_day(today)
    days = progress.with_today(progress.load(), progress.index_counts(idx["puzzles"]), today)
    counts = at_stages(progress.nested_totals(days[today]))
    wait = waits(days, today)
    held, known, todo = sum(counts[:3]), sum(counts), counts[1] + counts[2]
    # The site's puzzles are all hinted when the slower of their two queues is empty.
    site = None if None in wait[1:3] else max(wait[1:3])
    if not todo:
        lead = f"All {held:,} puzzles on the site have hints."
    else:
        lead = f"{todo:,} of the {held:,} puzzles on the site still need hints."
        if done_by(site, today) != "no date yet":
            lead += f" They should all have them by about {done_by(site, today)}."
    title = "Progress: what\u2019s left to do"
    desc = (f"{counts[0]:,} of the {known:,} cryptic crosswords known to exist have full hints on "
            "Cryptic Teacher: what is left, and when it will be done.")
    canonical = f"{BASE}/progress/"
    crumbs = [("Cryptic Teacher", "/"), ("Progress", "")]
    page_ld = {"@context": "https://schema.org", "@type": "Article", "headline": title,
               "url": canonical, "description": desc, "isAccessibleForFree": True}
    body = [masthead(crumbs), '<main class="static-main tutorial-static">', f"<h1>{title}</h1>",
            f'<p class="takeaway">{lead}</p>',
            hint_chart(days, today, site),
            f"<h2>All {known:,} puzzles we know of</h2>",
            f'<div class="hbars">{stage_bar(counts)}</div>', stage_table(counts, wait, today),
            "<h2>By paper</h2>", paper_bars(days[today], set(listings(idx))),
            f'<p class="muted small-note">As of {as_of}. Dates assume the usual day of the last week, so one burst does not count. Need answers, Found to retry and Still to find are dated by what leaves them a day (answers arriving, puzzles filed or found, sources found), not by their count, which new puzzles refill; under one a day they say so. Scans to read have a date only while they are being read.</p>',
            f'<p class="s-cta"><a class="cta" href="{BASE}/">Pick a puzzle &rarr;</a></p>',
            "</main>"]
    return head(title, desc, canonical, ld(page_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join(body) + "\n" + FOOTER


# -------------------------------------------------------------- showcase page

def showcase_page(secs, meta):
    """/showcase/: tools/showcase.py's sections, each a heading, one sentence
    on what makes its puzzles unusual, their archive rows, and a link to the
    whole ranked list where the section has more than it shows."""
    title = "Unusual cryptic crosswords: hidden messages, jigsaws and records"
    desc = ("Cryptic crosswords with something special about them: messages hidden in "
            "the grid, jigsaw grids, every letter of the alphabet, unusual grid shapes, the "
            "longest answers, the hardest and the oldest puzzles.")
    canonical = f"{BASE}/showcase/"
    crumbs = [("Cryptic Teacher", "/"), ("Unusual puzzles", "")]
    body = [masthead(crumbs), '<main class="static-main">',
            "<h1>Unusual puzzles</h1>",
            "<p>Most cryptic crosswords follow the same pattern. These break it, or set "
            "a record. Each one opens ready to solve, with hints one step at a time.</p>",
            '<p class="s-years">' + build_abbreviations.LIST_SEP.join(
                f'<a href="#{slug}">{esc(heading)}</a>' for slug, heading, *_ in secs)
            + "</p>"]
    for slug, heading, blurb, cards, full in secs:
        more = (f'<p class="s-more"><a href="{BASE}/showcase/{slug}/">'
                f"{esc(heading)}: {full[2]} &rarr;</a></p>" if full else "")
        body += [f'<section id="{slug}"><h2>{esc(heading)}</h2>', f"<p>{esc(blurb)}</p>",
                 '<ul class="s-index">'
                 + "".join(hub_row(meta[f["id"]], note) for f, note in cards)
                 + "</ul>" + more + "</section>"]
    body += [f'<p class="s-cta"><a class="cta" href="{BASE}/puzzles/">All puzzles, by paper '
             "and year &rarr;</a></p>", "</main>"]
    list_ld = {"@context": "https://schema.org", "@type": "CollectionPage",
               "name": title, "url": canonical, "description": desc}
    return head(title, desc, canonical, ld(list_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join(body) + "\n" + FOOTER


def showcase_list_pages(secs, meta):
    """/showcase/<slug>/: one showcase section's whole ranked list, for every
    section with more than /showcase/ has room for."""
    for slug, heading, _, _, full in secs:
        if not full:
            continue
        blurb, cards, label = full
        title = f"{heading}: {label}, cryptic crosswords"
        canonical = f"{BASE}/showcase/{slug}/"
        crumbs = [("Cryptic Teacher", "/"), ("Unusual puzzles", "/showcase/"),
                  (heading, "")]
        body = [masthead(crumbs), '<main class="static-main">',
                f"<h1>{esc(heading)}</h1>", f"<p>{esc(blurb)}</p>",
                '<ul class="s-index">'
                + "".join(hub_row(meta[f["id"]], note) for f, note in cards) + "</ul>",
                f'<p class="s-cta"><a class="cta" href="{BASE}/showcase/">More unusual '
                "puzzles &rarr;</a></p>", "</main>"]
        list_ld = {"@context": "https://schema.org", "@type": "CollectionPage",
                   "name": title, "url": canonical, "description": blurb}
        yield (ROOT / "showcase" / slug / "index.html",
               head(title, blurb, canonical, ld(list_ld) + ld(breadcrumb_ld(crumbs)))
               + "\n".join(body) + "\n" + FOOTER)


# --------------------------------------------------------- abbreviations page

_NOT_AZ09 = re.compile(r"[^A-Z0-9]")


def letters_of(s):
    """A block's `gives` and a glossary key reduced to the same comparable form."""
    return _NOT_AZ09.sub("", (s or "").upper())


def fragment_re(word):
    """The word as it may appear in a clue fragment: whole, singular or plural.

    Nothing looser. A link from the glossary is a promise that the clue at the
    other end uses this convention, and a solver who follows "car" into a clue
    about care has been sent somewhere worse than nowhere.
    """
    tail = "(?:es)?" if re.search(r"(?:s|x|z|ch|sh)$", word) else "s?"
    return re.compile(r"\b" + re.escape(word) + tail + r"\b")


def clue_blocks(blocks, puz, page):
    """Add one puzzle's annotated wordplay to blocks, {letters: [candidate]},
    for clue_links() to choose from.

    Every candidate is verified against the puzzle page this same run writes,
    anchor included, so the glossary can never outlive the clue it cites. It is
    called with each page as it is rendered, because the pages are not kept.
    """
    for e in puz["entries"]:
        ann = e.get("annotation") or {}
        if f'id="{esc(entry_id(e))}"' not in page:
            continue
        prose = ann.get("explanation") or {}
        depth = len((prose.get("walkthrough") or "") + (prose.get("definitionFit") or ""))
        for b in ann.get("blocks") or []:
            frag = (b.get("clueFragment") or "").lower()
            key = letters_of(b.get("gives"))
            if key and frag:
                blocks.setdefault(key, []).append(
                    (frag, depth + len(b.get("note") or ""),
                     (series_meta.puzzle_day(puz) or date.min).toordinal(), puz["id"], entry_id(e)))


def clue_links(senses, blocks):
    """word -> the URL of one annotated clue whose wordplay uses that convention; `blocks` is glossary_blocks().

    A word matches a block when the block's letters are one of that word's
    senses and the block's clue fragment contains the word. Words no clue can be
    shown to use stay plain text; the glossary lists more conventions than the
    archive has yet demonstrated, and a link nobody can check is a false
    claim.

    Where several clues qualify: the one in the puzzle carrying the fewest
    glossary links so far, so the glossary's rows lead into the whole archive
    rather than all into one puzzle; then the fullest annotation; then the
    newest puzzle. Nothing is broken by chance — an unstable choice would make
    the nightly rebuild commit churn.
    """
    used, out = {}, {}
    # Each letters' clues by fragment, so a fragment many clues share is searched once a word.
    for word in sorted(senses):
        pat = fragment_re(word)
        found = [c for k in senses[word] for frag, clues in blocks.get(letters_of(k), {}).items()
                 if word in frag and pat.search(frag) for c in clues]
        if not found:
            continue
        _, _, _, pid, eid = min(found, key=lambda c: (used.get(c[3], 0), -c[1], -c[2],
                                                      c[3], c[4]))
        used[pid] = used.get(pid, 0) + 1
        out[word] = solve_url(pid, eid)
    return out


# How many readings the "Most common" list shows: the head a new solver should
# learn first. The rest are in the A-to-Z list below it, each with its count.
COMMON_TOP = 40


def abbreviations_page(blocks):
    """The glossary as a document of its own.

    A lookup table is a destination, not a chapter: somebody who wants to know
    what CH means in a crossword is not reading a beginner's guide, and a query
    that specific deserves a URL that answers it in the first screen. Rendered
    from build_abbreviations.table() through the same function that writes the
    in-app table, so the page a search lands on and the row a hint jumps to
    cannot disagree.
    """
    senses = build_abbreviations.by_word()
    n = len(senses)
    links = clue_links(senses, blocks)
    title = f"Cryptic crossword abbreviations — {n:,} of them, A to Z"
    desc = (f"All {n:,} abbreviations cryptic crossword setters use in these puzzles, listed "
            "by word: street is ST, company is CO, right is R. Every one comes from a real "
            f"published puzzle, and {len(links):,} of them link to a clue that uses it, "
            "explained.")
    canonical = f"{BASE}/abbreviations/"
    crumbs = [("Cryptic Teacher", "/"), ("How cryptic clues work", "/learn/"),
              ("Abbreviations", "")]
    page_ld = {"@context": "https://schema.org", "@type": "DefinedTermSet",
               "name": "Cryptic crossword abbreviations", "url": canonical,
               "description": desc,
               "hasDefinedTerm": [
                   {"@type": "DefinedTerm", "name": w,
                    "description": f"stands for {', '.join(sorted(senses[w]))}",
                    "url": f"{canonical}#{build_abbreviations.anchor(w)}"}
                   for w in sorted(senses)]}
    body = [
        masthead(crumbs),
        '<main class="static-main tutorial-static">',
        "<h1>Cryptic crossword abbreviations</h1>",
        "<p>Setters often swap a word for a short, fixed set of letters. <em>Street</em> "
        "becomes <code>ST</code>. <em>Company</em> becomes <code>CO</code>. Each is the "
        "standard abbreviation a dictionary gives for its word (Chambers, the one most setters "
        "use, lists nearly all of them), so a piece you do not recognise can be looked up. "
        "The same few hundred come up again and again, so they are the quickest thing a new "
        "solver can learn.</p>",
        "<p>You will meet them most in charades, where the answer is built from small "
        "pieces: <em>company</em> + <em>street</em> gives CO + ST, which is COST. Some words "
        "stand for more than one set of letters. Try each one until the pieces build a word "
        "that matches the definition.</p>",
        "<p>Find the word from your clue; the letters it stands for are next to it, "
        "most used first, each with the number of clues in these puzzles that use it. "
        "Every one is an abbreviation Wiktionary or Wikipedia's list of crossword "
        "abbreviations gives and a clue "
        "here uses, plus the codes in the sets below.</p>",
        f"<p>{len(links):,} of the words are links to a real clue that uses that "
        "abbreviation, explained step by step.</p>",
        '<h2 id="most-common">Most common</h2>',
        f"<p>The {COMMON_TOP} abbreviations clues use most, with how many clues used "
        "each. Learn these first.</p>",
        build_abbreviations.common_html(senses, COMMON_TOP),
        '<h2 id="families">Families to learn whole</h2>',
        "<p>Some abbreviations come in sets. Learn the set once and you know every "
        "member. The sets, and the members of each, run most used first.</p>",
        build_abbreviations.families_html(),
        '<h2 id="a-to-z">A to Z</h2>',
        build_abbreviations.table_html(senses, links),
        f'<p class="s-cta"><a class="cta" href="{BASE}/learn/">New to cryptics? '
        f'Learn how the clues work &rarr;</a></p>',
        "</main>",
    ]
    return head(title, desc, canonical, ld(page_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join(body) + "\n" + FOOTER


# ------------------------------------------------------------ indicators page

INDICATORS = ROOT / "tools" / "data" / "lexicons" / "indicators.json"
# Page order and the one-line lesson for each clue_types name indicators.json keys.
INDICATOR_TYPES = {
    "anagram": "Mix up the letters of the fodder next to it. <em>Out</em>, <em>new</em> "
               "and <em>drunk</em> all say the letters are in a mess.",
    "container": "Put one piece inside another. <em>About</em>, <em>holding</em> and "
                 "<em>wearing</em> say which piece goes round which.",
    "reversal": "Read a piece backwards. <em>Back</em> and <em>returned</em> are the "
                "usual words; in a down clue, <em>up</em> and <em>raised</em>.",
    "hidden_word": "The answer is written out in the clue, running across the words. "
                   "<em>Some</em> and <em>part of</em> tell you to look for it.",
    "homophone": "The answer sounds like another word. <em>We hear</em>, "
                 "<em>reportedly</em> and <em>on the radio</em> point at sound.",
    "deletion": "Take letters away. <em>Almost</em> and <em>endlessly</em> drop the last "
                "letter; <em>headless</em> drops the first.",
    "letter_selection": "Take only some letters. <em>Initially</em> gives first letters, "
                        "<em>finally</em> last ones, and <em>regularly</em> every other one.",
    "charade": "Put pieces side by side. These words tell you the order: "
               "<em>following</em> and <em>behind</em> put one piece after another.",
    "spoonerism": "Swap the first sounds of two words, as Dr Spooner was said to do: "
                  "<em>tons of soil</em> for <em>sons of toil</em>.",
}
assert set(INDICATOR_TYPES) <= set(clue_types.NAMES)

# Ops the blog-voted indicators.json never names but our annotations do, read
# from tools/data/indicator_roles.json (tools/build_indicator_roles.py): the
# annotated corpus's count of each indicator word per op. They follow the
# types above, after the lexicon's own.
ROLE_INDICATOR_TYPES = {
    "substitution": "Swap one piece for another. <em>For</em>, <em>replacing</em> and "
                    "<em>instead of</em> say which letters come out and which go in.",
    "cycling": "Move the end letters round to the other end. <em>Cycling</em>, "
               "<em>first to last</em> and <em>back to front</em> turn ROTA into OTAR.",
    "palindrome": "The answer reads the same both ways. <em>Either way</em> and "
                  "<em>whichever way you look at it</em> say so.",
}
ROLE_MIN_USES, ROLE_MIN_SHARE = 20, 0.5
INDICATOR_TYPES.update(ROLE_INDICATOR_TYPES)
assert set(INDICATOR_TYPES) <= set(clue_types.NAMES)

# The kinds of letter selection and deletion, from tools/data/indicator_kinds.json
# (tools/build_indicator_roles.py): {page section: (parent type, kind key, label,
# lesson)}. They are not clue types, so each has a label of its own and sits
# on the page after its parent; a clue links to one when its indicator is
# that parent's and the corpus files the word under that kind.
INDICATOR_KINDS = {
    "first_letters": ("letter_selection", "letter_selection:first", "first-letter",
                      "Take the first letter of each word. <em>Initially</em>, <em>at first</em> "
                      "and <em>leader of</em> point at the start."),
    "last_letters": ("letter_selection", "letter_selection:last", "last-letter",
                     "Take the last letter. <em>Finally</em>, <em>ultimately</em> and "
                     "<em>end of</em> point at the finish."),
    "middle_letters": ("letter_selection", "letter_selection:middle", "middle-letter",
                       "Take the letter or letters in the middle. <em>Heart of</em>, "
                       "<em>centre of</em> and <em>core of</em> point inside."),
    "outer_letters": ("letter_selection", "letter_selection:outer", "outer-letter",
                      "Take the first and last letters. <em>Extremely</em>, <em>case of</em> "
                      "and <em>on vacation</em> point at both ends."),
    "alternate_letters": ("letter_selection", "letter_selection:alternate", "alternate-letter",
                          "Take every other letter. <em>Regularly</em>, <em>oddly</em> and "
                          "<em>periodically</em> say to skip one, then take one."),
    "nth_letter": ("letter_selection", "letter_selection:nth", "numbered-letter",
                   "Take the letter at a stated place, such as the second or the fifth. "
                   "These words name where."),
    "head_deletion": ("deletion", "deletion:head", "head-deletion",
                      "Drop the first letter. <em>Headless</em>, <em>topless</em> and "
                      "<em>beheaded</em> take the start off."),
    "tail_deletion": ("deletion", "deletion:tail", "tail-deletion",
                      "Drop the last letter. <em>Mostly</em>, <em>almost</em> and "
                      "<em>short</em> take the end off."),
    "heart_deletion": ("deletion", "deletion:heart", "heart-deletion",
                       "Drop the middle letter or letters. <em>Heartless</em>, "
                       "<em>gutted</em> and <em>disheartened</em> take the centre out."),
    "outer_deletion": ("deletion", "deletion:outer", "outer-deletion",
                       "Drop the first and last letters, leaving the inside."),
    "named_deletion": ("deletion", "deletion:named", "named-letter deletion",
                       "Take out the piece the clue names, wherever it sits, as <em>loveless</em> "
                       "takes out LOVE. <em>Without</em>, <em>leaving</em> and <em>not</em> only say "
                       "to remove; the named piece decides where the letters come from."),
}
# The kinds of deletion that say where the cut is; a deletion word with none of
# them is a named-piece deletion.
POSITIONAL_DELETIONS = ("deletion:head", "deletion:tail", "deletion:heart", "deletion:outer")
# The h3 under a family's h2 for each kind.
KIND_TITLES = {
    "first_letters": "First letters", "last_letters": "Last letters",
    "middle_letters": "Middle letters", "outer_letters": "Outer letters",
    "alternate_letters": "Alternate letters", "nth_letter": "Nth letter",
    "head_deletion": "Head", "tail_deletion": "Tail", "heart_deletion": "Heart",
    "outer_deletion": "Outer", "named_deletion": "Named piece",
}
assert set(KIND_TITLES) == set(INDICATOR_KINDS)
# The page lists a kind after its parent, in the order above.
_ordered = {}
for _t, _blurb in INDICATOR_TYPES.items():
    _ordered[_t] = _blurb
    _ordered.update({k: v[3] for k, v in INDICATOR_KINDS.items() if v[0] == _t})
INDICATOR_TYPES = _ordered


def type_label(t):
    """A page section's name: a clue type's label, or a kind's."""
    return INDICATOR_KINDS[t][2] if t in INDICATOR_KINDS else clue_types.label(t)


@functools.cache
def role_lexicon():
    """{type: {KEY: clues}} for ROLE_INDICATOR_TYPES and INDICATOR_KINDS: each
    word goes under the one op the annotated corpus files it under most (one op
    per indicator), where that is at least ROLE_MIN_USES uses and ROLE_MIN_SHARE
    of its uses. A kind is the one the word is filed under most within its op,
    on the same bar (its uses, and ROLE_MIN_SHARE of the word's uses of that op).
    A deletion word with no positional kind (head, tail, heart, outer) at the
    share bar goes under named_deletion: it only says "remove".
    Keys are indicators.json's (capitals), so a clue's indicator matches."""
    data = ROOT / "tools" / "data"
    roles = json.loads((data / "indicator_roles.json").read_text(encoding="utf-8"))
    kinds = json.loads((data / "indicator_kinds.json").read_text(encoding="utf-8"))
    out = {t: {} for t in (*ROLE_INDICATOR_TYPES, *INDICATOR_KINDS)}
    kind_page = {v[1]: t for t, v in INDICATOR_KINDS.items()}
    for word, counts in roles.items():
        top = max(counts, key=counts.get)
        if not (counts[top] >= ROLE_MIN_USES and counts[top] >= ROLE_MIN_SHARE * sum(counts.values())):
            continue
        if top in ROLE_INDICATOR_TYPES:
            out[top][word] = counts[top]
        mine = {k: n for k, n in kinds.get(word, {}).items() if k.partition(":")[0] == top}
        if mine:
            best = max(mine, key=mine.get)
            total = sum(mine.values())
            if best in kind_page and mine[best] >= ROLE_MIN_USES and mine[best] >= ROLE_MIN_SHARE * total:
                out[kind_page[best]][word] = mine[best]
            elif (top == "deletion" and total >= ROLE_MIN_USES
                  and not any(k in mine and mine[k] >= ROLE_MIN_SHARE * total
                              for k in POSITIONAL_DELETIONS)):
                # NOT, LEAVING, WITHOUT: the word only says "remove", and the
                # clue's named piece decides where the letters come from.
                out["named_deletion"][word] = mine.get("deletion:named", 0) or total
    return out


@functools.cache
def indicator_lexicon():
    """tools/data/lexicons/indicators.json: {type: {key: clues}}."""
    return json.loads(INDICATORS.read_text(encoding="utf-8"))


def clue_indicators(found, puz, page):
    """Add one puzzle's indicators to found, {(type, key): candidate}, keeping
    for each a clue we annotated over one only a blog's facts explain, then a
    clue whose phrase is the key over one whose phrase only contains it, then
    the fullest annotation, then the newest puzzle.

    An indicator counts only under its own `for` (indicator_keys.clue_pairs),
    so "about" links to a container clue from the container list and not to
    an anagram that used it. Like clue_blocks(), every candidate is on a page this same run
    writes, and the page shows the indicator: a blog's facts are on it only
    for a clue we have not annotated (fetch_puzzle.with_blog_facts).
    """
    found.update(indicator_found(indicator_candidates(puz, page), found))


def indicator_candidates(puz, page):
    """clue_indicators()'s inputs from one page, before any lexicon: [(ours,
    depth, day, puzzle id, entry id, indicators)]. What the page cache stores,
    so a moved indicators.json re-matches a stored page without rendering it
    (tools/page_cache.py PER_ENTRY)."""
    out = []
    for e in puz["entries"]:
        ann = e.get("annotation") or e.get("blog") or {}
        if not ann.get("indicators") or f'id="{esc(entry_id(e))}"' not in page:
            continue
        prose = ann.get("explanation") or {}
        out.append((bool(e.get("annotation")),
                    len((prose.get("walkthrough") or "") + (prose.get("definitionFit") or "")),
                    series_meta.puzzle_day(puz) or date.min, puz["id"], entry_id(e),
                    [{k: i[k] for k in ("text", "for") if k in i} for i in ann["indicators"]]))
    return out


def indicator_found(cands, found=None, lexicon=None):
    """{(type, key): (rank, puzzle id, entry id)} for indicator_candidates()
    matched against indicators.json, best first into a copy of `found`."""
    found = dict(found or {})
    roles = role_lexicon() if lexicon is None else {}
    # The types only our own annotations name (substitution, cycling, palindrome)
    # match against the corpus's counts of their words.
    lex = {**indicator_lexicon(), **{t: roles[t] for t in ROLE_INDICATOR_TYPES}} if lexicon is None else lexicon
    for ours, depth, day, pid, eid, inds in cands:
        pairs = dict(clue_pairs(lex, inds))
        # A selection or deletion indicator also counts under its word's kind.
        for (t, key), exact in list(pairs.items()):
            for kind, (parent, _, _, _) in INDICATOR_KINDS.items():
                if parent == t and key in roles.get(kind, ()):
                    pairs[(kind, key)] = exact
        # A kind's words come from the annotated corpus's counts, which
        # indicators.json need not list under the parent (BEGINNING is a
        # first-letter word it has no letter_selection key for): match the
        # kind's own words under the parent's `for`.
        for kind, (parent, _, _, _) in INDICATOR_KINDS.items():
            if roles.get(kind):
                for (_, key), exact in clue_pairs({parent: roles[kind]}, inds).items():
                    pairs.setdefault((kind, key), exact)
        for (t, key), exact in pairs.items():
            rank = (ours, exact, depth, day)
            if (t, key) not in found or found[(t, key)][0] < rank:
                found[(t, key)] = (rank, pid, eid)
    return found


@functools.cache
def indicator_lexicon_hash():
    """What a stored page's indicator candidates were matched against: the
    lexicon and the corpus's counts of each word's role and kind."""
    data = ROOT / "tools" / "data"
    # Plus clue_pairs' code, which is not in the page fingerprint (OPAQUE): a
    # change to it matches the stored candidates again and renders nothing.
    import code_reach
    pairs = code_reach.key("indicator_keys", ["clue_pairs"])
    return "+".join([pairs] + [str(page_cache.file_hash(p)) for p in
                    (INDICATORS, data / "indicator_roles.json", data / "indicator_kinds.json")])


def ranked_indicators(t):
    """indicators.json's [(key, clues)] for type t, most used first."""
    return sorted({**indicator_lexicon(), **role_lexicon()}[t].items(), key=lambda kv: (-kv[1], kv[0]))


# How many of a type's indicators /learn/ shows: the head, where a beginner's
# time goes. The long tail is one link away on /indicators/.
LEARN_INLINE = 6


def learn_indicators(m):
    """A /learn/ marker, <!-- indicators: TYPE -->, as that clue type's own
    line: its most used indicators, with how many clues used each, and a link
    to the type's full list on /indicators/. Each lesson section carries its
    own, rather than one table of every type at the end of the lesson."""
    t = m.group(1)
    if t not in INDICATOR_TYPES:
        raise SystemExit(f"tools/tutorial.html marks indicators for {t!r}, which "
                         "/indicators/ has no section for (INDICATOR_TYPES).")
    top = ranked_indicators(t)[:LEARN_INLINE]
    if not top:
        return ""
    label = type_label(t)
    words = build_abbreviations.LIST_SEP.join(
        f'<em>{esc(indicator_label(k))}</em>{build_abbreviations.count_html(c)}' for k, c in top)
    return (f'<span class="learn-inds">Most used {label} indicators: {words} '
            f'&middot; <a href="{BASE}/indicators/#{t}">all {label} indicators &rarr;</a></span>')


def indicator_label(key):
    """indicators.json's key as a reader would write it."""
    return re.sub(r"\bspooner(s?)\b", lambda m: "Spooner" + ("’s" if m.group(1) else ""),
                  key.lower())


def indicators_page(found):
    """Every indicator the corpus has seen, by type, most used first.

    The counts are clues, off the solving blogs and this site's own annotations
    (tools/letter_facts.py --lexicons). An indicator links to one clue on a
    puzzle page that uses it (clue_indicators), explained by us where we can.
    """
    lex = indicator_lexicon()
    unknown = sorted(set(lex) - set(INDICATOR_TYPES))
    lex = {**lex, **role_lexicon()}
    types = [t for t in INDICATOR_TYPES if lex.get(t)]
    if unknown:
        raise SystemExit(f"{INDICATORS.relative_to(ROOT)} has indicator types the "
                         f"/indicators/ page does not explain: {', '.join(unknown)}. "
                         "Add each to INDICATOR_TYPES in tools/build_seo_pages.py.")
    # A kind's words are already in its parent's list: counted once.
    counted = [t for t in types if t not in INDICATOR_KINDS]
    families = counted
    kinds_of = {t: [k for k in types if k in INDICATOR_KINDS and INDICATOR_KINDS[k][0] == t]
                for t in families}
    # A list ranks; it does not pad: a word with no example clue on a page this
    # run writes is left off.
    def ranked_indicators(t):
        return [(k, n) for k, n in globals()["ranked_indicators"](t) if (t, k) in found]

    total = sum(len(ranked_indicators(t)) for t in counted)

    def item(t, k, n):
        _, pid, eid = found[(t, k)]
        return (f'<a href="{solve_url(pid, eid)}">{esc(indicator_label(k))}</a>'
                + build_abbreviations.count_html(n))

    # Searches name the kind ("anagram indicators", "reversal indicators"), so
    # the title names the commonest kinds; the count moves to the snippet.
    title = "Cryptic crossword indicators: anagram, reversal, container and more"
    desc = (f"{total:,} cryptic crossword indicators, grouped by what they tell you to do "
            "(anagram, container, reversal, hidden word, homophone and more), ranked by "
            "how many real clues use them, each linked to a clue that does.")
    canonical = f"{BASE}/indicators/"
    crumbs = [("Cryptic Teacher", "/"), ("How cryptic clues work", "/learn/"),
              ("Indicators", "")]
    page_ld = {"@context": "https://schema.org", "@type": "DefinedTermSet",
               "name": "Cryptic crossword indicators", "url": canonical, "description": desc}
    body = [
        masthead(crumbs),
        '<main class="static-main tutorial-static">',
        "<h1>Cryptic crossword indicators</h1>",
        "<p>An indicator is the word in a clue that tells you what to do with the letters. "
        "In <em>Woman found in Oregon or Maine (5)</em>, the words <em>found in</em> say "
        "the answer is hidden in the words that follow: oregO<strong>N OR MA</strong>ine "
        "gives NORMA. Spot the indicator and you know what kind of clue you have.</p>",
        f"<p>These {total:,} indicators were counted in tens of thousands of solved clues, "
        "from solving blogs and from this site's own explanations. The number after each "
        "word is how many clues used it that way. The same word can do more than one job: "
        "<em>about</em> is a container, but it can also mean an anagram. "
        "Each word links to a real clue that uses it.</p>",
        "<p>Jump to: " + build_abbreviations.LIST_SEP.join(
            f'<a href="#{t}">{type_label(t)}</a>' + (
                " (" + ", ".join(f'<a href="#{k}">{KIND_TITLES[k].lower()}</a>' for k in kinds_of[t])
                + ")" if kinds_of[t] else "")
            for t in families) + "</p>",
    ]
    def words(t, ranked, lesson=None, heading=None):
        """An optional h3 and lesson, then the ranked Most used line and All N toggle."""
        top, rest = ranked[:15], ranked[15:]
        out = []
        if not ranked:
            return out
        if heading:
            out.append(f'<h3 id="{heading[0]}">{heading[1]}</h3>')
        if lesson:
            out.append(f"<p>{lesson}</p>")
        out.append("<p><strong>Most used:</strong> "
                   + build_abbreviations.LIST_SEP.join(item(t, k, n) for k, n in top) + "</p>")
        if rest:
            out += [f"<details><summary>All {len(ranked):,}</summary>",
                    "<p>" + build_abbreviations.LIST_SEP.join(item(t, k, n) for k, n in rest) + "</p>",
                    "</details>"]
        return out

    for t in families:
        body += [f'<h2 id="{t}">{type_label(t).capitalize()}</h2>',
                 f"<p>{INDICATOR_TYPES[t]}</p>"]
        subs = kinds_of[t]
        if not subs:
            body += words(t, ranked_indicators(t))
            continue
        used = set()
        for kind in subs:
            used |= set(lex[kind])
            body += words(kind, ranked_indicators(kind), INDICATOR_TYPES[kind],
                          (kind, KIND_TITLES[kind]))
        other = [(k, n) for k, n in ranked_indicators(t) if k not in used]
        if other:
            body += words(t, other, None, (f"{t}-other", "Other"))
    body +=[f'<p class="s-cta"><a class="cta" href="{BASE}/learn/">New to cryptics? '
             f'Learn how the clues work &rarr;</a></p>', "</main>"]
    return head(title, desc, canonical, ld(page_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join(body) + "\n" + FOOTER


# -------------------------------------------------------------------- sitemap

RECENT_DAYS = 60       # puzzle pages in the small, fast-changing sitemap
SITEMAP_MAX = 40000    # URLs per file; the protocol's limit is 50,000


def sitemap_urls(idx, pages=()):
    """(recent, archive): lists of (loc, changefreq, priority, lastmod).

    Recent is everything that changes daily (the site's own pages, the series
    landing pages and year listings) and the puzzles of the last RECENT_DAYS
    before the newest one; archive is every older puzzle. A small file Google
    re-reads often is what gets a new puzzle crawled the day it lands.
    """
    recent = [(f"{BASE}/", "daily", "1.0", None),
              (f"{BASE}/puzzles/", "daily", "0.9", None),
              (f"{BASE}/learn/", "monthly", "0.8", None),
              (f"{BASE}/abbreviations/", "weekly", "0.8", None),
              (f"{BASE}/indicators/", "weekly", "0.8", None),
              (f"{BASE}/difficulty/", "weekly", "0.6", None),
              (f"{BASE}/enjoyment/", "weekly", "0.6", None),
              *[(f"{BASE}/{LABEL_KINDS[k]}/{w}/", "weekly", "0.5", None)
                for k, ws in (("diff", [b.lower() for _, b in difficulty.BANDS]), ("joy", enjoyment.BANDS)) for w in ws],
              (f"{BASE}/setters/", "weekly", "0.6", None),
              *[(f"{BASE}/setters/{s}/", "weekly", "0.4", None) for s in sorted(_SETTERS)],
              (f"{BASE}/showcase/", "weekly", "0.7", None),
              (f"{BASE}/progress/", "daily", "0.5", None)]
    recent += [(u, "weekly", "0.6", None) for u in pages]
    for s, years in listings(idx).items():
        newest = next(iter(years.values()))[0]
        recent.append((site_url(series_path(s)), "daily", "0.9",
                       datestr(newest, "%Y-%m-%d") or None))
        for y, ps_y in years.items():
            recent.append((site_url(listing_path(s, y)), "weekly", "0.6",
                           datestr(ps_y[0], "%Y-%m-%d") or None))
    solved = [p for p in idx["puzzles"] if p.get("hasSolutions")]
    days = [d for p in solved if "year" not in p and (d := series_meta.puzzle_day(p))]
    since = max(days) - timedelta(days=RECENT_DAYS) if days else None
    archive = []
    for p in solved:
        day = None if "year" in p else series_meta.puzzle_day(p)
        url = (f"{BASE}/puzzles/{p['id']}/", "monthly", "0.7", datestr(p, "%Y-%m-%d") or None)
        (recent if day and since and day >= since else archive).append(url)
    return recent, archive


def urlset(urls):
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, freq, prio, lastmod in urls:
        out.append("  <url>")
        out.append(f"    <loc>{loc}</loc>")
        if lastmod:
            out.append(f"    <lastmod>{lastmod}</lastmod>")
        out.append(f"    <changefreq>{freq}</changefreq>")
        out.append(f"    <priority>{prio}</priority>")
        out.append("  </url>")
    out.append("</urlset>")
    return "\n".join(out) + "\n"


def sitemaps(idx, pages=()):
    """[(path, text)]: /sitemap.xml as a sitemap index (the URL Search Console
    holds), sitemap-recent.xml, and the archive in SITEMAP_MAX-URL parts.
    `pages` are generated pages' URLs that only the build knows of."""
    recent, archive = sitemap_urls(idx, pages)
    parts = [("sitemap-recent.xml", recent)] + [
        (f"sitemap-archive-{i // SITEMAP_MAX + 1}.xml", archive[i:i + SITEMAP_MAX])
        for i in range(0, len(archive), SITEMAP_MAX)]
    index = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for name, urls in parts:
        index.append("  <sitemap>")
        index.append(f"    <loc>{BASE}/{name}</loc>")
        if (last := max((u[3] for u in urls if u[3]), default=None)):
            index.append(f"    <lastmod>{last}</lastmod>")
        index.append("  </sitemap>")
    index.append("</sitemapindex>")
    return ([(ROOT / "sitemap.xml", "\n".join(index) + "\n")]
            + [(ROOT / name, urlset(urls)) for name, urls in parts])


# ------------------------------------------------------- homepage crawl links

CURRENT_DAYS = 21      # a paper whose newest puzzle is older is not under "Latest puzzles"
MONTHLY_DAYS = {"azed": 75, "genius": 75, "timesclub": 75}   # a monthly's, answers a month behind it


def homepage_latest(idx, today):
    """Each paper's newest puzzle, for the homepage, and the papers with none.

    A current paper (newest puzzle within CURRENT_DAYS, or a monthly's MONTHLY_DAYS) gets a line: its
    name links its series page, its number opens the solver, and a small
    "answers" link reaches the answer page, as an archive row does. The rest
    (books, finished archives, papers fallen behind) are one line of series links. Every series page
    and every newest answer page is then a link from the front door, which is
    how a crawler finds them; the sitemap alone is a weak signal.
    """
    lines, others = [], []
    for s, years in listings(idx).items():
        hub = f'<a href="{site_url(series_path(s))}">{esc(series_name(s))}</a>'
        p = next(iter(years.values()))[0]
        day = None if series_meta.is_book(s) else series_meta.puzzle_day(p)
        if not day or day < today - timedelta(days=MONTHLY_DAYS.get(s, CURRENT_DAYS)):
            others.append(hub)
            continue
        setter = p.get("setter") or ""
        by = f" by {esc(setter)}" if setter and setter != kind(p) else ""
        title, when = ((row_date(p), "") if number_day(p)
                       else (display_number(p), row_date(p)))
        parts = [hub, f'<a href="{BASE}/puzzles/{p["id"]}/">{esc(title)}</a>{by}']
        if when:
            parts.append(esc(when))
        parts.append(f'<a class="p-answers" rel="nofollow" href="{solve_url(p["id"])}">solve</a>')
        lines.append(f"<li>{build_abbreviations.LIST_SEP.join(parts)}</li>")
    return lines, others


def homepage_nav(idx, today=None):
    """The links that give a crawler somewhere to go from the homepage:
    every series page and each paper's newest puzzle (homepage_latest), then the
    site footer, which alone links the learn pages and the archive: naming them
    twice read as two footers. No older puzzle is linked by name, since a handful
    picked out of the archive reads as random; those are reached through the
    series pages and the sitemaps.
    """
    lines, others = homepage_latest(idx, today or london_today())
    latest = ("" if not lines else
              '\n  <h2>Latest puzzles</h2>\n  <ul class="seo-latest">\n    '
              + "\n    ".join(lines) + "\n  </ul>")
    more = ("" if not others else
            f'\n  <p>More papers: {build_abbreviations.LIST_SEP.join(others)}.</p>')
    return f"""{NAV_START}
<section class="seo-nav">
  <h2>Answers and explanations</h2>
  <p>These are real crosswords from the {papers(idx)}, by the papers' own setters,
     not made-up practice clues. Every puzzle has a page with all its answers, and
     many explain every clue: its definition, its wordplay and how they fit.</p>{latest}{more}
</section>

{FOOTER_BLOCK}
{NAV_END}"""


def patch_homepage(idx):
    path = ROOT / "index.html"
    text = path.read_text(encoding="utf-8")
    # The <head> only: title, descriptions and the JSON-LD blurb are copy about
    # the site as a whole. The body below carries per-puzzle links, where naming
    # one paper is simply what that puzzle is.
    assert_names_all_papers("index.html <head>",
                            text.split("</head>", 1)[0], idx)
    want = f'<meta name="apple-mobile-web-app-title" content="{esc(app_name())}">'
    if want not in text:
        raise SystemExit(f'index.html must carry {want}. That string is the label '
                         'under the Home Screen icon; the generated pages take it '
                         "from site.webmanifest's short_name and this one is "
                         'hand-written, so it is checked rather than trusted.')
    nav = homepage_nav(idx)
    if NAV_START in text and NAV_END in text:
        new = re.sub(re.escape(NAV_START) + r".*?" + re.escape(NAV_END), lambda _: nav,
                     text, flags=re.S)
    else:
        new = re.sub(r"<footer>.*?</footer>", lambda _: nav, text, count=1, flags=re.S)
    return path, new


def moved_page(slug, target, title, body):
    """One "this puzzle is at <url>" page: canonical for a crawler, meta
    refresh for a reader. GitHub Pages cannot answer with a 301, so a URL that
    has moved is a page that says so in both of the ways that count.

    Nothing else: a reader is on it for the instant the refresh takes, and
    there are tens of thousands of them, so the site's full template on each
    would be a large share of the whole site's weight.
    """
    return puzzle_paths.PUZZLE_DIR / slug / "index.html", relative_links(
        bare_head(title, target,
                  f'<meta http-equiv="refresh" content="0; url={esc(target)}">\n')
        + f"<body>\n<p>{body}</p>\n</body>\n</html>\n", PUZZLE_ROOT)


def bare_head(title, canonical, extra=""):
    """The <head> of a page that only points somewhere else: a title, where
    the content really is, and analytics.js behind reader.js, its gate. A page
    somebody reads (a which-paper choice) is counted like any other; a refresh
    that leaves at once never has a reader, so an old address shows up, if at
    all, as the referrer of the page it sends to. No social tags: the card a
    share of it should show is the target's."""
    return ('<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            f"<title>{esc(title)}</title>\n"
            f'<link rel="canonical" href="{esc(canonical)}">\n'
            + extra
            + f'<script src="{asset("reader.js")}"></script>\n'
            + f'<script src="{asset("analytics.js")}"></script>\n</head>\n')


def legacy_ids(solved, ids):
    """A page at every id a puzzle has ever had, pointing at the one it has now.

    An id is in shared links, in indexed pages, and in the key every browser
    saved its progress under, so it has to keep resolving forever. One family
    so far, and it has moved twice: the scanned books were one series PER
    VOLUME ("penguin5-18"), then one series per BOOK with the volume in the
    number ("penguin-5018"), and are one series for the whole SHELF now, with
    a registered book index in the number. Both old spellings are pages here.

    Derived from each puzzle rather than listed, by series.legacy_ids(), so a
    book acquired after the collapse gets its pages without anyone remembering
    to add them. That writes a page for an id that was never published, which
    is harmless for the same reason the bare-number pages below say "is at"
    rather than "has moved": the page's job is to say which puzzle a name
    refers to. A derived id some puzzle holds today (Times book 21's No 24 is
    "times-21024", the paper's No 21,024) is that puzzle's, so it is skipped,
    as app.js's canonicalId checks a real id before an alias.
    """
    for p in solved:
        for was in series_meta.legacy_ids(p.get("series") or "cryptic", p["number"]):
            if was == p["id"] or was in ids:
                continue
            target = f"{BASE}/puzzles/{p['id']}/"
            label = named(p)
            yield moved_page(
                was, target, f"{label} has moved",
                f'This puzzle has a new address: <a href="{target}">{esc(label)}</a>.')


def renamed_ids_pages(solved, taken):
    """A page at every id a commit renamed, pointing at the id its puzzle has now.

    Read from tools/data/renamed_ids.json (tools/renamed_ids.py), which every
    renaming commit carries a row of. Kept forever, as the pages above are: an
    old id is in shared links, indexed pages and saved progress. An old id that
    a puzzle holds today, or that legacy_ids() already answers, is skipped
    (`taken`), and so is one whose puzzle was later deleted or has no page of
    its own to point at (renamed_ids.current).
    """
    paged = {p["id"]: p for p in solved}
    for was, now in sorted(renamed_ids.current(renamed_ids.read(), paged.keys()).items()):
        if was in taken:
            continue
        target = f"{BASE}/puzzles/{now}/"
        label = named(paged[now])
        yield moved_page(
            was, target, f"{label} has moved",
            f'This puzzle has a new address: <a href="{target}">{esc(label)}</a>.')


def legacy_redirects(solved):
    """A page at /puzzles/<bare number>/ for every puzzle, pointing at its id.

    Puzzle pages live at /puzzles/cryptic-30089/, not /puzzles/30089/, so two
    papers cannot claim one directory. The bare-number URLs are indexed and
    shared, and GitHub Pages cannot answer with a 301, so each becomes a page
    that says where its puzzle is in the two ways that count: rel=canonical for a crawler, a meta refresh for a
    reader. Kept forever, not for a grace period — a link somebody sent a friend
    has no expiry, and readers do still arrive on them. Nothing in this repo
    links here, so "nothing links to them" is the wrong test; the right one is
    the top-pages table in tools/ga_report.py.

    Built only at the numbers in BARE_NUMBER_URLS: the 222 puzzles that were
    pages at /puzzles/<number>/ before ids carried their series. Every other
    number was never published bare, and a stub for each of them was ~24k
    pages (~50 MB of the Pages artifact, headers included) that no crawler or
    reader had a URL for. The copy still says "is at" rather than "has moved":
    a number listed there may since have been reached by another paper too.

    A number claimed by more than one paper offers the choice rather than
    guessing, which is the same rule resolve_puzzle() applies on the command
    line: an ambiguous number is a question, never a coin toss.
    """
    by_number = {}
    for p in solved:
        if int(p["number"]) in BARE_NUMBER_URLS:
            by_number.setdefault(str(p["number"]), []).append(p)
    for num, ps in sorted(by_number.items()):
        pretty = f"{int(num):,}"
        if len(ps) == 1:
            target = f"{BASE}/puzzles/{ps[0]['id']}/"
            yield moved_page(num, target, named(ps[0]),
                             f'The page for this puzzle is at <a href="{target}">'
                             f'{esc(named(ps[0]))}</a>.')
            continue
        # A choice is a page somebody reads, so it keeps the site's template.
        title = f"Crossword No {pretty}: which paper?"
        body = (f"<p>More than one paper has a crossword No {pretty}. "
                "Pick the one you want:</p><ul>" + "".join(
            f'<li><a href="{BASE}/puzzles/{p["id"]}/">'
            f'{esc(named(p))}</a></li>' for p in ps)
            + "</ul>")
        yield puzzle_paths.PUZZLE_DIR / num / "index.html", relative_links(
            bare_head(title, f"{BASE}/puzzles/",
                      VIEWPORT + '\n'
                      f'<link rel="stylesheet" href="{asset("style.css")}">\n'
                      f'<script src="{asset("appnav.js")}"></script>\n')
            + '<body class="static-page">\n'
            + masthead([("Cryptic Teacher", "/"), ("Puzzles", "/puzzles/"),
                        (f"No {pretty}", "")])
            + f'<main class="static-main"><h1>{esc(title)}</h1>{body}</main>\n'
            + FOOTER, PUZZLE_ROOT)   # FOOTER already closes body and html


# ------------------------------------------------------------------------ run

#: (solved, neighbours, meta, check, fingerprint, stored) for
#: puzzle_page_job(), set by outputs() before its workers fork.
_PAGES = None


def series_neighbours(stubs):
    """[(newer, older)] for each stub of the newest-first list: the adjacent
    puzzle of the same series, or None. A pager that steps to whatever another
    paper printed the same day is a link to a random puzzle."""
    out, last = [None] * len(stubs), {}
    for i, p in enumerate(stubs):
        s = p.get("series") or "cryptic"
        j = last.get(s)
        out[i] = [stubs[j] if j is not None else None, None]
        if j is not None:
            out[j][1] = p
        last[s] = i
    return [tuple(n) for n in out]


_SETTER_ROWS = (None, {})  # (file stamp, {puzzle id: its rows' json})


def setter_rows(pid):
    """Puzzle `pid`'s rows of tools/data/setter_error.json (keyed "puzzle id/entry id"),
    as json text; None when it has none. A page's key holds them, as the global
    fingerprint leaves the file out (page_cache.PER_PUZZLE). Read again when the
    file's stamp moves."""
    global _SETTER_ROWS
    path = ROOT / "tools/data/setter_error.json"
    try:
        st = path.stat()
        stamp = (st.st_mtime_ns, st.st_size)
    except OSError:
        return None
    if _SETTER_ROWS[0] != stamp:
        by = {}
        for k, v in json.loads(path.read_text(encoding="utf-8")).items():
            by.setdefault(k.split("/", 1)[0], {})[k] = v
        _SETTER_ROWS = (stamp, {p: json.dumps(r, sort_keys=True) for p, r in by.items()})
    return _SETTER_ROWS[1].get(pid)


def page_key(i):
    """Puzzle page i's per-page inputs, under the build's fingerprint: what
    tools/page_cache.py reuses a stored page by. Its puzzle file, its blog
    facts, the part of its index row it prints (page_row), its pager
    neighbours, its setter-error rows and whether its card is drawn; everything else it reads is
    code or data, in the fingerprint."""
    solved, neighbours, meta, _, fp, _ = _PAGES
    path, stub = solved[i]
    pid = stub["id"]
    h = hashlib.sha256()
    # The solver's code is not in fp: the puzzle's view, hashed in its index row,
    # stands for it. A row without the hash makes a key no stored page has.
    view = (meta.get(pid) or {}).get("pageView") or os.urandom(8).hex()
    for part in (fp, view, json.dumps(stub, sort_keys=True, default=str),
                 puzzle_paths.relative(path, ROOT) or str(path),
                 page_cache.blob_id(path),
                 page_cache.blob_id(blog_store.sidecar_of(path)),
                 setter_rows(pid),
                 # Whether the setter's name links to a page: the corpus, not the puzzle, decides.
                 setter_href((meta.get(pid) or {}).get("setter") or ""),
                 json.dumps(page_row(meta.get(pid)), sort_keys=True, default=str),
                 json.dumps(neighbours[i], sort_keys=True, default=str),
                 (ROOT / f"og/{pid}.png").exists()):
        h.update(f"{part}\0".encode("utf-8", "surrogateescape"))
    return h.hexdigest()


def restamp(path, moved, check):
    """The stored page's text with each moved asset's old ?v= value replaced by
    the new one, written to `path` unless `check`; None when an old stamp is
    not in the page (then it is rendered). `moved` is [(rel, old absolute URL)].
    Every form of the URL (absolute, relative, in og:image or the JSON-LD)
    ends in "<rel>?v=<hash>", so replacing that is the render with the new
    hash: a stamp is the only thing an asset's bytes reach in a page."""
    text = Path(path).read_bytes().decode("utf-8")
    for rel, url in moved:
        old, new = f"{rel}?v={url.rsplit('?v=', 1)[1]}", f"{rel}?v={_asset(rel).rsplit('?v=', 1)[1]}"
        if old not in text:
            return None
        text = text.replace(old, new)
    if not check:
        Path(path).write_bytes(text.encode("utf-8"))
    return text


#: The archive a bounded build reads last build's pages from, set by outputs() before its workers fork.
_ARCHIVE = None


def stored_copy(path):
    """Where to read the stored page that belongs at `path`: there, or, for one a bounded build holds in memory and
    has not written (page_archive), a scratch copy. Written to its place and then again with its new stamps, each of
    the 4,000 waited for the disk to end the first write: up to 11 s of a push (run 51143070808)."""
    return path if not _ARCHIVE or path.exists() else _ARCHIVE.scratch(path.parent.name) or path


def reuse_page(i, apply=True):
    """(result, key, why) for puzzle page i of the solved list: `result` is the
    stored page's puzzle_page_job() result when every check passes (its key,
    the abbreviation pairs it looked up, the file on disk), the stamps of the
    assets it asked for rewritten when they moved (`apply`), else None and
    `why` names the check that failed. Shared by
    puzzle_page_job() and the parent-side first pass (reuse_first)."""
    solved, neighbours, meta, check, fp, stored = _PAGES
    path = puzzle_paths.PUZZLE_DIR / solved[i][1]["id"] / "index.html"
    key = page_key(i) if fp else None
    hit = stored.get(key) if key else None
    # Why a page is rendered, by series, for the log: its key moved, a stamped
    # asset it asked for did, or its file is not the one that was written.
    series = solved[i][1].get("series")
    why = f"key:{series}"
    # The store holds the showcase facts the file states; the index row's
    # (difficulty index, tags) move without the page, so they are added fresh.
    row = meta.get(solved[i][1]["id"])
    if hit:
        asked, digest, blocks, cands, lex, found, file_facts, abbrs = hit
        moved = [(rel, url) for rel, url in asked if _asset(rel) != url]
        if not all((pair in annotation.abbreviation_pairs()) == known for pair, known in abbrs):
            why = f"abbr:{series}"
        elif moved and not apply:
            # The parent's first pass leaves a moved stamp to a worker, so it
            # need not read the page: an app.js edit moves every page's, and
            # their files were hashed here and then again by who took them on.
            why = f"asset:{series}"
        elif page_cache.file_hash(at := stored_copy(path)) == digest:
            reused, stale, why = True, False, None
            if at != path and not moved:
                _ARCHIVE.write([path.parent.name])
            if moved:
                # Only a stamp moved: the stored page is the render with the
                # old ?v= values, so the new ones are written into it.
                text = restamp(at, moved, check or at != path)
                if text is None:
                    return None, key, f"asset:{series}"
                if at != path:
                    path.parent.mkdir(exist_ok=True)
                    path.write_bytes(text.encode("utf-8"))
                digest = page_cache.text_hash(text)
                asked = tuple((rel, _asset(rel)) for rel, _ in asked)
                reused, stale, why = False, True, f"asset:{series}"
            if lex != indicator_lexicon_hash():  # the lexicon moved, not the page
                found = indicator_found(cands)
                lex = indicator_lexicon_hash()
            hit = (asked, digest, blocks, cands, lex, found, file_facts, abbrs)
            return ((path, stale, blocks, found, showcase.with_meta(file_facts, row),
                     (key, hit, reused, why)), key, why or "")
        else:
            why = f"file:{series}"
    return None, key, why


def reuse_verdict(i):
    """reuse_page(i) as a worker sends it back: (the stored entry's key, its
    indicators if the lexicon moved, else None) when page i can be reused, else
    None. A key is 64 characters; the result it stands for carries the page's
    clue blocks and candidates."""
    reused, key, _ = reuse_page(i, apply=False)
    if not reused:
        return None
    return key, None if _PAGES[5][key][4] == indicator_lexicon_hash() else reused[3]


def rematched(key):
    """The stored entry's candidates matched against a lexicon that moved since
    the entry was made, None when it did not."""
    entry = _PAGES[5][key]
    return None if entry[4] == indicator_lexicon_hash() else indicator_found(entry[3])


#: {store key: rematched() of it}, once match_ahead() has run: what carry_stale() then need not match itself.
_MATCHED = {}


def match_ahead(stored):
    """Every stored entry matched against today's lexicon, into _MATCHED. No index is asked, so a build that waits
    for one does it meanwhile: 100,000 pages took 12 s after the wait (run 51145360832)."""
    keys = [key for key, entry in stored.items() if entry[4] != indicator_lexicon_hash()]
    if not keys:
        return
    indicator_found([])  # the lexicon, read once, before the fork
    _clue_matches.cache_clear()
    global _TO_MATCH
    _TO_MATCH = stored
    _MATCHED.update(zip(keys, parallel.pmap(_matched_key, keys, chunksize=256)))


#: The store match_ahead()'s workers read, there before the fork.
_TO_MATCH = None


def _matched_key(key):
    """indicator_found() of the entry's candidates. What a clue's indicators match does not hang on the clue, and
    most clues share theirs with others ("about", a container), so it is asked once of each set of them."""
    found = {}
    for ours, depth, day, pid, eid, inds in _TO_MATCH[key][3]:
        for at, exact in _clue_matches(tuple((i.get("text"), i.get("for")) for i in inds)):
            rank = (ours, exact, depth, day)
            if at not in found or found[at][0] < rank:
                found[at] = (rank, pid, eid)
    return found


@functools.cache
def _clue_matches(indicators):
    """((type, key), exact) of each key that a clue with these (text, for) indicators matches."""
    alone = [(0, 0, 0, 0, 0, [{"text": text, "for": what} for text, what in indicators])]
    return tuple((at, rank[1]) for at, (rank, _, _) in indicator_found(alone).items())


def reused_from_store(i, key, again):
    """reuse_page(i)'s result for page i, rebuilt in the parent from the
    stored entry under `key`, which reuse_page has already passed: the same
    tuple reuse_page returns, made from the same entry. `again` is
    rematched(key), made by a worker: in the parent, one page at a time,
    100,000 of them took 24 s of a 96 s build (run 50918759428)."""
    solved, _, meta, _, _, stored = _PAGES
    pid = solved[i][1]["id"]
    asked, digest, blocks, cands, lex, found, file_facts, abbrs = hit = stored[key]
    if again is not None:  # the lexicon moved, not the page
        found = again
        hit = (asked, digest, blocks, cands, indicator_lexicon_hash(), found, file_facts, abbrs)
    return (puzzle_paths.PUZZLE_DIR / pid / "index.html", False, blocks, found,
            showcase.with_meta(file_facts, meta.get(pid)), (key, hit, True, None))


def none_current(stored):
    """Whether every stored entry asked for an asset whose stamp has moved since: then reuse_page() passes no
    page in the first pass, and asking the ~104,000 one by one was 21-35 s of finding that out (runs
    50928779728, 50930011675). The first current entry ends the look.

    CI's cards are cut to their headers (card_heads.cut, all of og/ at once), and those bytes are the same for
    every card, so the first one's stamp is every card's: reading each was 35 s (run 50931040803)."""
    moved, head = collections.Counter(), None

    def is_old(rel, url):
        nonlocal head
        if not rel.startswith("og/"):
            return _asset(rel) != url
        if not head and not (ROOT / rel).exists():
            return True     # the store is newer than the restored cards: page_key() misses for this page too
        if head is None:
            cut = (ROOT / rel).stat().st_size == card_heads.HEAD
            head = _asset(rel).rpartition("?v=")[2] if cut else ""
        return url.rpartition("?v=")[2] != head if head else _asset(rel) != url

    for entry in stored.values():
        old = [rel for rel, url in entry[0] if is_old(rel, url)]
        if not old:
            return False
        moved.update(old)
    if moved:
        print("page cache: no stored page is current; moved: " + ", ".join(
            f"{rel} {n}" for rel, n in moved.most_common(6)), file=sys.stderr)
    return True


def reuse_first(n, none_can=False):
    """[(index, result)] for the pages of 0..n-1 that reuse_page() can reuse,
    and the indexes it cannot. `none_can`: the store is another code's
    (page_cache.by_other_code) or none of it is current (none_current), so no page is asked.

    A warm cache reuses nearly every page, and in puzzle_page_job that costs
    more in the pipe than in the check: each result carries the page's clue
    blocks and candidates back from a worker (a shard's reuse of 10.7k pages
    took 10s on four cores, run 39236355785). Checked serially in the parent
    instead, the ~61k pages took 52s of a 92s step (run 43325878825): a key
    hashes the puzzle file and the check hashes the page on disk. So the
    checks run across the cores and each worker sends back only the key it
    passed, and the few indicators it had to match again (reuse_verdict);
    the parent rebuilds those results from the store
    it already holds, and only the pages that fail go on to render. The same
    checks decide, so the same files come out."""
    if n:
        reuse_verdict(0)  # the lazy tables (assets, abbreviations), once, before the fork
    if none_can:
        return {}, list(range(n))
    got, missed = {}, []
    for i, verdict in enumerate(parallel.pmap(reuse_verdict, range(n), chunksize=256)):
        if verdict is None:
            missed.append(i)
        else:
            got[i] = reused_from_store(i, *verdict)
    return got, missed


def page_digest(pid):
    """The hash of a puzzle's page on disk, None when there is none: what
    a stored entry's digest says the page it describes is."""
    return page_cache.file_hash(puzzle_paths.PUZZLE_DIR / pid / "index.html")


def budget_split(missed, ids, adoptable, first, limit):
    """(render, carry): which of the pages `missed` (indexes of the solved list,
    newest first) a bounded build renders, and which it carries as they are.

    A page with no stored page on disk to carry (`adoptable`: {index: stored
    key}) is rendered whatever the limit: it is new, or the store is cold. A
    page whose id is in `first` (the puzzles the smoke test owes a first check)
    is rendered too, so an edited puzzle is never carried. Of the rest the
    newest are rendered until `limit` pages are, and the others carried: the
    nightly renders them all (nightly-smoke.yml)."""
    render = [i for i in missed if i not in adoptable or ids[i] in first]
    chosen = set(render)
    for i in missed:
        if len(chosen) >= limit:
            break
        chosen.add(i)
    return sorted(chosen), [i for i in missed if i not in chosen]


#: The ids of the puzzle pages a bounded build carried from last build's
#: render, one a line, for tests/test_og_tags.js: those pages were made by older
#: code, so a rule that moved with the code is checked on them by the nightly.
CARRIED_FILE = ROOT / ".pages-carried.txt"


def carry_stale(missed, limit, first, on_disk):
    """(results, still_missed): a bounded build's carried pages, as the stored
    entry that wrote each file on disk describes it, and the indexes to render.
    `on_disk`: page_digest() of each page of the list. Writes CARRIED_FILE."""
    solved, _, _, _, _, stored = _PAGES
    by_digest = {entry[1]: key for key, entry in stored.items()}
    adoptable = {}
    for i in missed:
        if on_disk[i] in by_digest:
            adoptable[i] = by_digest[on_disk[i]]
    ids = [stub["id"] for _, stub in solved]
    render, carry = budget_split(missed, ids, adoptable, first, limit)
    CARRIED_FILE.write_text("".join(f"{ids[i]}\n" for i in carry), encoding="utf-8")
    print(f"page cache: carrying {len(carry)} of {len(missed)} page(s) the code moved "
          f"(limit {limit}); the nightly renders them", file=sys.stderr)
    indicator_found([])  # the lexicon, read once, before the fork
    late = [i for i in carry if adoptable[i] not in _MATCHED
            and stored[adoptable[i]][4] != indicator_lexicon_hash()]
    _MATCHED.update(zip((adoptable[i] for i in late),
                        parallel.pmap(rematched, [adoptable[i] for i in late], chunksize=256)))
    again = [_MATCHED.get(adoptable[i]) for i in carry]
    return {i: reused_from_store(i, adoptable[i], found) for i, found in zip(carry, again)}, render


#: Where each render worker leaves its running totals (set by render_timed() before the fork; None
#: elsewhere, and nothing is recorded): one json file a worker, read back by the parent.
_TIMES_DIR = None
#: This worker's {phase: [wall s, cpu s]}, its job count and when its first job began.
_TIMES = {"phases": {}, "jobs": 0, "began": None}


def _lap(name, last):
    """Charge the time since `last` ((wall, cpu) of the previous lap) to phase `name`; the new mark."""
    now = (time.perf_counter(), time.process_time())
    t = _TIMES["phases"].setdefault(name, [0.0, 0.0])
    t[0] += now[0] - last[0]
    t[1] += now[1] - last[1]
    return now


def _save_times(every=16):
    """Every `every` jobs, this worker's totals and what the kernel counted for it, to its file."""
    _TIMES["jobs"] += 1
    if not _TIMES_DIR or _TIMES["jobs"] % every:
        return
    import resource
    ru = resource.getrusage(resource.RUSAGE_SELF)
    out = {"phases": _TIMES["phases"], "jobs": _TIMES["jobs"], "wall": time.perf_counter() - _TIMES["began"],
           "cpu": ru.ru_utime + ru.ru_stime, "maxrss_mb": ru.ru_maxrss / 1024, "majflt": ru.ru_majflt,
           "minflt": ru.ru_minflt, "nvcsw": ru.ru_nvcsw, "nivcsw": ru.ru_nivcsw, "load": os.getloadavg()[0]}
    tmp = Path(_TIMES_DIR) / f"{os.getpid()}.tmp"
    tmp.write_text(json.dumps(out), encoding="utf-8")
    os.replace(tmp, Path(_TIMES_DIR) / f"{os.getpid()}.json")


def render_timed(missed):
    """parallel.pmap(puzzle_page_job, missed), and on stderr what the workers spent: seconds of
    wall and CPU by phase summed over the workers, their own wall against CPU, peak resident
    size, major page faults, context switches, and the load average before and after."""
    global _TIMES_DIR
    import shutil
    import tempfile
    _TIMES_DIR = tempfile.mkdtemp(prefix="page-times-")
    load0, began = os.getloadavg()[0], time.monotonic()
    try:
        out = parallel.pmap(puzzle_page_job, missed)
        mine = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(_TIMES_DIR).glob("*.json"))]
    finally:
        shutil.rmtree(_TIMES_DIR, ignore_errors=True)
        _TIMES_DIR = None
    if mine:
        phases = collections.defaultdict(lambda: [0.0, 0.0])
        for w in mine:
            for name, (wall, cpu) in w["phases"].items():
                phases[name][0] += wall
                phases[name][1] += cpu
        print(f"build_seo_pages: render workers: {len(mine)} workers, {sum(w['jobs'] for w in mine)} of "
              f"{len(missed)} jobs counted, in {time.monotonic() - began:.0f}s; by phase (wall/cpu seconds, "
              "summed): " + ", ".join(f"{k} {v[0]:.0f}/{v[1]:.0f}" for k, v in phases.items()), file=sys.stderr)
        print("build_seo_pages: render workers: " + "; ".join(
            f"wall {w['wall']:.0f}s cpu {w['cpu']:.0f}s maxrss {w['maxrss_mb']:.0f}MB majflt {w['majflt']} "
            f"minflt {w['minflt']} vcsw {w['nvcsw']} ivcsw {w['nivcsw']}" for w in mine), file=sys.stderr)
        print(f"build_seo_pages: render load average {load0:.1f} before, {os.getloadavg()[0]:.1f} after, "
              f"{os.cpu_count()} cpus", file=sys.stderr)
    return out


def puzzle_page_job(i):
    """Render, check and write puzzle page i of the solved list, in a worker,
    or reuse last build's (tools/page_cache.py).

    Returns (path, stale, blocks, found, facts, stored): whether the file on
    disk differed, this page's own clue_blocks() and clue_indicators()
    candidates, which outputs() merges in page order into exactly what one
    serial pass builds, what /showcase/ needs to know about the puzzle, and
    (key, entry, reused) for the store, or None with the store off.
    The text stays in the worker, so no page crosses a pipe.
    """
    solved, neighbours, meta, check, fp, stored = _PAGES
    path = puzzle_paths.PUZZLE_DIR / solved[i][1]["id"] / "index.html"
    mark = (time.perf_counter(), time.process_time())
    if _TIMES["began"] is None:
        _TIMES["began"] = mark[0]
    reused, key, why = reuse_page(i)
    mark = _lap("reuse-check", mark)
    if reused:
        _save_times()
        return reused
    puz, text, blocks, found, file_facts, entry, mark = render_page(i, mark)
    assert path == puzzle_paths.PUZZLE_DIR / puz["id"] / "index.html"
    row = meta.get(solved[i][1]["id"])
    result = (path, write_output(path, text, check), blocks, found,
              showcase.with_meta(file_facts, row),
              (key, entry, False, why) if key else None)
    _lap("write", mark)
    _save_times()
    return result


def render_page(i, mark):
    """Everything that decides puzzle page i's text and its stored entry, apart from reuse, timing
    and the write (puzzle_page_job). tools/page_cache.py fingerprints this, not the job: an edit
    here re-renders every page, an edit to the job's timing or reuse does not.

    Returns (puzzle, text, blocks, found, file facts, entry, lap mark); `mark` is the lap clock."""
    global _ASKED
    solved, neighbours, meta = _PAGES[:3]
    row = meta.get(solved[i][1]["id"])
    # The list is newest-first, so "next" is the older neighbour.
    prev_p, next_p = neighbours[i]
    _ASKED = set()
    annotation.ABBR_ASKED = set()  # view() glosses leaves as the file is read
    try:
        puz = with_blog_facts(read_puzzle_view(solved[i][0]))
        mark = _lap("read-and-view", mark)
        page = puzzle_page(puz, row, prev_p, next_p)
        asked = tuple((rel, _asset(rel)) for rel in sorted(_ASKED))
        abbrs = tuple((pair, pair in annotation.abbreviation_pairs())
                      for pair in sorted(annotation.ABBR_ASKED))
        mark = _lap("page", mark)
    finally:
        _ASKED = None
        annotation.ABBR_ASKED = None
    blocks = {}
    clue_blocks(blocks, puz, page)
    cands = indicator_candidates(puz, page)
    found = indicator_found(cands)
    mark = _lap("blocks-and-indicators", mark)
    text = omit_end_tags(relative_links(page, PUZZLE_ROOT))
    file_facts = showcase.file_facts(puz)
    entry = (asked, page_cache.text_hash(text), blocks, cands, indicator_lexicon_hash(), found,
             file_facts, abbrs)
    mark = _lap("links-and-hash", mark)
    return puz, text, blocks, found, file_facts, entry, mark


def glossary_blocks(pages):
    """{letters: {fragment: [candidate]}} for the letters the glossary has, over every page's own clue_blocks(): item 2
    both of a stored entry and of a puzzle_page_job() result. By fragment, so that clue_links() searches a fragment
    many clues share once a word, and no second pass over the 1.9 million candidates groups them."""
    keys = {letters_of(k) for said in build_abbreviations.by_word().values() for k in said}
    blocks = {}
    for page in pages:
        for key in page[2].keys() & keys:
            frags = blocks.get(key)
            if frags is None:
                frags = blocks[key] = {}
            for c in page[2][key]:
                at = frags.get(c[0])
                if at is None:
                    frags[c[0]] = [c]
                else:
                    at.append(c)
    return blocks


def best_found(results):
    """{indicator: the best candidate for it} over every page's own indicator_found(), the first of equals."""
    found = {}
    for r in results:
        for key, cand in r[3].items():
            if key not in found or found[key][0] < cand[0]:
                found[key] = cand
    return found


def glossary_puzzles(glossary):
    """The ids of the puzzles the glossary page's words link into, each once."""
    return [*dict.fromkeys(re.findall(r'[?]p=([^&"]+)&amp;c=', glossary))]


def write_output(p, text, check):
    """Check one generated file and write it if it changed; whether it did."""
    assert_no_root_relative(p, text)
    assert_no_answer_links(p, text)
    if p.exists() and p.read_text(encoding="utf-8") == text:
        return False
    if not check:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return True


def once():
    """claim(path), which refuses a path claimed before."""
    claimed = set()

    def claim(p):
        # Before the write for every page but the puzzle pages, whose paths
        # are their ids and so cannot collide with each other.
        if p in claimed:
            raise SystemExit(f"{p.relative_to(ROOT)} is generated twice: two outputs "
                             "claim one URL, and only one of them could be served")
        claimed.add(p)
    return claim


def write_part(part, check):
    """([(path, stale)], each kind of page's seconds, the page cards linked) of one part, its pages written.
    A kind is the first part of a path under the site: where the step's "other pages" time goes."""
    claim = once()
    cards, done, spent, last = set(PAGE_CARDS), [], collections.Counter(), time.monotonic()
    before = resource.getrusage(resource.RUSAGE_SELF)
    for p, text in part():
        claim(p)
        done.append((p, write_output(p, text, check)))
        now = time.monotonic()
        rel = p.relative_to(ROOT).parts
        kind_of = rel[0] if rel[0] != "puzzles" or len(rel) < 3 else (
            "puzzles/series" if rel[1] == "series" else "puzzles/<id>")
        spent[kind_of] += now - last
        last = now
    # For the log: a part that is slow in wall and not in cpu waits for a core or for memory.
    use = resource.getrusage(resource.RUSAGE_SELF)
    print(f"build_seo_pages: part {part.__name__} ended: cpu {use.ru_utime - before.ru_utime:.1f}s user "
          f"{use.ru_stime - before.ru_stime:.1f}s system, faults {use.ru_minflt - before.ru_minflt} minor "
          f"{use.ru_majflt - before.ru_majflt} major", file=sys.stderr)
    return done, spent, {k: v for k, v in PAGE_CARDS.items() if k not in cards}


def pages_of_index(stubs, check):
    """write_part() of each of the three parts of the site that need the index alone, a process each: none reads what
    another writes. outputs() runs this beside the puzzle pages and holds every path to theirs."""
    if os.environ.get(INDEX_WAIT):
        wait_for(INDEX_WAIT)
    idx = index_json()
    set_setters(idx)
    meta = {p["id"]: p for p in idx["puzzles"]}

    def lists():
        yield from legacy_redirects(stubs)
        live = meta.keys() | {p["id"] for p in idx.get("unlisted", [])}
        derived = list(legacy_ids(stubs, live))
        yield from derived
        yield from renamed_ids_pages(stubs, live | {path.parent.name for path, _ in derived})
        yield puzzle_paths.PUZZLE_DIR / "index.html", hub_page(idx)
        yield from series_pages(idx)

    def years():
        yield from listing_pages(idx)
        yield from setter_pages()

    def labels():
        yield ROOT / "learn" / "index.html", learn_page()
        yield ROOT / "difficulty" / "index.html", difficulty_page(idx)
        yield from label_pages(idx)
        yield ROOT / "progress" / "index.html", progress_page(idx)

    return [wait() for wait in [parallel.aside(write_part, part, check) for part in (lists, years, labels)]]


#: A file with the ids of the puzzles the glossary page links, which a build that reads its stored pages off an archive
#: leaves for the next one (tests.yml keeps it in a cache). It says which pages to hold as the archive goes by; one
#: missing, or old, costs time and nothing else.
LINKED = "CT_PAGE_LINKED"


def linked_before():
    """The ids an earlier build left at LINKED; none when there is no such file."""
    try:
        return Path(os.environ[LINKED]).expanduser().read_text(encoding="utf-8").split()
    except (KeyError, OSError):
        return []


def fingerprint_aside():
    """page_cache.fingerprint() begun in a process of its own, 2 s beside the puzzle list; the function returned waits
    for it and leaves in page_cache what it leaves behind (_CLEAN, which blob_id() reads)."""
    def both():
        return page_cache.fingerprint(), dict(page_cache._CLEAN)
    wait = parallel.aside(both)

    def got():
        fp, clean = wait()
        page_cache._CLEAN.clear()
        page_cache._CLEAN.update(clean)
        return fp
    return got


def outputs(check=False, first=False, limit=None, first_ids=None):
    """Every generated file as (path, stale): the puzzle pages first, written
    across the cores by puzzle_page_job(), then the rest, one at a time.

    first=True (`--reuse-first`) checks the pages the store can reuse in this
    process and sends only the rest to the workers (reuse_first); it is the
    deploy's fast path for a push that only added puzzles. `limit`
    (`--render-limit N`, with first) bounds the render: of the
    pages whose key moved, those whose id is in the file `first_ids` and those with no
    stored page on disk are rendered, then the newest up to N pages, and the
    rest stay as the last build wrote them (carry_stale), their facts read from
    the stored entry. That build's store is then not saved.

    Pages are written as they are made and only their paths kept, because the
    site does not fit in memory: tens of thousands of puzzle pages.
    """
    global _PAGES, _ARCHIVE
    started = time.monotonic()
    # Of the code and the tracked files it names, none of which the index build writes (it restamps index.html).
    fingerprint = fingerprint_aside() if os.environ.get(INDEX_WAIT) else page_cache.fingerprint
    solved = puzzles()
    stubs = [stub for _, stub in solved]
    neighbours = series_neighbours(stubs)
    took("the puzzle list", started)
    # Begun before the stored pages are loaded: forked with those 5 GB in memory, whatever the two then touched was
    # copied, and carrying the pages took 20 s, not 2 (lab run 51146552098).
    apart = parallel.aside(pages_of_index, stubs, check)
    if os.environ.get(STORE_WAIT):
        os.environ["PAGE_STORE_MATCHED"] = wait_for(STORE_WAIT)
        took("the wait for the stored pages", started)
    archive = ahead = None
    if os.environ.get(PAGE_ARCHIVE):
        if not first or limit is None or check:
            raise SystemExit(f"{PAGE_ARCHIVE} goes with --reuse-first --render-limit: only those pages are written")
        # Handed over as they pass: the pages a build bounded so renders, and some for the new ones among them.
        linked = linked_before()
        archive = page_archive.opened(os.environ[PAGE_ARCHIVE], [*(stub["id"] for stub in stubs[:limit + 500]), *linked])
        took("the archive of the stored pages", started)
        if archive and linked:
            # Of those, not the pages this build may render: its workers write them. All are there before they begin.
            mine = {stub["id"] for stub in stubs[:limit + 500]}
            ahead = parallel.aside(archive.write_held, [i for i in linked if i not in mine])
    if os.environ.get(LOAD_WAIT):
        wait_for(LOAD_WAIT)
        took("the wait to load the store", started)
    stored = archive.store() if archive else page_cache.load()
    took("the page store's load", started)
    # A bounded build asks this of every page it does not render, which is nearly all.
    on_disk = None
    if first and limit is not None and not check:
        ids = [stub["id"] for stub in stubs]
        on_disk = [archive.hash.get(i) for i in ids] if archive else parallel.pmap(page_digest, ids, chunksize=256)
        took("the hashes of the stored pages", started)
    if os.environ.get(INDEX_WAIT):
        fp = fingerprint()
        took("the page fingerprint", started)
        if first:   # what else can be known of the stored pages without the index
            none_can = page_cache.by_other_code(fp) or none_current(stored)
            took("whether any is current", started)
            if limit is not None and stored:
                match_ahead(stored)
                took("the stored indicators matched again", started)
        if archive and stored:
            # Nearly the pages this build's glossary will link, as it carries nearly every page the last one made. Where an
            # earlier build left word of them (LINKED) they are in memory, and the few that are not are made (opened_too):
            # looked for here, they were another pass through the archive, 14 s of two cores beside the render.
            if not linked:
                ahead = parallel.aside(lambda: archive.write(
                    i for i in glossary_puzzles(abbreviations_page(glossary_blocks(stored.values()))) if i not in archive.held))
        wait_for(INDEX_WAIT)
        took("the wait for the index", started)
    first_ids = set(Path(first_ids).read_text(encoding="utf-8").split()) if first_ids else frozenset()
    idx = index_json()
    # The whole-site copy checks go before this process writes any page; a refusal ends the build.
    home = patch_homepage(idx)
    set_setters(idx)
    # The manifest is hand-written and generates nothing, but it is copy about
    # the whole site — an installed icon's description — so it is held to the
    # same rule as the pages that are generated.
    assert_names_all_papers("site.webmanifest",
                            (ROOT / "site.webmanifest").read_text(encoding="utf-8"), idx)
    meta = {p["id"]: p for p in idx["puzzles"]}
    claim = once()

    claim(home[0])
    yield home[0], write_output(*home, check)
    if os.environ.get(HOME_READY):
        Path(os.environ[HOME_READY]).touch()
    took("the index", started)

    def words():
        glossary = abbreviations_page(glossary_blocks(results))
        yield ROOT / "abbreviations" / "index.html", glossary
        if archive:
            ids = glossary_puzzles(glossary)
            if os.environ.get(LINKED):
                Path(os.environ[LINKED]).expanduser().write_text("\n".join(ids), encoding="utf-8")
            since = time.monotonic()
            opened_too(ids)
            took("the carried pages the smoke test opens", since)

    # A process of its own: behind the glossary it added its seconds to the longest of these.
    def indicators():
        # Relative, like the puzzle pages: thousands of example links.
        yield ROOT / "indicators" / "index.html", relative_links(indicators_page(best_found(results)), "../")

    def picks():
        facts = [r[4] for r in results if r[4]["id"] in meta]
        yield ROOT / "enjoyment" / "index.html", enjoyment_page(idx, facts)
        secs = showcase.sections(facts)
        yield ROOT / "showcase" / "index.html", showcase_page(secs, meta)
        yield from showcase_list_pages(secs, meta)
        yield from sitemaps(idx, [f"{BASE}/showcase/{slug}/"
                                  for slug, *_, full in secs if full])

    def opened_too(ids):
        """The puzzle pages the smoke test opens and this build carries, on disk: the clues the glossary links
        (static_checks.js follows each) and the first puzzle with no hints (degraded_open.js). Those not written ahead
        are taken from memory or made here: another pass through the archive takes longer than rendering a few."""
        global _PAGES
        plain = (p["id"] for p in idx["puzzles"] if not p.get("annotated") and p.get("hasSolutions") and "blog" not in p)
        ids = [*ids, *itertools.islice(plain, 10)]
        archive.write(i for i in ids if i in archive.held)
        at = {stub["id"]: i for i, stub in enumerate(stubs)}
        _PAGES = solved, neighbours, meta, check, fp, {}   # in this process alone: with nothing stored, each is rendered
        made = [puzzle_page_job(at[i]) for i in ids if i in at and not (puzzle_paths.PUZZLE_DIR / i / "index.html").exists()]
        print(f"build_seo_pages: {len(ids)} carried page(s) the smoke test opens, {len(made)} rendered for it", file=sys.stderr)

    if not os.environ.get(INDEX_WAIT):
        fp = fingerprint()
        took("the page fingerprint", started)
        if first:
            none_can = page_cache.by_other_code(fp) or none_current(stored)
    if not fp:
        stored = {}
    _PAGES, _ARCHIVE = (solved, neighbours, meta, check, fp, stored), archive
    keep, reused, why = {}, 0, collections.Counter()
    if ahead and linked:
        ahead()
        took("the wait for the pages an earlier glossary linked", started)
    if first:
        if archive and not none_can:
            archive.write_all()   # reuse_page() opens each page it asks about
        got, missed = reuse_first(len(solved), none_can)
        took("the reuse check", started)
        CARRIED_FILE.unlink(missing_ok=True)
        if limit is not None and not check and fp:
            carried, missed = carry_stale(missed, limit, first_ids, on_disk)
            got.update(carried)
            took(f"carrying {len(carried)} page(s)", started)
        # Of an archive's pages, one not held is of the `first_ids` or new, and is rendered: finding those ~60 took a
        # second pass through the whole archive, 13 s beside a push's other work.
        got.update(zip(missed, render_timed(missed)))
        took(f"the render of {len(missed)} page(s)", started)
        results = [got[j] for j in range(len(solved))]
    else:
        results = parallel.pmap(puzzle_page_job, range(len(solved)))
    if ahead and not linked:
        ahead()
        took("the wait for the pages the glossary links", started)
    for path, stale, *_, kept in results:
        if kept:
            reused += kept[2]
            keep[kept[0]] = kept[1]
            if kept[3]:
                why[kept[3]] += 1
        claim(path)
        yield path, stale
    # The pages made of what the puzzle pages hold, in this process and one after another. Forked, each copied what it
    # walked of the 5 GB of stored pages (a reference counted is a write), this process's walk beside them too, and the
    # runner swapped: 35 s of a push's build for 10 s of work.
    made_of_pages = [write_part(part, check) for part in (words, indicators, picks)]
    _PAGES = _ARCHIVE = None
    if fp:
        print(f"page cache: reused {reused} of {len(solved)} puzzle page(s)", file=sys.stderr)
        if why:
            print("page cache: rendered because " + ", ".join(
                f"{k} {n}" for k, n in why.most_common(12)), file=sys.stderr)
        if os.environ.get("GITHUB_OUTPUT"):  # the deploy saves the store after a big render
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
                out.write(f"rendered={len(solved) - reused}\n")
                # In Save the puzzle pages' cache key, where the next build's
                # tools/cache_warmth.py reads it back.
                out.write(f"fingerprint={fp}\n")
        # A bounded build's entries are not all this fingerprint's: not saved.
        if not check and limit is None and not page_cache.may_skip_save(len(solved) - reused, fp):
            page_cache.save(keep)
            took("the page store's save", started)
    took("the puzzle pages", started)

    spent = collections.Counter()
    for done, took_each, cards in [*apart(), *made_of_pages]:
        spent.update(took_each)
        PAGE_CARDS.update(cards)
        for p, stale in done:
            claim(p)   # against the puzzle pages and the other parts: write_part() saw only its own
            yield p, stale
    print("build_seo_pages: other pages by kind: " + ", ".join(
        f"{k} {v:.1f}s" for k, v in spent.most_common(8)), file=sys.stderr)
    took("the other pages", started)
    _TO_THE_END.append(locals())


#: Commands to wait on, for a build started before what it needs is there (tests.yml starts it beside the index
#: build): one that ends once last build's pages and the card heads are unpacked, and prints the key they were
#: restored under, and one that ends once puzzles/index.json and the --first-ids file are written.
STORE_WAIT = "CT_PAGE_STORE_WAIT"
INDEX_WAIT = "CT_INDEX_WAIT"
#: A file to make once index.html is written, before the puzzle pages: tests.yml starts the page checks then.
HOME_READY = "CT_HOME_READY"
#: And one that ends once nothing else is filling the disk. The store is 4.7 GB of objects; loaded while the index
#: build's puzzle files were still being unpacked it took the memory their unwritten bytes were held in, and both
#: went at the disk's speed: 24 to 63 s, not 5.
LOAD_WAIT = "CT_PAGE_LOAD_WAIT"
#: Last build's pages as the archive they were cached in, not unpacked (page_archive.py), for a bounded build.
PAGE_ARCHIVE = "CT_PAGE_ARCHIVE"


#: What outputs() made, held until the process ends: giving back its ~5 GB object by object takes seconds, the exit none.
_TO_THE_END = []


def wait_for(env):
    """Run the command env variable `env` holds; the last line it printed. One that fails ends the build."""
    out = subprocess.run(os.environ[env], shell=True, check=True, stdout=subprocess.PIPE, text=True).stdout
    return (out.strip().splitlines() or [""])[-1]


def took(what, since):
    """One phase's seconds on stderr, for the deploy log: which part of the
    step to look at when its budget is hit."""
    print(f"build_seo_pages: {what} by {time.monotonic() - since:.1f}s", file=sys.stderr)


# The site root as seen from /puzzles/<id>/, the directory every puzzle page and
# redirect lives in.
PUZZLE_ROOT = "../../"

#: A </p> or </li> that HTML lets a page leave out, because what follows ends
#: the element anyway: the browser builds the same page without it.
OPTIONAL_END = re.compile(r"</p>(?=<(?:p>|p |ul>|details>|/details>|/article>))|</li>(?=<li>|</ul>)")


def omit_end_tags(page):
    """page without the end tags HTML makes optional: ~3% of the puzzle pages'
    bytes. Done to the finished text, so everything that builds or tests a page
    sees whole elements."""
    return OPTIONAL_END.sub("", page)


def relative_links(page, root):
    """page with every href and src to this site made relative to root, bar
    rel=canonical.

    BASE is thirty bytes, and a puzzle page links home a dozen times; across the
    puzzle pages that would be tens of megabytes of one repeated string. The
    canonical keeps it, as do og:url, og:image and the JSON-LD, which are
    content= and JSON rather than href/src: all of them are read by machines
    that want an absolute URL.
    """
    # str.split rather than one regex: the pattern has no literal prefix for the
    # engine to skip ahead by, so it tried every position of a 100 KB page.
    needle, bare = f'="{BASE}/', f'="{root}'
    parts = page.split(needle)
    out = [parts[0]]
    for before, part in zip(parts, parts[1:]):
        for name in ("href", "src"):
            if before.endswith(name):
                head = before[:-len(name)]
                if (not head or not (head[-1].isalnum() or head[-1] == "_")) \
                        and not head.endswith('rel="canonical" '):
                    out.append(bare)
                    break
        else:
            out.append(needle)
        out.append(part)
    return "".join(out)


def assert_no_root_relative(path, text):
    """No generated link may start at /.

    Relative hrefs are what let the generated pages be opened straight off
    disk, and what make a move to another host or path a one-line change to
    BASE instead of a rewrite.

    Nothing in a browser catches a wrong link — the page renders fine and only a
    crawler notices — so it is checked here, where every generated href passes
    through. Links are absolute (BASE + path) or relative to the page.
    """
    if path.suffix != ".html":
        return
    bad = [m.group(1) for m in re.finditer(r'(?:href|src)="(/[^/][^"]*)"', text)]
    if bad:
        raise SystemExit(f"root-relative links in {path.relative_to(ROOT)} (the site lives "
                         f"at {BASE}/, so these 404):\n  " + "\n  ".join(bad[:20]))


# The pages a reader browses for puzzles to try. Their puzzle links open the
# app (solve_url); the answer pages are for search engines.
READER_PAGES = ("learn", "abbreviations", "indicators", "difficulty", "enjoyment", "showcase")
ANSWER_LINK = re.compile(r'href="[^"]*\bpuzzles/(?!series/)[^/"?#]+/[^"]*"')
# A puzzle row in a list (hub_row). The chooser legacy_redirects() writes for an old
# /puzzles/<number>/ is not one: it was an answer page's URL, and its links
# are where that page went.
ROW_LIST = re.compile(r'<ul class="s-index">(.*?)</ul>', re.S)
ROW_LINK = re.compile(r'<li><a href="([^"]*)"')


def assert_no_answer_links(path, text):
    """No reader page links a puzzle's answer page, and every list row's own
    link, the one a reader clicks, opens the app: an archive row may add a
    small "answers" link beside it, and nothing more."""
    if path.suffix != ".html":
        return
    reader = (path.parent in (ROOT / "showcase", ROOT / "setters")
              or path.parent.parent in (ROOT / "showcase", ROOT / "setters", ROOT / "difficulty", ROOT / "enjoyment"))
    bad = [h for rows in ROW_LIST.findall(text) for h in ROW_LINK.findall(rows)
           if reader and "?p=" not in h or not reader and "?p=" in h]
    if path.name == "index.html" and (
            path.parent.name in READER_PAGES and path.parent.parent == ROOT
            or reader):
        bad += ANSWER_LINK.findall(text)
    if bad:
        raise SystemExit(f"{path.relative_to(ROOT)} links puzzles to their answer pages; "
                         "a reader's puzzle link opens the app (solve_url):\n  "
                         + "\n  ".join(bad[:20]))


def orphans(files):
    """Per-puzzle output directories under puzzles/ that this run does not write.

    Output is decided by the index, so the set of directories that should exist
    is known exactly on every run; a directory outside that set is one no future
    run will ever rewrite. Left alone they accumulate silently — a renamed
    puzzle leaves its old page behind serving stale content at a live URL,
    with nothing on disk to say it is dead.

    The rule is narrow on purpose, because this walks the directory that also
    holds the site's real data:

      * only direct child DIRECTORIES of puzzles/, and the listing directories
        puzzles/series/<series>/<year>/, are candidates, so no flat
        puzzles/<series>-<number>.* file can be reached at all;
      * a source folder, puzzles/<series>/ (or authored/) holding
        <year>/<id>.json files, is never a candidate;
      * a directory qualifies only if its entire content is one index.html,
        which is the exact shape this generator creates;
      * and only if that index.html is not one this run is about to write.

    A bare-numeric directory legacy_redirects() still writes (one of
    BARE_NUMBER_URLS) is NOT an orphan; any other one is, and goes. The test for a dead page is "this run
    does not write it", never a guess from the name.

    Anything that does not fit the shape is returned as a leftover rather than
    removed — an unexpected file under puzzles/ is a question, not a target.
    """
    # Strings and scandir, not Paths: ~70k directories, and Path objects built,
    # hashed and sorted for each were ~8s of a ~10s step (run 44984839816).
    # scandir's entries know their type without a stat. The same candidates,
    # the same tests, the same answer.
    series_dir = os.fspath(puzzle_paths.PUZZLE_DIR / "series")
    sources = {os.path.dirname(os.path.dirname(os.fspath(p))) for p in puzzle_paths.puzzle_files()}
    wanted = {os.path.dirname(os.fspath(p)) for p in files} | {series_dir} | sources
    dead, unexpected = [], []

    def consider(entry):
        if entry.path in wanted or not entry.is_dir():
            return
        (dead if os.listdir(entry.path) == ["index.html"] else unexpected).append(Path(entry.path))

    with os.scandir(puzzle_paths.PUZZLE_DIR) as top:
        for entry in top:
            consider(entry)
    # series/<series>/<year>/ is the one nested shape, so it gets the same test.
    if os.path.isdir(series_dir):
        with os.scandir(series_dir) as listed:
            for each in [e.path for e in listed if e.is_dir()]:
                with os.scandir(each) as years:
                    for entry in years:
                        consider(entry)
    return sorted(dead), sorted(unexpected)


def option(argv, name):
    """The word after `name` in argv, or None."""
    try:
        return argv[argv.index(name) + 1] if name in argv else None
    except IndexError:
        raise SystemExit(f"{name} takes a value")


def write_home(idx):
    """index.html as a full build leaves it, from the index: all the smoke test needs of a page build, which
    the index build does for it while it writes the index (fetch_puzzle.INDEX_BESIDE)."""
    write_output(*patch_homepage(idx), False)


def main():
    if "--home" in sys.argv:  # index.html alone, as a full build leaves it
        write_home(index_json())
        return 0
    # The page store and the puzzle list are millions of objects that live to the end, and each full collection
    # walked every one: a loop over the 111,000 puzzles that takes a tenth of a second took five.
    gc.disable()
    check = "--check" in sys.argv
    # Each file is compared, written and dropped as it is made; only the paths
    # are kept, for orphans().
    files, stale = set(), []
    limit, first_ids = option(sys.argv, "--render-limit"), option(sys.argv, "--first-ids")
    if limit is not None and not (limit.isdigit() and "--reuse-first" in sys.argv):
        raise SystemExit("--render-limit takes a page count, and goes with --reuse-first")
    for p, changed in outputs(check, first="--reuse-first" in sys.argv,
                              limit=None if limit is None else int(limit), first_ids=first_ids):
        files.add(p)
        if changed:
            stale.append(p)
    since = time.monotonic()
    dead, unexpected = orphans(files)
    for d in unexpected:
        print(f"LEFTOVER: {d.relative_to(ROOT)} is not a generated page directory "
              "— left alone")
    if check:
        for d in sorted(dead):
            print(f"ORPHAN: {d.relative_to(ROOT)}")
        if stale or dead:
            for p in sorted(stale):
                print(f"STALE: {p.relative_to(ROOT)}")
            print("run python3 tools/build_seo_pages.py")
            return 1
        print(f"{len(files)} generated page(s) up to date")
        return 0
    for d in dead:
        (d / "index.html").unlink()
        d.rmdir()
        if d.parent.parent == puzzle_paths.PUZZLE_DIR / "series" and not any(d.parent.iterdir()):
            d.parent.rmdir()          # a series with no listing pages left
    page_card.write_spec(PAGE_CARDS)
    took("the orphan scan and the page card list", since)
    print(f"{len(files)} page(s); wrote {len(stale)} changed; "
          f"{len(dead)} orphan(s) removed")
    return 0


if __name__ == "__main__":
    status = main()
    atexit._run_exitfuncs()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(status)   # not an exit that frees every object first (_TO_THE_END)
