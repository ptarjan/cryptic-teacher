#!/usr/bin/env python3
"""Which Canberra Times article prints a Canberra puzzle's solution: the one place that rule lives.

From 1982 the paper prints an English cryptic and an Australian cryptic (and a Quick crossword) every day,
each with its own "Yesterday's solution" grid, so a cryptic's solution is in the NEXT day's article of ITS
series, not the next crossword article (the Quick's, or the other cryptic's, grid fits no held puzzle: measured
on 34 saved grids, 27 did not). tools/solutions_wanted.py (the want list's edition) and tools/fetch_trove.py
(which fetches the grid and writes pairs.tsv) both pair through candidates().

One exception, which same_series does not make: from 1989 the Quick's article prints both "Yesterday's quick" and
"Yesterday's cryptic" as two square zones of its own, so a cryptic's printed solution may sit in the Quick article of the
next day. tools/fetch_trove.py `solutions --thumbnails` (solve_by_thumbnail) takes that one only when the thumbnail's
blocks are the puzzle's own (thumbnail_for), never by its place or caption: the Quick's own solution cannot match.

Only a lag of one day is measured ("Yesterday's solution"). A puzzle whose next day has no article of its
series in Trove's index gets no candidate; that is an index gap, not a rule.
"""
import datetime
import json
import re


def series_key(title):
    """Which of the paper's crosswords a title is: "quick", "english cryptic", "australian cryptic",
    "cryptic", "solution" (a solution-only article) or "crossword"."""
    t = (title or "").lower()
    if "quick" in t:
        return "quick"
    for k in ("english", "australian"):
        if k in t and "cryptic" in t:
            return f"{k} cryptic"
    if "cryptic" in t:
        return "cryptic"
    return "solution" if "solution" in t else "crossword"


def same_series(own, other):
    """Whether an article of series `other` may hold the solution of a puzzle of series `own` (None: unknown)."""
    if other == "solution":
        return own != "quick"
    if own in (None, "crossword"):
        return other != "quick"
    if own == "cryptic":
        return other in ("cryptic", "crossword")
    return other == own


def own_series(path, title_of):
    """series_key of the article a puzzle file (`path`, or None) was filed from, `title_of(article id)` giving
    that article's title (None when unknown); None when it cannot be told."""
    try:
        with open(path) as f:
            m = re.search(r"/article/(\d+)", json.load(f)["source"]["url"])
    except (OSError, TypeError, KeyError, ValueError):
        return None
    title = title_of(m.group(1)) if m else None
    return series_key(title) if title else None


def candidates(hits_of, own, day, lags=(1,)):
    """[(article id, date, title)] that may print the solution of a puzzle of series `own` from `day`, best
    first: per lag in `lags` (days later; 1 is "Yesterday's solution"), the articles of its series, then
    solution-only ones. `hits_of(date)` gives that date's crossword articles as (id, title)."""
    out = []
    for lag in lags:
        d = day + datetime.timedelta(days=lag)
        hits = [(a, d, t) for a, t in hits_of(d) if same_series(own, series_key(t))]
        out += [h for h in hits if series_key(h[2]) != "solution"] + [h for h in hits if series_key(h[2]) == "solution"]
    return out
