"""Which planned units (scans and reads) are of an edition that prints the solution of a filed puzzle still
lacking answers, so the queue (edition_queue.by_urgency) leads with them (Paul 12-05/06: scan reading is for
getting solutions first). Pure date arithmetic over the unanswered puzzles of each series and each unit's own
"date": no directory scan, no page read. The Times' hosts are fa.host_days; another paper's are LAGS (measured on
the puzzles that did get answers, 12-06 gap audit)."""
import datetime
import time

import file_archive_org_puzzles as fa

#: Days after a puzzle that print its solution, per series and puzzle weekday (Monday 0), as the answers already read
#: say (12-06, ledgers' solutionFrom against the puzzle's edition, 20,000 verdicts; a lag under 1% of its weekday's left out):
#: the FT's Monday prize prints the next day or a fortnight on (486 and 460 cases) and its Saturday's a fortnight (578) or a
#: week on (166); the Telegraph's Saturday prize the Monday week after (+9: 325 of 345; +2 5; +7, the next Saturday's page: 781 of the 875 Telegraph pages the
#: fetcher was asked for on 12-07 for puzzles lacking answers are Saturdays, 181 of them untagged without it); the Independent's Saturday a
#: week on (754 of 758); the Sunday papers' a week on. Every other weekday: the next issue (+1: 1,100 of 1,150 a weekday).
LAGS = {
    "ftcryptic": {0: (1, 14), 5: (7, 14), 6: (14,)},
    "telegraph": {5: (9, 2, 7)},
    "independent": {5: (7,)},
    "sundaytel": {6: (7,)},
    "sundaytimes": {6: (7,)},
    "indysunday": {6: (7,)},
}
#: A weekday with no entry: the next issue.
NEXT_ISSUE = (1,)
#: Seconds the answerless puzzles of a series are kept before filed_state is asked of its files again.
KEEP_SECONDS = 600

_KEPT = {}


def host_dates(series, day):
    """The dates of the editions that may print the solution of the `series` puzzle of `day`."""
    if series == fa.SERIES:
        return set(fa.host_days(day))
    lags = LAGS.get(series, {}).get(day.weekday(), NEXT_ISSUE)
    return {day + datetime.timedelta(days=k) for k in lags}


def unanswered_days(series, now=None):
    """{date} of the filed puzzles of `series` with every clue and not every answer (fa.answerless_puzzles), kept
    KEEP_SECONDS."""
    now = time.monotonic() if now is None else now
    got = _KEPT.get(series)
    if got is None or now - got[0] > KEEP_SECONDS:
        held = fa.held_dates(series)
        got = _KEPT[series] = (now, [d for d in fa.answerless_puzzles(series, held).values()
                                     if isinstance(d, datetime.date)])
    return got[1]


def serving_counts(series, days):
    """{edition date: how many of the unanswered puzzle days `days` it may print the solution of}."""
    out = {}
    for day in days:
        for host in host_dates(series, day):
            out[host] = out.get(host, 0) + 1
    return out


def _papers():
    """{key: Paper} of every paper a unit may name: FILERS and the papers a run reads too (fa.ALSO)."""
    return {q.key: q for q in (*fa.FILERS.values(), *(x for v in fa.ALSO.values() for x in v))}


def _date(unit):
    try:
        return datetime.date.fromisoformat(str(unit.get("date") or "")[:10])
    except ValueError:
        return None


_COUNTED = {}


def _answerless(series):
    """(the dates of `series`' answerless puzzles, serving_counts of them), kept while unanswered_days is."""
    days = unanswered_days(series)
    got = _COUNTED.get(series)
    if got is None or got[0] is not days:
        got = _COUNTED[series] = (days, frozenset(days), serving_counts(series, days))
    return got[1], got[2]


def _rel_date(rel):
    """The date an edition's rel names ("GaleFT1994UKEnglish/1994-04-26", "NewsUK1999UKEnglish/1999-02-09_66432"), or None."""
    name = str(rel).rpartition("/")[2]
    try:
        return datetime.date.fromisoformat(name[:10])
    except ValueError:
        return None


def supplies(paper, unit, answerless=None):
    """How many filed puzzles with every clue and a blank answer (fa.answerless_puzzles; a cold solve's filled ones are none)
    the edition of `unit` (its own date, or the date of a page its `needs` name) is or prints the solution of: its own puzzle
    lacks answers, or it is a host of one (host_dates). 0 for a paper of no series or a unit naming no date. `answerless`:
    {series: (dates, serving_counts)} (tests); else worked out from the filed puzzles."""
    days = {d for d in (_rel_date(r) for r in (unit.get("rel"), *(unit.get("needs") or ()))) if d}
    paperobj = _papers().get(paper)
    if not days or paperobj is None:
        return 0
    series = fa.filing_series(paperobj)
    own, counts = (answerless or {}).get(series) or _answerless(series)
    return sum((d in own) + counts.get(d, 0) for d in days)


def tag(scans, reads, counts=None):
    """(scans, reads) ((rank, paper's place, plan's place, unit) tuples) with each unit of an edition that prints a
    filed puzzle's missing answers carrying "serves": how many such puzzles. `counts`: {series: serving_counts()}
    (tests); else worked out from the filed puzzles."""
    mine = {} if counts is None else counts
    papers = _papers()

    def counts_of(paper):
        paperobj = papers.get(paper)
        if paperobj is None:
            return {}
        series = fa.filing_series(paperobj)
        if series not in mine:
            mine[series] = serving_counts(series, unanswered_days(series))
        return mine[series]

    def mark(tuples):
        out = []
        for rank, k, n, u in tuples:
            day = _date(u) if u.get("kind") in ("scan", "read") else None
            hits = counts_of(u.get("paper")).get(day, 0) if day else 0
            out.append((rank, k, n, {**u, "serves": hits}) if hits else (rank, k, n, u))
        return out
    return mark(scans), mark(reads)
