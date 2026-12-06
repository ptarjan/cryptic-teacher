"""Which planned units (scans and reads) are of an edition that prints the solution of a filed puzzle still
lacking answers, so the queue (edition_queue.by_urgency) leads with them (Paul 12-05/06: scan reading is for
getting solutions first). Pure date arithmetic over the unanswered puzzles of each series and each unit's own
"date": no directory scan, no page read. The Times' hosts are fa.host_days; another paper's are the next issue and,
for a Saturday puzzle (a prize that prints later), the Saturday lags in SATURDAY_LAGS (the lags measured on the
puzzles that did get answers, 12-06 gap audit: Telegraph +9, FT +7 and +14, Independent as FT)."""
import datetime
import time

import file_archive_org_puzzles as fa

#: Days after a Saturday puzzle that may print its solution: the Monday, a week on, the Monday week after, a fortnight.
SATURDAY_LAGS = (2, 7, 9, 14)
#: Seconds the answerless puzzles of a series are kept before filed_state is asked of its files again.
KEEP_SECONDS = 600

_KEPT = {}


def host_dates(series, day):
    """The dates of the editions that may print the solution of the `series` puzzle of `day`."""
    if series == fa.SERIES:
        return set(fa.host_days(day))
    if day.weekday() == 5:
        return {day + datetime.timedelta(days=k) for k in SATURDAY_LAGS}
    if day.weekday() == 6:
        return {day + datetime.timedelta(days=7)}
    return {day + datetime.timedelta(days=1)}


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
