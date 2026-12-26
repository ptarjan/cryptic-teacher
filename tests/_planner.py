"""What the planner's test files share: rows, a moment, and a run that reads none of the live lists."""
import datetime as dt
import os
from pathlib import Path

import _path  # puts tools/ on sys.path
import prereset_plan as pp
import shape_queue

# The cases name their own rows: the live re-annotation list is not theirs, and no fixture counts as recent.
shape_queue.PATH = Path(os.devnull).parent / "no-such-shape-list.json"
pp.TODAY = dt.date(1950, 1, 1)


def _utc(*when):
    return dt.datetime(*when, tzinfo=dt.UTC).timestamp()


def _dated(pid, day, annotated=False):
    return {"id": pid, "series": pid.rsplit("-", 1)[0], "date": day,
            "annotated": annotated, "hasSolutions": True}


def _row(pid, day, solved=True, annotated=False, **extra):
    return {"id": pid, "series": pid.rsplit("-", 1)[0], "date": day,
            "annotated": annotated, "hasSolutions": solved, **extra}
