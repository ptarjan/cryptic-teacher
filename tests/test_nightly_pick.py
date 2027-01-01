#!/usr/bin/env python3
"""The order of the nightly's annotation queue (prereset_plan.nightly_annotate), and that no picker and no
count offers a numerical (puzzle_io.takes_no_hints)."""
import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import annotate_check
import prereset_plan
import puzzle_io
from _check import detailed_got as check, fails

TODAY = dt.date(2030, 6, 15)


def row(pid, date, **more):
    return {"id": pid, "series": pid.rsplit("-", 1)[0], "date": date, "annotated": False, "hasSolutions": True, **more}


rows = [row("cryptic-9002", "2030-06-14"),                      # fresh
        row("cryptic-9001", "2030-06-13"),                      # fresh: two days old
        row("cryptic-8000", "2001-01-01"),                      # its answers just landed
        row("cryptic-8001", "2029-01-01"),
        row("cryptic-8002", "2029-02-01", unannotated=3),
        row("cryptic-8003", "2029-03-01", unannotated=1),
        row("quiptic-1", "1999-11-23"),                         # a series' first puzzle
        row("metro-5000", "2020-01-01"),                        # priority series
        row("cryptic-8004", "2029-12-01", style="quick"),       # not a cryptic: last
        row("cryptic-8005", "2029-12-02", awaitsPreamble=True),
        row("cryptic-8006", "2029-12-03", hasSolutions=False),
        row("cryptic-8007", "2029-12-04", annotated=True),
        row("cryptic-8008", "2029-12-05"),                      # blocked
        row("listener-3776", "2030-06-14", numeric=True)]       # a numerical: no hints, however new

with tempfile.TemporaryDirectory() as sand:
    (Path(sand) / "puzzles").mkdir()
    (Path(sand) / "puzzles" / "index.json").write_text(json.dumps({"puzzles": rows}))
    os.chdir(sand)
    prereset_plan.small_series = lambda: []
    fresh, older, keyed = prereset_plan.nightly_annotate(99, {"cryptic-8008"}, {"cryptic-8000"}, today=TODAY)
    check("new arrivals and just-keyed puzzles, newest first",
          fresh == ["cryptic-9002", "cryptic-9001", "cryptic-8000"], fresh)
    check("priority, first puzzle, partly hinted (fewest missing), rest newest first, non-cryptic last",
          older == ["metro-5000", "quiptic-1", "cryptic-8003", "cryptic-8002", "cryptic-8001", "cryptic-8004"], older)
    check("only the old just-keyed ones are named as keyed", keyed == ["cryptic-8000"], keyed)
    _, capped, _ = prereset_plan.nightly_annotate(2, set(), set(), today=TODAY)
    check("the backlog is capped", len(capped) == 2, capped)
    os.chdir("/")

numerical = {"id": "listener-3776", "series": "listener", "numeric": True,
             "entries": [{"number": 1, "direction": "across", "length": 4, "position": {"x": 0, "y": 0},
                          "solution": "1024", "clue": {"text": "(N, 5)"}}]}
check("the burn parks it", prereset_plan.row_hold(numerical) == "numerical, parked", prereset_plan.row_hold(numerical))
check("--unhinted counts none of its clues", not annotate_check.unhinted(numerical), annotate_check.unhinted(numerical))
check("a run has nothing due on it, hinted or not", annotate_check.nothing_due(numerical))
words = {k: v for k, v in numerical.items() if k != "numeric"}
check("the same clue without `numeric` is owed a hint",
      annotate_check.unhinted(words) == {"1-across"} and not annotate_check.nothing_due(words),
      annotate_check.unhinted(words))
bare = {**numerical, "entries": [{**numerical["entries"][0], "clue": {"text": "(13)"}}]}
check("a bare number is a numerical's clue, so its puzzle is not done (Listener 1916)",
      not puzzle_io.puzzle_is_annotated(bare) and puzzle_io.puzzle_is_annotated({k: v for k, v in bare.items() if k != "numeric"}))

sys.exit(1 if fails else 0)
