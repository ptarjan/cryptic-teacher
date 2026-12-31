#!/usr/bin/env python3
"""A room's bare name that does not resolve is tried as web.NAME (tools/wake_room.py, and alert.sh through it),
and a wake the pile tracker could not send is sent again on its next tick."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from _check import want_got_args as check, fails

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import pile_track as P  # noqa: E402
import wake_room  # noqa: E402

tmp = Path(tempfile.mkdtemp())
tools = tmp / "house" / "tools"
tools.mkdir(parents=True)
sent = tmp / "sent"
# room-id.sh takes any web. key unasked; wake.sh's dry run is what knows which web rooms are there.
(tools / "room-id.sh").write_text('#!/bin/sh\ncase "$1" in here|web.*) echo "$1" ;; *) exit 1 ;; esac\n')
(tools / "wake.sh").write_text(f'''#!/bin/sh
[ "$1" = -q ] && shift
if [ "$1" = --check ]; then
  case "$3" in
    web.here|web.far) exit 0 ;;
    web.peer) echo "wake: the bridge refused $3: $3 is reached through a collecting peer" >&2; exit 1 ;;
    *) echo "wake: the bridge refused $3: not a room" >&2; exit 1 ;;
  esac
fi
echo "$2" >> "{sent}"
case "$2" in here|web.far|web.peer) exit 0 ;; *) exit 1 ;; esac
''')
for f in tools.iterdir():
    f.chmod(0o755)
os.environ["WAKE_SH"] = str(tools / "wake.sh")


def woken(room):
    sent.write_text("")
    rc = wake_room.wake("text", room, silent=True)
    return rc, sent.read_text().split()


check("a name that resolves goes as it is, though web.NAME is a room too", (0, ["here"]), woken("here"))
check("a name only web.NAME answers to goes there", (0, ["web.far"]), woken("far"))
check("a room on a peer the dry run may not wake is still a room", (0, ["web.peer"]), woken("peer"))
check("neither resolves: the name as it was, and the wake fails", (1, ["nowhere"]), woken("nowhere"))
check("a web. name is not prefixed again", (1, ["web.nowhere"]), woken("web.nowhere"))

env = {k: v for k, v in os.environ.items() if not k.startswith("ALERT_") and k != "HOUSEHOLD_LIVE_CHECKOUT"}
env.update(ALERT_ENV_FILE=str(tmp / "house" / ".env"), ALERT_STATE_DIR=str(tmp / "alerts"), ALERT_CHANNEL="far")
sent.write_text("")
subprocess.run(["bash", "-c", '. "$1"; alert "something"', "_", str(REPO / "tools" / "alert.sh")], env=env,
               check=False, capture_output=True)
check("alert.sh wakes by the same rule", ["web.far"], sent.read_text().split()[:1])

# ---- the pile tracker: a failed wake is not recorded as sent
P.account = lambda state, now: None
P.alarms = lambda state, now: {"far": [("azed/copy", "- azed copy")]}
P.unchecked = lambda state, now: {"far": [("azed/read", "- azed read")]}
P.last_word = lambda state: 0
state = {"piles": {"azed/copy": {"n": 1}}}
asked = []


def failing(text, room, quiet=True):
    asked.append(room)
    return 1


P.wake(state, 100000, failing)
check("a failed wake records nothing", ({}, {}, None),
      (state["rooms"], state["rechecked"], state["piles"]["azed/copy"].get("alarmed")))
P.wake(state, 100300, failing)
check("and the next tick tries both again", ["far"] * 4, asked)
P.wake(state, 100600, lambda text, room, quiet=True: 0)
check("a sent one is recorded", ({"far": 100600}, {"far": 100600}), (state["rooms"], state["rechecked"]))

sys.exit(1 if fails else 0)
