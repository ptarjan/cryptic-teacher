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

It stands in burn.limit.json beside the batch hold and ends by itself at that time.
tools/prereset_plan.py width() reads it at every checkpoint, so a running burn obeys it.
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


def limit_path():
    return path().with_name("burn.limit.json")


def burn_limit(pct, now):
    """The runs the burn limit allows at `pct` weekly use, or None when none is in force.
    An unread meter (None) keeps the run count; a file that does not parse limits nothing."""
    try:
        spec = json.loads(limit_path().read_text())
        runs, from_pct, until = int(spec["runs"]), float(spec["from_pct"]), float(spec["until"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if now >= until:
        return None
    return 0 if pct is not None and pct >= from_pct else runs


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
