"""The year before which no cryptic crossword in this corpus was printed (the Guardian's began in 1929).

One constant for the integrity check (puzzle_integrity: a puzzle dated before it is a misfiled page) and for the queue
(edition_queue.plan: an edition dated before it is neither scanned nor read, its puzzle could never be filed). Kept in a
module of its own so the queue imports it without puzzle_integrity's weight."""
import datetime
import re

EARLIEST_YEAR = 1930

_DAY = re.compile(r"(?:^|/)(\d{4})-(\d{2})-(\d{2})$")


def before_cryptics(rel):
    """Whether edition `rel` ("Item/1926-03-13", or a bare date) is dated before EARLIEST_YEAR; False for a rel with no day."""
    m = _DAY.search(str(rel or ""))
    if not m:
        return False
    try:
        return datetime.date(*map(int, m.groups())).year < EARLIEST_YEAR
    except ValueError:
        return False


def without_early(units):
    """`units` (dicts holding "rel") with those of editions dated before EARLIEST_YEAR left out."""
    return [u for u in units if not before_cryptics(u.get("rel") if isinstance(u, dict) else None)]
