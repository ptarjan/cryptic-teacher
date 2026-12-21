#!/usr/bin/env python3
"""Which units .github/workflows/daily-units.yml runs this time.

GitHub starts scheduled runs hours late and drops some, so the daily units are
never chosen by the hour a run starts in. A day runs from DAY_STARTS_UTC to the
next; the first run of a day does the daily units, however late, and a marker
(the Actions cache daily-units-done-<day>) keeps the later ones from repeating
them.

    daily_due.py day                          # prints day=YYYY-MM-DD
    daily_due.py units --manual "$UNITS" --done "$CACHE_HIT"
                                              # prints units= ... and mark=1|

--manual is a dispatch's `units` input (empty on the schedule), --done the
marker lookup's cache-hit: only "true" means done, so a failed lookup runs the
units. mark=1: save the marker once every daily unit has run.
"""
import argparse
from datetime import datetime, timedelta, timezone

#: The hour (UTC) a day of daily units starts.
DAY_STARTS_UTC = 12
EVERY_RUN = ("solutions",)
DAILY = ("snitch", "series-health", "retire-books", "xval-globe", "genius", "azed")


def day(now):
    """The day `now` (an aware datetime) belongs to, YYYY-MM-DD."""
    return (now.astimezone(timezone.utc) - timedelta(hours=DAY_STARTS_UTC)).date().isoformat()


def choose(manual, done):
    """(units to run, whether to mark the day done)."""
    asked = manual.split()
    if asked:
        return asked, set(DAILY) <= set(asked)
    if done == "true":
        return list(EVERY_RUN), False
    return [*EVERY_RUN, *DAILY], True


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("day")
    units = sub.add_parser("units")
    units.add_argument("--manual", default="")
    units.add_argument("--done", default="")
    args = ap.parse_args(argv)
    if args.command == "day":
        print(f"day={day(datetime.now(timezone.utc))}")
        return 0
    run, mark = choose(args.manual, args.done)
    # The workflow tests contains(units, ' name '), hence the outer spaces.
    print(f"units= {' '.join(run)} ")
    print(f"mark={'1' if mark else ''}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
