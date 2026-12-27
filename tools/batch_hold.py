#!/usr/bin/env python3
"""The batch hold: one file that tells every scheduled batch job to start nothing.

    python3 tools/batch_hold.py path    # where the file is (what tools/prereset_backfill.sh reads)

    touch ~/.cryptic-teacher/prereset.pause     # hold
    rm ~/.cryptic-teacher/prereset.pause        # release

While the file exists the pre-reset burn (tools/prereset_backfill.sh) and the
nightly's heavy units (tools/unit_queue.py tick, the classes a queue lists in
HOLD_CLS: tools/daily_units.py) start no new run. Runs in flight finish and
land. The file's name is the one the machine's owner already uses; the burn
and the tick both get its path from here, so there is one place to change it.
CT_PRERESET_PAUSE overrides the path, CT_WORKTREE_ROOT the folder (tests).

The usage hold is its dated twin, for a stretch when Claude usage must last:

    python3 tools/batch_hold.py usage "2026-12-22 14:00"   # hold until then, Edmonton time
    python3 tools/batch_hold.py usage off                  # release early

It stands in usage.hold beside the batch hold (one epoch second) and ends by
itself at that time. Until then the burn does not start, whatever the week's
usage reads or however it was reset. The nightly's units, model ones too, go on.

The burn limit lets the burn go on, but narrow, while other work has first call:

    python3 tools/batch_hold.py limit 2 65 "2026-12-22 14:00"   # at most 2 runs, none from 65% weekly
    python3 tools/batch_hold.py limit off                       # release early

The percentage is a limit on usage, so from it on the burn's cloud lane sends nothing new either; the number of
runs is this machine's alone. It stands in burn.limit.json beside the batch hold and ends by itself at that time.
To keep runs off this machine by the hour of the day: small_footprint_hours (tools/footprint.py).
tools/prereset_plan.py widths() reads it at every checkpoint, so a running burn obeys it.

The free days are for a stretch when the owner wants the week's usage spent and will press resets:

    python3 tools/batch_hold.py free-days "2027-01-03 17:00"    # until then no night guard while he is up
    python3 tools/batch_hold.py free-days off                   # end early

Only on his own word. Until then the burn keeps nothing back for the coming night before his bedtime; from
bedtime to his waking the guard (tools/prereset_plan.py night_guard) holds as ever. It stands in free_days beside the
batch hold (one epoch second) and ends by itself.
"""
import datetime
import json
import os
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

OWNER_TZ = ZoneInfo("America/Edmonton")


def path():
    return Path(os.environ.get("CT_PRERESET_PAUSE")
                or Path(os.environ.get("CT_WORKTREE_ROOT") or Path.home() / ".cryptic-teacher") / "prereset.pause")


def held():
    return path().exists()


def usage_path():
    return path().with_name("usage.hold")


def free_days_path():
    return path().with_name("free_days")


def free_days(now):
    """Whether the owner's free days are on at `now`. A file that does not parse turns nothing on."""
    try:
        return now < float(free_days_path().read_text())
    except (OSError, ValueError):
        return False


def limit_path():
    return path().with_name("burn.limit.json")


def _limit(now):
    """(runs, the weekly use from which there are none) of the burn limit in force, else None.
    A file that does not parse limits nothing."""
    try:
        spec = json.loads(limit_path().read_text())
        runs, from_pct, until = int(spec["runs"]), float(spec["from_pct"]), float(spec["until"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return (runs, from_pct) if now < until else None


def limit_spent(pct, now):
    """Whether `pct` weekly use is at or past what the burn limit in force allows. An unread meter (None) is not."""
    limit = _limit(now)
    return limit is not None and pct is not None and pct >= limit[1]


def burn_limit(pct, now):
    """The runs the burn limit allows here at `pct` weekly use, or None when none is in force.
    An unread meter (None) keeps the run count."""
    limit = _limit(now)
    return None if limit is None else 0 if limit_spent(pct, now) else limit[0]


def say_once(who):
    """True the first time `who` sees this hold (a hold touched again counts as a new one):
    its marker is <file>.<who>.said beside it, so the burn's own .said stays the burn's."""
    hold = path()
    marker = hold.with_name(f"{hold.name}.{who}.said")
    try:
        if marker.exists() and marker.stat().st_mtime >= hold.stat().st_mtime:
            return False
        marker.touch()
    except OSError:
        return False
    return True


def since(fmt="%F %H:%M"):
    return time.strftime(fmt, time.localtime(path().stat().st_mtime))


if __name__ == "__main__":
    if sys.argv[1:] == ["path"]:
        print(path())
    elif sys.argv[1:] == ["usage", "off"]:
        usage_path().unlink(missing_ok=True)
    elif len(sys.argv) == 3 and sys.argv[1] == "usage":
        end = datetime.datetime.fromisoformat(sys.argv[2]).replace(tzinfo=OWNER_TZ)
        if end.timestamp() <= time.time():
            sys.exit(f"{end:%F %H:%M %Z} has passed")
        usage_path().write_text(f"{int(end.timestamp())}\n")
        print(f"usage hold until {end:%F %H:%M %Z}")
    elif sys.argv[1:] == ["free-days", "off"]:
        free_days_path().unlink(missing_ok=True)
    elif len(sys.argv) == 3 and sys.argv[1] == "free-days":
        end = datetime.datetime.fromisoformat(sys.argv[2]).replace(tzinfo=OWNER_TZ)
        if end.timestamp() <= time.time():
            sys.exit(f"{end:%F %H:%M %Z} has passed")
        free_days_path().write_text(f"{int(end.timestamp())}\n")
        print(f"free days until {end:%F %H:%M %Z}")
    elif sys.argv[1:] == ["limit", "off"]:
        limit_path().unlink(missing_ok=True)
    elif len(sys.argv) == 5 and sys.argv[1] == "limit":
        runs, from_pct = int(sys.argv[2]), float(sys.argv[3])
        end = datetime.datetime.fromisoformat(sys.argv[4]).replace(tzinfo=OWNER_TZ)
        if end.timestamp() <= time.time():
            sys.exit(f"{end:%F %H:%M %Z} has passed")
        part = limit_path().with_suffix(".part")
        part.write_text(json.dumps({"runs": runs, "from_pct": from_pct, "until": int(end.timestamp())}) + "\n")
        part.replace(limit_path())
        print(f"burn limit {runs} runs, none from {from_pct:g}% weekly, until {end:%F %H:%M %Z}")
    else:
        sys.exit(__doc__)
