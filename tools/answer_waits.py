"""Filed puzzles with every clue and not every answer, and the reads that owe them their printed solution. The Times's
hosts are fa.host_days' (fa.solution_hosts); here are the other papers whose solution days LAGS holds.

Two records keep a read from being made twice for one page, code and puzzle: a host's "solOnly" names the puzzles it was
read for ("asked"), and a read's row names those filed short when it was made ("answersAsked")."""
import datetime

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


#: The reason of a solutions-only read of another paper's host (tools/reasons/*host_lagged; fa.lagged_hosts).
HOST_LAGGED = "solution host of a filed puzzle lacking answers"
#: The due reason of a read owed a puzzle filed with its clues since it was made (tools/reasons/*filed_since_read).
FILED_SINCE_READ = "filed with its clues since its page was read, its linked solution read now"


def puzzle_days(day, lags, weekday_default=(1,)):
    """The dates of the puzzles whose solution an edition of `day` may print, `lags` ({weekday: (days after,)}, any
    other weekday `weekday_default`) as LAGS holds a series'."""
    reach = max((k for ks in (*lags.values(), weekday_default) for k in ks), default=0)
    days = (day - datetime.timedelta(days=k) for k in range(1, reach + 1))
    return [d for d in days if (day - d).days in lags.get(d.weekday(), weekday_default)]


def short(state):
    """Whether filed_state `state` is every clue and not every answer."""
    return bool(state) and state[1] and not state[0]


def host_wants(paper, day):
    """[numbers] of `paper`'s series' filed short puzzles whose solution its edition of `day` may print; [] for the
    Times (fa.solution_hosts) and a series with no measured days."""
    import file_archive_org_puzzles as fa
    series = fa.filing_series(paper)
    lags = LAGS.get(series)
    if lags is None or series == fa.SERIES or day is None:
        return []
    held = fa.held_dates(series)
    return sorted(n for p in puzzle_days(day, lags, NEXT_ISSUE) for n in held.on_day.get(p, ())
                  if short(fa.filed_state(series, n)))


def unasked(only, wants):
    """Whether a host's current solutions-only read `only` (None: none) is owed once more for `wants`."""
    return bool(set(wants) - set((only or {}).get("asked") or ()))


def asked(rel, verdicts):
    """[numbers] of `verdicts` (a read of edition `rel`) whose filed puzzle is short now, after the read."""
    import file_archive_org_puzzles as fa
    series = fa.filing_series(fa.paper_of(fa.CACHE / rel))
    return sorted({v["number"] for v in verdicts if isinstance(v, dict) and isinstance(v.get("number"), int)
                   and short(fa.filed_state(series, v["number"]))})


def owed(row, state_of, seen=None):
    """Whether ledger `row` holds a verdict with no solution read, of a number in `seen` (those its last read saw
    linked), whose puzzle
    (state_of(number): its filed_state) is filed short and was not so when the row was read: a puzzle filed with its
    clues since (file_typed_pages), which no other reason reads again, the links standing as they were."""
    seen = set(row.get("solutionsSeen") or ()) if seen is None else seen
    done = set(row.get("answersAsked") or ())
    return any(v.get("number") in seen and v["number"] not in done and not v.get("solutionFrom")
               and short(state_of(v["number"])) for v in row.get("verdicts") or ())
