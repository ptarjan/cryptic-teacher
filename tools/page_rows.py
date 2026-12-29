"""The list of listed, solved puzzles, and how one is named, numbered and dated.

Part of tools/build_seo_pages.py, which imports every name here.
"""

import json
import re
from datetime import date

import series as series_meta  # what each series IS; see tools/series.py
from fetch_puzzle import puzzle_files  # one glob, one reader for every tool
from puzzle_io import puzzle_is_solved, read_puzzle_file  # one glob, one reader for every tool
import puzzle_paths  # one puzzles/ for every tool
import row_cache  # solved_stub's rows, read once per file version


# The fields a puzzle is named, dated and addressed by: all a neighbour's pager
# link or a redirect page reads of it.
STUB_KEYS = ("id", "series", "number", "date", "year")


def solved_stub(path):
    """(path, stub) for a listed puzzle with every solution, else None: the
    rule index_build.reindex() uses for hasSolutions, which decides whether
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
    rows = row_cache.cached_map("page_rows",solved_stub_row, files, roots={"solved_stub"})
    out = [(path, stub) for path, stub in zip(files, rows) if stub]
    # Chronological, matching index_build.reindex(). Sorting on the number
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
    # Whole words: a script's addEventListener names no Listener.
    named = {n for n in present if re.search(rf"\b{re.escape(n)}\b", text)}
    if named and named != present:
        raise SystemExit(
            f"{where}: names {sorted(named)} but the collection also holds "
            f"{sorted(present - named)}. Copy about the whole site names every "
            f"paper in it or none of them — see papers() in page_rows.py.")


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
