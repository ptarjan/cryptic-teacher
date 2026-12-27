"""One line for tools/pile_track.py from a tool whose work on a pile of /progress/ leaves no log it reads.

    import pile_notes
    pile_notes.add("azed", "copy")                       # its printed copies were read just now
    pile_notes.add("azed", "copy", "ruled_out", key=17)  # and one was found to be no puzzle

It writes on this machine's own disk and never raises: a reader does not stop for its note. On a machine with no
pile tracker (CI, the desktop) it writes nothing.
"""
import contextlib
import datetime
import json
import os
from pathlib import Path

STORE = Path(os.environ.get("PILE_TRACK_STATE") or Path.home() / ".cache" / "pile_track")
NOTES = STORE / "notes.jsonl"


def add(paper, pile, action="read", **more):
    """Append {"at", "paper", "pile", "action", ...}; False when there is no tracker here or the disk refused."""
    row = {"at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "paper": paper, "pile": pile,
           "action": action, **{k: v for k, v in more.items() if v is not None}}
    with contextlib.suppress(OSError):
        if STORE.is_dir():
            with NOTES.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            return True
    return False
