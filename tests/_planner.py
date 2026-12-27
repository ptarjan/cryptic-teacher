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

WHY_CASES = [
    # (w, need, mem, cpu, busy, held, night, detail) -> reason
    ((0, 5, 4, 3, None, None, (0, 1_700_000_000), None),
     "holding back so the other rooms alone can't use up the weekly quota before the owner wakes ("
     + pp.abt(1_700_000_000) + ")"),
    ((0, 5, 0, None, None, None, None, "memory 1.1 GB available less 2 GB kept free"),
     "waiting for memory: 1.1 GB available less 2 GB kept free"),
    ((0, 5, 4, None, None, 0, None, None), "memory pressure on the machine"),
    ((0, 5, 4, None, 0, None, None, None), "the machine is busy"),
    ((0, 0, 4, None, None, None, None, None), "on pace: the weekly quota is on track without more runs"),
    ((3, 9, 4, None, None, None, None, None), None),
]


def _utc(*when):
    return dt.datetime(*when, tzinfo=dt.UTC).timestamp()


def _dated(pid, day, annotated=False):
    return {"id": pid, "series": pid.rsplit("-", 1)[0], "date": day,
            "annotated": annotated, "hasSolutions": True}


def _row(pid, day, solved=True, annotated=False, **extra):
    return {"id": pid, "series": pid.rsplit("-", 1)[0], "date": day,
            "annotated": annotated, "hasSolutions": solved, **extra}
