#!/usr/bin/env python3
"""Wake a room: the one place that finds the household bridge's wake.sh and runs it.

    import wake_room
    rc = wake_room.wake(text, "cryptic-crosswords")            # queued for the room's next turn (wake.sh -q)
    rc = wake_room.wake(text, room, quiet=False)               # a real wake: the room starts a turn

wake.sh is the WAKE_SH environment override first (the tests point it at a stub), then the household
checkout beside this one (local_config household_dir), then where the Gale container keeps it
(/app/tools/wake.sh) and any wake.sh on PATH. wake() returns wake.sh's exit code, 127 when none is
found or it cannot start, 124 when it hangs past `timeout`; it never raises, so a failed wake is
the caller's to count, not a crash. The room each caller wakes stays its own constant.

A room that runs on another machine is named web.NAME here, so a NAME that does not resolve is tried
as that (room_for). alert.sh asks the same through `wake_room.py --room NAME`.

A scheduled job may not wake a room in RELAY: wake() sends its words to the room RELAY names, opening with
a line that asks that room's session to pass them on. A wake the bridge will never take returns REFUSED,
which a caller does not retry.
"""
import os
import shutil
import subprocess
import sys

import local_config

TIMEOUT = 120  # seconds; the slowest limit any caller had
ASK_TIMEOUT = 30  # seconds for one question about a room's name
#: The household bridge's words for a room that is there, on a peer, and takes no wake from the dry
#: run, which names no sending room. The wake itself then says whether it is taken.
ON_A_PEER = "is reached through a collecting peer"
#: {a room a job may not wake: the room whose session passes its words on}.
RELAY = {"cryptic-desktop": "cryptic-crosswords"}
LEAD = "For #{}: pass this on with message_agent, want=now."
REFUSED = 4  # wake()'s code for ON_A_PEER, final; wake.sh's own codes stop at 3


def household_wake():
    """Where wake.sh is meant to be (the WAKE_SH override, else the household checkout's), found or not:
    its folder also holds track-job.sh."""
    return os.environ.get("WAKE_SH") or local_config.path("household_dir") + "/tools/wake.sh"


def wake_sh():
    """The first wake.sh that can run, or None. A WAKE_SH override is the only one tried: a stub
    that is missing must not fall through to the real bridge."""
    cands = [household_wake()]
    if not os.environ.get("WAKE_SH"):
        cands += ["/app/tools/wake.sh", shutil.which("wake.sh")]
    for cand in cands:
        if cand and os.access(cand, os.X_OK):
            return cand
    return None


def relay(room):
    """(the room to wake for `room`, the line its words open with): `room` itself and "" unless RELAY names it."""
    name = room.removeprefix("web.")
    return (RELAY[name], LEAD.format(name)) if name in RELAY else (room, "")


def room_for(sh, room):
    """The name to hand `sh` for `room`: `room` itself when the room-id.sh beside `sh` resolves it,
    else "web." + `room` when that is a room, else `room`, whose refusal wake.sh then says. Sends nothing.

    room-id.sh takes any web. key as it stands, so whether one is a room is asked of wake.sh's dry run:
    0 is taken, 3 is fenced from the caller, and ON_A_PEER is there."""
    resolver = os.path.join(os.path.dirname(sh), "room-id.sh")
    if room.startswith("web.") or not os.access(resolver, os.X_OK):
        return room

    def ask(*cmd):
        return subprocess.run(cmd, check=False, timeout=ASK_TIMEOUT, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, errors="replace")
    try:
        if ask(resolver, room).returncode == 0:
            return room
        got = ask(sh, "--check", "-c", "web." + room)
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"wake: could not ask about room {room}: {e}", file=sys.stderr)
        return room
    return "web." + room if got.returncode in (0, 3) or ON_A_PEER in got.stderr else room


def wake(text, room, quiet=True, limit=None, silent=False, timeout=TIMEOUT):
    """Send `text` to `room` (quiet: filed for its next turn, no inference); `limit` cuts the text
    to that many characters, `silent` drops wake.sh's own output. Returns the exit code."""
    sh = wake_sh()
    if sh is None:
        print("wake failed: no wake.sh found", file=sys.stderr)
        return 127
    out = subprocess.DEVNULL if silent else None
    room, lead = relay(room)
    if lead:
        text = f"{lead}\n{text}"
    room = room_for(sh, room)
    try:
        got = subprocess.run([sh, *(["-q"] if quiet else []), "-c", room, text[:limit]], check=False, timeout=timeout,
                             stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.PIPE, text=True, errors="replace")
        if not silent and got.stderr:
            print(got.stderr, end="", file=sys.stderr, flush=True)
        return REFUSED if got.returncode and ON_A_PEER in (got.stderr or "") else got.returncode
    except subprocess.TimeoutExpired:
        print(f"wake failed: {sh} still running after {timeout}s", file=sys.stderr)
        return 124
    except OSError as e:
        print(f"wake failed: {e}", file=sys.stderr)
        return 127


def main(argv):
    """The shell scripts' door: `wake_room.py --path` prints the wake.sh that would run (exit 1 when
    none), `wake_room.py --room ROOM` prints room_for()'s name for it, `wake_room.py --relay ROOM` prints the room to
    wake and the opening line when RELAY names ROOM (nothing when not), `wake_room.py [-q] -c ROOM TEXT` wakes ROOM
    and exits with wake()'s code."""
    if argv == ["--path"]:
        sh = wake_sh()
        print(sh or "")
        return 0 if sh else 1
    if len(argv) == 2 and argv[0] == "--room":
        sh = wake_sh()
        print(room_for(sh, argv[1]) if sh else argv[1])
        return 0
    if len(argv) == 2 and argv[0] == "--relay":
        room, lead = relay(argv[1])
        if lead:
            sh = wake_sh()
            print(room_for(sh, room) if sh else room)
            print(lead)
        return 0
    quiet = argv[:1] == ["-q"]
    rest = argv[quiet:]
    if len(rest) != 3 or rest[0] != "-c":
        print("usage: wake_room.py --path | --room ROOM | --relay ROOM | [-q] -c ROOM TEXT", file=sys.stderr)
        return 2
    return wake(rest[2], rest[1], quiet=quiet)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
