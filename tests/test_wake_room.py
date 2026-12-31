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

# ---- a room a job may not wake is told through the room that passes it on
real, wake_room.RELAY = wake_room.RELAY, {"desk": "here"}
(tools / "wake.sh").rename(tools / "plain.sh")
(tools / "wake.sh").write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > "{tmp}/argv"\n')
(tools / "wake.sh").chmod(0o755)
wake_room.wake("the piles", "desk", quiet=False, silent=True)
check("relayed, opening with whom to pass it to", ["-c", "here", "For #desk: pass this on with message_agent, want=now.",
                                                    "the piles"], (tmp / "argv").read_text().splitlines())
(tools / "wake.sh").write_text('#!/bin/sh\necho "wake: the bridge refused it: x is reached through a collecting peer" >&2\nexit 3\n')
check("a collecting peer's refusal is final", wake_room.REFUSED, wake_room.wake("t", "here", silent=True))
(tools / "wake.sh").write_text('#!/bin/sh\nexit 3\n')
check("another refusal is not", 3, wake_room.wake("t", "here", silent=True))
(tools / "plain.sh").replace(tools / "wake.sh")
wake_room.RELAY = real
check("the desktop's room is relayed by this repo's", ("cryptic-crosswords",
      "For #cryptic-desktop: pass this on with message_agent, want=now."), wake_room.relay("web.cryptic-desktop"))

env_desk = {k: v for k, v in os.environ.items() if not k.startswith("ALERT_") and k != "HOUSEHOLD_LIVE_CHECKOUT"}
env_desk.update(ALERT_ENV_FILE=str(tmp / "house" / ".env"), ALERT_STATE_DIR=str(tmp / "alerts-desk"),
                ALERT_CHANNEL="cryptic-desktop")
sent.write_text("")
subprocess.run(["bash", "-c", '. "$1"; alert "for the desk"', "_", str(REPO / "tools" / "alert.sh")], env=env_desk,
               check=False, capture_output=True)
check("alert.sh relays the desktop's alert", "cryptic-crosswords", (sent.read_text().split() or [""])[0])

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

# ---- the desktop's alarms and rechecks: one wake, its own slot, and a final refusal is not tried again
P.alarms = lambda state, now: {P.SCANS: [("azed/copy", "- azed copy: idle")], P.SITE: [("azed/own", "- azed own: idle")]}
P.unchecked = lambda state, now: {P.SCANS: [("azed/read", "- azed read: waits")]}
state = {"piles": {"azed/copy": {"n": 1}, "azed/own": {"n": 1}}}
told = []


def refusing(text, room, quiet=True):
    told.append((room, text))
    return wake_room.REFUSED if room == P.SCANS else 0


P.wake(state, 100000, refusing)
P.wake(state, 100300, refusing)
check("one wake for the site, one combined for the desktop, none again", [P.SITE, P.SCANS], [r for r, _ in told])
check("both kinds in it, not the site's", (True, True, False),
      tuple(line in told[-1][1] for line in ("azed copy: idle", "azed read: waits", "azed own")))
check("recorded under the desktop", ({P.SITE, P.SCANS}, {P.SCANS}), (set(state["rooms"]), set(state["rechecked"])))
del state["rechecked"][P.SCANS]
P.wake(state, 100600, refusing)
check("at most one in ROOM_GAP", 2, len(told))

long = P.fit("head\n" + "\n".join(f"- azed p{i}: {'x' * 300}" for i in range(40)))
check("a long one stays within the cap and names every pile", (True, True),
      (len(long) <= P.RELAY_CAP, all(f"azed p{i}" in long for i in range(40))))

sys.exit(1 if fails else 0)
