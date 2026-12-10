#!/usr/bin/env python3
# Does tools/pages_deploy.py call a deploy live only when GitHub says so, and
# give up on a stalled sync by the sync's own clock?
#
#     python3 tests/test_pages_deploy.py
import sys

import _path  # puts tools/ on sys.path
import pages_deploy as D


def run(script):
    """follow() over [(seconds, status)], each status holding from its second on:
    (its verdict, the second it ended)."""
    t = [0]

    def status():
        now = [s for at, s in script if at <= t[0]][-1]
        if isinstance(now, Exception):
            raise now
        return now
    ok = D.follow(status, lambda: t[0], lambda s: t.__setitem__(0, t[0] + s), lambda *a, **k: None)
    return ok, t[0]


fails = 0


def check(name, ok):
    global fails
    print(("ok: " if ok else "FAIL: ") + name)
    fails += not ok


busy, sync = "deployment_in_progress", "syncing_files"
check("success is success", run([(0, busy), (60, sync), (120, "succeed")])[0] is True)
check("a failed deployment is a failure", run([(0, busy), (30, "deployment_failed")])[0] is False)
ok, at = run([(0, busy), (60, sync)])
check("a stalled sync is given up by its own clock", not ok and abs(at - 60 - D.SYNC_LIMIT) < 3 * D.POLL)
check("a slow unpack leaves the sync its time", run([(0, busy), (200, sync), (290, "succeed")])[0] is True)
ok, at = run([(0, busy)])
check("one that never syncs is given up too", not ok and abs(at - D.LIMIT) < 3 * D.POLL)
check("an unreadable status is asked for again",
      run([(0, busy), (30, OSError("reset")), (60, sync), (90, "succeed")])[0] is True)
sys.exit(1 if fails else 0)
