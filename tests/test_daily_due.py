#!/usr/bin/env python3
# Do the daily units of .github/workflows/daily-units.yml run once a day however late
# GitHub starts the schedule? tools/daily_due.py chooses; the workflow keeps the marker.
#
#     python3 tests/test_daily_due.py
import contextlib
import io
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import daily_due as due

fails = 0


def check(name, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {name}: want {want!r}, got {got!r}")


def at(d, h, m=0):
    return due.day(datetime(2026, 12, d, h, m, tzinfo=timezone.utc))


def out(*argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        due.main(list(argv))
    return dict(line.split("=", 1) for line in buf.getvalue().splitlines())


ALL = [*due.EVERY_RUN, *due.DAILY]

# A late start: 19 Dec had no run at hour 12; the 15:10 one is that day's first.
check("the 09:37 run is still the 18th's day", "2026-12-18", at(19, 9, 37))
check("the 15:10 run opens the 19th's day", "2026-12-19", at(19, 15, 10))
check("the day turns at 12:00", ("2026-12-18", "2026-12-19"), (at(19, 11, 59), at(19, 12)))
check("a first run starting after midnight is the day before's", "2026-12-19", at(20, 5, 36))
check("with no marker a late run does everything and marks", (ALL, True), due.choose("", ""))

# A second run the same day.
check("the 19:15 run is the same day", at(19, 15, 10), at(19, 19, 15))
check("with the marker only the every-run units", (list(due.EVERY_RUN), False), due.choose("", "true"))

# A failed or partial lookup leaves cache-hit empty or 'false': run.
for hit in ("", "false"):
    check(f"cache-hit {hit!r} runs the daily units", (ALL, True), due.choose("", hit))

# A manual dispatch runs what it names, marker or not.
check("one unit, and no marker", (["azed"], False), due.choose("azed", ""))
check("a daily unit after the day is done still runs", (["genius"], False), due.choose("genius", "true"))
check("all the daily ones mark the day", (list(due.DAILY), True), due.choose(" ".join(due.DAILY), ""))
check("all but one do not", False, due.choose(" ".join(due.DAILY[1:]), "")[1])

check("the outputs the workflow reads", {"units": f" {' '.join(ALL)} ", "mark": "1"},
      out("units", "--manual", "", "--done", ""))
check("no mark is empty", {"units": " solutions ", "mark": ""}, out("units", "--done", "true"))

yml = (REPO / ".github" / "workflows" / "daily-units.yml").read_text(encoding="utf-8")
check("a dispatch's default is every unit", sorted(ALL),
      sorted(re.search(r"\n        default: (.*)\n", yml).group(1).split()))
check("the marker is looked up only, and a failed lookup does not stop the run", True,
      "lookup-only: true" in yml and "continue-on-error: true" in yml)
save = re.search(r"- name: Mark the daily units done\n +if: &mark \"(.*)\"\n", yml).group(1)
check("the marker is saved under the day it was looked up by", 2, yml.count("key: daily-units-done-${{ steps.day.outputs.day }}"))
check("a cancelled run leaves no marker", True, save.startswith("!cancelled() && steps.due.outputs.mark == '1'"))
for unit in due.DAILY:
    step = re.search(rf"- name: {unit}\n +id: (\S+)\n", yml)
    check(f"the marker waits for {unit} to have run", True,
          bool(step) and f"steps.{step.group(1)}.outcome != 'skipped'" in save)

if fails:
    print(f"{fails} failure(s)")
    sys.exit(1)
print("ok")
