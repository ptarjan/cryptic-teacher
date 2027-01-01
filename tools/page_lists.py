"""The pages that list puzzles: the hub, each series and year, and /showcase/.

Part of tools/build_seo_pages.py, which imports every name here.
"""

from datetime import date, datetime

import build_abbreviations  # one glossary, rendered into every page that shows it
import series as series_meta  # what each series IS; see tools/series.py
import site_words
from page_html import BASE, ROOT, esc, site_url, solve_url, static_page
from page_rows import datestr, display_number, kind, named, number_day, papers, position, row_date
from page_badges import diff_badge, difficulty_strip, explained_badge, joy_badge, series_badge, unrated_badge
from page_redirects import bare_head


def hub_row(p, note=None, paper=True, full=True):
    """One archive row. Every listing page is made of these and nothing else.
    With `note` it is a showcase row: what is unusual about the puzzle takes
    the place of the hints badges, which say nothing about why it was picked.
    `paper` False drops the paper from a page about one paper, and `full`
    False drops "full hints" from a list whose every puzzle has them.
    The row opens the puzzle in the app; an archive row adds a small link to
    its answer page, which is how a crawler reaches every one (homepage_nav)."""
    d = p.get("difficulty") or {}
    when = row_date(p)
    # The date column carries the date on every row. A date-keyed paper prints
    # no number, so its title slot names the publisher instead ("Canberra
    # Times", series.date_numbered()), as pickerRow in app.js does.
    title = (series_meta.date_numbered()[p.get("series")] if number_day(p)
             else display_number(p))
    badge = (diff_badge(d["band"], False, d.get("percentile")) if d.get("band") else unrated_badge(p.get("unrated"))) + joy_badge(p.get("joy"), False)
    # The app's hintsBadge() in the same words: ours, a blog's (the index's
    # `blog`, see has_blog_hints), or none.
    hints = ((said_badge("full", "full hints", "full") if full else "") if p.get("annotated")
             else said_badge("auto blog", f"hints via {p['blog']}", "blog", blog=p["blog"]) if p.get("blog")
             else said_badge("auto", "answers only", "answers"))
    # Same coverage axis as the hints badge, same neutral colour — see
    # sourceBadge() in app.js.
    ours = ("" if not p.get("solutionsUnofficial")
            else said_badge("auto", "a few unverified answers", "unverifiedFew") if p["solutionsUnofficial"] == "few"
            else said_badge("auto", "unverified answers", "unverified"))
    if note is not None:
        hints, ours = (f'<span class="badge feature">{esc(note)}</span>' if note else ""), ""
    # Every row is badged, because the numbers alone ("No 1,393" among the
    # 30,000s) don't explain themselves and an unbadged row reads as one we
    # forgot rather than as the default. Mirrors seriesBadge() in app.js.
    series = series_badge(p.get("series") or "cryptic", p.get("setter") or "", paper)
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


def said_badge(cls, label, key, **values):
    """A badge whose meaning (site_words.badge) is its tooltip, which web/tips.js shows on a tap."""
    return explained_badge(cls, label, site_words.badge(key, **values))


def paper_rows(ps):
    """The rows of a page about one paper: what every row would repeat is left off them all."""
    full = not all(p.get("annotated") for p in ps)
    return f'<ul class="s-index">{"".join(hub_row(p, paper=False, full=full) for p in ps)}</ul>'


# The archive is one page per series per year, under /puzzles/series/, and the
# hub only links to those: a single list of every puzzle would run to megabytes.
# A year of the busiest series is ~315 rows, about 100 KB.
# "series" is not a puzzle id, bare number or legacy id, so it cannot collide.
UNDATED = "undated"


def series_blurb(series, ps, books_listed=True):
    """The app's sentence about a series, as HTML, for a page listing the puzzles ps.

    A books page lists which books its puzzles came out of, read off ps itself:
    the registry also holds books not acquired yet. The all-puzzles page,
    with books_listed False, gives only how many.
    """
    text = site_words.series_blurbs().get(series)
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
            f'<h2><a href="{site_url(series_path(s))}">{esc(series_name(s))}</a></h2>'
            + series_blurb(s, every, books_listed=False)
            + difficulty_strip(series_name(s), every)
            + f'<details class="s-fold"><summary>Every year{year_span(years)}</summary>'
            f'<p class="s-years">{links}</p></details></section>')

    list_ld = {"@context": "https://schema.org", "@type": "CollectionPage",
               "name": title, "url": canonical, "description": desc}

    body = [
        "<h1>Cryptic crossword answers and explanations</h1>",
        f"<p>{puzzles(n_all)}, by paper and year.</p>",
        *sections,
    ]
    return static_page(title, desc, canonical, crumbs, list_ld, body)


def puzzles(n):
    return f"{n:,} puzzle{'' if n == 1 else 's'}"


def year_span(years):
    """", 1998 to 2026", or nothing for a paper with no dated puzzle."""
    dated = sorted(y for y in years if y != UNDATED)
    return "" if not dated else f", {dated[0]}" + (f" to {dated[-1]}" if len(dated) > 1 else "")


def year_links(series, years):
    """A series' years as links: the one way the hub and the series page list them."""
    return build_abbreviations.LIST_SEP.join(
        f'<a href="{site_url(listing_path(series, y))}">{esc(y)}</a>'
        for y in years)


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
              "Every one has hints taken from a solving blog's write-up."
              if blogged == len(ps) else
              "Some have hints taken from a solving blog's write-up.")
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
            + (" ".join(filter(None, (ours, theirs))) or "There are no hints yet."))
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
        f"<h1>{esc(label)}</h1>",
        series_blurb(series, ps),
        difficulty_strip(label, ps),
        f"<p>{puzzles(len(ps))}</p>",
        paper_rows(ps),
        *([f'<nav class="s-pager">{" ".join(nav)}</nav>'] if nav else []),
    ]
    return static_page(title, desc, canonical, crumbs, list_ld, body)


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
    body = [f"<h1>{esc(heading)}</h1>"]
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
            f"<h2>{'Last puzzle' if ended else 'Today' if day == today else 'Latest'}</h2>",
            f'<ul class="s-index">{hub_row(latest, paper=False)}</ul>',
            f'<p class="s-cta"><a class="cta" rel="nofollow" href="{solve_url(latest["id"])}">Solve it with hints &rarr;</a></p>',
            blurb,
            difficulty_strip(name, every),
            "<h2>Recent puzzles</h2>",
            paper_rows(every[1:RECENT + 1]),
        ]
    else:
        title = f"{name}: cryptic crossword answers and explanations, by year"
        desc = ("Cryptic crosswords reprinted in books" if series_meta.is_book(series)
                else f"{name} crosswords") + ", by year, with the answer to every clue."
        body += [blurb, difficulty_strip(name, every)]
    body += ["<h2>Every year</h2>", f'<p class="s-years">{links}</p>']
    list_ld = {"@context": "https://schema.org", "@type": "CollectionPage",
               "name": title, "url": canonical, "description": desc}
    return static_page(title, desc, canonical, crumbs, list_ld, body)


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
    body = ["<h1>Unusual puzzles</h1>",
            "<p>Most cryptics follow one pattern. These break it, or set a record.</p>",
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
             "and year &rarr;</a></p>"]
    list_ld = {"@context": "https://schema.org", "@type": "CollectionPage",
               "name": title, "url": canonical, "description": desc}
    return static_page(title, desc, canonical, crumbs, list_ld, body)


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
        body = [f"<h1>{esc(heading)}</h1>", f"<p>{esc(blurb)}</p>",
                '<ul class="s-index">'
                + "".join(hub_row(meta[f["id"]], note) for f, note in cards) + "</ul>",
                f'<p class="s-cta"><a class="cta" href="{BASE}/showcase/">More unusual '
                "puzzles &rarr;</a></p>"]
        list_ld = {"@context": "https://schema.org", "@type": "CollectionPage",
                   "name": title, "url": canonical, "description": blurb}
        yield (ROOT / "showcase" / slug / "index.html",
               static_page(title, blurb, canonical, crumbs, list_ld, body))
