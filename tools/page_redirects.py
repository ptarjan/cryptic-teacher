"""The redirect and which-paper pages of URLs a puzzle no longer lives at.

Part of tools/build_seo_pages.py, which imports every name here.
"""

import json

import renamed_ids  # the ids commits renamed, for their redirect pages
import series as series_meta  # what each series IS; see tools/series.py
import puzzle_paths  # one puzzles/ for every tool
from page_html import BASE, FOOTER, ROOT, VIEWPORT, asset, esc, masthead
from page_write import PUZZLE_ROOT, relative_links
from page_rows import named


# The numbers /puzzles/<number>/ was ever a real page at; see legacy_redirects().
BARE_NUMBER_URLS = frozenset(json.loads(
    (ROOT / "tools/data/bare_number_urls.json").read_text(encoding="utf-8"))["numbers"])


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
