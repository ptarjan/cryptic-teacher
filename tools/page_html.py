"""What every page is made with: escaping, stamped asset URLs, the head, the masthead and the footer.

Part of tools/build_seo_pages.py, which imports every name here.
"""

import functools
import html
import itertools
import json
from pathlib import Path

import damaged_print
import quotes  # curl(): clue text is stored straight, shown curled
from stamp_assets import asset_url  # content-hashed asset URLs
# Which clue a puzzle's card shows, and how to describe it. Imported rather than
# reimplemented: the alt text has to describe the picture that was actually
# drawn, and only the generator knows which clue that was.
from make_og_card import alt_text as card_alt
from make_og_card import DEFAULT_ENTRY, DEFAULT_PUZZLE  # the site card's clue
import page_card  # the card of every page that is not a puzzle


# Every page card head() linked this run, for make_og.sh --pages to draw.
PAGE_CARDS = {}

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://cryptic.paultarjan.com"
# The home page for anyone: BASE alone reopens a returning solver's puzzle (the head of index.html decides).
HOME = f"{BASE}/#home"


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


def clue_html_text(clue, words=False):
    """The clue as a page prints it. `words`: its count is of the words it leads to, not of its light
    (source_rows.words_counted), and says so."""
    text = quotes.curl(clue.get("text", ""))   # one for one, so italics offsets hold
    cuts = sorted({0, len(text)} | {p for r in clue.get("italics", ())
                                   for p in (r["at"], r["at"] + r["length"])
                                   if 0 <= p <= len(text)})
    out = []
    for a, b in itertools.pairwise(cuts):
        piece = esc(text[a:b])
        italic = any(r["at"] <= a < r["at"] + r["length"] for r in clue.get("italics", ()))
        out.append(f"<i>{piece}</i>" if italic else piece)
    if clue.get("bold"):
        out = ["<b>", *out, "</b>"]
    if count := clue.get("damagedCount") or clue.get("enumeration"):
        out.append(f"{' ' if text else ''}({'clued words: ' if words else ''}{esc(count)})")
    if clue.get("countNote"):
        out.append(f" {esc(quotes.curl(clue['countNote']))}")
    if clue.get("damaged"):
        out.append(f" <small>[print damaged: each {damaged_print.MARK} is a lost letter]</small>")
    if clue.get("damagedCount"):
        out.append(" <small>[print damaged: the count is partly lost]</small>")
    return "".join(out)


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
# the value is 0. The home-screen app's tab bar (web/appnav.js, web/shared.css) pads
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
{extra}<link rel="stylesheet" href="{asset("site.css")}">
<script src="{asset("site.js")}"></script>
</head>
<body class="static-page">
"""


# A puzzle on screen gets one short line of it: app.css drops the .foot-more spans while the app shows a puzzle
# (html.ct-solve), and a puzzle's own page takes PUZZLE_FOOTER.
COPYRIGHT = "Clues and grids &copy; their publishers, quoted for study and review."

FOOTER_BLOCK = f"""<footer>
  <p class="muted">{COPYRIGHT}<span class="foot-more"> The explanations and hints are this site's own.
  <a href="{BASE}/">Solve a puzzle with hints</a> &middot;</span>
  <a href="{BASE}/puzzles/">All puzzles</a> &middot;
  <a href="{BASE}/learn/">How cryptic clues work</a><span class="foot-more"> &middot;
  <a href="{BASE}/abbreviations/">Crossword abbreviations</a> &middot;
  <a href="{BASE}/indicators/">Crossword indicators</a> &middot;
  <a href="{BASE}/difficulty/">How difficulty is rated</a> &middot;
  <a href="{BASE}/enjoyment/">How enjoyment is rated</a> &middot;
  <a href="{BASE}/showcase/">Unusual puzzles</a> &middot;
  <a href="{BASE}/progress/">Progress</a> &middot;
  <a href="https://github.com/ptarjan/cryptic-teacher">Source code</a></span>.</p>
</footer>"""

PAGE_END = """
</body>
</html>
"""
FOOTER = FOOTER_BLOCK + PAGE_END
# No links: a puzzle page's one line of them is its pager, and the listing pages and sitemaps are the crawl path.
PUZZLE_FOOTER = f"""<footer>
  <p class="muted">{COPYRIGHT}</p>
</footer>""" + PAGE_END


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
        to = HOME if href == "/" else site_url(href)
        parts.append(f"<span aria-current=\"page\">{esc(label)}</span>" if last
                     else f"<a href=\"{esc(to)}\">{esc(label)}</a>")
    return f"""<header>
  <div class="brand">
    <a class="home-link" href="{HOME}"><strong>Cryptic Teacher</strong></a>
    <p class="tagline">Real published crosswords, with hints that show how each clue works.</p>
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


def static_page(title, description, canonical, crumbs, data, body, lesson=False, after=()):
    """A whole page that is not a puzzle's: the head with `data` and the crumbs as structured data, the masthead,
    `body` (a list of lines) in its <main>, then the lines `after` it and the footer. `lesson` is the wider prose
    layout of /learn/."""
    main = '<main class="static-main tutorial-static">' if lesson else '<main class="static-main">'
    return (head(title, description, canonical, ld(data) + ld(breadcrumb_ld(crumbs)))
            + "\n".join([masthead(crumbs), main, *body, "</main>", *after]) + "\n" + FOOTER)
