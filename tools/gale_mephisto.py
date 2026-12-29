"""The Sunday Times' Mephisto puzzles on Gale's Sunday Times Historical Archive (STHA).

Mephisto (the barred-grid cryptic) is printed in the Sunday Times' magazine
section from 1957 (No. 29 is 1958-03-02, No. 107 1961-03-05; fortnightly at first, its solution the Sunday after) and the archive ends with 2006. One
row per Sunday of each of two kinds (gale_docs.MEPHISTO_KIND, the puzzle's
page, and MEPHISTO_SOLUTION_KIND, the "Solution to Mephisto Crossword No N"
page): a Sunday with none is a cached miss, so wanted() lists them all.
tools/gale_fetch.py saves the PDFs under "Gale crosswords/Mephisto/Fetched" and
".../Solutions" (the layout of TimesJumbo) for the desktop's reader.
"""
import bisect
import datetime
import re

#: No 1's date: the solution page of 6 January 1957 thanks the entrants "for a first appearance" and puts the next
#: puzzle on 20 January, so the first was printed a fortnight before its solution.
FIRST, LAST = datetime.date(1956, 12, 23), datetime.date(2006, 12, 31)
#: {number: why} of the puzzles Gale cannot give: its copy of their issue lacks the pages they were printed on.
ABSENT = {704: "1 October 1972: page 50 puts Mephisto in the Magazine, and Gale's copy ends at page 72 without it"}
TITLED = re.compile(r"mephisto\W+(?:crossword\W+)?no\W{0,3}(\d{1,4})\b", re.IGNORECASE)


def wanted():
    """[date] of each Sunday from FIRST to LAST, newest first."""
    d = FIRST
    out = []
    while d <= LAST:
        out.append(d)
        d += datetime.timedelta(days=7)
    return out[::-1]


def dated(by_number, docs):
    """{number: print date} of the puzzles not filed that the lookups (`docs`, gale_docs.CACHE) date, given the filed
    ones `by_number` {number: ISO date}. The weekly pace says little here (fortnightly for years, weeks skipped), so:
    a page whose Gale title prints its number; and between two dated numbers, the Sundays with a page, when there are
    exactly as many as the numbers between them. No 1 is FIRST's."""
    filed = {n: datetime.date.fromisoformat(d) for n, d in by_number.items() if d and isinstance(n, int)}
    head = "STHA/mephisto/"
    pages = {datetime.date.fromisoformat(k[len(head):]): e.get("title") or ""
             for k, e in docs.items() if k.startswith(head) and "doc" in e}
    out = {} if 1 in filed else {1: FIRST}
    for day, title in sorted(pages.items()):
        m = TITLED.search(title)
        n = int(m[1]) if m else None
        # A title Gale's OCR misread stands out of order among the filed ones.
        if n and n not in filed and all((k < n) == (d < day) for k, d in filed.items()):
            out.setdefault(n, day)
    anchors = sorted({0: FIRST - datetime.timedelta(days=1), **out, **filed}.items())
    taken, days = {d for _, d in anchors}, sorted(pages)
    for (n1, d1), (n2, d2) in zip(anchors, anchors[1:]):
        between = [d for d in days[bisect.bisect_right(days, d1):bisect.bisect_left(days, d2)] if d not in taken]
        if len(between) == n2 - n1 - 1:
            out.update(zip(range(n1 + 1, n2), between))
    return out
