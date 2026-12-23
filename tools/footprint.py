#!/usr/bin/env python3
"""The "small footprint" setting: a machine with little disk and about 6 GB of
memory runs the same jobs in less of both.

    python3 tools/footprint.py on     # exit 0 when this machine has it on

Per machine, in the untracked file tools/local_config.py reads
(~/.config/cryptic-teacher/local.json), default off:

    {"small_footprint": true}

With it off (false, or the key absent) every job behaves as without it. The
file is read at each use, so switching it needs no push and no restart: the
next queue tick and the burn's next look see it. CT_SMALL_FOOTPRINT=1|0 wins
over the file.

What it changes:
  * transcripts: a job session that has finished and can no longer be resumed
    has its page images cut within minutes (tools/transcript_prune.py
    --finished, started by each queue tick and the burn), not a day later.
"""
import sys

import local_config


def on():
    return bool(local_config.get("small_footprint"))


if __name__ == "__main__":
    if sys.argv[1:] != ["on"]:
        sys.exit("usage: footprint.py on")
    sys.exit(0 if on() else 1)
